"""Binding of custom provider credentials to the provider and destination they belong to.

Credentials, header values included, are returned to clients as tokens that decrypt
only under a context the server recomputes on every request: the provider's identity,
the credential's field, the destination the credential is sent to, the identity it is
used as (Azure AD tenant, client and scope; AWS access key id), the headers sent with
it, and a fingerprint of the provider's stored config. A token therefore cannot be
replayed against another provider, another field, a changed destination, identity or
header, or a provider whose config has been saved since the token was issued.

Headers can redirect a request (``Host``, gateway routing headers) or carry secrets of
their own, so every credential binds to the full set of headers. A header's own value
binds to the header names only, since it cannot bind to itself; renaming or removing a
header still invalidates it. A submission that sets any header value in plaintext opens
no tokens at all: otherwise a changed routing header could send the other stored values
elsewhere, and a guessed header value could be confirmed by whether the rest open.
"""

import hashlib
import json
from collections.abc import Callable, Mapping
from typing import Optional, TypeVar

from pydantic import BaseModel
from typing_extensions import assert_never

from phoenix.db.types.model_provider import (
    AnthropicCustomProviderConfig,
    AuthenticationMethodApiKey,
    AuthenticationMethodAzureADTokenProvider,
    AuthenticationMethodDefaultCredentials,
    AWSBedrockAuthenticationMethodAccessKeys,
    AWSBedrockCustomProviderConfig,
    AzureOpenAICustomProviderConfig,
    GenerativeModelCustomerProviderConfig,
    GoogleGenAICustomProviderConfig,
    OpenAICustomProviderConfig,
    TypeSafeCustomProviderConfig,
)
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.redaction import BoundTokenError, Redactor, has_redaction_prefix

_SecretTransform = Callable[[str, str], str]
"""Maps ``(field_path, secret_value)`` to the replacement value."""

_ModelT = TypeVar("_ModelT", bound=BaseModel)

_HEADERS = "headers"
"""The second segment of a header value's field path, ``<sdk>.headers.<name>``."""

CREATE_REENTER_MESSAGE = (
    "Enter the credential again. A redacted value cannot be used for a new provider."
)
REENTER_MESSAGE = (
    "Enter the credential again. The destination, identity or headers changed, or the "
    "redacted value is not valid for this provider."
)
UNBOUND_REENTER_MESSAGE = (
    "A redacted credential can only be tested with the provider it belongs to. "
    "Enter the credential again."
)


def _is_header_path(field_path: str) -> bool:
    return field_path.split(".", 2)[1:2] == [_HEADERS]


def _get_headers(config: GenerativeModelCustomerProviderConfig) -> Optional[Mapping[str, str]]:
    root = config.root
    if isinstance(root, OpenAICustomProviderConfig):
        return root.openai_client_kwargs.default_headers if root.openai_client_kwargs else None
    if isinstance(root, AzureOpenAICustomProviderConfig):
        return root.azure_openai_client_kwargs.default_headers
    if isinstance(root, AnthropicCustomProviderConfig):
        kwargs = root.anthropic_client_kwargs
        return kwargs.default_headers if kwargs else None
    if isinstance(root, AWSBedrockCustomProviderConfig):
        return None
    if isinstance(root, GoogleGenAICustomProviderConfig):
        kwargs_google = root.google_genai_client_kwargs
        http_options = kwargs_google.http_options if kwargs_google else None
        return http_options.headers if http_options else None
    if isinstance(root, TypeSafeCustomProviderConfig):
        kwargs_typesafe = root.typesafe_client_kwargs
        return kwargs_typesafe.default_headers if kwargs_typesafe else None
    assert_never(root)


def _get_bound_attributes(
    *, config: GenerativeModelCustomerProviderConfig, include_header_values: bool
) -> dict[str, object]:
    """Return the fields that decide where, and as whom, a request carrying the credential goes.

    Header names are compared case-insensitively, as HTTP does.
    """
    headers = _get_headers(config) or {}
    return {
        **_get_destination_and_identity(config),
        "headers": sorted(
            [name.lower(), value] if include_header_values else [name.lower()]
            for name, value in headers.items()
        ),
    }


def _get_destination_and_identity(
    config: GenerativeModelCustomerProviderConfig,
) -> dict[str, str | None]:
    root = config.root
    if isinstance(root, OpenAICustomProviderConfig):
        kwargs = root.openai_client_kwargs
        return {"base_url": kwargs.base_url if kwargs else None}
    if isinstance(root, AzureOpenAICustomProviderConfig):
        attributes: dict[str, str | None] = {
            "azure_endpoint": root.azure_openai_client_kwargs.azure_endpoint
        }
        method = root.azure_openai_authentication_method
        if isinstance(method, AuthenticationMethodAzureADTokenProvider):
            attributes["azure_tenant_id"] = method.azure_tenant_id
            attributes["azure_client_id"] = method.azure_client_id
            attributes["scope"] = method.scope
        elif isinstance(
            method, (AuthenticationMethodApiKey, AuthenticationMethodDefaultCredentials)
        ):
            pass
        else:
            assert_never(method)
        return attributes
    if isinstance(root, AnthropicCustomProviderConfig):
        kwargs_anthropic = root.anthropic_client_kwargs
        return {"base_url": kwargs_anthropic.base_url if kwargs_anthropic else None}
    if isinstance(root, AWSBedrockCustomProviderConfig):
        kwargs_aws = root.aws_bedrock_client_kwargs
        attributes_aws: dict[str, str | None] = {
            "region_name": kwargs_aws.region_name,
            "endpoint_url": kwargs_aws.endpoint_url,
        }
        method_aws = root.aws_bedrock_authentication_method
        if isinstance(method_aws, AWSBedrockAuthenticationMethodAccessKeys):
            attributes_aws["aws_access_key_id"] = method_aws.aws_access_key_id
        elif isinstance(method_aws, AuthenticationMethodDefaultCredentials):
            pass
        else:
            assert_never(method_aws)
        return attributes_aws
    if isinstance(root, GoogleGenAICustomProviderConfig):
        kwargs_google = root.google_genai_client_kwargs
        http_options = kwargs_google.http_options if kwargs_google else None
        return {"base_url": http_options.base_url if http_options else None}
    if isinstance(root, TypeSafeCustomProviderConfig):
        kwargs_typesafe = root.typesafe_client_kwargs
        return {"base_url": kwargs_typesafe.base_url if kwargs_typesafe else None}
    assert_never(root)


def build_secret_binding_context(
    *,
    provider_id: int,
    field_path: str,
    config: GenerativeModelCustomerProviderConfig,
    stored_config: bytes,
) -> str:
    """Compute the context a credential token is bound to.

    ``stored_config`` is the provider's encrypted config as currently saved, and
    ``config`` is the one whose destination and identity apply. The stored config is
    encrypted with a fresh IV on every write, so its hash changes on each config save and
    differs between providers: tokens issued before a config save stop working, and a
    token never opens for another provider even if a provider id were reused. Field paths
    start with the SDK, so the SDK needs no separate component. Destination values are
    the ones in ``config``, null included, so no default host is encoded here. A header
    value binds to the header names; every other credential binds to the names and
    values, which must therefore be plaintext in ``config``.
    """
    context = [
        provider_id,
        field_path,
        _get_bound_attributes(config=config, include_header_values=not _is_header_path(field_path)),
        hashlib.sha256(stored_config).hexdigest(),
    ]
    return hashlib.sha256(
        json.dumps(context, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _map_headers(
    *, sdk: str, headers: Optional[Mapping[str, str]], transform: _SecretTransform
) -> Optional[dict[str, str]]:
    if headers is None:
        return None
    return {
        name: transform(f"{sdk}.{_HEADERS}.{name.lower()}", value)
        for name, value in headers.items()
    }


def _map_kwargs_headers(
    *, sdk: str, kwargs: Optional[_ModelT], field: str, transform: _SecretTransform
) -> Optional[_ModelT]:
    if kwargs is None or getattr(kwargs, field) is None:
        return kwargs
    return kwargs.model_copy(
        update={field: _map_headers(sdk=sdk, headers=getattr(kwargs, field), transform=transform)}
    )


def _map_config_secrets(
    *,
    config: GenerativeModelCustomerProviderConfig,
    transform: _SecretTransform,
) -> GenerativeModelCustomerProviderConfig:
    """Return a copy of the config with each credential passed through ``transform``.

    This is the single definition of which fields hold credentials. Field paths are
    ``<sdk>.<credential location>``, or ``<sdk>.headers.<lowercase name>`` for a header
    value, and are part of what tokens bind to.
    """
    root = config.root
    if isinstance(root, OpenAICustomProviderConfig):
        return GenerativeModelCustomerProviderConfig(
            root=root.model_copy(
                update={
                    "openai_authentication_method": AuthenticationMethodApiKey(
                        api_key=transform(
                            "openai.api_key", root.openai_authentication_method.api_key
                        )
                    ),
                    "openai_client_kwargs": _map_kwargs_headers(
                        sdk="openai",
                        kwargs=root.openai_client_kwargs,
                        field="default_headers",
                        transform=transform,
                    ),
                }
            )
        )
    if isinstance(root, AzureOpenAICustomProviderConfig):
        kwargs_azure = _map_kwargs_headers(
            sdk="azure_openai",
            kwargs=root.azure_openai_client_kwargs,
            field="default_headers",
            transform=transform,
        )
        method_azure = root.azure_openai_authentication_method
        new_method_azure: (
            AuthenticationMethodApiKey
            | AuthenticationMethodAzureADTokenProvider
            | AuthenticationMethodDefaultCredentials
        )
        if isinstance(method_azure, AuthenticationMethodApiKey):
            new_method_azure = AuthenticationMethodApiKey(
                api_key=transform("azure_openai.api_key", method_azure.api_key)
            )
        elif isinstance(method_azure, AuthenticationMethodAzureADTokenProvider):
            new_method_azure = method_azure.model_copy(
                update={
                    "azure_client_secret": transform(
                        "azure_openai.azure_ad_token_provider.azure_client_secret",
                        method_azure.azure_client_secret,
                    )
                }
            )
        elif isinstance(method_azure, AuthenticationMethodDefaultCredentials):
            new_method_azure = method_azure
        else:
            assert_never(method_azure)
        return GenerativeModelCustomerProviderConfig(
            root=root.model_copy(
                update={
                    "azure_openai_authentication_method": new_method_azure,
                    "azure_openai_client_kwargs": kwargs_azure,
                }
            )
        )
    if isinstance(root, AnthropicCustomProviderConfig):
        return GenerativeModelCustomerProviderConfig(
            root=root.model_copy(
                update={
                    "anthropic_authentication_method": AuthenticationMethodApiKey(
                        api_key=transform(
                            "anthropic.api_key", root.anthropic_authentication_method.api_key
                        )
                    ),
                    "anthropic_client_kwargs": _map_kwargs_headers(
                        sdk="anthropic",
                        kwargs=root.anthropic_client_kwargs,
                        field="default_headers",
                        transform=transform,
                    ),
                }
            )
        )
    if isinstance(root, AWSBedrockCustomProviderConfig):
        method_aws = root.aws_bedrock_authentication_method
        if isinstance(method_aws, AWSBedrockAuthenticationMethodAccessKeys):
            prefix = "aws_bedrock.access_keys"
            return GenerativeModelCustomerProviderConfig(
                root=root.model_copy(
                    update={
                        "aws_bedrock_authentication_method": method_aws.model_copy(
                            update={
                                "aws_secret_access_key": transform(
                                    f"{prefix}.aws_secret_access_key",
                                    method_aws.aws_secret_access_key,
                                ),
                                "aws_session_token": (
                                    transform(
                                        f"{prefix}.aws_session_token",
                                        method_aws.aws_session_token,
                                    )
                                    if method_aws.aws_session_token is not None
                                    else None
                                ),
                            }
                        )
                    }
                )
            )
        if isinstance(method_aws, AuthenticationMethodDefaultCredentials):
            return config
        assert_never(method_aws)
    if isinstance(root, GoogleGenAICustomProviderConfig):
        kwargs_google = root.google_genai_client_kwargs
        if kwargs_google is not None:
            kwargs_google = kwargs_google.model_copy(
                update={
                    "http_options": _map_kwargs_headers(
                        sdk="google_genai",
                        kwargs=kwargs_google.http_options,
                        field="headers",
                        transform=transform,
                    )
                }
            )
        return GenerativeModelCustomerProviderConfig(
            root=root.model_copy(
                update={
                    "google_genai_authentication_method": AuthenticationMethodApiKey(
                        api_key=transform(
                            "google_genai.api_key", root.google_genai_authentication_method.api_key
                        )
                    ),
                    "google_genai_client_kwargs": kwargs_google,
                }
            )
        )
    if isinstance(root, TypeSafeCustomProviderConfig):
        return GenerativeModelCustomerProviderConfig(
            root=root.model_copy(
                update={
                    "typesafe_authentication_method": AuthenticationMethodApiKey(
                        api_key=transform(
                            "typesafe.api_key", root.typesafe_authentication_method.api_key
                        )
                    ),
                    "typesafe_client_kwargs": _map_kwargs_headers(
                        sdk="typesafe",
                        kwargs=root.typesafe_client_kwargs,
                        field="default_headers",
                        transform=transform,
                    ),
                }
            )
        )
    assert_never(root)


def list_config_secrets(
    config: GenerativeModelCustomerProviderConfig, *, include_header_values: bool = True
) -> list[str]:
    """Return the value of each credential present in the config."""
    secrets: list[str] = []

    def collect(field_path: str, value: str) -> str:
        if include_header_values or not _is_header_path(field_path):
            secrets.append(value)
        return value

    _map_config_secrets(config=config, transform=collect)
    return secrets


def bind_config_secrets(
    *,
    redactor: Redactor,
    provider_id: int,
    config: GenerativeModelCustomerProviderConfig,
    stored_config: bytes,
) -> GenerativeModelCustomerProviderConfig:
    """Replace each credential in a stored config with a token bound to that provider."""

    def bind(field_path: str, plaintext: str) -> str:
        return redactor.redact_bound(
            plaintext=plaintext,
            context=build_secret_binding_context(
                provider_id=provider_id,
                field_path=field_path,
                config=config,
                stored_config=stored_config,
            ),
        )

    return _map_config_secrets(config=config, transform=bind)


def reject_redacted_secrets(
    *,
    config: GenerativeModelCustomerProviderConfig,
    message: str,
) -> None:
    """Raise ``BadRequest(message)`` if any credential is a token rather than plaintext."""
    for value in list_config_secrets(config):
        if has_redaction_prefix(value):
            raise BadRequest(message)


def unbind_config_secrets(
    *,
    redactor: Redactor,
    provider_id: int,
    config: GenerativeModelCustomerProviderConfig,
    stored_config: bytes,
) -> GenerativeModelCustomerProviderConfig:
    """Resolve credential tokens in submitted config against the given provider.

    Plaintext credentials pass through. A token opens only under the context computed
    from this provider, its stored config and the submitted destination, identity and
    headers; any other token raises ``BadRequest(REENTER_MESSAGE)``, as does any token
    submitted alongside a plaintext header value. Header values open first, because every
    other credential binds to their plaintext.
    """
    submitted: list[tuple[str, str]] = []

    def collect(field_path: str, value: str) -> str:
        submitted.append((field_path, value))
        return value

    _map_config_secrets(config=config, transform=collect)
    if any(has_redaction_prefix(value) for _, value in submitted) and any(
        _is_header_path(field_path) and not has_redaction_prefix(value)
        for field_path, value in submitted
    ):
        raise BadRequest(REENTER_MESSAGE)

    def open_token(
        *, field_path: str, value: str, bound_config: GenerativeModelCustomerProviderConfig
    ) -> str:
        if not has_redaction_prefix(value):
            return value
        try:
            return redactor.unredact_bound(
                token=value,
                context=build_secret_binding_context(
                    provider_id=provider_id,
                    field_path=field_path,
                    config=bound_config,
                    stored_config=stored_config,
                ),
            )
        except BoundTokenError:
            raise BadRequest(REENTER_MESSAGE) from None

    with_headers = _map_config_secrets(
        config=config,
        transform=lambda field_path, value: (
            open_token(field_path=field_path, value=value, bound_config=config)
            if _is_header_path(field_path)
            else value
        ),
    )
    return _map_config_secrets(
        config=with_headers,
        transform=lambda field_path, value: (
            value
            if _is_header_path(field_path)
            else open_token(field_path=field_path, value=value, bound_config=with_headers)
        ),
    )
