"""A signed-in user signs in another device by showing it a QR code and approving it."""

import asyncio
import contextlib
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from secrets import token_hex
from typing import Optional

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
from phoenix.server.oauth2_authorization_server import DEVICE_CODE_GRANT_TYPE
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
        # A request with an Authorization header is not a browser request, even when the
        # browser session cookie comes with it and the header carries the same access token.
        responses_with_cookie_and_header = [
            await signed_in_device.post("/auth/qr-sign-in/requests", headers=bearer_headers),
            await signed_in_device.get(request_path, headers=bearer_headers),
            await signed_in_device.post(f"{request_path}/code", headers=bearer_headers),
            await signed_in_device.post(
                f"{request_path}/approve",
                json={"confirmation_code": "00"},
                headers=bearer_headers,
            ),
            await signed_in_device.delete(request_path, headers=bearer_headers),
        ]
        assert [response.status_code for response in responses_with_cookie_and_header] == [401] * 5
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


_APPLICATION_NAME = "Phoenix Mobile"
_num_application_devices = 0


async def _register_application(
    db: DbSessionFactory, *, grant_types: tuple[str, ...] = (DEVICE_CODE_GRANT_TYPE,)
) -> str:
    """Registers an OAuth2 client for an application and returns its client id."""
    client_id = f"px_test_{token_hex(8)}"
    async with db() as session:
        session.add(
            models.OAuth2Client(
                client_id=client_id,
                name=_APPLICATION_NAME,
                redirect_uris=["phoenixmobile://callback"],
                grant_types=list(grant_types),
                token_endpoint_auth_method="none",
                is_first_party=False,
            )
        )
    return client_id


@contextlib.asynccontextmanager
async def _application_device(
    signed_in_device: httpx2.AsyncClient,
) -> AsyncIterator[httpx2.AsyncClient]:
    """Yields a device that holds no cookies, as an application on a phone does.

    Each device has its own address, because the token endpoint limits requests by address.
    """
    global _num_application_devices
    _num_application_devices += 1
    app = signed_in_device._transport.app  # type: ignore[attr-defined]
    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(
            app=app, client=(f"10.0.{_num_application_devices}.1", 50000)
        ),
        base_url="http://test",
    ) as application_device:
        yield application_device


async def _claim_request_as_application(
    application_device: httpx2.AsyncClient, *, code: str, client_id: str
) -> tuple[str, str]:
    """Returns the confirmation code and the device code."""
    claimed = await application_device.post(
        "/auth/qr-sign-in/claim", json={"code": code, "client_id": client_id}
    )
    assert claimed.status_code == 200
    assert not claimed.cookies
    assert claimed.json()["interval"] > 0
    return claimed.json()["confirmation_code"], claimed.json()["device_code"]


async def _redeem_device_code(
    application_device: httpx2.AsyncClient, *, device_code: str, client_id: str
) -> httpx2.Response:
    return await application_device.post(
        "/oauth2/token",
        data={
            "grant_type": DEVICE_CODE_GRANT_TYPE,
            "device_code": device_code,
            "client_id": client_id,
        },
    )


async def _approve_request(
    signed_in_device: httpx2.AsyncClient, *, request_id: int, confirmation_code: str
) -> None:
    approved = await signed_in_device.post(
        f"/auth/qr-sign-in/requests/{request_id}/approve",
        json={"confirmation_code": confirmation_code},
    )
    assert approved.status_code == 204


async def _viewer_email(device: httpx2.AsyncClient, *, access_token: str) -> Optional[str]:
    viewer = await device.post(
        "/graphql",
        json={"query": "{ viewer { email } }"},
        headers={"Authorization": f"Bearer {access_token}"},
    )
    if viewer.status_code != 200 or viewer.json()["data"]["viewer"] is None:
        return None
    email = viewer.json()["data"]["viewer"]["email"]
    assert isinstance(email, str)
    return email


async def test_approved_application_receives_an_oauth2_grant_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, _, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id = await _register_application(db)
        request_id, code = await _create_request(signed_in_device)
        confirmation_code, device_code = await _claim_request_as_application(
            application_device, code=code, client_id=client_id
        )
        status = await signed_in_device.get(f"/auth/qr-sign-in/requests/{request_id}")
        assert status.json()["status"] == "claimed"
        assert status.json()["claimant_client"] == {
            "name": _APPLICATION_NAME,
            "is_first_party": False,
            "grant_days": 90,
        }

        awaiting_approval = await _redeem_device_code(
            application_device, device_code=device_code, client_id=client_id
        )
        assert awaiting_approval.status_code == 400
        assert awaiting_approval.json() == {"error": "authorization_pending"}

        await _approve_request(
            signed_in_device, request_id=request_id, confirmation_code=confirmation_code
        )
        redeemed = await _redeem_device_code(
            application_device, device_code=device_code, client_id=client_id
        )
        assert redeemed.status_code == 200
        assert redeemed.json()["token_type"] == "Bearer"
        access_token = redeemed.json()["access_token"]
        assert (
            await _viewer_email(application_device, access_token=access_token)
            == DEFAULT_ADMIN_EMAIL
        )
        assert not application_device.cookies

        device_code_replay = await _redeem_device_code(
            application_device, device_code=device_code, client_id=client_id
        )
        assert device_code_replay.status_code == 400
        assert device_code_replay.json() == {"error": "expired_token"}

        # The application holds an ordinary grant: it refreshes at the token endpoint.
        refreshed = await application_device.post(
            "/oauth2/token",
            data={
                "grant_type": "refresh_token",
                "refresh_token": redeemed.json()["refresh_token"],
                "client_id": client_id,
            },
        )
        assert refreshed.status_code == 200
        async with db() as session:
            grants = (
                await session.scalars(
                    select(models.OAuth2Grant)
                    .join(models.OAuth2Client)
                    .where(models.OAuth2Client.client_id == client_id)
                )
            ).all()
        assert len(grants) == 1


async def test_application_stays_signed_in_after_the_browser_logs_out(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, _, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id = await _register_application(db)
        request_id, code = await _create_request(signed_in_device)
        confirmation_code, device_code = await _claim_request_as_application(
            application_device, code=code, client_id=client_id
        )
        await _approve_request(
            signed_in_device, request_id=request_id, confirmation_code=confirmation_code
        )
        redeemed = await _redeem_device_code(
            application_device, device_code=device_code, client_id=client_id
        )
        access_token = redeemed.json()["access_token"]

        logged_out = await signed_in_device.get("/auth/logout")
        assert logged_out.status_code in (200, 302, 307)
        assert not await _is_signed_in(signed_in_device)

        assert (
            await _viewer_email(application_device, access_token=access_token)
            == DEFAULT_ADMIN_EMAIL
        )


async def test_application_claim_gives_no_browser_session(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, _, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id = await _register_application(db)
        request_id, code = await _create_request(signed_in_device)
        confirmation_code, device_code = await _claim_request_as_application(
            application_device, code=code, client_id=client_id
        )
        await _approve_request(
            signed_in_device, request_id=request_id, confirmation_code=confirmation_code
        )

        as_browser = await application_device.post(
            "/auth/qr-sign-in/redeem",
            headers={"Cookie": f"{PHOENIX_QR_SIGN_IN_CLAIM_COOKIE_NAME}={device_code}"},
        )
        assert as_browser.status_code == 404
        assert PHOENIX_ACCESS_TOKEN_COOKIE_NAME not in as_browser.cookies

        # The failed attempt did not use up the device code.
        redeemed = await _redeem_device_code(
            application_device, device_code=device_code, client_id=client_id
        )
        assert redeemed.status_code == 200


async def test_browser_claim_gives_no_oauth2_grant(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id = await _register_application(db)
        request_id, code = await _create_request(signed_in_device)
        confirmation_code = await _claim_request(scanning_device, code)
        claim_token = scanning_device.cookies[PHOENIX_QR_SIGN_IN_CLAIM_COOKIE_NAME]
        await _approve_request(
            signed_in_device, request_id=request_id, confirmation_code=confirmation_code
        )

        as_application = await _redeem_device_code(
            application_device, device_code=claim_token, client_id=client_id
        )
        assert as_application.status_code == 400
        assert as_application.json() == {"error": "expired_token"}

        redeemed = await scanning_device.post("/auth/qr-sign-in/redeem")
        assert redeemed.status_code == 204


async def test_device_code_is_redeemed_by_the_claiming_client_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, _, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id = await _register_application(db)
        other_client_id = await _register_application(db)
        request_id, code = await _create_request(signed_in_device)
        confirmation_code, device_code = await _claim_request_as_application(
            application_device, code=code, client_id=client_id
        )
        await _approve_request(
            signed_in_device, request_id=request_id, confirmation_code=confirmation_code
        )

        as_other_client = await _redeem_device_code(
            application_device, device_code=device_code, client_id=other_client_id
        )
        assert as_other_client.status_code == 400
        assert as_other_client.json() == {"error": "expired_token"}

        as_unknown_client = await _redeem_device_code(
            application_device, device_code=device_code, client_id="px_unknown"
        )
        assert as_unknown_client.status_code == 400
        assert as_unknown_client.json() == {"error": "unauthorized_client"}

        redeemed = await _redeem_device_code(
            application_device, device_code=device_code, client_id=client_id
        )
        assert redeemed.status_code == 200


async def test_application_must_be_registered_for_qr_sign_in_to_claim(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, scanning_device, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id_without_grant_type = await _register_application(
            db, grant_types=("authorization_code", "refresh_token")
        )
        _, code = await _create_request(signed_in_device)
        for client_id in ("px_unknown", client_id_without_grant_type):
            rejected = await application_device.post(
                "/auth/qr-sign-in/claim", json={"code": code, "client_id": client_id}
            )
            assert rejected.status_code == 400
            assert "device_code" not in rejected.text

        # A rejected claim does not use up the code.
        await _claim_request(scanning_device, code)


async def test_application_cannot_claim_when_the_authorization_server_is_disabled(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, _, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id = await _register_application(db)
        _, code = await _create_request(signed_in_device)
        app = signed_in_device._transport.app  # type: ignore[attr-defined]
        monkeypatch.setattr(app.state, "oauth2_authorization_server_enabled", False)

        rejected = await application_device.post(
            "/auth/qr-sign-in/claim", json={"code": code, "client_id": client_id}
        )
        assert rejected.status_code == 400
        assert "device_code" not in rejected.text


async def test_application_registers_itself_for_qr_sign_in(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, _, _),
        _application_device(signed_in_device) as application_device,
    ):
        registered = await application_device.post(
            "/oauth2/register",
            json={
                "client_name": _APPLICATION_NAME,
                "redirect_uris": ["phoenixmobile://callback"],
                "grant_types": [DEVICE_CODE_GRANT_TYPE, "refresh_token"],
                "token_endpoint_auth_method": "none",
            },
        )
        assert registered.status_code == 201
        assert DEVICE_CODE_GRANT_TYPE in registered.json()["grant_types"]

        _, code = await _create_request(signed_in_device)
        await _claim_request_as_application(
            application_device, code=code, client_id=registered.json()["client_id"]
        )


async def test_expired_device_code_gives_no_grant(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, _, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id = await _register_application(db)
        request_id, code = await _create_request(signed_in_device)
        confirmation_code, device_code = await _claim_request_as_application(
            application_device, code=code, client_id=client_id
        )
        await _approve_request(
            signed_in_device, request_id=request_id, confirmation_code=confirmation_code
        )
        async with db() as session:
            await session.execute(
                update(models.QrSignInRequest)
                .where(models.QrSignInRequest.id == request_id)
                .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
            )

        redeemed = await _redeem_device_code(
            application_device, device_code=device_code, client_id=client_id
        )
        assert redeemed.status_code == 400
        assert redeemed.json() == {"error": "expired_token"}


async def test_denied_application_receives_no_grant(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, _, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id = await _register_application(db)
        request_id, code = await _create_request(signed_in_device)
        _, device_code = await _claim_request_as_application(
            application_device, code=code, client_id=client_id
        )
        denied = await signed_in_device.delete(f"/auth/qr-sign-in/requests/{request_id}")
        assert denied.status_code == 204

        redeemed = await _redeem_device_code(
            application_device, device_code=device_code, client_id=client_id
        )
        assert redeemed.status_code == 400
        assert redeemed.json() == {"error": "expired_token"}


async def test_device_code_is_redeemed_once_under_concurrency(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, _, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id = await _register_application(db)
        request_id, code = await _create_request(signed_in_device)
        confirmation_code, device_code = await _claim_request_as_application(
            application_device, code=code, client_id=client_id
        )
        await _approve_request(
            signed_in_device, request_id=request_id, confirmation_code=confirmation_code
        )

        redemptions = await asyncio.gather(
            *(
                _redeem_device_code(
                    application_device, device_code=device_code, client_id=client_id
                )
                for _ in range(2)
            )
        )
        assert sorted(redemption.status_code for redemption in redemptions) == [200, 400]


async def test_authorization_server_metadata_advertises_qr_sign_in_while_enabled(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async with (
        _devices(monkeypatch, tmp_path) as (signed_in_device, _, db),
        _application_device(signed_in_device) as application_device,
    ):
        client_id = await _register_application(db)
        metadata = await application_device.get("/.well-known/oauth-authorization-server")
        assert DEVICE_CODE_GRANT_TYPE in metadata.json()["grant_types_supported"]

        monkeypatch.setenv(ENV_PHOENIX_DISABLE_QR_SIGN_IN, "true")
        metadata = await application_device.get("/.well-known/oauth-authorization-server")
        assert DEVICE_CODE_GRANT_TYPE not in metadata.json()["grant_types_supported"]
        redeemed = await _redeem_device_code(
            application_device, device_code="any", client_id=client_id
        )
        assert redeemed.status_code == 400
        assert redeemed.json() == {"error": "unsupported_grant_type"}
