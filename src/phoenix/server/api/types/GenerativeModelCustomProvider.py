from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Annotated, Callable, TypeVar, Union

import strawberry
from pydantic import ValidationError
from strawberry import UNSET
from strawberry.relay import Node, NodeID
from strawberry.scalars import JSON
from strawberry.types import Info
from typing_extensions import Self, assert_never

from phoenix.db import models as db_models
from phoenix.db.types import model_provider as mp
from phoenix.server.api.context import Context
from phoenix.server.api.helpers.client_registry import CLIENT_REGISTRY
from phoenix.server.api.helpers.custom_provider_secrets import bind_config_secrets
from phoenix.server.api.input_types.ModelClientOptionsInput import OpenAIApiType
from phoenix.server.api.types.BoundRedactedString import BoundRedactedString
from phoenix.server.api.types.GenerativeProvider import (
    CONFIG_TYPE_TO_GENERATIVE_PROVIDER_KEY,
)
from phoenix.server.api.types.ModelType import ModelType
from phoenix.server.redaction import get_redactor

if TYPE_CHECKING:
    from phoenix.server.api.types.User import User


class GenerativeModelSDK(Enum):
    OPENAI = "openai"
    AZURE_OPENAI = "azure_openai"
    ANTHROPIC = "anthropic"
    AWS_BEDROCK = "aws_bedrock"
    GOOGLE_GENAI = "google_genai"
    TYPESAFE = "typesafe"


@strawberry.type
class UnparsableConfig:
    parse_error: str


@strawberry.type(description="A custom provider's models of one type, with their settings.")
class ModelsOfType:
    names: list[str] = strawberry.field(
        description=(
            "Model names the model menu suggests in place of the built-in list; empty suggests "
            "the built-in models. Not an allowlist: any name the endpoint accepts works."
        )
    )

    @classmethod
    def from_orm(cls, served: mp.ModelsOfType | None) -> Self | None:
        if served is None:
            return None
        return cls(names=list(served.names))


@strawberry.type(
    description="A custom provider's models, by type; the endpoint serves a type when it is set."
)
class ProviderModels:
    chat: ModelsOfType | None
    decision: ModelsOfType | None = strawberry.field(
        description=(
            "Decision models run over the provider's own SDK's protocol (the OpenAI Decisions "
            "API for OpenAI, System One for TypeSafe), at its base URL, with its API key and "
            "headers."
        )
    )

    @classmethod
    def from_orm(cls, served: mp.ProviderModels) -> Self:
        return cls(
            chat=ModelsOfType.from_orm(served.chat),
            decision=ModelsOfType.from_orm(served.decision),
        )


@strawberry.type
class AzureADTokenProvider:
    azure_tenant_id: str
    azure_client_id: str
    azure_client_secret: BoundRedactedString
    scope: str

    @classmethod
    def from_orm(cls, provider: mp.AuthenticationMethodAzureADTokenProvider) -> Self:
        return cls(
            azure_tenant_id=provider.azure_tenant_id,
            azure_client_id=provider.azure_client_id,
            azure_client_secret=BoundRedactedString(provider.azure_client_secret),
            scope=provider.scope,
        )


@strawberry.type
class OpenAIAuthenticationMethod:
    api_key: BoundRedactedString | None = UNSET

    @classmethod
    def from_orm(cls, method: mp.OpenAIAuthenticationMethod) -> Self:
        return cls(api_key=BoundRedactedString(method.api_key))


@strawberry.type
class OpenAIClientKwargs:
    base_url: str | None = UNSET
    organization: str | None = UNSET
    project: str | None = UNSET
    default_headers: JSON | None = UNSET

    @classmethod
    def from_orm(cls, kwargs: mp.OpenAIClientKwargs | None) -> Self | None:
        if not kwargs:
            return None
        return cls(
            base_url=kwargs.base_url,
            organization=kwargs.organization,
            project=kwargs.project,
            default_headers=JSON(kwargs.default_headers)
            if kwargs.default_headers is not None
            else None,
        )


@strawberry.type
class OpenAICustomProviderConfig:
    openai_authentication_method: OpenAIAuthenticationMethod
    openai_client_kwargs: OpenAIClientKwargs | None = UNSET
    openai_api_type: OpenAIApiType

    @classmethod
    def from_orm(cls, config: mp.OpenAICustomProviderConfig) -> Self:
        return cls(
            openai_authentication_method=OpenAIAuthenticationMethod.from_orm(
                config.openai_authentication_method
            ),
            openai_client_kwargs=OpenAIClientKwargs.from_orm(config.openai_client_kwargs),
            openai_api_type=OpenAIApiType(config.openai_api_type),
        )


@strawberry.type
class AzureOpenAIAuthenticationMethod:
    api_key: BoundRedactedString | None = UNSET
    azure_ad_token_provider: AzureADTokenProvider | None = UNSET
    default_credentials: bool | None = strawberry.field(
        default=UNSET,
        description="Use SDK default credentials (Managed Identity, Azure CLI, env vars).",
    )

    @classmethod
    def from_orm(cls, method: mp.AzureOpenAIAuthenticationMethod) -> Self:
        if method.type == "api_key":
            return cls(
                api_key=BoundRedactedString(method.api_key),
                azure_ad_token_provider=None,
                default_credentials=None,
            )
        if method.type == "azure_ad_token_provider":
            return cls(
                api_key=None,
                azure_ad_token_provider=AzureADTokenProvider.from_orm(method),
                default_credentials=None,
            )
        if method.type == "default_credentials":
            return cls(
                api_key=None,
                azure_ad_token_provider=None,
                default_credentials=True,
            )
        assert_never(method.type)


@strawberry.type
class AzureOpenAIClientKwargs:
    azure_endpoint: str
    default_headers: JSON | None = UNSET

    @classmethod
    def from_orm(cls, kwargs: mp.AzureOpenAIClientKwargs) -> Self:
        return cls(
            azure_endpoint=kwargs.azure_endpoint,
            default_headers=JSON(kwargs.default_headers)
            if kwargs.default_headers is not None
            else None,
        )


@strawberry.type
class AzureOpenAICustomProviderConfig:
    azure_openai_authentication_method: AzureOpenAIAuthenticationMethod
    azure_openai_client_kwargs: AzureOpenAIClientKwargs
    openai_api_type: OpenAIApiType

    @classmethod
    def from_orm(cls, config: mp.AzureOpenAICustomProviderConfig) -> Self:
        return cls(
            azure_openai_authentication_method=AzureOpenAIAuthenticationMethod.from_orm(
                config.azure_openai_authentication_method
            ),
            azure_openai_client_kwargs=AzureOpenAIClientKwargs.from_orm(
                config.azure_openai_client_kwargs
            ),
            openai_api_type=OpenAIApiType(config.openai_api_type),
        )


@strawberry.type
class AnthropicAuthenticationMethod:
    api_key: BoundRedactedString | None = UNSET

    @classmethod
    def from_orm(cls, method: mp.AnthropicAuthenticationMethod) -> Self:
        return cls(api_key=BoundRedactedString(method.api_key))


@strawberry.type
class AnthropicClientKwargs:
    base_url: str | None = UNSET
    default_headers: JSON | None = UNSET

    @classmethod
    def from_orm(cls, kwargs: mp.AnthropicClientKwargs | None) -> Self | None:
        if not kwargs:
            return None
        return cls(
            base_url=kwargs.base_url,
            default_headers=JSON(kwargs.default_headers)
            if kwargs.default_headers is not None
            else None,
        )


@strawberry.type
class AnthropicCustomProviderConfig:
    anthropic_authentication_method: AnthropicAuthenticationMethod
    anthropic_client_kwargs: AnthropicClientKwargs | None = UNSET

    @classmethod
    def from_orm(cls, config: mp.AnthropicCustomProviderConfig) -> Self:
        return cls(
            anthropic_authentication_method=AnthropicAuthenticationMethod.from_orm(
                config.anthropic_authentication_method
            ),
            anthropic_client_kwargs=AnthropicClientKwargs.from_orm(config.anthropic_client_kwargs),
        )


@strawberry.type
class AWSBedrockAccessKeys:
    """AWS access key credentials."""

    aws_access_key_id: str
    aws_secret_access_key: BoundRedactedString
    aws_session_token: BoundRedactedString | None = UNSET

    @classmethod
    def from_orm(cls, method: mp.AWSBedrockAuthenticationMethodAccessKeys) -> Self:
        return cls(
            aws_access_key_id=method.aws_access_key_id,
            aws_secret_access_key=BoundRedactedString(method.aws_secret_access_key),
            aws_session_token=(
                BoundRedactedString(method.aws_session_token)
                if method.aws_session_token is not None
                else None
            ),
        )


@strawberry.type
class AWSBedrockAuthenticationMethod:
    access_keys: AWSBedrockAccessKeys | None = strawberry.field(
        default=UNSET,
        description="Explicit AWS access key credentials.",
    )
    default_credentials: bool | None = strawberry.field(
        default=UNSET,
        description="Use SDK default credentials (IAM role, env vars, config files).",
    )

    @classmethod
    def from_orm(cls, method: mp.AWSBedrockAuthenticationMethod) -> Self:
        if method.type == "access_keys":
            return cls(
                access_keys=AWSBedrockAccessKeys.from_orm(method),
                default_credentials=None,
            )
        if method.type == "default_credentials":
            return cls(
                access_keys=None,
                default_credentials=True,
            )
        assert_never(method.type)


@strawberry.type
class AWSBedrockClientKwargs:
    region_name: str
    endpoint_url: str | None = UNSET

    @classmethod
    def from_orm(cls, kwargs: mp.AWSBedrockClientKwargs) -> Self:
        return cls(
            region_name=kwargs.region_name,
            endpoint_url=kwargs.endpoint_url,
        )


@strawberry.type
class AWSBedrockCustomProviderConfig:
    aws_bedrock_authentication_method: AWSBedrockAuthenticationMethod
    aws_bedrock_client_kwargs: AWSBedrockClientKwargs

    @classmethod
    def from_orm(cls, config: mp.AWSBedrockCustomProviderConfig) -> Self:
        return cls(
            aws_bedrock_authentication_method=AWSBedrockAuthenticationMethod.from_orm(
                config.aws_bedrock_authentication_method
            ),
            aws_bedrock_client_kwargs=AWSBedrockClientKwargs.from_orm(
                config.aws_bedrock_client_kwargs
            ),
        )


@strawberry.type
class GoogleGenAIAuthenticationMethod:
    api_key: BoundRedactedString | None = UNSET

    @classmethod
    def from_orm(cls, method: mp.GoogleGenAIAuthenticationMethod) -> Self:
        return cls(api_key=BoundRedactedString(method.api_key))


@strawberry.type
class GoogleGenAIHttpOptions:
    base_url: str | None = UNSET
    headers: JSON | None = UNSET

    @classmethod
    def from_orm(cls, http_options: mp.GoogleGenAIHttpOptions | None) -> Self | None:
        if not http_options:
            return None
        return cls(
            base_url=http_options.base_url,
            headers=JSON(dict(http_options.headers)) if http_options.headers else None,
        )


@strawberry.type
class GoogleGenAIClientKwargs:
    http_options: GoogleGenAIHttpOptions | None = UNSET

    @classmethod
    def from_orm(cls, kwargs: mp.GoogleGenAIClientKwargs | None) -> Self | None:
        if not kwargs:
            return None
        http_options = (
            GoogleGenAIHttpOptions.from_orm(kwargs.http_options) if kwargs.http_options else None
        )
        return cls(http_options=http_options)


@strawberry.type
class GoogleGenAICustomProviderConfig:
    google_genai_authentication_method: GoogleGenAIAuthenticationMethod
    google_genai_client_kwargs: GoogleGenAIClientKwargs | None = UNSET

    @classmethod
    def from_orm(cls, config: mp.GoogleGenAICustomProviderConfig) -> Self:
        return cls(
            google_genai_authentication_method=GoogleGenAIAuthenticationMethod.from_orm(
                config.google_genai_authentication_method
            ),
            google_genai_client_kwargs=GoogleGenAIClientKwargs.from_orm(
                config.google_genai_client_kwargs
            ),
        )


@strawberry.type
class TypeSafeAuthenticationMethod:
    api_key: BoundRedactedString | None = UNSET

    @classmethod
    def from_orm(cls, method: mp.TypeSafeAuthenticationMethod) -> Self:
        return cls(api_key=BoundRedactedString(method.api_key))


@strawberry.type
class TypeSafeClientKwargs:
    base_url: str | None = UNSET
    default_headers: JSON | None = UNSET

    @classmethod
    def from_orm(cls, kwargs: mp.TypeSafeClientKwargs | None) -> Self | None:
        if not kwargs:
            return None
        return cls(
            base_url=kwargs.base_url,
            default_headers=JSON(dict(kwargs.default_headers))
            if kwargs.default_headers is not None
            else None,
        )


@strawberry.type(description="A System One-compatible endpoint; it serves decision models only.")
class TypeSafeCustomProviderConfig:
    typesafe_authentication_method: TypeSafeAuthenticationMethod
    typesafe_client_kwargs: TypeSafeClientKwargs | None = UNSET

    @classmethod
    def from_orm(cls, config: mp.TypeSafeCustomProviderConfig) -> Self:
        return cls(
            typesafe_authentication_method=TypeSafeAuthenticationMethod.from_orm(
                config.typesafe_authentication_method
            ),
            typesafe_client_kwargs=TypeSafeClientKwargs.from_orm(config.typesafe_client_kwargs),
        )


_ConfigT = TypeVar("_ConfigT", bound=mp.GenerativeModelCustomerProviderConfigType)

# Union type for polymorphic config field
CustomProviderConfig = Annotated[
    Union[
        OpenAICustomProviderConfig,
        AzureOpenAICustomProviderConfig,
        AnthropicCustomProviderConfig,
        AWSBedrockCustomProviderConfig,
        GoogleGenAICustomProviderConfig,
        TypeSafeCustomProviderConfig,
        UnparsableConfig,
    ],
    strawberry.union("CustomProviderConfig"),
]


def _parse_config(
    sdk: db_models.GenerativeModelSDK,
    encrypted_config: bytes,
    decrypt: Callable[[bytes], bytes],
    *,
    provider_id: int,
) -> CustomProviderConfig:
    """Parse the encrypted config based on the SDK type.

    Credentials are emitted as tokens bound to this provider and its destination.
    """
    redactor = get_redactor()

    def bind(config: _ConfigT) -> _ConfigT:
        bound = bind_config_secrets(
            redactor=redactor,
            provider_id=provider_id,
            config=mp.GenerativeModelCustomerProviderConfig(root=config),
        )
        return bound.root  # type: ignore[return-value]

    try:
        data = decrypt(encrypted_config)
    except ValueError:
        return UnparsableConfig(parse_error="Config cannot be decrypted")

    try:
        if sdk == "openai":
            openai_config = mp.OpenAICustomProviderConfig.model_validate_json(data)
            return OpenAICustomProviderConfig.from_orm(bind(openai_config))
        elif sdk == "azure_openai":
            azure_config = mp.AzureOpenAICustomProviderConfig.model_validate_json(data)
            return AzureOpenAICustomProviderConfig.from_orm(bind(azure_config))
        elif sdk == "anthropic":
            anthropic_config = mp.AnthropicCustomProviderConfig.model_validate_json(data)
            return AnthropicCustomProviderConfig.from_orm(bind(anthropic_config))
        elif sdk == "aws_bedrock":
            bedrock_config = mp.AWSBedrockCustomProviderConfig.model_validate_json(data)
            return AWSBedrockCustomProviderConfig.from_orm(bind(bedrock_config))
        elif sdk == "google_genai":
            google_config = mp.GoogleGenAICustomProviderConfig.model_validate_json(data)
            return GoogleGenAICustomProviderConfig.from_orm(bind(google_config))
        elif sdk == "typesafe":
            typesafe_config = mp.TypeSafeCustomProviderConfig.model_validate_json(data)
            return TypeSafeCustomProviderConfig.from_orm(bind(typesafe_config))
        else:
            assert_never(sdk)
    except ValidationError:
        return UnparsableConfig(parse_error="Config cannot be parsed")


@strawberry.type
class GenerativeModelCustomProvider(Node):
    id: NodeID[int]
    db_record: strawberry.Private[db_models.GenerativeModelCustomProvider | None] = None

    def __post_init__(self) -> None:
        if self.db_record and self.id != self.db_record.id:
            raise ValueError("GenerativeModelCustomProvider ID mismatch")

    @strawberry.field(description="The name of this provider.")  # type: ignore
    async def name(self, info: Info[Context, None]) -> str:
        if self.db_record:
            val = self.db_record.name
        else:
            val = await info.context.data_loaders.generative_model_custom_provider_fields.load(
                (self.id, db_models.GenerativeModelCustomProvider.name),
            )
        return val

    @strawberry.field(description="The description of this provider.")  # type: ignore
    async def description(self, info: Info[Context, None]) -> str | None:
        if self.db_record:
            val = self.db_record.description
        else:
            val = await info.context.data_loaders.generative_model_custom_provider_fields.load(
                (self.id, db_models.GenerativeModelCustomProvider.description),
            )
        return val

    @strawberry.field(description="The provider of this provider.")  # type: ignore
    async def provider(self, info: Info[Context, None]) -> str:
        if self.db_record:
            val = self.db_record.provider
        else:
            val = await info.context.data_loaders.generative_model_custom_provider_fields.load(
                (self.id, db_models.GenerativeModelCustomProvider.provider),
            )
        return val

    @strawberry.field(description="The creation timestamp of this provider.")  # type: ignore
    async def created_at(self, info: Info[Context, None]) -> datetime:
        if self.db_record:
            val = self.db_record.created_at
        else:
            val = await info.context.data_loaders.generative_model_custom_provider_fields.load(
                (self.id, db_models.GenerativeModelCustomProvider.created_at),
            )
        return val

    @strawberry.field(description="The last updated timestamp of this provider.")  # type: ignore
    async def updated_at(self, info: Info[Context, None]) -> datetime:
        if self.db_record:
            val = self.db_record.updated_at
        else:
            val = await info.context.data_loaders.generative_model_custom_provider_fields.load(
                (self.id, db_models.GenerativeModelCustomProvider.updated_at),
            )
        return val

    @strawberry.field(description="The SDK of this provider.")  # type: ignore
    async def sdk(self, info: Info[Context, None]) -> GenerativeModelSDK:
        if self.db_record:
            sdk = self.db_record.sdk
        else:
            sdk = await info.context.data_loaders.generative_model_custom_provider_fields.load(
                (self.id, db_models.GenerativeModelCustomProvider.sdk),
            )
        return GenerativeModelSDK(sdk)

    @strawberry.field(description="The config of this provider.")  # type: ignore
    async def config(self, info: Info[Context, None]) -> CustomProviderConfig:
        if self.db_record:
            sdk = self.db_record.sdk
            encrypted_config = self.db_record.config
        else:
            (
                sdk,
                encrypted_config,
            ) = await info.context.data_loaders.generative_model_custom_provider_fields.load_many(
                [
                    (self.id, db_models.GenerativeModelCustomProvider.sdk),
                    (self.id, db_models.GenerativeModelCustomProvider.config),
                ]
            )
        return _parse_config(
            sdk,
            encrypted_config,
            info.context.decrypt,
            provider_id=self.id,
        )

    @strawberry.field(description="The user that created this provider.")  # type: ignore
    async def user(
        self, info: Info[Context, None]
    ) -> Annotated["User", strawberry.lazy(".User")] | None:
        if self.db_record:
            user_id = self.db_record.user_id
        else:
            user_id = await info.context.data_loaders.generative_model_custom_provider_fields.load(
                (self.id, db_models.GenerativeModelCustomProvider.user_id),
            )
        if user_id is None:
            return None
        from .User import User

        return User(id=user_id)

    async def _sdk(self, info: Info[Context, None]) -> db_models.GenerativeModelSDK:
        if self.db_record:
            return self.db_record.sdk
        sdk: db_models.GenerativeModelSDK = (
            await info.context.data_loaders.generative_model_custom_provider_fields.load(
                (self.id, db_models.GenerativeModelCustomProvider.sdk),
            )
        )
        return sdk

    async def _provider_models(self, info: Info[Context, None]) -> mp.ProviderModels:
        if self.db_record:
            return self.db_record.models
        return await info.context.data_loaders.custom_provider_models.load(self.id)

    @strawberry.field(
        description=(
            "This provider's models, by type, with the names the model menu suggests. The "
            "admin declares them; its SDK limits which types it can serve."
        )
    )  # type: ignore
    async def models(self, info: Info[Context, None]) -> ProviderModels:
        return ProviderModels.from_orm(await self._provider_models(info))

    @strawberry.field(
        description=(
            "The model types this provider serves: chat models, decision models, or both. "
            "The keys of models."
        )
    )  # type: ignore
    async def model_types(self, info: Info[Context, None]) -> list[ModelType]:
        served = await self._provider_models(info)
        return [
            ModelType[key] for key in mp.MODEL_TYPES if served.get_models_of_type(key) is not None
        ]

    @strawberry.field(
        description=(
            "Model names for the model menu: the names set for this model type, or the "
            "SDK's built-in list when there are none; empty when it serves no models of that "
            "type. Any model name the endpoint accepts can be used."
        )
    )  # type: ignore
    async def model_names(
        self, info: Info[Context, None], model_type: ModelType = ModelType.CHAT
    ) -> list[str]:
        served = await self._provider_models(info)
        key = model_type.to_model_type_key()
        models_of_type = served.get_models_of_type(key)
        if models_of_type is None:
            return []
        if models_of_type.names:
            return list(models_of_type.names)
        return CLIENT_REGISTRY.list_models(
            CONFIG_TYPE_TO_GENERATIVE_PROVIDER_KEY[await self._sdk(info)], model_type=key
        )
