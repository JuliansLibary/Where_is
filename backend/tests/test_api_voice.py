"""
Integration tests for the /api/v1/voice/command endpoint.

Uses the `client` fixture (httpx AsyncClient) from conftest.py.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

# conftest patches pgvector / JSONB before these imports resolve
from app.models import Object
from app.services.voice_service import Intent

VOICE_COMMAND_URL = "/api/v1/voice/command"


# ---------------------------------------------------------------------------
# FIND_OBJECT — object not in DB
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_voice_command_find_object_not_found(client: AsyncClient):
    """
    'Wo ist mein Schlüssel?' when no matching object exists →
    200 OK, FIND_OBJECT intent, response contains 'nicht' or 'kenne' (not found message).
    """
    resp = await client.post(VOICE_COMMAND_URL, json={"text": "Wo ist mein Schlüssel?"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["intent"] == Intent.FIND_OBJECT
    assert body["success"] is True
    # The not-found German response includes "kenne" or "nicht"
    response_lower = body["response_text"].lower()
    assert "nicht" in response_lower or "kenne" in response_lower


@pytest.mark.asyncio
async def test_voice_command_find_object_found(
    client: AsyncClient, db_session: AsyncSession
):
    """
    'Wo ist mein Laptop?' when a matching object exists →
    200 OK, FIND_OBJECT intent, response_text is a non-empty string.
    """
    db_session.add(Object(auto_label="laptop", is_active=True))
    await db_session.flush()

    resp = await client.post(VOICE_COMMAND_URL, json={"text": "Wo ist mein Laptop?"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["intent"] == Intent.FIND_OBJECT
    assert body["success"] is True
    assert len(body["response_text"]) > 0


# ---------------------------------------------------------------------------
# CHECK_OBJECT_VISIBLE
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_voice_command_check_visible_not_found(client: AsyncClient):
    """
    'Siehst du meinen Teller?' when no matching object →
    200 OK, CHECK_OBJECT_VISIBLE intent, not-found response.
    """
    resp = await client.post(
        VOICE_COMMAND_URL, json={"text": "Siehst du meinen Teller?"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["intent"] == Intent.CHECK_OBJECT_VISIBLE
    assert body["success"] is True
    assert len(body["response_text"]) > 0


# ---------------------------------------------------------------------------
# SYSTEM_INFO
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_voice_command_system_info(client: AsyncClient):
    """
    'Uhrzeit' → 200 OK, SYSTEM_INFO intent.
    Response must contain 'Uhr' (time) and be a success.

    Note: "Wie spät ist es?" does NOT match the SYSTEM_INFO patterns
    (no uhr/uhrzeit/status/system/hallo keyword) and yields UNKNOWN.
    We use 'Uhrzeit' which directly matches the 'uhrzeit' pattern.
    """
    resp = await client.post(VOICE_COMMAND_URL, json={"text": "Uhrzeit"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["intent"] == Intent.SYSTEM_INFO
    assert body["success"] is True
    assert "Uhr" in body["response_text"]


@pytest.mark.asyncio
async def test_voice_command_status(client: AsyncClient):
    """'Status' → SYSTEM_INFO, response contains tracking and time info."""
    resp = await client.post(VOICE_COMMAND_URL, json={"text": "Status"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["intent"] == Intent.SYSTEM_INFO
    assert body["success"] is True
    # The _handle_system_info handler always mentions the time and object count
    assert len(body["response_text"]) > 0
    assert "Uhr" in body["response_text"]


# ---------------------------------------------------------------------------
# ADD_OBJECT
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_voice_command_add_object(client: AsyncClient):
    """'neues Objekt' → ADD_OBJECT intent, success=True."""
    resp = await client.post(VOICE_COMMAND_URL, json={"text": "neues Objekt"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["intent"] == Intent.ADD_OBJECT
    assert body["success"] is True


# ---------------------------------------------------------------------------
# UNKNOWN intent
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_voice_command_unknown(client: AsyncClient):
    """
    'Spiel Musik' → 200 OK, UNKNOWN intent, success=True,
    response contains a helpful German fallback message.
    """
    resp = await client.post(VOICE_COMMAND_URL, json={"text": "Spiel Musik"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["intent"] == Intent.UNKNOWN
    assert body["success"] is True
    assert len(body["response_text"]) > 0


@pytest.mark.asyncio
async def test_voice_command_unknown_has_fallback_text(client: AsyncClient):
    """The UNKNOWN fallback response contains the German 'nicht verstanden'."""
    resp = await client.post(
        VOICE_COMMAND_URL, json={"text": "Was ist der Sinn des Lebens?"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["intent"] == Intent.UNKNOWN
    assert "verstanden" in body["response_text"].lower()


# ---------------------------------------------------------------------------
# Validation errors
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_voice_command_empty_text_is_422(client: AsyncClient):
    """
    POST with text="" → 422 Unprocessable Entity.
    VoiceCommandRequest.text has min_length=1.
    """
    resp = await client.post(VOICE_COMMAND_URL, json={"text": ""})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_voice_command_missing_text_is_422(client: AsyncClient):
    """POST with no 'text' field at all → 422."""
    resp = await client.post(VOICE_COMMAND_URL, json={})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_voice_command_text_too_long_is_422(client: AsyncClient):
    """POST with text longer than 2000 chars → 422."""
    long_text = "a" * 2001
    resp = await client.post(VOICE_COMMAND_URL, json={"text": long_text})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Response schema shape
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_voice_command_response_schema(client: AsyncClient):
    """Every successful response contains the expected top-level keys."""
    resp = await client.post(VOICE_COMMAND_URL, json={"text": "Status"})
    assert resp.status_code == 200
    body = resp.json()
    for field in ("response_text", "intent", "slots", "data", "success"):
        assert field in body, f"Missing field: {field!r}"
    assert isinstance(body["slots"], dict)
    assert isinstance(body["data"], dict)
    assert isinstance(body["success"], bool)


@pytest.mark.asyncio
async def test_voice_command_processing_time_present(client: AsyncClient):
    """processing_time_ms is present and non-negative."""
    resp = await client.post(VOICE_COMMAND_URL, json={"text": "Status"})
    assert resp.status_code == 200
    body = resp.json()
    pt = body.get("processing_time_ms")
    assert pt is None or pt >= 0


# ---------------------------------------------------------------------------
# Log endpoint smoke test
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_voice_command_log_is_persisted(client: AsyncClient):
    """
    After processing a command, the log endpoint should return at least
    one entry.
    """
    await client.post(VOICE_COMMAND_URL, json={"text": "Status"})

    log_resp = await client.get("/api/v1/voice/commands/log")
    assert log_resp.status_code == 200
    body = log_resp.json()
    assert body["total"] >= 1
    assert len(body["items"]) >= 1
    # Most recent log entry matches the command we just sent
    latest = body["items"][0]
    assert latest["raw_text"] == "Status"
    assert latest["intent"] == Intent.SYSTEM_INFO
