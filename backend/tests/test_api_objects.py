"""
Integration tests for the /api/v1/objects REST endpoints.

Uses the `client` fixture (httpx AsyncClient) from conftest.py, which
wraps the FastAPI app with a test SQLite session injected via dependency
override.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

# conftest patches pgvector / JSONB before these imports resolve
from app.models import Object, ObjectObservation

OBJECTS_URL = "/api/v1/objects"


# ---------------------------------------------------------------------------
# GET /api/v1/objects  — list
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_objects_empty(client: AsyncClient):
    """Empty database → 200 with empty items list."""
    resp = await client.get(OBJECTS_URL)
    assert resp.status_code == 200
    body = resp.json()
    assert body["items"] == []
    assert body["total"] == 0
    assert body["page"] == 1


@pytest.mark.asyncio
async def test_list_objects_returns_active_objects(
    client: AsyncClient, db_session: AsyncSession
):
    """Active objects appear in the list."""
    db_session.add(Object(auto_label="cup", is_active=True))
    db_session.add(Object(auto_label="plate", is_active=True))
    await db_session.flush()

    resp = await client.get(OBJECTS_URL)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    labels = [item["auto_label"] for item in body["items"]]
    assert "cup" in labels
    assert "plate" in labels


@pytest.mark.asyncio
async def test_list_objects_excludes_inactive_by_default(
    client: AsyncClient, db_session: AsyncSession
):
    """Inactive objects are excluded unless include_inactive=true."""
    db_session.add(Object(auto_label="visible", is_active=True))
    db_session.add(Object(auto_label="hidden", is_active=False))
    await db_session.flush()

    resp = await client.get(OBJECTS_URL)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["auto_label"] == "visible"


@pytest.mark.asyncio
async def test_list_objects_include_inactive(
    client: AsyncClient, db_session: AsyncSession
):
    """include_inactive=true returns both active and inactive objects."""
    db_session.add(Object(auto_label="active", is_active=True))
    db_session.add(Object(auto_label="inactive", is_active=False))
    await db_session.flush()

    resp = await client.get(OBJECTS_URL, params={"include_inactive": "true"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2


# ---------------------------------------------------------------------------
# POST /api/v1/objects  — create
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_object_valid(client: AsyncClient):
    """POST with valid data → 201 with the created object in the response."""
    payload = {"auto_label": "bottle", "user_name": "Meine Flasche"}
    resp = await client.post(OBJECTS_URL, json=payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["auto_label"] == "bottle"
    assert body["user_name"] == "Meine Flasche"
    assert body["is_active"] is True
    assert "id" in body
    # id should be a valid UUID string
    uuid.UUID(body["id"])


@pytest.mark.asyncio
async def test_create_object_minimal(client: AsyncClient):
    """POST with only auto_label (no user_name) → 201."""
    payload = {"auto_label": "glass"}
    resp = await client.post(OBJECTS_URL, json=payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["auto_label"] == "glass"
    assert body["user_name"] is None


@pytest.mark.asyncio
async def test_create_object_with_track_id(client: AsyncClient):
    """POST with a track_id is accepted and stored."""
    payload = {"auto_label": "key", "track_id": "tracker-42"}
    resp = await client.post(OBJECTS_URL, json=payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["track_id"] == "tracker-42"


# ---------------------------------------------------------------------------
# GET /api/v1/objects/{id}  — get by ID
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_object_by_id(client: AsyncClient):
    """Create then GET by ID → 200 with matching data."""
    create_resp = await client.post(OBJECTS_URL, json={"auto_label": "mug"})
    assert create_resp.status_code == 201
    obj_id = create_resp.json()["id"]

    resp = await client.get(f"{OBJECTS_URL}/{obj_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == obj_id
    assert body["auto_label"] == "mug"
    # ObjectDetail includes extra fields
    assert "embedding_count" in body
    assert "observation_count" in body
    assert "is_currently_visible" in body


@pytest.mark.asyncio
async def test_get_object_not_found(client: AsyncClient):
    """GET with a non-existent UUID → 404."""
    fake_id = str(uuid.uuid4())
    resp = await client.get(f"{OBJECTS_URL}/{fake_id}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_object_invalid_uuid(client: AsyncClient):
    """GET with a malformed UUID → 422 unprocessable entity."""
    resp = await client.get(f"{OBJECTS_URL}/not-a-uuid")
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# PUT /api/v1/objects/{id}  — update
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_update_object_user_name(client: AsyncClient):
    """PUT with a new user_name → 200, name updated in response."""
    create_resp = await client.post(OBJECTS_URL, json={"auto_label": "fork"})
    obj_id = create_resp.json()["id"]

    resp = await client.put(
        f"{OBJECTS_URL}/{obj_id}", json={"user_name": "Meine Gabel"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["user_name"] == "Meine Gabel"
    assert body["id"] == obj_id


@pytest.mark.asyncio
async def test_update_object_not_found(client: AsyncClient):
    """PUT on a non-existent ID → 404."""
    fake_id = str(uuid.uuid4())
    resp = await client.put(f"{OBJECTS_URL}/{fake_id}", json={"user_name": "Ghost"})
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_object_no_fields_is_422(client: AsyncClient):
    """PUT with an empty body (no fields) → 422."""
    create_resp = await client.post(OBJECTS_URL, json={"auto_label": "spoon"})
    obj_id = create_resp.json()["id"]

    resp = await client.put(f"{OBJECTS_URL}/{obj_id}", json={})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# DELETE /api/v1/objects/{id}  — soft delete
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_delete_object_soft(client: AsyncClient, db_session: AsyncSession):
    """DELETE → 204, object is still in DB but is_active=False."""
    create_resp = await client.post(OBJECTS_URL, json={"auto_label": "knife"})
    assert create_resp.status_code == 201
    obj_id = create_resp.json()["id"]

    del_resp = await client.delete(f"{OBJECTS_URL}/{obj_id}")
    assert del_resp.status_code == 204

    # The object no longer appears in default list (active only)
    list_resp = await client.get(OBJECTS_URL)
    ids_in_list = [item["id"] for item in list_resp.json()["items"]]
    assert obj_id not in ids_in_list

    # But it appears when include_inactive=true
    list_inactive = await client.get(
        OBJECTS_URL, params={"include_inactive": "true"}
    )
    ids_with_inactive = [item["id"] for item in list_inactive.json()["items"]]
    assert obj_id in ids_with_inactive


@pytest.mark.asyncio
async def test_delete_object_not_found(client: AsyncClient):
    """DELETE on a non-existent ID → 404."""
    fake_id = str(uuid.uuid4())
    resp = await client.delete(f"{OBJECTS_URL}/{fake_id}")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /api/v1/objects?visible_only=true  — filter by visibility
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_objects_filter_visible_only(
    client: AsyncClient, db_session: AsyncSession
):
    """visible_only=true returns only objects with a recent observation."""
    obj_visible = Object(auto_label="visible_obj", is_active=True)
    obj_hidden = Object(auto_label="hidden_obj", is_active=True)
    db_session.add_all([obj_visible, obj_hidden])
    await db_session.flush()

    # Add a fresh observation only for obj_visible
    recent_obs = ObjectObservation(
        object_id=obj_visible.id,
        timestamp=datetime.now(timezone.utc) - timedelta(seconds=5),
    )
    db_session.add(recent_obs)
    await db_session.flush()

    resp = await client.get(OBJECTS_URL, params={"visible_only": "true"})
    assert resp.status_code == 200
    body = resp.json()
    returned_labels = [item["auto_label"] for item in body["items"]]
    assert "visible_obj" in returned_labels
    assert "hidden_obj" not in returned_labels


# ---------------------------------------------------------------------------
# GET /api/v1/objects?search=  — search
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_objects_search(client: AsyncClient):
    """search parameter filters results by name substring."""
    await client.post(OBJECTS_URL, json={"auto_label": "laptop"})
    await client.post(OBJECTS_URL, json={"auto_label": "cup"})
    await client.post(OBJECTS_URL, json={"auto_label": "laptop_bag"})

    resp = await client.get(OBJECTS_URL, params={"search": "laptop"})
    assert resp.status_code == 200
    body = resp.json()
    labels = [item["auto_label"] for item in body["items"]]
    assert "laptop" in labels
    assert "laptop_bag" in labels
    assert "cup" not in labels


# ---------------------------------------------------------------------------
# POST /api/v1/objects/{id}/name  — set user name
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_set_object_name(client: AsyncClient):
    """POST /{id}/name assigns a user_name."""
    create_resp = await client.post(OBJECTS_URL, json={"auto_label": "bowl"})
    obj_id = create_resp.json()["id"]

    resp = await client.post(
        f"{OBJECTS_URL}/{obj_id}/name",
        json={"user_name": "Meine Schüssel"},
    )
    assert resp.status_code == 200
    assert resp.json()["user_name"] == "Meine Schüssel"


@pytest.mark.asyncio
async def test_set_object_name_not_found(client: AsyncClient):
    """POST /{nonexistent}/name → 404."""
    resp = await client.post(
        f"{OBJECTS_URL}/{uuid.uuid4()}/name",
        json={"user_name": "Ghost"},
    )
    assert resp.status_code == 404
