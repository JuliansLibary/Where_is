"""
Tests for app/services/object_service.py.

Each test uses the db_session fixture from conftest.py, which provides an
AsyncSession backed by an in-memory SQLite database that is rolled back after
every test for full isolation.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

# conftest patches pgvector / JSONB before these imports resolve
from app.models import Object, ObjectObservation
from app.services import object_service


# ---------------------------------------------------------------------------
# find_object_by_name
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_find_object_by_name_exact(db_session: AsyncSession):
    """Exact name match (case-insensitive) returns the right object."""
    obj = Object(user_name="Julians Schlüssel", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    found = await object_service.find_object_by_name(db_session, "Julians Schlüssel")
    assert found is not None
    assert found.id == obj.id
    assert found.user_name == "Julians Schlüssel"


@pytest.mark.asyncio
async def test_find_object_by_name_case_insensitive(db_session: AsyncSession):
    """Name lookup is case-insensitive."""
    obj = Object(user_name="Laptop", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    found = await object_service.find_object_by_name(db_session, "laptop")
    assert found is not None
    assert found.id == obj.id


@pytest.mark.asyncio
async def test_find_object_by_name_auto_label(db_session: AsyncSession):
    """auto_label is also searched when user_name is absent."""
    obj = Object(auto_label="cup", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    found = await object_service.find_object_by_name(db_session, "cup")
    assert found is not None
    assert found.id == obj.id


@pytest.mark.asyncio
async def test_find_object_by_name_partial(db_session: AsyncSession):
    """Partial (prefix / substring) match still returns the object."""
    obj = Object(user_name="Julians Schlüssel", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    # prefix match
    found = await object_service.find_object_by_name(db_session, "Julians")
    assert found is not None
    assert found.id == obj.id


@pytest.mark.asyncio
async def test_find_object_by_name_substring(db_session: AsyncSession):
    """Substring match in the middle of the name returns the object."""
    obj = Object(user_name="Mein roter Laptop", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    found = await object_service.find_object_by_name(db_session, "roter")
    assert found is not None
    assert found.id == obj.id


@pytest.mark.asyncio
async def test_find_object_by_name_not_found(db_session: AsyncSession):
    """Searching for a nonexistent name returns None."""
    result = await object_service.find_object_by_name(db_session, "nonexistent_xyz_object")
    assert result is None


@pytest.mark.asyncio
async def test_find_object_by_name_inactive_not_returned(db_session: AsyncSession):
    """Inactive objects are excluded from find_object_by_name results."""
    obj = Object(user_name="OldThing", is_active=False)
    db_session.add(obj)
    await db_session.flush()

    result = await object_service.find_object_by_name(db_session, "OldThing")
    assert result is None


# ---------------------------------------------------------------------------
# is_currently_visible
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_is_currently_visible_true(db_session: AsyncSession):
    """Object with a recent observation (< threshold) is visible."""
    obj = Object(auto_label="cup", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    # Observation timestamped 10 seconds ago — well within the 30 s threshold
    recent_ts = datetime.now(timezone.utc) - timedelta(seconds=10)
    obs = ObjectObservation(
        object_id=obj.id,
        timestamp=recent_ts,
    )
    db_session.add(obs)
    await db_session.flush()

    visible = await object_service.is_currently_visible(db_session, obj.id)
    assert visible is True


@pytest.mark.asyncio
async def test_is_currently_visible_false(db_session: AsyncSession):
    """Object whose most recent observation is older than threshold is not visible."""
    obj = Object(auto_label="bottle", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    old_ts = datetime.now(timezone.utc) - timedelta(seconds=120)
    obs = ObjectObservation(
        object_id=obj.id,
        timestamp=old_ts,
    )
    db_session.add(obs)
    await db_session.flush()

    visible = await object_service.is_currently_visible(db_session, obj.id)
    assert visible is False


@pytest.mark.asyncio
async def test_is_currently_visible_no_observation(db_session: AsyncSession):
    """Object with no observations at all is not visible."""
    obj = Object(auto_label="chair", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    visible = await object_service.is_currently_visible(db_session, obj.id)
    assert visible is False


# ---------------------------------------------------------------------------
# get_all_objects
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_all_objects_returns_active_only_by_default(db_session: AsyncSession):
    """With include_inactive=False (default), only active objects are returned."""
    obj_a = Object(auto_label="active_1", is_active=True)
    obj_b = Object(auto_label="active_2", is_active=True)
    obj_c = Object(auto_label="inactive_1", is_active=False)
    db_session.add_all([obj_a, obj_b, obj_c])
    await db_session.flush()

    objects, total = await object_service.get_all_objects(db_session)
    active_ids = {o.id for o in objects}

    assert total == 2
    assert obj_a.id in active_ids
    assert obj_b.id in active_ids
    assert obj_c.id not in active_ids


@pytest.mark.asyncio
async def test_get_all_objects_include_inactive(db_session: AsyncSession):
    """With include_inactive=True, both active and inactive objects are returned."""
    obj_a = Object(auto_label="active_x", is_active=True)
    obj_b = Object(auto_label="inactive_x", is_active=False)
    db_session.add_all([obj_a, obj_b])
    await db_session.flush()

    objects, total = await object_service.get_all_objects(
        db_session, include_inactive=True
    )
    all_ids = {o.id for o in objects}

    assert total == 2
    assert obj_a.id in all_ids
    assert obj_b.id in all_ids


@pytest.mark.asyncio
async def test_get_all_objects_empty_db(db_session: AsyncSession):
    """Empty database returns an empty list and total=0."""
    objects, total = await object_service.get_all_objects(db_session)
    assert objects == []
    assert total == 0


@pytest.mark.asyncio
async def test_get_all_objects_pagination(db_session: AsyncSession):
    """skip and limit parameters control the returned slice."""
    for i in range(5):
        db_session.add(Object(auto_label=f"obj_{i}", is_active=True))
    await db_session.flush()

    objects, total = await object_service.get_all_objects(db_session, skip=0, limit=2)
    assert total == 5
    assert len(objects) == 2


# ---------------------------------------------------------------------------
# search_objects
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_objects_by_label(db_session: AsyncSession):
    """search_objects returns objects whose auto_label contains the query."""
    db_session.add(Object(auto_label="laptop", is_active=True))
    db_session.add(Object(auto_label="cup", is_active=True))
    db_session.add(Object(auto_label="laptop_bag", is_active=True))
    await db_session.flush()

    results = await object_service.search_objects(db_session, "laptop")
    labels = [r.auto_label for r in results]

    assert "laptop" in labels
    assert "laptop_bag" in labels
    assert "cup" not in labels


@pytest.mark.asyncio
async def test_search_objects_by_user_name(db_session: AsyncSession):
    """search_objects also searches user_name."""
    db_session.add(Object(user_name="Julians Schlüssel", is_active=True))
    db_session.add(Object(user_name="Marias Brille", is_active=True))
    await db_session.flush()

    results = await object_service.search_objects(db_session, "julian")
    assert len(results) == 1
    assert results[0].user_name == "Julians Schlüssel"


@pytest.mark.asyncio
async def test_search_objects_no_match(db_session: AsyncSession):
    """search_objects returns empty list when nothing matches."""
    db_session.add(Object(auto_label="cup", is_active=True))
    await db_session.flush()

    results = await object_service.search_objects(db_session, "xyzzy_no_match")
    assert results == []


@pytest.mark.asyncio
async def test_search_objects_excludes_inactive_by_default(db_session: AsyncSession):
    """Inactive objects are excluded from search results by default."""
    db_session.add(Object(auto_label="ghost", is_active=False))
    await db_session.flush()

    results = await object_service.search_objects(db_session, "ghost")
    assert results == []


# ---------------------------------------------------------------------------
# get_last_observation
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_last_observation_returns_most_recent(db_session: AsyncSession):
    """get_last_observation returns the observation with the latest timestamp."""
    obj = Object(auto_label="mug", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    old_ts = datetime.now(timezone.utc) - timedelta(minutes=10)
    recent_ts = datetime.now(timezone.utc) - timedelta(seconds=5)

    obs_old = ObjectObservation(object_id=obj.id, timestamp=old_ts)
    obs_new = ObjectObservation(object_id=obj.id, timestamp=recent_ts)
    db_session.add_all([obs_old, obs_new])
    await db_session.flush()

    last = await object_service.get_last_observation(db_session, obj.id)
    assert last is not None
    assert last.id == obs_new.id


@pytest.mark.asyncio
async def test_get_last_observation_none_when_no_observations(db_session: AsyncSession):
    """Returns None when the object has never been observed."""
    obj = Object(auto_label="phantom", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    result = await object_service.get_last_observation(db_session, obj.id)
    assert result is None


# ---------------------------------------------------------------------------
# create_object / update_object / soft_delete_object
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_object(db_session: AsyncSession):
    """create_object persists a new Object and returns it with an ID."""
    obj = await object_service.create_object(
        db_session, {"auto_label": "plate", "is_active": True}
    )
    assert obj.id is not None
    assert obj.auto_label == "plate"
    assert obj.is_active is True


@pytest.mark.asyncio
async def test_update_object_user_name(db_session: AsyncSession):
    """update_object correctly updates the user_name field."""
    obj = Object(auto_label="thing", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    updated = await object_service.update_object(
        db_session, obj.id, {"user_name": "Meine Tasse"}
    )
    assert updated is not None
    assert updated.user_name == "Meine Tasse"


@pytest.mark.asyncio
async def test_update_object_not_found_returns_none(db_session: AsyncSession):
    """update_object returns None for a nonexistent ID."""
    result = await object_service.update_object(
        db_session, uuid.uuid4(), {"user_name": "Ghost"}
    )
    assert result is None


@pytest.mark.asyncio
async def test_soft_delete_object(db_session: AsyncSession):
    """soft_delete_object sets is_active=False but keeps the row."""
    obj = Object(auto_label="to_delete", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    deleted = await object_service.soft_delete_object(db_session, obj.id)
    assert deleted is not None
    assert deleted.is_active is False

    # The row still exists in the DB
    fetched = await object_service.get_object_by_id(db_session, obj.id)
    assert fetched is not None
    assert fetched.is_active is False


@pytest.mark.asyncio
async def test_soft_delete_nonexistent_returns_none(db_session: AsyncSession):
    """soft_delete_object returns None for a nonexistent ID."""
    result = await object_service.soft_delete_object(db_session, uuid.uuid4())
    assert result is None


# ---------------------------------------------------------------------------
# name_object
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_name_object_assigns_user_name(db_session: AsyncSession):
    """name_object sets user_name on an existing object."""
    obj = Object(auto_label="cup", is_active=True)
    db_session.add(obj)
    await db_session.flush()

    named = await object_service.name_object(db_session, obj.id, "Julians Tasse")
    assert named.user_name == "Julians Tasse"


@pytest.mark.asyncio
async def test_name_object_not_found_raises(db_session: AsyncSession):
    """name_object raises ValueError for a nonexistent object ID."""
    with pytest.raises(ValueError, match="not found"):
        await object_service.name_object(db_session, uuid.uuid4(), "Ghost")
