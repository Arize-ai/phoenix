from __future__ import annotations

from typing import Any

import httpx
import pytest
from phoenix.client import AsyncClient, Client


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
async def test_list_model_providers_empty(is_async: bool) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": []})

    if is_async:
        result = await _async_client(handler).model_providers.list()
    else:
        result = _client(handler).model_providers.list()

    assert result == []
    assert len(seen) == 1
    assert seen[0].method == "GET"
    assert seen[0].url.path == "/v1/model_providers"
    assert "model_type" not in seen[0].url.params


@pytest.mark.parametrize("is_async", [False, True])
async def test_list_model_providers_filtered(is_async: bool) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={"data": [{"provider": "OPENAI", "name": "OpenAI"}]},
        )

    if is_async:
        result = await _async_client(handler).model_providers.list(model_type="DECISION")
    else:
        result = _client(handler).model_providers.list(model_type="DECISION")

    assert result == [{"provider": "OPENAI", "name": "OpenAI"}]
    assert len(seen) == 1
    assert seen[0].url.params.get("model_type") == "DECISION"


@pytest.mark.parametrize("is_async", [False, True])
async def test_list_model_providers_populated(is_async: bool) -> None:
    payload = {
        "data": [
            {"provider": "OPENAI", "name": "OpenAI"},
            {"provider": "ANTHROPIC", "name": "Anthropic"},
            {"provider": "OLLAMA", "name": "Ollama"},
        ]
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    if is_async:
        result = await _async_client(handler).model_providers.list()
    else:
        result = _client(handler).model_providers.list()

    assert result == payload["data"]


@pytest.mark.parametrize("is_async", [False, True])
async def test_list_model_providers_raises_on_error(is_async: bool) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"detail": "forbidden"})

    with pytest.raises(httpx.HTTPStatusError):
        if is_async:
            await _async_client(handler).model_providers.list()
        else:
            _client(handler).model_providers.list()
