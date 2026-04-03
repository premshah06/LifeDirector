import asyncio
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from lifedirector.database import Base, get_db
from lifedirector.main import app

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)

    # Mirror the same pragmas from database.py so FK cascades and
    # CHECK constraints fire identically in tests
    @event.listens_for(engine.sync_engine, "connect")
    def set_pragmas(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """
    Each test gets a fresh transaction that is always rolled back,
    so tests are fully isolated even though they share one in-memory DB.
    """
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    AsyncClient with:
    - DB dependency overridden to the test session
    - A spoofed client IP so slowapi rate-limiting works correctly
    """
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-Forwarded-For": "127.0.0.1"},
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def unique_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    Client with a unique IP per fixture instance — used for rate-limit tests
    so each test starts with a clean rate-limit slate.
    """
    import uuid

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    unique_ip = f"10.0.{uuid.uuid4().int % 256}.{uuid.uuid4().int % 256}"

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-Forwarded-For": unique_ip},
    ) as ac:
        yield ac

    app.dependency_overrides.clear()
