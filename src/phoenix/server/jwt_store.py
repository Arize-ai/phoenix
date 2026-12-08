import secrets
from abc import ABC, abstractmethod
from asyncio import create_task, gather, sleep
from collections.abc import Callable, Coroutine, Mapping
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from functools import cached_property, singledispatchmethod
from typing import Any, Generic, Optional, TypeVar

from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import OctKey
from sqlalchemy import Select, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from phoenix.auth import (
    JWT_ALGORITHM,
    TOKEN_RANDOM_BYTES,
    TOKEN_RANDOM_CLAIM,
    ClaimSet,
    Token,
    compute_token_hash,
)
from phoenix.config import get_env_enable_prometheus
from phoenix.db import models
from phoenix.db.models import UserRoleName
from phoenix.server.types import (
    AccessToken,
    AccessTokenAttributes,
    AccessTokenClaims,
    AccessTokenId,
    ApiKey,
    ApiKeyAttributes,
    ApiKeyClaims,
    ApiKeyId,
    DaemonTask,
    DbSessionFactory,
    PasswordResetToken,
    PasswordResetTokenAttributes,
    PasswordResetTokenClaims,
    PasswordResetTokenId,
    RefreshToken,
    RefreshTokenAttributes,
    RefreshTokenClaims,
    RefreshTokenId,
    TokenId,
    UserId,
)


async def end_sessions(
    session: AsyncSession, user_id: int
) -> tuple[list[AccessTokenId], list[RefreshTokenId]]:
    """End every session the user has, in the caller's transaction.

    A session is anything that grants access because the user signed in: access and refresh
    tokens, unredeemed OAuth2 authorization codes and QR code sign-in requests, which could
    otherwise be exchanged for new tokens, and OAuth2 grants, which are revoked rather than deleted so that the record of
    authorized clients is kept. API keys and password reset tokens are left in place: an API key
    is a credential the user manages separately, and a password reset token does not grant
    access by itself.

    Returns the ids of the deleted access and refresh tokens, for callers that cache them.
    """
    await session.execute(
        delete(models.OAuth2AuthorizationCode).where(
            models.OAuth2AuthorizationCode.user_id == user_id
        )
    )
    await _delete_qr_sign_in_requests(session, user_id)
    await session.execute(
        update(models.OAuth2Grant)
        .where(models.OAuth2Grant.user_id == user_id, models.OAuth2Grant.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
    # Delete access tokens before refresh tokens. Deleting a refresh token cascades to its access
    # tokens in the database, and RETURNING would then not report their ids for eviction.
    access_token_ids = [
        AccessTokenId(id_)
        async for id_ in await session.stream_scalars(
            delete(models.AccessToken)
            .where(models.AccessToken.user_id == user_id)
            .returning(models.AccessToken.id)
        )
    ]
    refresh_token_ids = [
        RefreshTokenId(id_)
        async for id_ in await session.stream_scalars(
            delete(models.RefreshToken)
            .where(models.RefreshToken.user_id == user_id)
            .returning(models.RefreshToken.id)
        )
    ]
    return access_token_ids, refresh_token_ids


async def end_browser_sessions(
    session: AsyncSession, user_id: int
) -> tuple[list[AccessTokenId], list[RefreshTokenId]]:
    """End the user's browser sessions, in the caller's transaction, and nothing else.

    A browser session is a refresh token issued by signing in to Phoenix, which has no OAuth2
    grant, together with the access tokens issued from it. QR code sign-in requests end too,
    because redeeming one starts a browser session. OAuth2 grants, such as a CLI or MCP
    client's, and their tokens are left in place; they end when they expire, when they are
    revoked, or when end_sessions runs.

    Returns the ids of the deleted access and refresh tokens, for callers that cache them.
    """
    await _delete_qr_sign_in_requests(session, user_id)
    browser_refresh_token_ids = (
        select(models.RefreshToken.id)
        .where(
            models.RefreshToken.user_id == user_id,
            models.RefreshToken.oauth2_grant_id.is_(None),
        )
        .scalar_subquery()
    )
    # Delete access tokens before refresh tokens, for the reason given in end_sessions.
    access_token_ids = [
        AccessTokenId(id_)
        async for id_ in await session.stream_scalars(
            delete(models.AccessToken)
            .where(models.AccessToken.refresh_token_id.in_(browser_refresh_token_ids))
            .returning(models.AccessToken.id)
        )
    ]
    refresh_token_ids = [
        RefreshTokenId(id_)
        async for id_ in await session.stream_scalars(
            delete(models.RefreshToken)
            .where(
                models.RefreshToken.user_id == user_id,
                models.RefreshToken.oauth2_grant_id.is_(None),
            )
            .returning(models.RefreshToken.id)
        )
    ]
    return access_token_ids, refresh_token_ids


async def _delete_qr_sign_in_requests(session: AsyncSession, user_id: int) -> None:
    await session.execute(
        delete(models.QrSignInRequest).where(models.QrSignInRequest.user_id == user_id)
    )


def _scopes_tuple(scopes: Optional[list[str]]) -> Optional[tuple[str, ...]]:
    if scopes is None:
        return None
    return tuple(scopes)


def _fail_closed_subject(
    user_id: int,
    *,
    grant_id: Optional[int],
    scopes: Optional[tuple[str, ...]],
) -> Optional[UserId]:
    """Return None (invalid claims) when a grant-linked row has NULL scopes.

    Legacy tokens with no grant keep full-role access when scopes is NULL.
    A grant-linked token without scopes is a bug or tampering — never escalate.
    """
    if grant_id is not None and scopes is None:
        return None
    return UserId(user_id)


class _SigningKey:
    """HMAC key installed at startup. An absent key rejects every token."""

    def __init__(self) -> None:
        self._key: Optional[OctKey] = None
        self.require_stored_hash = True

    def set(self, key: str | bytes, *, require_stored_hash: bool) -> None:
        self._key = OctKey.import_key(key)
        self.require_stored_hash = require_stored_hash

    def get(self) -> Optional[OctKey]:
        return self._key


class JwtStore:
    """Issue and validate Phoenix tokens against stored claims and hashes."""

    def __init__(
        self,
        db: DbSessionFactory,
        algorithm: str = JWT_ALGORITHM,
        sleep_seconds: int = 10,
        **kwargs: Any,
    ) -> None:
        """
        Args:
            sleep_seconds: Token cache refresh interval in seconds.
        """
        super().__init__(**kwargs)
        self._db = db
        self._signing = _SigningKey()
        args = (db, self._signing, algorithm, sleep_seconds)
        self._password_reset_token_store = _PasswordResetTokenStore(*args, **kwargs)
        self._access_token_store = _AccessTokenStore(*args, **kwargs)
        self._refresh_token_store = _RefreshTokenStore(*args, **kwargs)
        self._api_key_store = _ApiKeyStore(*args, **kwargs)

    def set_signing_key(self, key: str | bytes, *, require_stored_hash: bool) -> None:
        """Install the HMAC key for token issuance and validation.

        Args:
            key: PHOENIX_SECRET or a 32-byte deployment-seed key.
            require_stored_hash: Reject hashless rows when true. Required for seed-derived keys.
        """
        self._signing.set(key, require_stored_hash=require_stored_hash)

    @cached_property
    def _stores(self) -> tuple[DaemonTask, ...]:
        return tuple(dt for dt in self.__dict__.values() if isinstance(dt, _Store))

    async def __aenter__(self) -> None:
        await gather(*(s.__aenter__() for s in self._stores))

    async def __aexit__(self, *args: Any, **kwargs: Any) -> None:
        await gather(*(s.__aexit__(*args, **kwargs) for s in self._stores))

    def _parse_token_id(self, token: Token) -> Optional[TokenId]:
        if (key := self._signing.get()) is None:
            return None
        try:
            decoded = jwt.decode(str(token), key)
        except (JoseError, ValueError, TypeError, RecursionError):
            return None
        claims = decoded.claims
        if not isinstance(claims, Mapping):
            return None
        jti = claims.get("jti")
        if not isinstance(jti, str):
            return None
        return TokenId.parse(jti)

    async def read(self, token: Token) -> Optional[ClaimSet]:
        if (token_id := self._parse_token_id(token)) is None:
            return None
        store = self._store_for(token_id)
        claims: Optional[ClaimSet] = await store.get(token_id)
        if claims is None or not store.matches(token_id, token):
            return None
        return claims

    def _store_for(self, token_id: TokenId) -> "_Store[Any, Any, Any, Any]":
        if isinstance(token_id, PasswordResetTokenId):
            return self._password_reset_token_store
        if isinstance(token_id, AccessTokenId):
            return self._access_token_store
        if isinstance(token_id, RefreshTokenId):
            return self._refresh_token_store
        if isinstance(token_id, ApiKeyId):
            return self._api_key_store
        raise TypeError(f"Unsupported token id: {token_id!r}")

    async def consumed_refresh_token_grant_id(self, token: Token) -> Optional[int]:
        """Return the grant of a refresh token that was already spent in a rotation.

        Rotation retains the spent token as a tombstone instead of deleting it, so a token
        that is presented after it was exchanged is still recognizable, and the row still
        names the grant it belonged to. Returns None for anything that is not such a
        tombstone — an unknown token, an expired one already swept, or a web-session token
        that belongs to no grant.
        """
        token_id = self._parse_token_id(token)
        if not isinstance(token_id, RefreshTokenId):
            return None
        return await self._refresh_token_store.consumed_grant_id(token_id, token)

    @singledispatchmethod
    async def _evict(self, _: TokenId) -> Optional[ClaimSet]:
        return None

    @_evict.register
    async def _(self, token_id: PasswordResetTokenId) -> Optional[ClaimSet]:
        return await self._password_reset_token_store.evict(token_id)

    @_evict.register
    async def _(self, token_id: AccessTokenId) -> Optional[ClaimSet]:
        return await self._access_token_store.evict(token_id)

    @_evict.register
    async def _(self, token_id: RefreshTokenId) -> Optional[ClaimSet]:
        return await self._refresh_token_store.evict(token_id)

    @_evict.register
    async def _(self, token_id: ApiKeyId) -> Optional[ClaimSet]:
        return await self._api_key_store.evict(token_id)

    async def create_password_reset_token(
        self,
        claim: PasswordResetTokenClaims,
    ) -> tuple[PasswordResetToken, PasswordResetTokenId]:
        return await self._password_reset_token_store.create(claim)

    async def create_access_token(
        self,
        claim: AccessTokenClaims,
    ) -> tuple[AccessToken, AccessTokenId]:
        return await self._access_token_store.create(claim)

    async def create_refresh_token(
        self,
        claim: RefreshTokenClaims,
    ) -> tuple[RefreshToken, RefreshTokenId]:
        return await self._refresh_token_store.create(claim)

    async def consume_refresh_token(self, token_id: RefreshTokenId) -> bool:
        """Atomically delete a refresh token if it has not already been consumed."""
        return await self._refresh_token_store.consume(token_id)

    async def create_api_key(
        self,
        claim: ApiKeyClaims,
    ) -> tuple[ApiKey, ApiKeyId]:
        return await self._api_key_store.create(claim)

    async def revoke(self, *token_ids: TokenId) -> None:
        if not token_ids:
            return
        password_reset_token_ids: list[PasswordResetTokenId] = []
        access_token_ids: list[AccessTokenId] = []
        refresh_token_ids: list[RefreshTokenId] = []
        api_key_ids: list[ApiKeyId] = []
        for token_id in token_ids:
            if isinstance(token_id, PasswordResetTokenId):
                password_reset_token_ids.append(token_id)
            elif isinstance(token_id, AccessTokenId):
                access_token_ids.append(token_id)
            elif isinstance(token_id, RefreshTokenId):
                refresh_token_ids.append(token_id)
            elif isinstance(token_id, ApiKeyId):
                api_key_ids.append(token_id)
        coroutines: list[Coroutine[None, None, None]] = []
        if password_reset_token_ids:
            coroutines.append(self._password_reset_token_store.revoke(*password_reset_token_ids))
        if access_token_ids:
            coroutines.append(self._access_token_store.revoke(*access_token_ids))
        if refresh_token_ids:
            coroutines.append(self._refresh_token_store.revoke(*refresh_token_ids))
        if api_key_ids:
            coroutines.append(self._api_key_store.revoke(*api_key_ids))
        await gather(*coroutines)

    async def log_out(self, user_id: UserId) -> None:
        async with self._db() as session:
            access_token_ids, refresh_token_ids = await end_sessions(session, int(user_id))
        for token_id in (*access_token_ids, *refresh_token_ids):
            await self._evict(token_id)

    async def log_out_of_browsers(self, user_id: UserId) -> None:
        async with self._db() as session:
            access_token_ids, refresh_token_ids = await end_browser_sessions(session, int(user_id))
        for token_id in (*access_token_ids, *refresh_token_ids):
            await self._evict(token_id)


_TokenT = TypeVar("_TokenT", bound=Token)
_TokenIdT = TypeVar("_TokenIdT", bound=TokenId)
_ClaimSetT = TypeVar("_ClaimSetT", bound=ClaimSet)
_RecordT = TypeVar(
    "_RecordT",
    models.PasswordResetToken,
    models.AccessToken,
    models.RefreshToken,
    models.ApiKey,
)


class _Claims(Generic[_TokenIdT, _ClaimSetT]):
    def __init__(self) -> None:
        self._cache: dict[_TokenIdT, _ClaimSetT] = {}
        self._token_hashes: dict[_TokenIdT, Optional[bytes]] = {}

    def put(self, token_id: _TokenIdT, claim: _ClaimSetT, token_hash: Optional[bytes]) -> None:
        self[token_id] = claim
        self._token_hashes[token_id] = token_hash

    def token_hash(self, token_id: _TokenIdT) -> Optional[bytes]:
        return self._token_hashes.get(token_id)

    def __getitem__(self, token_id: _TokenIdT) -> Optional[_ClaimSetT]:
        claim = self._cache.get(token_id)
        return deepcopy(claim) if claim else None

    def __setitem__(self, token_id: _TokenIdT, claim: _ClaimSetT) -> None:
        self._cache[token_id] = deepcopy(claim)

    def get(self, token_id: _TokenIdT) -> Optional[_ClaimSetT]:
        claim = self._cache.get(token_id)
        return deepcopy(claim) if claim else None

    def pop(
        self, token_id: _TokenIdT, default: Optional[_ClaimSetT] = None
    ) -> Optional[_ClaimSetT]:
        self._token_hashes.pop(token_id, None)
        claim = self._cache.pop(token_id, default)
        return deepcopy(claim) if claim else None


class _Store(DaemonTask, Generic[_ClaimSetT, _TokenT, _TokenIdT, _RecordT], ABC):
    _table: type[_RecordT]
    _token_id: Callable[[int], _TokenIdT]
    _token: Callable[[str], _TokenT]

    def __init__(
        self,
        db: DbSessionFactory,
        signing: _SigningKey,
        algorithm: str = JWT_ALGORITHM,
        sleep_seconds: int = 10,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._db = db
        self._seconds = sleep_seconds
        self._claims: _Claims[_TokenIdT, _ClaimSetT] = _Claims()
        self._signing = signing
        self._algorithm = algorithm

    def _encode(self, claim: ClaimSet) -> str:
        key = self._signing.get()
        if key is None:
            raise RuntimeError("token signing key is not configured")
        payload: dict[str, Any] = {
            "jti": claim.token_id,
            TOKEN_RANDOM_CLAIM: secrets.token_urlsafe(TOKEN_RANDOM_BYTES),
        }
        header = {"alg": self._algorithm}
        return jwt.encode(header, payload, key)

    def matches(self, token_id: _TokenIdT, token: Token) -> bool:
        return self._hash_matches(self._claims.token_hash(token_id), token)

    def _hash_matches(self, stored_hash: Optional[bytes], token: Token) -> bool:
        if stored_hash is None:
            # Database readers can derive the seed key; hashless rows require PHOENIX_SECRET.
            return not self._signing.require_stored_hash
        # Both sides are SHA-256 digests, so a timing difference reveals nothing usable.
        return stored_hash == compute_token_hash(str(token))

    async def get(self, token_id: _TokenIdT) -> Optional[_ClaimSetT]:
        if claims := self._claims.get(token_id):
            return claims
        stmt = self._update_stmt.where(self._table.id == int(token_id))
        async with self._db() as session:
            record = (await session.execute(stmt)).first()
        if not record:
            return None
        token, role = record
        _, claims = self._from_db(token, role)
        self._claims.put(token_id, claims, token.token_hash)
        return claims

    async def evict(self, token_id: _TokenIdT) -> Optional[_ClaimSetT]:
        return self._claims.pop(token_id, None)

    async def revoke(self, *token_ids: _TokenIdT) -> None:
        if not token_ids:
            return
        for token_id in token_ids:
            await self.evict(token_id)
        stmt = delete(self._table).where(self._table.id.in_(map(int, token_ids)))
        async with self._db() as session:
            await session.execute(stmt)

    async def consume(self, token_id: _TokenIdT) -> bool:
        stmt = delete(self._table).where(self._table.id == int(token_id)).returning(self._table.id)
        async with self._db() as session:
            deleted_id = await session.scalar(stmt)
        if deleted_id is None:
            return False
        await self.evict(token_id)
        return True

    @abstractmethod
    def _from_db(self, record: _RecordT, role: UserRoleName) -> tuple[_TokenIdT, _ClaimSetT]: ...

    @abstractmethod
    def _to_db(self, claims: _ClaimSetT) -> _RecordT: ...

    async def create(self, claim: _ClaimSetT) -> tuple[_TokenT, _TokenIdT]:
        record = self._to_db(claim)
        async with self._db() as session:
            session.add(record)
            await session.flush()
            token_id = self._token_id(record.id)
            claim = replace(claim, token_id=token_id)
            encoded = self._encode(claim)
            record.token_hash = compute_token_hash(encoded)
        self._claims.put(token_id, claim, record.token_hash)
        return self._token(encoded), token_id

    async def _update(self) -> None:
        claims: _Claims[_TokenIdT, _ClaimSetT] = _Claims()
        async with self._db() as session:
            async with session.begin_nested():
                await self._delete_expired_tokens(session)
            async with session.begin_nested():
                async for record, role in await session.stream(self._update_stmt):
                    token_id, claim_set = self._from_db(record, role)
                    claims.put(token_id, claim_set, record.token_hash)
        self._claims = claims

    @cached_property
    def _update_stmt(self) -> Select[_RecordT, UserRoleName]:
        return (
            select(self._table, models.UserRole.name)
            .join_from(self._table, models.User)
            .join_from(models.User, models.UserRole)
        )

    async def _delete_expired_tokens(self, session: Any) -> None:
        now = datetime.now(timezone.utc)
        # Per JWT RFC 7519 Section 4.1.4, tokens expire "on or after" the expiration time.
        # Use <= to include tokens expiring at exactly this moment.
        await session.execute(delete(self._table).where(self._table.expires_at <= now))

    async def _run(self) -> None:
        while self._running:
            self._tasks.append(create_task(self._update()))
            await self._tasks[-1]
            self._tasks.pop()
            self._tasks.append(create_task(sleep(self._seconds)))
            await self._tasks[-1]
            self._tasks.pop()


class _PasswordResetTokenStore(
    _Store[
        PasswordResetTokenClaims,
        PasswordResetToken,
        PasswordResetTokenId,
        models.PasswordResetToken,
    ]
):
    _table = models.PasswordResetToken
    _token_id = PasswordResetTokenId
    _token = PasswordResetToken

    async def create(
        self, claim: PasswordResetTokenClaims
    ) -> tuple[PasswordResetToken, PasswordResetTokenId]:
        record = self._to_db(claim)
        async with self._db() as session:
            # Lock the user because the first reset token has no row to lock.
            await session.execute(
                select(models.User.id).where(models.User.id == record.user_id).with_for_update()
            )
            replaced_ids = [
                self._token_id(id_)
                async for id_ in await session.stream_scalars(
                    delete(self._table)
                    .where(self._table.user_id == record.user_id)
                    .returning(self._table.id)
                )
            ]
            session.add(record)
            await session.flush()
            token_id = self._token_id(record.id)
            claim = replace(claim, token_id=token_id)
            encoded = self._encode(claim)
            record.token_hash = compute_token_hash(encoded)
            for replaced_id in replaced_ids:
                await self.evict(replaced_id)
            self._claims.put(token_id, claim, record.token_hash)
        return self._token(encoded), token_id

    def _from_db(
        self,
        record: models.PasswordResetToken,
        user_role: UserRoleName,
    ) -> tuple[PasswordResetTokenId, PasswordResetTokenClaims]:
        token_id = PasswordResetTokenId(record.id)
        return token_id, PasswordResetTokenClaims(
            token_id=token_id,
            subject=UserId(record.user_id),
            issued_at=record.created_at,
            expiration_time=record.expires_at,
            attributes=PasswordResetTokenAttributes(
                user_role=user_role,
            ),
        )

    def _to_db(self, claim: PasswordResetTokenClaims) -> models.PasswordResetToken:
        assert claim.expiration_time
        assert claim.subject
        user_id = int(claim.subject)
        return models.PasswordResetToken(
            user_id=user_id,
            created_at=claim.issued_at,
            expires_at=claim.expiration_time,
        )


class _AccessTokenStore(
    _Store[
        AccessTokenClaims,
        AccessToken,
        AccessTokenId,
        models.AccessToken,
    ]
):
    _table = models.AccessToken
    _token_id = AccessTokenId
    _token = AccessToken

    @cached_property
    def _update_stmt(self) -> Select[*tuple[Any, ...]]:
        # Join the paired refresh token so grant linkage (oauth2_grant_id) is
        # available without a second query. Access-token rows do not store
        # oauth2_grant_id themselves — only the denormalized scopes snapshot.
        #
        # The join is also what ends an access token's life when its refresh token is
        # spent: rotation retains the spent refresh row as a tombstone, so the join alone
        # would still match it. Requiring the refresh token to be live keeps an access
        # token from outliving the refresh token it was minted alongside.
        return (
            select(
                self._table,
                models.UserRole.name,
                models.RefreshToken.oauth2_grant_id,
            )
            .join_from(self._table, models.User)
            .join_from(models.User, models.UserRole)
            .join(
                models.RefreshToken,
                models.RefreshToken.id == self._table.refresh_token_id,
            )
            .where(models.RefreshToken.consumed_at.is_(None))
        )

    async def get(self, token_id: AccessTokenId) -> Optional[AccessTokenClaims]:
        if claims := self._claims.get(token_id):
            return claims
        stmt = self._update_stmt.where(self._table.id == int(token_id))
        async with self._db() as session:
            record = (await session.execute(stmt)).first()
        if not record:
            return None
        token, role, grant_id = record
        _, claims = self._from_db(token, role, grant_id=grant_id)
        self._claims.put(token_id, claims, token.token_hash)
        return claims

    async def _update(self) -> None:
        claims: _Claims[AccessTokenId, AccessTokenClaims] = _Claims()
        async with self._db() as session:
            async with session.begin_nested():
                await self._delete_expired_tokens(session)
            async with session.begin_nested():
                async for record, role, grant_id in await session.stream(self._update_stmt):
                    token_id, claim_set = self._from_db(record, role, grant_id=grant_id)
                    claims.put(token_id, claim_set, record.token_hash)
        self._claims = claims

    def _from_db(
        self,
        record: models.AccessToken,
        user_role: UserRoleName,
        grant_id: Optional[int] = None,
    ) -> tuple[AccessTokenId, AccessTokenClaims]:
        token_id = AccessTokenId(record.id)
        refresh_token_id = RefreshTokenId(record.refresh_token_id)
        scopes = _scopes_tuple(record.scopes)
        return token_id, AccessTokenClaims(
            token_id=token_id,
            subject=_fail_closed_subject(record.user_id, grant_id=grant_id, scopes=scopes),
            audience=_scopes_tuple(record.audience),
            issued_at=record.created_at,
            expiration_time=record.expires_at,
            attributes=AccessTokenAttributes(
                user_role=user_role,
                refresh_token_id=refresh_token_id,
                grant_id=grant_id,
                scopes=scopes,
            ),
        )

    def _to_db(self, claim: AccessTokenClaims) -> models.AccessToken:
        assert claim.expiration_time
        assert claim.subject
        user_id = int(claim.subject)
        assert claim.attributes
        refresh_token_id = int(claim.attributes.refresh_token_id)
        return models.AccessToken(
            user_id=user_id,
            created_at=claim.issued_at,
            expires_at=claim.expiration_time,
            refresh_token_id=refresh_token_id,
            scopes=list(claim.attributes.scopes) if claim.attributes.scopes is not None else None,
            audience=list(claim.audience) if claim.audience is not None else None,
        )


class _RefreshTokenStore(
    _Store[
        RefreshTokenClaims,
        RefreshToken,
        RefreshTokenId,
        models.RefreshToken,
    ]
):
    _table = models.RefreshToken
    _token_id = RefreshTokenId
    _token = RefreshToken

    def _from_db(
        self,
        record: models.RefreshToken,
        user_role: UserRoleName,
    ) -> tuple[RefreshTokenId, RefreshTokenClaims]:
        token_id = RefreshTokenId(record.id)
        scopes = _scopes_tuple(record.scopes)
        grant_id = record.oauth2_grant_id
        return token_id, RefreshTokenClaims(
            token_id=token_id,
            subject=_fail_closed_subject(record.user_id, grant_id=grant_id, scopes=scopes),
            audience=_scopes_tuple(record.audience),
            issued_at=record.created_at,
            expiration_time=record.expires_at,
            attributes=RefreshTokenAttributes(
                user_role=user_role,
                grant_id=grant_id,
                scopes=scopes,
            ),
        )

    def _to_db(self, claims: RefreshTokenClaims) -> models.RefreshToken:
        assert claims.expiration_time
        assert claims.subject
        user_id = int(claims.subject)
        assert claims.attributes
        return models.RefreshToken(
            user_id=user_id,
            created_at=claims.issued_at,
            expires_at=claims.expiration_time,
            oauth2_grant_id=claims.attributes.grant_id,
            scopes=list(claims.attributes.scopes) if claims.attributes.scopes is not None else None,
            audience=list(claims.audience) if claims.audience is not None else None,
        )

    @cached_property
    def _update_stmt(self) -> Select[*tuple[Any, ...]]:
        # A consumed row is a tombstone, not a credential. Excluding it here is what makes
        # retention safe: without this filter a rotated-away token would keep hydrating
        # into the claims cache and would go on authenticating indefinitely.
        return (
            select(self._table, models.UserRole.name)
            .join_from(self._table, models.User)
            .join_from(models.User, models.UserRole)
            .where(self._table.consumed_at.is_(None))
        )

    async def consume(self, token_id: RefreshTokenId) -> bool:
        # Mark the row spent rather than deleting it, so that a later presentation of the
        # same token is still attributable to its grant. The condition on consumed_at is
        # what makes this single-use: concurrent redemptions both reach the UPDATE, but
        # only the one that observes a live row matches and returns an id.
        stmt = (
            update(self._table)
            .where(
                self._table.id == int(token_id),
                self._table.consumed_at.is_(None),
            )
            .values(consumed_at=datetime.now(timezone.utc))
            .returning(self._table.id)
        )
        async with self._db() as session:
            consumed_id = await session.scalar(stmt)
        if consumed_id is None:
            return False
        await self.evict(token_id)
        return True

    async def consumed_grant_id(self, token_id: RefreshTokenId, token: Token) -> Optional[int]:
        stmt = select(self._table.oauth2_grant_id, self._table.token_hash).where(
            self._table.id == int(token_id),
            self._table.consumed_at.is_not(None),
        )
        async with self._db() as session:
            row = (await session.execute(stmt)).first()
        if row is None:
            return None
        grant_id, stored_hash = row
        # Authenticate replays before reporting them: reporting revokes the entire grant.
        if not self._hash_matches(stored_hash, token):
            return None
        return grant_id

    async def _update(self) -> None:
        await super()._update()
        # Sweep expired authorization codes and QR code sign-in requests alongside the
        # refresh-token cache reload.
        now = datetime.now(timezone.utc)
        async with self._db() as session:
            await session.execute(
                delete(models.OAuth2AuthorizationCode).where(
                    models.OAuth2AuthorizationCode.expires_at <= now
                )
            )
            await session.execute(
                delete(models.QrSignInRequest).where(models.QrSignInRequest.expires_at <= now)
            )
        if get_env_enable_prometheus():
            from phoenix.server.prometheus import JWT_STORE_TOKENS_ACTIVE

            JWT_STORE_TOKENS_ACTIVE.set(len(self._claims._cache))


class _ApiKeyStore(
    _Store[
        ApiKeyClaims,
        ApiKey,
        ApiKeyId,
        models.ApiKey,
    ]
):
    _table = models.ApiKey
    _token_id = ApiKeyId
    _token = ApiKey

    def _from_db(
        self,
        record: models.ApiKey,
        user_role: UserRoleName,
    ) -> tuple[ApiKeyId, ApiKeyClaims]:
        token_id = ApiKeyId(record.id)
        return token_id, ApiKeyClaims(
            token_id=token_id,
            subject=UserId(record.user_id),
            issued_at=record.created_at,
            expiration_time=record.expires_at,
            attributes=ApiKeyAttributes(
                user_role=user_role,
                name=record.name,
                description=record.description,
            ),
        )

    def _to_db(self, claims: ApiKeyClaims) -> models.ApiKey:
        assert claims.attributes
        assert claims.attributes.name
        assert claims.subject
        user_id = int(claims.subject)
        return models.ApiKey(
            user_id=user_id,
            name=claims.attributes.name,
            description=claims.attributes.description or None,
            created_at=claims.issued_at,
            expires_at=claims.expiration_time or None,
        )

    async def _update(self) -> None:
        await super()._update()
        if get_env_enable_prometheus():
            from phoenix.server.prometheus import JWT_STORE_API_KEYS_ACTIVE

            JWT_STORE_API_KEYS_ACTIVE.set(len(self._claims._cache))
