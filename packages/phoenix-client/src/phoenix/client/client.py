from __future__ import annotations

from typing import Mapping, Optional

import httpx

from phoenix.client.resources.datasets import AsyncDatasets, Datasets
from phoenix.client.resources.evaluators import AsyncEvaluators, Evaluators
from phoenix.client.resources.experiments import AsyncExperiments, Experiments
from phoenix.client.resources.model_providers import AsyncModelProviders, ModelProviders
from phoenix.client.resources.projects import AsyncProjects, Projects
from phoenix.client.resources.prompts import AsyncPrompts, Prompts
from phoenix.client.resources.secrets import AsyncSecrets, Secrets
from phoenix.client.resources.sessions import AsyncSessions, Sessions
from phoenix.client.resources.spans import AsyncSpans, Spans
from phoenix.client.resources.traces import AsyncTraces, Traces
from phoenix.client.utils._server_requirements import AsyncServerVersionGuard, ServerVersionGuard
from phoenix.client.utils.config import get_base_url, get_env_client_headers

__all__ = [
    "Client",
    "AsyncClient",
]


_DEFAULT_CLIENT_TIMEOUT = httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=10.0)


class Client:
    def __init__(
        self,
        *,
        base_url: str | httpx.URL | None = None,
        api_key: str | None = None,
        headers: Mapping[str, str] | None = None,
        http_client: httpx.Client | None = None,
    ):
        """Initializes a Client instance.

        Args:
            base_url (Optional[str | httpx.URL]): The base URL for the API endpoint.
                If not provided, it will be read from the environment variables or
                fall back to http://localhost:6006.
            api_key (Optional[str]): The API key for authentication. If provided, it
                will be included in the Authorization header as a bearer token.
            headers (Optional[Mapping[str, str]]): Additional headers to be included
                in the HTTP requests. This is ignored if http_client is provided.
                Additional headers may be added from the environment variables, but
                won't override specified values.
            http_client (Optional[httpx.Client]): An instance of httpx.Client to be
                used for making HTTP requests. If not provided, a new instance will
                be created.
        """
        if http_client is None:
            if not base_url:
                credential_source = "explicit arguments" if api_key or headers else None
                base_url = get_base_url(credential_source=credential_source)
            http_client = _WrappedClient(
                base_url=base_url,
                headers=_update_headers(headers, api_key),
                timeout=_DEFAULT_CLIENT_TIMEOUT,
            )
        self._client = http_client

    @property
    def _client(self) -> httpx.Client:
        return self._http_client

    @_client.setter
    def _client(self, value: httpx.Client) -> None:
        self._http_client = value
        guard = ServerVersionGuard(value)
        self._prompts = Prompts(value, _guard=guard)
        self._projects = Projects(value, _guard=guard)
        self._spans = Spans(value, _guard=guard)
        self._traces = Traces(value, _guard=guard)
        self._sessions = Sessions(value, self._spans, _guard=guard)
        self._datasets = Datasets(value, _guard=guard)
        self._experiments = Experiments(value, _guard=guard)
        self._secrets = Secrets(value, _guard=guard)
        self._evaluators = Evaluators(value, _guard=guard)
        self._model_providers = ModelProviders(value, _guard=guard)

    @property
    def prompts(self) -> Prompts:
        """Returns an instance of the Prompts class for interacting with prompt-related API endpoints.

        Returns:
            Prompts: An instance of the Prompts class.
        """  # noqa: E501
        return self._prompts

    @property
    def projects(self) -> Projects:
        """Returns an instance of the Projects class for interacting with project-related API endpoints.

        Returns:
            Projects: An instance of the Projects class.
        """  # noqa: E501
        return self._projects

    @property
    def spans(self) -> Spans:
        """Returns an instance of the Spans class for interacting with span-related API endpoints.

        Returns:
            Spans: An instance of the Spans class.
        """  # noqa: E501
        return self._spans

    @property
    def traces(self) -> Traces:
        """Returns an instance of the Traces class for interacting with trace-related API endpoints.

        Returns:
            Traces: An instance of the Traces class.
        """  # noqa: E501
        return self._traces

    @property
    def sessions(self) -> Sessions:
        """Returns an instance of the Sessions class for interacting with session-related API endpoints.

        Returns:
            Sessions: An instance of the Sessions class.
        """  # noqa: E501
        return self._sessions

    @property
    def datasets(self) -> Datasets:
        """Returns an instance of the Datasets class for interacting with dataset-related API endpoints.

        Returns:
            Datasets: An instance of the Datasets class.
        """  # noqa: E501
        return self._datasets

    @property
    def experiments(self) -> Experiments:
        """Returns an instance of the Experiments class for interacting with experiment-related API endpoints.

        Returns:
            Experiments: An instance of the Experiments class.
        """  # noqa: E501
        return self._experiments

    @property
    def secrets(self) -> Secrets:
        """Returns an instance of the Secrets class for managing encrypted provider secrets.

        Returns:
            Secrets: An instance of the Secrets class.
        """
        return self._secrets

    @property
    def model_providers(self) -> ModelProviders:
        """Returns an instance of the ModelProviders class for listing built-in model providers.

        Returns:
            ModelProviders: An instance of the ModelProviders class.
        """  # noqa: E501
        return self._model_providers

    @property
    def evaluators(self) -> Evaluators:
        """Returns an instance of the Evaluators class for interacting with evaluator-related API endpoints.

        Returns:
            Evaluators: An instance of the Evaluators class.
        """  # noqa: E501
        return self._evaluators


class AsyncClient:
    def __init__(
        self,
        *,
        base_url: str | httpx.URL | None = None,
        api_key: str | None = None,
        headers: Mapping[str, str] | None = None,
        http_client: httpx.AsyncClient | None = None,
    ):
        """Initializes an Asynchronous Client instance.

        Args:
            base_url (Optional[str | httpx.URL]): The base URL for the API endpoint.
                If not provided, it will be read from the environment variables or
                fall back to http://localhost:6006.
            api_key (Optional[str]): The API key for authentication. If provided, it
                will be included in the Authorization header as a bearer token.
            headers (Optional[Mapping[str, str]]): Additional headers to be included
                in the HTTP requests. This is ignored if http_client is provided.
                Additional headers may be added from the environment variables, but
                won't override specified values.
            http_client (Optional[httpx.AsyncClient]): An instance of httpx.AsyncClient
                to be used for making HTTP requests. If not provided, a new instance
                will be created.
        """
        if http_client is None:
            if not base_url:
                credential_source = "explicit arguments" if api_key or headers else None
                base_url = get_base_url(credential_source=credential_source)
            http_client = httpx.AsyncClient(
                base_url=base_url,
                headers=_update_headers(headers, api_key),
                timeout=_DEFAULT_CLIENT_TIMEOUT,
            )
        self._client = http_client

    @property
    def _client(self) -> httpx.AsyncClient:
        return self._http_client

    @_client.setter
    def _client(self, value: httpx.AsyncClient) -> None:
        self._http_client = value
        guard = AsyncServerVersionGuard(value)
        self._prompts = AsyncPrompts(value, _guard=guard)
        self._projects = AsyncProjects(value, _guard=guard)
        self._spans = AsyncSpans(value, _guard=guard)
        self._traces = AsyncTraces(value, _guard=guard)
        self._sessions = AsyncSessions(value, self._spans, _guard=guard)
        self._datasets = AsyncDatasets(value, _guard=guard)
        self._experiments = AsyncExperiments(value, _guard=guard)
        self._secrets = AsyncSecrets(value, _guard=guard)
        self._evaluators = AsyncEvaluators(value, _guard=guard)
        self._model_providers = AsyncModelProviders(value, _guard=guard)

    @property
    def prompts(self) -> AsyncPrompts:
        """
        Returns an instance of the AsyncPrompts class for interacting with prompt-related API endpoints.

        Returns:
            AsyncPrompts: An instance of the AsyncPrompts class.
        """  # noqa: E501
        return self._prompts

    @property
    def projects(self) -> AsyncProjects:
        """Returns an instance of the AsyncProjects class for interacting with project-related API endpoints.

        Returns:
            AsyncProjects: An instance of the AsyncProjects class.
        """  # noqa: E501
        return self._projects

    @property
    def spans(self) -> AsyncSpans:
        """Returns an instance of the AsyncSpans class for interacting with span-related API endpoints.

        Returns:
            AsyncSpans: An instance of the AsyncSpans class.
        """  # noqa: E501
        return self._spans

    @property
    def traces(self) -> AsyncTraces:
        """Returns an instance of the AsyncTraces class for interacting with trace-related API endpoints.

        Returns:
            AsyncTraces: An instance of the AsyncTraces class.
        """  # noqa: E501
        return self._traces

    @property
    def sessions(self) -> AsyncSessions:
        """Returns an instance of the AsyncSessions class for interacting with session-related API endpoints.

        Returns:
            AsyncSessions: An instance of the AsyncSessions class.
        """  # noqa: E501
        return self._sessions

    @property
    def datasets(self) -> AsyncDatasets:
        """Returns an instance of the AsyncDatasets class for interacting with dataset-related API endpoints.

        Returns:
            AsyncDatasets: An instance of the AsyncDatasets class.
        """  # noqa: E501
        return self._datasets

    @property
    def experiments(self) -> AsyncExperiments:
        """Returns an instance of the AsyncExperiments class for interacting with experiment-related API endpoints.

        Returns:
            AsyncExperiments: An instance of the AsyncExperiments class.
        """  # noqa: E501
        return self._experiments

    @property
    def secrets(self) -> AsyncSecrets:
        """Returns an instance of the AsyncSecrets class for managing encrypted provider secrets.

        Returns:
            AsyncSecrets: An instance of the AsyncSecrets class.
        """
        return self._secrets

    @property
    def model_providers(self) -> AsyncModelProviders:
        """Returns an instance of the AsyncModelProviders class for listing built-in model providers.

        Returns:
            AsyncModelProviders: An instance of the AsyncModelProviders class.
        """  # noqa: E501
        return self._model_providers

    @property
    def evaluators(self) -> AsyncEvaluators:
        """Returns an instance of the AsyncEvaluators class for interacting with evaluator-related API endpoints.

        Returns:
            AsyncEvaluators: An instance of the AsyncEvaluators class.
        """  # noqa: E501
        return self._evaluators


def _update_headers(
    headers: Optional[Mapping[str, str]],
    api_key: Optional[str],
) -> dict[str, str]:
    headers = dict(headers or {})
    header_names = {key.lower() for key in headers}
    for k, v in get_env_client_headers().items():
        if k.lower() not in header_names:
            headers[k] = v
            header_names.add(k.lower())
    if api_key:
        headers = {
            **{k: v for k, v in (headers or {}).items() if k.lower() != "authorization"},
            "Authorization": f"Bearer {api_key}",
        }
    return headers


class _WrappedClient(httpx.Client):
    def __del__(self) -> None:
        try:
            self.close()
        except BaseException:
            pass
