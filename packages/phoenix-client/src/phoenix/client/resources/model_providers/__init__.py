from __future__ import annotations

from typing import Literal, Optional, cast

import httpx

from phoenix.client.__generated__ import v1
from phoenix.client.utils._server_requirements import (
    AsyncServerVersionGuard,
    ServerVersionGuard,
)

__all__ = [
    "ModelProviders",
    "AsyncModelProviders",
]

ModelType = Literal["CHAT", "DECISION"]


class ModelProviders:
    """Client for listing the built-in model provider families.

    Built-in provider families are a fixed enum rather than stored records. They
    are distinct from custom model providers, which are user-defined and managed
    through the custom model provider endpoints.

    Examples:
        List the built-in providers that offer chat models::

            from phoenix.client import Client
            client = Client()

            providers = client.model_providers.list()
            for provider in providers:
                print(f"{provider['provider']}: {provider['name']}")

        List the built-in providers that offer decision models::

            providers = client.model_providers.list(model_type="DECISION")
    """

    def __init__(
        self,
        client: httpx.Client,
        *,
        _guard: ServerVersionGuard | None = None,
    ) -> None:
        """Initialize the ModelProviders client.

        Args:
            client (httpx.Client): The httpx client to use for making requests.
        """
        self._client = client
        self._guard = _guard or ServerVersionGuard(client)

    def list(
        self,
        *,
        model_type: Optional[ModelType] = None,
    ) -> list[v1.BuiltInModelProvider]:
        """List the built-in model provider families available to this deployment.

        Args:
            model_type (Optional[Literal["CHAT", "DECISION"]]): The kind of model the
                listed providers must offer. When omitted, the server defaults to
                ``"CHAT"``.

        Returns:
            A list of built-in model providers. Each item contains the provider
            key (e.g. ``"OPENAI"``) and its human-readable display name.

        Raises:
            httpx.HTTPError: If the request fails.

        Example::

            from phoenix.client import Client
            client = Client()

            providers = client.model_providers.list()
            print([provider["provider"] for provider in providers])
        """  # noqa: E501
        params: dict[str, str] = {}
        if model_type is not None:
            params["model_type"] = model_type
        response = self._client.get("v1/model_providers", params=params)
        response.raise_for_status()
        return list(cast(v1.GetModelProvidersResponseBody, response.json())["data"])


class AsyncModelProviders:
    """Asynchronous client for listing the built-in model provider families.

    Built-in provider families are a fixed enum rather than stored records. They
    are distinct from custom model providers, which are user-defined and managed
    through the custom model provider endpoints.

    Examples:
        List the built-in providers that offer chat models::

            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            providers = await async_client.model_providers.list()
            for provider in providers:
                print(f"{provider['provider']}: {provider['name']}")
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        _guard: AsyncServerVersionGuard | None = None,
    ) -> None:
        """Initialize the AsyncModelProviders client.

        Args:
            client (httpx.AsyncClient): The httpx async client to use for making requests.
        """
        self._client = client
        self._guard = _guard or AsyncServerVersionGuard(client)

    async def list(
        self,
        *,
        model_type: Optional[ModelType] = None,
    ) -> list[v1.BuiltInModelProvider]:
        """List the built-in model provider families available to this deployment.

        Args:
            model_type (Optional[Literal["CHAT", "DECISION"]]): The kind of model the
                listed providers must offer. When omitted, the server defaults to
                ``"CHAT"``.

        Returns:
            A list of built-in model providers. Each item contains the provider
            key (e.g. ``"OPENAI"``) and its human-readable display name.

        Raises:
            httpx.HTTPError: If the request fails.

        Example::

            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            providers = await async_client.model_providers.list()
            print([provider["provider"] for provider in providers])
        """  # noqa: E501
        params: dict[str, str] = {}
        if model_type is not None:
            params["model_type"] = model_type
        response = await self._client.get("v1/model_providers", params=params)
        response.raise_for_status()
        return list(cast(v1.GetModelProvidersResponseBody, response.json())["data"])
