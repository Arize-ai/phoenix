from typing import Optional

import strawberry
from strawberry import UNSET

from phoenix.db.types.model_provider import (
    AnthropicClientKwargs,
    AnthropicCustomProviderConfig,
    AuthenticationMethodApiKey,
    AuthenticationMethodAzureADTokenProvider,
    AuthenticationMethodDefaultCredentials,
    AWSBedrockAuthenticationMethodAccessKeys,
    AWSBedrockClientKwargs,
    AWSBedrockCustomProviderConfig,
    AzureOpenAIClientKwargs,
    AzureOpenAICustomProviderConfig,
    GenerativeModelCustomerProviderConfig,
    GoogleGenAIClientKwargs,
    GoogleGenAICustomProviderConfig,
    GoogleGenAIHttpOptions,
    OpenAIClientKwargs,
    OpenAICustomProviderConfig,
    TypeSafeClientKwargs,
    TypeSafeCustomProviderConfig,
)
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.api.helpers.headers import DuplicateHeaderError, build_headers
from phoenix.server.api.input_types.ModelClientOptionsInput import OpenAIApiType
from phoenix.server.api.redaction import Redacted
from phoenix.server.api.types.SealedString import SealedString


@strawberry.input(description="An HTTP header a custom provider sends with each request.")
class ProviderHeaderInput:
    name: str
    value: Redacted[SealedString] = strawberry.field(
        description="The header's value, or the token the server returned for it."
    )


def _to_headers(headers: Optional[list[ProviderHeaderInput]]) -> Optional[dict[str, str]]:
    try:
        return build_headers((header.name, header.value) for header in headers or ())
    except DuplicateHeaderError as error:
        raise BadRequest(str(error)) from error


@strawberry.input
class OpenAIAuthenticationMethodInput:
    api_key: Redacted[SealedString]

    def to_orm(self) -> AuthenticationMethodApiKey:
        return AuthenticationMethodApiKey(api_key=self.api_key)


@strawberry.input
class OpenAIClientKwargsInput:
    base_url: str | None = UNSET
    organization: str | None = UNSET
    project: str | None = UNSET
    default_headers: Optional[list[ProviderHeaderInput]] = UNSET

    def to_orm(self) -> OpenAIClientKwargs:
        return OpenAIClientKwargs(
            base_url=self.base_url or None,
            organization=self.organization or None,
            project=self.project or None,
            default_headers=_to_headers(self.default_headers),
        )


@strawberry.input
class OpenAICustomProviderConfigInput:
    openai_authentication_method: OpenAIAuthenticationMethodInput
    openai_client_kwargs: OpenAIClientKwargsInput | None = UNSET
    openai_api_type: OpenAIApiType | None = OpenAIApiType.RESPONSES
    """ Which OpenAI API to use: chat_completions or responses. Default responses. """

    def to_orm(self) -> GenerativeModelCustomerProviderConfig:
        api_type = self.openai_api_type.value if self.openai_api_type else "responses"
        return GenerativeModelCustomerProviderConfig(
            root=OpenAICustomProviderConfig(
                openai_authentication_method=self.openai_authentication_method.to_orm(),
                openai_client_kwargs=self.openai_client_kwargs.to_orm()
                if self.openai_client_kwargs
                else None,
                openai_api_type=api_type,
            )
        )


@strawberry.input
class AzureOpenAIADTokenProviderInput:
    azure_tenant_id: str
    azure_client_id: str
    azure_client_secret: Redacted[SealedString]
    scope: str | None = UNSET

    def to_orm(self) -> AuthenticationMethodAzureADTokenProvider:
        return AuthenticationMethodAzureADTokenProvider(
            azure_tenant_id=self.azure_tenant_id,
            azure_client_id=self.azure_client_id,
            azure_client_secret=self.azure_client_secret,
            scope=self.scope if self.scope else "https://cognitiveservices.azure.com/.default",
        )


@strawberry.input(one_of=True)
class AzureOpenAIAuthenticationMethodInput:
    api_key: Redacted[SealedString | None] = UNSET
    azure_ad_token_provider: AzureOpenAIADTokenProviderInput | None = UNSET
    default_credentials: bool | None = strawberry.field(
        default=UNSET,
        description="Use SDK default credentials (Managed Identity, Azure CLI, env vars).",
    )

    def to_orm(
        self,
    ) -> (
        AuthenticationMethodApiKey
        | AuthenticationMethodAzureADTokenProvider
        | AuthenticationMethodDefaultCredentials
    ):
        if self.default_credentials:
            return AuthenticationMethodDefaultCredentials()
        if self.azure_ad_token_provider:
            return self.azure_ad_token_provider.to_orm()
        if self.api_key:
            return AuthenticationMethodApiKey(api_key=self.api_key)
        raise ValueError(
            "One of api_key, azure_ad_token_provider, or default_credentials must be provided"
        )


@strawberry.input
class AzureOpenAIClientKwargsInput:
    azure_endpoint: str
    default_headers: Optional[list[ProviderHeaderInput]] = UNSET

    def to_orm(self) -> AzureOpenAIClientKwargs:
        return AzureOpenAIClientKwargs(
            azure_endpoint=self.azure_endpoint,
            default_headers=_to_headers(self.default_headers),
        )


@strawberry.input
class AzureOpenAICustomProviderConfigInput:
    azure_openai_authentication_method: AzureOpenAIAuthenticationMethodInput
    azure_openai_client_kwargs: AzureOpenAIClientKwargsInput
    openai_api_type: OpenAIApiType | None = OpenAIApiType.RESPONSES
    """ Which OpenAI API to use: chat_completions or responses. Default responses. """

    def to_orm(self) -> GenerativeModelCustomerProviderConfig:
        api_type = self.openai_api_type.value if self.openai_api_type else "responses"
        return GenerativeModelCustomerProviderConfig(
            root=AzureOpenAICustomProviderConfig(
                azure_openai_authentication_method=self.azure_openai_authentication_method.to_orm(),
                azure_openai_client_kwargs=self.azure_openai_client_kwargs.to_orm(),
                openai_api_type=api_type,
            )
        )


@strawberry.input
class AnthropicAuthenticationMethodInput:
    api_key: Redacted[SealedString]

    def to_orm(self) -> AuthenticationMethodApiKey:
        return AuthenticationMethodApiKey(api_key=self.api_key)


@strawberry.input
class AnthropicClientKwargsInput:
    base_url: str | None = UNSET
    default_headers: Optional[list[ProviderHeaderInput]] = UNSET

    def to_orm(self) -> AnthropicClientKwargs:
        return AnthropicClientKwargs(
            base_url=self.base_url or None,
            default_headers=_to_headers(self.default_headers),
        )


@strawberry.input
class AnthropicCustomProviderConfigInput:
    anthropic_authentication_method: AnthropicAuthenticationMethodInput
    anthropic_client_kwargs: AnthropicClientKwargsInput | None = UNSET

    def to_orm(self) -> GenerativeModelCustomerProviderConfig:
        return GenerativeModelCustomerProviderConfig(
            root=AnthropicCustomProviderConfig(
                anthropic_authentication_method=self.anthropic_authentication_method.to_orm(),
                anthropic_client_kwargs=self.anthropic_client_kwargs.to_orm()
                if self.anthropic_client_kwargs
                else None,
            )
        )


@strawberry.input
class GoogleGenAIHttpOptionsInput:
    """HTTP options to be used in each of the requests."""

    base_url: str | None = UNSET
    """The base URL for the AI platform service endpoint."""

    headers: Optional[list[ProviderHeaderInput]] = UNSET
    """Additional HTTP headers to be sent with the request."""

    def to_orm(self) -> GoogleGenAIHttpOptions:
        return GoogleGenAIHttpOptions(
            base_url=self.base_url or None,
            headers=_to_headers(self.headers),
        )


@strawberry.input
class GoogleGenAIAuthenticationMethodInput:
    api_key: Redacted[SealedString]

    def to_orm(self) -> AuthenticationMethodApiKey:
        return AuthenticationMethodApiKey(api_key=self.api_key)


@strawberry.input
class GoogleGenAIClientKwargsInput:
    http_options: GoogleGenAIHttpOptionsInput | None = UNSET

    def to_orm(self) -> GoogleGenAIClientKwargs:
        http_options = self.http_options.to_orm() if self.http_options else None
        return GoogleGenAIClientKwargs(http_options=http_options)


@strawberry.input
class GoogleGenAICustomProviderConfigInput:
    google_genai_authentication_method: GoogleGenAIAuthenticationMethodInput
    google_genai_client_kwargs: GoogleGenAIClientKwargsInput | None = UNSET

    def to_orm(self) -> GenerativeModelCustomerProviderConfig:
        return GenerativeModelCustomerProviderConfig(
            root=GoogleGenAICustomProviderConfig(
                google_genai_authentication_method=self.google_genai_authentication_method.to_orm(),
                google_genai_client_kwargs=self.google_genai_client_kwargs.to_orm()
                if self.google_genai_client_kwargs
                else None,
            )
        )


@strawberry.input
class AWSBedrockAccessKeysInput:
    """AWS access key credentials."""

    aws_access_key_id: str
    aws_secret_access_key: Redacted[SealedString]
    aws_session_token: Redacted[SealedString | None] = UNSET

    def to_orm(self) -> AWSBedrockAuthenticationMethodAccessKeys:
        return AWSBedrockAuthenticationMethodAccessKeys(
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
            aws_session_token=self.aws_session_token or None,
        )


@strawberry.input(one_of=True)
class AWSBedrockAuthenticationMethodInput:
    """AWS Bedrock auth - access keys or default credentials."""

    access_keys: AWSBedrockAccessKeysInput | None = strawberry.field(
        default=UNSET,
        description="Explicit AWS access key credentials.",
    )
    default_credentials: bool | None = strawberry.field(
        default=UNSET,
        description="Use SDK default credentials (IAM role, env vars, config files).",
    )

    def to_orm(
        self,
    ) -> AWSBedrockAuthenticationMethodAccessKeys | AuthenticationMethodDefaultCredentials:
        if self.default_credentials:
            return AuthenticationMethodDefaultCredentials()
        if self.access_keys:
            return self.access_keys.to_orm()
        raise ValueError("One of access_keys or default_credentials must be provided")


@strawberry.input
class AWSBedrockClientKwargsInput:
    region_name: str
    endpoint_url: str | None = UNSET

    def to_orm(self) -> AWSBedrockClientKwargs:
        return AWSBedrockClientKwargs(
            region_name=self.region_name,
            endpoint_url=self.endpoint_url or None,
        )


@strawberry.input
class AWSBedrockCustomProviderConfigInput:
    aws_bedrock_authentication_method: AWSBedrockAuthenticationMethodInput
    aws_bedrock_client_kwargs: AWSBedrockClientKwargsInput

    def to_orm(self) -> GenerativeModelCustomerProviderConfig:
        return GenerativeModelCustomerProviderConfig(
            root=AWSBedrockCustomProviderConfig(
                aws_bedrock_authentication_method=self.aws_bedrock_authentication_method.to_orm(),
                aws_bedrock_client_kwargs=self.aws_bedrock_client_kwargs.to_orm(),
            )
        )


@strawberry.input
class TypeSafeAuthenticationMethodInput:
    api_key: Redacted[SealedString]

    def to_orm(self) -> AuthenticationMethodApiKey:
        return AuthenticationMethodApiKey(api_key=self.api_key)


@strawberry.input
class TypeSafeClientKwargsInput:
    base_url: str | None = UNSET
    default_headers: Optional[list[ProviderHeaderInput]] = UNSET

    def to_orm(self) -> TypeSafeClientKwargs:
        return TypeSafeClientKwargs(
            base_url=self.base_url or None,
            default_headers=_to_headers(self.default_headers),
        )


@strawberry.input(description="A System One-compatible endpoint; it serves decision models only.")
class TypeSafeCustomProviderConfigInput:
    typesafe_authentication_method: TypeSafeAuthenticationMethodInput
    typesafe_client_kwargs: TypeSafeClientKwargsInput | None = UNSET

    def to_orm(self) -> GenerativeModelCustomerProviderConfig:
        return GenerativeModelCustomerProviderConfig(
            root=TypeSafeCustomProviderConfig(
                typesafe_authentication_method=self.typesafe_authentication_method.to_orm(),
                typesafe_client_kwargs=self.typesafe_client_kwargs.to_orm()
                if self.typesafe_client_kwargs
                else None,
            )
        )


@strawberry.input(one_of=True)
class GenerativeModelCustomerProviderConfigInput:
    """Client configuration input for any supported provider type."""

    openai: Optional[OpenAICustomProviderConfigInput] = UNSET
    azure_openai: Optional[AzureOpenAICustomProviderConfigInput] = UNSET
    anthropic: Optional[AnthropicCustomProviderConfigInput] = UNSET
    aws_bedrock: Optional[AWSBedrockCustomProviderConfigInput] = UNSET
    google_genai: Optional[GoogleGenAICustomProviderConfigInput] = UNSET
    typesafe: Optional[TypeSafeCustomProviderConfigInput] = UNSET

    def to_orm(self) -> GenerativeModelCustomerProviderConfig:
        """Convert input config to ORM config based on which provider is set."""
        if self.openai:
            return self.openai.to_orm()
        if self.azure_openai:
            return self.azure_openai.to_orm()
        if self.anthropic:
            return self.anthropic.to_orm()
        if self.aws_bedrock:
            return self.aws_bedrock.to_orm()
        if self.google_genai:
            return self.google_genai.to_orm()
        if self.typesafe:
            return self.typesafe.to_orm()
        raise ValueError(
            "Exactly one of openai, azure_openai, anthropic, aws_bedrock, "
            "google_genai, typesafe must be provided"
        )
