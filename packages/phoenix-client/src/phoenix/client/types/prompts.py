from __future__ import annotations

from abc import ABC
from collections import abc
from dataclasses import dataclass
from types import MappingProxyType
from typing import (
    TYPE_CHECKING,
    Any,
    Literal,
    Mapping,
    Optional,
    Sequence,
    Union,
)

from typing_extensions import Self, TypeAlias, assert_never

from phoenix.client.__generated__ import v1
from phoenix.client.helpers.sdk.anthropic.messages import (
    AnthropicMessageModelKwargs,
    create_prompt_version_from_anthropic,
)
from phoenix.client.helpers.sdk.anthropic.messages import (
    to_chat_messages_and_kwargs as to_messages_anthropic,
)
from phoenix.client.helpers.sdk.google_genai.generate_content import (
    GoogleGenAIModelKwargs,
    create_prompt_version_from_google_genai,
)
from phoenix.client.helpers.sdk.google_genai.generate_content import (
    to_chat_messages_and_kwargs as to_messages_google_genai,
)
from phoenix.client.helpers.sdk.openai.chat import (
    OpenAIChatCompletionModelKwargs,
    create_prompt_version_from_openai,
)
from phoenix.client.helpers.sdk.openai.chat import (
    to_chat_messages_and_kwargs as to_messages_openai,
)
from phoenix.client.utils.template_formatters import TemplateFormatter

if TYPE_CHECKING:
    from anthropic.types import MessageParam
    from anthropic.types.message_create_params import MessageCreateParamsBase
    from google.genai import types as genai_types
    from openai.types.chat import ChatCompletionMessageParam
    from openai.types.chat.completion_create_params import CompletionCreateParamsBase

__all__ = [
    "PromptVersion",
    "OpenAIPrompt",
    "AnthropicPrompt",
    "GoogleGenAIPrompt",
    "SDK",
]


class PromptVersion:
    """
    Represents a version of a prompt for different model providers.
    """

    def __init__(
        self,
        prompt: Sequence[v1.PromptMessage],
        /,
        *,
        model_name: str,
        description: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        model_provider: Literal[
            "OPENAI",
            "AZURE_OPENAI",
            "ANTHROPIC",
            "GOOGLE",
            "DEEPSEEK",
            "XAI",
            "AWS",
            "OLLAMA",
            "CEREBRAS",
            "FIREWORKS",
            "GROQ",
            "MOONSHOT",
            "MINIMAX",
            "PERPLEXITY",
            "TOGETHER",
            "ZAI",
            "META",
            "OPENROUTER",
            "TYPESAFE",
        ] = "OPENAI",
        template_format: Literal["F_STRING", "MUSTACHE", "NONE"] = "MUSTACHE",
        custom_provider_id: Optional[str] = None,
    ) -> None:
        """
        Initializes a PromptVersion for syncing and template application

        Args:
            prompt (Sequence[v1.PromptMessage]): A sequence of prompt messages.
            model_name (str): The name of the model to use for the prompt.
            description (Optional[str]): A description of the prompt. Defaults
                to None.
            metadata (Optional[Mapping[str, Any]]): Metadata for the prompt version.
            model_provider (Literal["OPENAI", "AZURE_OPENAI", "ANTHROPIC",
                "GOOGLE", "DEEPSEEK", "XAI", "AWS", "OLLAMA", "CEREBRAS",
                "FIREWORKS", "GROQ", "MOONSHOT", "MINIMAX", "PERPLEXITY",
                "TOGETHER", "ZAI", "META", "OPENROUTER", "TYPESAFE"]): The
                provider of the model to use for the prompt. Defaults to
                "OPENAI". "TYPESAFE" offers decision models only and raises
                ``ValueError``.
            template_format (Literal["F_STRING", "MUSTACHE", "NONE"]): The
            format of the template
                to use for the prompt. Defaults to "MUSTACHE".
            custom_provider_id (Optional[str]): The ID of a custom model
                provider configured in Phoenix. The provider must be compatible
                with ``model_provider``, which still determines the invocation
                parameter format. Defaults to None.
        """
        self._template = v1.PromptChatTemplate(messages=prompt, type="chat")
        self._template_type: Literal["CHAT"] = "CHAT"
        self._model_name = model_name
        self._model_provider: Literal[
            "OPENAI",
            "AZURE_OPENAI",
            "ANTHROPIC",
            "GOOGLE",
            "DEEPSEEK",
            "XAI",
            "AWS",
            "OLLAMA",
            "CEREBRAS",
            "FIREWORKS",
            "GROQ",
            "MOONSHOT",
            "MINIMAX",
            "PERPLEXITY",
            "TOGETHER",
            "ZAI",
            "META",
            "OPENROUTER",
            "TYPESAFE",
        ] = model_provider
        self._template_format: Literal["F_STRING", "MUSTACHE", "NONE"] = template_format
        self._description = description
        self._metadata = dict(metadata or {})
        self._custom_provider_id = custom_provider_id
        self._invocation_parameters: Union[
            v1.PromptOpenAIInvocationParameters,
            v1.PromptAzureOpenAIInvocationParameters,
            v1.PromptAnthropicInvocationParameters,
            v1.PromptGoogleInvocationParameters,
            v1.PromptDeepSeekInvocationParameters,
            v1.PromptXAIInvocationParameters,
            v1.PromptOllamaInvocationParameters,
            v1.PromptAwsInvocationParameters,
            v1.PromptCerebrasInvocationParameters,
            v1.PromptFireworksInvocationParameters,
            v1.PromptGroqInvocationParameters,
            v1.PromptMoonshotInvocationParameters,
            v1.PromptPerplexityInvocationParameters,
            v1.PromptTogetherInvocationParameters,
            v1.PromptZAIInvocationParameters,
            v1.PromptMetaInvocationParameters,
        ]
        if model_provider == "OPENAI":
            self._invocation_parameters = v1.PromptOpenAIInvocationParameters(
                type="openai",
                openai=v1.PromptOpenAIInvocationParametersContent(),
            )
        elif model_provider == "AZURE_OPENAI":
            self._invocation_parameters = v1.PromptAzureOpenAIInvocationParameters(
                type="azure_openai",
                azure_openai=v1.PromptAzureOpenAIInvocationParametersContent(),
            )
        elif model_provider == "ANTHROPIC":
            self._invocation_parameters = v1.PromptAnthropicInvocationParameters(
                type="anthropic",
                anthropic=v1.PromptAnthropicInvocationParametersContent(
                    max_tokens=1000,
                ),
            )
        elif model_provider == "GOOGLE":
            self._invocation_parameters = v1.PromptGoogleInvocationParameters(
                type="google",
                google=v1.PromptGoogleInvocationParametersContent(),
            )
        elif model_provider == "DEEPSEEK":
            self._invocation_parameters = v1.PromptDeepSeekInvocationParameters(
                type="deepseek",
                deepseek=v1.PromptDeepSeekInvocationParametersContent(),
            )
        elif model_provider == "XAI":
            self._invocation_parameters = v1.PromptXAIInvocationParameters(
                type="xai",
                xai=v1.PromptXAIInvocationParametersContent(),
            )
        elif model_provider == "OLLAMA":
            self._invocation_parameters = v1.PromptOllamaInvocationParameters(
                type="ollama",
                ollama=v1.PromptOllamaInvocationParametersContent(),
            )
        elif model_provider == "AWS":
            self._invocation_parameters = v1.PromptAwsInvocationParameters(
                type="aws",
                aws=v1.PromptAwsInvocationParametersContent(),
            )
        elif model_provider == "CEREBRAS":
            self._invocation_parameters = v1.PromptCerebrasInvocationParameters(
                type="cerebras",
                cerebras=v1.PromptCerebrasInvocationParametersContent(),
            )
        elif model_provider == "FIREWORKS":
            self._invocation_parameters = v1.PromptFireworksInvocationParameters(
                type="fireworks",
                fireworks=v1.PromptFireworksInvocationParametersContent(),
            )
        elif model_provider == "GROQ":
            self._invocation_parameters = v1.PromptGroqInvocationParameters(
                type="groq",
                groq=v1.PromptGroqInvocationParametersContent(),
            )
        elif model_provider == "MOONSHOT":
            self._invocation_parameters = v1.PromptMoonshotInvocationParameters(
                type="moonshot",
                moonshot=v1.PromptMoonshotInvocationParametersContent(),
            )
        elif model_provider == "MINIMAX":
            self._invocation_parameters = v1.PromptOpenAIInvocationParameters(
                type="openai",
                openai=v1.PromptOpenAIInvocationParametersContent(),
            )
        elif model_provider == "PERPLEXITY":
            self._invocation_parameters = v1.PromptPerplexityInvocationParameters(
                type="perplexity",
                perplexity=v1.PromptPerplexityInvocationParametersContent(),
            )
        elif model_provider == "TOGETHER":
            self._invocation_parameters = v1.PromptTogetherInvocationParameters(
                type="together",
                together=v1.PromptTogetherInvocationParametersContent(),
            )
        elif model_provider == "ZAI":
            self._invocation_parameters = v1.PromptZAIInvocationParameters(
                type="zai",
                zai=v1.PromptZAIInvocationParametersContent(),
            )
        elif model_provider == "META":
            self._invocation_parameters = v1.PromptMetaInvocationParameters(
                type="meta",
                meta=v1.PromptMetaInvocationParametersContent(),
            )
        elif model_provider == "OPENROUTER":
            self._invocation_parameters = v1.PromptOpenAIInvocationParameters(
                type="openai",
                openai=v1.PromptOpenAIInvocationParametersContent(),
            )
        elif model_provider == "TYPESAFE":
            # Decision models have no chat prompt; the server rejects them too.
            raise ValueError("TYPESAFE offers decision models only and cannot back a prompt")
        else:
            assert_never(model_provider)
        self._tools: Optional[v1.PromptTools] = None
        self._response_format: Optional[v1.PromptResponseFormatJSONSchema] = None
        self._id: Optional[str] = None

    def __dir__(self) -> list[str]:
        return [
            "id",
            "metadata",
            "format",
            "custom_provider_id",
            "from_openai",
            "from_anthropic",
            "from_google_genai",
        ]

    @property
    def custom_provider_id(self) -> Optional[str]:
        """The ID of the custom model provider this version targets, if any."""
        return self._custom_provider_id

    @property
    def id(self) -> Optional[str]:
        """
        Prompt Version ID if stored in the Phoenix backend
        """
        return self._id

    @property
    def metadata(self) -> dict[str, Any]:
        """Metadata associated with this prompt version."""
        return dict(self._metadata)

    def format(
        self,
        *,
        variables: Mapping[str, Any] = MappingProxyType({}),
        formatter: Optional[TemplateFormatter] = None,
        sdk: Optional[SDK] = None,
    ) -> _FormattedPrompt:
        """
        Formats the prompt for a specific SDK.

        Args:
            variables (Mapping[str, Any]): A mapping of variable names to values to use in the
                prompt. Defaults to an empty mapping.
            formatter (Optional[TemplateFormatter]): A custom template formatter to use for the
                prompt. Defaults to None.
            sdk (Optional[SDK]): The SDK to format the prompt for. Defaults to None.

        Returns:
            The formatted prompt.
        """
        sdk = sdk or _to_sdk(self._model_provider)
        obj = self._dumps()
        if sdk == "openai":
            return OpenAIPrompt(
                *to_messages_openai(
                    obj,
                    variables=variables,
                    formatter=formatter,
                )
            )
        if sdk == "anthropic":
            return AnthropicPrompt(
                *to_messages_anthropic(
                    obj,
                    variables=variables,
                    formatter=formatter,
                )
            )
        if sdk == "google_genai":
            return GoogleGenAIPrompt(
                *to_messages_google_genai(
                    obj,
                    variables=variables,
                    formatter=formatter,
                )
            )
        if sdk == "boto3":
            raise NotImplementedError("Boto3 is not supported yet")
        assert_never(sdk)

    @classmethod
    def _loads(
        cls,
        obj: Union[v1.PromptVersionData, v1.PromptVersion],
    ) -> Self:
        return cls.from_dict(obj)

    @classmethod
    def from_dict(
        cls,
        obj: Union[v1.PromptVersionData, v1.PromptVersion],
    ) -> Self:
        """Load a prompt version from its REST API representation.

        Args:
            obj: Serialized prompt version data, optionally including its server ID.

        Returns:
            PromptVersion: The prompt version with its template and model configuration.
        """
        assert obj["template"]["type"] == "chat"
        messages: Sequence[v1.PromptMessage] = obj["template"]["messages"]
        ans = cls(
            messages,
            model_name=obj["model_name"],
            description=obj.get("description"),
            metadata=obj.get("metadata"),
            model_provider=obj["model_provider"],
            template_format=obj["template_format"],
            custom_provider_id=obj.get("custom_provider_id"),
        )
        ans._invocation_parameters = obj["invocation_parameters"]
        if "tools" in obj:
            ans._tools = obj["tools"]
        if "response_format" in obj:
            ans._response_format = obj["response_format"]
        if "id" in obj:
            ans._id = obj["id"]  # type: ignore[typeddict-item]
        return ans

    def _dumps(
        self,
    ) -> v1.PromptVersionData:
        assert self._template["type"] == "chat"
        ans = v1.PromptVersionData(
            model_provider=self._model_provider,
            model_name=self._model_name,
            template=self._template,
            template_type=self._template_type,
            template_format=self._template_format,
            invocation_parameters=self._invocation_parameters,
        )
        if self._metadata:
            ans["metadata"] = dict(self._metadata)
        if self._tools is not None:
            ans["tools"] = self._tools
        if self._response_format is not None:
            ans["response_format"] = self._response_format
        if self._description is not None:
            ans["description"] = self._description
        if self._custom_provider_id is not None:
            ans["custom_provider_id"] = self._custom_provider_id
        return ans

    @classmethod
    def from_openai(
        cls,
        obj: CompletionCreateParamsBase,
        /,
        *,
        template_format: Literal["F_STRING", "MUSTACHE", "NONE"] = "MUSTACHE",
        description: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        model_provider: Literal["OPENAI", "AZURE_OPENAI", "DEEPSEEK", "XAI", "OLLAMA"] = "OPENAI",
    ) -> Self:
        """
        Creates a prompt version from an OpenAI chat completion model.

        Args:
            obj (CompletionCreateParamsBase): The completion create parameters.
            template_format (Literal["F_STRING", "MUSTACHE", "NONE"]): The format of the template
                to use for the prompt. Defaults to "MUSTACHE".
            description (Optional[str]): A description of the prompt. Defaults to None.
            metadata (Optional[Mapping[str, Any]]): Metadata for the prompt version.
                Defaults to None.
            model_provider (Literal["OPENAI", "AZURE_OPENAI", "DEEPSEEK", "XAI", "OLLAMA"]):
                The provider of the model to use for the prompt. Defaults to "OPENAI".

        Returns:
            PromptVersion: The prompt version.
        """
        return cls._loads(
            create_prompt_version_from_openai(
                obj,
                description=description,
                metadata=metadata,
                template_format=template_format,
                model_provider=model_provider,
            )
        )

    @classmethod
    def from_aws(
        cls,
        obj: CompletionCreateParamsBase,
        /,
        *,
        template_format: Literal["F_STRING", "MUSTACHE", "NONE"] = "MUSTACHE",
        description: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        model_provider: Literal["AWS"] = "AWS",
    ) -> Self:
        raise NotImplementedError("AWS is not supported yet")

    @classmethod
    def from_anthropic(
        cls,
        obj: MessageCreateParamsBase,
        /,
        *,
        template_format: Literal["F_STRING", "MUSTACHE", "NONE"] = "MUSTACHE",
        description: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        model_provider: Literal["ANTHROPIC"] = "ANTHROPIC",
    ) -> Self:
        """
        Creates a prompt version from an Anthropic message model.

        Args:
            obj (MessageCreateParamsBase): The message create parameters.
            template_format (Literal["F_STRING", "MUSTACHE", "NONE"]): The format of the template
                to use for the prompt. Defaults to "MUSTACHE".
            description (Optional[str]): A description of the prompt. Defaults to None.
            metadata (Optional[Mapping[str, Any]]): Metadata for the prompt version.
                Defaults to None.
            model_provider (Literal["ANTHROPIC"]): The provider of the model to use for the prompt.
                Defaults to "ANTHROPIC".

        Returns:
            PromptVersion: The prompt version.
        """
        return cls._loads(
            create_prompt_version_from_anthropic(
                obj,
                description=description,
                metadata=metadata,
                template_format=template_format,
                model_provider=model_provider,
            )
        )

    @classmethod
    def from_google_genai(
        cls,
        model: str,
        contents: Sequence[genai_types.Content],
        /,
        *,
        config: Optional[
            Union[genai_types.GenerateContentConfig, genai_types.GenerateContentConfigDict]
        ] = None,
        template_format: Literal["F_STRING", "MUSTACHE", "NONE"] = "MUSTACHE",
        description: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        model_provider: Literal["GOOGLE"] = "GOOGLE",
    ) -> Self:
        """
        Creates a prompt version from Google GenAI ``generate_content`` parameters.

        Args:
            model: The Google model name.
            contents: The content sequence passed to ``generate_content``.
            config: Optional Google GenAI generation configuration.
            template_format: The format of the template to use. Defaults to ``"MUSTACHE"``.
            description: An optional prompt description.
            metadata: Optional metadata for the prompt version.
            model_provider: The model provider. Defaults to ``"GOOGLE"``.

        Returns:
            PromptVersion: The prompt version.
        """
        return cls._loads(
            create_prompt_version_from_google_genai(
                model,
                contents,
                config=config,
                description=description,
                metadata=metadata,
                template_format=template_format,
                model_provider=model_provider,
            )
        )


@dataclass(frozen=True)
class _FormattedPrompt(ABC, abc.Mapping[str, Any]):
    messages: Sequence[Any]
    kwargs: Mapping[str, Any]

    def __len__(self) -> int:
        return 1 + len(self.kwargs)

    def __iter__(self) -> abc.Iterator[str]:
        yield "messages"
        yield from self.kwargs

    def __getitem__(self, key: str) -> Any:
        if key == "messages":
            return self.messages
        return self.kwargs[key]


@dataclass(frozen=True)
class OpenAIPrompt(_FormattedPrompt):
    """
    Represents a formatted prompt for OpenAI chat completion models.

    Attributes:
        messages (Sequence[ChatCompletionMessageParam]): A sequence of chat completion message
            parameters.
        kwargs (OpenAIChatCompletionModelKwargs): Keyword arguments specific to OpenAI chat
            completion model invocation.
    """

    messages: Sequence[ChatCompletionMessageParam]
    kwargs: OpenAIChatCompletionModelKwargs


@dataclass(frozen=True)
class AnthropicPrompt(_FormattedPrompt):
    """
    Represents a formatted prompt for Anthropic message models.

    Attributes:
        messages (Sequence[MessageParam]): A sequence of message parameters.
        kwargs (AnthropicMessageModelKwargs): Keyword arguments specific to Anthropic message model
            invocation.
    """

    messages: Sequence[MessageParam]
    kwargs: AnthropicMessageModelKwargs


@dataclass(frozen=True)
class GoogleGenAIPrompt(_FormattedPrompt):
    """
    Represents a formatted prompt for the Google GenAI SDK (google-genai).

    Attributes:
        messages (Sequence[genai_types.Content]): A sequence of content messages
            to pass as ``contents`` to ``client.models.generate_content``.
        kwargs (GoogleGenAIModelKwargs): Keyword arguments (``model`` and ``config``)
            for ``client.models.generate_content``.
    """

    messages: Sequence[genai_types.Content]
    kwargs: GoogleGenAIModelKwargs


SDK: TypeAlias = Literal[
    "anthropic",  # https://pypi.org/project/anthropic/
    "google_genai",  # https://pypi.org/project/google-genai/
    "openai",  # https://pypi.org/project/openai/
    "boto3",  # https://boto3.amazonaws.com/v1/documentation/api/latest/index.html
]


def _to_sdk(
    model_provider: Literal[
        "OPENAI",
        "AZURE_OPENAI",
        "ANTHROPIC",
        "GOOGLE",
        "DEEPSEEK",
        "XAI",
        "OLLAMA",
        "AWS",
        "CEREBRAS",
        "FIREWORKS",
        "GROQ",
        "MOONSHOT",
        "MINIMAX",
        "PERPLEXITY",
        "TOGETHER",
        "ZAI",
        "META",
        "OPENROUTER",
        "TYPESAFE",
    ],
) -> SDK:
    if model_provider == "OPENAI":
        return "openai"
    if model_provider == "AZURE_OPENAI":
        return "openai"
    if model_provider == "ANTHROPIC":
        return "anthropic"
    if model_provider == "GOOGLE":
        return "google_genai"
    if model_provider == "DEEPSEEK":
        return "openai"
    if model_provider == "XAI":
        return "openai"
    if model_provider == "OLLAMA":
        return "openai"
    if model_provider == "AWS":
        return "boto3"
    if model_provider == "CEREBRAS":
        return "openai"
    if model_provider == "FIREWORKS":
        return "openai"
    if model_provider == "GROQ":
        return "openai"
    if model_provider == "MOONSHOT":
        return "openai"
    if model_provider == "MINIMAX":
        return "openai"
    if model_provider == "PERPLEXITY":
        return "openai"
    if model_provider == "TOGETHER":
        return "openai"
    if model_provider == "ZAI":
        return "openai"
    if model_provider == "META":
        return "openai"
    if model_provider == "OPENROUTER":
        return "openai"
    if model_provider == "TYPESAFE":
        # Decision models answer typed questions; there is no chat SDK to format for.
        raise ValueError("TYPESAFE offers decision models only and has no prompt SDK")
    assert_never(model_provider)
