from typing import NewType

import strawberry

from phoenix.server.api.exceptions import BadRequest
from phoenix.server.redaction import has_redaction_prefix

SealedString = NewType("SealedString", str)


def _serialize(value: object) -> str:
    """Pass through redacted tokens and empty strings; refuse anything else.

    Emitting any other string would send a secret to the client in plaintext.
    """
    if not isinstance(value, str) or (value and not has_redaction_prefix(value)):
        raise TypeError("SealedString can only serialize redacted tokens")
    return value


def _parse_value(value: object) -> SealedString:
    if not isinstance(value, str):
        raise BadRequest("Sealed values must be strings.")
    return SealedString(value)


sealed_string_scalar_definition = strawberry.scalar(
    name="SealedString",
    description=(
        "An opaque value issued by the server, which it can open only in the context it "
        "was issued for. Send it back unchanged to keep the stored value, or send "
        "plaintext to replace it."
    ),
    serialize=_serialize,
    parse_value=_parse_value,
)
