"""
Object service layer.

Handles all business logic related to tracked objects, embeddings, and observations.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

from sqlalchemy import select, func, desc, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models import (
    Object,
    ObjectEmbedding,
    ObjectObservation,
    Camera,
    EmbeddingSourceType,
)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _normalize_embedding(embedding: list[float]) -> list[float]:
    """L2-normalise a vector so cosine similarity == dot product."""
    import numpy as np
    arr = np.asarray(embedding, dtype=np.float32)
    norm = np.linalg.norm(arr)
    if norm == 0:
        return embedding
    return (arr / norm).tolist()


# ── Look-up ──────────────────────────────────────────────────────────────────

async def find_object_by_name(
    db: AsyncSession, name: str
) -> Optional[Object]:
    """
    Case-insensitive fuzzy search across user_name and auto_label.
    Prefers exact match, then prefix, then substring.
    Returns the first (most recently updated) match.
    """
    name_lower = name.strip().lower()

    # Try exact match first (fast path)
    stmt = (
        select(Object)
        .where(
            Object.is_active == True,  # noqa: E712
            or_(
                func.lower(Object.user_name) == name_lower,
                func.lower(Object.auto_label) == name_lower,
            ),
        )
        .order_by(desc(Object.updated_at))
        .limit(1)
    )
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if obj:
        return obj

    # Prefix match
    stmt = (
        select(Object)
        .where(
            Object.is_active == True,  # noqa: E712
            or_(
                func.lower(Object.user_name).like(f"{name_lower}%"),
                func.lower(Object.auto_label).like(f"{name_lower}%"),
            ),
        )
        .order_by(desc(Object.updated_at))
        .limit(1)
    )
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if obj:
        return obj

    # Substring match
    stmt = (
        select(Object)
        .where(
            Object.is_active == True,  # noqa: E712
            or_(
                func.lower(Object.user_name).contains(name_lower),
                func.lower(Object.auto_label).contains(name_lower),
            ),
        )
        .order_by(desc(Object.updated_at))
        .limit(1)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def find_object_by_embedding(
    db: AsyncSession,
    embedding: list[float],
    threshold: float = settings.EMBEDDING_SIMILARITY_THRESHOLD,
) -> Optional[Object]:
    """
    Find the best-matching active object whose primary embedding has cosine
    similarity >= threshold to the supplied embedding.

    Uses pgvector's <=> (cosine distance) operator:  distance = 1 - similarity.
    """
    normalised = _normalize_embedding(embedding)

    # cosine distance = 1 - cosine_similarity  =>  we want distance <= 1 - threshold
    max_distance = 1.0 - threshold

    stmt = (
        select(Object)
        .join(ObjectEmbedding, ObjectEmbedding.object_id == Object.id)
        .where(
            Object.is_active == True,  # noqa: E712
            ObjectEmbedding.is_primary == True,  # noqa: E712
            ObjectEmbedding.embedding.cosine_distance(normalised) <= max_distance,
        )
        .order_by(ObjectEmbedding.embedding.cosine_distance(normalised))
        .limit(1)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_last_observation(
    db: AsyncSession, object_id: uuid.UUID
) -> Optional[ObjectObservation]:
    """Return the most recent observation for an object."""
    stmt = (
        select(ObjectObservation)
        .where(ObjectObservation.object_id == object_id)
        .order_by(desc(ObjectObservation.timestamp))
        .limit(1)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def is_currently_visible(
    db: AsyncSession,
    object_id: uuid.UUID,
    threshold_seconds: int = settings.OBSERVATION_ACTIVE_THRESHOLD_SECONDS,
) -> bool:
    """True if a fresh observation exists within threshold_seconds."""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=threshold_seconds)
    stmt = select(
        select(ObjectObservation)
        .where(
            ObjectObservation.object_id == object_id,
            ObjectObservation.timestamp >= cutoff,
        )
        .exists()
    )
    result = await db.execute(stmt)
    return bool(result.scalar())


# ── Object creation / update ─────────────────────────────────────────────────

async def register_detection(
    db: AsyncSession,
    *,
    track_id: Optional[str],
    embedding: Optional[list[float]],
    bbox: Optional[tuple[float, float, float, float]],
    position: Optional[tuple[float, float]],
    camera_id: Optional[uuid.UUID],
    auto_label: Optional[str],
    confidence: Optional[float],
) -> Object:
    """
    Core pipeline entry point.

    1. Try to find existing object by embedding similarity.
    2. If found, update its track_id and create a new observation.
    3. If not found, create a new Object + primary embedding + observation.

    Returns the Object (new or existing).
    """
    obj: Optional[Object] = None

    # Step 1 – embedding lookup
    if embedding:
        obj = await find_object_by_embedding(db, embedding)

    # Step 2 – track_id lookup (fallback when no embedding match)
    if obj is None and track_id:
        stmt = select(Object).where(
            Object.track_id == track_id,
            Object.is_active == True,  # noqa: E712
        )
        result = await db.execute(stmt)
        obj = result.scalar_one_or_none()

    # Step 3 – create new object
    if obj is None:
        obj = Object(
            auto_label=auto_label,
            track_id=track_id,
        )
        db.add(obj)
        await db.flush()  # get the UUID

        if embedding:
            normalised = _normalize_embedding(embedding)
            emb = ObjectEmbedding(
                object_id=obj.id,
                embedding=normalised,
                source_type=EmbeddingSourceType.auto_detection,
                is_primary=True,
            )
            db.add(emb)
    else:
        # Update track_id if changed
        if track_id and obj.track_id != track_id:
            obj.track_id = track_id
            obj.updated_at = datetime.now(timezone.utc)

    # Step 4 – create observation
    obs = ObjectObservation(
        object_id=obj.id,
        timestamp=datetime.now(timezone.utc),
        position_x=position[0] if position else None,
        position_y=position[1] if position else None,
        bbox_x=bbox[0] if bbox else None,
        bbox_y=bbox[1] if bbox else None,
        bbox_w=bbox[2] if bbox else None,
        bbox_h=bbox[3] if bbox else None,
        confidence=confidence,
        camera_id=camera_id,
    )
    db.add(obs)
    await db.flush()

    return obj


async def name_object(
    db: AsyncSession, object_id: uuid.UUID, user_name: str
) -> Object:
    """Assign a user-given name to an object. Raises ValueError if not found."""
    stmt = select(Object).where(Object.id == object_id)
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if obj is None:
        raise ValueError(f"Object {object_id} not found")
    obj.user_name = user_name.strip()
    obj.updated_at = datetime.now(timezone.utc)
    await db.flush()
    return obj


# ── Query helpers ─────────────────────────────────────────────────────────────

async def get_all_objects(
    db: AsyncSession,
    include_inactive: bool = False,
    category_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
) -> tuple[list[Object], int]:
    """Return paginated list of objects and total count."""
    conditions = []
    if not include_inactive:
        conditions.append(Object.is_active == True)  # noqa: E712
    if category_id is not None:
        conditions.append(Object.category_id == category_id)

    count_stmt = select(func.count()).select_from(Object)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total_result = await db.execute(count_stmt)
    total = total_result.scalar_one()

    stmt = (
        select(Object)
        .options(selectinload(Object.category))
        .order_by(desc(Object.updated_at))
        .offset(skip)
        .limit(limit)
    )
    if conditions:
        stmt = stmt.where(*conditions)

    result = await db.execute(stmt)
    objects = list(result.scalars().all())
    return objects, total


async def search_objects(
    db: AsyncSession,
    query: str,
    include_inactive: bool = False,
    limit: int = 50,
) -> list[Object]:
    """Full text-ish search by user_name and auto_label."""
    q = f"%{query.strip().lower()}%"
    conditions = [
        or_(
            func.lower(Object.user_name).like(q),
            func.lower(Object.auto_label).like(q),
        )
    ]
    if not include_inactive:
        conditions.append(Object.is_active == True)  # noqa: E712

    stmt = (
        select(Object)
        .options(selectinload(Object.category))
        .where(*conditions)
        .order_by(desc(Object.updated_at))
        .limit(limit)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_object_by_id(
    db: AsyncSession, object_id: uuid.UUID
) -> Optional[Object]:
    stmt = (
        select(Object)
        .options(selectinload(Object.category), selectinload(Object.embeddings))
        .where(Object.id == object_id)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_object_observations(
    db: AsyncSession,
    object_id: uuid.UUID,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[ObjectObservation], int]:
    count_stmt = (
        select(func.count())
        .select_from(ObjectObservation)
        .where(ObjectObservation.object_id == object_id)
    )
    total = (await db.execute(count_stmt)).scalar_one()

    stmt = (
        select(ObjectObservation)
        .where(ObjectObservation.object_id == object_id)
        .order_by(desc(ObjectObservation.timestamp))
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all()), total


async def get_recent_observations(
    db: AsyncSession, since_seconds: int = 60, limit: int = 200
) -> list[ObjectObservation]:
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=since_seconds)
    stmt = (
        select(ObjectObservation)
        .options(selectinload(ObjectObservation.object))
        .where(ObjectObservation.timestamp >= cutoff)
        .order_by(desc(ObjectObservation.timestamp))
        .limit(limit)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def soft_delete_object(db: AsyncSession, object_id: uuid.UUID) -> Optional[Object]:
    stmt = select(Object).where(Object.id == object_id)
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if obj is None:
        return None
    obj.is_active = False
    obj.updated_at = datetime.now(timezone.utc)
    await db.flush()
    return obj


async def create_object(db: AsyncSession, data: dict) -> Object:
    obj = Object(**data)
    db.add(obj)
    await db.flush()
    return obj


async def update_object(db: AsyncSession, object_id: uuid.UUID, data: dict) -> Optional[Object]:
    stmt = select(Object).where(Object.id == object_id)
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if obj is None:
        return None
    for key, value in data.items():
        if value is not None or key == "user_name":
            setattr(obj, key, value)
    obj.updated_at = datetime.now(timezone.utc)
    await db.flush()
    return obj
