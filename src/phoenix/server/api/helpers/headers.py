from collections.abc import Iterable
from typing import Optional


class DuplicateHeaderError(ValueError):
    """Two headers share a name, which HTTP compares case-insensitively."""


def build_headers(headers: Optional[Iterable[tuple[str, str]]]) -> Optional[dict[str, str]]:
    """Build a header mapping from name/value pairs, dropping blank names and values.

    Raises:
        DuplicateHeaderError: Two headers have the same name, ignoring case.
    """
    built: dict[str, str] = {}
    seen: set[str] = set()
    for name, value in headers or ():
        name = name.strip()
        if not name or not value.strip():
            continue
        if (key := name.lower()) in seen:
            raise DuplicateHeaderError(f'Header "{name}" is set more than once.')
        seen.add(key)
        built[name] = value
    return built or None
