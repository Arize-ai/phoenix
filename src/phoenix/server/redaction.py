"""Cross-replica redaction for transient payloads.

RedactorMiddleware binds the request redactor. get_redactor() raises
RedactorNotBoundError outside a bound context to prevent plaintext disclosure.

Redacted values remain valid across replicas and restarts while the deployment
seed and PHOENIX_SECRET are unchanged.

Two kinds of token share one wire envelope, ``<DELIM>REDACTED<DELIM><preview><DELIM><payload>``.
Plain tokens carry a Fernet payload. Bound tokens carry base64 of an AES-GCM nonce and
ciphertext, authenticated against a caller-supplied context so they decrypt only there.

Plaintexts of at least 32 characters expose a four-character suffix preview.
Treat previews as partial secret disclosure wherever redacted values are stored.
"""

import base64
import binascii
from contextvars import ContextVar
from secrets import token_bytes

from cryptography.exceptions import InvalidTag
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_FERNET_KEY_LENGTH = 32

# U+E000 (Private Use Area) as a universal delimiter. Unassigned in Unicode
# and not produced by keyboards/editors, so it can't appear in legitimate
# user-submitted text. Plain and bound tokens share one envelope: three delimited
# segments followed by the payload:
#   <DELIM>REDACTED<DELIM><preview><DELIM><payload>
# The payload is a Fernet token for plain tokens (``redact``) and urlsafe base64 of
# nonce + AES-GCM ciphertext for bound tokens (``redact_bound``).
# Examples:
#   \ue000REDACTED\ue000\ue000gAAAA...        (preview omitted)
#   \ue000REDACTED\ue000wxyz\ue000gAAAA...    (preview embedded, last 4 chars)
_DELIM = "\ue000"
_MARKER = "REDACTED"
_PREVIEW_TAIL = 4
# Don't include a preview unless the plaintext is at least this long. At 32
# chars the 4-char tail preview leaks 12.5% of the string.
_MIN_LEN_FOR_PREVIEW = 32
_WIRE_PREFIX = f"{_DELIM}{_MARKER}{_DELIM}"

# Distinct HKDF label so bound tokens never share a key with plain Fernet tokens.
_BOUND_KEY_INFO = b"phoenix.redaction.bound-token.v1"
_BOUND_NONCE_LENGTH = 12


def has_redaction_prefix(value: str) -> bool:
    """Return whether the value is shaped like a redacted token rather than plaintext."""
    return value.startswith(_WIRE_PREFIX)


class BoundTokenError(ValueError):
    """Raised when a bound token is malformed or was issued for a different context."""


class Redactor:
    """Symmetric redact/unredact with the deployment redaction key."""

    def __init__(self, key: bytes) -> None:
        if len(key) != _FERNET_KEY_LENGTH:
            raise ValueError("redaction key must be 32 bytes")
        self._fernet = Fernet(base64.urlsafe_b64encode(key))
        self._bound_cipher = AESGCM(
            HKDF(
                algorithm=hashes.SHA256(),
                length=_FERNET_KEY_LENGTH,
                salt=None,
                info=_BOUND_KEY_INFO,
            ).derive(key)
        )

    @staticmethod
    def _build_preview(data: str) -> str:
        """Return the last N chars of plaintext, or empty when not safe/eligible.

        Presentation (ellipsis, dots, mask glyphs) is the frontend's responsibility.
        """
        if len(data) < _MIN_LEN_FOR_PREVIEW:
            return ""
        tail = data[-_PREVIEW_TAIL:]
        # The only character that would break the wire-format parser is the
        # delimiter itself. PUA can't appear in legitimate keys, but guard
        # defensively anyway.
        if _DELIM in tail:
            return ""
        return tail

    def redact(self, data: str) -> str:
        if not data:
            return data
        token = self._fernet.encrypt(data.encode("utf-8")).decode("ascii")
        preview = self._build_preview(data)
        return f"{_WIRE_PREFIX}{preview}{_DELIM}{token}"

    def unredact(self, token: str) -> str:
        if not token.startswith(_WIRE_PREFIX):
            return token
        rest = token[len(_WIRE_PREFIX) :]
        _, sep, payload = rest.partition(_DELIM)
        if not sep or not payload:
            return token
        return self._fernet.decrypt(payload.encode("ascii")).decode("utf-8")

    def redact_bound(self, *, plaintext: str, context: str) -> str:
        """Redact plaintext into a token that only decrypts under the same context.

        The context is authenticated but not stored in the token, so a token
        copied into a request whose server-computed context differs is rejected.
        The wire format matches ``redact`` so clients treat both alike.
        """
        if not plaintext:
            return plaintext
        nonce = token_bytes(_BOUND_NONCE_LENGTH)
        ciphertext = self._bound_cipher.encrypt(
            nonce, plaintext.encode("utf-8"), context.encode("utf-8")
        )
        payload = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
        preview = self._build_preview(plaintext)
        return f"{_WIRE_PREFIX}{preview}{_DELIM}{payload}"

    def unredact_bound(self, *, token: str, context: str) -> str:
        """Recover the plaintext of a bound token.

        Raises:
            BoundTokenError: if the token is malformed, was not produced by
                ``redact_bound``, or was issued for a different context.
        """
        if not has_redaction_prefix(token):
            raise BoundTokenError("not a redacted token")
        _, sep, payload = token[len(_WIRE_PREFIX) :].partition(_DELIM)
        if not sep or not payload:
            raise BoundTokenError("malformed token")
        try:
            raw = base64.urlsafe_b64decode(payload.encode("ascii"))
            if len(raw) <= _BOUND_NONCE_LENGTH:
                raise BoundTokenError("malformed token")
            plaintext = self._bound_cipher.decrypt(
                raw[:_BOUND_NONCE_LENGTH], raw[_BOUND_NONCE_LENGTH:], context.encode("utf-8")
            )
            return plaintext.decode("utf-8")
        except (InvalidTag, binascii.Error, UnicodeError) as error:
            raise BoundTokenError("token does not match its context") from error


# No default — access via `get_redactor()` which raises if unbound.
current_redactor: ContextVar[Redactor] = ContextVar("current_redactor")


class RedactorNotBoundError(RuntimeError):
    """Raised when `current_redactor` is accessed outside a bound context.

    A bound context is any code path that runs under `RedactorMiddleware`.
    This error usually indicates either missing middleware registration or
    a call from a background task / thread pool that didn't copy the
    request's context. We fail loudly rather than pass through: silent
    pass-through would leak plaintext secrets on the wire.
    """


def get_redactor() -> Redactor:
    """Return the `Redactor` bound to the current request context.

    Raises:
        RedactorNotBoundError: if no redactor is bound. Indicates a missing
            `RedactorMiddleware` or a call from outside an HTTP request.
    """
    try:
        return current_redactor.get()
    except LookupError as e:
        raise RedactorNotBoundError(
            "No Redactor is bound to the current context. Ensure RedactorMiddleware "
            "is registered, or invoke through an HTTP request (not a background "
            "task or thread pool that did not copy the request's context)."
        ) from e
