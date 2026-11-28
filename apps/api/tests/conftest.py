"""API test client against vaaniflow_test only."""

from collections.abc import AsyncIterator
from urllib.parse import urlparse

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.db import SessionLocal, get_session
from app.main import app
from app.security.rate_limit import reset_limits

_TRUNCATE = """
TRUNCATE TABLE
  audit_events,
  rate_buckets,
  app_controls,
  usage_events,
  ws_tickets,
  idempotency_keys,
  session_tags,
  transcript_segments,
  tags,
  sessions,
  refresh_tokens,
  users
RESTART IDENTITY CASCADE
"""


def _guard_test_database(url: str) -> None:
    parsed = urlparse(url)
    name = parsed.path.lstrip("/").split("/", 1)[0]
    if name != "vaaniflow_test":
        raise RuntimeError("Refusing to run API tests outside vaaniflow_test.")
    if parsed.hostname not in {"localhost", "127.0.0.1"}:
        raise RuntimeError("Refusing to run API tests against a non-local database.")


class Api:
    """HTTP client plus a way for tests to arrange rows the routes cannot."""

    def __init__(
        self,
        client: AsyncClient,
        factory: async_sessionmaker[AsyncSession],
    ) -> None:
        self.client = client
        self._factory = factory

    async def execute(self, statement: str, params: dict[str, object] | None = None) -> None:
        async with self._factory() as session:
            await session.execute(text(statement), params or {})
            await session.commit()

    async def scalar(self, statement: str, params: dict[str, object] | None = None) -> object:
        async with self._factory() as session:
            return await session.scalar(text(statement), params or {})


@pytest.fixture
async def api() -> AsyncIterator[Api]:
    settings = get_settings()
    if not settings.database_test_url:
        raise RuntimeError("DATABASE_TEST_URL is required for API tests.")
    _guard_test_database(settings.database_test_url)
    engine = create_async_engine(settings.database_test_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(
        update={
            "speech_provider": "fake",
            "auth_rate_per_minute": 10_000,
            "ticket_rate_per_minute": 10_000,
            "signup_per_hour": 10_000,
            "password_failure_limit": 10_000,
        }
    )
    reset_limits()
    app.state.session_factory = factory
    async with engine.begin() as connection:
        await connection.execute(text(_TRUNCATE))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield Api(client, factory)
    app.dependency_overrides.clear()
    app.state.session_factory = SessionLocal
    await engine.dispose()
