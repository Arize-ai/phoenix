"""QR code sign-in: a signed-in user signs in another device by showing it a QR code.

1. The signed-in device creates a request and shows its single-use code as a QR code. While
   the QR code is on display, the device replaces the code at short intervals.
2. The other device scans the code and claims the request. It receives a claim token in a
   cookie and a confirmation code to display.
3. The user approves the request on the signed-in device by entering the confirmation code.
4. The other device redeems its claim token for a browser session.

An application, such as a mobile app, takes the same steps with two differences. It names its
OAuth2 client when it claims the request, and it receives the claim token in the response
body as a device code. It redeems the device code at the OAuth2 token endpoint for an OAuth2
grant, so it holds the same kind of credential as after an OAuth2 authorization.
"""

from datetime import datetime, timedelta, timezone
from secrets import randbelow, token_urlsafe
from typing import Literal, Optional

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from starlette.responses import JSONResponse

from phoenix.auth import (
    PHOENIX_ACCESS_TOKEN_COOKIE_NAME,
    PHOENIX_QR_SIGN_IN_CLAIM_COOKIE_NAME,
    ClaimSetStatus,
    delete_qr_sign_in_claim_cookie,
    set_qr_sign_in_claim_cookie,
)
from phoenix.config import (
    get_env_disable_qr_sign_in,
    get_env_disable_rate_limit,
    get_env_oauth2_grant_expiry,
)
from phoenix.db import models
from phoenix.server.api.routers.auth import create_auth_response
from phoenix.server.bearer_auth import PhoenixUser
from phoenix.server.oauth2_authorization_server import (
    DEVICE_CODE_GRANT_TYPE,
    get_oauth2_client_by_client_id,
    hash_authorization_code,
)
from phoenix.server.rate_limiters import ServerRateLimiter, fastapi_ip_rate_limiter
from phoenix.server.types import AccessTokenClaims

_CODE_DISPLAY_SECONDS = 20
"""How long the signed-in device shows a code before it asks for a new one."""
_SCAN_TTL = timedelta(seconds=_CODE_DISPLAY_SECONDS + 10)
"""How long a request waits for a scan after its newest code is issued. The margin over the
display time lets a late request for a new code still find the request."""
_APPROVAL_TTL = timedelta(minutes=2)
"""How long a claimed request waits for the user to approve it."""
_REDEMPTION_TTL = timedelta(minutes=1)
"""How long an approved request waits for the claiming device to redeem it."""
_DEVICE_CODE_POLL_INTERVAL_SECONDS = 5
"""How long an application waits between token requests. The rate limit of the token
endpoint allows one request in this time from one address."""
_USER_AGENT_MAX_LENGTH = 256
_NO_STORE_HEADERS = {"Cache-Control": "no-store", "Pragma": "no-cache"}


async def qr_sign_in_enabled() -> None:
    """Router-level guard behind PHOENIX_DISABLE_QR_SIGN_IN.

    Responds 404 rather than skipping router registration: an unregistered path would fall
    through to the SPA catch-all, so a disabled deployment would still look like it serves
    these endpoints.
    """
    if get_env_disable_qr_sign_in():
        raise HTTPException(
            status_code=404,
            detail="QR code sign-in is disabled on this deployment.",
        )


def create_qr_sign_in_router() -> APIRouter:
    """Create the router for the QR code sign-in endpoints.

    Each call makes a new rate limiter for the claim endpoint and reads
    PHOENIX_DISABLE_RATE_LIMIT, so that each app has its own limiter state.
    """
    dependencies = [Depends(qr_sign_in_enabled)]
    if not get_env_disable_rate_limit():
        claim_rate_limiter = fastapi_ip_rate_limiter(
            ServerRateLimiter(
                per_second_rate_limit=0.2,
                enforcement_window_seconds=60,
                partition_seconds=60,
                active_partitions=2,
            ),
            paths=["/auth/qr-sign-in/claim"],
        )
        dependencies.append(Depends(claim_rate_limiter))
    qr_sign_in_router = APIRouter(
        prefix="/auth/qr-sign-in",
        include_in_schema=False,
        dependencies=dependencies,
    )
    qr_sign_in_router.include_router(router)
    return qr_sign_in_router


router = APIRouter()
"""The endpoints, without the prefix and dependencies that `create_qr_sign_in_router` adds."""


class QrSignInClaim(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    client_id: Optional[str] = Field(default=None, min_length=1, max_length=128)
    """The OAuth2 client of an application. A browser sends no client."""


class QrSignInApproval(BaseModel):
    confirmation_code: str = Field(min_length=1, max_length=2)


@router.post("/requests")
async def create_qr_sign_in_request(request: Request) -> JSONResponse:
    """Create the signed-in user's request, replacing any request they already have."""
    user_id = _get_browser_session_user_id(request)
    code = token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + _SCAN_TTL
    async with request.app.state.db() as session:
        await session.execute(
            sa.delete(models.QrSignInRequest).where(models.QrSignInRequest.user_id == user_id)
        )
        qr_sign_in_request = models.QrSignInRequest(
            code_hash=hash_authorization_code(code),
            user_id=user_id,
            expires_at=expires_at,
        )
        session.add(qr_sign_in_request)
        await session.flush()
        request_id = qr_sign_in_request.id
    return JSONResponse(
        {"id": request_id, "code": code, "display_seconds": _CODE_DISPLAY_SECONDS},
        status_code=201,
        headers=_NO_STORE_HEADERS,
    )


@router.post("/requests/{request_id}/code")
async def replace_qr_sign_in_code(request: Request, request_id: int) -> JSONResponse:
    """Give the signed-in user's unclaimed request a new code.

    The replaced code stays valid until the next replacement, so a device that scanned it
    just before the QR code changed can still claim the request.
    """
    user_id = _get_browser_session_user_id(request)
    code = token_urlsafe(32)
    now = datetime.now(timezone.utc)
    async with request.app.state.db() as session:
        replaced_request_id = await session.scalar(
            sa.update(models.QrSignInRequest)
            .where(
                models.QrSignInRequest.id == request_id,
                models.QrSignInRequest.user_id == user_id,
                models.QrSignInRequest.claim_token_hash.is_(None),
                models.QrSignInRequest.expires_at > now,
            )
            .values(
                previous_code_hash=models.QrSignInRequest.code_hash,
                code_hash=hash_authorization_code(code),
                expires_at=now + _SCAN_TTL,
            )
            .returning(models.QrSignInRequest.id)
        )
    if replaced_request_id is None:
        raise HTTPException(
            status_code=409,
            detail="The sign-in request was claimed or has expired, so it cannot show a new code.",
        )
    return JSONResponse(
        {"code": code, "display_seconds": _CODE_DISPLAY_SECONDS},
        headers=_NO_STORE_HEADERS,
    )


@router.get("/requests/{request_id}")
async def get_qr_sign_in_request(request: Request, request_id: int) -> JSONResponse:
    """Report whether a device has claimed the signed-in user's request, and which device."""
    user_id = _get_browser_session_user_id(request)
    async with request.app.state.db() as session:
        qr_sign_in_request = await session.scalar(
            sa.select(models.QrSignInRequest)
            .where(
                models.QrSignInRequest.id == request_id,
                models.QrSignInRequest.user_id == user_id,
                models.QrSignInRequest.expires_at > datetime.now(timezone.utc),
            )
            .options(joinedload(models.QrSignInRequest.oauth2_client))
        )
    if qr_sign_in_request is None:
        raise _REQUEST_NOT_FOUND
    oauth2_client = qr_sign_in_request.oauth2_client
    status: Literal["pending", "claimed", "approved"]
    if qr_sign_in_request.approved_at is not None:
        status = "approved"
    elif qr_sign_in_request.claim_token_hash is not None:
        status = "claimed"
    else:
        status = "pending"
    return JSONResponse(
        {
            "status": status,
            "claimant_user_agent": qr_sign_in_request.claimant_user_agent,
            "claimant_ip_address": qr_sign_in_request.claimant_ip_address,
            "claimant_client": (
                {
                    "name": oauth2_client.name,
                    # Any application can register itself under any name. Only a client
                    # that the deployment registers itself has a name to rely on.
                    "is_first_party": oauth2_client.is_first_party,
                    "grant_days": get_env_oauth2_grant_expiry().days,
                }
                if oauth2_client is not None
                else None
            ),
        },
        headers=_NO_STORE_HEADERS,
    )


@router.post("/requests/{request_id}/approve")
async def approve_qr_sign_in_request(
    request: Request, request_id: int, approval: QrSignInApproval
) -> Response:
    """Approve the claiming device if the confirmation code it displays was entered correctly.

    A wrong confirmation code cancels the request, so the code cannot be guessed by retrying.
    A request that is already approved stays approved: a repeated call responds 409 and does
    not take the sign-in away from the claiming device.
    """
    user_id = _get_browser_session_user_id(request)
    now = datetime.now(timezone.utc)
    is_owned_request = sa.and_(
        models.QrSignInRequest.id == request_id,
        models.QrSignInRequest.user_id == user_id,
    )
    async with request.app.state.db() as session:
        approved_request_id = await session.scalar(
            sa.update(models.QrSignInRequest)
            .where(
                is_owned_request,
                models.QrSignInRequest.expires_at > now,
                models.QrSignInRequest.claim_token_hash.is_not(None),
                models.QrSignInRequest.approved_at.is_(None),
                models.QrSignInRequest.confirmation_code == approval.confirmation_code,
            )
            .values(approved_at=now, expires_at=now + _REDEMPTION_TTL)
            .returning(models.QrSignInRequest.id)
        )
        if approved_request_id is None:
            cancelled_request_id = await session.scalar(
                sa.delete(models.QrSignInRequest)
                .where(is_owned_request, models.QrSignInRequest.approved_at.is_(None))
                .returning(models.QrSignInRequest.id)
            )
            is_already_approved = cancelled_request_id is None and await session.scalar(
                sa.select(sa.exists().where(is_owned_request))
            )
    if approved_request_id is None:
        if is_already_approved:
            raise HTTPException(status_code=409, detail="The sign-in request is already approved.")
        raise HTTPException(
            status_code=400,
            detail="The sign-in request could not be approved. Create a new QR code to try again.",
        )
    return Response(status_code=204)


@router.delete("/requests/{request_id}")
async def delete_qr_sign_in_request(request: Request, request_id: int) -> Response:
    """Cancel the signed-in user's request, which denies any device that claimed it."""
    user_id = _get_browser_session_user_id(request)
    async with request.app.state.db() as session:
        await session.execute(
            sa.delete(models.QrSignInRequest).where(
                models.QrSignInRequest.id == request_id,
                models.QrSignInRequest.user_id == user_id,
            )
        )
    return Response(status_code=204)


@router.post("/claim")
async def claim_qr_sign_in_request(request: Request, claim: QrSignInClaim) -> JSONResponse:
    """Claim a request for the scanning device. A request can be claimed once.

    A browser receives the claim token in a cookie. An application that names its OAuth2
    client receives it in the response body as a device code for the token endpoint.
    """
    code_hash = hash_authorization_code(claim.code)
    claim_token = token_urlsafe(32)
    confirmation_code = f"{randbelow(100):02d}"
    now = datetime.now(timezone.utc)
    user_agent = request.headers.get("user-agent")
    client = request.client
    async with request.app.state.db() as session:
        oauth2_client_id: Optional[int] = None
        if claim.client_id is not None:
            oauth2_client_id = await _get_device_code_client_id(
                request, session=session, client_id=claim.client_id
            )
        claimed_request_id = await session.scalar(
            sa.update(models.QrSignInRequest)
            .where(
                sa.or_(
                    models.QrSignInRequest.code_hash == code_hash,
                    models.QrSignInRequest.previous_code_hash == code_hash,
                ),
                models.QrSignInRequest.claim_token_hash.is_(None),
                models.QrSignInRequest.expires_at > now,
            )
            .values(
                claim_token_hash=hash_authorization_code(claim_token),
                confirmation_code=confirmation_code,
                claimant_user_agent=user_agent[:_USER_AGENT_MAX_LENGTH] if user_agent else None,
                claimant_ip_address=client.host if client is not None else None,
                oauth2_client_id=oauth2_client_id,
                expires_at=now + _APPROVAL_TTL,
            )
            .returning(models.QrSignInRequest.id)
        )
    if claimed_request_id is None:
        raise HTTPException(status_code=404, detail="This QR code is no longer valid.")
    claim_token_lifetime = _APPROVAL_TTL + _REDEMPTION_TTL
    if oauth2_client_id is not None:
        return JSONResponse(
            {
                "confirmation_code": confirmation_code,
                "device_code": claim_token,
                "expires_in": int(claim_token_lifetime.total_seconds()),
                "interval": _DEVICE_CODE_POLL_INTERVAL_SECONDS,
            },
            headers=_NO_STORE_HEADERS,
        )
    response = JSONResponse(
        {"confirmation_code": confirmation_code},
        headers=_NO_STORE_HEADERS,
    )
    return set_qr_sign_in_claim_cookie(
        response=response, claim_token=claim_token, max_age=claim_token_lifetime
    )


@router.post("/redeem")
async def redeem_qr_sign_in_request(request: Request) -> Response:
    """Sign in the claiming device once its request is approved.

    Responds 202 while the request awaits approval, so the device can ask again.
    """
    claim_token = request.cookies.get(PHOENIX_QR_SIGN_IN_CLAIM_COOKIE_NAME)
    if not claim_token:
        raise _REQUEST_NOT_FOUND
    now = datetime.now(timezone.utc)
    is_claimed_request = sa.and_(
        models.QrSignInRequest.claim_token_hash == hash_authorization_code(claim_token),
        models.QrSignInRequest.expires_at > now,
        # A request that an application claimed gives an OAuth2 grant, never a browser session.
        models.QrSignInRequest.oauth2_client_id.is_(None),
    )
    user: Optional[models.User] = None
    async with request.app.state.db() as session:
        # The request is single-use: the conditional DELETE ... RETURNING decides which of
        # two concurrent redemptions receives the session.
        user_id = await session.scalar(
            sa.delete(models.QrSignInRequest)
            .where(is_claimed_request, models.QrSignInRequest.approved_at.is_not(None))
            .returning(models.QrSignInRequest.user_id)
        )
        if user_id is None:
            is_awaiting_approval = await session.scalar(
                sa.select(sa.exists().where(is_claimed_request))
            )
        else:
            user = await session.scalar(
                sa.select(models.User)
                .where(models.User.id == user_id)
                .options(joinedload(models.User.role))
            )
    if user is None:
        if is_awaiting_approval:
            return JSONResponse({"status": "pending"}, status_code=202, headers=_NO_STORE_HEADERS)
        return delete_qr_sign_in_claim_cookie(
            JSONResponse({"detail": _REQUEST_NOT_FOUND.detail}, status_code=404)
        )
    response = await create_auth_response(request, user)
    return delete_qr_sign_in_claim_cookie(response)


_REQUEST_NOT_FOUND = HTTPException(
    status_code=404,
    detail="The sign-in request was denied or has expired.",
)


async def _get_device_code_client_id(
    request: Request, *, session: AsyncSession, client_id: str
) -> int:
    """Return the id of the OAuth2 client that may redeem a QR code sign-in, or respond 400."""
    if not getattr(request.app.state, "oauth2_authorization_server_enabled", False):
        raise HTTPException(
            status_code=400,
            detail="Applications cannot sign in with a QR code on this deployment.",
        )
    oauth2_client = await get_oauth2_client_by_client_id(session, client_id)
    if oauth2_client is None or DEVICE_CODE_GRANT_TYPE not in oauth2_client.grant_types:
        raise HTTPException(
            status_code=400,
            detail="This application is not registered to sign in with a QR code.",
        )
    return oauth2_client.id


def _get_browser_session_user_id(request: Request) -> int:
    """Return the user of the browser session making the request, or respond 401.

    Only a browser session can sign in another device. An API key or an OAuth2 client's
    token cannot, because that would turn a scoped credential into a full browser session.
    """
    user = request.user
    if (
        request.cookies.get(PHOENIX_ACCESS_TOKEN_COOKIE_NAME)
        and "authorization" not in request.headers
        and isinstance(user, PhoenixUser)
        and isinstance(user.claims, AccessTokenClaims)
        and user.claims.status is ClaimSetStatus.VALID
        and user.claims.attributes is not None
        and user.claims.attributes.grant_id is None
    ):
        return int(user.identity)
    raise HTTPException(status_code=401, detail="Sign in to Phoenix in this browser first.")
