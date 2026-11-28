"""Durable counters for sign-in, sign-up, and recording tickets."""

from datetime import UTC, datetime, timedelta

from fastapi import Request
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql import func

from app.config import Settings
from app.db import SessionLocal, unit_of_work
from app.errors import RateLimitedError
from app.models import RateBucket
from app.security.client_ip import ClientInfo, client_ip
from app.services.audit import AuditService

_WINDOW_RETRY = 60


class RateBucketRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def consume(self, bucket: str, limit: int, window_s: int) -> None:
        """Count one hit. Raise when this window is already full."""
        if limit <= 0:
            return
        now = datetime.now(UTC)
        row = await self._lock(bucket)
        if row is None:
            await self._insert(bucket, hits=1, started=now)
            return
        if _expired(row.window_started_at, window_s, now):
            row.hits = 1
            row.window_started_at = now
            row.locked_until = None
            return
        if row.hits >= limit:
            raise RateLimitedError(
                "Too many attempts. Wait a minute and try again.",
                retry_after=_WINDOW_RETRY,
            )
        row.hits += 1

    async def lock_seconds(self, bucket: str) -> int | None:
        """Return how long a password lock still has, when one is active."""
        row = await self._session.scalar(select(RateBucket).where(RateBucket.bucket == bucket))
        if row is None or row.locked_until is None:
            return None
        locked = _aware(row.locked_until)
        now = datetime.now(UTC)
        if locked <= now:
            return None
        return max(1, int((locked - now).total_seconds()))

    async def note_failure(self, bucket: str, *, limit: int, window_s: int, lock_s: int) -> None:
        """Count a wrong password and lock the email when the count is reached."""
        now = datetime.now(UTC)
        row = await self._lock(bucket)
        if row is None:
            await self._insert(
                bucket,
                hits=1,
                started=now,
                locked_until=now + timedelta(seconds=lock_s) if limit <= 1 else None,
            )
            return
        if _expired(row.window_started_at, window_s, now):
            row.hits = 1
            row.window_started_at = now
            row.locked_until = now + timedelta(seconds=lock_s) if limit <= 1 else None
            return
        row.hits += 1
        if row.hits >= limit:
            row.locked_until = now + timedelta(seconds=lock_s)

    async def clear(self, bucket: str) -> None:
        await self._session.execute(delete(RateBucket).where(RateBucket.bucket == bucket))

    async def prune(self) -> None:
        cutoff = datetime.now(UTC) - timedelta(days=1)
        await self._session.execute(
            delete(RateBucket).where(
                RateBucket.window_started_at < cutoff,
                or_(RateBucket.locked_until.is_(None), RateBucket.locked_until < func.now()),
            )
        )

    async def _lock(self, bucket: str) -> RateBucket | None:
        return await self._session.scalar(
            select(RateBucket).where(RateBucket.bucket == bucket).with_for_update()
        )

    async def _insert(
        self,
        bucket: str,
        *,
        hits: int,
        started: datetime,
        locked_until: datetime | None = None,
    ) -> None:
        try:
            async with self._session.begin_nested():
                self._session.add(
                    RateBucket(
                        bucket=bucket,
                        hits=hits,
                        window_started_at=started,
                        locked_until=locked_until,
                    )
                )
                await self._session.flush()
        except IntegrityError:
            row = await self._lock(bucket)
            if row is None:
                raise
            row.hits += 1


def _factory(request: Request) -> async_sessionmaker[AsyncSession]:
    stored = getattr(request.app.state, "session_factory", None)
    if isinstance(stored, async_sessionmaker):
        return stored
    return SessionLocal


async def auth_limit(request: Request, settings: Settings, account: str) -> None:
    """Limit register and login by address and by account. The count is committed."""
    ip = client_ip(request)
    async with unit_of_work(_factory(request)) as session:
        repo = RateBucketRepository(session)
        await repo.prune()
        await repo.consume(f"auth-ip:{ip}", settings.auth_rate_per_minute, 60)
        await repo.consume(f"auth-email:{account.casefold()}", settings.auth_rate_per_minute, 60)


async def signup_limit(request: Request, settings: Settings) -> None:
    """Limit new accounts from one address across an hour."""
    ip = client_ip(request)
    async with unit_of_work(_factory(request)) as session:
        await RateBucketRepository(session).consume(
            f"signup-ip:{ip}", settings.signup_per_hour, 3600
        )


async def refresh_limit(request: Request, settings: Settings) -> None:
    """Limit refresh calls from one address."""
    ip = client_ip(request)
    async with unit_of_work(_factory(request)) as session:
        await RateBucketRepository(session).consume(
            f"refresh-ip:{ip}", settings.auth_rate_per_minute, 60
        )


async def ticket_limit(request: Request, user_id: str, settings: Settings) -> None:
    """Limit socket tickets by address and by account."""
    ip = client_ip(request)
    async with unit_of_work(_factory(request)) as session:
        repo = RateBucketRepository(session)
        await repo.consume(f"ticket-ip:{ip}", settings.ticket_rate_per_minute, 60)
        await repo.consume(f"ticket-account:{user_id}", settings.ticket_rate_per_minute, 60)


async def assert_password_allowed(request: Request, email: str) -> None:
    """Refuse an email that is in a wrong-password lock."""
    async with unit_of_work(_factory(request)) as session:
        wait = await RateBucketRepository(session).lock_seconds(f"pw:{email.casefold()}")
    if wait is None:
        return
    raise RateLimitedError(
        "Too many attempts for this email. Wait a few minutes and try again.",
        retry_after=min(wait, 900),
    )


async def record_password_failure(
    request: Request, settings: Settings, email: str, info: ClientInfo
) -> None:
    """Store a wrong password and the failed-login row, even though sign-in is refused."""
    window = settings.password_lock_minutes * 60
    async with unit_of_work(_factory(request)) as session:
        await RateBucketRepository(session).note_failure(
            f"pw:{email.casefold()}",
            limit=settings.password_failure_limit,
            window_s=window,
            lock_s=window,
        )
        await AuditService(session).write(
            action="login_failed",
            actor_email=email.casefold(),
            ip=info.ip,
            user_agent=info.user_agent,
        )


async def clear_password_failures(session: AsyncSession, email: str) -> None:
    await RateBucketRepository(session).clear(f"pw:{email.casefold()}")


def reset_limits() -> None:
    """Kept so tests can call it. Counters now live in the database and are truncated there."""
    return


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _expired(started: datetime, window_s: int, now: datetime) -> bool:
    return (now - _aware(started)).total_seconds() >= window_s
