import time
from collections.abc import Iterator
from unittest.mock import AsyncMock, patch

import pytest


@pytest.fixture(autouse=True)
def _skip_server_version_check() -> Iterator[None]:
    """Bypass server-version gating in unit tests."""
    with (
        patch(
            "phoenix.client.utils._server_requirements.ServerVersionGuard.require",
            return_value=None,
        ),
        patch(
            "phoenix.client.utils._server_requirements.AsyncServerVersionGuard.require",
            new=AsyncMock(return_value=None),
        ),
    ):
        yield


@pytest.fixture
def local_time_zone(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Temporarily set the process local timezone via TZ and time.tzset()."""
    if not hasattr(time, "tzset"):
        pytest.skip("time.tzset is not available on this platform")
    monkeypatch.setenv("TZ", request.param)
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()
