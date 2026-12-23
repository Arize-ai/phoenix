from enum import Enum
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar, Mapping, Optional, Union

import strawberry
from openinference.semconv.trace import OpenInferenceLLMProviderValues, SpanAttributes
from strawberry.types import Info
from typing_extensions import assert_never

from phoenix.config import getenv
from phoenix.db.types.model_provider import (
    SDK_TO_MODEL_PROVIDER,
    ModelProvider,
)
from phoenix.server.api.context import Context
from phoenix.server.api.types.ModelType import ModelType
from phoenix.trace.attributes import get_attribute_value

if TYPE_CHECKING:
    from phoenix.server.api.helpers.model_clients import ModelClient


@strawberry.enum
class GenerativeProviderKey(Enum):
    OPENAI = "OpenAI"
    ANTHROPIC = "Anthropic"
    AZURE_OPENAI = "Azure OpenAI"
    GOOGLE = "Google Gemini"
    DEEPSEEK = "DeepSeek"
    XAI = "xAI"
    OLLAMA = "Ollama"
    AWS = "AWS Bedrock"
    CEREBRAS = "Cerebras"
    FIREWORKS = "Fireworks"
    GROQ = "Groq"
    MOONSHOT = "Moonshot"
    MINIMAX = "MiniMax"
    PERPLEXITY = "Perplexity"
    TOGETHER = "Together"
    ZAI = "Z.ai"
    META = "Meta"
    OPENROUTER = "OpenRouter"
    TYPESAFE = "TypeSafe"

    @classmethod
    def from_model_provider(cls, model_provider: "ModelProvider") -> "GenerativeProviderKey":
        """Convert a ModelProvider to a GenerativeProviderKey."""

        if model_provider is ModelProvider.OPENAI:
            return cls.OPENAI
        elif model_provider is ModelProvider.AZURE_OPENAI:
            return cls.AZURE_OPENAI
        elif model_provider is ModelProvider.ANTHROPIC:
            return cls.ANTHROPIC
        elif model_provider is ModelProvider.GOOGLE:
            return cls.GOOGLE
        elif model_provider is ModelProvider.DEEPSEEK:
            return cls.DEEPSEEK
        elif model_provider is ModelProvider.XAI:
            return cls.XAI
        elif model_provider is ModelProvider.OLLAMA:
            return cls.OLLAMA
        elif model_provider is ModelProvider.AWS:
            return cls.AWS
        elif model_provider is ModelProvider.CEREBRAS:
            return cls.CEREBRAS
        elif model_provider is ModelProvider.FIREWORKS:
            return cls.FIREWORKS
        elif model_provider is ModelProvider.GROQ:
            return cls.GROQ
        elif model_provider is ModelProvider.MOONSHOT:
            return cls.MOONSHOT
        elif model_provider is ModelProvider.MINIMAX:
            return cls.MINIMAX
        elif model_provider is ModelProvider.PERPLEXITY:
            return cls.PERPLEXITY
        elif model_provider is ModelProvider.TOGETHER:
            return cls.TOGETHER
        elif model_provider is ModelProvider.ZAI:
            return cls.ZAI
        elif model_provider is ModelProvider.META:
            return cls.META
        elif model_provider is ModelProvider.OPENROUTER:
            return cls.OPENROUTER
        elif model_provider is ModelProvider.TYPESAFE:
            return cls.TYPESAFE
        assert_never(model_provider)

    def to_model_provider(self) -> "ModelProvider":
        if self is GenerativeProviderKey.OPENAI:
            return ModelProvider.OPENAI
        if self is GenerativeProviderKey.AZURE_OPENAI:
            return ModelProvider.AZURE_OPENAI
        if self is GenerativeProviderKey.ANTHROPIC:
            return ModelProvider.ANTHROPIC
        if self is GenerativeProviderKey.GOOGLE:
            return ModelProvider.GOOGLE
        if self is GenerativeProviderKey.AWS:
            return ModelProvider.AWS
        if self is GenerativeProviderKey.DEEPSEEK:
            return ModelProvider.DEEPSEEK
        if self is GenerativeProviderKey.XAI:
            return ModelProvider.XAI
        if self is GenerativeProviderKey.OLLAMA:
            return ModelProvider.OLLAMA
        if self is GenerativeProviderKey.CEREBRAS:
            return ModelProvider.CEREBRAS
        if self is GenerativeProviderKey.FIREWORKS:
            return ModelProvider.FIREWORKS
        if self is GenerativeProviderKey.GROQ:
            return ModelProvider.GROQ
        if self is GenerativeProviderKey.MOONSHOT:
            return ModelProvider.MOONSHOT
        if self is GenerativeProviderKey.MINIMAX:
            return ModelProvider.MINIMAX
        if self is GenerativeProviderKey.PERPLEXITY:
            return ModelProvider.PERPLEXITY
        if self is GenerativeProviderKey.TOGETHER:
            return ModelProvider.TOGETHER
        if self is GenerativeProviderKey.ZAI:
            return ModelProvider.ZAI
        if self is GenerativeProviderKey.META:
            return ModelProvider.META
        if self is GenerativeProviderKey.OPENROUTER:
            return ModelProvider.OPENROUTER
        if self is GenerativeProviderKey.TYPESAFE:
            return ModelProvider.TYPESAFE
        assert_never(self)


GENERATIVE_PROVIDER_KEY_TO_PROVIDER_STRING: Mapping[GenerativeProviderKey, str] = MappingProxyType(
    {
        GenerativeProviderKey.OPENAI: OpenInferenceLLMProviderValues.OPENAI.value,
        GenerativeProviderKey.AZURE_OPENAI: OpenInferenceLLMProviderValues.AZURE.value,
        GenerativeProviderKey.ANTHROPIC: OpenInferenceLLMProviderValues.ANTHROPIC.value,
        GenerativeProviderKey.AWS: OpenInferenceLLMProviderValues.AWS.value,
        GenerativeProviderKey.GOOGLE: OpenInferenceLLMProviderValues.GOOGLE.value,
        GenerativeProviderKey.OLLAMA: "ollama",
        GenerativeProviderKey.DEEPSEEK: OpenInferenceLLMProviderValues.DEEPSEEK.value,
        GenerativeProviderKey.XAI: OpenInferenceLLMProviderValues.XAI.value,
        GenerativeProviderKey.CEREBRAS: "cerebras",
        GenerativeProviderKey.FIREWORKS: "fireworks",
        GenerativeProviderKey.GROQ: "groq",
        GenerativeProviderKey.MOONSHOT: "moonshot",
        GenerativeProviderKey.MINIMAX: "minimax",
        GenerativeProviderKey.PERPLEXITY: "perplexity",
        GenerativeProviderKey.TOGETHER: "together",
        # OpenInference semconv has no `zai` provider value yet; ship a plain
        # string literal until an upstream semconv PR lands.
        GenerativeProviderKey.ZAI: "zai",
        # OpenInference semconv has no `meta` provider value yet; ship a plain
        # string literal until an upstream semconv PR lands.
        GenerativeProviderKey.META: "meta",
        # OpenInference semconv has no `openrouter` provider value yet; ship a
        # plain string literal until an upstream semconv PR lands.
        GenerativeProviderKey.OPENROUTER: "openrouter",
        GenerativeProviderKey.TYPESAFE: OpenInferenceLLMProviderValues.TYPESAFE.value,
    }
)

assert len(GENERATIVE_PROVIDER_KEY_TO_PROVIDER_STRING) == len(GenerativeProviderKey)

# Every provider value that instrumentors are known to emit on spans (always
# lowercase): the OpenInference semantic conventions values plus the values of
# the playground providers, some of which the conventions do not include yet.
KNOWN_LLM_PROVIDER_STRINGS: frozenset[str] = frozenset(
    {provider.value for provider in OpenInferenceLLMProviderValues}
    | set(GENERATIVE_PROVIDER_KEY_TO_PROVIDER_STRING.values())
)

CONFIG_TYPE_TO_GENERATIVE_PROVIDER_KEY: Mapping[str, GenerativeProviderKey] = MappingProxyType(
    {
        sdk: GenerativeProviderKey.from_model_provider(provider)
        for sdk, provider in SDK_TO_MODEL_PROVIDER.items()
    }
)


@strawberry.type
class GenerativeProviderCredentialConfig:
    env_var_name: str
    is_required: bool


@strawberry.type
class GenerativeProvider:
    name: str
    key: GenerativeProviderKey

    model_provider_to_model_prefix_map: ClassVar[dict[GenerativeProviderKey, list[str]]] = {
        GenerativeProviderKey.AZURE_OPENAI: [],
        GenerativeProviderKey.ANTHROPIC: ["claude"],
        GenerativeProviderKey.OPENAI: ["gpt", "o1"],
        GenerativeProviderKey.GOOGLE: ["gemini"],
        GenerativeProviderKey.DEEPSEEK: ["deepseek"],
        GenerativeProviderKey.XAI: ["grok"],
        GenerativeProviderKey.OLLAMA: ["llama", "mistral", "codellama", "phi", "qwen", "gemma"],
        GenerativeProviderKey.AWS: ["nova", "titan"],
        GenerativeProviderKey.CEREBRAS: [],
        GenerativeProviderKey.FIREWORKS: ["accounts/fireworks"],
        GenerativeProviderKey.GROQ: [],
        GenerativeProviderKey.MOONSHOT: ["moonshot", "kimi"],
        GenerativeProviderKey.MINIMAX: ["minimax"],
        GenerativeProviderKey.PERPLEXITY: ["sonar"],
        GenerativeProviderKey.TOGETHER: [],
        GenerativeProviderKey.ZAI: ["glm"],
        GenerativeProviderKey.META: ["muse"],
        # OpenRouter model ids are namespaced as ``vendor/model`` and span the
        # whole catalog, so there is no distinctive prefix to match on.
        GenerativeProviderKey.OPENROUTER: [],
        GenerativeProviderKey.TYPESAFE: ["jev"],
    }

    attribute_provider_to_generative_provider_map: ClassVar[dict[str, GenerativeProviderKey]] = {
        OpenInferenceLLMProviderValues.OPENAI.value: GenerativeProviderKey.OPENAI,
        OpenInferenceLLMProviderValues.ANTHROPIC.value: GenerativeProviderKey.ANTHROPIC,
        OpenInferenceLLMProviderValues.AZURE.value: GenerativeProviderKey.AZURE_OPENAI,
        OpenInferenceLLMProviderValues.GOOGLE.value: GenerativeProviderKey.GOOGLE,
        OpenInferenceLLMProviderValues.AWS.value: GenerativeProviderKey.AWS,
        OpenInferenceLLMProviderValues.TYPESAFE.value: GenerativeProviderKey.TYPESAFE,
        # Note: DeepSeek uses OpenAI compatibility but we can't duplicate the key in the dict
        # The provider will be determined through model name prefix matching instead
        # Note: xAI uses OpenAI compatibility but we can't duplicate the key in the dict
        # The provider will be determined through model name prefix matching instead
        # Note: Ollama uses OpenAI compatibility but we can't duplicate the key in the dict
        # The provider will be determined through model name prefix matching instead
    }

    """
    A map of model provider keys to their credential requirements.
    E.x. OpenAI requires a single API key
    """
    model_provider_to_credential_requirements_map: ClassVar[
        dict[GenerativeProviderKey, list[GenerativeProviderCredentialConfig]]
    ] = {
        GenerativeProviderKey.AZURE_OPENAI: [
            GenerativeProviderCredentialConfig(
                env_var_name="AZURE_OPENAI_API_KEY", is_required=True
            )
        ],
        GenerativeProviderKey.ANTHROPIC: [
            GenerativeProviderCredentialConfig(env_var_name="ANTHROPIC_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.OPENAI: [
            GenerativeProviderCredentialConfig(env_var_name="OPENAI_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.GOOGLE: [
            GenerativeProviderCredentialConfig(env_var_name="GEMINI_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.DEEPSEEK: [
            GenerativeProviderCredentialConfig(env_var_name="DEEPSEEK_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.XAI: [
            GenerativeProviderCredentialConfig(env_var_name="XAI_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.OLLAMA: [],
        GenerativeProviderKey.CEREBRAS: [
            GenerativeProviderCredentialConfig(env_var_name="CEREBRAS_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.FIREWORKS: [
            GenerativeProviderCredentialConfig(env_var_name="FIREWORKS_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.GROQ: [
            GenerativeProviderCredentialConfig(env_var_name="GROQ_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.MOONSHOT: [
            GenerativeProviderCredentialConfig(env_var_name="MOONSHOT_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.MINIMAX: [
            GenerativeProviderCredentialConfig(env_var_name="MINIMAX_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.PERPLEXITY: [
            GenerativeProviderCredentialConfig(env_var_name="PERPLEXITY_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.TOGETHER: [
            GenerativeProviderCredentialConfig(env_var_name="TOGETHER_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.ZAI: [
            GenerativeProviderCredentialConfig(env_var_name="ZAI_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.META: [
            GenerativeProviderCredentialConfig(env_var_name="META_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.OPENROUTER: [
            GenerativeProviderCredentialConfig(env_var_name="OPENROUTER_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.TYPESAFE: [
            GenerativeProviderCredentialConfig(env_var_name="TYPESAFE_API_KEY", is_required=True)
        ],
        GenerativeProviderKey.AWS: [
            GenerativeProviderCredentialConfig(env_var_name="AWS_ACCESS_KEY_ID", is_required=True),
            GenerativeProviderCredentialConfig(
                env_var_name="AWS_SECRET_ACCESS_KEY", is_required=True
            ),
            GenerativeProviderCredentialConfig(env_var_name="AWS_SESSION_TOKEN", is_required=False),
        ],
    }

    def _client(self, model_type: Optional[ModelType] = None) -> Optional[type["ModelClient[Any]"]]:
        from phoenix.server.api.helpers.client_registry import CLIENT_REGISTRY

        if model_type is not None:
            return CLIENT_REGISTRY.get_client(self.key, model_type=model_type.to_model_type_key())
        for key in CLIENT_REGISTRY.model_types(self.key):
            if client := CLIENT_REGISTRY.get_client(self.key, model_type=key):
                return client
        return None

    @strawberry.field
    async def dependencies(self, model_type: Optional[ModelType] = None) -> list[str]:
        client = self._client(model_type)
        return [dependency.name for dependency in client.dependencies()] if client else []

    @strawberry.field
    async def dependencies_installed(self, model_type: Optional[ModelType] = None) -> bool:
        client = self._client(model_type)
        return client.dependencies_are_installed() if client else False

    @strawberry.field(
        description=(
            "The model types this provider offers: chat models, decision models, or both. "
            "Derived from which clients serve the provider, not from its name."
        )
    )  # type: ignore
    async def model_types(self) -> list[ModelType]:
        from phoenix.server.api.helpers.client_registry import CLIENT_REGISTRY

        return [ModelType[model_type] for model_type in CLIENT_REGISTRY.model_types(self.key)]

    @strawberry.field(description="The credential requirements for the provider")  # type: ignore
    async def credential_requirements(self) -> list[GenerativeProviderCredentialConfig]:
        # Handle providers that don't require credentials
        credential_requirements = self.model_provider_to_credential_requirements_map.get(self.key)
        if credential_requirements is None:
            return []
        return self.model_provider_to_credential_requirements_map[self.key]

    @strawberry.field(description="Whether the credentials are set on the server for the provider")  # type: ignore
    async def credentials_set(self, info: Info[Context, None]) -> bool:
        credential_requirements = self.model_provider_to_credential_requirements_map.get(self.key)
        if credential_requirements is None:
            return True
        secret_keys = []
        for credential_config in credential_requirements:
            if (
                not credential_config.is_required
                or getenv(credential_config.env_var_name) is not None
            ):
                continue
            secret_keys.append(credential_config.env_var_name)
        if not secret_keys:
            return True
        for secret in await info.context.data_loaders.secrets.load_many(secret_keys):
            if secret is None:
                return False
            try:
                info.context.decrypt(secret.value)
            except Exception:
                return False
        return True

    @classmethod
    def _infer_model_provider_from_model_name(
        cls,
        model_name: str,
    ) -> Union[GenerativeProviderKey, None]:
        for provider, prefixes in cls.model_provider_to_model_prefix_map.items():
            if any(prefix.lower() in model_name.lower() for prefix in prefixes):
                return provider
        return None

    @classmethod
    def get_model_provider_from_attributes(
        cls,
        attributes: dict[str, Any],
    ) -> Union[GenerativeProviderKey, None]:
        llm_provider: Optional[str] = get_attribute_value(attributes, SpanAttributes.LLM_PROVIDER)

        if isinstance(llm_provider, str) and (
            provider := cls.attribute_provider_to_generative_provider_map.get(llm_provider)
        ):
            return provider
        llm_model = get_attribute_value(attributes, SpanAttributes.LLM_MODEL_NAME)
        if isinstance(llm_model, str):
            return cls._infer_model_provider_from_model_name(llm_model)
        return None
