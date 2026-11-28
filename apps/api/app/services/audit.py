"""Append-only activity rows."""

import uuid
from typing import Any

from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditEvent, User


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def write(
        self,
        *,
        action: str,
        actor: User | None = None,
        actor_email: str | None = None,
        target_type: str | None = None,
        target_id: uuid.UUID | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
        detail: dict[str, Any] | None = None,
    ) -> None:
        actor_id, email = await self._actor(actor, actor_email)
        self._session.add(
            AuditEvent(
                actor_user_id=actor_id,
                actor_email=email,
                action=action,
                target_type=target_type,
                target_id=target_id,
                ip=ip,
                user_agent=user_agent,
                detail=detail or {},
            )
        )
        await self._session.flush()

    async def _actor(
        self, actor: User | None, actor_email: str | None
    ) -> tuple[uuid.UUID | None, str | None]:
        """Read id and email without a lazy load.

        Library reads expire every object in the request, including the signed-in
        account. Touching an expired column from here would run sync IO.
        """
        if actor is None:
            return None, actor_email
        state = inspect(actor)
        missing = [
            name
            for name in ("id", "email")
            if name in state.unloaded or name in state.expired_attributes
        ]
        if missing:
            await self._session.refresh(actor, attribute_names=missing)
        email = actor_email if actor_email is not None else str(actor.email)
        return actor.id, email
