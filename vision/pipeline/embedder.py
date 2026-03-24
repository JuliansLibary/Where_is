"""
CLIP-based visual embedding for tracked objects.

Features
--------
- Lazy model loading (first ``embed()`` call triggers download/load)
- Per-track embedding cache: re-embeds only every EMBED_REFRESH_FRAMES frames
- 10 % spatial padding when cropping the bounding box
- L2-normalised 512-dim output vectors (cosine similarity friendly)
- Batch embedding for efficiency when multiple objects exist on a frame
"""

from __future__ import annotations

import threading
from typing import Optional

import numpy as np
from loguru import logger
from PIL import Image

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_EMBED_DIM: int = 512  # CLIP ViT-B/32 output dimensionality
_PADDING_RATIO: float = 0.10  # 10 % padding around bbox
_EMBED_REFRESH_FRAMES: int = 30  # re-embed every N pipeline frames


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _crop_with_padding(
    frame: np.ndarray,
    bbox_pixels: tuple[int, int, int, int],
    padding: float = _PADDING_RATIO,
) -> Optional[np.ndarray]:
    """
    Crop *frame* to *bbox_pixels* (x1,y1,x2,y2) with proportional padding.
    Returns a BGR uint8 array, or None if the resulting crop is degenerate.
    """
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = bbox_pixels

    bw = x2 - x1
    bh = y2 - y1
    if bw <= 0 or bh <= 0:
        return None

    pad_x = int(bw * padding)
    pad_y = int(bh * padding)

    cx1 = max(0, x1 - pad_x)
    cy1 = max(0, y1 - pad_y)
    cx2 = min(w, x2 + pad_x)
    cy2 = min(h, y2 + pad_y)

    crop = frame[cy1:cy2, cx1:cx2]
    if crop.size == 0:
        return None
    return crop


def _l2_normalise(vec: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(vec)
    if norm < 1e-10:
        return vec
    return vec / norm


# ---------------------------------------------------------------------------
# Cache entry
# ---------------------------------------------------------------------------

class _CacheEntry:
    __slots__ = ("embedding", "last_frame")

    def __init__(self, embedding: np.ndarray, frame_number: int) -> None:
        self.embedding = embedding
        self.last_frame = frame_number


# ---------------------------------------------------------------------------
# Embedder
# ---------------------------------------------------------------------------

class ObjectEmbedder:
    """
    Compute CLIP embeddings for object crops extracted from video frames.

    Parameters
    ----------
    model_name:
        HuggingFace model identifier, e.g. ``"openai/clip-vit-base-patch32"``.
    device:
        ``"cpu"`` or ``"cuda"``.
    """

    def __init__(
        self,
        model_name: str = "openai/clip-vit-base-patch32",
        device: str = "cpu",
    ) -> None:
        self._model_name = model_name
        self._device = device

        # Lazy-loaded CLIP components
        self._model = None
        self._processor = None
        self._load_lock = threading.Lock()
        self._loaded = False

        # Per-track embedding cache: {track_id -> _CacheEntry}
        self._cache: dict[int, _CacheEntry] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def embed(
        self,
        frame: np.ndarray,
        bbox_pixels: tuple[int, int, int, int],
        track_id: Optional[int] = None,
        frame_number: int = 0,
    ) -> np.ndarray:
        """
        Return the L2-normalised CLIP embedding for the crop identified by
        *bbox_pixels*.

        If *track_id* is provided the result is cached and refreshed only
        every :py:data:`_EMBED_REFRESH_FRAMES` frames.

        Returns a zero vector of shape (512,) on failure.
        """
        # Cache hit?
        if track_id is not None:
            entry = self._cache.get(track_id)
            if entry is not None:
                if frame_number - entry.last_frame < _EMBED_REFRESH_FRAMES:
                    return entry.embedding

        crop = _crop_with_padding(frame, bbox_pixels)
        if crop is None:
            logger.warning(
                "ObjectEmbedder.embed(): degenerate bbox {}, returning zero vector",
                bbox_pixels,
            )
            return np.zeros(_EMBED_DIM, dtype=np.float32)

        embedding = self._embed_crop(crop)

        # Cache result
        if track_id is not None:
            self._cache[track_id] = _CacheEntry(embedding, frame_number)

        return embedding

    def batch_embed(
        self,
        crops: list[np.ndarray],
    ) -> list[np.ndarray]:
        """
        Embed a batch of pre-cropped BGR images.

        Empty or None entries are replaced with zero vectors.
        """
        if not crops:
            return []

        valid_crops: list[np.ndarray] = []
        valid_indices: list[int] = []

        for i, crop in enumerate(crops):
            if crop is not None and crop.size > 0:
                valid_crops.append(crop)
                valid_indices.append(i)

        results: list[np.ndarray] = [
            np.zeros(_EMBED_DIM, dtype=np.float32) for _ in crops
        ]

        if not valid_crops:
            return results

        self._ensure_loaded()
        pil_images = [Image.fromarray(c[:, :, ::-1]) for c in valid_crops]  # BGR→RGB

        try:
            import torch

            inputs = self._processor(images=pil_images, return_tensors="pt", padding=True)
            inputs = {k: v.to(self._device) for k, v in inputs.items()}
            with torch.no_grad():
                features = self._model.get_image_features(**inputs)
            embeddings_np = features.cpu().numpy().astype(np.float32)
            for batch_idx, orig_idx in enumerate(valid_indices):
                results[orig_idx] = _l2_normalise(embeddings_np[batch_idx])
        except Exception as exc:  # noqa: BLE001
            logger.error("ObjectEmbedder.batch_embed(): inference failed: {}", exc)

        return results

    def evict_track(self, track_id: int) -> None:
        """Remove a cached embedding when a track is terminated."""
        self._cache.pop(track_id, None)

    def evict_stale(self, active_track_ids: set[int]) -> None:
        """Remove cache entries for tracks that are no longer active."""
        stale = [tid for tid in self._cache if tid not in active_track_ids]
        for tid in stale:
            del self._cache[tid]

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._load_lock:
            if self._loaded:
                return
            logger.info(
                "ObjectEmbedder: loading CLIP model '{}' on device '{}'",
                self._model_name,
                self._device,
            )
            try:
                from transformers import CLIPModel, CLIPProcessor

                self._processor = CLIPProcessor.from_pretrained(self._model_name)
                self._model = CLIPModel.from_pretrained(self._model_name)
                self._model.to(self._device)
                self._model.eval()
                self._loaded = True
                logger.info("ObjectEmbedder: CLIP model loaded successfully")
            except Exception as exc:
                logger.critical(
                    "ObjectEmbedder: failed to load CLIP model '{}': {}",
                    self._model_name,
                    exc,
                )
                raise

    def _embed_crop(self, crop: np.ndarray) -> np.ndarray:
        """Embed a single BGR crop.  Returns zero vector on failure."""
        self._ensure_loaded()
        pil_image = Image.fromarray(crop[:, :, ::-1])  # BGR → RGB

        try:
            import torch

            inputs = self._processor(images=pil_image, return_tensors="pt")
            inputs = {k: v.to(self._device) for k, v in inputs.items()}
            with torch.no_grad():
                features = self._model.get_image_features(**inputs)
            vec = features.cpu().numpy()[0].astype(np.float32)
            return _l2_normalise(vec)
        except Exception as exc:  # noqa: BLE001
            logger.error("ObjectEmbedder._embed_crop(): inference error: {}", exc)
            return np.zeros(_EMBED_DIM, dtype=np.float32)
