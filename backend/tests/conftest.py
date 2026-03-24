"""
Pytest configuration and shared fixtures for the Where_is backend test suite.

SQLite compatibility strategy
------------------------------
The production models use PostgreSQL-specific types that SQLite does not
understand:
  - pgvector.sqlalchemy.Vector  (for embeddings)
  - sqlalchemy.dialects.postgresql.UUID
  - sqlalchemy.dialects.postgresql.JSONB

We patch these with neutral SQLAlchemy types **before** any app module is
imported so that ``Base.metadata.create_all`` generates SQLite-compatible DDL.

Lifespan suppression strategy
-------------------------------
The FastAPI app's lifespan handler tries to connect to the production Postgres
database on startup.  We replace the app-level ``engine`` and ``SessionLocal``
with the test SQLite equivalents *before* the lifespan fires, so that the
startup code operates against our in-memory database.
"""

from __future__ import annotations

import asyncio
import sys
import types
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import JSON, String, Text, event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# ---------------------------------------------------------------------------
# 1. Patch PostgreSQL-specific types BEFORE importing any app module
# ---------------------------------------------------------------------------

# --- pgvector stub ---
_pgvector_sqlalchemy_mod = types.ModuleType("pgvector.sqlalchemy")
_pgvector_sqlalchemy_mod.Vector = lambda dim: Text()  # type: ignore[attr-defined]

_pgvector_mod = types.ModuleType("pgvector")
_pgvector_mod.sqlalchemy = _pgvector_sqlalchemy_mod  # type: ignore[attr-defined]

sys.modules.setdefault("pgvector", _pgvector_mod)
sys.modules.setdefault("pgvector.sqlalchemy", _pgvector_sqlalchemy_mod)

# --- postgresql dialect stubs ---
import sqlalchemy.dialects.postgresql as _pg_dialect  # noqa: E402


class _SQLiteUUID(String):
    """Drop-in for postgresql.UUID(as_uuid=True) that stores as String(36)."""

    def __init__(self, as_uuid: bool = False, **kw):
        super().__init__(length=36, **kw)

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        try:
            return uuid.UUID(str(value))
        except (ValueError, AttributeError):
            return value


_pg_dialect.UUID = _SQLiteUUID  # type: ignore[attr-defined]
_pg_dialect.JSONB = JSON  # type: ignore[attr-defined]

# ---------------------------------------------------------------------------
# 2. Now it is safe to import app modules
# ---------------------------------------------------------------------------

from app.database import Base, get_db  # noqa: E402
from app.models import Category, Camera, Object, ObjectObservation  # noqa: E402

# ---------------------------------------------------------------------------
# 3. Shared in-memory SQLite URL
# ---------------------------------------------------------------------------

TEST_DATABASE_URL = "sqlite+aiosqlite:///file:testdb?mode=memory&cache=shared&uri=true"


# ---------------------------------------------------------------------------
# 4. Event loop fixture (session-scoped)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def event_loop():
    """Single event loop shared by the entire test session."""
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# 5. Shared test engine (session-scoped)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="session")
async def test_engine():
    """
    Create a shared-cache in-memory SQLite engine for the whole session.
    The shared-cache URI lets both the fixture sessions and the app's
    lifespan-overridden engine see the same tables.
    """
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


# ---------------------------------------------------------------------------
# 6. DB session fixture (function-scoped, rolls back after every test)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """
    Yield an AsyncSession that rolls back all changes after each test,
    keeping tests fully isolated.
    """
    TestSessionLocal = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    async with TestSessionLocal() as session:
        try:
            yield session
        finally:
            await session.rollback()
            await session.close()


# ---------------------------------------------------------------------------
# 7. HTTP test client (function-scoped)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def client(test_engine, db_session: AsyncSession):
    """
    Return an httpx AsyncClient that drives the FastAPI app through ASGI.

    Two overrides are applied:
      a) The get_db dependency is replaced with a function that yields the
         test db_session so that all request handlers share the same
         (not-yet-committed, in-flight) session used to set up fixtures.
      b) The app's module-level ``engine`` and ``SessionLocal`` are swapped
         for the test equivalents so that the lifespan startup handler does
         not attempt to connect to Postgres.
    """
    import app.database as _db_module

    # Swap the module-level engine and session factory
    original_engine = _db_module.engine
    original_session_local = _db_module.SessionLocal

    test_session_local = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    _db_module.engine = test_engine
    _db_module.SessionLocal = test_session_local

    from app.main import create_app

    app = create_app()

    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            yield ac
    finally:
        app.dependency_overrides.clear()
        _db_module.engine = original_engine
        _db_module.SessionLocal = original_session_local


# ---------------------------------------------------------------------------
# 8. Sample data fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def sample_category(db_session: AsyncSession) -> Category:
    """Persist and return a Category('Test', '📦')."""
    cat = Category(name="Test", icon="📦")
    db_session.add(cat)
    await db_session.flush()
    return cat


@pytest_asyncio.fixture
async def sample_object(db_session: AsyncSession) -> Object:
    """Persist and return an active Object with auto_label='cup'."""
    obj = Object(auto_label="cup", is_active=True)
    db_session.add(obj)
    await db_session.flush()
    return obj


@pytest_asyncio.fixture
async def sample_camera(db_session: AsyncSession) -> Camera:
    """Persist and return a Camera with name='TestCam', room_name='Wohnzimmer'."""
    cam = Camera(name="TestCam", room_name="Wohnzimmer", is_active=True)
    db_session.add(cam)
    await db_session.flush()
    return cam
