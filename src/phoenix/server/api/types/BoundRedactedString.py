from typing import NewType

import strawberry

from phoenix.server.api.exceptions import BadRequest

# NewType (not an alias) so StrawberryConfig.scalar_map can distinguish this
# from a plain `str` and wire the custom serialize/parse_value below.
BoundRedactedString = NewType("BoundRedactedString", str)


def _parse_value(value: object) -> str:
    if not isinstance(value, str):
        raise BadRequest("Credential values must be strings.")
    return value


bound_redacted_string_scalar_definition = strawberry.scalar(
    name="BoundRedactedString",
    description=(
        "A credential on output is a token bound to the provider, the credential's "
        "field, and the provider's destination, so it only decrypts for that exact "
        "combination. On input it is either plaintext or such a token; the resolver "
        "decides, because only it knows the context the token must match."
    ),
    serialize=str,
    parse_value=_parse_value,
)
