from collections.abc import Mapping
from typing import Optional

import strawberry

from phoenix.server.api.types.SealedString import SealedString


@strawberry.type(description="An HTTP header a custom provider sends with each request.")
class ProviderHeader:
    name: str
    value: SealedString


def to_provider_headers(headers: Optional[Mapping[str, str]]) -> Optional[list[ProviderHeader]]:
    if not headers:
        return None
    return [ProviderHeader(name=name, value=SealedString(value)) for name, value in headers.items()]
