"""Neon gives one SSL spelling. The API and Alembic need different ones."""

from app.db import async_database_url, sync_database_url


def test_asyncpg_keeps_ssl_require() -> None:
    url = "postgresql+asyncpg://user:secret@ep.neon.tech/neondb?ssl=require"
    assert async_database_url(url) == url


def test_psycopg2_renames_ssl_to_sslmode() -> None:
    url = "postgresql+asyncpg://user:secret@ep.neon.tech/neondb?ssl=require"
    assert (
        sync_database_url(url)
        == "postgresql+psycopg2://user:secret@ep.neon.tech/neondb?sslmode=require"
    )


def test_asyncpg_renames_sslmode() -> None:
    url = "postgresql+asyncpg://user:secret@ep.neon.tech/neondb?sslmode=require"
    assert async_database_url(url) == "postgresql+asyncpg://user:secret@ep.neon.tech/neondb?ssl=require"


def test_asyncpg_drops_channel_binding() -> None:
    url = "postgresql+asyncpg://user:secret@ep.neon.tech/neondb?ssl=require&channel_binding=require"
    assert async_database_url(url) == "postgresql+asyncpg://user:secret@ep.neon.tech/neondb?ssl=require"


def test_local_url_is_unchanged_apart_from_the_driver() -> None:
    url = "postgresql+asyncpg://user:secret@localhost:5432/vaaniflow"
    assert async_database_url(url) == url
    assert sync_database_url(url) == "postgresql+psycopg2://user:secret@localhost:5432/vaaniflow"
