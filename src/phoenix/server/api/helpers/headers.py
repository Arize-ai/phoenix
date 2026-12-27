import re
from collections.abc import Iterable
from typing import Optional

from phoenix.server.redaction import has_redaction_prefix

_HEADER_NAME_PATTERN = re.compile(r"[A-Za-z0-9!#$%&'*+\-.^_`|~]+")
"""An RFC 7230 token."""

_HEADER_VALUE_PATTERN = re.compile(r"[\t\x20-\x7e]*")
"""Visible ASCII, spaces and tabs. Line breaks would let a value inject headers."""


class InvalidHeaderError(ValueError):
    """A header can't be sent as given. The message never includes a header value."""


class DuplicateHeaderError(InvalidHeaderError):
    """Two headers share a name, which HTTP compares case-insensitively."""


def build_headers(headers: Optional[Iterable[tuple[str, str]]]) -> Optional[dict[str, str]]:
    """Build a header mapping from name/value pairs, dropping blank names and values.

    A value may be a token the server issued for a stored value; tokens are checked when
    they are opened, not here.

    Raises:
        InvalidHeaderError: A name is not an HTTP token, or a value has characters other
            than visible ASCII, spaces and tabs.
        DuplicateHeaderError: Two headers have the same name, ignoring case.
    """
    built: dict[str, str] = {}
    seen: set[str] = set()
    for name, value in headers or ():
        name = name.strip()
        if not name or not value.strip():
            continue
        if not _HEADER_NAME_PATTERN.fullmatch(name):
            raise InvalidHeaderError(
                "Header names may only contain letters, digits and !#$%&'*+-.^_`|~."
            )
        if not has_redaction_prefix(value) and not _HEADER_VALUE_PATTERN.fullmatch(value):
            raise InvalidHeaderError(
                f'The value of header "{name}" may only contain visible ASCII characters, '
                "spaces and tabs."
            )
        if (key := name.lower()) in seen:
            raise DuplicateHeaderError(f'Header "{name}" is set more than once.')
        seen.add(key)
        built[name] = value
    return built or None
