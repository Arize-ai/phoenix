import hashlib
import hmac
from base64 import b64decode, b64encode
from secrets import token_bytes

_SECRET_PREFIX = "whsec_"
_MIN_KEY_BYTES = 24
_MAX_KEY_BYTES = 64


def generate_signing_secret() -> str:
    return _SECRET_PREFIX + b64encode(token_bytes(32)).decode("ascii")


def decode_signing_secret(secret: str) -> bytes:
    """Returns the key of a Standard Webhooks signing secret, which is `whsec_` followed by the
    base64 encoding of 24 to 64 bytes. Raises ValueError for any other secret."""
    if not secret.startswith(_SECRET_PREFIX):
        raise ValueError(f"The signing secret does not start with {_SECRET_PREFIX}")
    key = b64decode(secret.removeprefix(_SECRET_PREFIX), validate=True)
    if not _MIN_KEY_BYTES <= len(key) <= _MAX_KEY_BYTES:
        raise ValueError(
            f"The signing secret does not encode {_MIN_KEY_BYTES} to {_MAX_KEY_BYTES} bytes"
        )
    return key


def sign_webhook(*, secret: str, event_id: str, timestamp: str, body: bytes) -> str:
    """Returns the `webhook-signature` header value for a request."""
    key = decode_signing_secret(secret)
    signed_content = f"{event_id}.{timestamp}.".encode() + body
    digest = hmac.new(key, signed_content, hashlib.sha256).digest()
    return f"v1,{b64encode(digest).decode('ascii')}"
