"""Signs webhook requests as the Standard Webhooks specification describes."""

import hashlib
import hmac
from base64 import b64decode, b64encode
from secrets import token_bytes

_SECRET_PREFIX = "whsec_"


def generate_signing_secret() -> str:
    """Returns a new signing secret: 32 random bytes in base64, after the `whsec_` prefix."""
    return _SECRET_PREFIX + b64encode(token_bytes(32)).decode("ascii")


def sign_webhook(*, secret: str, event_id: str, timestamp: str, body: bytes) -> str:
    """Returns the `webhook-signature` header value for a request."""
    key = b64decode(secret.removeprefix(_SECRET_PREFIX))
    signed_content = f"{event_id}.{timestamp}.".encode() + body
    digest = hmac.new(key, signed_content, hashlib.sha256).digest()
    return f"v1,{b64encode(digest).decode('ascii')}"
