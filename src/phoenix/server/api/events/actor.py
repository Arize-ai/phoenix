"""Who made the change an event reports."""

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.api.events.event_payloads import Actor, SystemApiKeyActor, UserActor
from phoenix.server.bearer_auth import PhoenixSystemUser, PhoenixUser
from phoenix.server.types import ApiKeyClaims


async def get_actor(session: AsyncSession, *, principal: Optional[PhoenixUser]) -> Optional[Actor]:
    """The actor for a request's principal, which is None when authentication is disabled.

    A key whose owner has the SYSTEM role is a system API key; every other credential,
    `PHOENIX_ADMIN_SECRET` included, acts as its user.
    """
    if principal is None:
        return None
    if not isinstance(principal, PhoenixSystemUser) and isinstance(
        claims := principal.claims, ApiKeyClaims
    ):
        assert claims.token_id is not None and claims.attributes is not None
        if claims.attributes.user_role == "SYSTEM":
            return SystemApiKeyActor(
                type="system_api_key",
                id=str(GlobalID("SystemApiKey", str(int(claims.token_id)))),
                name=claims.attributes.name,
            )
    user = await session.get_one(models.User, int(principal.identity))
    return UserActor(
        type="user",
        id=str(GlobalID("User", str(user.id))),
        username=user.username,
    )
