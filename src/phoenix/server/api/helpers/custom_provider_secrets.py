"""Binding of custom provider credentials to the provider and destination they belong to.

Credentials are returned to clients as tokens that decrypt only under a context the
server recomputes on every request: the provider's identity, the credential's field,
and the destination the credential is sent to. A token therefore cannot be replayed
against another provider, another field, or a changed destination to make the server
send the plaintext somewhere the credential was never meant to go.
"""

import hashlib
import json
from collections.abc import Callable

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

SecretTransform = Callable[[str, str], str]
"""Maps ``(field_path, secret_value)`` to the replacement value."""

CREATE_REENTER_MESSAGE = (
    "Enter the credential again. A redacted value cannot be used for a new provider."
)
REENTER_MESSAGE = (
    "Enter the credential again. The destination changed, or the redacted value "
    "is not valid for this provider."
)


def _get_destination(config: GenerativeModelCustomerProviderConfig) -> dict[str, str | None]:
    """Return the fields that decide where a request carrying the credential is sent."""
    root = config.root
    if isinstance(root, OpenAICustomProviderConfig):
        kwargs = root.openai_client_kwargs
        return {"base_url": kwargs.base_url if kwargs else None}
    if isinstance(root, AzureOpenAICustomProviderConfig):
        return {"azure_endpoint": root.azure_openai_client_kwargs.azure_endpoint}
    if isinstance(root, AnthropicCustomProviderConfig):
        kwargs_anthropic = root.anthropic_client_kwargs
        return {"base_url": kwargs_anthropic.base_url if kwargs_anthropic else None}
    if isinstance(root, AWSBedrockCustomProviderConfig):
        kwargs_aws = root.aws_bedrock_client_kwargs
        return {"region_name": kwargs_aws.region_name, "endpoint_url": kwargs_aws.endpoint_url}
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
) -> str:
    """Compute the context a credential token is bound to.

    The SDK is part of it because an unset base URL resolves to a different default
    host per SDK. Destination values are the stored ones, null included, so no
    default host is encoded here. The provider's id is never reused (see the
    ``sqlite_autoincrement`` table option), so it identifies the provider for good.
    """
    context = [provider_id, config.root.type, field_path, _get_destination(config)]
    return hashlib.sha256(
        json.dumps(context, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def map_config_secrets(
    config: GenerativeModelCustomerProviderConfig,
    transform: SecretTransform,
) -> GenerativeModelCustomerProviderConfig:
    """Return a copy of the config with each bound credential passed through ``transform``.

    Field paths are ``<sdk>.<credential location>`` and are part of what tokens bind to.
    """
    root = config.root
    if isinstance(root, OpenAICustomProviderConfig):
        method = root.openai_authentication_method
        return GenerativeModelCustomerProviderConfig(
            root=root.model_copy(
                update={
                    "openai_authentication_method": method.model_copy(
                        update={"api_key": transform("openai.api_key", method.api_key)}
                    )
                }
            )
        )
    if isinstance(root, AzureOpenAICustomProviderConfig):
        method_azure = root.azure_openai_authentication_method
        if isinstance(method_azure, AuthenticationMethodApiKey):
            new_method_azure: (
                AuthenticationMethodApiKey
                | AuthenticationMethodAzureADTokenProvider
                | AuthenticationMethodDefaultCredentials
            ) = method_azure.model_copy(
                update={"api_key": transform("azure_openai.api_key", method_azure.api_key)}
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
            root=root.model_copy(update={"azure_openai_authentication_method": new_method_azure})
        )
    if isinstance(root, AnthropicCustomProviderConfig):
        method_anthropic = root.anthropic_authentication_method
        return GenerativeModelCustomerProviderConfig(
            root=root.model_copy(
                update={
                    "anthropic_authentication_method": method_anthropic.model_copy(
                        update={"api_key": transform("anthropic.api_key", method_anthropic.api_key)}
                    )
                }
            )
        )
    if isinstance(root, AWSBedrockCustomProviderConfig):
        method_aws = root.aws_bedrock_authentication_method
        if isinstance(method_aws, AWSBedrockAuthenticationMethodAccessKeys):
            prefix = "aws_bedrock.access_keys"
            new_method_aws: (
                AWSBedrockAuthenticationMethodAccessKeys | AuthenticationMethodDefaultCredentials
            ) = method_aws.model_copy(
                update={
                    "aws_secret_access_key": transform(
                        f"{prefix}.aws_secret_access_key", method_aws.aws_secret_access_key
                    ),
                    "aws_session_token": (
                        transform(f"{prefix}.aws_session_token", method_aws.aws_session_token)
                        if method_aws.aws_session_token is not None
                        else None
                    ),
                }
            )
        elif isinstance(method_aws, AuthenticationMethodDefaultCredentials):
            new_method_aws = method_aws
        else:
            assert_never(method_aws)
        return GenerativeModelCustomerProviderConfig(
            root=root.model_copy(update={"aws_bedrock_authentication_method": new_method_aws})
        )
    if isinstance(root, GoogleGenAICustomProviderConfig):
        method_google = root.google_genai_authentication_method
        return GenerativeModelCustomerProviderConfig(
            root=root.model_copy(
                update={
                    "google_genai_authentication_method": method_google.model_copy(
                        update={"api_key": transform("google_genai.api_key", method_google.api_key)}
                    )
                }
            )
        )
    if isinstance(root, TypeSafeCustomProviderConfig):
        method_typesafe = root.typesafe_authentication_method
        return GenerativeModelCustomerProviderConfig(
            root=root.model_copy(
                update={
                    "typesafe_authentication_method": method_typesafe.model_copy(
                        update={"api_key": transform("typesafe.api_key", method_typesafe.api_key)}
                    )
                }
            )
        )
    assert_never(root)


def bind_config_secrets(
    *,
    redactor: Redactor,
    provider_id: int,
    config: GenerativeModelCustomerProviderConfig,
) -> GenerativeModelCustomerProviderConfig:
    """Replace each credential in a stored config with a token bound to that provider."""

    def bind(field_path: str, plaintext: str) -> str:
        return redactor.redact_bound(
            plaintext=plaintext,
            context=build_secret_binding_context(
                provider_id=provider_id,
                field_path=field_path,
                config=config,
            ),
        )

    return map_config_secrets(config, bind)


def reject_redacted_secrets(
    *,
    config: GenerativeModelCustomerProviderConfig,
    message: str,
) -> GenerativeModelCustomerProviderConfig:
    """Require plaintext credentials, as when no provider exists yet to bind tokens to."""

    def reject(field_path: str, value: str) -> str:
        if has_redaction_prefix(value):
            raise BadRequest(message)
        return value

    return map_config_secrets(config, reject)


def unbind_config_secrets(
    *,
    redactor: Redactor,
    provider_id: int,
    config: GenerativeModelCustomerProviderConfig,
    message: str,
) -> GenerativeModelCustomerProviderConfig:
    """Resolve credential tokens in submitted config against the given provider.

    Plaintext credentials pass through. A token is decrypted only under the context
    computed from this provider and the submitted destination.

    Raises:
        BadRequest: if a token does not match, with ``message`` as the user-facing text.
    """

    def unbind(field_path: str, value: str) -> str:
        if not has_redaction_prefix(value):
            return value
        try:
            return redactor.unredact_bound(
                token=value,
                context=build_secret_binding_context(
                    provider_id=provider_id,
                    field_path=field_path,
                    config=config,
                ),
            )
        except BoundTokenError:
            raise BadRequest(message) from None

    return map_config_secrets(config, unbind)
