"""Create the VaaniFlow databases named in .env.

Reads DATABASE_URL, connects to that server, and creates vaaniflow and
vaaniflow_test when they are missing. Does not print the URL or any secret.
"""
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import psycopg2
from psycopg2 import sql
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
APP_DB = "vaaniflow"
TEST_DB = "vaaniflow_test"


def _database_url() -> str:
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("DATABASE_URL="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("DATABASE_URL is missing from .env")


def _with_database(database_url: str, name: str) -> str:
    parsed = urlparse(database_url)
    return urlunparse(parsed._replace(path=f"/{name}"))


def point_env_at_project_databases() -> None:
    current = _database_url()
    app_url = _with_database(current, APP_DB)
    test_url = _with_database(current, TEST_DB)
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    updated: list[str] = []
    saw_test = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("DATABASE_URL="):
            updated.append(f"DATABASE_URL={app_url}")
        elif stripped.startswith("DATABASE_TEST_URL="):
            updated.append(f"DATABASE_TEST_URL={test_url}")
            saw_test = True
        else:
            updated.append(line)
    if not saw_test:
        updated.append(f"DATABASE_TEST_URL={test_url}")
    ENV_PATH.write_text("\n".join(updated) + "\n", encoding="utf-8")


def _admin_dsn(database_url: str) -> str:
    parsed = urlparse(database_url)
    return urlunparse(("postgresql", parsed.netloc, "/postgres", "", "", ""))


def ensure_databases() -> None:
    connection = psycopg2.connect(_admin_dsn(_database_url()))
    connection.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    try:
        with connection.cursor() as cursor:
            for name in (APP_DB, TEST_DB):
                cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,))
                if cursor.fetchone():
                    print(f"{name} exists")
                    continue
                cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
                print(f"{name} created")
    finally:
        connection.close()


def main() -> None:
    point_env_at_project_databases()
    print("env database names set to vaaniflow and vaaniflow_test")
    try:
        ensure_databases()
    except psycopg2.OperationalError:
        raise SystemExit(
            "The PostgreSQL server in DATABASE_URL is not accepting connections. "
            "Start that server, then run this script again."
        ) from None


if __name__ == "__main__":
    main()
