from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from phoenix.client import AsyncClient, Client

PROJECT_ID = "UHJvamVjdDoy"
POLICY_ID = "UHJvamVjdFRyYWNlUmV0ZW50aW9uUG9saWN5OjI="


def _client(handler: Any) -> Client:
    return Client(
        http_client=httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="http://test",
        )
    )


def _async_client(handler: Any) -> AsyncClient:
    return AsyncClient(
        http_client=httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://test",
        )
    )


@pytest.mark.parametrize("is_async", [False, True])
async def test_set_retention_policy_assigns_policy(is_async: bool) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={"data": {"project_id": PROJECT_ID, "policy_id": POLICY_ID}},
        )

    if is_async:
        result = await _async_client(handler).projects.set_retention_policy(
            project_id=PROJECT_ID,
            policy_id=POLICY_ID,
        )
    else:
        result = _client(handler).projects.set_retention_policy(
            project_id=PROJECT_ID,
            policy_id=POLICY_ID,
        )

    assert result == {"project_id": PROJECT_ID, "policy_id": POLICY_ID}
    assert len(seen) == 1
    assert seen[0].method == "PATCH"
    assert seen[0].url.path == f"/v1/projects/{PROJECT_ID}/retention"
    assert json.loads(seen[0].content) == {"policy_id": POLICY_ID}


@pytest.mark.parametrize("is_async", [False, True])
async def test_set_retention_policy_resets_to_default(is_async: bool) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={"data": {"project_id": PROJECT_ID, "policy_id": None}},
        )

    if is_async:
        result = await _async_client(handler).projects.set_retention_policy(
            project_name="My Project",
            policy_id=None,
        )
    else:
        result = _client(handler).projects.set_retention_policy(
            project_name="My Project",
            policy_id=None,
        )

    assert result == {"project_id": PROJECT_ID, "policy_id": None}
    assert seen[0].url.raw_path == b"/v1/projects/My%20Project/retention"
    assert json.loads(seen[0].content) == {"policy_id": None}


@pytest.mark.parametrize("is_async", [False, True])
@pytest.mark.parametrize("status_code", [403, 404, 422])
async def test_set_retention_policy_propagates_errors(
    is_async: bool,
    status_code: int,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"detail": "error"})

    with pytest.raises(httpx.HTTPStatusError) as exc_info:
        if is_async:
            await _async_client(handler).projects.set_retention_policy(
                project_id=PROJECT_ID,
                policy_id="invalid",
            )
        else:
            _client(handler).projects.set_retention_policy(
                project_id=PROJECT_ID,
                policy_id="invalid",
            )

    assert exc_info.value.response.status_code == status_code


@pytest.mark.parametrize("is_async", [False, True])
async def test_set_retention_policy_requires_project_identifier(is_async: bool) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request should be sent")

    with pytest.raises(ValueError, match="Either project_id or project_name"):
        if is_async:
            await _async_client(handler).projects.set_retention_policy(policy_id=None)
        else:
            _client(handler).projects.set_retention_policy(policy_id=None)


@pytest.mark.parametrize("is_async", [False, True])
async def test_set_retention_policy_rejects_two_identifiers(is_async: bool) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request should be sent")

    with pytest.raises(ValueError, match="Only one of project_id or project_name"):
        if is_async:
            await _async_client(handler).projects.set_retention_policy(
                project_id=PROJECT_ID,
                project_name="My Project",
                policy_id=None,
            )
        else:
            _client(handler).projects.set_retention_policy(
                project_id=PROJECT_ID,
                project_name="My Project",
                policy_id=None,
            )
