from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx2
import pytest
from strawberry.relay import GlobalID

from phoenix.auth import Token
from phoenix.db import models
from phoenix.server.bearer_auth import create_access_and_refresh_tokens
from phoenix.server.jwt_store import JwtStore
from phoenix.server.types import (
    DbSessionFactory,
    PasswordResetTokenClaims,
    TokenId,
    UserId,
)
from tests.unit.graphql import AsyncGraphQLClient

from ._auth import _add_user, _api_key, _auth_app, _bearer


class TestDeleteUser:
    async def test_deleting_a_user_deletes_and_revokes_all_of_their_tokens(
        self,
        db: DbSessionFactory,
    ) -> None:
        async with _auth_app(db) as (app, client):
            token_store: JwtStore = app.state.get_token_store()
            admin = await _add_user(db, "ADMIN")
            member = await _add_user(db, "MEMBER")
            admin_key = await _api_key(token_store, admin)
            member_key = await _api_key(token_store, member)
            now = datetime.now(timezone.utc)
            password_reset_token, _ = await token_store.create_password_reset_token(
                PasswordResetTokenClaims(
                    subject=UserId(member.id),
                    issued_at=now,
                    expiration_time=now + timedelta(hours=1),
                )
            )
            access_token, refresh_token = await create_access_and_refresh_tokens(
                token_store=token_store,
                user=member,
                access_token_expiry=timedelta(minutes=10),
                refresh_token_expiry=timedelta(days=1),
            )
            member_tokens: list[Token] = [
                member_key,
                password_reset_token,
                access_token,
                refresh_token,
            ]
            token_ids: list[TokenId] = []
            for token in member_tokens:
                claims = await token_store.read(token)
                assert claims is not None and isinstance(claims.token_id, TokenId)
                token_ids.append(claims.token_id)
            assert (await client.get("v1/projects", headers=_bearer(member_key))).status_code == 200

            response = await client.delete(
                f"v1/users/{GlobalID('User', str(member.id))}", headers=_bearer(admin_key)
            )
            assert response.status_code == 204

            # Every token was cached when it was created, so it only stops reading this soon if
            # the delete evicted it from the token store.
            assert (await client.get("v1/projects", headers=_bearer(member_key))).status_code == 401
            for token in member_tokens:
                assert await token_store.read(token) is None
            async with db() as session:
                assert await session.get(models.User, member.id) is None
                for token_id in token_ids:
                    assert await session.get(token_id.table, int(token_id)) is None, token_id


@pytest.mark.parametrize(
    "method,url",
    [
        ("GET", "v1/users"),
        ("POST", "v1/users"),
        ("DELETE", f"v1/users/{GlobalID('User', '1')}"),
    ],
)
async def test_user_management_routes_are_forbidden_when_auth_is_disabled(
    method: str,
    url: str,
    httpx_client: httpx2.AsyncClient,
) -> None:
    response = await httpx_client.request(
        method,
        url,
        json={
            "user": {
                "email": "forbidden@example.com",
                "username": "forbidden",
                "role": "MEMBER",
                "auth_method": "LOCAL",
                "password": "forbidden-password",
            }
        },
    )
    assert response.status_code == 403
    assert "authentication" in response.text.lower()


@pytest.mark.parametrize(
    "mutation",
    [
        'mutation { patchViewer(input: {newUsername: "forbidden"}) { __typename } }',
        (
            "mutation { revokeOAuth2Grant(input: {id: "
            f'"{GlobalID("OAuth2Grant", "1")}"'
            "}) { grantId } }"
        ),
    ],
)
async def test_graphql_account_mutations_are_forbidden_when_auth_is_disabled(
    mutation: str,
    gql_client: AsyncGraphQLClient,
) -> None:
    response = await gql_client.execute(query=mutation)
    assert response.data is None
    assert response.errors
    assert response.errors[0].message == "Authentication must be enabled to perform this operation"
