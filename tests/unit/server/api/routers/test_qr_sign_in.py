"""A signed-in user signs in another device by showing it a QR code and approving it."""

import asyncio
import contextlib
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx2
import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import joinedload

from phoenix.auth import (
    DEFAULT_ADMIN_EMAIL,
    PHOENIX_ACCESS_TOKEN_COOKIE_NAME,
    PHOENIX_QR_SIGN_IN_CLAIM_COOKIE_NAME,
)
from phoenix.config import ENV_PHOENIX_DISABLE_QR_SIGN_IN
from phoenix.db import models
from phoenix.db.facilitator import PHOENIX_CLI_OAUTH2_CLIENT_ID
from phoenix.server.bearer_auth import create_access_and_refresh_tokens
from phoenix.server.types import DbSessionFactory
from tests.unit.server.api.routers.test_oauth2_authorizations_on_log_out import (
    _auth_client,
    _create_member,
    _log_in_as_admin,
)

_SCANNING_DEVICE_USER_AGENT = "scanning-device"


@contextlib.asynccontextmanager
async def _devices(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> AsyncIterator[tuple[httpx2.AsyncClient, httpx2.AsyncClient, DbSessionFactory]]:
    """Yields a device signed in as the admin, a device that is not signed in, and the db."""
    async with _auth_client(monkeypatch, tmp_path) as (signed_in_device, db):
        await _log_in_as_admin(signed_in_device)
        async with httpx2.AsyncClient(
            transport=signed_in_device._transport,
            base_url="http://test",
            headers={"User-Agent": _SCANNING_DEVICE_USER_AGENT},
        ) as scanning_device:
            yield signed_in_device, scanning_device, db


async def _create_request(signed_in_device: httpx2.AsyncClient) -> tuple[int, str]:
    created = await signed_in_device.post("/auth/qr-sign-in/requests")
    assert created.status_code == 201
    return created.json()["id"], created.json()["code"]


async def _claim_request(scanning_device: httpx2.AsyncClient, code: str) -> str:
    claimed = await scanning_device.post("/auth/qr-sign-in/claim", json={"code": code})
    assert claimed.status_code == 200
    confirmation_code = claimed.json()["confirmation_code"]
    assert isinstance(confirmation_code, str)
    return confirmation_code


def _other_confirmation_code(confirmation_code: str) -> str:
    return f"{(int(confirmation_code) + 1) % 100:02d}"


async def _is_signed_in(device: httpx2.AsyncClient) -> bool:
    viewer = await device.post("/graphql", json={"query": "{ viewer { email } }"})
    return viewer.status_code == 200 and viewer.json()["data"]["viewer"] is not None


async def test_approved_device_is_signed_in_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        request_id, code = await _create_request(signed_in_device)
        status = await signed_in_device.get(f"/auth/qr-sign-in/requests/{request_id}")
        assert status.json()["status"] == "pending"

        confirmation_code = await _claim_request(scanning_device, code)
        status = await signed_in_device.get(f"/auth/qr-sign-in/requests/{request_id}")
        assert status.json()["status"] == "claimed"
        assert status.json()["claimant_user_agent"] == _SCANNING_DEVICE_USER_AGENT
        assert "confirmation_code" not in status.json()

        # Claiming alone does not sign the device in.
        awaiting_approval = await scanning_device.post("/auth/qr-sign-in/redeem")
        assert awaiting_approval.status_code == 202
        assert not await _is_signed_in(scanning_device)

        approved = await signed_in_device.post(
            f"/auth/qr-sign-in/requests/{request_id}/approve",
            json={"confirmation_code": confirmation_code},
        )
        assert approved.status_code == 204

        redeemed = await scanning_device.post("/auth/qr-sign-in/redeem")
        assert redeemed.status_code == 204
        assert await _is_signed_in(scanning_device)

        claim_token_replay = await scanning_device.post("/auth/qr-sign-in/redeem")
        assert claim_token_replay.status_code == 404


async def test_code_can_be_claimed_by_one_device_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        _, code = await _create_request(signed_in_device)
        await _claim_request(scanning_device, code)
        async with httpx2.AsyncClient(
            transport=scanning_device._transport, base_url="http://test"
        ) as second_scanning_device:
            second_claim = await second_scanning_device.post(
                "/auth/qr-sign-in/claim", json={"code": code}
            )
        assert second_claim.status_code == 404


async def test_new_request_invalidates_the_previous_code(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        _, first_code = await _create_request(signed_in_device)
        await _create_request(signed_in_device)
        stale_claim = await scanning_device.post(
            "/auth/qr-sign-in/claim", json={"code": first_code}
        )
        assert stale_claim.status_code == 404


async def _replace_code(signed_in_device: httpx2.AsyncClient, request_id: int) -> str:
    replaced = await signed_in_device.post(f"/auth/qr-sign-in/requests/{request_id}/code")
    assert replaced.status_code == 200
    code = replaced.json()["code"]
    assert isinstance(code, str)
    return code


async def test_replaced_code_can_be_claimed_until_the_next_replacement(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        request_id, first_code = await _create_request(signed_in_device)
        second_code = await _replace_code(signed_in_device, request_id)
        third_code = await _replace_code(signed_in_device, request_id)
        assert len({first_code, second_code, third_code}) == 3

        stale_claim = await scanning_device.post(
            "/auth/qr-sign-in/claim", json={"code": first_code}
        )
        assert stale_claim.status_code == 404
        # A device that scanned just before the QR code changed can still claim the request.
        await _claim_request(scanning_device, second_code)
        status = await signed_in_device.get(f"/auth/qr-sign-in/requests/{request_id}")
        assert status.json()["status"] == "claimed"


async def test_claimed_request_keeps_its_code(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        request_id, code = await _create_request(signed_in_device)
        confirmation_code = await _claim_request(scanning_device, code)

        replaced = await signed_in_device.post(f"/auth/qr-sign-in/requests/{request_id}/code")
        assert replaced.status_code == 409

        approved = await signed_in_device.post(
            f"/auth/qr-sign-in/requests/{request_id}/approve",
            json={"confirmation_code": confirmation_code},
        )
        assert approved.status_code == 204


async def test_expired_code_cannot_be_claimed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, db):
        _, code = await _create_request(signed_in_device)
        async with db() as session:
            await session.execute(
                update(models.QrSignInRequest).values(
                    expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)
                )
            )
        expired_claim = await scanning_device.post("/auth/qr-sign-in/claim", json={"code": code})
        assert expired_claim.status_code == 404


async def test_wrong_confirmation_code_cancels_the_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        request_id, code = await _create_request(signed_in_device)
        confirmation_code = await _claim_request(scanning_device, code)
        approve_path = f"/auth/qr-sign-in/requests/{request_id}/approve"

        wrong_guess = await signed_in_device.post(
            approve_path,
            json={"confirmation_code": _other_confirmation_code(confirmation_code)},
        )
        assert wrong_guess.status_code == 400

        second_attempt = await signed_in_device.post(
            approve_path, json={"confirmation_code": confirmation_code}
        )
        assert second_attempt.status_code == 400
        redeemed = await scanning_device.post("/auth/qr-sign-in/redeem")
        assert redeemed.status_code == 404
        assert not await _is_signed_in(scanning_device)


async def test_approved_request_survives_later_approve_calls(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        request_id, code = await _create_request(signed_in_device)
        confirmation_code = await _claim_request(scanning_device, code)
        approve_path = f"/auth/qr-sign-in/requests/{request_id}/approve"
        approved = await signed_in_device.post(
            approve_path, json={"confirmation_code": confirmation_code}
        )
        assert approved.status_code == 204

        for later_confirmation_code in (
            confirmation_code,
            _other_confirmation_code(confirmation_code),
        ):
            repeated = await signed_in_device.post(
                approve_path, json={"confirmation_code": later_confirmation_code}
            )
            assert repeated.status_code == 409

        redeemed = await scanning_device.post("/auth/qr-sign-in/redeem")
        assert redeemed.status_code == 204
        assert await _is_signed_in(scanning_device)


async def test_approved_request_is_redeemed_once_under_concurrency(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        request_id, code = await _create_request(signed_in_device)
        confirmation_code = await _claim_request(scanning_device, code)
        approved = await signed_in_device.post(
            f"/auth/qr-sign-in/requests/{request_id}/approve",
            json={"confirmation_code": confirmation_code},
        )
        assert approved.status_code == 204

        claim_cookies = {
            PHOENIX_QR_SIGN_IN_CLAIM_COOKIE_NAME: scanning_device.cookies[
                PHOENIX_QR_SIGN_IN_CLAIM_COOKIE_NAME
            ]
        }
        async with contextlib.AsyncExitStack() as stack:
            devices_with_the_claim = [
                await stack.enter_async_context(
                    httpx2.AsyncClient(
                        transport=scanning_device._transport,
                        base_url="http://test",
                        cookies=claim_cookies,
                    )
                )
                for _ in range(2)
            ]
            redemptions = await asyncio.gather(
                *(device.post("/auth/qr-sign-in/redeem") for device in devices_with_the_claim)
            )
        assert sorted(redemption.status_code for redemption in redemptions) == [204, 404]


async def test_overlong_inputs_are_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        request_id, code = await _create_request(signed_in_device)
        overlong_claim = await scanning_device.post(
            "/auth/qr-sign-in/claim", json={"code": code + "x" * 64}
        )
        assert overlong_claim.status_code == 422
        confirmation_code = await _claim_request(scanning_device, code)
        overlong_approval = await signed_in_device.post(
            f"/auth/qr-sign-in/requests/{request_id}/approve",
            json={"confirmation_code": confirmation_code + "0"},
        )
        assert overlong_approval.status_code == 422


async def test_unclaimed_request_cannot_be_approved(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, _, _):
        request_id, _ = await _create_request(signed_in_device)
        approved = await signed_in_device.post(
            f"/auth/qr-sign-in/requests/{request_id}/approve",
            json={"confirmation_code": "00"},
        )
        assert approved.status_code == 400


async def test_denied_device_is_not_signed_in(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        request_id, code = await _create_request(signed_in_device)
        await _claim_request(scanning_device, code)
        denied = await signed_in_device.delete(f"/auth/qr-sign-in/requests/{request_id}")
        assert denied.status_code == 204
        redeemed = await scanning_device.post("/auth/qr-sign-in/redeem")
        assert redeemed.status_code == 404
        assert not await _is_signed_in(scanning_device)


async def test_request_endpoints_require_a_browser_session(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        request_id, _ = await _create_request(signed_in_device)
        request_path = f"/auth/qr-sign-in/requests/{request_id}"
        access_token = signed_in_device.cookies[PHOENIX_ACCESS_TOKEN_COOKIE_NAME]
        # A bearer credential, such as an API key, must not be able to start a browser session.
        bearer_headers = {"Authorization": f"Bearer {access_token}"}
        for headers in ({}, bearer_headers):
            responses = [
                await scanning_device.post("/auth/qr-sign-in/requests", headers=headers),
                await scanning_device.get(request_path, headers=headers),
                await scanning_device.post(f"{request_path}/code", headers=headers),
                await scanning_device.post(
                    f"{request_path}/approve",
                    json={"confirmation_code": "00"},
                    headers=headers,
                ),
                await scanning_device.delete(request_path, headers=headers),
            ]
            assert [response.status_code for response in responses] == [401] * 5
        # The request survived the rejected calls.
        status = await signed_in_device.get(request_path)
        assert status.status_code == 200


async def _create_api_key(signed_in_device: httpx2.AsyncClient) -> str:
    created = await signed_in_device.post("/v1/user/api_keys", json={"data": {"name": "key"}})
    assert created.status_code == 201
    api_key = created.json()["data"]["key"]
    assert isinstance(api_key, str)
    return api_key


async def _create_oauth2_client_access_token(
    signed_in_device: httpx2.AsyncClient, db: DbSessionFactory
) -> str:
    """Mints an access token under an OAuth2 grant, as the CLI holds after it signs in."""
    async with db() as session:
        user = await session.scalar(
            select(models.User)
            .where(models.User.email == DEFAULT_ADMIN_EMAIL)
            .options(joinedload(models.User.role))
        )
        client_id = await session.scalar(
            select(models.OAuth2Client.id).where(
                models.OAuth2Client.client_id == PHOENIX_CLI_OAUTH2_CLIENT_ID
            )
        )
        assert user is not None and client_id is not None
        grant = models.OAuth2Grant(user_id=user.id, oauth2_client_id=client_id)
        session.add(grant)
        await session.flush()
        grant_id = grant.id
    app = signed_in_device._transport.app  # type: ignore[attr-defined]
    access_token, _ = await create_access_and_refresh_tokens(
        token_store=app.state.get_token_store(),
        user=user,
        access_token_expiry=timedelta(minutes=5),
        refresh_token_expiry=timedelta(minutes=5),
        grant_id=grant_id,
        scopes=(),
    )
    return str(access_token)


async def test_non_browser_credential_in_the_session_cookie_is_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """An API key or an OAuth2 client's token must not start a browser session, even when
    it is presented in the cookie that carries a browser session's access token."""
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, _, db):
        credentials = {
            "API key": await _create_api_key(signed_in_device),
            "OAuth2 client access token": await _create_oauth2_client_access_token(
                signed_in_device, db
            ),
        }
        for credential_name, credential in credentials.items():
            async with httpx2.AsyncClient(
                transport=signed_in_device._transport,
                base_url="http://test",
                cookies={PHOENIX_ACCESS_TOKEN_COOKIE_NAME: credential},
            ) as device:
                # The credential is valid: it authenticates an ordinary request.
                assert await _is_signed_in(device), credential_name
                created = await device.post("/auth/qr-sign-in/requests")
                assert created.status_code == 401, credential_name


async def test_disabled_feature_serves_no_endpoint(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, _):
        request_id, code = await _create_request(signed_in_device)
        request_path = f"/auth/qr-sign-in/requests/{request_id}"
        monkeypatch.setenv(ENV_PHOENIX_DISABLE_QR_SIGN_IN, "true")
        responses = [
            await signed_in_device.post("/auth/qr-sign-in/requests"),
            await signed_in_device.get(request_path),
            await signed_in_device.post(f"{request_path}/code"),
            await signed_in_device.post(
                f"{request_path}/approve", json={"confirmation_code": "00"}
            ),
            await signed_in_device.delete(request_path),
            await scanning_device.post("/auth/qr-sign-in/claim", json={"code": code}),
            await scanning_device.post("/auth/qr-sign-in/redeem"),
        ]
        assert [response.status_code for response in responses] == [404] * 7


async def test_user_cannot_act_on_another_users_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with _devices(monkeypatch, tmp_path) as (signed_in_device, _, db):
        member_id = await _create_member(db)
        async with db() as session:
            members_request = models.QrSignInRequest(
                code_hash="code-hash",
                user_id=member_id,
                claim_token_hash="claim-token-hash",
                confirmation_code="42",
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=1),
            )
            session.add(members_request)
            await session.flush()
            request_path = f"/auth/qr-sign-in/requests/{members_request.id}"

        status = await signed_in_device.get(request_path)
        assert status.status_code == 404
        replaced = await signed_in_device.post(f"{request_path}/code")
        assert replaced.status_code == 409
        approved = await signed_in_device.post(
            f"{request_path}/approve", json={"confirmation_code": "42"}
        )
        assert approved.status_code == 400
        deleted = await signed_in_device.delete(request_path)
        assert deleted.status_code == 204

        async with db() as session:
            surviving_request = await session.scalar(
                select(models.QrSignInRequest).where(models.QrSignInRequest.user_id == member_id)
            )
        assert surviving_request is not None
        assert surviving_request.approved_at is None
        assert surviving_request.code_hash == "code-hash"


async def test_claim_attempts_from_one_address_are_rate_limited(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        "phoenix.server.api.routers.qr_sign_in.get_env_disable_rate_limit", lambda: False
    )
    async with _devices(monkeypatch, tmp_path) as (_, scanning_device, _db):
        status_codes = [
            (
                await scanning_device.post("/auth/qr-sign-in/claim", json={"code": "wrong"})
            ).status_code
            for _ in range(13)
        ]
    assert status_codes == [404] * 12 + [429]
