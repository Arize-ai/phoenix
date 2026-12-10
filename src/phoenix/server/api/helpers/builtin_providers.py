"""Resolution of built-in provider credentials and endpoints into provider configs."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal, Optional, Union

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from phoenix.config import getenv
from phoenix.db import models
from phoenix.db.types.model_provider import (
    AnthropicClientKwargs,
    AnthropicCustomProviderConfig,
    AuthenticationMethodApiKey,
    AuthenticationMethodDefaultCredentials,
    AzureOpenAIClientKwargs,
    AzureOpenAICustomProviderConfig,
    GenerativeModelCustomerProviderConfigType,
    GoogleGenAIClientKwargs,
    GoogleGenAICustomProviderConfig,
    GoogleGenAIHttpOptions,
    OpenAIClientKwargs,
    OpenAICustomProviderConfig,
    TypeSafeClientKwargs,
    TypeSafeCustomProviderConfig,
    validate_base_url,
    validate_provider_base_urls,
)
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.api.input_types.GenerativeCredentialInput import GenerativeCredentialInput
from phoenix.server.api.types.GenerativeProvider import GenerativeProvider, GenerativeProviderKey

PLACEHOLDER_API_KEY = "sk-placeholder"
"""Sent to servers that need no key, since the SDKs require one."""

BuiltInConfig = Union[
    OpenAICustomProviderConfig,
    AnthropicCustomProviderConfig,
    GoogleGenAICustomProviderConfig,
    TypeSafeCustomProviderConfig,
]


@dataclass(frozen=True)
class BuiltInEndpoint:
    """Environment variable and default endpoint specification for a built-in provider."""

    label: str
    sdk: Literal["openai", "anthropic", "google_genai", "typesafe"]
    api_key_env_vars: tuple[str, ...]
    base_url_env_var: Optional[str] = None
    default_base_url: Optional[str] = None
    base_url_required: bool = False
    base_url_drops_v1: bool = False
    """Strip a trailing ``/v1`` when ``base_url_env_var`` is shared with an OpenAI-compatible
    ``.../v1`` chat endpoint but this SDK appends ``/v1/...`` itself."""
    sdk_base_url: Optional[str] = None
    """The URL the SDK uses when given none. A request URL with its origin is the
    provider's own destination, not a custom one."""
    organization_env_var: Optional[str] = None
    project_env_var: Optional[str] = None


class MissingProviderKeyError(BadRequest):
    """No API key reaches a built-in provider that needs one.

    The message is for a reader who can't enter a key, such as one reading an online
    evaluator's last error. A playground run on this provider raises
    ``to_playground_error()`` instead, since the playground's API Keys menu lists it.
    """

    def __init__(self, provider_label: str) -> None:
        super().__init__(
            f"The server has no {provider_label} API key. Ask an admin to add one, or choose "
            "another model."
        )
        self.provider_label = provider_label

    def to_playground_error(self) -> BadRequest:
        return BadRequest(
            f"{self.provider_label} needs an API key. Add one under API Keys, or choose another "
            "model."
        )


def credential_env_vars(provider_key: GenerativeProviderKey) -> tuple[str, ...]:
    return tuple(
        requirement.env_var_name
        for requirement in GenerativeProvider.model_provider_to_credential_requirements_map.get(
            provider_key, []
        )
        if requirement.is_required
    )


async def resolve_secrets(
    session: AsyncSession,
    decrypt: Callable[[bytes], bytes],
    *keys: str,
) -> dict[str, str]:
    """
    Resolve secrets from the database.

    Returns:
        Dictionary mapping key names to their decrypted values.
        Keys not found in the database are omitted.

    Raises:
        BadRequest: If a secret exists but cannot be decrypted.
    """
    secrets = (
        await session.scalars(sa.select(models.Secret).where(models.Secret.key.in_(keys)))
    ).all()
    result: dict[str, str] = {}
    for secret in secrets:
        try:
            if value := decrypt(secret.value).decode("utf-8").strip():
                result[secret.key] = value
        except Exception:
            raise BadRequest(f"Failed to decrypt secret: {secret.key}")
    return result


def get_credential_from_input(
    credentials: Sequence[GenerativeCredentialInput] | None,
    env_var_name: str,
) -> str | None:
    """Extract a credential value from the input credentials list."""
    if not credentials:
        return None
    return next(
        (
            stripped
            for c in credentials
            if c.env_var_name == env_var_name and (stripped := c.value.get_secret_value().strip())
        ),
        None,
    )


async def resolve_provider_api_key(
    *,
    credentials: Sequence[GenerativeCredentialInput] | None,
    session: AsyncSession,
    decrypt: Callable[[bytes], bytes],
    env_var_names: Sequence[str],
    client_base_url: str | None,
    provider_label: str,
) -> str | None:
    """Resolve a provider API key and enforce the custom-base-URL guard.

    Without a client-supplied destination, the resolution priority is: request
    credential -> DB-encrypted secret -> process environment variable, trying each
    name in ``env_var_names`` at each step.

    Security: a client-supplied base URL is controlled by the requester, so the only
    credential ever sent to it is one supplied with that same request. Stored secrets
    and environment variables belong to the server operator and are never used there,
    otherwise any member could send them to a host they control. When a base URL is
    supplied and no request credential is present, the request is rejected if a stored
    secret or environment variable exists; if none exists there is nothing to leak and
    None is returned. A URL with the same origin as the server's own destination is not
    client-supplied and is passed as None. ``provider_label`` names the provider in that
    rejection, such as ``OpenAI``.
    """
    for name in env_var_names:
        if from_input := get_credential_from_input(credentials, name):
            return from_input
    secrets = await resolve_secrets(session, decrypt, *env_var_names)
    from_server = next(
        (value for name in env_var_names if (value := secrets.get(name))),
        None,
    ) or next((value for name in env_var_names if (value := getenv(name))), None)
    if from_server and client_base_url:
        raise BadRequest(
            f"The server's {provider_label} key is not sent to a custom Base URL. Enter a key "
            "under API Keys, clear the Base URL, or ask an admin to add a custom AI provider."
        )
    return from_server


def checked_base_url(base_url: str) -> str:
    try:
        return validate_base_url(base_url)
    except ValueError as error:
        raise BadRequest(str(error)) from error


def check_provider_base_urls(config: GenerativeModelCustomerProviderConfigType) -> None:
    try:
        validate_provider_base_urls(config)
    except ValueError as error:
        raise BadRequest(str(error)) from error


def _host(url: str) -> str:
    from urllib.parse import urlsplit

    return urlsplit(url).netloc.lower()


def _get_custom_destination(*, requested_url: str | None, server_url: str | None) -> str | None:
    """Return ``requested_url`` unless it has the same origin as ``server_url``.

    The scheme, host and port decide who receives the key, so another path on the
    server's own destination is not custom.
    """
    if requested_url is None or server_url is None:
        return requested_url
    try:
        if _get_origin(requested_url) == _get_origin(server_url):
            return None
    except ValueError:
        pass
    return requested_url


def _get_origin(url: str) -> tuple[str, str | None, int | None]:
    from urllib.parse import urlsplit

    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    return scheme, parts.hostname, parts.port or {"http": 80, "https": 443}.get(scheme)


def _strip_v1_path_suffix(url: str) -> str:
    from urllib.parse import urlsplit, urlunsplit

    parts = urlsplit(url)
    path = parts.path.rstrip("/")
    if path.endswith("/v1"):
        path = path.removesuffix("/v1")
    return urlunsplit((parts.scheme, parts.netloc, path, parts.query, parts.fragment))


def _requires_key(endpoint: BuiltInEndpoint, base_url: Optional[str]) -> bool:
    """Require an API key only when targeting the provider's canonical host; custom or
    local base URLs may not need one."""
    if base_url is None:
        return True
    provider_base_url = endpoint.default_base_url or endpoint.sdk_base_url
    return provider_base_url is not None and _host(base_url) == _host(provider_base_url)


async def resolve_builtin_config(
    endpoint: BuiltInEndpoint,
    *,
    base_url: Optional[str],
    credentials: Sequence[GenerativeCredentialInput] | None,
    session: AsyncSession,
    decrypt: Callable[[bytes], bytes],
) -> BuiltInConfig:
    """Resolve ``endpoint`` into a provider config using request overrides, DB secrets,
    and env vars.

    Raises:
        BadRequest: The provider needs a base URL and none is set, or the request's URL or
            credentials can't be used.
        MissingProviderKeyError: The provider needs an API key and none is set.
    """
    client_base_url = (base_url or "").strip() or None
    server_base_url = (
        getenv(endpoint.base_url_env_var) if endpoint.base_url_env_var else None
    ) or endpoint.default_base_url
    resolved = client_base_url or server_base_url
    if resolved is None and endpoint.base_url_required:
        raise BadRequest(
            f"The server has no {endpoint.label} base URL. Ask an admin to set one, or choose "
            "another model."
        )
    if resolved is not None:
        resolved = checked_base_url(resolved).rstrip("/")
        if endpoint.base_url_drops_v1:
            resolved = _strip_v1_path_suffix(resolved)

    custom_base_url = _get_custom_destination(
        requested_url=client_base_url,
        server_url=server_base_url or endpoint.sdk_base_url,
    )
    api_key: Optional[str] = None
    if endpoint.api_key_env_vars:
        api_key = await resolve_provider_api_key(
            credentials=credentials,
            session=session,
            decrypt=decrypt,
            env_var_names=endpoint.api_key_env_vars,
            client_base_url=custom_base_url,
            provider_label=endpoint.label,
        )
        if not api_key and _requires_key(endpoint, resolved):
            raise MissingProviderKeyError(endpoint.label)
    auth = AuthenticationMethodApiKey(api_key=api_key or PLACEHOLDER_API_KEY)

    if endpoint.sdk == "openai":
        # The organization and project are server environment variables too, so a
        # custom destination gets neither.
        sends_server_identity = custom_base_url is None
        return OpenAICustomProviderConfig(
            openai_authentication_method=auth,
            openai_client_kwargs=OpenAIClientKwargs(
                base_url=resolved,
                organization=(getenv(endpoint.organization_env_var) or None)
                if endpoint.organization_env_var and sends_server_identity
                else None,
                project=(getenv(endpoint.project_env_var) or None)
                if endpoint.project_env_var and sends_server_identity
                else None,
            ),
            openai_api_type="chat_completions",
        )
    if endpoint.sdk == "anthropic":
        return AnthropicCustomProviderConfig(
            anthropic_authentication_method=auth,
            anthropic_client_kwargs=AnthropicClientKwargs(base_url=resolved),
        )
    if endpoint.sdk == "google_genai":
        return GoogleGenAICustomProviderConfig(
            google_genai_authentication_method=auth,
            google_genai_client_kwargs=GoogleGenAIClientKwargs(
                http_options=GoogleGenAIHttpOptions(base_url=resolved)
            ),
        )
    return TypeSafeCustomProviderConfig(
        typesafe_authentication_method=auth,
        typesafe_client_kwargs=TypeSafeClientKwargs(base_url=resolved),
    )


async def resolve_azure_openai_config(
    *,
    endpoint: str | None,
    credentials: Sequence[GenerativeCredentialInput] | None,
    session: AsyncSession,
    decrypt: Callable[[bytes], bytes],
) -> AzureOpenAICustomProviderConfig:
    """Resolve built-in Azure OpenAI from the request, stored secrets, and environment.

    ``endpoint`` is the request's resource URL (``https://<resource>.openai.azure.com``).
    Unless it has the same origin as ``AZURE_OPENAI_ENDPOINT``, only a key supplied with
    the request is sent to it. With no endpoint in the request
    and no key at all, the config uses default Azure credentials.

    Args:
        endpoint: Resource URL supplied with this request, or None to use
            ``AZURE_OPENAI_ENDPOINT``.
        credentials: Request credentials, checked before stored secrets and the environment.
        session: Database session used to read stored secrets.
        decrypt: Decrypts a stored secret.

    Returns:
        An Azure config whose client posts to ``{endpoint}/openai/v1/``.

    Raises:
        BadRequest: No endpoint is configured, the endpoint is not a usable URL, or the
            request supplied a custom endpoint without a key of its own.
    """
    endpoint_override = (endpoint or "").strip() or None
    server_endpoint = getenv("AZURE_OPENAI_ENDPOINT")
    if _get_custom_destination(requested_url=endpoint_override, server_url=server_endpoint):
        # Stored secrets, environment variables and default Azure credentials all belong
        # to the server, so a requester-chosen host gets only a key from the request.
        api_key = get_credential_from_input(credentials, "AZURE_OPENAI_API_KEY")
        if not api_key:
            raise BadRequest(
                "The server's Azure credentials are not used with a custom Endpoint. Enter a key "
                "under API Keys, clear the Endpoint, or ask an admin to add a custom AI "
                "provider."
            )
    else:
        api_key = await resolve_provider_api_key(
            credentials=credentials,
            session=session,
            decrypt=decrypt,
            env_var_names=("AZURE_OPENAI_API_KEY",),
            client_base_url=None,
            provider_label="Azure OpenAI",
        )
    azure_endpoint = endpoint_override or server_endpoint
    if not azure_endpoint:
        raise BadRequest(
            "The server has no Azure OpenAI endpoint. Ask an admin to set one, or choose "
            "another model."
        )
    return AzureOpenAICustomProviderConfig(
        azure_openai_authentication_method=AuthenticationMethodApiKey(api_key=api_key)
        if api_key
        else AuthenticationMethodDefaultCredentials(),
        azure_openai_client_kwargs=AzureOpenAIClientKwargs(
            azure_endpoint=checked_base_url(azure_endpoint)
        ),
    )
