from __future__ import annotations

import re
from abc import abstractmethod
from collections import defaultdict
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import AsyncExitStack, contextmanager
from itertools import chain
from secrets import token_hex
from typing import (
    TYPE_CHECKING,
    Any,
    Hashable,
    Iterable,
    Literal,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    TypeVar,
    Union,
    cast,
)

import openinference.instrumentation as oi
import wrapt
from openinference.instrumentation import (
    get_llm_provider_attributes,
    get_llm_system_attributes,
    get_output_attributes,
    safe_json_dumps,
)
from openinference.instrumentation.openai._attributes._responses_api import (
    _ResponsesApiAttributes,
)
from openinference.semconv.trace import (
    MessageAttributes,
    OpenInferenceLLMProviderValues,
    OpenInferenceLLMSystemValues,
    OpenInferenceMimeTypeValues,
    OpenInferenceSpanKindValues,
    SpanAttributes,
    ToolAttributes,
    ToolCallAttributes,
)
from opentelemetry.context import Context as OtelContext
from opentelemetry.semconv.attributes.url_attributes import URL_FULL, URL_PATH
from opentelemetry.trace import NoOpTracer, Status, StatusCode, Tracer
from opentelemetry.trace import Span as OTelSpan
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from typing_extensions import TypeAlias, assert_never, override

from phoenix.config import getenv
from phoenix.db import models
from phoenix.db.types.experiment_config import ConnectionConfig
from phoenix.db.types.model_provider import (
    AuthenticationMethodDefaultCredentials,
    AWSBedrockAuthenticationMethodAccessKeys,
    AWSBedrockClientKwargs,
    AWSBedrockCustomProviderConfig,
    ClientFactory,
    GenerativeModelCustomerProviderConfig,
    GenerativeModelCustomerProviderConfigType,
    ModelProvider,
    is_sdk_compatible_with_model_provider,
)
from phoenix.db.types.prompts import (
    PromptAnthropicInvocationParameters,
    PromptAnthropicOutputConfig,
    PromptAnthropicThinkingConfigAdaptive,
    PromptAnthropicThinkingConfigDisabled,
    PromptAnthropicThinkingConfigEnabled,
    PromptAwsInvocationParameters,
    PromptGoogleInvocationParameters,
    PromptGoogleThinkingConfig,
    PromptInvocationParameters,
    PromptOpenAIInvocationParameters,
    PromptResponseFormat,
    PromptTools,
)
from phoenix.server.api.exceptions import BadRequest, NotFound
from phoenix.server.api.helpers.builtin_providers import (
    BuiltInEndpoint,
    check_provider_base_urls,
    credential_env_vars,
    get_credential_from_input,
    resolve_azure_openai_config,
    resolve_builtin_config,
    resolve_secrets,
)
from phoenix.server.api.helpers.client_registry import (
    PROVIDER_DEFAULT,
    register_client,
    require_chat_provider,
)
from phoenix.server.api.helpers.message_helpers import PlaygroundMessage, PlaygroundToolCall
from phoenix.server.api.helpers.model_clients import Dependency, ModelClient
from phoenix.server.api.input_types.ConnectionConfigInput import OPENAI_SDK_STYLE_PROVIDER_KEYS
from phoenix.server.api.input_types.GenerativeCredentialInput import GenerativeCredentialInput
from phoenix.server.api.input_types.ModelClientOptionsInput import OpenAIApiType
from phoenix.server.api.types.ChatCompletionMessageRole import ChatCompletionMessageRole
from phoenix.server.api.types.ChatCompletionSubscriptionPayload import (
    FunctionCallChunk,
    TextChunk,
    ToolCallChunk,
)
from phoenix.server.api.types.GenerativeProvider import (
    GENERATIVE_PROVIDER_KEY_TO_PROVIDER_STRING,
    GenerativeProviderKey,
)
from phoenix.utilities.json import jsonify

if TYPE_CHECKING:
    import httpx2
    from anthropic import AsyncAnthropic
    from anthropic.lib.streaming import AsyncMessageStreamManager
    from anthropic.types import MessageParam, TextBlockParam, ToolUseBlockParam
    from anthropic.types.message_create_params import MessageCreateParamsBase
    from anthropic.types.usage import Usage
    from google.genai.client import AsyncClient as GoogleAsyncClient
    from google.genai.types import (
        ContentUnionDict,
        GenerateContentConfig,
        GenerateContentResponse,
    )
    from openai import AsyncOpenAI
    from openai._streaming import AsyncStream
    from openai.lib.streaming.responses import AsyncResponseStreamManager
    from openai.types import CompletionUsage
    from openai.types.chat import (
        ChatCompletion,
        ChatCompletionMessageParam,
    )
    from openai.types.chat import (
        ChatCompletionChunk as OpenAIChatCompletionChunk,
    )
    from openai.types.chat.completion_create_params import CompletionCreateParamsBase
    from openai.types.responses import (
        Response,
        ResponseInputItemParam,
    )
    from types_aiobotocore_bedrock_runtime.client import BedrockRuntimeClient
    from types_aiobotocore_bedrock_runtime.type_defs import (
        ContentBlockTypeDef,
        ConverseResponseTypeDef,
        ConverseStreamRequestTypeDef,
        ConverseStreamResponseTypeDef,
        MessageOutputTypeDef,
        MessageTypeDef,
    )

    from phoenix.trace.attributes import AttributeValue

# TypeVar for generic client type
ClientT = TypeVar("ClientT")

SetSpanAttributesFn: TypeAlias = Callable[[Mapping[str, Any]], None]
ChatCompletionChunk: TypeAlias = Union[TextChunk, ToolCallChunk]
ToolCallID: TypeAlias = str


class ChatClient(ModelClient[ClientT]):
    @property
    @abstractmethod
    def llm_system(self) -> str: ...

    @property
    def supports_forced_tool_choice(self) -> bool:
        """True if the model accepts a tool choice that requires a tool call; false otherwise."""
        return True

    async def chat_completion_create(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None = None,
        invocation_parameters: PromptInvocationParameters | None = None,
        tracer: Tracer | None = None,
        otel_context: OtelContext | None = None,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]:
        tracer_ = tracer or NoOpTracer()
        attributes = dict(
            chain(
                llm_span_kind(),
                llm_model_name(self.model_name),
                get_llm_system_attributes(self.llm_system).items(),
                get_llm_provider_attributes(self.provider).items(),
                llm_input_messages(messages),
            )
        )

        # Use start_span (not start_as_current_span) and span.end() in finally so we never
        # attach contextvars in the generator. Avoids "Failed to detach context" /
        # "Token was created in a different Context" when the generator is closed in another task.
        # otel_context can be passed as OtelContext() by callers that want to prevent the
        # ambient OTel context from leaking its trace_id into the playground span.
        span = tracer_.start_span(
            "ChatCompletion",
            context=otel_context,
            attributes=attributes,
            set_status_on_exception=False,  # we set status manually
        )
        try:
            async for chunk in self._chat_completion_create(
                messages=messages,
                tools=tools,
                response_format=response_format,
                invocation_parameters=invocation_parameters,
                span=span,
                stream_model_output=stream_model_output,
            ):
                yield chunk
            span.set_status(Status(StatusCode.OK))
        except Exception as e:
            span.set_status(Status(StatusCode.ERROR, str(e)))
            span.record_exception(e)
            raise
        finally:
            span.end()

    def _record_response_model_name(self, span: OTelSpan, response_model: object) -> None:
        """Record the provider-reported model name on the span per OpenInference conventions."""
        if not isinstance(response_model, str) or not (reported := response_model.strip()):
            return
        span.set_attribute(LLM_MODEL_NAME, reported)
        if reported != self.model_name:
            span.set_attribute(LLM_REQUEST_MODEL_NAME, self.model_name)
            span.set_attribute(LLM_RESPONSE_MODEL_NAME, reported)

    @abstractmethod
    def _chat_completion_create(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptInvocationParameters | None = None,
        span: OTelSpan,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]: ...

    def get_retry_after_seconds(self, e: Exception) -> Optional[float]:
        """Extract retry-after duration from the error response, if available.

        Subclasses should override this method with provider-specific logic.
        Default implementation checks for common header patterns.
        """
        response = getattr(e, "response", None)
        if response is None:
            return None

        headers = getattr(response, "headers", None)
        if headers is None:
            return None

        # Try retry-after-ms first (non-standard but more precise)
        retry_ms = headers.get("retry-after-ms")
        if retry_ms:
            try:
                return float(retry_ms) / 1000
            except (TypeError, ValueError):
                pass

        # Try retry-after as seconds
        retry_after = headers.get("retry-after")
        if retry_after:
            try:
                return float(retry_after)
            except (TypeError, ValueError):
                pass

        return None


class OpenAICompatibleClient(ChatClient["AsyncOpenAI"]):
    @property
    def llm_system(self) -> str:
        return OpenInferenceLLMSystemValues.OPENAI.value

    def __init__(
        self,
        *,
        client_factory: ClientFactory["AsyncOpenAI"],
        model_name: str,
        provider: str,
    ) -> None:
        if not model_name:
            raise BadRequest("A model name is required for OpenAI models")

        super().__init__(
            client_factory=client_factory,
            provider=provider,
            model_name=model_name,
        )

    @classmethod
    @override
    def dependencies(cls) -> list[Dependency]:
        return [Dependency(name="openai")]

    @override
    def is_rate_limit_error(self, e: Exception) -> bool:
        from openai import APIStatusError

        return isinstance(e, APIStatusError) and e.status_code == 429

    @override
    def is_transient_error(self, e: Exception) -> bool:
        from openai import APIConnectionError, APIStatusError, APITimeoutError

        if isinstance(e, (APIConnectionError, APITimeoutError)):
            return True
        return isinstance(e, APIStatusError) and 500 <= e.status_code

    def _openai_chat_completion_build_params(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptOpenAIInvocationParameters | None = None,
        span: OTelSpan,
    ) -> tuple[CompletionCreateParamsBase, dict[str, Any] | None]:
        from openai.types.chat import ChatCompletionFunctionToolParam
        from openai.types.chat.completion_create_params import CompletionCreateParamsBase
        from openai.types.shared_params import ResponseFormatJSONSchema
        from openai.types.shared_params.function_definition import FunctionDefinition
        from openai.types.shared_params.response_format_json_schema import JSONSchema

        openai_messages = []
        for message in messages:
            openai_message = self._to_openai_chat_completion_message_param(message)
            if openai_message is not None:
                openai_messages.append(openai_message)

        params = CompletionCreateParamsBase(
            messages=openai_messages,
            model=self.model_name,
        )

        if tools:
            if tc := tools.tool_choice:
                if tc.type == "none":
                    params["tool_choice"] = "none"
                elif tc.type == "zero_or_more":
                    params["tool_choice"] = "auto"
                elif tc.type == "one_or_more":
                    params["tool_choice"] = "required"
                elif tc.type == "specific_function":
                    params["tool_choice"] = {
                        "type": "function",
                        "function": {"name": tc.function_name},
                    }
                else:
                    assert_never(tc.type)
            if tools.disable_parallel_tool_calls:
                params["parallel_tool_calls"] = False
            if dt := tools.tools:
                tool_list: list[ChatCompletionFunctionToolParam] = []
                for tool in dt:
                    if tool.type == "raw":
                        continue
                    assert tool.type == "function"
                    f = tool.function
                    fn_def = FunctionDefinition(
                        name=f.name,
                        parameters=f.parameters if f.parameters else {},
                        strict=f.strict if isinstance(f.strict, bool) else None,
                    )
                    if f.description:
                        fn_def["description"] = f.description
                    tool_list.append(
                        ChatCompletionFunctionToolParam(type="function", function=fn_def)
                    )
                params["tools"] = tool_list

        if response_format:
            if response_format.type == "json_schema":
                js = response_format.json_schema
                json_schema: JSONSchema = {"name": js.name}
                if js.description:
                    json_schema["description"] = js.description
                if js.schema_:
                    json_schema["schema"] = js.schema_
                if isinstance(js.strict, bool):
                    json_schema["strict"] = js.strict
                params["response_format"] = ResponseFormatJSONSchema(
                    type="json_schema", json_schema=json_schema
                )
            elif TYPE_CHECKING:
                assert_never(response_format.type)

        extra_body: dict[str, Any] | None = None

        if invocation_parameters:
            if isinstance(invocation_parameters.openai.temperature, float):
                params["temperature"] = invocation_parameters.openai.temperature
            if isinstance(invocation_parameters.openai.max_completion_tokens, int):
                params["max_completion_tokens"] = invocation_parameters.openai.max_completion_tokens
            if isinstance(invocation_parameters.openai.max_tokens, int):
                params["max_completion_tokens"] = invocation_parameters.openai.max_tokens
            if isinstance(invocation_parameters.openai.frequency_penalty, float):
                params["frequency_penalty"] = invocation_parameters.openai.frequency_penalty
            if isinstance(invocation_parameters.openai.presence_penalty, float):
                params["presence_penalty"] = invocation_parameters.openai.presence_penalty
            if isinstance(invocation_parameters.openai.top_p, float):
                params["top_p"] = invocation_parameters.openai.top_p
            if isinstance(invocation_parameters.openai.seed, int):
                params["seed"] = invocation_parameters.openai.seed
            if isinstance(invocation_parameters.openai.stop, list):
                params["stop"] = invocation_parameters.openai.stop
            if invocation_parameters.openai.reasoning_effort:
                params["reasoning_effort"] = invocation_parameters.openai.reasoning_effort
            if isinstance(invocation_parameters.openai.extra_body, dict):
                extra_body = invocation_parameters.openai.extra_body

        if tool_params := params.get("tools"):
            for i, tool_param in enumerate(tool_params):
                span.set_attribute(f"llm.tools.{i}.tool.json_schema", safe_json_dumps(tool_param))
        input_value = dict(params)
        if extra_body:
            input_value["extra_body"] = extra_body
        span.set_attribute(SpanAttributes.INPUT_VALUE, safe_json_dumps(input_value))
        span.set_attribute(SpanAttributes.INPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
        input_value.pop("messages", None)
        input_value.pop("model", None)
        input_value.pop("tools", None)
        span.set_attribute(SpanAttributes.LLM_INVOCATION_PARAMETERS, safe_json_dumps(input_value))

        return params, extra_body

    async def _openai_chat_completion_create_stream(
        self,
        *,
        client: AsyncOpenAI,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptOpenAIInvocationParameters | None = None,
        span: OTelSpan,
    ) -> AsyncStream[OpenAIChatCompletionChunk]:
        from openai.types.chat import ChatCompletionStreamOptionsParam

        params, extra_body = self._openai_chat_completion_build_params(
            messages=messages,
            tools=tools,
            response_format=response_format,
            invocation_parameters=invocation_parameters,
            span=span,
        )
        params["stream_options"] = ChatCompletionStreamOptionsParam(include_usage=True)

        chat_completion_stream = await client.chat.completions.create(
            **params,
            extra_body=extra_body,
            stream=True,
        )
        return chat_completion_stream

    async def _openai_chat_completion_create_non_stream(
        self,
        *,
        client: AsyncOpenAI,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptOpenAIInvocationParameters | None = None,
        span: OTelSpan,
    ) -> "ChatCompletion":
        from openai.types.chat import ChatCompletion

        params, extra_body = self._openai_chat_completion_build_params(
            messages=messages,
            tools=tools,
            response_format=response_format,
            invocation_parameters=invocation_parameters,
            span=span,
        )
        result = await client.chat.completions.create(
            **params,
            extra_body=extra_body,
            stream=False,
        )
        assert isinstance(result, ChatCompletion)
        return result

    @staticmethod
    def _chunks_from_openai_chat_completion(
        completion: "ChatCompletion",
    ) -> Iterator[ChatCompletionChunk]:
        from openai.types.chat import ChatCompletion

        assert isinstance(completion, ChatCompletion)
        if not completion.choices:
            return
        choice = completion.choices[0]
        msg = choice.message
        if msg.content is not None:
            if isinstance(msg.content, str):
                yield TextChunk(content=msg.content)
            else:
                for part in msg.content:
                    if part.type == "text" and part.text:
                        yield TextChunk(content=part.text)
        if msg.tool_calls:
            for tc in msg.tool_calls:
                if tc.type == "function":
                    yield ToolCallChunk(
                        id=tc.id,
                        function=FunctionCallChunk(
                            name=tc.function.name,
                            arguments=tc.function.arguments or "",
                        ),
                    )
                elif tc.type == "custom":
                    pass
                elif TYPE_CHECKING:
                    assert_never(tc.type)

    def _openai_response_build_params(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptOpenAIInvocationParameters | None = None,
        span: OTelSpan,
    ) -> tuple[Any, dict[str, Any] | None]:
        from openai.types.responses.function_tool_param import FunctionToolParam
        from openai.types.responses.response_create_params import ResponseCreateParamsBase
        from openai.types.responses.response_format_text_json_schema_config_param import (
            ResponseFormatTextJSONSchemaConfigParam,
        )
        from openai.types.responses.response_text_config_param import (
            ResponseTextConfigParam,
        )
        from openai.types.responses.tool_choice_function_param import ToolChoiceFunctionParam
        from openai.types.responses.tool_param import ToolParam
        from openai.types.shared_params.reasoning import Reasoning

        params = ResponseCreateParamsBase(
            input=self._to_openai_response_input_item_param(messages),
            model=self.model_name,
        )

        if tools:
            if tc := tools.tool_choice:
                if tc.type == "none":
                    params["tool_choice"] = "none"
                elif tc.type == "zero_or_more":
                    params["tool_choice"] = "auto"
                elif tc.type == "one_or_more":
                    params["tool_choice"] = "required"
                elif tc.type == "specific_function":
                    params["tool_choice"] = ToolChoiceFunctionParam(
                        type="function",
                        name=tc.function_name,
                    )
                else:
                    assert_never(tc.type)
            if tools.disable_parallel_tool_calls:
                params["parallel_tool_calls"] = False
            if tools.tools:
                resp_tool_list: list[ToolParam] = []
                for tool in tools.tools:
                    if tool.type == "raw":
                        resp_tool_list.append(cast(ToolParam, tool.raw))
                        continue
                    assert tool.type == "function"
                    f = tool.function
                    t = FunctionToolParam(
                        type="function",
                        name=f.name,
                        parameters=f.parameters if f.parameters else None,
                        strict=f.strict if isinstance(f.strict, bool) else None,
                    )
                    if f.description:
                        t["description"] = f.description
                    resp_tool_list.append(t)
                params["tools"] = resp_tool_list

        if response_format:
            if response_format.type == "json_schema":
                js = response_format.json_schema
                fmt = ResponseFormatTextJSONSchemaConfigParam(
                    type="json_schema",
                    name=js.name,
                    schema=js.schema_ if js.schema_ else {},
                )
                if js.description:
                    fmt["description"] = js.description
                if isinstance(js.strict, bool):
                    fmt["strict"] = js.strict
                params["text"] = ResponseTextConfigParam(format=fmt)
            elif TYPE_CHECKING:
                assert_never(response_format.type)

        extra_body: dict[str, Any] | None = None
        reasoning: Reasoning = Reasoning()
        if invocation_parameters:
            if isinstance(invocation_parameters.openai.temperature, float):
                params["temperature"] = invocation_parameters.openai.temperature
            if isinstance(invocation_parameters.openai.max_completion_tokens, int):
                params["max_output_tokens"] = invocation_parameters.openai.max_completion_tokens
            if isinstance(invocation_parameters.openai.top_p, float):
                params["top_p"] = invocation_parameters.openai.top_p
            if invocation_parameters.openai.reasoning_effort:
                reasoning["effort"] = invocation_parameters.openai.reasoning_effort
            if isinstance(invocation_parameters.openai.extra_body, dict):
                extra_body = invocation_parameters.openai.extra_body
        if reasoning:
            params["reasoning"] = reasoning
        if tool_params := params.get("tools"):
            for i, tool_param in enumerate(tool_params):
                span.set_attribute(f"llm.tools.{i}.tool.json_schema", safe_json_dumps(tool_param))
        input_value = dict(params)
        if extra_body:
            input_value["extra_body"] = extra_body
        span.set_attribute(SpanAttributes.INPUT_VALUE, safe_json_dumps(input_value))
        span.set_attribute(SpanAttributes.INPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
        input_value.pop("input", None)
        input_value.pop("model", None)
        input_value.pop("tools", None)
        span.set_attribute(SpanAttributes.LLM_INVOCATION_PARAMETERS, safe_json_dumps(input_value))

        return params, extra_body

    def _to_openai_response_stream_manager(
        self,
        *,
        client: AsyncOpenAI,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptOpenAIInvocationParameters | None = None,
        span: OTelSpan,
    ) -> AsyncResponseStreamManager[Any]:
        params, extra_body = self._openai_response_build_params(
            messages=messages,
            tools=tools,
            response_format=response_format,
            invocation_parameters=invocation_parameters,
            span=span,
        )
        return client.responses.stream(
            **params,
            extra_body=extra_body,
        )

    async def _chat_completion_create(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptInvocationParameters | None = None,
        span: OTelSpan,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]:
        if invocation_parameters is not None and not isinstance(
            invocation_parameters, PromptOpenAIInvocationParameters
        ):
            raise ValueError("invocation_parameters must be a PromptOpenAIInvocationParameters")
        text_chunks: list[TextChunk] = []
        tool_call_chunks: defaultdict[ToolCallID, list[ToolCallChunk]] = defaultdict(list)
        if not stream_model_output:
            async with AsyncExitStack() as stack:
                client = await stack.enter_async_context(self._client_factory())
                client._client = _HttpxClient(client._client, span=span, base_url=client.base_url)
                completion = await self._openai_chat_completion_create_non_stream(
                    client=client,
                    messages=messages,
                    tools=tools,
                    response_format=response_format,
                    invocation_parameters=invocation_parameters,
                    span=span,
                )
                self._record_response_model_name(span, getattr(completion, "model", None))
                if completion.usage is not None:
                    span.set_attributes(dict(self._llm_token_counts(completion.usage)))
                span.set_attribute(OUTPUT_VALUE, completion.model_dump_json(exclude_none=True))
                span.set_attribute(OUTPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
                for chunk in self._chunks_from_openai_chat_completion(completion):
                    if isinstance(chunk, TextChunk):
                        text_chunks.append(chunk)
                    elif isinstance(chunk, ToolCallChunk):
                        tool_call_chunks[chunk.id].append(chunk)
                    yield chunk
            if text_chunks or tool_call_chunks:
                span.set_attributes(dict(_llm_output_messages(text_chunks, tool_call_chunks)))
            return

        tool_call_ids: dict[int, str] = {}
        token_usage: CompletionUsage | None = None
        response_model: str | None = None
        async with AsyncExitStack() as stack:
            client = await stack.enter_async_context(self._client_factory())
            client._client = _HttpxClient(client._client, span=span, base_url=client.base_url)
            openai_stream = await self._openai_chat_completion_create_stream(
                client=client,
                messages=messages,
                tools=tools,
                response_format=response_format,
                invocation_parameters=invocation_parameters,
                span=span,
            )
            async for oai_chunk in openai_stream:
                if (
                    isinstance(chunk_model := getattr(oai_chunk, "model", None), str)
                    and (chunk_model := chunk_model.strip())
                    and chunk_model != response_model
                ):
                    response_model = chunk_model
                    self._record_response_model_name(span, response_model)
                if (usage := oai_chunk.usage) is not None:
                    token_usage = usage
                if not oai_chunk.choices:
                    # for Azure, initial chunk contains the content filter
                    continue
                choice = oai_chunk.choices[0]
                delta = choice.delta
                if isinstance(chunk_content := delta.content, str):
                    tc = TextChunk(content=chunk_content)
                    text_chunks.append(tc)
                    yield tc
                if (tool_calls := delta.tool_calls) is not None:
                    for tool_call_index, tool_call in enumerate(tool_calls):
                        tool_call_id = (
                            tool_call.id
                            if tool_call.id is not None
                            else tool_call_ids[tool_call_index]
                        )
                        tool_call_ids[tool_call_index] = tool_call_id
                        if (function := tool_call.function) is not None:
                            tcc = ToolCallChunk(
                                id=tool_call_id,
                                function=FunctionCallChunk(
                                    name=function.name or "",
                                    arguments=function.arguments or "",
                                ),
                            )
                            tool_call_chunks[tcc.id].append(tcc)
                            yield tcc

            if token_usage is not None:
                span.set_attributes(dict(self._llm_token_counts(token_usage)))
        if text_chunks or tool_call_chunks:
            span.set_attributes(dict(_llm_output_messages(text_chunks, tool_call_chunks)))
            if output_attrs := _output_attributes(text_chunks, tool_call_chunks):
                span.set_attributes(output_attrs)

    @staticmethod
    def _to_openai_response_input_item_param(
        messages: Sequence[PlaygroundMessage],
    ) -> list["ResponseInputItemParam"]:
        from openai.types.responses.easy_input_message_param import EasyInputMessageParam
        from openai.types.responses.response_function_tool_call_param import (
            ResponseFunctionToolCallParam,
        )
        from openai.types.responses.response_input_item_param import FunctionCallOutput

        result: list["ResponseInputItemParam"] = []
        for message in messages:
            role = message["role"]
            content = message["content"] or ""
            if role is ChatCompletionMessageRole.USER:
                result.append(
                    EasyInputMessageParam(
                        role="user",
                        content=content,
                        type="message",
                    )
                )
            elif role is ChatCompletionMessageRole.SYSTEM:
                result.append(
                    EasyInputMessageParam(
                        role="system",
                        content=content,
                        type="message",
                    )
                )
            elif role is ChatCompletionMessageRole.AI:
                result.append(
                    EasyInputMessageParam(
                        role="assistant",
                        content=content,
                        type="message",
                    )
                )
                tool_calls = message.get("tool_calls")
                if tool_calls:
                    for tc in tool_calls:
                        fn = tc["function"]
                        result.append(
                            ResponseFunctionToolCallParam(
                                call_id=tc["id"],
                                name=fn["name"],
                                arguments=safe_json_dumps(fn["arguments"]),
                                type="function_call",
                            )
                        )
            elif role is ChatCompletionMessageRole.TOOL:
                tool_call_id = message.get("tool_call_id")
                if tool_call_id is not None:
                    result.append(
                        FunctionCallOutput(
                            call_id=tool_call_id,
                            output=content,
                            type="function_call_output",
                        )
                    )
            else:
                assert_never(role)
        return result

    @staticmethod
    def _chunks_from_openai_responses_response(resp: "Response") -> Iterator[ChatCompletionChunk]:
        for item in resp.output or []:
            if item.type == "message":
                for block in item.content or []:
                    if block.type == "output_text":
                        yield TextChunk(content=block.text)
            elif item.type == "function_call":
                yield ToolCallChunk(
                    id=item.call_id,
                    function=FunctionCallChunk(
                        name=item.name,
                        arguments=item.arguments or "",
                    ),
                )
            elif item.type == "custom_tool_call":
                yield ToolCallChunk(
                    id=item.call_id,
                    function=FunctionCallChunk(
                        name=item.name,
                        arguments=item.input or "",
                    ),
                )

    async def _responses_create(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptOpenAIInvocationParameters | None = None,
        span: OTelSpan,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]:
        """
        OpenAI Responses API (responses.create) streaming. Yields TextChunk and
        ToolCallChunk; sets span attributes from the completed response at the end.
        """
        text_chunks: list[TextChunk] = []
        tool_call_chunks: defaultdict[ToolCallID, list[ToolCallChunk]] = defaultdict(list)
        completed_response: Optional["Response"] = None
        if not stream_model_output:
            async with AsyncExitStack() as stack:
                client = await stack.enter_async_context(self._client_factory())
                client._client = _HttpxClient(client._client, span=span, base_url=client.base_url)
                params, extra_body = self._openai_response_build_params(
                    messages=messages,
                    tools=tools,
                    response_format=response_format,
                    invocation_parameters=invocation_parameters,
                    span=span,
                )
                resp = await client.responses.create(**params, extra_body=extra_body)
                completed_response = resp
                for chunk in self._chunks_from_openai_responses_response(resp):
                    if isinstance(chunk, TextChunk):
                        text_chunks.append(chunk)
                    elif isinstance(chunk, ToolCallChunk):
                        tool_call_chunks[chunk.id].append(chunk)
                    yield chunk
            if completed_response is not None:
                span.set_attribute(
                    OUTPUT_VALUE, completed_response.model_dump_json(exclude_none=True)
                )
                span.set_attribute(OUTPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
                span.set_attributes(
                    dict(_ResponsesApiAttributes._get_attributes_from_response(completed_response))
                )
                self._record_response_model_name(span, getattr(completed_response, "model", None))
            elif text_chunks or tool_call_chunks:
                span.set_attributes(dict(_llm_output_messages(text_chunks, tool_call_chunks)))
            return

        async with AsyncExitStack() as stack:
            client = await stack.enter_async_context(self._client_factory())
            client._client = _HttpxClient(client._client, span=span, base_url=client.base_url)
            stream_manager = self._to_openai_response_stream_manager(
                client=client,
                messages=messages,
                tools=tools,
                response_format=response_format,
                invocation_parameters=invocation_parameters,
                span=span,
            )
            event_stream = await stack.enter_async_context(stream_manager)
            async for event in event_stream:
                if event.type == "response.output_text.delta":
                    delta = event.delta
                    if delta and isinstance(delta, str):
                        tc = TextChunk(content=delta)
                        text_chunks.append(tc)
                        yield tc
                elif event.type == "response.output_text.done":
                    pass
                elif event.type == "response.output_item.added":
                    pass
                elif event.type == "response.output_item.done":
                    item = event.item
                    if item.type == "function_call":
                        tcc = ToolCallChunk(
                            id=item.call_id,
                            function=FunctionCallChunk(
                                name=item.name,
                                arguments=item.arguments,
                            ),
                        )
                        tool_call_chunks[tcc.id].append(tcc)
                        yield tcc
                    elif item.type == "custom_tool_call":
                        tcc = ToolCallChunk(
                            id=item.call_id,
                            function=FunctionCallChunk(
                                name=item.name,
                                arguments=item.input,
                            ),
                        )
                        tool_call_chunks[tcc.id].append(tcc)
                        yield tcc
                    elif item.type == "message":
                        pass
                    elif item.type == "file_search_call":
                        pass
                    elif item.type == "web_search_call":
                        pass
                    elif item.type == "computer_call":
                        pass
                    elif item.type == "reasoning":
                        pass
                    elif item.type == "compaction":
                        pass
                    elif item.type == "image_generation_call":
                        pass
                    elif item.type == "code_interpreter_call":
                        pass
                    elif item.type == "local_shell_call":
                        pass
                    elif item.type == "shell_call":
                        pass
                    elif item.type == "shell_call_output":
                        pass
                    elif item.type == "apply_patch_call":
                        pass
                    elif item.type == "apply_patch_call_output":
                        pass
                    elif item.type == "mcp_call":
                        pass
                    elif item.type == "mcp_list_tools":
                        pass
                    elif item.type == "mcp_approval_request":
                        pass
                    elif item.type == "tool_search_call":
                        pass
                    elif item.type == "tool_search_output":
                        pass
                    elif item.type == "function_call_output":
                        pass
                    elif item.type == "computer_call_output":
                        pass
                    elif item.type == "local_shell_call_output":
                        pass
                    elif item.type == "mcp_approval_response":
                        pass
                    elif item.type == "custom_tool_call_output":
                        pass
                    elif item.type == "additional_tools":
                        pass
                    elif item.type == "program":
                        pass
                    elif item.type == "program_output":
                        pass
                    elif TYPE_CHECKING:
                        assert_never(item.type)
                elif event.type == "response.completed":
                    completed_response = event.response
                elif event.type == "response.failed":
                    resp = event.response
                    msg = "OpenAI Responses API request failed"
                    if (err := resp.error) is not None:
                        msg = err.message
                        if err.code:
                            msg = f"{msg} (code: {err.code})"
                    raise RuntimeError(msg)
                elif event.type == "response.incomplete":
                    resp = event.response
                    msg = "OpenAI Responses API request incomplete"
                    if (err := resp.error) is not None:
                        msg = err.message
                    raise RuntimeError(msg)
                elif event.type == "error":
                    msg = event.message
                    if event.code:
                        msg = f"{msg} (code: {event.code})"
                    if event.param:
                        msg = f"{msg} (param: {event.param})"
                    raise RuntimeError(msg)
                elif event.type == "response.audio.delta":
                    pass
                elif event.type == "response.audio.done":
                    pass
                elif event.type == "response.audio.transcript.delta":
                    pass
                elif event.type == "response.audio.transcript.done":
                    pass
                elif event.type == "response.code_interpreter_call_code.delta":
                    pass
                elif event.type == "response.code_interpreter_call_code.done":
                    pass
                elif event.type == "response.code_interpreter_call.completed":
                    pass
                elif event.type == "response.code_interpreter_call.in_progress":
                    pass
                elif event.type == "response.code_interpreter_call.interpreting":
                    pass
                elif event.type == "response.content_part.added":
                    pass
                elif event.type == "response.content_part.done":
                    pass
                elif event.type == "response.created":
                    self._record_response_model_name(span, getattr(event.response, "model", None))
                elif event.type == "response.file_search_call.completed":
                    pass
                elif event.type == "response.file_search_call.in_progress":
                    pass
                elif event.type == "response.file_search_call.searching":
                    pass
                elif event.type == "response.function_call_arguments.delta":
                    pass
                elif event.type == "response.function_call_arguments.done":
                    pass
                elif event.type == "response.custom_tool_call_input.done":
                    pass
                elif event.type == "response.in_progress":
                    pass
                elif event.type == "response.reasoning_summary_part.added":
                    pass
                elif event.type == "response.reasoning_summary_part.done":
                    pass
                elif event.type == "response.reasoning_summary_text.delta":
                    pass
                elif event.type == "response.reasoning_summary_text.done":
                    pass
                elif event.type == "response.reasoning_text.delta":
                    pass
                elif event.type == "response.reasoning_text.done":
                    pass
                elif event.type == "response.refusal.delta":
                    pass
                elif event.type == "response.refusal.done":
                    pass
                elif event.type == "response.web_search_call.completed":
                    pass
                elif event.type == "response.web_search_call.in_progress":
                    pass
                elif event.type == "response.web_search_call.searching":
                    pass
                elif event.type == "response.image_generation_call.completed":
                    pass
                elif event.type == "response.image_generation_call.generating":
                    pass
                elif event.type == "response.image_generation_call.in_progress":
                    pass
                elif event.type == "response.image_generation_call.partial_image":
                    pass
                elif event.type == "response.mcp_call_arguments.delta":
                    pass
                elif event.type == "response.mcp_call_arguments.done":
                    pass
                elif event.type == "response.mcp_call.completed":
                    pass
                elif event.type == "response.mcp_call.failed":
                    pass
                elif event.type == "response.mcp_call.in_progress":
                    pass
                elif event.type == "response.mcp_list_tools.completed":
                    pass
                elif event.type == "response.mcp_list_tools.failed":
                    pass
                elif event.type == "response.mcp_list_tools.in_progress":
                    pass
                elif event.type == "response.output_text.annotation.added":
                    pass
                elif event.type == "response.queued":
                    pass
                elif event.type == "response.custom_tool_call_input.delta":
                    pass
                elif event.type == "response.shell_call_command.added":
                    pass
                elif event.type == "response.shell_call_command.delta":
                    pass
                elif event.type == "response.shell_call_command.done":
                    pass
                elif event.type == "response.shell_call_output_content.delta":
                    pass
                elif event.type == "response.shell_call_output_content.done":
                    pass
                elif event.type == "response.compaction.compacting":
                    pass
                elif TYPE_CHECKING:
                    assert_never(event.type)

        if completed_response is not None:
            span.set_attribute(OUTPUT_VALUE, completed_response.model_dump_json(exclude_none=True))
            span.set_attribute(OUTPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
            span.set_attributes(
                dict(_ResponsesApiAttributes._get_attributes_from_response(completed_response))
            )
            self._record_response_model_name(span, getattr(completed_response, "model", None))
        elif text_chunks or tool_call_chunks:
            span.set_attributes(dict(_llm_output_messages(text_chunks, tool_call_chunks)))

    def _to_openai_chat_completion_message_param(
        self,
        message: PlaygroundMessage,
    ) -> Optional["ChatCompletionMessageParam"]:
        from openai.types.chat import (
            ChatCompletionAssistantMessageParam,
            ChatCompletionMessageToolCallParam,
            ChatCompletionSystemMessageParam,
            ChatCompletionToolMessageParam,
            ChatCompletionUserMessageParam,
        )
        from openai.types.chat.chat_completion_message_function_tool_call_param import Function

        role = message["role"]
        content = message["content"]
        tool_call_id = message.get("tool_call_id")
        tool_calls = message.get("tool_calls")

        if role is ChatCompletionMessageRole.USER:
            return ChatCompletionUserMessageParam(
                content=content,
                role="user",
            )
        if role is ChatCompletionMessageRole.SYSTEM:
            return ChatCompletionSystemMessageParam(
                content=content,
                role="system",
            )
        if role is ChatCompletionMessageRole.AI:
            if tool_calls is None:
                return ChatCompletionAssistantMessageParam(
                    content=content,
                    role="assistant",
                )
            else:
                return ChatCompletionAssistantMessageParam(
                    content=content,
                    role="assistant",
                    tool_calls=[
                        ChatCompletionMessageToolCallParam(
                            type="function",
                            id=tool_call["id"],
                            function=Function(
                                name=tool_call["function"]["name"],
                                arguments=safe_json_dumps(tool_call["function"]["arguments"]),
                            ),
                        )
                        for tool_call in tool_calls
                    ],
                )
        if role is ChatCompletionMessageRole.TOOL:
            if tool_call_id is None:
                raise ValueError("tool_call_id is required for tool messages")
            return ChatCompletionToolMessageParam(
                content=content,
                role="tool",
                tool_call_id=tool_call_id,
            )
        assert_never(role)

    @staticmethod
    def _llm_token_counts(usage: "CompletionUsage") -> Iterator[tuple[str, Any]]:
        yield LLM_TOKEN_COUNT_PROMPT, usage.prompt_tokens
        yield LLM_TOKEN_COUNT_COMPLETION, usage.completion_tokens
        yield LLM_TOKEN_COUNT_TOTAL, usage.total_tokens

        if hasattr(usage, "prompt_tokens_details") and usage.prompt_tokens_details is not None:
            prompt_details = usage.prompt_tokens_details
            if (
                hasattr(prompt_details, "cached_tokens")
                and prompt_details.cached_tokens is not None
            ):
                yield LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ, prompt_details.cached_tokens
            if hasattr(prompt_details, "audio_tokens") and prompt_details.audio_tokens is not None:
                yield LLM_TOKEN_COUNT_PROMPT_DETAILS_AUDIO, prompt_details.audio_tokens

        if (
            hasattr(usage, "completion_tokens_details")
            and usage.completion_tokens_details is not None
        ):
            completion_details = usage.completion_tokens_details
            if (
                hasattr(completion_details, "reasoning_tokens")
                and completion_details.reasoning_tokens is not None
            ):
                yield (
                    LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING,
                    completion_details.reasoning_tokens,
                )
            if (
                hasattr(completion_details, "audio_tokens")
                and completion_details.audio_tokens is not None
            ):
                yield LLM_TOKEN_COUNT_COMPLETION_DETAILS_AUDIO, completion_details.audio_tokens


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.DEEPSEEK,
    model_names=[
        PROVIDER_DEFAULT,
        "deepseek-flash",
        "deepseek-v4-pro",
    ],
)
class DeepSeekClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.XAI,
    model_names=[
        PROVIDER_DEFAULT,
        "grok-4.7",
        "grok-4.6",
        "grok-4.5",
        "grok-4.3",
        "grok-4.20",
        "grok-4.20-non-reasoning",
        "grok-3",
        "grok-3-fast",
        "grok-3-mini",
        "grok-3-mini-fast",
        "grok-2-1212",
        "grok-2-vision-1212",
    ],
)
class XAIClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.OLLAMA,
    model_names=[
        PROVIDER_DEFAULT,
        "llama3.3",
        "llama3.2",
        "llama3.1",
        "llama3",
        "llama2",
        "mistral",
        "mixtral",
        "codellama",
        "phi3",
        "qwen2.5",
        "gemma2",
    ],
)
class OllamaClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.CEREBRAS,
    model_names=[
        PROVIDER_DEFAULT,
        "qwen-3.8-27b",
        "gpt-oss-120b",
    ],
)
class CerebrasClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.FIREWORKS,
    model_names=[
        PROVIDER_DEFAULT,
        "accounts/fireworks/models/deepseek-v4p1-flash",
        "accounts/fireworks/models/kimi-k3p1-pro",
        "accounts/fireworks/models/kimi-k3",
        "accounts/fireworks/models/glm-5p3",
        "accounts/fireworks/models/glm-5p3-flash",
        "accounts/fireworks/models/qwen4-max",
        "accounts/fireworks/models/qwen3p8-max",
        "accounts/fireworks/models/minimax-m4",
        "accounts/fireworks/models/minimax-m3p1-flash",
        "accounts/fireworks/models/minimax-m3",
        "accounts/fireworks/models/muse-spark-open",
        "accounts/fireworks/models/nemotron-3-ultra-nvfp4",
        "accounts/fireworks/models/nemotron-lightning-3p5-30b-a3b",
        "accounts/fireworks/models/hy4-flash",
        "accounts/fireworks/models/inkling-2-small",
        "accounts/fireworks/models/inkling-2-mini",
        "accounts/fireworks/models/ultramarine-1-flash",
        "accounts/fireworks/models/ultramarine-1-flash-us",
        "accounts/fireworks/models/ember-1",
    ],
)
class FireworksClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.GROQ,
    model_names=[
        PROVIDER_DEFAULT,
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
    ],
)
class GroqClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.MOONSHOT,
    model_names=[
        PROVIDER_DEFAULT,
        "kimi-k3.1-pro",
        "kimi-k3.1-pro-highspeed",
        "kimi-k3",
        "kimi-k2.7-code",
        "kimi-k2.6",
        "kimi-k2-turbo-preview",
        "kimi-k2-thinking-turbo",
        "kimi-k2-thinking",
    ],
)
class MoonshotClient(OpenAICompatibleClient):
    pass


MINIMAX_MODEL_NAMES = ("MiniMax-M3.1-Flash", "MiniMax-M4", "MiniMax-M4-Highspeed", "MiniMax-M3")


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.MINIMAX,
    model_names=[
        PROVIDER_DEFAULT,
        *MINIMAX_MODEL_NAMES,
    ],
)
class MiniMaxClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.PERPLEXITY,
    model_names=[
        PROVIDER_DEFAULT,
        "sonar-pro",
        "sonar-reasoning-pro",
        "sonar",
        "sonar-deep-research",
    ],
)
class PerplexityClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.TOGETHER,
    model_names=[
        PROVIDER_DEFAULT,
        "MiniMaxAI/MiniMax-M3.1-Flash",
        "meta-models/Muse-Glimmer-30B",
        "meta-models/Muse-Spark-Open-816B-A42B",
        "nvidia/NVIDIA-Nemotron-3.5-Super-VL",
        "Prism-ML/Ternary-Bonsai-27B",
        "Qwen/Qwen3.5-9B",
        "elorian-labs/glimpse-1.0",
        "tencent/Hy4",
        "thinkingmachines/Inkling-2-Small",
        "zai-org/GLM-5.2",
        "deepseek-ai/DeepSeek-V4.1-Flash-1214-fast",
        "deepseek-ai/DeepSeek-V4.1-Flash-1214-spot",
        "deepseek-ai/DeepSeek-V4.1-Flash-1017-fast",
        "deepseek-ai/DeepSeek-V4.1-Flash-1017-spot",
        "stepfun-ai/Step-5",
        "moonshotai/Kimi-K3.1-Pro",
        "moonshotai/Kimi-K3",
        "deepseek-ai/DeepSeek-V4.1-Flash",
        "zai-org/GLM-5.3",
        "zai-org/GLM-5.3-Flash",
    ],
)
class TogetherClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.ZAI,
    model_names=[
        PROVIDER_DEFAULT,
        "glm-5.4",
        "glm-5.3",
        "glm-5.3-flashx",
        "glm-5.3-flash",
        "glm-5.2",
        "glm-5.1",
        "glm-5",
        "glm-4.7",
        "glm-4.6",
        "glm-4.5",
        "glm-4.5-air",
    ],
)
class ZAIClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.META,
    model_names=[
        PROVIDER_DEFAULT,
        "muse-wonder-1.0",
        "muse-ember-1.1",
        "muse-ember-1.0",
        "muse-spark-1.3",
        "muse-spark-1.2",
        "muse-spark-1.1",
    ],
)
class MetaClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.OPENROUTER,
    model_names=[
        PROVIDER_DEFAULT,
        "openai/gpt-5.2",
        "openai/gpt-5.6-sol",
        "anthropic/claude-sonnet-5.6",
        "anthropic/claude-opus-5.6",
        "google/gemini-3.1-pro-preview",
        "google/gemini-3.5-flash",
        "meta-llama/llama-4-maverick",
        "deepseek/deepseek-v3.2",
    ],
)
class OpenRouterClient(OpenAICompatibleClient):
    pass


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.AWS,
    model_names=[
        PROVIDER_DEFAULT,
        "anthropic.claude-fable-5-2",
        "anthropic.claude-fable-5-1",
        "anthropic.claude-fable-5",
        "anthropic.claude-opus-5-6",
        "anthropic.claude-opus-5-5",
        "anthropic.claude-opus-5",
        "anthropic.claude-opus-4-8",
        "anthropic.claude-opus-4-7",
        "anthropic.claude-sonnet-5-6",
        "anthropic.claude-sonnet-5-5",
        "anthropic.claude-sonnet-5",
        "anthropic.claude-haiku-5-5",
        "anthropic.claude-opus-4-6-v1",
        "anthropic.claude-sonnet-4-6",
        "anthropic.claude-opus-4-5-20251101-v1:0",
        "anthropic.claude-sonnet-4-5-20250929-v1:0",
        "anthropic.claude-haiku-4-5-20251001-v1:0",
        "anthropic.claude-opus-4-20250514-v1:0",
        "openai.gpt-6.3-astra",
        "openai.gpt-6.2-astra",
        "openai.gpt-6.2-sol",
        "openai.gpt-6.1-terra",
        "openai.gpt-6.1-sol",
        "openai.gpt-6-astra",
        "openai.gpt-6-sol",
        "openai.gpt-6-luna",
        "openai.gpt-5.6-sol",
        "openai.gpt-5.6-terra",
        "openai.gpt-5.6-luna",
        "openai.gpt-5.5",
        "openai.gpt-5.4",
        "openai.gpt-oss-120b-1:0",
        "openai.gpt-oss-20b-1:0",
        "xai.grok-4.7",
        "xai.grok-4.6",
        "zai.glm-5.4",
        "zai.glm-5.3",
        "zai.glm-5",
        "zai.glm-4.7",
        "zai.glm-4.7-flash",
        "moonshotai.kimi-k3.1",
        "moonshotai.kimi-k3",
        "moonshotai.kimi-k2.5",
        "moonshot.kimi-k2-thinking",
        "amazon.ergo-1.0",
        "amazon.nova-2-lite-v1:0",
        "deepseek.v3.2",
        "google.gemma-3-27b-it",
        "google.gemma-3-12b-it",
        "google.gemma-3-4b-it",
        "minimax.minimax-m2.5",
        "minimax.minimax-m2.1",
        "minimax.minimax-m2",
        "mistral.mistral-large-3-675b-instruct",
        "mistral.devstral-2-123b",
        "mistral.magistral-small-2509",
        "mistral.ministral-3-14b-instruct",
        "mistral.ministral-3-8b-instruct",
        "mistral.ministral-3-3b-instruct",
        "nvidia.nemotron-super-3-120b",
        "nvidia.nemotron-nano-3-30b",
        "nvidia.nemotron-nano-12b-v2",
        "nvidia.nemotron-nano-9b-v2",
        "qwen.qwen3-coder-next",
        "qwen.qwen3-next-80b-a3b",
        "qwen.qwen3-vl-235b-a22b",
        "qwen.qwen3-235b-a22b-2507-v1:0",
        "qwen.qwen3-coder-480b-a35b-v1:0",
        "qwen.qwen3-coder-30b-a3b-v1:0",
        "qwen.qwen3-32b-v1:0",
        "writer.palmyra-x5-v1:0",
        "writer.palmyra-x4-v1:0",
        "writer.palmyra-vision-7b",
        "amazon.titan-embed-text-v2:0",
        "amazon.nova-pro-v1:0",
        "amazon.nova-premier-v1:0:8k",
        "amazon.nova-premier-v1:0:20k",
        "amazon.nova-premier-v1:0:1000k",
        "amazon.nova-premier-v1:0:mm",
        "amazon.nova-premier-v1:0",
        "amazon.nova-lite-v1:0",
        "amazon.nova-micro-v1:0",
        "deepseek.r1-v1:0",
        "mistral.pixtral-large-2502-v1:0",
        "meta.llama3-1-8b-instruct-v1:0:128k",
        "meta.llama3-1-8b-instruct-v1:0",
        "meta.llama3-1-70b-instruct-v1:0:128k",
        "meta.llama3-1-70b-instruct-v1:0",
        "meta.llama3-3-70b-instruct-v1:0",
        "meta.llama4-scout-17b-instruct-v1:0",
        "meta.llama4-maverick-17b-instruct-v1:0",
    ],
)
class BedrockClient(ChatClient["BedrockRuntimeClient"]):
    @property
    def llm_system(self) -> str:
        return "aws"

    @property
    @override
    def supports_forced_tool_choice(self) -> bool:
        is_anthropic_model = "anthropic." in self.model_name.lower()
        return not is_anthropic_model or anthropic_model_supports_forced_tool_choice(
            self.model_name
        )

    # AWS Bedrock throttling error codes
    _THROTTLE_ERROR_CODES = frozenset(
        [
            "ThrottlingException",
            "TooManyRequestsException",
            "ServiceQuotaExceededException",
            "ProvisionedThroughputExceededException",
            "RequestLimitExceeded",
            "BandwidthLimitExceeded",
            "LimitExceededException",
        ]
    )
    _TRANSIENT_ERROR_CODES = frozenset(
        [
            "ServiceUnavailableException",
            "InternalServerException",
            "ModelNotReadyException",
            "RequestTimeout",
            "RequestTimeoutException",
        ]
    )

    def __init__(
        self,
        *,
        client_factory: ClientFactory["BedrockRuntimeClient"],
        model_name: str,
        provider: str = "aws",
    ) -> None:
        super().__init__(client_factory=client_factory, model_name=model_name, provider=provider)

    @classmethod
    @override
    def dependencies(cls) -> list[Dependency]:
        return [Dependency(name="aioboto3")]

    @override
    def is_rate_limit_error(self, e: Exception) -> bool:
        from botocore.exceptions import ClientError  # type: ignore[import-untyped]

        if isinstance(e, ClientError):
            error_code = e.response.get("Error", {}).get("Code", "")
            return error_code in self._THROTTLE_ERROR_CODES
        return False

    @override
    def is_transient_error(self, e: Exception) -> bool:
        from botocore.exceptions import (
            ClientError,
            ConnectionError,
            ConnectTimeoutError,
            HTTPClientError,
            ReadTimeoutError,
        )

        # Connection/timeout errors are transient
        if isinstance(e, (ConnectionError, ConnectTimeoutError, ReadTimeoutError, HTTPClientError)):
            return True

        if isinstance(e, ClientError):
            error_code = e.response.get("Error", {}).get("Code", "")
            if error_code in self._TRANSIENT_ERROR_CODES:
                return True
            # Also check HTTP status for 5xx
            status_code = e.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if status_code and 500 <= status_code < 600:
                return True
        return False

    @override
    def get_retry_after_seconds(self, e: Exception) -> Optional[float]:
        # AWS doesn't typically provide retry-after headers
        # Return None to use exponential backoff
        return None

    @override
    def get_rate_limit_key(self) -> Hashable:
        """Bedrock has per-model, per-region rate limits."""
        return (self._client_factory.rate_limit_key, self.model_name)

    async def _chat_completion_create(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptInvocationParameters | None = None,
        span: OTelSpan,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]:
        if invocation_parameters is not None and not isinstance(
            invocation_parameters, PromptAwsInvocationParameters
        ):
            raise ValueError("invocation_parameters must be a PromptAwsInvocationParameters")
        async for chunk in self._handle_converse_api(
            messages=messages,
            tools=tools,
            response_format=response_format,
            span=span,
            invocation_parameters=invocation_parameters,
            stream_model_output=stream_model_output,
        ):
            yield chunk

    def _converse_build_request(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptAwsInvocationParameters | None = None,
        span: OTelSpan,
    ) -> "ConverseStreamRequestTypeDef":
        from types_aiobotocore_bedrock_runtime.type_defs import (
            ConverseStreamRequestTypeDef,
            InferenceConfigurationTypeDef,
            JsonSchemaDefinitionTypeDef,
            OutputConfigTypeDef,
            OutputFormatStructureTypeDef,
            OutputFormatTypeDef,
            SpecificToolChoiceTypeDef,
            ToolChoiceTypeDef,
            ToolConfigurationTypeDef,
            ToolInputSchemaTypeDef,
            ToolSpecificationTypeDef,
            ToolTypeDef,
        )

        # messages are filled in once it is known whether a toolConfig is sent
        request = ConverseStreamRequestTypeDef(modelId=self.model_name, messages=[])

        system_prompt = self._extract_system_prompt(messages)
        if system_prompt:
            request["system"] = [{"text": system_prompt}]

        inference_config = InferenceConfigurationTypeDef()
        if invocation_parameters:
            if isinstance(invocation_parameters.aws.max_tokens, int):
                inference_config["maxTokens"] = invocation_parameters.aws.max_tokens
            if isinstance(invocation_parameters.aws.temperature, float):
                inference_config["temperature"] = invocation_parameters.aws.temperature
            if isinstance(invocation_parameters.aws.top_p, float):
                inference_config["topP"] = invocation_parameters.aws.top_p
            if isinstance(invocation_parameters.aws.stop_sequences, list):
                inference_config["stopSequences"] = invocation_parameters.aws.stop_sequences
        if inference_config:
            request["inferenceConfig"] = inference_config

        if tools:
            tool_list: list[ToolTypeDef] = []
            for tool in tools.tools:
                if tool.type == "raw":
                    tool_list.append(cast(ToolTypeDef, tool.raw))
                    continue
                assert tool.type == "function"
                fn = tool.function
                tool_spec = ToolSpecificationTypeDef(
                    name=fn.name,
                    inputSchema=ToolInputSchemaTypeDef(
                        json=fn.parameters if fn.parameters else {"type": "object"}
                    ),
                )
                if fn.description:
                    tool_spec["description"] = fn.description
                if isinstance(fn.strict, bool):
                    tool_spec["strict"] = fn.strict
                tool_list.append(ToolTypeDef(toolSpec=tool_spec))

            tool_config = ToolConfigurationTypeDef(tools=tool_list)

            # The Converse API has no disable-parallel-tool-use setting, so
            # tools.disable_parallel_tool_calls cannot be honored here.
            send_tools = True
            if tc := tools.tool_choice:
                if tc.type == "none":
                    # Converse has no "none" tool choice; withholding the
                    # tools entirely is the only way to prevent tool calls.
                    send_tools = False
                elif tc.type == "zero_or_more":
                    tool_config["toolChoice"] = ToolChoiceTypeDef(auto={})
                elif tc.type == "one_or_more":
                    tool_config["toolChoice"] = ToolChoiceTypeDef(any={})
                elif tc.type == "specific_function":
                    tool_config["toolChoice"] = ToolChoiceTypeDef(
                        tool=SpecificToolChoiceTypeDef(name=tc.function_name)
                    )
                elif TYPE_CHECKING:
                    assert_never(tc.type)

            if send_tools:
                request["toolConfig"] = tool_config

        # Converse rejects toolUse/toolResult blocks in a request without a toolConfig.
        request["messages"] = self._build_converse_messages(
            messages, tool_blocks_as_text="toolConfig" not in request
        )

        if response_format:
            json_schema = JsonSchemaDefinitionTypeDef(
                schema=safe_json_dumps(response_format.json_schema.schema_ or {}),
            )
            if response_format.json_schema.name:
                json_schema["name"] = response_format.json_schema.name
            if response_format.json_schema.description:
                json_schema["description"] = response_format.json_schema.description
            request["outputConfig"] = OutputConfigTypeDef(
                textFormat=OutputFormatTypeDef(
                    type="json_schema",
                    structure=OutputFormatStructureTypeDef(jsonSchema=json_schema),
                ),
            )

        input_value: dict[str, Any] = dict(request)
        span.set_attribute(SpanAttributes.INPUT_VALUE, safe_json_dumps(input_value))
        span.set_attribute(SpanAttributes.INPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
        input_value.pop("messages", None)
        input_value.pop("modelId", None)
        if "toolConfig" in request:
            if "tools" in request["toolConfig"]:
                input_value["toolConfig"] = dict(request["toolConfig"])
                for i, tool_param in enumerate(input_value["toolConfig"].pop("tools")):
                    span.set_attribute(
                        f"llm.tools.{i}.tool.json_schema", safe_json_dumps(tool_param)
                    )
        span.set_attribute(SpanAttributes.LLM_INVOCATION_PARAMETERS, safe_json_dumps(input_value))

        return request

    def _chunks_from_converse_response(
        self,
        response: "ConverseResponseTypeDef",
        span: OTelSpan,
    ) -> Iterator[ChatCompletionChunk]:
        trace = response.get("trace")
        prompt_router = trace.get("promptRouter") if isinstance(trace, Mapping) else None
        if isinstance(prompt_router, Mapping):
            self._record_response_model_name(span, prompt_router.get("invokedModelId"))
        usage = response.get("usage") or {}
        if usage:
            span.set_attributes(
                {
                    LLM_TOKEN_COUNT_PROMPT: usage.get("inputTokens", 0),
                    LLM_TOKEN_COUNT_COMPLETION: usage.get("outputTokens", 0),
                    LLM_TOKEN_COUNT_TOTAL: usage.get("totalTokens", 0),
                }
            )
        output = response.get("output") or {}
        optional_message: MessageOutputTypeDef | None = output.get("message")
        for block in optional_message["content"] if optional_message else []:
            if "text" in block and (text := block.get("text")):
                yield TextChunk(content=text)
            elif "toolUse" in block and (tool_use := block.get("toolUse")):
                raw_input = tool_use.get("input")
                if isinstance(raw_input, str):
                    args_str = raw_input
                elif raw_input is not None:
                    args_str = safe_json_dumps(raw_input)
                else:
                    args_str = ""
                yield ToolCallChunk(
                    id=tool_use.get("toolUseId"),
                    function=FunctionCallChunk(
                        name=tool_use.get("name") or "",
                        arguments=args_str,
                    ),
                )

    async def _converse_stream(
        self,
        *,
        client: BedrockRuntimeClient,
        request: "ConverseStreamRequestTypeDef",
    ) -> ConverseStreamResponseTypeDef:
        return await client.converse_stream(**request)

    async def _handle_converse_api(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptAwsInvocationParameters | None = None,
        span: OTelSpan,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]:
        text_chunks: list[TextChunk] = []
        tool_call_chunks: defaultdict[ToolCallID, list[ToolCallChunk]] = defaultdict(list)
        async with self._client_factory() as client:
            request = self._converse_build_request(
                messages=messages,
                tools=tools,
                response_format=response_format,
                invocation_parameters=invocation_parameters,
                span=span,
            )
            if not stream_model_output:
                converse_response = await client.converse(**request)
                span.set_attribute(OUTPUT_VALUE, safe_json_dumps(converse_response))
                span.set_attribute(OUTPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
                for chunk in self._chunks_from_converse_response(converse_response, span):
                    if isinstance(chunk, TextChunk):
                        text_chunks.append(chunk)
                    elif isinstance(chunk, ToolCallChunk):
                        tool_call_chunks[chunk.id].append(chunk)
                    yield chunk
                if text_chunks or tool_call_chunks:
                    span.set_attributes(dict(_llm_output_messages(text_chunks, tool_call_chunks)))
                return

            response = await self._converse_stream(client=client, request=request)

            # Track active tool calls
            active_tool_calls = {}  # contentBlockIndex -> {id, name, arguments_buffer}

            # Process the event stream asynchronously
            event_stream = response.get("stream")
            if event_stream is None:
                return

            async for event in event_stream:
                # Handle content block start events
                if "contentBlockStart" in event:
                    content_block_start = event["contentBlockStart"]
                    start_event = content_block_start.get("start", {})
                    block_index = content_block_start.get(
                        "contentBlockIndex", 0
                    )  # Get the actual index

                    if "toolUse" in start_event:
                        tool_use = start_event["toolUse"]
                        active_tool_calls[block_index] = {  # Use the actual block index
                            "id": tool_use.get("toolUseId"),
                            "name": tool_use.get("name"),
                            "arguments_buffer": "",
                        }

                        # Yield initial tool call chunk
                        tcc = ToolCallChunk(
                            id=tool_use.get("toolUseId"),
                            function=FunctionCallChunk(
                                name=tool_use.get("name"),
                                arguments="",
                            ),
                        )
                        tool_call_chunks[tcc.id].append(tcc)
                        yield tcc

                # Handle content block delta events
                elif "contentBlockDelta" in event:
                    content_delta = event["contentBlockDelta"]
                    delta = content_delta.get("delta", {})
                    delta_index = content_delta.get("contentBlockIndex", 0)

                    # Handle text delta
                    if "text" in delta:
                        tc = TextChunk(content=delta["text"])
                        text_chunks.append(tc)
                        yield tc

                    # Handle tool use delta
                    elif "toolUse" in delta:
                        tool_delta = delta["toolUse"]
                        if "input" in tool_delta and delta_index in active_tool_calls:
                            # Accumulate tool arguments
                            json_chunk = tool_delta["input"]
                            active_tool_calls[delta_index]["arguments_buffer"] += json_chunk

                            # Yield incremental argument update
                            tcc = ToolCallChunk(
                                id=active_tool_calls[delta_index]["id"],
                                function=FunctionCallChunk(
                                    name=active_tool_calls[delta_index]["name"],
                                    arguments=json_chunk,
                                ),
                            )
                            tool_call_chunks[tcc.id].append(tcc)
                            yield tcc

                # Handle content block stop events
                elif "contentBlockStop" in event:
                    stop_index = event["contentBlockStop"].get("contentBlockIndex", 0)
                    if stop_index in active_tool_calls:
                        del active_tool_calls[stop_index]

                elif "metadata" in event:
                    metadata = event.get("metadata") or {}
                    usage = metadata.get("usage") or {}
                    span.set_attributes(
                        {
                            LLM_TOKEN_COUNT_PROMPT: usage.get("inputTokens", 0),
                            LLM_TOKEN_COUNT_COMPLETION: usage.get("outputTokens", 0),
                            LLM_TOKEN_COUNT_TOTAL: usage.get("totalTokens", 0),
                        }
                    )
                    trace = metadata.get("trace")
                    prompt_router = (
                        trace.get("promptRouter") if isinstance(trace, Mapping) else None
                    )
                    if isinstance(prompt_router, Mapping):
                        self._record_response_model_name(span, prompt_router.get("invokedModelId"))
        if text_chunks or tool_call_chunks:
            span.set_attributes(dict(_llm_output_messages(text_chunks, tool_call_chunks)))
            if output_attrs := _output_attributes(text_chunks, tool_call_chunks):
                span.set_attributes(output_attrs)

    def _extract_system_prompt(
        self,
        messages: Sequence[PlaygroundMessage],
    ) -> str:
        """Extract system prompt from messages."""
        system_prompts = []
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            if role == ChatCompletionMessageRole.SYSTEM:
                system_prompts.append(content)
        return "\n".join(system_prompts)

    def _build_converse_messages(
        self,
        messages: Sequence[PlaygroundMessage],
        *,
        tool_blocks_as_text: bool = False,
    ) -> list[MessageTypeDef]:
        """
        Convert messages to Converse API format.

        Converse requires user and assistant turns to alternate, so consecutive
        messages with the same role are merged into one turn. In particular, the
        results of parallel tool calls become one user turn holding every
        `toolResult` block, right after the assistant turn with the `toolUse`
        blocks.

        With `tool_blocks_as_text`, replayed tool calls and results are sent as
        text blocks instead, for requests that have no toolConfig: Converse
        rejects `toolUse`/`toolResult` blocks without one.
        """
        from types_aiobotocore_bedrock_runtime.type_defs import (
            ContentBlockTypeDef,
            MessageTypeDef,
            ToolResultBlockTypeDef,
            ToolResultContentBlockTypeDef,
        )

        converse_messages: list[MessageTypeDef] = []

        def append(role: Literal["user", "assistant"], blocks: list[ContentBlockTypeDef]) -> None:
            if converse_messages and converse_messages[-1]["role"] == role:
                converse_messages[-1]["content"] = [*converse_messages[-1]["content"], *blocks]
            else:
                converse_messages.append(MessageTypeDef(role=role, content=blocks))

        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            tool_call_id = msg.get("tool_call_id")
            tool_calls = msg.get("tool_calls")
            if role == ChatCompletionMessageRole.USER:
                append("user", [ContentBlockTypeDef(text=content)])
            elif role == ChatCompletionMessageRole.TOOL:
                if tool_blocks_as_text:
                    append(
                        "user",
                        [ContentBlockTypeDef(text=f"[tool result {tool_call_id or ''}] {content}")],
                    )
                    continue
                tool_result = ToolResultBlockTypeDef(
                    toolUseId=tool_call_id or "",
                    content=[ToolResultContentBlockTypeDef(text=content)],
                )
                append("user", [ContentBlockTypeDef(toolResult=tool_result)])
            elif role == ChatCompletionMessageRole.AI:
                blocks: list[ContentBlockTypeDef] = []
                if content:
                    blocks.append(ContentBlockTypeDef(text=content))
                for tc in tool_calls or []:
                    tool_use_id = tc.get("id", "")
                    name = tc.get("function", {}).get("name", "")
                    arguments = tc.get("function", {}).get("arguments", {})
                    if tool_blocks_as_text:
                        blocks.append(
                            ContentBlockTypeDef(
                                text=f"[tool call {tool_use_id}] {name}"
                                f"({safe_json_dumps(arguments)})"
                            )
                        )
                    else:
                        blocks.append(
                            ContentBlockTypeDef(
                                toolUse={"toolUseId": tool_use_id, "name": name, "input": arguments}
                            )
                        )
                append("assistant", blocks)
        return converse_messages


OPENAI_CHAT_COMPLETIONS_MODELS = [
    "gpt-4.1",
    "gpt-4.1-mini",
    "gpt-4o",
    "gpt-4o-mini",
]
"""OpenAI models that default to /v1/chat/completions. Any other name, known or
not, defaults to the Responses API. See ``get_openai_client_class``."""


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.OPENAI,
    model_names=[
        PROVIDER_DEFAULT,
        *OPENAI_CHAT_COMPLETIONS_MODELS,
    ],
)
class OpenAIChatCompletionsClient(OpenAICompatibleClient):
    @override
    def get_rate_limit_key(self) -> Hashable:
        """OpenAI has per-model rate limits within an organization."""
        return (self._client_factory.rate_limit_key, self.model_name)


OPENAI_REASONING_MODELS = [
    "gpt-6.3-astra",
    "gpt-6.2-astra",
    "gpt-6.2-sol",
    "gpt-6.1-terra",
    "gpt-6.1-sol",
    "gpt-6-astra",
    "gpt-6-sol",
    "gpt-6-luna",
    "gpt-5.6",
    "gpt-5.6-sol",
    "gpt-5.6-terra",
    "gpt-5.6-luna",
    "gpt-5.5",
    "gpt-5.5-pro",
    "gpt-5.4",
    "gpt-5.4-mini",
    "gpt-5.4-nano",
    "gpt-5.4-pro",
    "gpt-5.2",
    "gpt-5.2-pro",
    "gpt-5.1",
]


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.OPENAI,
    model_names=[
        PROVIDER_DEFAULT,
        "chat-latest",
        *OPENAI_REASONING_MODELS,
    ],
)
class OpenAIResponsesClient(OpenAIChatCompletionsClient):
    """OpenAI Responses API (responses.create) client.

    Encodes reasoning effort as ``reasoning: {"effort": ...}``, which is the only
    form OpenAI accepts alongside function tools.
    """

    @override
    async def _chat_completion_create(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptInvocationParameters | None = None,
        span: OTelSpan,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]:
        if invocation_parameters is not None and not isinstance(
            invocation_parameters, PromptOpenAIInvocationParameters
        ):
            raise ValueError("invocation_parameters must be a PromptOpenAIInvocationParameters")
        async for chunk in self._responses_create(
            messages=messages,
            tools=tools,
            response_format=response_format,
            invocation_parameters=invocation_parameters,
            span=span,
            stream_model_output=stream_model_output,
        ):
            yield chunk


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.AZURE_OPENAI,
    model_names=[
        PROVIDER_DEFAULT,
    ],
)
class AzureOpenAIChatCompletionsClient(OpenAICompatibleClient):
    def __init__(
        self,
        *,
        client_factory: ClientFactory["AsyncOpenAI"],
        model_name: str,
        provider: str = "azure",
    ) -> None:
        super().__init__(client_factory=client_factory, model_name=model_name, provider=provider)
        self.provider = OpenInferenceLLMProviderValues.AZURE.value


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.AZURE_OPENAI,
    model_names=OPENAI_REASONING_MODELS,
)
class AzureOpenAIResponsesClient(AzureOpenAIChatCompletionsClient):
    """Azure OpenAI Responses API (responses.create) for gpt-5.2, gpt-5.1, etc."""

    @override
    async def _chat_completion_create(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptInvocationParameters | None = None,
        span: OTelSpan,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]:
        if invocation_parameters is not None and not isinstance(
            invocation_parameters, PromptOpenAIInvocationParameters
        ):
            raise ValueError("invocation_parameters must be a PromptOpenAIInvocationParameters")
        async for chunk in self._responses_create(
            messages=messages,
            tools=tools,
            response_format=response_format,
            invocation_parameters=invocation_parameters,
            span=span,
            stream_model_output=stream_model_output,
        ):
            yield chunk

    @override
    def get_rate_limit_key(self) -> Hashable:
        """Azure has per-deployment rate limits (endpoint + model_name)."""
        return (self._client_factory.rate_limit_key, self.model_name)


def _anthropic_beta_headers_for_tools(
    tools: Iterable[Mapping[str, Any]],
) -> dict[str, str] | None:
    """Return the ``anthropic-beta`` header required to use the given tools, if any.

    Anthropic's computer-use tools (e.g. ``computer_20250124``) are gated behind a
    dated beta flag that must be sent as the ``anthropic-beta`` request header
    (e.g. ``computer-use-2025-01-24``). This inspects the tool definitions, derives
    the beta flag for each computer-use tool version present, and returns them as
    a comma-separated header value. Returns ``None`` when no such tools are used.
    """
    betas: list[str] = []
    for tool in tools:
        tool_type = tool.get("type")
        if not isinstance(tool_type, str) or not tool_type.startswith("computer_"):
            continue
        version = tool_type.removeprefix("computer_")
        if len(version) != 8 or not version.isdigit():
            continue
        beta = f"computer-use-{version[:4]}-{version[4:6]}-{version[6:]}"
        if beta not in betas:
            betas.append(beta)
    if not betas:
        return None
    return {"anthropic-beta": ",".join(betas)}


# `messages.create()` accepts no sampling parameters. `extra_body` merges them into
# the request JSON, which is how the models that support them receive them.
_ANTHROPIC_SAMPLING_PARAM_KEYS = frozenset(("temperature", "top_p"))


# Anthropic models that use adaptive thinking (`thinking: {"type": "adaptive"}`).
# These models removed `temperature`, `top_p`, `top_k`, and extended thinking
# (`thinking: {"type": "enabled", "budget_tokens": N}`) from their request
# surface; sending any of them returns a 400.
ANTHROPIC_ADAPTIVE_THINKING_MODELS = [
    "claude-fable-5-2",
    "claude-fable-5-1",
    "claude-fable-5",
    "claude-opus-5-6",
    "claude-opus-5-5",
    "claude-opus-5",
    "claude-opus-4-8",
    "claude-opus-4-7",
    "claude-sonnet-5-6",
    "claude-sonnet-5-5",
    "claude-sonnet-5",
    "claude-haiku-5-5",
]

# Older Anthropic models that still accept extended thinking
# (`thinking: {"type": "enabled", "budget_tokens": N}`) alongside the sampling
# parameters. Kept as a distinct group because the request surface differs, not
# because they use a different client.
ANTHROPIC_EXTENDED_THINKING_MODELS = [
    "claude-opus-4-6",
    "claude-sonnet-4-6",
    "claude-opus-4-5",
    "claude-haiku-4-5",
]

# Anthropic models that accept a `tool_choice` of type `any` or `tool`. Newer models
# such as `claude-opus-5-5` accept only `auto` and `none`, so a model missing from
# this list is treated as rejecting a required tool call.
ANTHROPIC_MODELS_WITH_FORCED_TOOL_CHOICE = [
    "claude-fable-5",
    "claude-opus-5",
    "claude-opus-4-8",
    "claude-opus-4-7",
    "claude-sonnet-5",
    "claude-haiku-5-5",
    "claude-opus-4-6",
    "claude-sonnet-4-6",
    "claude-opus-4-5",
    "claude-sonnet-4-5",
    "claude-haiku-4-5",
    "claude-sonnet-4-0",
    "claude-opus-4-0",
    "claude-sonnet-4",
    "claude-opus-4",
]

# A name must be followed by the end of the ID, a snapshot date, or a Bedrock version,
# so `claude-opus-5` doesn't match `claude-opus-5-5`.
_ANTHROPIC_MODEL_WITH_FORCED_TOOL_CHOICE = re.compile(
    r"(?:^|[./])(?:"
    + "|".join(map(re.escape, ANTHROPIC_MODELS_WITH_FORCED_TOOL_CHOICE))
    + r")(?:$|[@:]|-\d{8}|-v\d)",
    re.IGNORECASE,
)


def anthropic_model_supports_forced_tool_choice(model_name: str) -> bool:
    """Checks whether an Anthropic model accepts a `tool_choice` of `any` or `tool`.

    Args:
        model_name: A model name or ID, in any case. It can be an Anthropic name such
            as `claude-opus-5@20260801`, a Bedrock ID such as
            `us-gov.anthropic.claude-opus-5-v1:0`, or an inference-profile ARN.
            An unknown name counts as unsupported.
    """
    return _ANTHROPIC_MODEL_WITH_FORCED_TOOL_CHOICE.search(model_name) is not None


@contextmanager
def _anthropic_error_message() -> Iterator[None]:
    from anthropic import APIStatusError

    try:
        yield
    except APIStatusError as e:
        error = e.body.get("error") if isinstance(e.body, dict) else None
        message = error.get("message") if isinstance(error, dict) else None
        if not isinstance(message, str):
            raise
        raise type(e)(
            f"Error code: {e.status_code} - {message}", response=e.response, body=e.body
        ) from e


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.ANTHROPIC,
    model_names=[
        PROVIDER_DEFAULT,
        *ANTHROPIC_ADAPTIVE_THINKING_MODELS,
        *ANTHROPIC_EXTENDED_THINKING_MODELS,
    ],
)
class AnthropicClient(ChatClient["AsyncAnthropic"]):
    @property
    def llm_system(self) -> str:
        return OpenInferenceLLMSystemValues.ANTHROPIC.value

    @property
    @override
    def supports_forced_tool_choice(self) -> bool:
        return anthropic_model_supports_forced_tool_choice(self.model_name)

    def __init__(
        self,
        *,
        client_factory: ClientFactory["AsyncAnthropic"],
        model_name: str,
        provider: str = "anthropic",
    ) -> None:
        import anthropic

        super().__init__(client_factory=client_factory, model_name=model_name, provider=provider)
        self.provider = OpenInferenceLLMProviderValues.ANTHROPIC.value
        self._anthropic = anthropic

    @classmethod
    @override
    def dependencies(cls) -> list[Dependency]:
        return [Dependency(name="anthropic")]

    @override
    def is_rate_limit_error(self, e: Exception) -> bool:
        from anthropic import APIStatusError

        return isinstance(e, APIStatusError) and e.status_code == 429

    @override
    def is_transient_error(self, e: Exception) -> bool:
        from anthropic import APIConnectionError, APIStatusError, APITimeoutError

        if isinstance(e, (APIConnectionError, APITimeoutError)):
            return True
        return isinstance(e, APIStatusError) and 500 <= e.status_code

    def _anthropic_message_params(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptAnthropicInvocationParameters | None = None,
    ) -> tuple["MessageCreateParamsBase", dict[str, Any] | None, dict[str, str] | None]:
        from anthropic.types import JSONOutputFormatParam, OutputConfigParam, ToolParam
        from anthropic.types.message_create_params import MessageCreateParamsBase
        from anthropic.types.thinking_config_adaptive_param import ThinkingConfigAdaptiveParam
        from anthropic.types.thinking_config_disabled_param import ThinkingConfigDisabledParam
        from anthropic.types.thinking_config_enabled_param import ThinkingConfigEnabledParam
        from anthropic.types.tool_choice_any_param import ToolChoiceAnyParam
        from anthropic.types.tool_choice_auto_param import ToolChoiceAutoParam
        from anthropic.types.tool_choice_none_param import ToolChoiceNoneParam
        from anthropic.types.tool_choice_tool_param import ToolChoiceToolParam

        anthropic_messages, system_prompt = self._build_anthropic_messages(messages)

        params = MessageCreateParamsBase(
            messages=anthropic_messages,
            model=self.model_name,
            max_tokens=invocation_parameters.anthropic.max_tokens
            if invocation_parameters
            else 1024,
        )

        if system_prompt:
            params["system"] = system_prompt

        extra_headers: dict[str, str] | None = None
        if tools:
            if tc := tools.tool_choice:
                if tc.type == "none":
                    params["tool_choice"] = ToolChoiceNoneParam(type="none")
                elif tc.type == "zero_or_more":
                    choice_auto = ToolChoiceAutoParam(type="auto")
                    if tools.disable_parallel_tool_calls:
                        choice_auto["disable_parallel_tool_use"] = True
                    params["tool_choice"] = choice_auto
                elif tc.type == "one_or_more":
                    choice_any = ToolChoiceAnyParam(type="any")
                    if tools.disable_parallel_tool_calls:
                        choice_any["disable_parallel_tool_use"] = True
                    params["tool_choice"] = choice_any
                elif tc.type == "specific_function":
                    choice_tool = ToolChoiceToolParam(type="tool", name=tc.function_name)
                    if tools.disable_parallel_tool_calls:
                        choice_tool["disable_parallel_tool_use"] = True
                    params["tool_choice"] = choice_tool
                else:
                    assert_never(tc.type)
            elif tools.disable_parallel_tool_calls:
                params["tool_choice"] = ToolChoiceAutoParam(
                    type="auto", disable_parallel_tool_use=True
                )
            if tools.tools:
                tool_list: list[ToolParam] = []
                for tool in tools.tools:
                    if tool.type == "raw":
                        tool_list.append(cast(ToolParam, tool.raw))
                        continue
                    assert tool.type == "function"
                    f = tool.function
                    t = ToolParam(
                        input_schema=f.parameters if f.parameters else {"type": "object"},
                        name=f.name,
                    )
                    if f.description:
                        t["description"] = f.description
                    if isinstance(f.strict, bool):
                        t["strict"] = f.strict
                    tool_list.append(t)
                params["tools"] = tool_list
                extra_headers = _anthropic_beta_headers_for_tools(tool_list)

        output_config: OutputConfigParam | None = None
        if response_format:
            if response_format.type == "json_schema":
                js = response_format.json_schema
                output_config = OutputConfigParam(
                    format=JSONOutputFormatParam(
                        type="json_schema",
                        schema=js.schema_ if js.schema_ else {},
                    )
                )
            elif TYPE_CHECKING:
                assert_never(response_format.type)

        extra_body: dict[str, Any] | None = None
        if invocation_parameters:
            anthropic_params = invocation_parameters.anthropic
            # Sampling parameters reach the request JSON through `extra_body`.
            sampling_params: dict[str, Any] = {}
            if isinstance(anthropic_params.temperature, float):
                sampling_params["temperature"] = anthropic_params.temperature
            if isinstance(anthropic_params.stop_sequences, list):
                params["stop_sequences"] = anthropic_params.stop_sequences
            if isinstance(anthropic_params.top_p, float):
                sampling_params["top_p"] = anthropic_params.top_p
            output_config_in = anthropic_params.output_config
            if isinstance(output_config_in, PromptAnthropicOutputConfig):
                if output_config is None:
                    output_config = OutputConfigParam()
                if output_config_in.effort:
                    output_config["effort"] = output_config_in.effort
            thinking = anthropic_params.thinking
            if isinstance(thinking, PromptAnthropicThinkingConfigEnabled):
                enabled_param = ThinkingConfigEnabledParam(
                    type="enabled",
                    budget_tokens=thinking.budget_tokens,
                )
                if thinking.display:
                    enabled_param["display"] = thinking.display
                params["thinking"] = enabled_param
            elif isinstance(thinking, PromptAnthropicThinkingConfigDisabled):
                params["thinking"] = ThinkingConfigDisabledParam(type="disabled")
            elif isinstance(thinking, PromptAnthropicThinkingConfigAdaptive):
                adaptive_param = ThinkingConfigAdaptiveParam(type="adaptive")
                if thinking.display:
                    adaptive_param["display"] = thinking.display
                params["thinking"] = adaptive_param
            # A configured `extra_body` overrides the sampling parameters above.
            if isinstance(anthropic_params.extra_body, dict):
                extra_body = {**sampling_params, **anthropic_params.extra_body}
            elif sampling_params:
                extra_body = sampling_params

        if output_config is not None:
            params["output_config"] = output_config

        return params, extra_body, extra_headers

    def _anthropic_record_message_request_on_span(
        self,
        span: OTelSpan,
        params: "MessageCreateParamsBase",
        extra_body: dict[str, Any] | None = None,
    ) -> None:
        if "tools" in params:
            for i, tool_param in enumerate(params["tools"]):
                span.set_attribute(f"llm.tools.{i}.tool.json_schema", safe_json_dumps(tool_param))
        input_value: dict[str, Any] = dict(params)
        if extra_body:
            # Sampling parameters are top-level fields on the wire, so record them as
            # such; the nested entry is for keys the caller asked to pass through.
            input_value.update(
                {k: v for k, v in extra_body.items() if k in _ANTHROPIC_SAMPLING_PARAM_KEYS}
            )
            if passthrough := {
                k: v for k, v in extra_body.items() if k not in _ANTHROPIC_SAMPLING_PARAM_KEYS
            }:
                input_value["extra_body"] = passthrough
        span.set_attribute(SpanAttributes.INPUT_VALUE, safe_json_dumps(input_value))
        span.set_attribute(SpanAttributes.INPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
        input_value.pop("messages", None)
        input_value.pop("model", None)
        input_value.pop("tools", None)
        span.set_attribute(SpanAttributes.LLM_INVOCATION_PARAMETERS, safe_json_dumps(input_value))

    def _get_anthropic_message_stream_manager(
        self,
        *,
        client: AsyncAnthropic,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptAnthropicInvocationParameters | None = None,
        span: OTelSpan,
    ) -> AsyncMessageStreamManager[Any]:
        params, extra_body, extra_headers = self._anthropic_message_params(
            messages=messages,
            tools=tools,
            response_format=response_format,
            invocation_parameters=invocation_parameters,
        )
        self._anthropic_record_message_request_on_span(span, params, extra_body)
        request_options: dict[str, Any] = {"extra_body": extra_body}
        if extra_headers:
            request_options["extra_headers"] = extra_headers
        stream_manager = client.messages.stream(**params, **request_options)
        return stream_manager

    def _anthropic_apply_usage_to_span(self, span: OTelSpan, usage: Usage) -> None:
        token_counts: dict[str, AttributeValue] = {}
        if prompt_tokens := (
            (usage.input_tokens or 0)
            + (getattr(usage, "cache_creation_input_tokens", 0) or 0)
            + (getattr(usage, "cache_read_input_tokens", 0) or 0)
        ):
            token_counts[LLM_TOKEN_COUNT_PROMPT] = prompt_tokens
        if cache_creation_tokens := getattr(usage, "cache_creation_input_tokens", None):
            if cache_creation_tokens is not None:
                token_counts[LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_WRITE] = cache_creation_tokens
        if token_counts:
            span.set_attributes(token_counts)
        output_token_counts: dict[str, Any] = {}
        if usage.output_tokens:
            output_token_counts[LLM_TOKEN_COUNT_COMPLETION] = usage.output_tokens
        if cache_read_tokens := getattr(usage, "cache_read_input_tokens", None):
            if cache_read_tokens is not None:
                output_token_counts[LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ] = cache_read_tokens
        if output_token_counts:
            span.set_attributes(output_token_counts)

    async def _chat_completion_create(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptInvocationParameters | None = None,
        span: OTelSpan,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]:
        if invocation_parameters is not None and not isinstance(
            invocation_parameters, PromptAnthropicInvocationParameters
        ):
            raise ValueError("invocation_parameters must be a PromptAnthropicInvocationParameters")
        text_chunks: list[TextChunk] = []
        tool_call_chunks: defaultdict[ToolCallID, list[ToolCallChunk]] = defaultdict(list)
        if not stream_model_output:
            async with AsyncExitStack() as stack:
                stack.enter_context(_anthropic_error_message())
                client = await stack.enter_async_context(self._client_factory())
                client._client = _HttpxClient(client._client, span=span, base_url=client.base_url)
                params, extra_body, extra_headers = self._anthropic_message_params(
                    messages=messages,
                    tools=tools,
                    response_format=response_format,
                    invocation_parameters=invocation_parameters,
                )
                self._anthropic_record_message_request_on_span(span, params, extra_body)
                request_options: dict[str, Any] = {"extra_body": extra_body}
                if extra_headers:
                    request_options["extra_headers"] = extra_headers
                message = await client.messages.create(**params, **request_options)
                self._record_response_model_name(span, getattr(message, "model", None))
                if message.usage:
                    self._anthropic_apply_usage_to_span(span, message.usage)
                span.set_attribute(OUTPUT_VALUE, message.model_dump_json(exclude_none=True))
                span.set_attribute(OUTPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
                for block in message.content:
                    if block.type == "text":
                        tc = TextChunk(content=block.text)
                        text_chunks.append(tc)
                        yield tc
                    elif block.type == "tool_use":
                        tcc = ToolCallChunk(
                            id=block.id,
                            function=FunctionCallChunk(
                                name=block.name,
                                arguments=safe_json_dumps(block.input),
                            ),
                        )
                        tool_call_chunks[tcc.id].append(tcc)
                        yield tcc
            if text_chunks or tool_call_chunks:
                span.set_attributes(dict(_llm_output_messages(text_chunks, tool_call_chunks)))
            return

        async with AsyncExitStack() as stack:
            stack.enter_context(_anthropic_error_message())
            client = await stack.enter_async_context(self._client_factory())
            # Wrap httpx client for instrumentation (fresh client each request)
            client._client = _HttpxClient(client._client, span=span, base_url=client.base_url)
            stream_manager = self._get_anthropic_message_stream_manager(
                client=client,
                messages=messages,
                tools=tools,
                response_format=response_format,
                invocation_parameters=invocation_parameters,
                span=span,
            )
            anthropic_stream = await stack.enter_async_context(stream_manager)
            async for event in anthropic_stream:
                if event.type == "message_start":
                    self._record_response_model_name(span, getattr(event.message, "model", None))
                    usage = event.message.usage
                    token_counts: dict[str, Any] = {}
                    if prompt_tokens := (
                        (usage.input_tokens or 0)
                        + (getattr(usage, "cache_creation_input_tokens", 0) or 0)
                        + (getattr(usage, "cache_read_input_tokens", 0) or 0)
                    ):
                        token_counts[LLM_TOKEN_COUNT_PROMPT] = prompt_tokens
                    if cache_creation_tokens := getattr(usage, "cache_creation_input_tokens", None):
                        if cache_creation_tokens is not None:
                            token_counts[LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_WRITE] = (
                                cache_creation_tokens
                            )
                    if token_counts:
                        span.set_attributes(token_counts)
                elif event.type == "text":
                    tc = TextChunk(content=event.text)
                    text_chunks.append(tc)
                    yield tc
                elif event.type == "message_stop":
                    self._record_response_model_name(span, getattr(event.message, "model", None))
                    span.set_attribute(
                        OUTPUT_VALUE, event.message.model_dump_json(exclude_none=True)
                    )
                    span.set_attribute(OUTPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
                    # The final snapshot has the usage that message_delta updated (for example
                    # after server tools run), so it replaces the counts from message_start.
                    if event.message.usage:
                        self._anthropic_apply_usage_to_span(span, event.message.usage)
                elif event.type == "content_block_stop" and event.content_block.type == "tool_use":
                    tool_call_chunk = ToolCallChunk(
                        id=event.content_block.id,
                        function=FunctionCallChunk(
                            name=event.content_block.name,
                            arguments=safe_json_dumps(event.content_block.input),
                        ),
                    )
                    tool_call_chunks[tool_call_chunk.id].append(tool_call_chunk)
                    yield tool_call_chunk
                elif event.type == "content_block_start":
                    pass
                elif event.type == "content_block_delta":
                    pass
                elif event.type == "message_delta":
                    pass
                elif event.type == "content_block_stop":
                    # non-tool_use case; tool_use already yielded above
                    pass
                elif event.type == "input_json":
                    # Incremental tool-call JSON; uses the complete block at content_block_stop
                    pass
                elif event.type == "citation":
                    pass
                elif event.type == "thinking":
                    pass
                elif event.type == "signature":
                    pass
                elif TYPE_CHECKING:
                    assert_never(event)
        if text_chunks or tool_call_chunks:
            span.set_attributes(dict(_llm_output_messages(text_chunks, tool_call_chunks)))

    def _build_anthropic_messages(
        self,
        messages: Sequence[PlaygroundMessage],
    ) -> tuple[list["MessageParam"], str]:
        from anthropic.types import MessageParam, ToolResultBlockParam

        anthropic_messages: list[MessageParam] = []
        system_prompt = ""
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            tool_call_id = msg.get("tool_call_id")
            tool_calls = msg.get("tool_calls")
            tool_aware_content = self._anthropic_message_content(content, tool_calls)
            if role == ChatCompletionMessageRole.USER:
                anthropic_messages.append(MessageParam(role="user", content=tool_aware_content))
            elif role == ChatCompletionMessageRole.AI:
                anthropic_messages.append(
                    MessageParam(role="assistant", content=tool_aware_content)
                )
            elif role == ChatCompletionMessageRole.SYSTEM:
                system_prompt += content + "\n"
            elif role == ChatCompletionMessageRole.TOOL:
                anthropic_messages.append(
                    MessageParam(
                        role="user",
                        content=[
                            ToolResultBlockParam(
                                type="tool_result",
                                tool_use_id=tool_call_id or "",
                                content=content or "",
                            )
                        ],
                    )
                )
            else:
                assert_never(role)

        return anthropic_messages, system_prompt

    def _anthropic_message_content(
        self, content: str, tool_calls: Optional[Sequence[PlaygroundToolCall]]
    ) -> Union[str, list[ToolUseBlockParam | TextBlockParam]]:
        from anthropic.types import TextBlockParam, ToolUseBlockParam

        if tool_calls:
            # Anthropic combines tool calls and the reasoning text into a single message object
            tool_use_content: list[ToolUseBlockParam | TextBlockParam] = []
            if content:
                tool_use_content.append(TextBlockParam(type="text", text=content))
            tool_use_content.extend(
                ToolUseBlockParam(
                    type="tool_use",
                    id=tc.get("id", ""),
                    name=(tc.get("function") or {}).get("name", ""),
                    input=(tc.get("function") or {}).get("arguments", {}),
                )
                for tc in tool_calls
            )
            return tool_use_content

        return content


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.GOOGLE,
    model_names=[
        PROVIDER_DEFAULT,
    ],
)
class GoogleClient(ChatClient["GoogleAsyncClient"]):
    @property
    def llm_system(self) -> str:
        return OpenInferenceLLMSystemValues.VERTEXAI.value

    def __init__(
        self,
        *,
        client_factory: ClientFactory["GoogleAsyncClient"],
        model_name: str,
        provider: str = "google",
    ) -> None:
        super().__init__(client_factory=client_factory, model_name=model_name, provider=provider)
        self.provider = OpenInferenceLLMProviderValues.GOOGLE.value

    @classmethod
    @override
    def dependencies(cls) -> list[Dependency]:
        return [Dependency(name="google-genai", module_name="google.genai")]

    @override
    def is_rate_limit_error(self, e: Exception) -> bool:
        from google.genai.errors import APIError

        return isinstance(e, APIError) and e.code == 429

    @override
    def is_transient_error(self, e: Exception) -> bool:
        from google.genai.errors import APIError

        if isinstance(e, APIError):
            return 500 <= e.code < 600
        # The SDK raises its HTTP library's own errors for timeouts and failed connections.
        error_name = type(e).__name__.lower()
        return "timeout" in error_name or "connection" in error_name

    @override
    def get_rate_limit_key(self) -> Hashable:
        """Google has per-model rate limits within a project."""
        return (self._client_factory.rate_limit_key, self.model_name)

    def _google_prepare_generate_content(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptGoogleInvocationParameters | None = None,
        span: OTelSpan,
    ) -> tuple[list[ContentUnionDict], GenerateContentConfig]:
        from google.genai import types

        contents, system_prompt = self._build_google_messages(messages)

        system_instruction: str | None = None
        if system_prompt:
            system_instruction = system_prompt

        google_tools: list[types.Tool] = []
        google_tool_config: types.ToolConfig | None = None
        function_declarations: list[types.FunctionDeclaration] = []
        if tools:
            if dt := tools.tools:
                for tool in dt:
                    if tool.type == "raw":
                        google_tools.append(types.Tool.model_validate(tool.raw))
                        continue
                    assert tool.type == "function"
                    fn = tool.function
                    fd_kwargs: dict[str, Any] = {"name": fn.name}
                    if fn.description:
                        fd_kwargs["description"] = fn.description
                    if fn.parameters:
                        fd_kwargs["parameters_json_schema"] = fn.parameters
                    function_declarations.append(types.FunctionDeclaration(**fd_kwargs))
                google_tools.extend([types.Tool(function_declarations=function_declarations)])

            # function_calling_config only applies when function_declarations
            # are present — Google rejects it for built-in tools like google_search.
            if function_declarations and (tc := tools.tool_choice):
                if tc.type == "none":
                    fcc = types.FunctionCallingConfig(mode=types.FunctionCallingConfigMode.NONE)
                elif tc.type == "zero_or_more":
                    fcc = types.FunctionCallingConfig(mode=types.FunctionCallingConfigMode.AUTO)
                elif tc.type == "one_or_more":
                    fcc = types.FunctionCallingConfig(mode=types.FunctionCallingConfigMode.ANY)
                elif tc.type == "specific_function":
                    fcc = types.FunctionCallingConfig(
                        mode=types.FunctionCallingConfigMode.ANY,
                        allowed_function_names=[tc.function_name],
                    )
                else:
                    assert_never(tc.type)
                google_tool_config = types.ToolConfig(function_calling_config=fcc)

        response_mime_type: str | None = None
        response_json_schema: dict[str, Any] | None = None
        if response_format:
            if response_format.type == "json_schema":
                js = response_format.json_schema
                response_mime_type = "application/json"
                if js.schema_:
                    response_json_schema = js.schema_
            elif TYPE_CHECKING:
                assert_never(response_format.type)

        temperature: float | None = None
        max_output_tokens: int | None = None
        stop_sequences: list[str] | None = None
        top_p: float | None = None
        top_k: int | None = None
        presence_penalty: float | None = None
        frequency_penalty: float | None = None
        thinking_config: types.ThinkingConfig | None = None
        if invocation_parameters:
            if isinstance(invocation_parameters.google.temperature, float):
                temperature = invocation_parameters.google.temperature
            if isinstance(invocation_parameters.google.max_output_tokens, int):
                max_output_tokens = invocation_parameters.google.max_output_tokens
            if invocation_parameters.google.stop_sequences:
                stop_sequences = invocation_parameters.google.stop_sequences
            if isinstance(invocation_parameters.google.top_p, float):
                top_p = invocation_parameters.google.top_p
            if isinstance(invocation_parameters.google.top_k, int):
                top_k = invocation_parameters.google.top_k
            if isinstance(invocation_parameters.google.presence_penalty, float):
                presence_penalty = invocation_parameters.google.presence_penalty
            if isinstance(invocation_parameters.google.frequency_penalty, float):
                frequency_penalty = invocation_parameters.google.frequency_penalty
            if isinstance(invocation_parameters.google.thinking_config, PromptGoogleThinkingConfig):
                tc_in = invocation_parameters.google.thinking_config
                tc_kwargs: dict[str, Any] = {}
                if isinstance(tc_in.thinking_budget, int):
                    tc_kwargs["thinking_budget"] = tc_in.thinking_budget
                if tc_in.thinking_level:
                    try:
                        import google.genai
                        from packaging.version import parse as parse_version

                        if parse_version(google.genai.__version__) < parse_version("1.50.0"):
                            raise ImportError
                    except (ImportError, AttributeError):
                        raise BadRequest(
                            "Reasoning capabilities for Gemini models require "
                            "`google-genai>=1.50.0` and Python >= 3.10."
                        )
                    tc_kwargs["thinking_level"] = tc_in.thinking_level.upper()
                if isinstance(tc_in.include_thoughts, bool):
                    tc_kwargs["include_thoughts"] = tc_in.include_thoughts
                if tc_kwargs:
                    thinking_config = types.ThinkingConfig.model_validate(tc_kwargs)

        config = types.GenerateContentConfig(
            tools=google_tools,
            tool_config=google_tool_config,
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            stop_sequences=stop_sequences,
            top_p=top_p,
            top_k=top_k,
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
            thinking_config=thinking_config,
            response_mime_type=response_mime_type,
            response_json_schema=response_json_schema,
        )

        if google_tools:
            tool_idx = 0
            for google_tool in google_tools:
                if google_tool.function_declarations:
                    for fn_decl in google_tool.function_declarations:
                        span.set_attribute(
                            f"llm.tools.{tool_idx}.tool.json_schema",
                            safe_json_dumps(fn_decl.model_dump(exclude_none=True)),
                        )
                        tool_idx += 1

        config_dict = config.model_dump(exclude_none=True)
        input_value: dict[str, Any] = {
            "model": self.model_name,
            "contents": contents,
            "config": config_dict,
        }
        span.set_attribute(SpanAttributes.INPUT_VALUE, safe_json_dumps(input_value))
        span.set_attribute(SpanAttributes.INPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
        config_dict.pop("tools", None)
        config_dict.pop("system_instruction", None)
        span.set_attribute(SpanAttributes.LLM_INVOCATION_PARAMETERS, safe_json_dumps(config_dict))

        return contents, config

    def _iter_gemini_response_chunks(
        self,
        event: "GenerateContentResponse",
        span: OTelSpan,
    ) -> Iterator[ChatCompletionChunk]:
        self._record_response_model_name(span, getattr(event, "model_version", None))
        if event.usage_metadata:
            token_counts = {}
            if event.usage_metadata.prompt_token_count is not None:
                token_counts[LLM_TOKEN_COUNT_PROMPT] = event.usage_metadata.prompt_token_count
            if event.usage_metadata.candidates_token_count is not None:
                token_counts[LLM_TOKEN_COUNT_COMPLETION] = (
                    event.usage_metadata.candidates_token_count
                )
            if event.usage_metadata.total_token_count is not None:
                token_counts[LLM_TOKEN_COUNT_TOTAL] = event.usage_metadata.total_token_count
            if token_counts:
                span.set_attributes(token_counts)

        if event.candidates:
            candidate = event.candidates[0]
            if candidate.content and candidate.content.parts:
                for part in candidate.content.parts:
                    if function_call := part.function_call:
                        # Gemini often returns an empty or ``None``
                        # ``id`` on ``FunctionCall``.  The frontend
                        # merges streamed tool-call chunks by ``id``,
                        # so when every call arrives as ``""`` they all
                        # collapse into one entry with garbled
                        # arguments.  This class assigns a stable
                        # synthetic ID (``tool_call_0``,
                        # ``tool_call_1``, …) whenever the upstream
                        # ``id`` is falsy, while preserving real IDs
                        # when Gemini provides them.

                        # This converter assumes each ``FunctionCall``
                        # is self-contained — i.e. ``name`` and
                        # ``args`` are both present on the same
                        # object.  If they were ever split across
                        # separate ``FunctionCall`` messages, the
                        # converter would emit two incorrect
                        # ``ToolCallChunk`` objects (one with the
                        # name but empty args, another with args but
                        # an empty name).  This assumption is safe
                        # today: the Gemini API always delivers
                        # complete function calls, and the SDK itself
                        # makes the same assumption — it performs no
                        # reassembly of ``FunctionCall`` fields
                        # (``_Candidate_from_mldev`` passes
                        # ``content`` through to Pydantic's
                        # ``model_validate`` as-is).

                        # The only mechanism that could disassociate
                        # ``name`` and ``args`` is the
                        # ``will_continue`` / ``partial_args``
                        # incremental streaming protocol.  As of this
                        # writing, both fields are rejected by the
                        # Gemini API with ``ValueError`` (see
                        # ``google.genai.models``).  They are only
                        # supported by the Vertex AI surface behind
                        # the ``stream_function_call_arguments``
                        # tool-config flag.  If Vertex AI support is
                        # added in the future, this class should be
                        # extended to buffer partial calls
                        # (``will_continue=True``) and reassemble
                        # ``partial_args`` using their ``json_path``
                        # keys.
                        yield ToolCallChunk(
                            id=function_call.id or token_hex(4),
                            function=FunctionCallChunk(
                                name=function_call.name or "",
                                arguments=safe_json_dumps(function_call.args or {}),
                            ),
                        )
                    elif text := part.text:
                        yield TextChunk(content=text)

    async def _chat_completion_create(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None,
        invocation_parameters: PromptInvocationParameters | None = None,
        span: OTelSpan,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]:
        if invocation_parameters is not None and not isinstance(
            invocation_parameters, PromptGoogleInvocationParameters
        ):
            raise ValueError("invocation_parameters must be a PromptGoogleInvocationParameters")
        text_chunks: list[TextChunk] = []
        tool_call_chunks: defaultdict[ToolCallID, list[ToolCallChunk]] = defaultdict(list)
        contents, config = self._google_prepare_generate_content(
            messages=messages,
            tools=tools,
            response_format=response_format,
            invocation_parameters=invocation_parameters,
            span=span,
        )
        if not stream_model_output:
            async with self._client_factory() as client:
                response = await client.models.generate_content(
                    model=self.model_name,
                    contents=contents,
                    config=config,
                )
                span.set_attribute(OUTPUT_VALUE, response.model_dump_json(exclude_none=True))
                span.set_attribute(OUTPUT_MIME_TYPE, OpenInferenceMimeTypeValues.JSON.value)
                for chunk in self._iter_gemini_response_chunks(response, span):
                    if isinstance(chunk, TextChunk):
                        text_chunks.append(chunk)
                    elif isinstance(chunk, ToolCallChunk):
                        tool_call_chunks[chunk.id].append(chunk)
                    yield chunk
            if text_chunks or tool_call_chunks:
                span.set_attributes(dict(_llm_output_messages(text_chunks, tool_call_chunks)))
            return

        async with self._client_factory() as client:
            gemini_stream = await client.models.generate_content_stream(
                model=self.model_name,
                contents=contents,
                config=config,
            )
            async for event in gemini_stream:
                for chunk in self._iter_gemini_response_chunks(event, span):
                    if isinstance(chunk, TextChunk):
                        text_chunks.append(chunk)
                    elif isinstance(chunk, ToolCallChunk):
                        tool_call_chunks[chunk.id].append(chunk)
                    yield chunk
        if text_chunks or tool_call_chunks:
            span.set_attributes(dict(_llm_output_messages(text_chunks, tool_call_chunks)))
            if output_attrs := _output_attributes(text_chunks, tool_call_chunks):
                span.set_attributes(output_attrs)

    def _build_google_messages(
        self,
        messages: Sequence[PlaygroundMessage],
    ) -> tuple[list["ContentUnionDict"], str]:
        """Build Google messages following the standard pattern - process ALL messages."""
        google_messages: list["ContentUnionDict"] = []
        system_prompts = []
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            if role == ChatCompletionMessageRole.USER:
                google_messages.append({"role": "user", "parts": [{"text": content}]})
            elif role == ChatCompletionMessageRole.AI:
                google_messages.append({"role": "model", "parts": [{"text": content}]})
            elif role == ChatCompletionMessageRole.SYSTEM:
                system_prompts.append(content)
            elif role == ChatCompletionMessageRole.TOOL:
                raise NotImplementedError
            else:
                assert_never(role)

        return google_messages, "\n".join(system_prompts)


GEMINI_4_MODELS = [
    "gemini-helium",
    "gemini-4-neon",
    "gemini-4-hydrogen",
    "gemini-4-carbon",
]

GEMINI_3_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.1-pro-preview",
    "gemini-3-flash-preview",
]


@register_client(
    model_type="CHAT",
    provider_key=GenerativeProviderKey.GOOGLE,
    model_names=[
        *GEMINI_4_MODELS,
        *GEMINI_3_MODELS,
        "gemma-4-31b-it",
        "gemma-4-26b-a4b-it",
    ],
)
class GoogleGemini3Client(GoogleClient):
    async def chat_completion_create(
        self,
        *,
        messages: Sequence[PlaygroundMessage],
        tools: PromptTools | None,
        response_format: PromptResponseFormat | None = None,
        invocation_parameters: PromptInvocationParameters | None = None,
        tracer: Tracer | None = None,
        otel_context: OtelContext | None = None,
        stream_model_output: bool = True,
    ) -> AsyncIterator[ChatCompletionChunk]:
        if invocation_parameters is not None and not isinstance(
            invocation_parameters, PromptGoogleInvocationParameters
        ):
            raise ValueError("invocation_parameters must be a PromptGoogleInvocationParameters")
        async for chunk in super().chat_completion_create(
            messages=messages,
            tools=tools,
            response_format=response_format,
            invocation_parameters=invocation_parameters,
            tracer=tracer,
            otel_context=otel_context,
            stream_model_output=stream_model_output,
        ):
            yield chunk


def initialize_chat_clients() -> None:
    """
    Ensure that all chat clients are registered at import time.
    """
    pass


LLM_TOKEN_COUNT_PROMPT = SpanAttributes.LLM_TOKEN_COUNT_PROMPT
LLM_TOKEN_COUNT_COMPLETION = SpanAttributes.LLM_TOKEN_COUNT_COMPLETION
LLM_TOKEN_COUNT_TOTAL = SpanAttributes.LLM_TOKEN_COUNT_TOTAL
LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ = SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ
LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_WRITE = (
    SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_WRITE
)
LLM_TOKEN_COUNT_PROMPT_DETAILS_AUDIO = SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_AUDIO
LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING = (
    SpanAttributes.LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING
)
LLM_TOKEN_COUNT_COMPLETION_DETAILS_AUDIO = SpanAttributes.LLM_TOKEN_COUNT_COMPLETION_DETAILS_AUDIO


if TYPE_CHECKING:

    class _HttpxClientBase(wrapt.ObjectProxy[httpx2.AsyncClient], httpx2.AsyncClient):  # type: ignore[misc]
        pass

else:
    _HttpxClientBase = wrapt.ObjectProxy


class _HttpxClient(_HttpxClientBase):
    """Records the outgoing request URL on the span without altering the request.

    Takes ``base_url`` from the SDK client because a custom ``http_client`` passed to the
    SDK does not have ``base_url`` set on the wrapped ``httpx.AsyncClient``.
    """

    def __init__(
        self,
        wrapped: httpx2.AsyncClient,
        span: OTelSpan,
        base_url: "httpx2.URL",
    ):
        super().__init__(wrapped)
        self._self_span = span
        self._self_base_path: str = base_url.path

    async def send(self, request: httpx2.Request, **kwargs: Any) -> httpx2.Response:
        self._self_span.set_attribute(URL_FULL, str(request.url))
        self._self_span.set_attribute(URL_PATH, request.url.path.removeprefix(self._self_base_path))
        return await self.__wrapped__.send(request, **kwargs)


CustomProviderId: TypeAlias = int


async def get_chat_client(
    *,
    model_provider: ModelProvider,
    model_name: str,
    session: AsyncSession,
    decrypt: Callable[[bytes], bytes],
    credentials: Sequence[GenerativeCredentialInput] | None = None,
    connection: CustomProviderId | ConnectionConfig | None = None,
    headers: dict[str, str] | None = None,
) -> "ChatClient[Any]":
    """
    Create a chat client for the given model configuration.

    Resolves credentials and configuration, then returns a client ready for
    chat completions.  This is the single public entry point; callers should
    never need to call the builtin/custom helpers directly.

    Args:
        model_provider: Canonical model provider enum (DB-level type).
        model_name: Model name (or Azure deployment name).
        session: Async database session (used for secret resolution and
            custom-provider lookup).
        decrypt: Decryption function for encrypted values in the database.
        credentials: Optional explicit credentials (highest priority).
        connection: ``None`` = builtin provider with defaults. A positive int =
            custom provider row id. Otherwise an SDK-specific ``ConnectionConfig``
            for builtin provider overrides.
        headers: Extra HTTP headers passed to the SDK client (ephemeral,
            not persisted in ConnectionConfig).
    """
    if isinstance(connection, int):
        custom_provider_id = connection
        provider_record = await session.get(
            models.GenerativeModelCustomProvider, custom_provider_id
        )
        if not provider_record:
            raise NotFound(f"Custom provider with ID {custom_provider_id} not found")

        if not is_sdk_compatible_with_model_provider(provider_record.sdk, model_provider):
            raise BadRequest(
                f"Custom provider '{provider_record.name}' has SDK '{provider_record.sdk}' "
                f"which is not compatible with model provider '{model_provider.value}'."
            )

        return await _get_custom_provider_client(
            provider_record=provider_record,
            model_name=model_name,
            extra_headers=headers,
            decrypt=decrypt,
        )

    return await _get_builtin_provider_client(
        model_provider=model_provider,
        model_name=model_name,
        connection=connection,
        headers=headers,
        session=session,
        decrypt=decrypt,
        credentials=credentials,
    )


def get_openai_client_class(
    provider_key: "GenerativeProviderKey",
    model_name: str,
    openai_api_type: Optional["OpenAIApiType"] = None,
) -> Optional[type["ChatClient[Any]"]]:
    """
    Select the OpenAI/Azure client class for a provider, model, and API type.

    The source of truth for the builtin-provider path, including the default when no
    API type is configured. The client registry is not consulted: it carries the
    model catalog, not routing.

    Custom providers do not resolve through here -- their SDK type does not identify
    the model family, so model-name-based specialization is not sound for them.

    Args:
        provider_key: The generative provider (OPENAI, AZURE_OPENAI, etc.)
        model_name: The name of the model
        openai_api_type: The API type (CHAT_COMPLETIONS or RESPONSES). If None,
            the provider's default for that model applies.

    Returns:
        The client class, or None for non-OpenAI providers, whose callers fall
        back to the registry.
    """
    from phoenix.server.api.types.GenerativeProvider import GenerativeProviderKey

    if provider_key == GenerativeProviderKey.OPENAI:
        if openai_api_type == OpenAIApiType.CHAT_COMPLETIONS:
            return OpenAIChatCompletionsClient
        elif openai_api_type == OpenAIApiType.RESPONSES:
            return OpenAIResponsesClient
        # Unconfigured default: Responses, except the models predating it. Reasoning
        # models cannot use /v1/chat/completions when function tools are present.
        if model_name in OPENAI_CHAT_COMPLETIONS_MODELS:
            return OpenAIChatCompletionsClient
        return OpenAIResponsesClient

    elif provider_key == GenerativeProviderKey.AZURE_OPENAI:
        if openai_api_type == OpenAIApiType.CHAT_COMPLETIONS:
            return AzureOpenAIChatCompletionsClient
        elif openai_api_type == OpenAIApiType.RESPONSES:
            return AzureOpenAIResponsesClient
        # Unconfigured default: Chat Completions, since an Azure deployment may not
        # expose /v1/responses. Reasoning models go to Responses regardless -- they
        # cannot use /v1/chat/completions when function tools are present.
        if model_name in OPENAI_REASONING_MODELS:
            return AzureOpenAIResponsesClient
        return AzureOpenAIChatCompletionsClient

    # For non-OpenAI providers, return None to signal caller should use registry
    return None


class _BuiltinSDKFields(NamedTuple):
    base_url: str | None = None
    endpoint: str | None = None  # Azure
    region: str | None = None  # AWS
    openai_api_type: OpenAIApiType | None = None


def _builtin_sdk_fields_from_connection(
    model_provider: ModelProvider,
    connection: ConnectionConfig | None,
) -> _BuiltinSDKFields:
    """Map persisted ConnectionConfig to fields used by builtin SDK client setup."""
    if connection is None:
        return _BuiltinSDKFields()
    provider_key = GenerativeProviderKey.from_model_provider(model_provider)
    if connection.type == "openai" and provider_key in OPENAI_SDK_STYLE_PROVIDER_KEYS:
        return _BuiltinSDKFields(
            base_url=connection.base_url,
            openai_api_type=OpenAIApiType(connection.openai_api_type),
        )
    if connection.type == "azure_openai" and provider_key is GenerativeProviderKey.AZURE_OPENAI:
        return _BuiltinSDKFields(
            endpoint=connection.azure_endpoint,
            openai_api_type=OpenAIApiType(connection.openai_api_type),
        )
    if connection.type == "anthropic" and provider_key is GenerativeProviderKey.ANTHROPIC:
        return _BuiltinSDKFields(base_url=connection.base_url)
    if connection.type == "google_genai" and provider_key is GenerativeProviderKey.GOOGLE:
        return _BuiltinSDKFields(base_url=connection.base_url)
    if connection.type == "aws_bedrock" and provider_key is GenerativeProviderKey.AWS:
        return _BuiltinSDKFields(region=connection.region_name)
    return _BuiltinSDKFields()


def _endpoint(
    provider_key: GenerativeProviderKey,
    sdk: Literal["openai", "anthropic", "google_genai"],
    *,
    other_api_key_env_vars: tuple[str, ...] = (),
    **settings: Any,
) -> tuple[GenerativeProviderKey, BuiltInEndpoint]:
    return provider_key, BuiltInEndpoint(
        label=provider_key.value,
        sdk=sdk,
        api_key_env_vars=credential_env_vars(provider_key) + other_api_key_env_vars,
        **settings,
    )


def _openai_compatible(
    provider_key: GenerativeProviderKey, default_base_url: str
) -> tuple[GenerativeProviderKey, BuiltInEndpoint]:
    (api_key_env_var,) = credential_env_vars(provider_key)
    return _endpoint(
        provider_key,
        "openai",
        base_url_env_var=api_key_env_var.removesuffix("_API_KEY") + "_BASE_URL",
        default_base_url=default_base_url,
    )


CHAT_ENDPOINTS: Mapping[GenerativeProviderKey, BuiltInEndpoint] = dict(
    [
        _endpoint(
            GenerativeProviderKey.OPENAI,
            "openai",
            base_url_env_var="OPENAI_BASE_URL",
            sdk_base_url="https://api.openai.com/v1",
            organization_env_var="OPENAI_ORG_ID",
            project_env_var="OPENAI_PROJECT_ID",
        ),
        _endpoint(
            GenerativeProviderKey.ANTHROPIC,
            "anthropic",
            base_url_env_var="ANTHROPIC_BASE_URL",
            sdk_base_url="https://api.anthropic.com",
        ),
        _endpoint(
            GenerativeProviderKey.GOOGLE,
            "google_genai",
            other_api_key_env_vars=("GOOGLE_API_KEY",),
            sdk_base_url="https://generativelanguage.googleapis.com",
        ),
        _endpoint(
            GenerativeProviderKey.OLLAMA,
            "openai",
            base_url_env_var="OLLAMA_BASE_URL",
            base_url_required=True,
        ),
        _openai_compatible(GenerativeProviderKey.DEEPSEEK, "https://api.deepseek.com"),
        _openai_compatible(GenerativeProviderKey.XAI, "https://api.x.ai/v1"),
        _openai_compatible(GenerativeProviderKey.CEREBRAS, "https://api.cerebras.ai/v1"),
        _openai_compatible(
            GenerativeProviderKey.FIREWORKS,
            "https://api.fireworks.ai/inference/v1",
        ),
        _openai_compatible(GenerativeProviderKey.GROQ, "https://api.groq.com/openai/v1"),
        _openai_compatible(GenerativeProviderKey.MOONSHOT, "https://api.moonshot.ai/v1"),
        _openai_compatible(GenerativeProviderKey.MINIMAX, "https://api.minimax.io/v1"),
        _openai_compatible(GenerativeProviderKey.PERPLEXITY, "https://api.perplexity.ai"),
        _openai_compatible(GenerativeProviderKey.TOGETHER, "https://api.together.xyz/v1"),
        _openai_compatible(GenerativeProviderKey.ZAI, "https://api.z.ai/api/paas/v4"),
        _openai_compatible(GenerativeProviderKey.META, "https://api.meta.ai/v1"),
        _openai_compatible(GenerativeProviderKey.OPENROUTER, "https://openrouter.ai/api/v1"),
    ]
)


async def _builtin_chat_config(
    provider_key: GenerativeProviderKey,
    connection: _BuiltinSDKFields,
    *,
    credentials: Sequence[GenerativeCredentialInput] | None,
    session: AsyncSession,
    decrypt: Callable[[bytes], bytes],
) -> GenerativeModelCustomerProviderConfigType:
    if endpoint := CHAT_ENDPOINTS.get(provider_key):
        return await resolve_builtin_config(
            endpoint,
            base_url=connection.base_url,
            credentials=credentials,
            session=session,
            decrypt=decrypt,
        )
    if provider_key is GenerativeProviderKey.AZURE_OPENAI:
        return await resolve_azure_openai_config(
            endpoint=connection.endpoint,
            credentials=credentials,
            session=session,
            decrypt=decrypt,
        )
    if provider_key is GenerativeProviderKey.AWS:
        names = ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN")
        values = {name: get_credential_from_input(credentials, name) for name in names}
        if not values["AWS_ACCESS_KEY_ID"] or not values["AWS_SECRET_ACCESS_KEY"]:
            secrets = await resolve_secrets(session, decrypt, *names)
            values = {name: values[name] or secrets.get(name) for name in names}
        values = {name: values[name] or getenv(name) or None for name in names}
        access_key_id = values["AWS_ACCESS_KEY_ID"]
        secret_access_key = values["AWS_SECRET_ACCESS_KEY"]
        return AWSBedrockCustomProviderConfig(
            aws_bedrock_authentication_method=AWSBedrockAuthenticationMethodAccessKeys(
                aws_access_key_id=access_key_id,
                aws_secret_access_key=secret_access_key,
                aws_session_token=values["AWS_SESSION_TOKEN"],
            )
            if access_key_id and secret_access_key
            else AuthenticationMethodDefaultCredentials(),
            aws_bedrock_client_kwargs=AWSBedrockClientKwargs(
                region_name=(connection.region or "").strip() or getenv("AWS_REGION") or "us-east-1"
            ),
        )
    raise BadRequest(f"{provider_key.value} offers no chat models.")


def _client_factory(
    config: GenerativeModelCustomerProviderConfigType, headers: dict[str, str] | None
) -> ClientFactory[Any]:
    try:
        return config.get_client_factory(extra_headers=headers)
    except ImportError as e:
        raise BadRequest(str(e))
    except Exception as e:
        raise BadRequest(f"Failed to create {config.type} client factory: {e}")


def _chat_client_class(
    config: GenerativeModelCustomerProviderConfigType, model_name: str
) -> type[ChatClient[Any]]:
    """The chat client for a config's SDK.

    The openai/azure_openai SDK configs serve any OpenAI-compatible endpoint --
    DeepSeek, xAI, Ollama, Groq, Together and others (see
    is_sdk_compatible_with_model_provider). A model name matching an OpenAI model
    does not mean OpenAI is behind it, so the reasoning-model specializations,
    which rewrite `system` to `developer`, apply only to the built-in OpenAI and Azure
    providers (see ``get_openai_client_class``).
    """
    if config.type == "openai":
        if config.openai_api_type == "responses":
            return OpenAIResponsesClient
        return OpenAIChatCompletionsClient
    if config.type == "azure_openai":
        if config.openai_api_type == "responses":
            return AzureOpenAIResponsesClient
        return AzureOpenAIChatCompletionsClient
    if config.type == "anthropic":
        return AnthropicClient
    if config.type == "aws_bedrock":
        return BedrockClient
    if config.type == "google_genai":
        return GoogleGemini3Client
    if config.type == "typesafe":
        raise BadRequest("This provider serves decision models only.")
    assert_never(config)


async def _get_builtin_provider_client(
    model_provider: ModelProvider,
    model_name: str,
    connection: ConnectionConfig | None,
    headers: dict[str, str] | None,
    session: AsyncSession,
    decrypt: Callable[[bytes], bytes],
    credentials: Sequence[GenerativeCredentialInput] | None = None,
) -> "ChatClient[Any]":
    """
    Create a chat client from a builtin provider configuration.

    Credentials are resolved in priority order:
    1. Explicitly provided credentials
    2. Encrypted secrets in the database
    3. Environment variables
    """
    provider_key = GenerativeProviderKey.from_model_provider(model_provider)
    # Chat completion needs a registered chat client; decision-only providers have none.
    require_chat_provider(provider_key)
    sdk = _builtin_sdk_fields_from_connection(model_provider, connection)
    config = await _builtin_chat_config(
        provider_key, sdk, credentials=credentials, session=session, decrypt=decrypt
    )
    client_class = get_openai_client_class(
        provider_key, model_name, sdk.openai_api_type
    ) or _chat_client_class(config, model_name)
    return client_class(
        client_factory=_client_factory(config, dict(headers) if headers else None),
        model_name=model_name,
        provider=GENERATIVE_PROVIDER_KEY_TO_PROVIDER_STRING[provider_key],
    )


async def _get_custom_provider_client(
    provider_record: models.GenerativeModelCustomProvider,
    model_name: str,
    extra_headers: dict[str, str] | None,
    decrypt: Callable[[bytes], bytes],
) -> "ChatClient[Any]":
    """
    Create a chat client from a custom provider stored in the database.

    Decrypts the provider configuration and creates the appropriate SDK client.

    Raises:
        BadRequest: If decryption or parsing fails, the provider serves no chat models,
            or client creation fails.
    """
    try:
        decrypted_data = decrypt(provider_record.config)
    except Exception:
        raise BadRequest("Failed to decrypt custom provider config")

    try:
        config = GenerativeModelCustomerProviderConfig.model_validate_json(decrypted_data)
    except ValidationError:
        raise BadRequest("Failed to parse custom provider config")

    cfg = config.root
    if cfg.type == "typesafe":
        raise BadRequest(
            f"Custom provider '{provider_record.name}' serves decision models only; "
            "choose a provider with chat models."
        )
    check_provider_base_urls(cfg)
    return _chat_client_class(cfg, model_name)(
        client_factory=_client_factory(cfg, dict(extra_headers) if extra_headers else None),
        model_name=model_name,
        provider=provider_record.provider,
    )


def llm_span_kind() -> Iterator[tuple[str, Any]]:
    yield OPENINFERENCE_SPAN_KIND, LLM


def llm_model_name(model_name: str) -> Iterator[tuple[str, Any]]:
    yield LLM_MODEL_NAME, model_name


def llm_input_messages(
    messages: Iterable[PlaygroundMessage],
) -> Iterator[tuple[str, Any]]:
    oi_messages = [_playground_message_to_oi_message(message) for message in messages]
    yield from oi.get_llm_input_message_attributes(oi_messages).items()


def _playground_message_to_oi_message(message: PlaygroundMessage) -> oi.Message:
    oi_message = oi.Message()
    if (role := message.get("role")) is not None:
        oi_message["role"] = role.value.lower()
    if (content := message.get("content")) is not None:
        oi_message["content"] = content
    if (tool_call_id := message.get("tool_call_id")) is not None:
        oi_message["tool_call_id"] = tool_call_id
    if (tool_calls := message.get("tool_calls")) is not None:
        oi_message["tool_calls"] = [
            _playground_tool_call_to_oi_tool_call(tool_call) for tool_call in tool_calls
        ]
    return oi_message


def _playground_tool_call_to_oi_tool_call(tool_call: PlaygroundToolCall) -> oi.ToolCall:
    oi_tool_call = oi.ToolCall()
    if (id := tool_call.get("id")) is not None:
        oi_tool_call["id"] = id
    if (function := tool_call.get("function")) is not None:
        oi_tool_call_function = oi.ToolCallFunction()
        if (name := function.get("name")) is not None:
            oi_tool_call_function["name"] = name
        if (arguments := function.get("arguments")) is not None:
            oi_tool_call_function["arguments"] = safe_json_dumps(arguments)
        if oi_tool_call_function:
            oi_tool_call["function"] = oi_tool_call_function
    return oi_tool_call


def _merge_tool_call_chunks_for_output(
    tool_call_chunks: defaultdict[ToolCallID, list[ToolCallChunk]],
) -> list[dict[str, Any]]:
    merged = []
    for tool_id, chunks in tool_call_chunks.items():
        if not chunks:
            continue
        first = chunks[0]
        if not first or not hasattr(first, "function"):
            continue
        arguments = "".join(c.function.arguments for c in chunks if c and hasattr(c, "function"))
        merged.append(
            {
                "id": tool_id,
                "function": {
                    "name": first.function.name or "",
                    "arguments": arguments or "{}",
                },
            }
        )
    return merged


def _output_attributes(
    text_chunks: list[TextChunk],
    tool_call_chunks: defaultdict[ToolCallID, list[ToolCallChunk]],
) -> dict[str, Any]:
    """Return output span attributes via openinference-instrumentation.

    For text-only responses, the output value is the plain text string.
    When tool calls are present, the output is wrapped in a messages structure
    to match the standard chat completion response format.
    """
    content = "".join(chunk.content for chunk in text_chunks)
    merged_tool_calls = _merge_tool_call_chunks_for_output(tool_call_chunks)
    if merged_tool_calls:
        message: dict[str, Any] = {"role": "assistant"}
        if content:
            message["content"] = content
        message["tool_calls"] = jsonify(merged_tool_calls)
        return get_output_attributes({"messages": [message]})
    if content:
        return get_output_attributes(content)
    return {}


def _llm_output_messages(
    text_chunks: list[TextChunk],
    tool_call_chunks: defaultdict[ToolCallID, list[ToolCallChunk]],
) -> Iterator[tuple[str, Any]]:
    yield f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"
    if content := "".join(chunk.content for chunk in text_chunks):
        yield f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", content
    for tool_call_index, (_tool_call_id, tool_call_chunks_) in enumerate(tool_call_chunks.items()):
        if _tool_call_id:
            yield (
                f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.{tool_call_index}.{TOOL_CALL_ID}",
                _tool_call_id,
            )
        if tool_call_chunks_ and (name := tool_call_chunks_[0].function.name):
            yield (
                f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.{tool_call_index}.{TOOL_CALL_FUNCTION_NAME}",
                name,
            )
        if arguments := "".join(chunk.function.arguments for chunk in tool_call_chunks_):
            yield (
                f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.{tool_call_index}.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                arguments,
            )


JSON = OpenInferenceMimeTypeValues.JSON.value
TEXT = OpenInferenceMimeTypeValues.TEXT.value

LLM = OpenInferenceSpanKindValues.LLM.value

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
LLM_TOOLS = SpanAttributes.LLM_TOOLS
LLM_TOKEN_COUNT_PROMPT = SpanAttributes.LLM_TOKEN_COUNT_PROMPT
LLM_TOKEN_COUNT_COMPLETION = SpanAttributes.LLM_TOKEN_COUNT_COMPLETION
METADATA = SpanAttributes.METADATA

MESSAGE_CONTENT = MessageAttributes.MESSAGE_CONTENT
MESSAGE_ROLE = MessageAttributes.MESSAGE_ROLE
MESSAGE_TOOL_CALLS = MessageAttributes.MESSAGE_TOOL_CALLS

TOOL_CALL_ID = ToolCallAttributes.TOOL_CALL_ID
TOOL_CALL_FUNCTION_NAME = ToolCallAttributes.TOOL_CALL_FUNCTION_NAME
TOOL_CALL_FUNCTION_ARGUMENTS_JSON = ToolCallAttributes.TOOL_CALL_FUNCTION_ARGUMENTS_JSON
TOOL_CALL_ID = ToolCallAttributes.TOOL_CALL_ID
MESSAGE_TOOL_CALL_ID = MessageAttributes.MESSAGE_TOOL_CALL_ID
TOOL_JSON_SCHEMA = ToolAttributes.TOOL_JSON_SCHEMA
