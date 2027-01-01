from __future__ import annotations

import contextlib
from datetime import datetime, timezone
from secrets import token_hex
from typing import AsyncIterator

import httpx2
from asgi_lifespan import LifespanManager
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from phoenix.auth import Token
from phoenix.db import models
from phoenix.server.app import create_app
from phoenix.server.jwt_store import JwtStore
from phoenix.server.types import (
    ApiKeyAttributes,
    ApiKeyClaims,
    DbSessionFactory,
    UserId,
)
from tests.unit.conftest import TestBulkInserter, patch_grpc_server


@contextlib.asynccontextmanager
async def _auth_app(db: DbSessionFactory) -> AsyncIterator[tuple[FastAPI, httpx2.AsyncClient]]:
    async with contextlib.AsyncExitStack() as stack:
        await stack.enter_async_context(patch_grpc_server())
        app = create_app(
            db=db,
            authentication_enabled=True,
            serve_ui=False,
            bulk_inserter_factory=TestBulkInserter,
            secret=SecretStr("test-secret-at-least-32-chars-long!!"),
        )
        manager = await stack.enter_async_context(LifespanManager(app))
        client = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=manager.app), base_url="http://test"
        )
        yield app, client


async def _add_user(db: DbSessionFactory, role: models.UserRoleName) -> models.User:
    async with db() as session:
        role_id = await session.scalar(select(models.UserRole.id).filter_by(name=role))
        user = models.LocalUser(
            email=f"{token_hex(8)}@example.com",
            username=token_hex(8),
            password_hash=b"hash",
            password_salt=b"salt",
            reset_password=False,
            user_role_id=role_id,
        )
        session.add(user)
        await session.flush()
        loaded = await session.scalar(
            select(models.User).filter_by(id=user.id).options(joinedload(models.User.role))
        )
    assert loaded is not None
    return loaded


async def _api_key(token_store: JwtStore, user: models.User) -> Token:
    key, _ = await token_store.create_api_key(
        ApiKeyClaims(
            subject=UserId(user.id),
            issued_at=datetime.now(timezone.utc),
            attributes=ApiKeyAttributes(user_role=user.role.name, name="key"),
        )
    )
    return key


def _bearer(token: Token) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
