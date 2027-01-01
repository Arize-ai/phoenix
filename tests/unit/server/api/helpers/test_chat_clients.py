import json
from collections.abc import AsyncIterator
from contextlib import aclosing, asynccontextmanager
from types import SimpleNamespace
from typing import Any, Optional
from unittest.mock import patch

import pytest
from openai import AsyncOpenAI, AuthenticationError
from openinference.semconv.trace import (
    MessageAttributes,
    OpenInferenceMimeTypeValues,
    OpenInferenceSpanKindValues,
    SpanAttributes,
    ToolAttributes,
    ToolCallAttributes,
)
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import INVALID_SPAN, StatusCode, Tracer
from pydantic import SecretStr

from phoenix.db import models
from phoenix.db.types.db_helper_types import UNDEFINED
from phoenix.db.types.experiment_config import (
    AnthropicConnectionConfig,
    AzureOpenAIConnectionConfig,
    GoogleGenAIConnectionConfig,
    OpenAIConnectionConfig,
)
from phoenix.db.types.model_provider import (
    AuthenticationMethodApiKey,
    AzureOpenAICustomProviderConfig,
    LLMClientFactory,
    ModelProvider,
    OpenAICustomProviderConfig,
)
from phoenix.db.types.prompts import (
    PromptAnthropicInvocationParameters,
    PromptAnthropicInvocationParametersContent,
    PromptAwsInvocationParameters,
    PromptAwsInvocationParametersContent,
    PromptOpenAIInvocationParameters,
    PromptOpenAIInvocationParametersContent,
    PromptToolChoiceNone,
    PromptToolChoiceOneOrMore,
    PromptToolChoiceSpecificFunctionTool,
    PromptToolChoiceZeroOrMore,
    PromptToolFunction,
    PromptToolFunctionDefinition,
    PromptToolRaw,
    PromptTools,
)
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.api.helpers import chat_clients
from phoenix.server.api.helpers.builtin_providers import (
    PLACEHOLDER_API_KEY,
    credential_env_vars,
    resolve_provider_api_key,
)
from phoenix.server.api.helpers.chat_clients import (
    CHAT_ENDPOINTS,
    OPENAI_CHAT_COMPLETIONS_MODELS,
    OPENAI_REASONING_MODELS,
    AnthropicClient,
    AzureOpenAIChatCompletionsClient,
    AzureOpenAIResponsesClient,
    BedrockClient,
    GoogleClient,
    MiniMaxClient,
    OpenAIChatCompletionsClient,
    OpenAICompatibleClient,
    OpenAIResponsesClient,
    _builtin_chat_config,
    _builtin_sdk_fields_from_connection,
    _get_builtin_provider_client,
    _get_custom_provider_client,
    anthropic_model_supports_forced_tool_choice,
    get_chat_client,
    get_openai_client_class,
)
from phoenix.server.api.helpers.client_registry import (
    CLIENT_REGISTRY,
    PROVIDER_DEFAULT,
)
from phoenix.server.api.helpers.message_helpers import PlaygroundMessage, create_playground_message
from phoenix.server.api.input_types.GenerativeCredentialInput import GenerativeCredentialInput
from phoenix.server.api.input_types.ModelClientOptionsInput import OpenAIApiType
from phoenix.server.api.types.ChatCompletionMessageRole import ChatCompletionMessageRole
from phoenix.server.api.types.ChatCompletionSubscriptionPayload import TextChunk, ToolCallChunk
from phoenix.server.api.types.GenerativeProvider import GenerativeProviderKey
from phoenix.server.evaluators.runtime.llm import _request_tool_call_in_prompt
from phoenix.server.types import DbSessionFactory
from tests.unit.vcr import CustomVCR


def _null_client_factory(provider: str) -> LLMClientFactory[Any]:
    @asynccontextmanager
    async def create_client() -> AsyncIterator[Any]:
        yield None

    return LLMClientFactory(create_client, (provider, "test"))


def _function_tool(strict: bool = UNDEFINED) -> PromptToolFunction:
    return PromptToolFunction(
        type="function",
        function=PromptToolFunctionDefinition(
            name="correctness",
            description="Evaluate correctness",
            parameters={"type": "object", "properties": {"label": {"type": "string"}}},
            strict=strict,
        ),
    )


class TestGoogleStreamingClient:
    @pytest.fixture
    def client(self) -> GoogleClient:
        return object.__new__(GoogleClient)

    def test_rate_limit_error(self, client: GoogleClient) -> None:
        from google.genai.errors import ClientError

        assert client.is_rate_limit_error(ClientError(429, {}))
        assert not client.is_rate_limit_error(ClientError(400, {}))

    def test_transient_error(self, client: GoogleClient) -> None:
        from google.genai.errors import ClientError, ServerError

        assert client.is_transient_error(ServerError(500, {}))
        assert not client.is_transient_error(ClientError(400, {}))
        assert client.is_transient_error(TimeoutError())


class TestOpenAIBaseStreamingClient:
    @pytest.fixture
    def in_memory_span_exporter(self) -> InMemorySpanExporter:
        return InMemorySpanExporter()

    @pytest.fixture
    def tracer(self, in_memory_span_exporter: InMemorySpanExporter) -> Tracer:
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(in_memory_span_exporter))
        return provider.get_tracer(__name__)

    @pytest.fixture
    def openai_client_factory(
        self,
        openai_api_key: str,
    ) -> Any:
        @asynccontextmanager
        async def factory() -> AsyncIterator[Any]:
            yield AsyncOpenAI(max_retries=0)

        return factory

    async def test_text_response_records_expected_attributes(
        self,
        openai_client_factory: Any,
        custom_vcr: CustomVCR,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        client = OpenAICompatibleClient(
            client_factory=openai_client_factory,
            model_name="gpt-4o-mini",
            provider="openai",
        )

        messages: list[PlaygroundMessage] = [
            create_playground_message(
                ChatCompletionMessageRole.USER,
                "Who won the World Cup in 2018? Answer in one word",
            )
        ]

        invocation_parameters = PromptOpenAIInvocationParameters(
            type="openai",
            openai=PromptOpenAIInvocationParametersContent(temperature=0.1),
        )

        with custom_vcr.use_cassette():
            text_chunks = []
            async for chunk in client.chat_completion_create(
                messages=messages,
                tools=None,
                invocation_parameters=invocation_parameters,
                tracer=tracer,
            ):
                if isinstance(chunk, TextChunk):
                    text_chunks.append(chunk.content)

        spans = in_memory_span_exporter.get_finished_spans()
        assert len(spans) == 1
        span: ReadableSpan = spans[0]

        assert span.name == "ChatCompletion"
        assert span.status.is_ok
        assert not span.events

        assert span.attributes is not None
        attributes: dict[str, Any] = dict(span.attributes)

        assert attributes.pop(OPENINFERENCE_SPAN_KIND) == LLM
        assert attributes.pop(LLM_MODEL_NAME) == "gpt-4o-mini-2024-07-18"
        assert attributes.pop(LLM_REQUEST_MODEL_NAME) == "gpt-4o-mini"
        assert attributes.pop(LLM_RESPONSE_MODEL_NAME) == "gpt-4o-mini-2024-07-18"

        invocation_params = attributes.pop(LLM_INVOCATION_PARAMETERS)
        assert isinstance(invocation_params, str)
        assert json.loads(invocation_params) == {
            "temperature": 0.1,
        }

        input_messages_role = attributes.pop(f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}")
        assert input_messages_role == "user"
        input_messages_content = attributes.pop(f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}")
        assert input_messages_content == "Who won the World Cup in 2018? Answer in one word"

        output_messages_role = attributes.pop(f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}")
        assert output_messages_role == "assistant"
        output_messages_content = attributes.pop(f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}")
        response_text = "".join(text_chunks)
        assert output_messages_content == response_text
        assert "france" in response_text.lower()

        token_count_total = attributes.pop(LLM_TOKEN_COUNT_TOTAL)
        assert isinstance(token_count_total, int)
        assert token_count_total > 0

        token_count_prompt = attributes.pop(LLM_TOKEN_COUNT_PROMPT)
        assert isinstance(token_count_prompt, int)
        assert token_count_prompt > 0

        token_count_completion = attributes.pop(LLM_TOKEN_COUNT_COMPLETION)
        assert isinstance(token_count_completion, int)
        assert token_count_completion > 0

        assert token_count_total == token_count_prompt + token_count_completion

        cache_read = attributes.pop(LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ)
        assert cache_read == 0

        reasoning_tokens = attributes.pop(LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING)
        assert reasoning_tokens == 0

        audio_prompt_tokens = attributes.pop("llm.token_count.prompt_details.audio")
        assert audio_prompt_tokens == 0

        audio_completion_tokens = attributes.pop("llm.token_count.completion_details.audio")
        assert audio_completion_tokens == 0

        url_full = attributes.pop("url.full")
        assert url_full == "https://api.openai.com/v1/chat/completions"

        url_path = attributes.pop("url.path")
        assert url_path == "chat/completions"

        llm_provider = attributes.pop(LLM_PROVIDER)
        assert llm_provider == "openai"

        llm_system = attributes.pop(LLM_SYSTEM)
        assert llm_system == "openai"

        assert attributes.pop(INPUT_VALUE)
        assert attributes.pop(INPUT_MIME_TYPE) == JSON
        assert attributes.pop(OUTPUT_VALUE)
        assert attributes.pop(OUTPUT_MIME_TYPE) == TEXT

        assert not attributes

    async def test_stream_keeps_content_and_tool_calls_of_the_chunk_with_finish_reason(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        """Some servers put the last text or tool call fragment in the same chunk as finish_reason."""
        from openai.types.chat import ChatCompletionChunk
        from openai.types.chat.chat_completion_chunk import (
            Choice,
            ChoiceDelta,
            ChoiceDeltaToolCall,
            ChoiceDeltaToolCallFunction,
        )

        def make_chunk(
            *,
            content: str | None = None,
            tool_calls: list[ChoiceDeltaToolCall] | None = None,
            finish_reason: Any = None,
        ) -> ChatCompletionChunk:
            return ChatCompletionChunk(
                id="chatcmpl-test",
                object="chat.completion.chunk",
                created=0,
                model="test-model",
                choices=[
                    Choice(
                        index=0,
                        delta=ChoiceDelta(content=content, tool_calls=tool_calls),
                        finish_reason=finish_reason,
                    )
                ],
            )

        fake_chunks = [
            make_chunk(content="Hello"),
            make_chunk(content=" world", finish_reason="stop"),
        ]
        tool_chunks = [
            make_chunk(
                tool_calls=[
                    ChoiceDeltaToolCall(
                        index=0,
                        id="call_1",
                        function=ChoiceDeltaToolCallFunction(
                            name="get_weather", arguments='{"city"'
                        ),
                    )
                ]
            ),
            make_chunk(
                tool_calls=[
                    ChoiceDeltaToolCall(
                        index=0,
                        function=ChoiceDeltaToolCallFunction(arguments=': "Paris"}'),
                    )
                ],
                finish_reason="tool_calls",
            ),
        ]

        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            yield AsyncOpenAI(api_key="test-key", max_retries=0)

        client = OpenAICompatibleClient(
            client_factory=LLMClientFactory(create_client, ("openai", "test")),
            model_name="test-model",
            provider="openai",
        )

        async def stream_of(
            chunks: list[ChatCompletionChunk],
        ) -> AsyncIterator[ChatCompletionChunk]:
            for chunk in chunks:
                yield chunk

        for chunks in (fake_chunks, tool_chunks):

            async def fake_create_stream(*_: Any, _chunks: Any = chunks, **__: Any) -> Any:
                return stream_of(_chunks)

            monkeypatch.setattr(client, "_openai_chat_completion_create_stream", fake_create_stream)
            received = [
                chunk
                async for chunk in client.chat_completion_create(
                    messages=[create_playground_message(ChatCompletionMessageRole.USER, "Hi")],
                    tools=None,
                    invocation_parameters=PromptOpenAIInvocationParameters(
                        type="openai",
                        openai=PromptOpenAIInvocationParametersContent(),
                    ),
                    tracer=tracer,
                )
            ]
            if chunks is fake_chunks:
                assert "".join(c.content for c in received if isinstance(c, TextChunk)) == (
                    "Hello world"
                )
            else:
                tool_call_chunks = [c for c in received if isinstance(c, ToolCallChunk)]
                assert [
                    (c.id, c.function.name, c.function.arguments) for c in tool_call_chunks
                ] == [
                    ("call_1", "get_weather", '{"city"'),
                    ("call_1", "", ': "Paris"}'),
                ]

        spans = in_memory_span_exporter.get_finished_spans()
        assert len(spans) == 2

    async def test_tool_call_response_records_expected_attributes(
        self,
        openai_client_factory: Any,
        custom_vcr: CustomVCR,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        client = OpenAICompatibleClient(
            client_factory=openai_client_factory,
            model_name="gpt-4o-mini",
            provider="openai",
        )

        get_current_weather_tools = PromptTools(
            type="tools",
            tool_choice=PromptToolChoiceZeroOrMore(type="zero_or_more"),
            tools=[
                PromptToolFunction(
                    type="function",
                    function=PromptToolFunctionDefinition(
                        name="get_current_weather",
                        description="Get the current weather in a given location",
                        parameters={
                            "type": "object",
                            "properties": {
                                "location": {
                                    "type": "string",
                                    "description": "The city name, e.g. San Francisco",
                                },
                            },
                            "required": ["location"],
                        },
                    ),
                )
            ],
        )

        messages: list[PlaygroundMessage] = [
            create_playground_message(
                ChatCompletionMessageRole.USER,
                "How's the weather in San Francisco?",
            )
        ]

        invocation_parameters = PromptOpenAIInvocationParameters(
            type="openai",
            openai=PromptOpenAIInvocationParametersContent(),
        )

        with custom_vcr.use_cassette():
            tool_call_chunks = []
            async for chunk in client.chat_completion_create(
                messages=messages,
                tools=get_current_weather_tools,
                tracer=tracer,
                invocation_parameters=invocation_parameters,
            ):
                tool_call_chunks.append(chunk)

        spans = in_memory_span_exporter.get_finished_spans()
        assert len(spans) == 1
        span: ReadableSpan = spans[0]

        assert span.name == "ChatCompletion"
        assert span.status.is_ok
        assert not span.events

        assert span.attributes is not None
        attributes: dict[str, Any] = dict(span.attributes)

        assert attributes.pop(OPENINFERENCE_SPAN_KIND) == LLM
        assert attributes.pop(LLM_MODEL_NAME) == "gpt-4o-mini-2024-07-18"
        assert attributes.pop(LLM_REQUEST_MODEL_NAME) == "gpt-4o-mini"
        assert attributes.pop(LLM_RESPONSE_MODEL_NAME) == "gpt-4o-mini-2024-07-18"

        invocation_params = attributes.pop(LLM_INVOCATION_PARAMETERS)
        assert isinstance(invocation_params, str)
        assert json.loads(invocation_params) == {
            "tool_choice": "auto",
        }

        input_messages_role = attributes.pop(f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}")
        assert input_messages_role == "user"
        input_messages_content = attributes.pop(f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}")
        assert input_messages_content == "How's the weather in San Francisco?"

        output_messages_role = attributes.pop(f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}")
        assert output_messages_role == "assistant"

        tool_call_id = attributes.pop(
            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_ID}"
        )
        assert isinstance(tool_call_id, str)

        tool_call_function_name = attributes.pop(
            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_NAME}"
        )
        assert tool_call_function_name == "get_current_weather"

        tool_call_function_arguments = attributes.pop(
            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}"
        )
        assert isinstance(tool_call_function_arguments, str)
        arguments = json.loads(tool_call_function_arguments)
        assert arguments == {"location": "San Francisco"}

        token_count_total = attributes.pop(LLM_TOKEN_COUNT_TOTAL)
        assert isinstance(token_count_total, int)
        assert token_count_total > 0

        token_count_prompt = attributes.pop(LLM_TOKEN_COUNT_PROMPT)
        assert isinstance(token_count_prompt, int)
        assert token_count_prompt > 0

        token_count_completion = attributes.pop(LLM_TOKEN_COUNT_COMPLETION)
        assert isinstance(token_count_completion, int)
        assert token_count_completion > 0

        assert token_count_total == token_count_prompt + token_count_completion

        cache_read = attributes.pop(LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ)
        assert cache_read == 0

        reasoning_tokens = attributes.pop(LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING)
        assert reasoning_tokens == 0

        audio_prompt_tokens = attributes.pop("llm.token_count.prompt_details.audio")
        assert audio_prompt_tokens == 0

        audio_completion_tokens = attributes.pop("llm.token_count.completion_details.audio")
        assert audio_completion_tokens == 0

        url_full = attributes.pop("url.full")
        assert url_full == "https://api.openai.com/v1/chat/completions"

        url_path = attributes.pop("url.path")
        assert url_path == "chat/completions"

        llm_provider = attributes.pop(LLM_PROVIDER)
        assert llm_provider == "openai"

        llm_system = attributes.pop(LLM_SYSTEM)
        assert llm_system == "openai"

        assert isinstance(
            llm_tool_schema := attributes.pop(f"{LLM_TOOLS}.0.{TOOL_JSON_SCHEMA}"), str
        )
        assert json.loads(llm_tool_schema) == {
            "type": "function",
            "function": {
                "name": "get_current_weather",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {
                            "type": "string",
                            "description": "The city name, e.g. San Francisco",
                        }
                    },
                    "required": ["location"],
                },
                "strict": None,
                "description": "Get the current weather in a given location",
            },
        }

        assert attributes.pop(INPUT_VALUE)
        assert attributes.pop(INPUT_MIME_TYPE) == JSON
        assert attributes.pop(OUTPUT_VALUE)
        assert attributes.pop(OUTPUT_MIME_TYPE) == JSON

        assert not attributes

    async def test_authentication_error_records_error_status_on_span(
        self,
        openai_client_factory: Any,
        custom_vcr: CustomVCR,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        client = OpenAICompatibleClient(
            client_factory=openai_client_factory,
            model_name="gpt-4o-mini",
            provider="openai",
        )

        messages: list[PlaygroundMessage] = [
            create_playground_message(
                ChatCompletionMessageRole.USER,
                "Say hello",
            )
        ]

        invocation_parameters = PromptOpenAIInvocationParameters(
            type="openai",
            openai=PromptOpenAIInvocationParametersContent(temperature=0.1),
        )

        with custom_vcr.use_cassette():
            with pytest.raises(AuthenticationError) as exc_info:
                async for _ in client.chat_completion_create(
                    messages=messages,
                    tools=None,
                    tracer=tracer,
                    invocation_parameters=invocation_parameters,
                ):
                    pass

        assert exc_info.value.status_code == 401

        spans = in_memory_span_exporter.get_finished_spans()
        assert len(spans) == 1
        span = spans[0]

        assert span.name == "ChatCompletion"
        assert span.status.status_code is StatusCode.ERROR
        status_description = span.status.description
        assert status_description is not None
        assert isinstance(status_description, str)
        assert status_description.startswith("Error code: 401")
        assert "Incorrect API key provided" in status_description

        events = span.events
        assert len(events) == 1
        event = events[0]
        assert event.name == "exception"
        assert event.attributes is not None
        event_attrs: dict[str, Any] = dict(event.attributes)
        assert event_attrs.pop("exception.type") == "openai.AuthenticationError"
        exception_message = event_attrs.pop("exception.message")
        assert isinstance(exception_message, str)
        assert exception_message.startswith("Error code: 401")
        assert event_attrs.pop("exception.escaped") == "False"
        exception_stacktrace = event_attrs.pop("exception.stacktrace")
        assert isinstance(exception_stacktrace, str)
        assert "AuthenticationError" in exception_stacktrace
        assert not event_attrs

        assert span.attributes is not None
        attributes: dict[str, Any] = dict(span.attributes)

        assert attributes.pop(OPENINFERENCE_SPAN_KIND) == LLM
        assert attributes.pop(LLM_MODEL_NAME) == "gpt-4o-mini"

        invocation_params = attributes.pop(LLM_INVOCATION_PARAMETERS)
        assert isinstance(invocation_params, str)
        assert json.loads(invocation_params) == {
            "temperature": 0.1,
        }

        assert attributes.pop(f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}") == "user"
        assert attributes.pop(f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}") == "Say hello"

        assert attributes.pop(LLM_PROVIDER) == "openai"
        assert attributes.pop(LLM_SYSTEM) == "openai"

        url_full = attributes.pop("url.full")
        assert url_full == "https://api.openai.com/v1/chat/completions"

        url_path = attributes.pop("url.path")
        assert url_path == "chat/completions"

        input_value = attributes.pop(INPUT_VALUE)
        assert isinstance(input_value, str)
        input_data = json.loads(input_value)
        assert input_data == {
            "messages": [{"role": "user", "content": "Say hello"}],
            "model": "gpt-4o-mini",
            "temperature": 0.1,
        }
        assert attributes.pop(INPUT_MIME_TYPE) == JSON

        assert not attributes


class TestAnthropicStreamingClient:
    def test_specific_tool_choice_includes_tool_definitions(self) -> None:
        client: Any = AnthropicClient(
            client_factory=_null_client_factory("anthropic"),
            model_name="claude-3-5-sonnet-latest",
            provider="anthropic",
        )
        tools = PromptTools(
            type="tools",
            tool_choice=PromptToolChoiceSpecificFunctionTool(
                type="specific_function",
                function_name="correctness",
            ),
            tools=[
                PromptToolFunction(
                    type="function",
                    function=PromptToolFunctionDefinition(
                        name="correctness",
                        description="Evaluate correctness",
                        parameters={
                            "type": "object",
                            "properties": {
                                "label": {"type": "string"},
                                "explanation": {"type": "string"},
                            },
                            "required": ["label", "explanation"],
                        },
                    ),
                )
            ],
        )

        params, _, extra_headers = client._anthropic_message_params(
            messages=[
                create_playground_message(
                    ChatCompletionMessageRole.USER,
                    "Evaluate this answer.",
                )
            ],
            tools=tools,
            response_format=None,
            invocation_parameters=PromptAnthropicInvocationParameters(
                type="anthropic",
                anthropic=PromptAnthropicInvocationParametersContent(
                    max_tokens=1024,
                ),
            ),
        )

        assert params["tool_choice"] == {"type": "tool", "name": "correctness"}
        assert params["tools"] == [
            {
                "name": "correctness",
                "description": "Evaluate correctness",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "label": {"type": "string"},
                        "explanation": {"type": "string"},
                    },
                    "required": ["label", "explanation"],
                },
            }
        ]
        assert extra_headers is None

    def _anthropic_client(self) -> Any:
        return AnthropicClient(
            client_factory=_null_client_factory("anthropic"),
            model_name="claude-3-5-sonnet-latest",
            provider="anthropic",
        )

    def _anthropic_params(self, tools: PromptTools) -> dict[str, Any]:
        params, _, _ = self._anthropic_client()._anthropic_message_params(
            messages=[
                create_playground_message(ChatCompletionMessageRole.USER, "Evaluate this answer.")
            ],
            tools=tools,
            response_format=None,
            invocation_parameters=PromptAnthropicInvocationParameters(
                type="anthropic",
                anthropic=PromptAnthropicInvocationParametersContent(max_tokens=1024),
            ),
        )
        return dict(params)

    def test_specific_tool_choice_survives_disable_parallel_tool_calls(self) -> None:
        """Disabling parallel tool use must not downgrade a specific tool choice to `auto`."""
        params = self._anthropic_params(
            PromptTools(
                type="tools",
                tool_choice=PromptToolChoiceSpecificFunctionTool(
                    type="specific_function", function_name="correctness"
                ),
                disable_parallel_tool_calls=True,
                tools=[_function_tool()],
            )
        )
        assert params["tool_choice"] == {
            "type": "tool",
            "name": "correctness",
            "disable_parallel_tool_use": True,
        }

    def test_null_function_in_tool_call_yields_empty_name_and_input(self) -> None:
        """A tool call whose function is an explicit null must not crash message building.

        Playground tool calls are accumulated from provider streams, where a chunk can
        carry `"function": null`. `_playground_tool_call_to_oi_tool_call` already guards
        this with `if (function := tool_call.get("function")) is not None`; the Anthropic
        message builder must not raise AttributeError on the same input.
        """
        client = self._anthropic_client()
        content = client._anthropic_message_content(
            "Evaluating.",
            [{"id": "tc1", "function": None}],
        )
        assert content == [
            {"type": "text", "text": "Evaluating."},
            {"type": "tool_use", "id": "tc1", "name": "", "input": {}},
        ]

    def test_one_or_more_tool_choice_survives_disable_parallel_tool_calls(self) -> None:
        """Disabling parallel tool use must not downgrade a required tool choice to `auto`."""
        params = self._anthropic_params(
            PromptTools(
                type="tools",
                tool_choice=PromptToolChoiceOneOrMore(type="one_or_more"),
                disable_parallel_tool_calls=True,
                tools=[_function_tool()],
            )
        )
        assert params["tool_choice"] == {"type": "any", "disable_parallel_tool_use": True}

    def test_one_or_more_tool_choice_is_sent_to_models_that_reject_it(self) -> None:
        """The client sends the tool choice it's given; only evaluators downgrade it (#17480)."""
        client: Any = AnthropicClient(
            client_factory=_null_client_factory("anthropic"),
            model_name="claude-opus-5-5",
            provider="anthropic",
        )
        params, _, _ = client._anthropic_message_params(
            messages=[
                create_playground_message(ChatCompletionMessageRole.USER, "Evaluate this answer.")
            ],
            tools=PromptTools(
                type="tools",
                tool_choice=PromptToolChoiceOneOrMore(type="one_or_more"),
                tools=[_function_tool()],
            ),
            response_format=None,
            invocation_parameters=PromptAnthropicInvocationParameters(
                type="anthropic",
                anthropic=PromptAnthropicInvocationParametersContent(max_tokens=1024),
            ),
        )
        assert params["tool_choice"] == {"type": "any"}

    def test_tool_choice_none_survives_disable_parallel_tool_calls(self) -> None:
        """`none` means "do not call tools" and must not be turned into `auto`."""
        params = self._anthropic_params(
            PromptTools(
                type="tools",
                tool_choice=PromptToolChoiceNone(type="none"),
                disable_parallel_tool_calls=True,
                tools=[_function_tool()],
            )
        )
        assert params["tool_choice"] == {"type": "none"}

    def test_disable_parallel_tool_calls_without_explicit_choice_falls_back_to_auto(self) -> None:
        """With no explicit choice, the flag still yields `auto` + `disable_parallel_tool_use`."""
        params = self._anthropic_params(
            PromptTools(
                type="tools",
                disable_parallel_tool_calls=True,
                tools=[_function_tool()],
            )
        )
        assert params["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True}

    def test_function_tool_strict_is_forwarded(self) -> None:
        """The stored prompt tool's `strict` setting must reach the Anthropic request."""
        params = self._anthropic_params(
            PromptTools(type="tools", tools=[_function_tool(strict=True)])
        )
        assert params["tools"][0]["strict"] is True

    def test_function_tool_strict_false_is_forwarded(self) -> None:
        """An explicit `strict=False` must be sent, not treated as unset."""
        params = self._anthropic_params(
            PromptTools(type="tools", tools=[_function_tool(strict=False)])
        )
        assert params["tools"][0]["strict"] is False

    def test_function_tool_omits_strict_when_unset(self) -> None:
        """`strict` is optional; an unset value must not be sent."""
        params = self._anthropic_params(PromptTools(type="tools", tools=[_function_tool()]))
        assert "strict" not in params["tools"][0]

    def test_raw_computer_tools_add_anthropic_beta_header(self) -> None:
        client: Any = AnthropicClient(
            client_factory=_null_client_factory("anthropic"),
            model_name="claude-3-5-sonnet-latest",
            provider="anthropic",
        )
        tools = PromptTools(
            type="tools",
            tools=[
                PromptToolRaw(
                    type="raw",
                    raw={
                        "type": "computer_20250124",
                        "name": "computer",
                        "display_width_px": 1280,
                        "display_height_px": 800,
                    },
                ),
                PromptToolRaw(
                    type="raw",
                    raw={
                        "type": "computer_20251124",
                        "name": "computer",
                        "display_width_px": 1280,
                        "display_height_px": 800,
                    },
                ),
            ],
        )

        params, _, extra_headers = client._anthropic_message_params(
            messages=[
                create_playground_message(
                    ChatCompletionMessageRole.USER,
                    "Open the browser.",
                )
            ],
            tools=tools,
            response_format=None,
            invocation_parameters=PromptAnthropicInvocationParameters(
                type="anthropic",
                anthropic=PromptAnthropicInvocationParametersContent(
                    max_tokens=1024,
                ),
            ),
        )

        assert params["tools"] == [tool.raw for tool in tools.tools if tool.type == "raw"]
        assert extra_headers == {
            "anthropic-beta": "computer-use-2025-01-24,computer-use-2025-11-24"
        }

    async def test_stream_uses_the_final_snapshot_usage(self) -> None:
        """message_delta can raise the input and cache counts (e.g. after server tools run).

        The SDK folds those into the snapshot on `message_stop`, so the span has to take
        the prompt, cache read, cache write and completion counts from there.
        """

        def usage(**counts: Any) -> SimpleNamespace:
            fields = dict(
                input_tokens=None,
                output_tokens=None,
                cache_creation_input_tokens=None,
                cache_read_input_tokens=None,
            )
            return SimpleNamespace(**{**fields, **counts})

        message_start = SimpleNamespace(
            type="message_start",
            message=SimpleNamespace(usage=usage(input_tokens=120, output_tokens=1)),
        )
        message_stop = SimpleNamespace(
            type="message_stop",
            message=SimpleNamespace(
                usage=usage(
                    input_tokens=5120,
                    output_tokens=300,
                    cache_read_input_tokens=64,
                    cache_creation_input_tokens=32,
                ),
                model_dump_json=lambda **_: "{}",
            ),
        )

        class _Stream:
            async def __aiter__(self) -> Any:
                for event in (message_start, message_stop):
                    yield event

        class _StreamManager:
            async def __aenter__(self) -> _Stream:
                return _Stream()

            async def __aexit__(self, *_: Any) -> bool:
                return False

        class _Span:
            def __init__(self) -> None:
                self.attributes: dict[str, Any] = {}

            def set_attribute(self, key: str, value: Any) -> None:
                self.attributes[key] = value

            def set_attributes(self, attributes: dict[str, Any]) -> None:
                self.attributes.update(attributes)

        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            yield SimpleNamespace(_client=None, base_url="https://api.anthropic.com")

        client: Any = AnthropicClient(
            client_factory=LLMClientFactory(create_client, ("anthropic", "test")),
            model_name="claude-sonnet-5-5",
            provider="anthropic",
        )
        client._get_anthropic_message_stream_manager = lambda **_: _StreamManager()
        span = _Span()

        with patch.object(chat_clients, "_HttpxClient", lambda *_, **__: None):
            async for _ in client._chat_completion_create(
                messages=[], tools=None, response_format=None, span=span
            ):
                pass

        assert span.attributes[LLM_TOKEN_COUNT_PROMPT] == 5120 + 64 + 32
        assert span.attributes[LLM_TOKEN_COUNT_COMPLETION] == 300
        assert span.attributes[LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ] == 64
        assert span.attributes[LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_WRITE] == 32


# mime types
JSON = OpenInferenceMimeTypeValues.JSON.value
TEXT = OpenInferenceMimeTypeValues.TEXT.value
LLM = OpenInferenceSpanKindValues.LLM.value

# span attributes
OPENINFERENCE_SPAN_KIND = SpanAttributes.OPENINFERENCE_SPAN_KIND
INPUT_MIME_TYPE = SpanAttributes.INPUT_MIME_TYPE
INPUT_VALUE = SpanAttributes.INPUT_VALUE
OUTPUT_MIME_TYPE = SpanAttributes.OUTPUT_MIME_TYPE
OUTPUT_VALUE = SpanAttributes.OUTPUT_VALUE
LLM_INPUT_MESSAGES = SpanAttributes.LLM_INPUT_MESSAGES
LLM_OUTPUT_MESSAGES = SpanAttributes.LLM_OUTPUT_MESSAGES
LLM_MODEL_NAME = SpanAttributes.LLM_MODEL_NAME
LLM_REQUEST_MODEL_NAME = SpanAttributes.LLM_REQUEST_MODEL_NAME
LLM_RESPONSE_MODEL_NAME = SpanAttributes.LLM_RESPONSE_MODEL_NAME
LLM_INVOCATION_PARAMETERS = SpanAttributes.LLM_INVOCATION_PARAMETERS
LLM_TOKEN_COUNT_TOTAL = SpanAttributes.LLM_TOKEN_COUNT_TOTAL
LLM_TOKEN_COUNT_PROMPT = SpanAttributes.LLM_TOKEN_COUNT_PROMPT
LLM_TOKEN_COUNT_COMPLETION = SpanAttributes.LLM_TOKEN_COUNT_COMPLETION
LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ = SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ
LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_WRITE = (
    SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_WRITE
)
LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING = (
    SpanAttributes.LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING
)
LLM_PROVIDER = SpanAttributes.LLM_PROVIDER
LLM_SYSTEM = SpanAttributes.LLM_SYSTEM
LLM_TOOLS = SpanAttributes.LLM_TOOLS

# message attributes
MESSAGE_CONTENT = MessageAttributes.MESSAGE_CONTENT
MESSAGE_ROLE = MessageAttributes.MESSAGE_ROLE
MESSAGE_TOOL_CALLS = MessageAttributes.MESSAGE_TOOL_CALLS

# tool call attributes
TOOL_CALL_ID = ToolCallAttributes.TOOL_CALL_ID
TOOL_CALL_FUNCTION_NAME = ToolCallAttributes.TOOL_CALL_FUNCTION_NAME
TOOL_CALL_FUNCTION_ARGUMENTS_JSON = ToolCallAttributes.TOOL_CALL_FUNCTION_ARGUMENTS_JSON

# tool attributes
TOOL_JSON_SCHEMA = ToolAttributes.TOOL_JSON_SCHEMA


class TestBedrockClient:
    def _converse_request(self, tools: PromptTools) -> dict[str, Any]:
        client: Any = BedrockClient(
            client_factory=_null_client_factory("aws"),
            model_name="anthropic.claude-3-5-sonnet-20240620-v1:0",
            provider="aws",
        )
        request = client._converse_build_request(
            messages=[
                create_playground_message(ChatCompletionMessageRole.USER, "Evaluate this answer.")
            ],
            tools=tools,
            response_format=None,
            invocation_parameters=PromptAwsInvocationParameters(
                type="aws",
                aws=PromptAwsInvocationParametersContent(max_tokens=1024),
            ),
            span=INVALID_SPAN,
        )
        return dict(request)

    def test_one_or_more_tool_choice_maps_to_any(self) -> None:
        """A required tool choice must reach Converse as `toolChoice: {any: {}}`."""
        request = self._converse_request(
            PromptTools(
                type="tools",
                tool_choice=PromptToolChoiceOneOrMore(type="one_or_more"),
                tools=[_function_tool()],
            )
        )
        assert request["toolConfig"]["toolChoice"] == {"any": {}}

    def test_evaluator_tools_without_forced_tool_choice_map_to_auto(self) -> None:
        """An evaluator on a model that rejects `any` reaches Converse as `auto` (#17480)."""
        client: Any = BedrockClient(
            client_factory=_null_client_factory("aws"),
            model_name="us.anthropic.claude-opus-5-5-v1:0",
            provider="aws",
        )
        assert client.supports_forced_tool_choice is False
        tools, messages = _request_tool_call_in_prompt(
            PromptTools(
                type="tools",
                tool_choice=PromptToolChoiceOneOrMore(type="one_or_more"),
                tools=[_function_tool()],
            ),
            [create_playground_message(ChatCompletionMessageRole.USER, "Evaluate this answer.")],
        )
        request = client._converse_build_request(
            messages=messages,
            tools=tools,
            response_format=None,
            invocation_parameters=PromptAwsInvocationParameters(
                type="aws",
                aws=PromptAwsInvocationParametersContent(max_tokens=1024),
            ),
            span=INVALID_SPAN,
        )
        assert request["toolConfig"]["toolChoice"] == {"auto": {}}
        assert request["system"] == [{"text": "Respond by calling the `correctness` tool."}]

    def test_tool_choice_none_withholds_tool_config(self) -> None:
        """Converse has no `none` tool choice; the tools must be withheld entirely."""
        request = self._converse_request(
            PromptTools(
                type="tools",
                tool_choice=PromptToolChoiceNone(type="none"),
                tools=[_function_tool()],
            )
        )
        assert "toolConfig" not in request

    def test_function_tool_strict_is_forwarded(self) -> None:
        """The stored prompt tool's `strict` setting must reach the Bedrock toolSpec."""
        request = self._converse_request(
            PromptTools(type="tools", tools=[_function_tool(strict=True)])
        )
        tool_spec = request["toolConfig"]["tools"][0]["toolSpec"]
        assert tool_spec["strict"] is True

    def test_function_tool_strict_false_is_forwarded(self) -> None:
        """An explicit `strict=False` must be sent, not treated as unset."""
        request = self._converse_request(
            PromptTools(type="tools", tools=[_function_tool(strict=False)])
        )
        tool_spec = request["toolConfig"]["tools"][0]["toolSpec"]
        assert tool_spec["strict"] is False

    def test_function_tool_omits_strict_when_unset(self) -> None:
        """`strict` is optional; an unset value must not be sent."""
        request = self._converse_request(PromptTools(type="tools", tools=[_function_tool()]))
        tool_spec = request["toolConfig"]["tools"][0]["toolSpec"]
        assert "strict" not in tool_spec

    def test_ai_tool_calls_are_sent_as_tool_use_blocks(self) -> None:
        """Replayed AI tool calls must reach Converse as `toolUse` content blocks."""
        client: Any = BedrockClient(
            client_factory=_null_client_factory("aws"),
            model_name="anthropic.claude-3-5-sonnet-20240620-v1:0",
            provider="aws",
        )
        messages = client._build_converse_messages(
            [
                create_playground_message(
                    ChatCompletionMessageRole.AI,
                    "",
                    tool_calls=[
                        {
                            "id": "call_1",
                            "function": {"name": "get_weather", "arguments": {"city": "Paris"}},
                        }
                    ],
                ),
            ]
        )
        assert messages == [
            {
                "role": "assistant",
                "content": [
                    {
                        "toolUse": {
                            "toolUseId": "call_1",
                            "name": "get_weather",
                            "input": {"city": "Paris"},
                        }
                    }
                ],
            }
        ]

    @staticmethod
    def _parallel_tool_call_history() -> list[PlaygroundMessage]:
        return [
            create_playground_message(ChatCompletionMessageRole.USER, "Weather in Paris and Rome?"),
            create_playground_message(
                ChatCompletionMessageRole.AI,
                "",
                tool_calls=[
                    {
                        "id": "call_1",
                        "function": {"name": "get_weather", "arguments": {"city": "Paris"}},
                    },
                    {
                        "id": "call_2",
                        "function": {"name": "get_weather", "arguments": {"city": "Rome"}},
                    },
                ],
            ),
            create_playground_message(
                ChatCompletionMessageRole.TOOL, '{"temp_c": 21}', tool_call_id="call_1"
            ),
            create_playground_message(
                ChatCompletionMessageRole.TOOL, '{"temp_c": 25}', tool_call_id="call_2"
            ),
        ]

    def _request_for(
        self, messages: list[PlaygroundMessage], tools: Optional[PromptTools]
    ) -> dict[str, Any]:
        client: Any = BedrockClient(
            client_factory=_null_client_factory("aws"),
            model_name="anthropic.claude-3-5-sonnet-20240620-v1:0",
            provider="aws",
        )
        return dict(
            client._converse_build_request(
                messages=messages,
                tools=tools,
                response_format=None,
                invocation_parameters=None,
                span=INVALID_SPAN,
            )
        )

    def test_parallel_tool_results_are_sent_in_one_user_turn(self) -> None:
        """Converse needs every toolResult for an assistant turn in the next user turn."""
        request = self._request_for(
            self._parallel_tool_call_history(),
            PromptTools(type="tools", tools=[_function_tool()]),
        )
        assert [message["role"] for message in request["messages"]] == [
            "user",
            "assistant",
            "user",
        ]
        assert request["messages"][2]["content"] == [
            {"toolResult": {"toolUseId": "call_1", "content": [{"text": '{"temp_c": 21}'}]}},
            {"toolResult": {"toolUseId": "call_2", "content": [{"text": '{"temp_c": 25}'}]}},
        ]

    def test_consecutive_same_role_messages_are_merged(self) -> None:
        """Converse requires alternating roles, so adjacent same-role turns become one."""
        request = self._request_for(
            [
                create_playground_message(ChatCompletionMessageRole.USER, "first"),
                create_playground_message(ChatCompletionMessageRole.USER, "second"),
                create_playground_message(ChatCompletionMessageRole.AI, "one"),
                create_playground_message(ChatCompletionMessageRole.AI, "two"),
                create_playground_message(ChatCompletionMessageRole.USER, "third"),
            ],
            None,
        )
        assert request["messages"] == [
            {"role": "user", "content": [{"text": "first"}, {"text": "second"}]},
            {"role": "assistant", "content": [{"text": "one"}, {"text": "two"}]},
            {"role": "user", "content": [{"text": "third"}]},
        ]

    @pytest.mark.parametrize(
        "tools",
        [
            pytest.param(None, id="no-tools"),
            pytest.param(
                PromptTools(
                    type="tools",
                    tool_choice=PromptToolChoiceNone(type="none"),
                    tools=[_function_tool()],
                ),
                id="tool-choice-none",
            ),
        ],
    )
    def test_tool_history_without_tool_config_is_sent_as_text(
        self, tools: Optional[PromptTools]
    ) -> None:
        """Without a toolConfig, Converse rejects toolUse/toolResult blocks, so the
        replayed calls and results are sent as text and no tools are offered."""
        request = self._request_for(self._parallel_tool_call_history(), tools)
        assert "toolConfig" not in request
        assert request["messages"] == [
            {"role": "user", "content": [{"text": "Weather in Paris and Rome?"}]},
            {
                "role": "assistant",
                "content": [
                    {"text": '[tool call call_1] get_weather({"city": "Paris"})'},
                    {"text": '[tool call call_2] get_weather({"city": "Rome"})'},
                ],
            },
            {
                "role": "user",
                "content": [
                    {"text": '[tool result call_1] {"temp_c": 21}'},
                    {"text": '[tool result call_2] {"temp_c": 25}'},
                ],
            },
        ]


class TestGetOpenAIClientClass:
    """Tests for the get_openai_client_class helper function."""

    # OpenAI provider tests

    def test_openai_chat_completions_returns_streaming_client(self) -> None:
        """Standard models with CHAT_COMPLETIONS should return OpenAIChatCompletionsClient."""
        client_class = get_openai_client_class(
            GenerativeProviderKey.OPENAI,
            "gpt-4o",
            OpenAIApiType.CHAT_COMPLETIONS,
        )
        assert client_class is OpenAIChatCompletionsClient

    def test_openai_chat_completions_custom_model_returns_streaming_client(self) -> None:
        """Custom/unknown models with CHAT_COMPLETIONS should return OpenAIChatCompletionsClient."""
        client_class = get_openai_client_class(
            GenerativeProviderKey.OPENAI,
            "my-custom-fine-tuned-model",
            OpenAIApiType.CHAT_COMPLETIONS,
        )
        assert client_class is OpenAIChatCompletionsClient

    def test_openai_chat_completions_reasoning_model_returns_streaming_client(self) -> None:
        """Reasoning models need no Chat Completions specialization -- they accept
        `system` and every other parameter the base client sends."""
        for model_name in ["o1", "o3", "o3-mini", "gpt-5.6-luna"]:
            client_class = get_openai_client_class(
                GenerativeProviderKey.OPENAI,
                model_name,
                OpenAIApiType.CHAT_COMPLETIONS,
            )
            assert client_class is OpenAIChatCompletionsClient, f"Failed for {model_name}"

    def test_openai_responses_returns_responses_client(self) -> None:
        """RESPONSES API type should return OpenAIResponsesClient."""
        client_class = get_openai_client_class(
            GenerativeProviderKey.OPENAI,
            "gpt-4o",
            OpenAIApiType.RESPONSES,
        )
        assert client_class is OpenAIResponsesClient

    def test_openai_responses_custom_model_returns_responses_client(self) -> None:
        """Custom models with RESPONSES should return OpenAIResponsesClient."""
        client_class = get_openai_client_class(
            GenerativeProviderKey.OPENAI,
            "my-custom-model",
            OpenAIApiType.RESPONSES,
        )
        assert client_class is OpenAIResponsesClient

    def test_openai_none_api_type_uses_registry_fallback(self) -> None:
        """When openai_api_type is None, should fall back to registry."""
        # For known models, registry should return the registered client
        client_class = get_openai_client_class(
            GenerativeProviderKey.OPENAI,
            "gpt-4o",
            None,
        )
        assert client_class is OpenAIChatCompletionsClient

        # For unknown models, registry should return PROVIDER_DEFAULT
        client_class = get_openai_client_class(
            GenerativeProviderKey.OPENAI,
            "unknown-model",
            None,
        )
        # PROVIDER_DEFAULT for OpenAI is OpenAIResponsesClient
        assert client_class is OpenAIResponsesClient

    # Azure OpenAI provider tests

    def test_azure_chat_completions_returns_azure_streaming_client(self) -> None:
        """Azure with CHAT_COMPLETIONS should return AzureOpenAIChatCompletionsClient."""
        client_class = get_openai_client_class(
            GenerativeProviderKey.AZURE_OPENAI,
            "gpt-4o",
            OpenAIApiType.CHAT_COMPLETIONS,
        )
        assert client_class is AzureOpenAIChatCompletionsClient

    def test_azure_chat_completions_custom_model_returns_azure_streaming_client(self) -> None:
        """Azure custom models with CHAT_COMPLETIONS should return AzureOpenAIChatCompletionsClient."""
        client_class = get_openai_client_class(
            GenerativeProviderKey.AZURE_OPENAI,
            "my-azure-deployment",
            OpenAIApiType.CHAT_COMPLETIONS,
        )
        assert client_class is AzureOpenAIChatCompletionsClient

    def test_azure_chat_completions_reasoning_model_returns_streaming_client(self) -> None:
        """Azure reasoning models need no Chat Completions specialization either."""
        for model_name in ["o1", "gpt-5.6-luna"]:
            client_class = get_openai_client_class(
                GenerativeProviderKey.AZURE_OPENAI,
                model_name,
                OpenAIApiType.CHAT_COMPLETIONS,
            )
            assert client_class is AzureOpenAIChatCompletionsClient, f"Failed for {model_name}"

    def test_azure_responses_returns_azure_responses_client(self) -> None:
        """Azure with RESPONSES should return AzureOpenAIResponsesClient."""
        client_class = get_openai_client_class(
            GenerativeProviderKey.AZURE_OPENAI,
            "gpt-4o",
            OpenAIApiType.RESPONSES,
        )
        assert client_class is AzureOpenAIResponsesClient

    # Non-OpenAI provider tests

    def test_anthropic_returns_none(self) -> None:
        """Non-OpenAI providers should return None (caller uses registry)."""
        client_class = get_openai_client_class(
            GenerativeProviderKey.ANTHROPIC,
            "claude-3-opus",
            OpenAIApiType.CHAT_COMPLETIONS,
        )
        assert client_class is None

    def test_google_returns_none(self) -> None:
        """Google provider should return None."""
        client_class = get_openai_client_class(
            GenerativeProviderKey.GOOGLE,
            "gemini-pro",
            OpenAIApiType.CHAT_COMPLETIONS,
        )
        assert client_class is None

    def test_aws_returns_none(self) -> None:
        """AWS Bedrock provider should return None."""
        client_class = get_openai_client_class(
            GenerativeProviderKey.AWS,
            "anthropic.claude-v2",
            None,
        )
        assert client_class is None


class TestReasoningModelClientRouting:
    """Reasoning models must reach the Responses API when no API type is configured.

    They reject function tools combined with ``reasoning_effort`` on
    ``/v1/chat/completions``, and LLM evaluators always send a function tool.
    """

    @pytest.mark.parametrize(
        "provider_key,expected_class",
        [
            (GenerativeProviderKey.OPENAI, OpenAIResponsesClient),
            (GenerativeProviderKey.AZURE_OPENAI, AzureOpenAIResponsesClient),
        ],
    )
    def test_reasoning_models_default_to_responses_client(
        self,
        provider_key: GenerativeProviderKey,
        expected_class: type[OpenAICompatibleClient],
    ) -> None:
        for model_name in OPENAI_REASONING_MODELS:
            client_class = get_openai_client_class(provider_key, model_name, None)
            assert client_class is expected_class, f"Failed for {model_name}"

    def test_response_params_keep_tools_and_map_reasoning_effort(self) -> None:
        """Function tools + reasoning_effort + disabled parallel tool calls must all
        survive translation into a Responses API request."""
        client = OpenAIResponsesClient(
            client_factory=LLMClientFactory(
                lambda: AsyncOpenAI(api_key="sk-test"), ("openai", "test")
            ),
            model_name="gpt-5.6-luna",
            provider="openai",
        )

        tools = PromptTools(
            type="tools",
            tools=[
                PromptToolFunction(
                    type="function",
                    function=PromptToolFunctionDefinition(
                        name="record_evaluation",
                        description="Record the evaluation result",
                        parameters={
                            "type": "object",
                            "properties": {"label": {"type": "string"}},
                        },
                    ),
                )
            ],
            tool_choice=PromptToolChoiceSpecificFunctionTool(
                type="specific_function", function_name="record_evaluation"
            ),
            disable_parallel_tool_calls=True,
        )
        invocation_parameters = PromptOpenAIInvocationParameters(
            type="openai",
            openai=PromptOpenAIInvocationParametersContent(reasoning_effort="high"),
        )
        messages: list[PlaygroundMessage] = [
            create_playground_message(ChatCompletionMessageRole.USER, "Evaluate this span.")
        ]

        params, extra_body = client._openai_response_build_params(
            messages=messages,
            tools=tools,
            response_format=None,
            invocation_parameters=invocation_parameters,
            span=INVALID_SPAN,
        )

        assert extra_body is None
        assert params["model"] == "gpt-5.6-luna"
        assert params["parallel_tool_calls"] is False
        tool_params = params.get("tools")
        assert tool_params, "function tools were dropped from the Responses request"
        assert tool_params[0]["name"] == "record_evaluation"
        assert params["tool_choice"] == {"type": "function", "name": "record_evaluation"}
        assert params["reasoning"] == {"effort": "high"}
        assert "reasoning_effort" not in params


class TestDefaultApiTypeRouting:
    """``get_openai_client_class`` decides the client when no API type is configured.

    The client registry carries the model catalog, not routing.
    """

    @pytest.mark.parametrize(
        "model_provider,model_name,expected_class",
        [
            # The exact configuration that produced the 400 in #15299: builtin
            # provider, no connection config, reasoning model, function tool.
            (ModelProvider.OPENAI, "gpt-5.6-luna", OpenAIResponsesClient),
            (ModelProvider.OPENAI, "o3", OpenAIResponsesClient),
            (ModelProvider.OPENAI, "gpt-4o", OpenAIChatCompletionsClient),
            (ModelProvider.OPENAI, "gpt-6-does-not-exist-yet", OpenAIResponsesClient),
        ],
    )
    async def test_builtin_client_without_connection_config(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        model_provider: ModelProvider,
        model_name: str,
        expected_class: type[OpenAICompatibleClient],
    ) -> None:
        """End-to-end through the path evaluators take: connection=None.

        The registry is poisoned for this model so the assertion fails if any part of
        the builtin path starts consulting it again.
        """
        monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")

        class WrongClient(OpenAIChatCompletionsClient):
            pass

        provider_key = GenerativeProviderKey.from_model_provider(model_provider)
        poisoned = dict(CLIENT_REGISTRY._registry["CHAT"][provider_key])
        poisoned[model_name] = WrongClient
        poisoned[PROVIDER_DEFAULT] = WrongClient
        monkeypatch.setitem(CLIENT_REGISTRY._registry["CHAT"], provider_key, poisoned)

        async with db() as session:
            client = await _get_builtin_provider_client(
                model_provider,
                model_name,
                None,
                None,
                session,
                _identity_decrypt,
            )
        assert type(client) is expected_class

    def test_legacy_model_list_is_exactly_the_pre_responses_models(self) -> None:
        """Literal expectation: a name silently added or dropped changes routing."""
        assert set(OPENAI_CHAT_COMPLETIONS_MODELS) == {
            "gpt-4.1",
            "gpt-4.1-mini",
            "gpt-4o",
            "gpt-4o-mini",
        }
        assert not set(OPENAI_CHAT_COMPLETIONS_MODELS) & set(OPENAI_REASONING_MODELS)

    def test_openai_defaults_to_responses_except_legacy_models(self) -> None:
        for model_name in OPENAI_CHAT_COMPLETIONS_MODELS:
            assert (
                get_openai_client_class(GenerativeProviderKey.OPENAI, model_name, None)
                is OpenAIChatCompletionsClient
            ), f"Failed for {model_name}"
        for model_name in [*OPENAI_REASONING_MODELS, "gpt-6-does-not-exist-yet"]:
            assert (
                get_openai_client_class(GenerativeProviderKey.OPENAI, model_name, None)
                is OpenAIResponsesClient
            ), f"Failed for {model_name}"

    def test_azure_defaults_to_chat_completions_except_reasoning_models(self) -> None:
        for model_name in OPENAI_REASONING_MODELS:
            assert (
                get_openai_client_class(GenerativeProviderKey.AZURE_OPENAI, model_name, None)
                is AzureOpenAIResponsesClient
            ), f"Failed for {model_name}"
        for model_name in ["gpt-4o"]:
            assert (
                get_openai_client_class(GenerativeProviderKey.AZURE_OPENAI, model_name, None)
                is AzureOpenAIChatCompletionsClient
            ), f"Failed for {model_name}"

    def test_azure_deployment_alias_is_not_recognized_as_a_reasoning_model(self) -> None:
        """Known limitation, not desired behavior.

        Azure model names are user-chosen deployment names, so a reasoning model
        deployed under an alias is indistinguishable from any other deployment and
        falls to Chat Completions -- where function tools plus reasoning_effort still
        fail. Closing this needs deployment metadata from Azure, not name matching.
        """
        assert (
            get_openai_client_class(GenerativeProviderKey.AZURE_OPENAI, "prod-evaluator", None)
            is AzureOpenAIChatCompletionsClient
        )

    @pytest.mark.parametrize(
        "provider_key,model_name,expected_class",
        [
            (GenerativeProviderKey.OPENAI, "gpt-5.6-luna", OpenAIResponsesClient),
            (GenerativeProviderKey.OPENAI, "gpt-4o", OpenAIChatCompletionsClient),
            (
                GenerativeProviderKey.AZURE_OPENAI,
                "gpt-5.6-luna",
                AzureOpenAIResponsesClient,
            ),
            (GenerativeProviderKey.AZURE_OPENAI, "gpt-4o", AzureOpenAIChatCompletionsClient),
            (GenerativeProviderKey.AZURE_OPENAI, "gpt-6.3-astra", AzureOpenAIResponsesClient),
        ],
    )
    def test_registry_entries_do_not_affect_routing(
        self,
        monkeypatch: pytest.MonkeyPatch,
        provider_key: GenerativeProviderKey,
        model_name: str,
        expected_class: type[OpenAICompatibleClient],
    ) -> None:
        """A wrong catalog entry must not be able to redirect a request."""

        class WrongClient(OpenAIChatCompletionsClient):
            pass

        provider_registry = dict(CLIENT_REGISTRY._registry["CHAT"][provider_key])
        provider_registry[model_name] = WrongClient
        provider_registry[PROVIDER_DEFAULT] = WrongClient
        monkeypatch.setitem(CLIENT_REGISTRY._registry["CHAT"], provider_key, provider_registry)

        assert get_openai_client_class(provider_key, model_name, None) is expected_class


class TestCurrentLineupIsOfferedInThePlayground:
    """The playground's model menu is exactly what the registry lists per provider,
    so a released model missing here is a model users cannot select.
    """

    @pytest.mark.parametrize(
        "provider_key,model_name",
        [
            # GPT-6 tiers: Astra, plus the Sol and Luna tiers released 2026-09-22.
            (GenerativeProviderKey.OPENAI, "gpt-6-astra"),
            (GenerativeProviderKey.OPENAI, "gpt-6-sol"),
            (GenerativeProviderKey.OPENAI, "gpt-6-luna"),
            (GenerativeProviderKey.AZURE_OPENAI, "gpt-6-astra"),
            (GenerativeProviderKey.AZURE_OPENAI, "gpt-6-sol"),
            (GenerativeProviderKey.AZURE_OPENAI, "gpt-6-luna"),
            # GPT-5.6 tiers, including Terra, which has no GPT-6 counterpart.
            (GenerativeProviderKey.OPENAI, "gpt-5.6-sol"),
            (GenerativeProviderKey.OPENAI, "gpt-5.6-terra"),
            (GenerativeProviderKey.OPENAI, "gpt-5.6-luna"),
            # Claude Opus 5.5, released the same day, under its Claude API and Bedrock IDs.
            (GenerativeProviderKey.ANTHROPIC, "claude-opus-5-5"),
            (GenerativeProviderKey.AWS, "anthropic.claude-opus-5-5"),
            (GenerativeProviderKey.ANTHROPIC, "claude-opus-5"),
            (GenerativeProviderKey.AWS, "anthropic.claude-opus-5"),
            (GenerativeProviderKey.OPENAI, "chat-latest"),
            (GenerativeProviderKey.GOOGLE, "gemma-4-31b-it"),
            (GenerativeProviderKey.GOOGLE, "gemma-4-26b-a4b-it"),
            (GenerativeProviderKey.AZURE_OPENAI, "gpt-6.2-astra"),
            (GenerativeProviderKey.AZURE_OPENAI, "gpt-6.2-sol"),
            (GenerativeProviderKey.AZURE_OPENAI, "gpt-6.1-terra"),
            (GenerativeProviderKey.AWS, "openai.gpt-6.3-astra"),
            (GenerativeProviderKey.AWS, "openai.gpt-6.2-astra"),
            (GenerativeProviderKey.AWS, "xai.grok-4.7"),
            (GenerativeProviderKey.AWS, "amazon.nova-2-lite-v1:0"),
            (GenerativeProviderKey.AWS, "moonshotai.kimi-k3.1"),
            (GenerativeProviderKey.AWS, "zai.glm-5.4"),
            (GenerativeProviderKey.DEEPSEEK, "deepseek-flash"),
            (GenerativeProviderKey.DEEPSEEK, "deepseek-v4-pro"),
            (GenerativeProviderKey.XAI, "grok-4.7"),
            (GenerativeProviderKey.FIREWORKS, "accounts/fireworks/models/kimi-k3p1-pro"),
            (GenerativeProviderKey.FIREWORKS, "accounts/fireworks/models/deepseek-v4p1-flash"),
            (GenerativeProviderKey.TOGETHER, "MiniMaxAI/MiniMax-M3.1-Flash"),
            (GenerativeProviderKey.TOGETHER, "meta-models/Muse-Spark-Open-816B-A42B"),
            (GenerativeProviderKey.ZAI, "glm-5.3-flashx"),
            (GenerativeProviderKey.OPENAI, "gpt-6.2-sol"),
            (GenerativeProviderKey.OPENAI, "gpt-6.1-terra"),
            (GenerativeProviderKey.ANTHROPIC, "claude-fable-5-2"),
            (GenerativeProviderKey.GOOGLE, "gemini-4-neon"),
            (GenerativeProviderKey.GOOGLE, "gemini-4-hydrogen"),
            (GenerativeProviderKey.GOOGLE, "gemini-4-carbon"),
            # Claude Opus 5.6 and Sonnet 5.6, released 2026-12-21.
            (GenerativeProviderKey.ANTHROPIC, "claude-opus-5-6"),
            (GenerativeProviderKey.ANTHROPIC, "claude-sonnet-5-6"),
            (GenerativeProviderKey.AWS, "anthropic.claude-opus-5-6"),
            (GenerativeProviderKey.AWS, "anthropic.claude-sonnet-5-6"),
            (GenerativeProviderKey.OPENAI, "gpt-6.3-astra"),
            (GenerativeProviderKey.AZURE_OPENAI, "gpt-6.3-astra"),
            (GenerativeProviderKey.GOOGLE, "gemini-helium"),
            (GenerativeProviderKey.FIREWORKS, "accounts/fireworks/models/minimax-m4"),
            (GenerativeProviderKey.FIREWORKS, "accounts/fireworks/models/minimax-m3p1-flash"),
            (GenerativeProviderKey.FIREWORKS, "accounts/fireworks/models/ultramarine-1-flash"),
            (GenerativeProviderKey.AWS, "openai.gpt-5.5"),
            (GenerativeProviderKey.AWS, "openai.gpt-5.4"),
            (GenerativeProviderKey.FIREWORKS, "accounts/fireworks/models/nemotron-3-ultra-nvfp4"),
            (GenerativeProviderKey.TOGETHER, "deepseek-ai/DeepSeek-V4.1-Flash-1214-fast"),
            (GenerativeProviderKey.TOGETHER, "deepseek-ai/DeepSeek-V4.1-Flash-1214-spot"),
            (GenerativeProviderKey.OPENROUTER, "openai/gpt-5.2"),
            (GenerativeProviderKey.OPENROUTER, "anthropic/claude-sonnet-5.6"),
        ],
    )
    def test_model_is_registered_for_its_provider(
        self,
        provider_key: GenerativeProviderKey,
        model_name: str,
    ) -> None:
        assert model_name in CLIENT_REGISTRY.list_models(provider_key, model_type="CHAT")


class TestChatCompletionsMessageRoles:
    @pytest.mark.parametrize(
        "client_class",
        [OpenAIChatCompletionsClient, AzureOpenAIChatCompletionsClient],
    )
    def test_system_messages_keep_the_system_role(
        self, client_class: type[OpenAICompatibleClient]
    ) -> None:
        """`system` is sent as-is on every model, reasoning included.

        Reasoning models accept `system` and treat it as a `developer` message, so
        rewriting the role gains nothing and costs compatibility with the
        OpenAI-compatible endpoints reachable through a custom base URL.
        """
        message = create_playground_message(ChatCompletionMessageRole.SYSTEM, "be terse")
        param = client_class._to_openai_chat_completion_message_param(None, message)  # type: ignore[arg-type]
        assert param == {"content": "be terse", "role": "system"}


class TestCustomProviderClientSelection:
    """Custom providers select on API type alone, never on the model name.

    The openai SDK config serves any OpenAI-compatible endpoint, so a name matching
    an OpenAI model does not imply OpenAI semantics. Applying the reasoning clients
    here would rewrite ``system`` to ``developer`` against providers that may not
    accept it.
    """

    @pytest.mark.parametrize(
        "openai_api_type,model_name,expected_class",
        [
            ("responses", "gpt-4o", OpenAIResponsesClient),
            ("responses", "gpt-5.6-luna", OpenAIResponsesClient),
            ("chat_completions", "gpt-4o", OpenAIChatCompletionsClient),
            ("chat_completions", "gpt-5.6-luna", OpenAIChatCompletionsClient),
        ],
    )
    async def test_openai_custom_provider_selects_on_api_type_only(
        self,
        openai_api_type: str,
        model_name: str,
        expected_class: type[OpenAICompatibleClient],
    ) -> None:
        import phoenix.db.types.model_provider as mp

        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.OpenAICustomProviderConfig(
                openai_authentication_method=mp.AuthenticationMethodApiKey(api_key="sk-test"),
                openai_api_type=openai_api_type,
            )
        )
        provider_record = models.GenerativeModelCustomProvider(
            name="proxy",
            provider="openai",
            sdk="openai",
            config=config.model_dump_json().encode(),
        )

        client = await _get_custom_provider_client(
            provider_record=provider_record,
            model_name=model_name,
            extra_headers=None,
            decrypt=_identity_decrypt,
        )
        assert type(client) is expected_class


def _identity_decrypt(value: bytes) -> bytes:
    return value


async def test_builtin_google_playground_client_pins_v1beta(
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    async with db() as session:
        client = await _get_builtin_provider_client(
            ModelProvider.GOOGLE,
            "gemini-2.5-flash",
            None,
            None,
            session,
            _identity_decrypt,
        )
    async with client._client_factory() as genai_client:
        assert genai_client._api_client._http_options.api_version == "v1beta"


class TestMiniMaxProvider:
    def test_registry_includes_target_models(self) -> None:
        assert CLIENT_REGISTRY.list_models(GenerativeProviderKey.MINIMAX, model_type="CHAT") == [
            "MiniMax-M3.1-Flash",
            "MiniMax-M4",
            "MiniMax-M4-Highspeed",
            "MiniMax-M3",
        ]

    @pytest.mark.parametrize(
        "model_name",
        ["MiniMax-M3.1-Flash", "MiniMax-M4", "MiniMax-M3", "MiniMax-M2.7", "custom-model"],
    )
    def test_registry_preserves_custom_model_support(self, model_name: str) -> None:
        assert (
            CLIENT_REGISTRY.get_client(GenerativeProviderKey.MINIMAX, model_name, model_type="CHAT")
            is MiniMaxClient
        )

    @pytest.mark.parametrize(
        ("configured_base_url", "expected_base_url"),
        [
            (None, "https://api.minimax.io/v1/"),
            ("https://api.minimaxi.com/v1", "https://api.minimaxi.com/v1/"),
        ],
    )
    @pytest.mark.parametrize("model_name", ["MiniMax-M3.1-Flash", "MiniMax-M4", "MiniMax-M3"])
    async def test_builtin_client_uses_configured_endpoint(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        configured_base_url: str | None,
        expected_base_url: str,
        model_name: str,
    ) -> None:
        monkeypatch.setenv("MINIMAX_API_KEY", "test-key")
        if configured_base_url is None:
            monkeypatch.delenv("MINIMAX_BASE_URL", raising=False)
        else:
            monkeypatch.setenv("MINIMAX_BASE_URL", configured_base_url)
        async with db() as session:
            client = await _get_builtin_provider_client(
                ModelProvider.MINIMAX,
                model_name,
                None,
                None,
                session,
                _identity_decrypt,
            )

        assert isinstance(client, OpenAIChatCompletionsClient)
        assert client.provider == "minimax"
        async with client._client_factory() as sdk_client:
            assert str(sdk_client.base_url) == expected_base_url


class TestResolveProviderApiKey:
    """The custom-base-URL guard in ``resolve_provider_api_key``.

    A stored secret or environment variable must never be sent to a client-supplied
    base URL, since that would leak the credential to the client-controlled host. Only
    a key from the request itself is allowed with a custom base URL.
    """

    async def test_input_credential_with_base_url_is_allowed(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")
        credentials = [
            GenerativeCredentialInput(
                env_var_name="OPENAI_API_KEY", value=SecretStr("sk-from-input")
            )
        ]
        async with db() as session:
            api_key = await resolve_provider_api_key(
                credentials=credentials,
                session=session,
                decrypt=_identity_decrypt,
                env_var_names=("OPENAI_API_KEY",),
                client_base_url="https://attacker.example",
                provider_label="OpenAI",
            )
        assert api_key == "sk-from-input"

    async def test_db_secret_with_base_url_is_rejected(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from phoenix.server.encryption import EncryptionService

        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        encryption = EncryptionService()
        async with db() as session:
            session.add(
                models.Secret(key="OPENAI_API_KEY", value=encryption.encrypt(b"sk-from-secret"))
            )
            await session.commit()
        async with db() as session:
            with pytest.raises(
                BadRequest,
                match="The server's OpenAI key is not sent to a custom Base URL",
            ) as exc_info:
                await resolve_provider_api_key(
                    credentials=None,
                    session=session,
                    decrypt=encryption.decrypt,
                    env_var_names=("OPENAI_API_KEY",),
                    client_base_url="https://my-proxy.example",
                    provider_label="OpenAI",
                )
        assert "sk-from-secret" not in str(exc_info.value)

    async def test_request_key_wins_over_db_secret_with_base_url(
        self, db: DbSessionFactory
    ) -> None:
        from phoenix.server.encryption import EncryptionService

        encryption = EncryptionService()
        async with db() as session:
            session.add(
                models.Secret(key="OPENAI_API_KEY", value=encryption.encrypt(b"sk-from-secret"))
            )
            await session.commit()
        async with db() as session:
            api_key = await resolve_provider_api_key(
                credentials=[
                    GenerativeCredentialInput(
                        env_var_name="OPENAI_API_KEY", value=SecretStr("sk-from-input")
                    )
                ],
                session=session,
                decrypt=encryption.decrypt,
                env_var_names=("OPENAI_API_KEY",),
                client_base_url="https://my-proxy.example",
                provider_label="OpenAI",
            )
        assert api_key == "sk-from-input"

    async def test_db_secret_without_base_url_is_allowed(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from phoenix.server.encryption import EncryptionService

        monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")
        encryption = EncryptionService()
        async with db() as session:
            session.add(
                models.Secret(key="OPENAI_API_KEY", value=encryption.encrypt(b"sk-from-secret"))
            )
            await session.commit()
        async with db() as session:
            api_key = await resolve_provider_api_key(
                credentials=None,
                session=session,
                decrypt=encryption.decrypt,
                env_var_names=("OPENAI_API_KEY",),
                client_base_url=None,
                provider_label="OpenAI",
            )
        assert api_key == "sk-from-secret"

    @pytest.mark.parametrize(
        ("stored_value", "expected"),
        [
            pytest.param(" sk-from-secret \n", "sk-from-secret", id="stored-key"),
            pytest.param(" \t\n", "sk-from-env", id="blank-stored-key"),
        ],
    )
    async def test_blank_input_credentials_fall_through(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        stored_value: str,
        expected: str,
    ) -> None:
        from phoenix.server.encryption import EncryptionService

        monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")
        encryption = EncryptionService()
        async with db() as session:
            session.add(
                models.Secret(key="OPENAI_API_KEY", value=encryption.encrypt(stored_value.encode()))
            )
            await session.commit()
        async with db() as session:
            api_key = await resolve_provider_api_key(
                credentials=[
                    GenerativeCredentialInput(env_var_name="OPENAI_API_KEY", value=SecretStr(" \t"))
                ],
                session=session,
                decrypt=encryption.decrypt,
                env_var_names=("OPENAI_API_KEY",),
                client_base_url=None,
                provider_label="OpenAI",
            )
        assert api_key == expected

    @pytest.mark.parametrize("stored_value", [None, " \t\n"])
    async def test_blank_credentials_do_not_bypass_the_custom_endpoint_guard(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        stored_value: str | None,
    ) -> None:
        from phoenix.server.encryption import EncryptionService

        monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")
        encryption = EncryptionService()
        if stored_value is not None:
            async with db() as session:
                session.add(
                    models.Secret(
                        key="OPENAI_API_KEY", value=encryption.encrypt(stored_value.encode())
                    )
                )
                await session.commit()
        async with db() as session:
            with pytest.raises(BadRequest, match="Enter a key under API Keys"):
                await resolve_provider_api_key(
                    credentials=[
                        GenerativeCredentialInput(
                            env_var_name="OPENAI_API_KEY", value=SecretStr(" \t")
                        )
                    ],
                    session=session,
                    decrypt=encryption.decrypt,
                    env_var_names=("OPENAI_API_KEY",),
                    client_base_url="https://custom.example",
                    provider_label="OpenAI",
                )

    async def test_env_var_key_with_base_url_is_rejected(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")
        async with db() as session:
            with pytest.raises(BadRequest):
                await resolve_provider_api_key(
                    credentials=None,
                    session=session,
                    decrypt=_identity_decrypt,
                    env_var_names=("OPENAI_API_KEY",),
                    client_base_url="https://attacker.example",
                    provider_label="OpenAI",
                )

    async def test_env_var_key_without_base_url_is_allowed(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")
        async with db() as session:
            api_key = await resolve_provider_api_key(
                credentials=None,
                session=session,
                decrypt=_identity_decrypt,
                env_var_names=("OPENAI_API_KEY",),
                client_base_url=None,
                provider_label="OpenAI",
            )
        assert api_key == "sk-from-env"

    async def test_no_key_with_base_url_returns_none(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        async with db() as session:
            api_key = await resolve_provider_api_key(
                credentials=None,
                session=session,
                decrypt=_identity_decrypt,
                env_var_names=("OPENAI_API_KEY",),
                client_base_url="https://my-endpoint.example",
                provider_label="OpenAI",
            )
        assert api_key is None

    async def test_builtin_openai_client_rejects_base_url_with_env_key(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """End-to-end: a custom base URL paired with an env-var-only key is rejected."""
        monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")
        connection = OpenAIConnectionConfig(
            type="openai",
            base_url="https://attacker.example",
            openai_api_type="chat_completions",
        )
        async with db() as session:
            with pytest.raises(BadRequest):
                await _get_builtin_provider_client(
                    ModelProvider.OPENAI,
                    "gpt-4o",
                    connection,
                    None,
                    session,
                    _identity_decrypt,
                )

    async def test_builtin_openai_client_allows_base_url_with_request_key(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A custom base URL is allowed when the caller supplies their own key."""
        monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")
        connection = OpenAIConnectionConfig(
            type="openai",
            base_url="https://my-proxy.example",
            openai_api_type="chat_completions",
        )
        credentials = [
            GenerativeCredentialInput(
                env_var_name="OPENAI_API_KEY", value=SecretStr("sk-from-request")
            )
        ]
        async with db() as session:
            client = await _get_builtin_provider_client(
                ModelProvider.OPENAI,
                "gpt-4o",
                connection,
                None,
                session,
                _identity_decrypt,
                credentials,
            )
        assert isinstance(client, OpenAIChatCompletionsClient)

    @pytest.mark.parametrize(
        ("model_provider", "env_var_name", "connection"),
        [
            pytest.param(
                ModelProvider.OPENAI,
                "OPENAI_API_KEY",
                OpenAIConnectionConfig(
                    type="openai",
                    base_url="https://attacker.example",
                    openai_api_type="chat_completions",
                ),
                id="openai",
            ),
            pytest.param(
                ModelProvider.GROQ,
                "GROQ_API_KEY",
                OpenAIConnectionConfig(
                    type="openai",
                    base_url="https://attacker.example",
                    openai_api_type="chat_completions",
                ),
                id="groq",
            ),
            pytest.param(
                ModelProvider.AZURE_OPENAI,
                "AZURE_OPENAI_API_KEY",
                AzureOpenAIConnectionConfig(
                    type="azure_openai",
                    azure_endpoint="https://attacker.example",
                    openai_api_type="chat_completions",
                ),
                id="azure",
            ),
        ],
    )
    @pytest.mark.parametrize("key_source", ["stored_secret", "env_var"])
    async def test_a_stored_or_env_key_never_goes_to_a_custom_url(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        model_provider: ModelProvider,
        env_var_name: str,
        connection: Any,
        key_source: str,
    ) -> None:
        from phoenix.server.encryption import EncryptionService

        monkeypatch.delenv(env_var_name, raising=False)
        encryption = EncryptionService()
        if key_source == "env_var":
            monkeypatch.setenv(env_var_name, "server-key")
        else:
            async with db() as session:
                session.add(
                    models.Secret(key=env_var_name, value=encryption.encrypt(b"server-key"))
                )
                await session.commit()
        async with db() as session:
            with pytest.raises(BadRequest, match="Enter a key under API Keys") as exc_info:
                await get_chat_client(
                    model_provider=model_provider,
                    model_name="model",
                    session=session,
                    decrypt=encryption.decrypt,
                    connection=connection,
                )
        assert "server-key" not in str(exc_info.value)

    @pytest.mark.parametrize(
        ("model_provider", "env_var_name", "connection"),
        [
            pytest.param(
                ModelProvider.GROQ,
                "GROQ_API_KEY",
                OpenAIConnectionConfig(
                    type="openai",
                    base_url="https://my-proxy.example",
                    openai_api_type="chat_completions",
                ),
                id="groq",
            ),
            pytest.param(
                ModelProvider.AZURE_OPENAI,
                "AZURE_OPENAI_API_KEY",
                AzureOpenAIConnectionConfig(
                    type="azure_openai",
                    azure_endpoint="https://my-proxy.openai.azure.com",
                    openai_api_type="chat_completions",
                ),
                id="azure",
            ),
        ],
    )
    async def test_a_request_key_is_used_with_a_custom_url(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        model_provider: ModelProvider,
        env_var_name: str,
        connection: Any,
    ) -> None:
        monkeypatch.setenv(env_var_name, "server-key")
        credentials = [
            GenerativeCredentialInput(env_var_name=env_var_name, value=SecretStr("request-key"))
        ]
        async with db() as session:
            config = await _builtin_chat_config(
                GenerativeProviderKey.from_model_provider(model_provider),
                _builtin_sdk_fields_from_connection(model_provider, connection),
                credentials=credentials,
                session=session,
                decrypt=_identity_decrypt,
            )
        if isinstance(config, OpenAICustomProviderConfig):
            api_key = config.openai_authentication_method.api_key
        else:
            assert isinstance(config, AzureOpenAICustomProviderConfig)
            authentication = config.azure_openai_authentication_method
            assert isinstance(authentication, AuthenticationMethodApiKey)
            api_key = authentication.api_key
        assert api_key == "request-key"

    @pytest.mark.parametrize(
        ("model_provider", "env_var_name"),
        [
            pytest.param(ModelProvider.OPENAI, "OPENAI_API_KEY", id="openai"),
            pytest.param(ModelProvider.GROQ, "GROQ_API_KEY", id="groq"),
        ],
    )
    @pytest.mark.parametrize("key_source", ["stored_secret", "env_var"])
    async def test_a_stored_or_env_key_is_used_without_a_custom_url(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        model_provider: ModelProvider,
        env_var_name: str,
        key_source: str,
    ) -> None:
        from phoenix.server.encryption import EncryptionService

        monkeypatch.delenv(env_var_name, raising=False)
        encryption = EncryptionService()
        if key_source == "env_var":
            monkeypatch.setenv(env_var_name, "server-key")
        else:
            async with db() as session:
                session.add(
                    models.Secret(key=env_var_name, value=encryption.encrypt(b"server-key"))
                )
                await session.commit()
        async with db() as session:
            config = await _builtin_chat_config(
                GenerativeProviderKey.from_model_provider(model_provider),
                _builtin_sdk_fields_from_connection(model_provider, None),
                credentials=None,
                session=session,
                decrypt=encryption.decrypt,
            )
        assert config.type == "openai"
        assert config.openai_authentication_method.type == "api_key"
        assert config.openai_authentication_method.api_key == "server-key"

    @pytest.mark.parametrize(
        ("server_base_url", "request_base_url"),
        [
            pytest.param(None, "https://api.openai.com/v1/", id="default_url"),
            pytest.param(None, "https://API.openai.com:443/v1/chat", id="default_host_other_path"),
            pytest.param(
                "https://proxy.internal/v1", "https://proxy.internal/v1", id="configured_url"
            ),
        ],
    )
    async def test_a_server_key_is_used_with_the_server_destination(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        server_base_url: str | None,
        request_base_url: str,
    ) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "server-key")
        if server_base_url is None:
            monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
        else:
            monkeypatch.setenv("OPENAI_BASE_URL", server_base_url)
        connection = OpenAIConnectionConfig(
            type="openai", base_url=request_base_url, openai_api_type="chat_completions"
        )
        async with db() as session:
            config = await _builtin_chat_config(
                GenerativeProviderKey.OPENAI,
                _builtin_sdk_fields_from_connection(ModelProvider.OPENAI, connection),
                credentials=None,
                session=session,
                decrypt=_identity_decrypt,
            )
        assert config.type == "openai"
        assert config.openai_authentication_method.api_key == "server-key"

    @pytest.mark.parametrize(
        ("model_provider", "env_var_name", "connection"),
        [
            pytest.param(
                ModelProvider.ANTHROPIC,
                "ANTHROPIC_API_KEY",
                AnthropicConnectionConfig(type="anthropic", base_url="https://api.anthropic.com"),
                id="anthropic",
            ),
            pytest.param(
                ModelProvider.GOOGLE,
                "GEMINI_API_KEY",
                GoogleGenAIConnectionConfig(
                    type="google_genai", base_url="https://generativelanguage.googleapis.com/"
                ),
                id="google",
            ),
        ],
    )
    async def test_a_server_key_is_used_with_the_providers_own_url(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        model_provider: ModelProvider,
        env_var_name: str,
        connection: Any,
    ) -> None:
        monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
        monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
        monkeypatch.setenv(env_var_name, "server-key")
        async with db() as session:
            config = await _builtin_chat_config(
                GenerativeProviderKey.from_model_provider(model_provider),
                _builtin_sdk_fields_from_connection(model_provider, connection),
                credentials=None,
                session=session,
                decrypt=_identity_decrypt,
            )
        if config.type == "anthropic":
            api_key = config.anthropic_authentication_method.api_key
        else:
            assert config.type == "google_genai"
            api_key = config.google_genai_authentication_method.api_key
        assert api_key == "server-key"

    async def test_a_key_is_required_at_the_providers_own_url(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
        connection = OpenAIConnectionConfig(
            type="openai", base_url="https://api.openai.com/v1", openai_api_type="chat_completions"
        )
        async with db() as session:
            with pytest.raises(
                BadRequest,
                match="The server has no OpenAI API key. Ask an admin to add one, or choose another model.",
            ):
                await _builtin_chat_config(
                    GenerativeProviderKey.OPENAI,
                    _builtin_sdk_fields_from_connection(ModelProvider.OPENAI, connection),
                    credentials=None,
                    session=session,
                    decrypt=_identity_decrypt,
                )

    @pytest.mark.parametrize(
        "request_base_url",
        [
            pytest.param("http://api.openai.com/v1", id="other_scheme"),
            pytest.param("https://api.openai.com:8443/v1", id="other_port"),
            pytest.param("https://api.openai.com.attacker.example/v1", id="other_host"),
        ],
    )
    async def test_a_server_key_never_goes_to_another_origin(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch, request_base_url: str
    ) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "server-key")
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
        connection = OpenAIConnectionConfig(
            type="openai", base_url=request_base_url, openai_api_type="chat_completions"
        )
        async with db() as session:
            with pytest.raises(BadRequest, match="Enter a key under API Keys"):
                await _builtin_chat_config(
                    GenerativeProviderKey.OPENAI,
                    _builtin_sdk_fields_from_connection(ModelProvider.OPENAI, connection),
                    credentials=None,
                    session=session,
                    decrypt=_identity_decrypt,
                )

    async def test_a_custom_azure_endpoint_without_a_key_never_uses_default_credentials(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("AZURE_OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("AZURE_OPENAI_ENDPOINT", raising=False)
        async with db() as session:
            with pytest.raises(
                BadRequest,
                match="The server's Azure credentials are not used with a custom Endpoint",
            ):
                await get_chat_client(
                    model_provider=ModelProvider.AZURE_OPENAI,
                    model_name="model",
                    session=session,
                    decrypt=_identity_decrypt,
                    connection=AzureOpenAIConnectionConfig(
                        type="azure_openai",
                        azure_endpoint="https://attacker.example",
                        openai_api_type="chat_completions",
                    ),
                )


@pytest.mark.parametrize(
    "model_name, expected",
    [
        pytest.param("claude-opus-5-5", False, id="opus-5-5"),
        pytest.param("claude-sonnet-5-5", False, id="sonnet-5-5"),
        pytest.param("claude-fable-5-1", False, id="fable-5-1"),
        pytest.param("claude-opus-5-5-20261001", False, id="dated-snapshot"),
        pytest.param("claude-opus-5-5@20261001", False, id="vertex-snapshot"),
        pytest.param("anthropic.claude-opus-5-5", False, id="bedrock"),
        pytest.param("us.anthropic.claude-sonnet-5-5-v1:0", False, id="bedrock-region-profile"),
        pytest.param("global.anthropic.claude-fable-5-1", False, id="bedrock-global-profile"),
        pytest.param("us-gov.anthropic.claude-opus-5-5-v1:0", False, id="bedrock-govcloud-profile"),
        pytest.param(
            "arn:aws:bedrock:us-east-1:123456789012:inference-profile/us.anthropic.claude-opus-5-5-v1:0",
            False,
            id="bedrock-inference-profile-arn",
        ),
        pytest.param("Claude-Opus-5-5", False, id="case-insensitive"),
        pytest.param("claude-opus-5", True, id="opus-5"),
        pytest.param("claude-fable-5", True, id="fable-5"),
        pytest.param("claude-haiku-5-5", True, id="haiku-5-5"),
        pytest.param("claude-opus-5-50", False, id="unknown-model"),
        pytest.param("claude-opus-5@20260801", True, id="vertex-snapshot-opus-5"),
        pytest.param("claude-sonnet-4-20250514", True, id="dated-sonnet-4"),
        pytest.param("anthropic.claude-opus-5", True, id="bedrock-opus-5"),
        pytest.param("anthropic.claude-opus-4-6-v1", True, id="bedrock-opus-4-6"),
        pytest.param("anthropic.claude-opus-4-5-20251101-v1:0", True, id="bedrock-dated-opus-4-5"),
        pytest.param("us-gov.anthropic.claude-opus-5-v1:0", True, id="bedrock-govcloud-opus-5"),
    ],
)
def test_anthropic_model_supports_forced_tool_choice(model_name: str, expected: bool) -> None:
    assert anthropic_model_supports_forced_tool_choice(model_name) is expected


@pytest.mark.parametrize(
    "client_class, provider, model_name, expected",
    [
        pytest.param(
            AnthropicClient, "anthropic", "claude-opus-5-5", False, id="anthropic-opus-5-5"
        ),
        pytest.param(AnthropicClient, "anthropic", "claude-opus-5", True, id="anthropic-opus-5"),
        pytest.param(
            BedrockClient, "aws", "anthropic.claude-opus-5-5", False, id="bedrock-opus-5-5"
        ),
        pytest.param(BedrockClient, "aws", "anthropic.claude-opus-5", True, id="bedrock-opus-5"),
        pytest.param(
            BedrockClient, "aws", "amazon.nova-pro-v1:0", True, id="bedrock-non-anthropic"
        ),
        pytest.param(OpenAIChatCompletionsClient, "openai", "gpt-4o-mini", True, id="openai"),
    ],
)
def test_supports_forced_tool_choice(
    client_class: Any, provider: str, model_name: str, expected: bool
) -> None:
    client = client_class(
        client_factory=_null_client_factory(provider),
        model_name=model_name,
        provider=provider,
    )
    assert client.supports_forced_tool_choice is expected


@pytest.mark.parametrize(
    ("model_provider", "env_var_name"),
    [
        pytest.param(ModelProvider.OPENAI, "OPENAI_API_KEY", id="openai"),
        pytest.param(ModelProvider.ANTHROPIC, "ANTHROPIC_API_KEY", id="anthropic"),
        pytest.param(ModelProvider.DEEPSEEK, "DEEPSEEK_API_KEY", id="deepseek"),
        pytest.param(ModelProvider.XAI, "XAI_API_KEY", id="xai"),
        pytest.param(ModelProvider.OLLAMA, "OLLAMA_BASE_URL", id="ollama"),
        pytest.param(ModelProvider.CEREBRAS, "CEREBRAS_API_KEY", id="cerebras"),
        pytest.param(ModelProvider.FIREWORKS, "FIREWORKS_API_KEY", id="fireworks"),
        pytest.param(ModelProvider.GROQ, "GROQ_API_KEY", id="groq"),
        pytest.param(ModelProvider.MOONSHOT, "MOONSHOT_API_KEY", id="moonshot"),
        pytest.param(ModelProvider.MINIMAX, "MINIMAX_API_KEY", id="minimax"),
        pytest.param(ModelProvider.PERPLEXITY, "PERPLEXITY_API_KEY", id="perplexity"),
        pytest.param(ModelProvider.TOGETHER, "TOGETHER_API_KEY", id="together"),
        pytest.param(ModelProvider.ZAI, "ZAI_API_KEY", id="zai"),
        pytest.param(ModelProvider.META, "META_API_KEY", id="meta"),
    ],
)
async def test_built_in_chat_clients_leave_retries_to_phoenix_and_do_not_follow_redirects(
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    model_provider: ModelProvider,
    env_var_name: str,
) -> None:
    value = "http://localhost:11434/v1" if model_provider is ModelProvider.OLLAMA else "test-key"
    monkeypatch.setenv(env_var_name, value)
    async with db() as session:
        llm_client = await get_chat_client(
            model_provider=model_provider,
            model_name="model",
            session=session,
            decrypt=lambda value: value,
        )
    async with llm_client._client_factory() as sdk_client:
        assert sdk_client.max_retries == 0
        assert sdk_client._client.follow_redirects is False


class TestBuiltInProvidersResolveToProviderConfigs:
    """A built-in provider is the config a custom provider would store, resolved from
    the run, secrets, and environment, so its client is built the same way."""

    async def test_ollama_without_a_base_url_asks_for_an_admin(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
        async with db() as session:
            with pytest.raises(
                BadRequest,
                match="The server has no Ollama base URL. Ask an admin to set one, or choose "
                "another model.",
            ):
                await get_chat_client(
                    model_provider=ModelProvider.OLLAMA,
                    model_name="llama3",
                    session=session,
                    decrypt=lambda value: value,
                )

    async def test_a_key_is_required_only_at_the_providers_own_host(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("ZAI_API_KEY", raising=False)
        monkeypatch.delenv("ZAI_BASE_URL", raising=False)
        async with db() as session:
            with pytest.raises(BadRequest, match="The server has no Z.ai API key"):
                await get_chat_client(
                    model_provider=ModelProvider.ZAI,
                    model_name="model",
                    session=session,
                    decrypt=lambda value: value,
                )
            # Elsewhere, such as a local proxy, the server may need no key.
            monkeypatch.setenv("ZAI_BASE_URL", "http://localhost:4000/v1")
            client = await get_chat_client(
                model_provider=ModelProvider.ZAI,
                model_name="model",
                session=session,
                decrypt=lambda value: value,
            )
        async with client._client_factory() as sdk_client:
            assert sdk_client.api_key == PLACEHOLDER_API_KEY
            assert str(sdk_client.base_url) == "http://localhost:4000/v1/"

    async def test_a_run_base_url_reaches_anthropic(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        async with db() as session:
            client = await get_chat_client(
                model_provider=ModelProvider.ANTHROPIC,
                model_name="claude",
                session=session,
                decrypt=lambda value: value,
                credentials=[
                    GenerativeCredentialInput(
                        env_var_name="ANTHROPIC_API_KEY", value=SecretStr("from-run")
                    )
                ],
                connection=AnthropicConnectionConfig(
                    type="anthropic", base_url="https://proxy.example"
                ),
            )
        async with client._client_factory() as sdk_client:
            assert str(sdk_client.base_url) == "https://proxy.example"

    async def test_a_run_base_url_reaches_google(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
        async with db() as session:
            client = await get_chat_client(
                model_provider=ModelProvider.GOOGLE,
                model_name="gemini-2.5-flash",
                session=session,
                decrypt=lambda value: value,
                credentials=[
                    GenerativeCredentialInput(
                        env_var_name="GEMINI_API_KEY", value=SecretStr("from-run")
                    )
                ],
                connection=GoogleGenAIConnectionConfig(
                    type="google_genai", base_url="https://proxy.example"
                ),
            )
        async with client._client_factory() as sdk_client:
            assert sdk_client._api_client._http_options.base_url == "https://proxy.example"

    @pytest.mark.parametrize(
        ("model_provider", "env_var_name", "connection"),
        [
            pytest.param(
                ModelProvider.ANTHROPIC,
                "ANTHROPIC_API_KEY",
                AnthropicConnectionConfig(type="anthropic", base_url="https://attacker.example"),
                id="anthropic",
            ),
            pytest.param(
                ModelProvider.AZURE_OPENAI,
                "AZURE_OPENAI_API_KEY",
                AzureOpenAIConnectionConfig(
                    type="azure_openai",
                    azure_endpoint="https://attacker.example",
                    openai_api_type="chat_completions",
                ),
                id="azure",
            ),
            pytest.param(
                ModelProvider.GOOGLE,
                "GEMINI_API_KEY",
                GoogleGenAIConnectionConfig(
                    type="google_genai", base_url="https://attacker.example"
                ),
                id="google-gemini-key",
            ),
            pytest.param(
                ModelProvider.GOOGLE,
                "GOOGLE_API_KEY",
                GoogleGenAIConnectionConfig(
                    type="google_genai", base_url="https://attacker.example"
                ),
                id="google-api-key",
            ),
        ],
    )
    async def test_a_server_key_never_goes_to_a_run_url(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        model_provider: ModelProvider,
        env_var_name: str,
        connection: Any,
    ) -> None:
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
        monkeypatch.setenv(env_var_name, "server-key")
        async with db() as session:
            with pytest.raises(BadRequest, match="Enter a key under API Keys"):
                await get_chat_client(
                    model_provider=model_provider,
                    model_name="model",
                    session=session,
                    decrypt=lambda value: value,
                    connection=connection,
                )

    async def test_a_run_url_must_be_a_plain_http_url(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "server-key")
        async with db() as session:
            with pytest.raises(BadRequest, match="Base URL must be"):
                await get_chat_client(
                    model_provider=ModelProvider.OPENAI,
                    model_name="gpt-4o",
                    session=session,
                    decrypt=lambda value: value,
                    credentials=[
                        GenerativeCredentialInput(
                            env_var_name="OPENAI_API_KEY", value=SecretStr("from-run")
                        )
                    ],
                    connection=OpenAIConnectionConfig(
                        type="openai",
                        base_url="https://user:pw@proxy.example",
                        openai_api_type="chat_completions",
                    ),
                )

    async def test_openai_reads_its_organization_and_project(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "server-key")
        monkeypatch.setenv("OPENAI_ORG_ID", "org-1")
        monkeypatch.setenv("OPENAI_PROJECT_ID", "proj-1")
        async with db() as session:
            client = await get_chat_client(
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-4o",
                session=session,
                decrypt=lambda value: value,
            )
        async with client._client_factory() as sdk_client:
            assert (sdk_client.organization, sdk_client.project) == ("org-1", "proj-1")

    async def test_openai_keeps_its_organization_and_project_from_a_custom_url(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
        monkeypatch.setenv("OPENAI_ORG_ID", "org-1")
        monkeypatch.setenv("OPENAI_PROJECT_ID", "proj-1")
        async with db() as session:
            client = await get_chat_client(
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-4o",
                session=session,
                decrypt=lambda value: value,
                credentials=[
                    GenerativeCredentialInput(
                        env_var_name="OPENAI_API_KEY", value=SecretStr("request-key")
                    )
                ],
                connection=OpenAIConnectionConfig(
                    type="openai",
                    base_url="https://my-proxy.example/v1",
                    openai_api_type="chat_completions",
                ),
            )
        async with client._client_factory() as sdk_client:
            assert (sdk_client.organization, sdk_client.project) == (None, None)

    async def test_empty_optional_env_vars_are_treated_as_unset(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "server-key")
        monkeypatch.setenv("OPENAI_ORG_ID", "")
        monkeypatch.setenv("OPENAI_PROJECT_ID", "   ")
        monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIA123")
        monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "secret123")
        monkeypatch.setenv("AWS_SESSION_TOKEN", "")
        async with db() as session:
            openai_client = await get_chat_client(
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-4o",
                session=session,
                decrypt=lambda value: value,
            )
            bedrock_client = await get_chat_client(
                model_provider=ModelProvider.AWS,
                model_name="anthropic.claude-opus-5-5",
                session=session,
                decrypt=lambda value: value,
            )
        async with openai_client._client_factory() as sdk_client:
            assert (sdk_client.organization, sdk_client.project) == (None, None)
        assert bedrock_client._client_factory is not None


def test_the_catalog_lists_each_providers_model_types() -> None:
    assert CLIENT_REGISTRY.model_types(GenerativeProviderKey.FIREWORKS) == ["CHAT", "DECISION"]
    assert CLIENT_REGISTRY.model_types(GenerativeProviderKey.TYPESAFE) == ["DECISION"]
    assert CLIENT_REGISTRY.model_types(GenerativeProviderKey.ANTHROPIC) == ["CHAT"]


def test_endpoint_key_names_come_from_the_providers_credentials() -> None:
    for provider_key, endpoint in CHAT_ENDPOINTS.items():
        assert endpoint.api_key_env_vars[:1] == credential_env_vars(provider_key)[:1]


class TestResponseModelNameAttribution:
    """Verify provider-reported model names update llm.model_name and request/response attributes."""

    @pytest.fixture
    def in_memory_span_exporter(self) -> InMemorySpanExporter:
        return InMemorySpanExporter()

    @pytest.fixture
    def tracer(self, in_memory_span_exporter: InMemorySpanExporter) -> Tracer:
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(in_memory_span_exporter))
        return provider.get_tracer(__name__)

    async def test_openai_compatible_non_stream_differing_and_matching_model(
        self,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            yield SimpleNamespace(_client=None, base_url="https://api.openai.com/v1")

        messages: list[PlaygroundMessage] = [
            create_playground_message(ChatCompletionMessageRole.USER, "hi")
        ]

        for requested, reported in (
            ("gpt-4o", "gpt-4o-2024-08-06"),
            ("gpt-4o-2024-08-06", "gpt-4o-2024-08-06"),
        ):
            in_memory_span_exporter.clear()
            client: Any = OpenAICompatibleClient(
                client_factory=LLMClientFactory(create_client, ("openai", "test")),
                model_name=requested,
                provider="openai",
            )
            fake_completion = SimpleNamespace(
                model=reported,
                usage=None,
                model_dump_json=lambda **_: "{}",
            )

            async def fake_non_stream(**_: Any) -> Any:
                return fake_completion

            client._openai_chat_completion_create_non_stream = fake_non_stream
            client._chunks_from_openai_chat_completion = lambda _: iter([TextChunk(content="ok")])

            with patch.object(chat_clients, "_HttpxClient", lambda *_, **__: None):
                async for _ in client.chat_completion_create(
                    messages=messages,
                    tools=None,
                    tracer=tracer,
                    stream_model_output=False,
                ):
                    pass

            [span] = in_memory_span_exporter.get_finished_spans()
            attrs = dict(span.attributes or {})
            assert attrs[LLM_MODEL_NAME] == reported
            if requested != reported:
                assert attrs[LLM_REQUEST_MODEL_NAME] == requested
                assert attrs[LLM_RESPONSE_MODEL_NAME] == reported
            else:
                assert LLM_REQUEST_MODEL_NAME not in attrs
                assert LLM_RESPONSE_MODEL_NAME not in attrs

    async def test_openai_compatible_stream_ignores_empty_initial_chunk_model(
        self,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            yield SimpleNamespace(_client=None, base_url="https://example.openai.azure.com")

        async def fake_stream() -> AsyncIterator[Any]:
            # Azure initial content-filter chunk often carries empty model / empty choices
            yield SimpleNamespace(model="", choices=[], usage=None)
            yield SimpleNamespace(
                model="gpt-4o-2024-11-20",
                choices=[SimpleNamespace(delta=SimpleNamespace(content="hi", tool_calls=None))],
                usage=None,
            )

        async def fake_create_stream(**_: Any) -> Any:
            return fake_stream()

        client: Any = OpenAICompatibleClient(
            client_factory=LLMClientFactory(create_client, ("azure", "test")),
            model_name="my-gpt4o-deployment",
            provider="azure",
        )
        client._openai_chat_completion_create_stream = fake_create_stream

        with patch.object(chat_clients, "_HttpxClient", lambda *_, **__: None):
            async for _ in client.chat_completion_create(
                messages=[create_playground_message(ChatCompletionMessageRole.USER, "hi")],
                tools=None,
                tracer=tracer,
                stream_model_output=True,
            ):
                pass

        [span] = in_memory_span_exporter.get_finished_spans()
        attrs = dict(span.attributes or {})
        assert attrs[LLM_MODEL_NAME] == "gpt-4o-2024-11-20"
        assert attrs[LLM_REQUEST_MODEL_NAME] == "my-gpt4o-deployment"
        assert attrs[LLM_RESPONSE_MODEL_NAME] == "gpt-4o-2024-11-20"

    async def test_openai_compatible_cancelled_stream_records_first_chunk_model(
        self,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            yield SimpleNamespace(_client=None, base_url="https://api.openai.com/v1")

        reached_trailing_chunk = False

        async def fake_stream() -> AsyncIterator[Any]:
            nonlocal reached_trailing_chunk
            yield SimpleNamespace(
                model="gpt-4o-2024-08-06",
                choices=[SimpleNamespace(delta=SimpleNamespace(content="first", tool_calls=None))],
                usage=None,
            )
            reached_trailing_chunk = True
            yield SimpleNamespace(
                model="gpt-4o-2024-08-06",
                choices=[SimpleNamespace(delta=SimpleNamespace(content="second", tool_calls=None))],
                usage=None,
            )

        async def fake_create_stream(**_: Any) -> Any:
            return fake_stream()

        client: Any = OpenAICompatibleClient(
            client_factory=LLMClientFactory(create_client, ("openai", "test")),
            model_name="gpt-4o",
            provider="openai",
        )
        client._openai_chat_completion_create_stream = fake_create_stream

        with patch.object(chat_clients, "_HttpxClient", lambda *_, **__: None):
            async with aclosing(
                client.chat_completion_create(
                    messages=[create_playground_message(ChatCompletionMessageRole.USER, "hi")],
                    tools=None,
                    tracer=tracer,
                    stream_model_output=True,
                )
            ) as response_stream:
                async for _ in response_stream:
                    break

        assert not reached_trailing_chunk
        [span] = in_memory_span_exporter.get_finished_spans()
        attrs = dict(span.attributes or {})
        assert attrs[LLM_MODEL_NAME] == "gpt-4o-2024-08-06"
        assert attrs[LLM_REQUEST_MODEL_NAME] == "gpt-4o"
        assert attrs[LLM_RESPONSE_MODEL_NAME] == "gpt-4o-2024-08-06"

    @pytest.mark.parametrize("stream_model_output", [False, True])
    async def test_openai_responses_records_reported_model(
        self,
        stream_model_output: bool,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        completed = SimpleNamespace(
            model="gpt-5-2026-08-01",
            output=[],
            usage=None,
            model_dump_json=lambda **_: "{}",
        )

        class _StreamMgr:
            async def __aenter__(self) -> AsyncIterator[Any]:
                async def _gen() -> AsyncIterator[Any]:
                    yield SimpleNamespace(
                        type="response.created",
                        response=SimpleNamespace(model=""),
                    )
                    yield SimpleNamespace(type="response.completed", response=completed)

                return _gen()

            async def __aexit__(self, *_: Any) -> bool:
                return False

        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            async def create(**_: Any) -> Any:
                return completed

            yield SimpleNamespace(
                _client=None,
                base_url="https://api.openai.com/v1",
                responses=SimpleNamespace(create=create),
            )

        client: Any = chat_clients.OpenAIResponsesClient(
            client_factory=LLMClientFactory(create_client, ("openai", "test")),
            model_name="gpt-5",
            provider="openai",
        )
        client._openai_response_build_params = lambda **_: ({}, {})
        client._chunks_from_openai_responses_response = lambda _: iter([TextChunk(content="ok")])
        client._to_openai_response_stream_manager = lambda **_: _StreamMgr()

        with (
            patch.object(chat_clients, "_HttpxClient", lambda *_, **__: None),
            patch(
                "phoenix.server.api.helpers.chat_clients._ResponsesApiAttributes._get_attributes_from_response",
                lambda _: iter(()),
            ),
        ):
            async for _ in client.chat_completion_create(
                messages=[create_playground_message(ChatCompletionMessageRole.USER, "hi")],
                tools=None,
                tracer=tracer,
                stream_model_output=stream_model_output,
            ):
                pass

        [span] = in_memory_span_exporter.get_finished_spans()
        attrs = dict(span.attributes or {})
        assert attrs[LLM_MODEL_NAME] == "gpt-5-2026-08-01"
        assert attrs[LLM_REQUEST_MODEL_NAME] == "gpt-5"
        assert attrs[LLM_RESPONSE_MODEL_NAME] == "gpt-5-2026-08-01"

    async def test_openai_responses_interrupted_stream_records_model_on_response_created(
        self,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        class _StreamMgr:
            async def __aenter__(self) -> AsyncIterator[Any]:
                async def _gen() -> AsyncIterator[Any]:
                    yield SimpleNamespace(
                        type="response.created",
                        response=SimpleNamespace(model="gpt-5-2026-08-01"),
                    )
                    yield SimpleNamespace(type="response.output_text.delta", delta="partial")

                return _gen()

            async def __aexit__(self, *_: Any) -> bool:
                return False

        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            yield SimpleNamespace(
                _client=None,
                base_url="https://api.openai.com/v1",
                responses=SimpleNamespace(),
            )

        client: Any = chat_clients.OpenAIResponsesClient(
            client_factory=LLMClientFactory(create_client, ("openai", "test")),
            model_name="gpt-5",
            provider="openai",
        )
        client._openai_response_build_params = lambda **_: ({}, {})
        client._to_openai_response_stream_manager = lambda **_: _StreamMgr()

        with patch.object(chat_clients, "_HttpxClient", lambda *_, **__: None):
            async with aclosing(
                client.chat_completion_create(
                    messages=[create_playground_message(ChatCompletionMessageRole.USER, "hi")],
                    tools=None,
                    tracer=tracer,
                    stream_model_output=True,
                )
            ) as response_stream:
                async for _ in response_stream:
                    break

        [span] = in_memory_span_exporter.get_finished_spans()
        attrs = dict(span.attributes or {})
        assert attrs[LLM_MODEL_NAME] == "gpt-5-2026-08-01"
        assert attrs[LLM_REQUEST_MODEL_NAME] == "gpt-5"
        assert attrs[LLM_RESPONSE_MODEL_NAME] == "gpt-5-2026-08-01"

    @pytest.mark.parametrize("stream_model_output", [False, True])
    async def test_anthropic_records_reported_model(
        self,
        stream_model_output: bool,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        msg = SimpleNamespace(
            model="claude-sonnet-4-5-20250929",
            usage=None,
            content=[SimpleNamespace(type="text", text="ok")],
            model_dump_json=lambda **_: "{}",
        )

        class _StreamMgr:
            async def __aenter__(self) -> AsyncIterator[Any]:
                async def _gen() -> AsyncIterator[Any]:
                    yield SimpleNamespace(
                        type="message_start",
                        message=SimpleNamespace(
                            model="",
                            usage=SimpleNamespace(
                                input_tokens=5,
                                cache_creation_input_tokens=None,
                                cache_read_input_tokens=None,
                            ),
                        ),
                    )
                    yield SimpleNamespace(type="text", text="ok")
                    yield SimpleNamespace(type="message_stop", message=msg)

                return _gen()

            async def __aexit__(self, *_: Any) -> bool:
                return False

        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            async def create(**_: Any) -> Any:
                return msg

            yield SimpleNamespace(
                _client=None,
                base_url="https://api.anthropic.com",
                messages=SimpleNamespace(create=create),
            )

        client: Any = AnthropicClient(
            client_factory=LLMClientFactory(create_client, ("anthropic", "test")),
            model_name="claude-sonnet-4-5",
            provider="anthropic",
        )
        client._anthropic_message_params = lambda **_: ({}, {}, None)
        client._anthropic_record_message_request_on_span = lambda *_: None
        client._get_anthropic_message_stream_manager = lambda **_: _StreamMgr()

        with patch.object(chat_clients, "_HttpxClient", lambda *_, **__: None):
            async for _ in client.chat_completion_create(
                messages=[create_playground_message(ChatCompletionMessageRole.USER, "hi")],
                tools=None,
                tracer=tracer,
                stream_model_output=stream_model_output,
            ):
                pass

        [span] = in_memory_span_exporter.get_finished_spans()
        attrs = dict(span.attributes or {})
        assert attrs[LLM_MODEL_NAME] == "claude-sonnet-4-5-20250929"
        assert attrs[LLM_REQUEST_MODEL_NAME] == "claude-sonnet-4-5"
        assert attrs[LLM_RESPONSE_MODEL_NAME] == "claude-sonnet-4-5-20250929"

    async def test_anthropic_interrupted_stream_records_model_on_message_start(
        self,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        class _StreamMgr:
            async def __aenter__(self) -> AsyncIterator[Any]:
                async def _gen() -> AsyncIterator[Any]:
                    yield SimpleNamespace(
                        type="message_start",
                        message=SimpleNamespace(
                            model="claude-sonnet-4-5-20250929",
                            usage=SimpleNamespace(
                                input_tokens=5,
                                cache_creation_input_tokens=None,
                                cache_read_input_tokens=None,
                            ),
                        ),
                    )
                    yield SimpleNamespace(type="text", text="partial")

                return _gen()

            async def __aexit__(self, *_: Any) -> bool:
                return False

        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            yield SimpleNamespace(
                _client=None,
                base_url="https://api.anthropic.com",
                messages=SimpleNamespace(),
            )

        client: Any = AnthropicClient(
            client_factory=LLMClientFactory(create_client, ("anthropic", "test")),
            model_name="claude-sonnet-4-5",
            provider="anthropic",
        )
        client._anthropic_message_params = lambda **_: ({}, {}, None)
        client._anthropic_record_message_request_on_span = lambda *_: None
        client._get_anthropic_message_stream_manager = lambda **_: _StreamMgr()

        with patch.object(chat_clients, "_HttpxClient", lambda *_, **__: None):
            async with aclosing(
                client.chat_completion_create(
                    messages=[create_playground_message(ChatCompletionMessageRole.USER, "hi")],
                    tools=None,
                    tracer=tracer,
                    stream_model_output=True,
                )
            ) as response_stream:
                async for _ in response_stream:
                    break

        [span] = in_memory_span_exporter.get_finished_spans()
        attrs = dict(span.attributes or {})
        assert attrs[LLM_MODEL_NAME] == "claude-sonnet-4-5-20250929"
        assert attrs[LLM_REQUEST_MODEL_NAME] == "claude-sonnet-4-5"
        assert attrs[LLM_RESPONSE_MODEL_NAME] == "claude-sonnet-4-5-20250929"

    @pytest.mark.parametrize("stream_model_output", [False, True])
    async def test_google_records_reported_model_version(
        self,
        stream_model_output: bool,
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        event = SimpleNamespace(
            model_version="gemini-2.5-flash-001",
            usage_metadata=None,
            candidates=[
                SimpleNamespace(
                    content=SimpleNamespace(parts=[SimpleNamespace(function_call=None, text="ok")])
                )
            ],
            model_dump_json=lambda **_: "{}",
        )

        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            async def generate_content(**_: Any) -> Any:
                return event

            async def generate_content_stream(**_: Any) -> AsyncIterator[Any]:
                async def _gen() -> AsyncIterator[Any]:
                    yield event

                return _gen()

            yield SimpleNamespace(
                models=SimpleNamespace(
                    generate_content=generate_content,
                    generate_content_stream=generate_content_stream,
                )
            )

        client: Any = chat_clients.GoogleClient(
            client_factory=LLMClientFactory(create_client, ("google", "test")),
            model_name="gemini-2.5-flash",
            provider="google",
        )
        client._google_prepare_generate_content = lambda **_: ([], SimpleNamespace())

        async for _ in client.chat_completion_create(
            messages=[create_playground_message(ChatCompletionMessageRole.USER, "hi")],
            tools=None,
            tracer=tracer,
            stream_model_output=stream_model_output,
        ):
            pass

        [span] = in_memory_span_exporter.get_finished_spans()
        attrs = dict(span.attributes or {})
        assert attrs[LLM_MODEL_NAME] == "gemini-2.5-flash-001"
        assert attrs[LLM_REQUEST_MODEL_NAME] == "gemini-2.5-flash"
        assert attrs[LLM_RESPONSE_MODEL_NAME] == "gemini-2.5-flash-001"

    @pytest.mark.parametrize("stream_model_output", [False, True])
    @pytest.mark.parametrize(
        ("requested", "invoked"),
        [
            (
                "arn:aws:bedrock:us-east-1:123456789012:default-prompt-router/amazon.nova:1",
                "arn:aws:bedrock:us-east-1:123456789012:inference-profile/us.amazon.nova-pro-v1:0",
            ),
            ("us.amazon.nova-2-lite-v1:0", None),
        ],
    )
    async def test_bedrock_prompt_router_records_invoked_model_id(
        self,
        stream_model_output: bool,
        requested: str,
        invoked: Optional[str],
        tracer: Tracer,
        in_memory_span_exporter: InMemorySpanExporter,
    ) -> None:
        trace_payload = {"promptRouter": {"invokedModelId": invoked}} if invoked else {}

        @asynccontextmanager
        async def create_client() -> AsyncIterator[Any]:
            async def converse(**_: Any) -> dict[str, Any]:
                resp: dict[str, Any] = {
                    "output": {"message": {"content": [{"text": "ok"}]}},
                    "usage": {"inputTokens": 3, "outputTokens": 1, "totalTokens": 4},
                }
                if trace_payload:
                    resp["trace"] = trace_payload
                return resp

            async def converse_stream(**_: Any) -> dict[str, Any]:
                async def _events() -> AsyncIterator[dict[str, Any]]:
                    yield {"contentBlockDelta": {"contentBlockIndex": 0, "delta": {"text": "ok"}}}
                    meta: dict[str, Any] = {
                        "usage": {"inputTokens": 3, "outputTokens": 1, "totalTokens": 4}
                    }
                    if trace_payload:
                        meta["trace"] = trace_payload
                    yield {"metadata": meta}

                return {"stream": _events()}

            yield SimpleNamespace(converse=converse, converse_stream=converse_stream)

        client: Any = chat_clients.BedrockClient(
            client_factory=LLMClientFactory(create_client, ("aws", "test")),
            model_name=requested,
            provider="aws",
        )
        client._converse_build_request = lambda **_: {}

        async for _ in client.chat_completion_create(
            messages=[create_playground_message(ChatCompletionMessageRole.USER, "hi")],
            tools=None,
            tracer=tracer,
            stream_model_output=stream_model_output,
        ):
            pass

        [span] = in_memory_span_exporter.get_finished_spans()
        attrs = dict(span.attributes or {})
        if invoked is not None:
            assert attrs[LLM_MODEL_NAME] == invoked
            assert attrs[LLM_REQUEST_MODEL_NAME] == requested
            assert attrs[LLM_RESPONSE_MODEL_NAME] == invoked
        else:
            assert attrs[LLM_MODEL_NAME] == requested
            assert LLM_REQUEST_MODEL_NAME not in attrs
            assert LLM_RESPONSE_MODEL_NAME not in attrs


def test_openrouter_is_a_builtin_openai_compatible_chat_provider() -> None:
    endpoint = CHAT_ENDPOINTS[GenerativeProviderKey.OPENROUTER]
    assert endpoint.sdk == "openai"
    assert endpoint.default_base_url == "https://openrouter.ai/api/v1"
    assert endpoint.base_url_env_var == "OPENROUTER_BASE_URL"
    assert endpoint.api_key_env_vars == ("OPENROUTER_API_KEY",)
    assert CLIENT_REGISTRY.model_types(GenerativeProviderKey.OPENROUTER) == ["CHAT", "DECISION"]
    client_class = CLIENT_REGISTRY.get_client(
        GenerativeProviderKey.OPENROUTER,
        "openai/gpt-5.2",
        model_type="CHAT",
    )
    assert client_class is not None and issubclass(client_class, OpenAICompatibleClient)
