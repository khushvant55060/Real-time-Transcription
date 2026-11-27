"""Database engine and session factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings


def async_database_url(url: str) -> str:
    """Use the ssl option asyncpg accepts. Neon writes sslmode instead."""
    return _rewrite_ssl(url, source="sslmode", target="ssl")


def sync_database_url(url: str) -> str:
    """Use the sslmode option psycopg2 accepts, and the sync driver."""
    if "+asyncpg" in url:
        url = url.replace("+asyncpg", "+psycopg2", 1)
    return _rewrite_ssl(url, source="ssl", target="sslmode")


def _rewrite_ssl(url: str, source: str, target: str) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    value = query.pop(source, None)
    if value is not None and target not in query:
        required = {"require", "true", "1", "verify-full", "verify-ca"}
        query[target] = "require" if value in required else value
    return urlunsplit(parts._replace(query=urlencode(query)))


_settings = get_settings()
engine = create_async_engine(async_database_url(_settings.database_url), pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Yield a request-scoped session and commit when the request succeeds."""
    async with unit_of_work() as session:
        yield session


@asynccontextmanager
async def unit_of_work(
    factory: async_sessionmaker[AsyncSession] | None = None,
) -> AsyncIterator[AsyncSession]:
    """Open a short transaction. The socket uses one of these per saved phrase."""
    maker = factory or SessionLocal
    async with maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
