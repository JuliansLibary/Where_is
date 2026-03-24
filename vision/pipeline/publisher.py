"""
Async HTTP publisher for the Where_is vision pipeline.

Responsibilities
----------------
- POST individual or batch observations to the backend API.
- Retry failed requests with exponential back-off (up to 3 attempts).
- Circuit-breaker: when the backend is down, buffer up to 1 000 observations
  in memory and flush automatically when connectivity is restored.
- All I/O is async (httpx.AsyncClient).
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from typing import Any, Deque, Optional

import httpx
from loguru import logger


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_MAX_RETRIES: int = 3
_BASE_BACKOFF_S: float = 1.0        # first retry waits 1 s
_MAX_BACKOFF_S: float = 16.0        # cap for exponential backoff
_CIRCUIT_OPEN_THRESHOLD: int = 5    # consecutive failures before opening circuit
_CIRCUIT_HALF_OPEN_S: float = 30.0  # probe interval while circuit is open
_BUFFER_LIMIT: int = 1_000
_REQUEST_TIMEOUT_S: float = 10.0


# ---------------------------------------------------------------------------
# Payload builder
# ---------------------------------------------------------------------------

def _build_observation_payload(
    camera_id: str,
    track_id: int,
    embedding: list[float],
    bbox: dict,
    position: tuple[float, float],
    class_name: str,
    confidence: float,
) -> dict[str, Any]:
    return {
        "camera_id": camera_id,
        "track_id": track_id,
        "class_name": class_name,
        "confidence": round(confidence, 4),
        "embedding": embedding,
        "bbox": bbox,
        "position": {
            "x": round(position[0], 4),
            "y": round(position[1], 4),
        },
        "timestamp": time.time(),
    }


# ---------------------------------------------------------------------------
# Circuit-breaker state
# ---------------------------------------------------------------------------

class _CircuitBreaker:
    """Simple three-state circuit breaker (CLOSED → OPEN → HALF-OPEN)."""

    def __init__(self, threshold: int, half_open_interval: float) -> None:
        self._threshold = threshold
        self._half_open_interval = half_open_interval
        self._failures = 0
        self._opened_at: Optional[float] = None  # monotonic time when opened

    @property
    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        elapsed = time.monotonic() - self._opened_at
        return elapsed < self._half_open_interval

    @property
    def is_half_open(self) -> bool:
        if self._opened_at is None:
            return False
        elapsed = time.monotonic() - self._opened_at
        return elapsed >= self._half_open_interval

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self._threshold and self._opened_at is None:
            self._opened_at = time.monotonic()
            logger.warning(
                "BackendPublisher: circuit OPEN after {} consecutive failures",
                self._failures,
            )


# ---------------------------------------------------------------------------
# Publisher
# ---------------------------------------------------------------------------

class BackendPublisher:
    """
    Async publisher that POSTs observations to the backend REST API.

    Parameters
    ----------
    backend_url:
        Base URL, e.g. ``"http://backend:8000/api/v1"`` (no trailing slash).
    camera_id:
        UUID string identifying this camera / pipeline instance.
    """

    def __init__(self, backend_url: str, camera_id: str) -> None:
        self._base_url = backend_url.rstrip("/")
        self._camera_id = camera_id
        self._client: Optional[httpx.AsyncClient] = None
        self._circuit = _CircuitBreaker(_CIRCUIT_OPEN_THRESHOLD, _CIRCUIT_HALF_OPEN_S)
        self._buffer: Deque[dict[str, Any]] = deque(maxlen=_BUFFER_LIMIT)
        self._flush_lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """Initialise the async HTTP client.  Call before publishing."""
        self._client = httpx.AsyncClient(
            timeout=_REQUEST_TIMEOUT_S,
            headers={"Content-Type": "application/json"},
        )
        logger.info("BackendPublisher: HTTP client initialised ({})", self._base_url)

    async def close(self) -> None:
        """Gracefully close the HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None
        logger.info("BackendPublisher: HTTP client closed")

    # ------------------------------------------------------------------
    # Public publishing API
    # ------------------------------------------------------------------

    async def publish_observation(
        self,
        track_id: int,
        embedding: list[float],
        bbox: dict,
        position: tuple[float, float],
        class_name: str,
        confidence: float,
    ) -> Optional[dict]:
        """
        POST a single observation to ``/api/v1/observations``.

        Returns the parsed JSON response on success, or None if the request
        ultimately failed (after retries / circuit open).
        """
        payload = _build_observation_payload(
            camera_id=self._camera_id,
            track_id=track_id,
            embedding=embedding,
            bbox=bbox,
            position=position,
            class_name=class_name,
            confidence=confidence,
        )

        # Attempt to flush buffer first so ordering is preserved
        await self._maybe_flush()

        if self._circuit.is_open:
            self._buffer_observation(payload)
            return None

        result = await self._post_with_retry(
            f"{self._base_url}/pipeline/detect",
            payload,
        )

        if result is None:
            self._buffer_observation(payload)

        return result

    async def publish_batch(self, observations: list[dict]) -> Optional[dict]:
        """
        POST a list of pre-built observation dicts to ``/api/v1/observations/batch``.
        Each dict should already be a valid observation payload.

        Returns the parsed JSON response on success, or None on failure.
        """
        if not observations:
            return None

        await self._maybe_flush()

        if self._circuit.is_open:
            for obs in observations:
                self._buffer_observation(obs)
            return None

        result = await self._post_with_retry(
            f"{self._base_url}/pipeline/detect/batch",
            {"observations": observations},
        )

        if result is None:
            for obs in observations:
                self._buffer_observation(obs)

        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _post_with_retry(
        self,
        url: str,
        payload: dict,
    ) -> Optional[dict]:
        """
        Attempt a POST up to _MAX_RETRIES times with exponential back-off.
        Returns the parsed JSON on success, None if all attempts fail.
        """
        if self._client is None:
            logger.error(
                "BackendPublisher: HTTP client not started – call start() first"
            )
            return None

        backoff = _BASE_BACKOFF_S
        last_exc: Optional[Exception] = None

        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                response = await self._client.post(url, json=payload)
                response.raise_for_status()
                self._circuit.record_success()
                logger.debug(
                    "BackendPublisher: POST {} OK (attempt {})",
                    url,
                    attempt,
                )
                try:
                    return response.json()
                except Exception:  # noqa: BLE001
                    return {"status": "ok", "status_code": response.status_code}

            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                # 4xx (client errors) are not retriable
                if 400 <= status < 500:
                    logger.error(
                        "BackendPublisher: POST {} -> HTTP {} (not retrying): {}",
                        url,
                        status,
                        exc.response.text[:200],
                    )
                    self._circuit.record_failure()
                    return None
                logger.warning(
                    "BackendPublisher: POST {} -> HTTP {} (attempt {}/{})",
                    url,
                    status,
                    attempt,
                    _MAX_RETRIES,
                )
                last_exc = exc

            except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as exc:
                logger.warning(
                    "BackendPublisher: POST {} network error (attempt {}/{}): {}",
                    url,
                    attempt,
                    _MAX_RETRIES,
                    exc,
                )
                last_exc = exc

            except Exception as exc:  # noqa: BLE001
                logger.error(
                    "BackendPublisher: unexpected error on POST {} (attempt {}): {}",
                    url,
                    attempt,
                    exc,
                )
                last_exc = exc

            if attempt < _MAX_RETRIES:
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, _MAX_BACKOFF_S)

        logger.error(
            "BackendPublisher: all {} attempts exhausted for {}. Last error: {}",
            _MAX_RETRIES,
            url,
            last_exc,
        )
        self._circuit.record_failure()
        return None

    def _buffer_observation(self, payload: dict) -> None:
        """Add *payload* to the in-memory buffer (capped at _BUFFER_LIMIT)."""
        if len(self._buffer) >= _BUFFER_LIMIT:
            logger.warning(
                "BackendPublisher: buffer full ({} entries), dropping oldest observation",
                _BUFFER_LIMIT,
            )
        self._buffer.append(payload)
        logger.debug(
            "BackendPublisher: observation buffered ({} in buffer)",
            len(self._buffer),
        )

    async def _maybe_flush(self) -> None:
        """
        If the circuit is closed (or half-open for a probe) and the buffer
        is non-empty, attempt to flush buffered observations to the backend.
        """
        if not self._buffer:
            return
        if self._circuit.is_open:
            return

        async with self._flush_lock:
            if not self._buffer:
                return

            buffered = list(self._buffer)
            self._buffer.clear()

            logger.info(
                "BackendPublisher: flushing {} buffered observations",
                len(buffered),
            )

            # Send in chunks of 100 to avoid oversized payloads
            chunk_size = 100
            for i in range(0, len(buffered), chunk_size):
                chunk = buffered[i : i + chunk_size]
                result = await self._post_with_retry(
                    f"{self._base_url}/pipeline/detect/batch",
                    {"observations": chunk},
                )
                if result is None:
                    # Backend still unreachable – re-buffer remaining
                    logger.warning(
                        "BackendPublisher: flush failed, re-buffering {} observations",
                        len(buffered) - i,
                    )
                    for obs in buffered[i:]:
                        self._buffer.append(obs)
                    break

            if not self._buffer:
                logger.info("BackendPublisher: buffer flushed successfully")
