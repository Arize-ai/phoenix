import asyncio
import json
import re
from collections import Counter
from datetime import datetime
from typing import Any, AsyncIterator, Awaitable, Callable, Mapping, Optional, cast
from unittest.mock import AsyncMock, MagicMock, patch

import anyio
import pytest
from openinference.semconv.trace import (
    MessageAttributes,
    OpenInferenceMimeTypeValues,
    OpenInferenceSpanKindValues,
    SpanAttributes,
    ToolAttributes,
    ToolCallAttributes,
)
from opentelemetry.context import Context as OtelContext
from opentelemetry.semconv.attributes.url_attributes import URL_FULL, URL_PATH
from sqlalchemy import select, update
from strawberry.relay.types import GlobalID
from vcr.request import Request as VCRRequest  # type: ignore[import-untyped]

from phoenix.db import models
from phoenix.db.types.annotation_configs import (
    AnnotationType,
    CategoricalAnnotationValue,
    CategoricalOutputConfig,
    OptimizationDirection,
)
from phoenix.db.types.evaluator_definition import (
    EvaluatorSource,
    InlineDecisionEvaluatorDefinition,
)
from phoenix.db.types.evaluators import InputMapping
from phoenix.db.types.experiment_config import OpenAIConnectionConfig
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import (
    AuthenticationMethodApiKey,
    GenerativeModelCustomerProviderConfig,
    OpenAICustomProviderConfig,
)
from phoenix.db.types.prompts import PromptMessageRole, PromptTemplateFormat
from phoenix.server.api import subscriptions
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.api.helpers.decision_clients import (
    DecisionResponse,
    PredicateAnswer,
    RefusalAnswer,
    TypeSafeDecisionClient,
)
from phoenix.server.api.input_types.ChatCompletionInput import ChatCompletionInput
from phoenix.server.api.input_types.ExperimentsOverDatasetInput import (
    ExperimentsOverDatasetInput,
    ExperimentTaskInput,
    PromptTaskInput,
)
from phoenix.server.api.input_types.PromptInvocationParametersInput import (
    AnthropicThinkingEnabledInput,
    PromptAnthropicInvocationParametersInput,
    PromptAnthropicThinkingConfigInput,
    PromptInvocationParametersInput,
    PromptOpenAIInvocationParametersInput,
)
from phoenix.server.api.input_types.PromptVersionInput import (
    ChatPromptVersionInput,
    ContentPartInput,
    PromptChatTemplateInput,
    PromptMessageInput,
    TextContentValueInput,
)
from phoenix.server.api.subscriptions import (
    _stream_experiments_over_dataset,
    _stream_single_chat_completion,
)
from phoenix.server.api.types.ChatCompletionSubscriptionPayload import (
    ChatCompletionSubscriptionError,
    ChatCompletionSubscriptionExperiment,
    ChatCompletionSubscriptionPayload,
    ChatCompletionSubscriptionResult,
    EvaluationChunk,
    TextChunk,
    ToolCallChunk,
)
from phoenix.server.api.types.Dataset import Dataset
from phoenix.server.api.types.DatasetExample import DatasetExample
from phoenix.server.api.types.DatasetVersion import DatasetVersion
from phoenix.server.api.types.Evaluator import DatasetEvaluator
from phoenix.server.api.types.Experiment import Experiment
from phoenix.server.api.types.GenerativeProvider import GenerativeProviderKey
from phoenix.server.api.types.node import from_global_id
from phoenix.server.daemons.experiment_runner import (
    ExperimentRunner,
    RunningExperiment,
    TaskWorkItem,
    WorkItem,
)
from phoenix.server.encryption import EncryptionService
from phoenix.server.experiments.utils import is_experiment_project_name
from phoenix.server.sandbox.result_protocol import PHOENIX_RESULT_BEGIN, PHOENIX_RESULT_END
from phoenix.server.sandbox.types import BaseNoSessionBackend, ExecutionResult
from phoenix.server.types import DbSessionFactory
from phoenix.trace.attributes import flatten, get_attribute_value
from phoenix.tracers import Tracer
from tests.unit._helpers import verify_experiment_examples_junction_table
from tests.unit.graphql import AsyncGraphQLClient
from tests.unit.server.evaluators.test_decision_evaluator_resume import _bind_judge
from tests.unit.vcr import CustomVCR


def _assert_spans_equal(span: Mapping[str, Any], subscription_span: Mapping[str, Any]) -> None:
    """
    Compare two span dictionaries with relaxed floating-point comparison for latencyMs.
    SQLite's floating-point arithmetic produces slightly different results than Python.
    """
    # Check that both have the same keys
    assert span.keys() == subscription_span.keys(), (
        f"Span keys don't match: {span.keys()} vs {subscription_span.keys()}"
    )

    # Compare each field
    for key in span.keys():
        if key == "latencyMs":
            # Use relaxed comparison for latencyMs due to SQLite precision
            span_latency = span[key]
            subscription_latency = subscription_span[key]
            if span_latency is not None and subscription_latency is not None:
                assert abs(span_latency - subscription_latency) <= 2.0, (
                    f"latencyMs difference too large: {span_latency} vs {subscription_latency}"
                )
            else:
                assert span_latency == subscription_latency
        else:
            # Strict equality for all other fields
            assert span[key] == subscription_span[key], f"Mismatch in field '{key}'"


class TestChatCompletionSubscription:
    QUERY = """
      subscription ChatCompletionSubscription($input: ChatCompletionInput!) {
        chatCompletion(input: $input) {
          __typename
          ... on TextChunk {
            content
          }
          ... on ToolCallChunk {
            id
            function {
              name
              arguments
            }
          }
          ... on ChatCompletionSubscriptionResult {
            span {
              ...SpanFragment
            }
          }
          ... on ChatCompletionSubscriptionError {
            message
          }
          ... on EvaluationChunk {
            experimentRunEvaluation {
              name
              label
              score
              explanation
              annotatorKind
            }
          }
        }
      }

      query SpanQuery($spanId: ID!) {
        span: node(id: $spanId) {
          ... on Span {
            ...SpanFragment
          }
        }
      }

      fragment SpanFragment on Span {
        id
        name
        statusCode
        statusMessage
        startTime
        endTime
        latencyMs
        parentId
        spanKind
        context {
          spanId
          traceId
        }
        attributes
        metadata
        numDocuments
        tokenCountTotal
        tokenCountPrompt
        tokenCountCompletion
        input {
          mimeType
          value
        }
        output {
          mimeType
          value
        }
        events {
          name
          message
          timestamp
        }
        cumulativeTokenCountTotal
        cumulativeTokenCountPrompt
        cumulativeTokenCountCompletion
        propagatedStatusCode
      }
    """

    async def test_invocation_parameter_validation_error_is_emitted(
        self,
        db: DbSessionFactory,
    ) -> None:
        class Client:
            async def chat_completion_create(self, **_: Any) -> AsyncIterator[None]:
                raise AssertionError("validation should fail before the LLM client is called")
                yield

        stream = _stream_single_chat_completion(
            input=ChatCompletionInput(
                prompt_version=ChatPromptVersionInput(
                    template_format=PromptTemplateFormat.NONE,
                    template=PromptChatTemplateInput(
                        messages=[
                            PromptMessageInput(
                                role=PromptMessageRole.USER,
                                content=[
                                    ContentPartInput(text=TextContentValueInput(text="hello"))
                                ],
                            )
                        ],
                    ),
                    invocation_parameters=PromptInvocationParametersInput(
                        anthropic=PromptAnthropicInvocationParametersInput(
                            max_tokens=1024,
                            thinking=PromptAnthropicThinkingConfigInput(
                                enabled=AnthropicThinkingEnabledInput(budget_tokens=1024)
                            ),
                        )
                    ),
                    model_provider=GenerativeProviderKey.ANTHROPIC,
                    model_name="claude-3-5-sonnet-20240620",
                    tools=None,
                ),
                repetitions=1,
            ),
            llm_client=cast(Any, Client()),
            repetition_number=1,
            db=db,
            on_span_insertion=lambda _: None,
            span_cost_calculator=cast(Any, object()),
            otel_context=OtelContext(),
        )

        payloads = [payload async for payload in stream]

        assert len(payloads) == 1
        assert isinstance(payloads[0], ChatCompletionSubscriptionError)
        assert "The thinking budget must be less than max tokens." in payloads[0].message

    async def test_a_missing_key_points_to_the_api_keys_menu(
        self, gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
        variables: dict[str, Any] = {
            "input": {
                "promptVersion": {
                    "templateFormat": "NONE",
                    "template": {
                        "messages": [{"role": "USER", "content": [{"text": {"text": "hello"}}]}]
                    },
                    "modelProvider": "OPENAI",
                    "modelName": "gpt-4o",
                    "invocationParameters": {"openai": {}},
                    "tools": None,
                },
                "credentials": [],
                "repetitions": 1,
            },
        }
        with pytest.raises(
            RuntimeError,
            match=re.escape(
                "OpenAI needs an API key. Add one under API Keys, or choose another model."
            ),
        ):
            async for _ in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ChatCompletionSubscription",
            ):
                pass

    async def test_playground_timeout_setting_bounds_the_wait_for_each_chunk(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """PHOENIX_PLAYGROUND_TIMEOUT_SECONDS is what the playground waits for the next chunk."""
        monkeypatch.setenv("PHOENIX_PLAYGROUND_TIMEOUT_SECONDS", "1")
        second_chunk_released = anyio.Event()

        async def stalled_stream(
            **kwargs: Any,
        ) -> AsyncIterator[ChatCompletionSubscriptionPayload]:
            yield TextChunk(content="first", repetition_number=kwargs["repetition_number"])
            await second_chunk_released.wait()  # never set: the model stalls

        timeouts: list[int] = []
        create_task_with_timeout = subscriptions._create_task_with_timeout

        def spy(iterable: AsyncIterator[Any], timeout_in_seconds: int = 90) -> "asyncio.Task[Any]":
            timeouts.append(timeout_in_seconds)
            return create_task_with_timeout(iterable, timeout_in_seconds=timeout_in_seconds)

        monkeypatch.setattr(subscriptions, "_stream_single_chat_completion", stalled_stream)
        monkeypatch.setattr(subscriptions, "_create_task_with_timeout", spy)
        variables: dict[str, Any] = {
            "input": {
                "promptVersion": {
                    "templateFormat": "NONE",
                    "template": {
                        "messages": [{"role": "USER", "content": [{"text": {"text": "hello"}}]}]
                    },
                    "modelProvider": "OPENAI",
                    "modelName": "gpt-4o",
                    "invocationParameters": {"openai": {}},
                    "tools": None,
                },
                "repetitions": 1,
            },
        }
        with anyio.fail_after(30):  # the default of 90 seconds would trip this
            payloads = [
                payload["chatCompletion"]
                async for payload in gql_client.subscription(
                    query=self.QUERY,
                    variables=variables,
                    operation_name="ChatCompletionSubscription",
                )
            ]

        assert [payload["__typename"] for payload in payloads] == [
            TextChunk.__name__,
            ChatCompletionSubscriptionError.__name__,
        ]
        assert payloads[1]["message"] == "Playground task timed out"
        assert timeouts == [1, 1]

    async def test_openai_text_response_emits_expected_payloads_and_records_expected_span(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        custom_vcr: CustomVCR,
    ) -> None:
        variables: dict[str, Any] = {
            "input": {
                "promptVersion": {
                    "templateFormat": "NONE",
                    "template": {
                        "messages": [
                            {
                                "role": "USER",
                                "content": [
                                    {
                                        "text": {
                                            "text": "Who won the World Cup in 2018? Answer in one word"
                                        }
                                    }
                                ],
                            }
                        ]
                    },
                    "modelProvider": "OPENAI",
                    "modelName": "gpt-4",
                    "invocationParameters": {"openai": {"temperature": 0.1}},
                    "tools": None,
                },
                "connectionConfig": CHAT_COMPLETIONS_CONNECTION_CONFIG,
                "repetitions": 1,
            },
        }
        with custom_vcr.use_cassette():
            payloads = [
                payload
                async for payload in gql_client.subscription(
                    query=self.QUERY,
                    variables=variables,
                    operation_name="ChatCompletionSubscription",
                )
            ]

        # check subscription payloads
        assert payloads
        assert (last_payload := payloads.pop())["chatCompletion"][
            "__typename"
        ] == ChatCompletionSubscriptionResult.__name__
        assert all(
            payload["chatCompletion"]["__typename"] == TextChunk.__name__ for payload in payloads
        )
        response_text = "".join(payload["chatCompletion"]["content"] for payload in payloads)
        assert "france" in response_text.lower()
        subscription_span = last_payload["chatCompletion"]["span"]
        span_id = subscription_span["id"]

        # query for the span via the node interface to ensure that the span
        # recorded in the db contains identical information as the span emitted
        # by the subscription
        response = await gql_client.execute(
            query=self.QUERY, variables={"spanId": span_id}, operation_name="SpanQuery"
        )
        assert (data := response.data) is not None
        span = data["span"]
        assert json.loads(attributes := span.pop("attributes")) == json.loads(
            subscription_span.pop("attributes")
        )
        attributes = dict(flatten(json.loads(attributes)))
        _assert_spans_equal(span, subscription_span)

        # check attributes
        assert span.pop("id") == span_id
        assert span.pop("name") == "ChatCompletion"
        assert span.pop("statusCode") == "OK"
        assert not span.pop("statusMessage")
        assert span.pop("startTime")
        assert span.pop("endTime")
        assert isinstance(span.pop("latencyMs"), float)
        assert span.pop("parentId") is None
        assert span.pop("spanKind") == "llm"
        assert (context := span.pop("context")).pop("spanId")
        assert context.pop("traceId")
        assert not context
        assert span.pop("metadata") is None
        assert span.pop("numDocuments") == 0
        assert isinstance(token_count_total := span.pop("tokenCountTotal"), int)
        assert isinstance(token_count_prompt := span.pop("tokenCountPrompt"), int)
        assert isinstance(token_count_completion := span.pop("tokenCountCompletion"), int)
        assert token_count_prompt > 0
        assert token_count_completion > 0
        assert token_count_total == token_count_prompt + token_count_completion
        assert (input := span.pop("input")).pop("mimeType") == "json"
        assert (input_value := input.pop("value"))
        assert not input
        assert "api_key" not in input_value
        assert "apiKey" not in input_value
        assert (output := span.pop("output")).pop("mimeType") == "text"
        assert output.pop("value")
        assert not output
        assert not span.pop("events")
        assert isinstance(
            cumulative_token_count_total := span.pop("cumulativeTokenCountTotal"), float
        )
        assert isinstance(
            cumulative_token_count_prompt := span.pop("cumulativeTokenCountPrompt"), float
        )
        assert isinstance(
            cumulative_token_count_completion := span.pop("cumulativeTokenCountCompletion"), float
        )
        assert cumulative_token_count_total == token_count_total
        assert cumulative_token_count_prompt == token_count_prompt
        assert cumulative_token_count_completion == token_count_completion
        assert span.pop("propagatedStatusCode") == "OK"
        assert not span

        assert attributes.pop(OPENINFERENCE_SPAN_KIND) == LLM
        assert attributes.pop(LLM_MODEL_NAME) == "gpt-4-0613"
        assert attributes.pop(LLM_REQUEST_MODEL_NAME) == "gpt-4"
        assert attributes.pop(LLM_RESPONSE_MODEL_NAME) == "gpt-4-0613"
        assert isinstance(invocation_parameters := attributes.pop("llm.invocation_parameters"), str)
        assert json.loads(invocation_parameters) == {
            "temperature": 0.1,
        }
        assert attributes.pop(LLM_TOKEN_COUNT_TOTAL) == token_count_total
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT) == token_count_prompt
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION) == token_count_completion
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ) == 0
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING) == 0
        assert attributes.pop(INPUT_VALUE)
        assert attributes.pop(INPUT_MIME_TYPE) == JSON
        assert attributes.pop(OUTPUT_VALUE)
        assert attributes.pop(OUTPUT_MIME_TYPE) == TEXT
        assert attributes.pop(LLM_INPUT_MESSAGES) == [
            {
                "message": {
                    "role": "user",
                    "content": "Who won the World Cup in 2018? Answer in one word",
                }
            }
        ]
        assert attributes.pop(LLM_OUTPUT_MESSAGES) == [
            {
                "message": {
                    "role": "assistant",
                    "content": response_text,
                }
            }
        ]
        assert attributes.pop(LLM_PROVIDER) == "openai"
        assert attributes.pop(LLM_SYSTEM) == "openai"
        assert attributes.pop(URL_FULL) == "https://api.openai.com/v1/chat/completions"
        assert attributes.pop(URL_PATH) == "chat/completions"
        assert not attributes

    async def test_openai_emits_expected_payloads_and_records_expected_span_on_error(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        custom_vcr: CustomVCR,
    ) -> None:
        variables: dict[str, Any] = {
            "input": {
                "promptVersion": {
                    "templateFormat": "NONE",
                    "template": {
                        "messages": [
                            {
                                "role": "USER",
                                "content": [
                                    {
                                        "text": {
                                            "text": "Who won the World Cup in 2018? Answer in one word"
                                        }
                                    }
                                ],
                            }
                        ]
                    },
                    "modelProvider": "OPENAI",
                    "modelName": "gpt-4",
                    "invocationParameters": {"openai": {"temperature": 0.1}},
                    "tools": None,
                },
                "connectionConfig": CHAT_COMPLETIONS_CONNECTION_CONFIG,
                "repetitions": 1,
            },
        }
        with custom_vcr.use_cassette():
            payloads = [
                payload
                async for payload in gql_client.subscription(
                    query=self.QUERY,
                    variables=variables,
                    operation_name="ChatCompletionSubscription",
                )
            ]

        # check subscription payloads
        assert len(payloads) == 2
        assert (error_payload := payloads[0])["chatCompletion"][
            "__typename"
        ] == ChatCompletionSubscriptionError.__name__
        assert "401" in (status_message := error_payload["chatCompletion"]["message"])
        assert "api key" in status_message.lower()
        assert (last_payload := payloads.pop())["chatCompletion"][
            "__typename"
        ] == ChatCompletionSubscriptionResult.__name__
        subscription_span = last_payload["chatCompletion"]["span"]
        span_id = subscription_span["id"]

        # query for the span via the node interface to ensure that the span
        # recorded in the db contains identical information as the span emitted
        # by the subscription
        response = await gql_client.execute(
            query=self.QUERY, variables={"spanId": span_id}, operation_name="SpanQuery"
        )
        assert (data := response.data) is not None
        span = data["span"]
        assert json.loads(attributes := span.pop("attributes")) == json.loads(
            subscription_span.pop("attributes")
        )
        attributes = dict(flatten(json.loads(attributes)))
        _assert_spans_equal(span, subscription_span)

        # check attributes
        assert span.pop("id") == span_id
        assert span.pop("name") == "ChatCompletion"
        assert span.pop("statusCode") == "ERROR"
        assert span.pop("statusMessage") == status_message
        assert span.pop("startTime")
        assert span.pop("endTime")
        assert isinstance(span.pop("latencyMs"), float)
        assert span.pop("parentId") is None
        assert span.pop("spanKind") == "llm"
        assert (context := span.pop("context")).pop("spanId")
        assert context.pop("traceId")
        assert not context
        assert span.pop("metadata") is None
        assert span.pop("numDocuments") == 0
        assert span.pop("tokenCountTotal") == 0
        assert span.pop("tokenCountPrompt") is None
        assert span.pop("tokenCountCompletion") is None
        assert (input := span.pop("input")).pop("mimeType") == "json"
        assert (input_value := input.pop("value"))
        assert not input
        assert "api_key" not in input_value
        assert "apiKey" not in input_value
        assert span.pop("output") is None
        assert (events := span.pop("events"))
        assert len(events) == 1
        assert (event := events[0])
        assert event.pop("name") == "exception"
        assert event.pop("message") == status_message
        assert datetime.fromisoformat(event.pop("timestamp"))
        assert not event
        assert isinstance(
            cumulative_token_count_total := span.pop("cumulativeTokenCountTotal"), float
        )
        assert isinstance(
            cumulative_token_count_prompt := span.pop("cumulativeTokenCountPrompt"), float
        )
        assert isinstance(
            cumulative_token_count_completion := span.pop("cumulativeTokenCountCompletion"), float
        )
        assert cumulative_token_count_total == 0
        assert cumulative_token_count_prompt == 0
        assert cumulative_token_count_completion == 0
        assert span.pop("propagatedStatusCode") == "ERROR"
        assert not span

        assert attributes.pop(OPENINFERENCE_SPAN_KIND) == LLM
        assert attributes.pop(LLM_MODEL_NAME) == "gpt-4"
        assert isinstance(invocation_parameters := attributes.pop("llm.invocation_parameters"), str)
        assert json.loads(invocation_parameters) == {
            "temperature": 0.1,
        }
        assert attributes.pop(INPUT_VALUE)
        assert attributes.pop(INPUT_MIME_TYPE) == JSON
        assert attributes.pop(LLM_INPUT_MESSAGES) == [
            {
                "message": {
                    "role": "user",
                    "content": "Who won the World Cup in 2018? Answer in one word",
                }
            }
        ]
        assert attributes.pop(LLM_PROVIDER) == "openai"
        assert attributes.pop(LLM_SYSTEM) == "openai"
        assert attributes.pop(URL_FULL) == "https://api.openai.com/v1/chat/completions"
        assert attributes.pop(URL_PATH) == "chat/completions"
        assert not attributes

    async def test_openai_tool_call_response_emits_expected_payloads_and_records_expected_span(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        custom_vcr: CustomVCR,
    ) -> None:
        get_current_weather_tool_schema: dict[str, Any] = {
            "type": "function",
            "function": {
                "name": "get_current_weather",
                "description": "Get the current weather in a given location",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {
                            "type": "string",
                            "description": "The city name, e.g. San Francisco",
                        },
                    },
                    "required": ["location"],
                },
                "strict": None,
            },
        }
        variables: dict[str, Any] = {
            "input": {
                "promptVersion": {
                    "templateFormat": "NONE",
                    "template": {
                        "messages": [
                            {
                                "role": "USER",
                                "content": [
                                    {"text": {"text": "How's the weather in San Francisco?"}}
                                ],
                            }
                        ]
                    },
                    "modelProvider": "OPENAI",
                    "modelName": "gpt-4",
                    "invocationParameters": {"openai": {}},
                    "tools": {
                        "tools": [
                            {
                                "function": {
                                    "name": get_current_weather_tool_schema["function"]["name"],
                                    "description": get_current_weather_tool_schema["function"][
                                        "description"
                                    ],
                                    "parameters": get_current_weather_tool_schema["function"][
                                        "parameters"
                                    ],
                                },
                            }
                        ],
                        "toolChoice": {"zeroOrMore": True},
                    },
                },
                "connectionConfig": CHAT_COMPLETIONS_CONNECTION_CONFIG,
                "repetitions": 1,
            },
        }
        with custom_vcr.use_cassette():
            payloads = [
                payload
                async for payload in gql_client.subscription(
                    query=self.QUERY,
                    variables=variables,
                    operation_name="ChatCompletionSubscription",
                )
            ]

        # check subscription payloads
        assert payloads
        assert (last_payload := payloads.pop())["chatCompletion"][
            "__typename"
        ] == ChatCompletionSubscriptionResult.__name__
        assert all(
            payload["chatCompletion"]["__typename"] == ToolCallChunk.__name__
            for payload in payloads
        )
        json.loads(
            "".join(payload["chatCompletion"]["function"]["arguments"] for payload in payloads)
        ) == {"location": "San Francisco"}
        subscription_span = last_payload["chatCompletion"]["span"]
        span_id = subscription_span["id"]

        # query for the span via the node interface to ensure that the span
        # recorded in the db contains identical information as the span emitted
        # by the subscription
        response = await gql_client.execute(
            query=self.QUERY, variables={"spanId": span_id}, operation_name="SpanQuery"
        )
        assert (data := response.data) is not None
        span = data["span"]
        assert json.loads(attributes := span.pop("attributes")) == json.loads(
            subscription_span.pop("attributes")
        )
        attributes = dict(flatten(json.loads(attributes)))
        _assert_spans_equal(span, subscription_span)

        # check attributes
        assert span.pop("id") == span_id
        assert span.pop("name") == "ChatCompletion"
        assert span.pop("statusCode") == "OK"
        assert not span.pop("statusMessage")
        assert span.pop("startTime")
        assert span.pop("endTime")
        assert isinstance(span.pop("latencyMs"), float)
        assert span.pop("parentId") is None
        assert span.pop("spanKind") == "llm"
        assert (context := span.pop("context")).pop("spanId")
        assert context.pop("traceId")
        assert not context
        assert span.pop("metadata") is None
        assert span.pop("numDocuments") == 0
        assert isinstance(token_count_total := span.pop("tokenCountTotal"), int)
        assert isinstance(token_count_prompt := span.pop("tokenCountPrompt"), int)
        assert isinstance(token_count_completion := span.pop("tokenCountCompletion"), int)
        assert token_count_prompt > 0
        assert token_count_completion > 0
        assert token_count_total == token_count_prompt + token_count_completion
        assert (input := span.pop("input")).pop("mimeType") == "json"
        assert (input_value := input.pop("value"))
        assert not input
        assert "api_key" not in input_value
        assert "apiKey" not in input_value
        assert (output := span.pop("output")).pop("mimeType") == "json"
        assert output.pop("value")
        assert not output
        assert not span.pop("events")
        assert isinstance(
            cumulative_token_count_total := span.pop("cumulativeTokenCountTotal"), float
        )
        assert isinstance(
            cumulative_token_count_prompt := span.pop("cumulativeTokenCountPrompt"), float
        )
        assert isinstance(
            cumulative_token_count_completion := span.pop("cumulativeTokenCountCompletion"), float
        )
        assert cumulative_token_count_total == token_count_total
        assert cumulative_token_count_prompt == token_count_prompt
        assert cumulative_token_count_completion == token_count_completion
        assert span.pop("propagatedStatusCode") == "OK"
        assert not span

        assert attributes.pop(OPENINFERENCE_SPAN_KIND) == LLM
        assert attributes.pop(LLM_MODEL_NAME) == "gpt-4-0613"
        assert attributes.pop(LLM_REQUEST_MODEL_NAME) == "gpt-4"
        assert attributes.pop(LLM_RESPONSE_MODEL_NAME) == "gpt-4-0613"
        assert isinstance(invocation_paramaters := attributes.pop(LLM_INVOCATION_PARAMETERS), str)
        assert json.loads(invocation_paramaters) == {
            "tool_choice": "auto",
        }
        assert attributes.pop(LLM_TOKEN_COUNT_TOTAL) == token_count_total
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT) == token_count_prompt
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION) == token_count_completion
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ) == 0
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING) == 0
        assert attributes.pop(INPUT_VALUE)
        assert attributes.pop(INPUT_MIME_TYPE) == JSON
        assert attributes.pop(OUTPUT_VALUE)
        assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
        assert attributes.pop(LLM_INPUT_MESSAGES) == [
            {
                "message": {
                    "role": "user",
                    "content": "How's the weather in San Francisco?",
                }
            }
        ]
        assert (output_messages := attributes.pop(LLM_OUTPUT_MESSAGES))
        assert len(output_messages) == 1
        assert (output_message := output_messages[0]["message"])["role"] == "assistant"
        assert "content" not in output_message
        assert (tool_calls := output_message["tool_calls"])
        assert len(tool_calls) == 1
        assert (tool_call := tool_calls[0]["tool_call"])
        assert (function := tool_call["function"])
        assert function["name"] == "get_current_weather"
        assert json.loads(function["arguments"]) == {"location": "San Francisco"}
        assert (llm_tools := attributes.pop(LLM_TOOLS))
        assert len(llm_tools) == 1
        assert json.loads(llm_tools[0]["tool"]["json_schema"]) == get_current_weather_tool_schema
        assert attributes.pop(LLM_PROVIDER) == "openai"
        assert attributes.pop(LLM_SYSTEM) == "openai"
        assert attributes.pop(URL_FULL) == "https://api.openai.com/v1/chat/completions"
        assert attributes.pop(URL_PATH) == "chat/completions"
        assert not attributes

    async def test_openai_tool_call_messages_emits_expected_payloads_and_records_expected_span(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        custom_vcr: CustomVCR,
    ) -> None:
        tool_call_id = "call_zz1hkqH3IakqnHfVhrrUemlQ"
        variables: dict[str, Any] = {
            "input": {
                "promptVersion": {
                    "templateFormat": "NONE",
                    "template": {
                        "messages": [
                            {
                                "role": "USER",
                                "content": [
                                    {"text": {"text": "How's the weather in San Francisco?"}}
                                ],
                            },
                            {
                                "role": "AI",
                                "content": [
                                    {
                                        "toolCall": {
                                            "toolCallId": tool_call_id,
                                            "toolCall": {
                                                "type": "function",
                                                "name": "get_weather",
                                                "arguments": json.dumps(
                                                    {"city": "San Francisco"}, indent=4
                                                ),
                                            },
                                        }
                                    }
                                ],
                            },
                            {
                                "role": "TOOL",
                                "content": [
                                    {
                                        "toolResult": {
                                            "toolCallId": tool_call_id,
                                            "result": "sunny",
                                        }
                                    }
                                ],
                            },
                        ]
                    },
                    "modelProvider": "OPENAI",
                    "modelName": "gpt-4",
                    "invocationParameters": {"openai": {}},
                    "tools": None,
                },
                "connectionConfig": CHAT_COMPLETIONS_CONNECTION_CONFIG,
                "repetitions": 1,
            }
        }
        with custom_vcr.use_cassette():
            payloads = [
                payload
                async for payload in gql_client.subscription(
                    query=self.QUERY,
                    variables=variables,
                    operation_name="ChatCompletionSubscription",
                )
            ]

        # check subscription payloads
        assert payloads
        assert (last_payload := payloads.pop())["chatCompletion"][
            "__typename"
        ] == ChatCompletionSubscriptionResult.__name__
        assert all(
            payload["chatCompletion"]["__typename"] == TextChunk.__name__ for payload in payloads
        )
        response_text = "".join(payload["chatCompletion"]["content"] for payload in payloads)
        assert "sunny" in response_text.lower()
        subscription_span = last_payload["chatCompletion"]["span"]
        span_id = subscription_span["id"]

        # query for the span via the node interface to ensure that the span
        # recorded in the db contains identical information as the span emitted
        # by the subscription
        response = await gql_client.execute(
            query=self.QUERY, variables={"spanId": span_id}, operation_name="SpanQuery"
        )
        assert (data := response.data) is not None
        span = data["span"]
        assert json.loads(attributes := span.pop("attributes")) == json.loads(
            subscription_span.pop("attributes")
        )
        attributes = dict(flatten(json.loads(attributes)))
        _assert_spans_equal(span, subscription_span)

        # check attributes
        assert span.pop("id") == span_id
        assert span.pop("name") == "ChatCompletion"
        assert span.pop("statusCode") == "OK"
        assert not span.pop("statusMessage")
        assert span.pop("startTime")
        assert span.pop("endTime")
        assert isinstance(span.pop("latencyMs"), float)
        assert span.pop("parentId") is None
        assert span.pop("spanKind") == "llm"
        assert (context := span.pop("context")).pop("spanId")
        assert context.pop("traceId")
        assert not context
        assert span.pop("metadata") is None
        assert span.pop("numDocuments") == 0
        assert isinstance(token_count_total := span.pop("tokenCountTotal"), int)
        assert isinstance(token_count_prompt := span.pop("tokenCountPrompt"), int)
        assert isinstance(token_count_completion := span.pop("tokenCountCompletion"), int)
        assert token_count_prompt > 0
        assert token_count_completion > 0
        assert token_count_total == token_count_prompt + token_count_completion
        assert (input := span.pop("input")).pop("mimeType") == "json"
        assert (input_value := input.pop("value"))
        assert not input
        assert "api_key" not in input_value
        assert "apiKey" not in input_value
        assert (output := span.pop("output")).pop("mimeType") == "text"
        assert output.pop("value")
        assert not output
        assert not span.pop("events")
        assert isinstance(
            cumulative_token_count_total := span.pop("cumulativeTokenCountTotal"), float
        )
        assert isinstance(
            cumulative_token_count_prompt := span.pop("cumulativeTokenCountPrompt"), float
        )
        assert isinstance(
            cumulative_token_count_completion := span.pop("cumulativeTokenCountCompletion"), float
        )
        assert cumulative_token_count_total == token_count_total
        assert cumulative_token_count_prompt == token_count_prompt
        assert cumulative_token_count_completion == token_count_completion
        assert span.pop("propagatedStatusCode") == "OK"
        assert not span

        assert attributes.pop(OPENINFERENCE_SPAN_KIND) == LLM
        assert isinstance(invocation_paramaters := attributes.pop(LLM_INVOCATION_PARAMETERS), str)
        assert json.loads(invocation_paramaters) == {}
        assert attributes.pop(LLM_MODEL_NAME) == "gpt-4-0613"
        assert attributes.pop(LLM_REQUEST_MODEL_NAME) == "gpt-4"
        assert attributes.pop(LLM_RESPONSE_MODEL_NAME) == "gpt-4-0613"
        assert attributes.pop(LLM_TOKEN_COUNT_TOTAL) == token_count_total
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT) == token_count_prompt
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION) == token_count_completion
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ) == 0
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING) == 0
        assert attributes.pop(INPUT_VALUE)
        assert attributes.pop(INPUT_MIME_TYPE) == JSON
        assert attributes.pop(OUTPUT_VALUE)
        assert attributes.pop(OUTPUT_MIME_TYPE) == TEXT
        assert (llm_input_messages := attributes.pop(LLM_INPUT_MESSAGES))
        assert len(llm_input_messages) == 3
        llm_input_message = llm_input_messages[0]["message"]
        assert llm_input_message == {
            "content": "How's the weather in San Francisco?",
            "role": "user",
        }
        llm_input_message = llm_input_messages[1]["message"]
        assert llm_input_message["content"] == ""
        assert llm_input_message["role"] == "ai"
        assert llm_input_message["tool_calls"] == [
            {
                "tool_call": {
                    "id": tool_call_id,
                    "function": {
                        "name": "get_weather",
                        "arguments": '{"city": "San Francisco"}',
                    },
                }
            }
        ]
        llm_input_message = llm_input_messages[2]["message"]
        assert llm_input_message == {
            "content": "sunny",
            "role": "tool",
            "tool_call_id": tool_call_id,
        }
        assert attributes.pop(LLM_OUTPUT_MESSAGES) == [
            {
                "message": {
                    "role": "assistant",
                    "content": response_text,
                }
            }
        ]
        assert attributes.pop(LLM_PROVIDER) == "openai"
        assert attributes.pop(LLM_SYSTEM) == "openai"
        assert attributes.pop(URL_FULL) == "https://api.openai.com/v1/chat/completions"
        assert attributes.pop(URL_PATH) == "chat/completions"
        assert not attributes

    async def test_anthropic_text_response_emits_expected_payloads_and_records_expected_span(
        self,
        gql_client: AsyncGraphQLClient,
        anthropic_api_key: str,
        custom_vcr: CustomVCR,
    ) -> None:
        variables: dict[str, Any] = {
            "input": {
                "promptVersion": {
                    "templateFormat": "NONE",
                    "template": {
                        "messages": [
                            {
                                "role": "USER",
                                "content": [
                                    {
                                        "text": {
                                            "text": "Who won the World Cup in 2018? Answer in one word"
                                        }
                                    }
                                ],
                            }
                        ]
                    },
                    "modelProvider": "ANTHROPIC",
                    "modelName": "claude-3-5-sonnet-20240620",
                    "invocationParameters": {"anthropic": {"temperature": 0.1, "maxTokens": 1024}},
                    "tools": None,
                },
                "repetitions": 1,
            },
        }
        with custom_vcr.use_cassette():
            payloads = [
                payload
                async for payload in gql_client.subscription(
                    query=self.QUERY,
                    variables=variables,
                    operation_name="ChatCompletionSubscription",
                )
            ]

        # check subscription payloads
        assert payloads
        assert (last_payload := payloads.pop())["chatCompletion"][
            "__typename"
        ] == ChatCompletionSubscriptionResult.__name__
        assert all(
            payload["chatCompletion"]["__typename"] == TextChunk.__name__ for payload in payloads
        )
        response_text = "".join(payload["chatCompletion"]["content"] for payload in payloads)
        assert "france" in response_text.lower()
        subscription_span = last_payload["chatCompletion"]["span"]
        span_id = subscription_span["id"]

        # query for the span via the node interface to ensure that the span
        # recorded in the db contains identical information as the span emitted
        # by the subscription
        response = await gql_client.execute(
            query=self.QUERY, variables={"spanId": span_id}, operation_name="SpanQuery"
        )
        assert (data := response.data) is not None
        span = data["span"]
        assert json.loads(attributes := span.pop("attributes")) == json.loads(
            subscription_span.pop("attributes")
        )
        attributes = dict(flatten(json.loads(attributes)))
        _assert_spans_equal(span, subscription_span)

        # check attributes
        assert span.pop("id") == span_id
        assert span.pop("name") == "ChatCompletion"
        assert span.pop("statusCode") == "OK"
        assert not span.pop("statusMessage")
        assert span.pop("startTime")
        assert span.pop("endTime")
        assert isinstance(span.pop("latencyMs"), float)
        assert span.pop("parentId") is None
        assert span.pop("spanKind") == "llm"
        assert (context := span.pop("context")).pop("spanId")
        assert context.pop("traceId")
        assert not context
        assert span.pop("metadata") is None
        assert span.pop("numDocuments") == 0
        assert isinstance(token_count_total := span.pop("tokenCountTotal"), int)
        assert isinstance(token_count_prompt := span.pop("tokenCountPrompt"), int)
        assert isinstance(token_count_completion := span.pop("tokenCountCompletion"), int)
        assert token_count_prompt > 0
        assert token_count_completion > 0
        assert token_count_total == token_count_prompt + token_count_completion
        assert (input := span.pop("input")).pop("mimeType") == "json"
        assert (input_value := input.pop("value"))
        assert not input
        assert "api_key" not in input_value
        assert "apiKey" not in input_value
        assert (output := span.pop("output")).pop("mimeType") == "json"
        assert output.pop("value")
        assert not output
        assert not span.pop("events")
        assert isinstance(
            cumulative_token_count_total := span.pop("cumulativeTokenCountTotal"), float
        )
        assert isinstance(
            cumulative_token_count_prompt := span.pop("cumulativeTokenCountPrompt"), float
        )
        assert isinstance(
            cumulative_token_count_completion := span.pop("cumulativeTokenCountCompletion"), float
        )
        assert cumulative_token_count_total == token_count_total
        assert cumulative_token_count_prompt == token_count_prompt
        assert cumulative_token_count_completion == token_count_completion
        assert span.pop("propagatedStatusCode") == "OK"
        assert not span

        assert attributes.pop(OPENINFERENCE_SPAN_KIND) == LLM
        assert attributes.pop(LLM_MODEL_NAME) == "claude-3-5-sonnet-20240620"
        assert isinstance(invocation_paramaters := attributes.pop(LLM_INVOCATION_PARAMETERS), str)
        assert json.loads(invocation_paramaters) == {"temperature": 0.1, "max_tokens": 1024}
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT) == token_count_prompt
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION) == token_count_completion
        assert attributes.pop(INPUT_VALUE)
        assert attributes.pop(INPUT_MIME_TYPE) == JSON
        assert attributes.pop(OUTPUT_VALUE)
        assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
        assert attributes.pop(LLM_INPUT_MESSAGES) == [
            {
                "message": {
                    "role": "user",
                    "content": "Who won the World Cup in 2018? Answer in one word",
                }
            }
        ]
        assert attributes.pop(LLM_OUTPUT_MESSAGES) == [
            {
                "message": {
                    "role": "assistant",
                    "content": response_text,
                }
            }
        ]
        assert attributes.pop(LLM_PROVIDER) == "anthropic"
        assert attributes.pop(LLM_SYSTEM) == "anthropic"
        assert attributes.pop(URL_FULL) == "https://api.anthropic.com/v1/messages"
        assert attributes.pop(URL_PATH) == "v1/messages"
        assert not attributes


class TestExperimentsOverDatasetPromptTaskSubscription:
    """Prompt-task behaviours the legacy single-task dataset subscription used to carry."""

    QUERY = """
      subscription ExperimentsOverDatasetSubscription($input: ExperimentsOverDatasetInput!) {
        experimentsOverDataset(input: $input) {
          __typename
          datasetExampleId
          ... on TextChunk {
            content
          }
          ... on ChatCompletionSubscriptionResult {
            span {
              ...SpanFragment
            }
            experimentRun {
              ...ExperimentRunFragment
            }
          }
          ... on ChatCompletionSubscriptionError {
            message
          }
          ... on ChatCompletionSubscriptionExperiment {
            experiment {
              id
            }
          }
          ... on EvaluationChunk {
            experimentRunEvaluation {
              id
              name
              label
              score
              explanation
              annotatorKind
              traceId
            }
          }
        }
      }

      query SpanQuery($spanId: ID!) {
        span: node(id: $spanId) {
          ... on Span {
            ...SpanFragment
          }
        }
      }

      query ExperimentQuery($experimentId: ID!) {
        experiment: node(id: $experimentId) {
          ... on Experiment {
            id
            name
            metadata
            projectName
            isEphemeral
            createdAt
            updatedAt
            description
            runs(first: 50) {
              edges {
                run: node {
                  ...ExperimentRunFragment
                }
              }
            }
          }
        }
      }

      fragment ExperimentRunFragment on ExperimentRun {
        id
        experimentId
        startTime
        endTime
        output
        error
        traceId
        trace {
          id
          traceId
          project {
            name
          }
        }
      }

      fragment SpanFragment on Span {
        id
        name
        statusCode
        statusMessage
        startTime
        endTime
        latencyMs
        parentId
        spanKind
        context {
          spanId
          traceId
        }
        attributes
        metadata
        numDocuments
        tokenCountTotal
        tokenCountPrompt
        tokenCountCompletion
        input {
          mimeType
          value
        }
        output {
          mimeType
          value
        }
        events {
          name
          message
          timestamp
        }
        cumulativeTokenCountTotal
        cumulativeTokenCountPrompt
        cumulativeTokenCountCompletion
        propagatedStatusCode
      }
    """

    async def test_emits_expected_payloads_and_records_expected_spans_and_experiment(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        playground_dataset_with_patch_revision: None,
        custom_vcr: CustomVCR,
        db: DbSessionFactory,
    ) -> None:
        dataset_id = str(GlobalID(type_name=Dataset.__name__, node_id=str(1)))
        version_id = str(GlobalID(type_name=DatasetVersion.__name__, node_id=str(1)))
        variables: dict[str, Any] = {
            "input": {
                "datasetId": dataset_id,
                "datasetVersionId": version_id,
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [
                                                {
                                                    "text": {
                                                        "text": "What country is {city} in? Answer in one word, no punctuation."
                                                    }
                                                }
                                            ],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-4",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                            "connectionConfig": CHAT_COMPLETIONS_CONNECTION_CONFIG,
                        },
                    },
                ],
                "repetitions": 1,
                "createEphemeralExperiment": True,
            }
        }
        payloads: dict[Optional[str], list[Any]] = {}
        custom_vcr.register_matcher(
            _request_bodies_contain_same_city.__name__, _request_bodies_contain_same_city
        )  # a custom request matcher is needed since the requests are concurrent
        with custom_vcr.use_cassette(match_on=[_request_bodies_contain_same_city.__name__]):
            async for payload in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                if (
                    dataset_example_id := payload["experimentsOverDataset"]["datasetExampleId"]
                ) not in payloads:
                    payloads[dataset_example_id] = []
                payloads[dataset_example_id].append(payload)

        # check subscription payloads
        assert len(payloads) == 4
        example_ids = [
            str(GlobalID(type_name=DatasetExample.__name__, node_id=str(index)))
            for index in range(1, 4)
        ]
        assert set(payloads.keys()) == set(example_ids) | {None}

        # gather spans and experiment runs (only for successful examples)
        subscription_runs = {}
        subscription_spans = {}
        for example_id in example_ids:
            last_payload = payloads[example_id][-1]["experimentsOverDataset"]
            if last_payload["__typename"] != ChatCompletionSubscriptionResult.__name__:
                continue
            result_payload = payloads[example_id].pop()["experimentsOverDataset"]
            assert result_payload.pop("__typename") == ChatCompletionSubscriptionResult.__name__
            assert result_payload.pop("datasetExampleId") == example_id
            subscription_runs[example_id] = result_payload.pop("experimentRun")
            subscription_spans[example_id] = result_payload.pop("span")
            assert not result_payload

        # check example 1 response text
        example_id = example_ids[0]
        assert all(
            payload["experimentsOverDataset"]["__typename"] == TextChunk.__name__
            for payload in payloads[example_id]
        )
        response_text = "".join(
            payload["experimentsOverDataset"]["content"] for payload in payloads[example_id]
        )
        assert response_text == "France"

        # check example 2 response text
        example_id = example_ids[1]
        assert all(
            payload["experimentsOverDataset"]["__typename"] == TextChunk.__name__
            for payload in payloads[example_id]
        )
        response_text = "".join(
            payload["experimentsOverDataset"]["content"] for payload in payloads[example_id]
        )
        assert response_text == "Japan"

        # check example 3 error message
        example_id = example_ids[2]
        assert (error_payload := payloads[example_id].pop()["experimentsOverDataset"])[
            "__typename"
        ] == ChatCompletionSubscriptionError.__name__
        assert error_payload["message"] == "Missing template variable(s): city"

        # check experiment payload
        assert len(payloads[None]) == 1
        assert (experiment_payload := payloads[None].pop()["experimentsOverDataset"])[
            "__typename"
        ] == ChatCompletionSubscriptionExperiment.__name__
        experiment = experiment_payload["experiment"]
        assert (experiment_id := experiment.pop("id"))

        async with db() as session:
            await verify_experiment_examples_junction_table(session, experiment_id)
            # The explicit API type is persisted with the task, so the runner uses it.
            prompt_task = await session.get(
                models.ExperimentPromptTask, from_global_id(GlobalID.from_id(experiment_id))[1]
            )
        assert prompt_task is not None
        assert isinstance(prompt_task.connection, OpenAIConnectionConfig)
        assert prompt_task.connection.openai_api_type == "chat_completions"
        assert prompt_task.connection.base_url is None

        # query for the span via the node interface to ensure that the span
        # recorded in the db contains identical information as the span emitted
        # by the subscription

        # check example 1 span
        example_id = example_ids[0]
        span_id = subscription_spans[example_id]["id"]
        response = await gql_client.execute(
            query=self.QUERY, variables={"spanId": span_id}, operation_name="SpanQuery"
        )
        assert (data := response.data) is not None
        span = data["span"]
        subscription_span = subscription_spans[example_id]
        assert json.loads(attributes := span.pop("attributes")) == json.loads(
            subscription_span.pop("attributes")
        )
        attributes = dict(flatten(json.loads(attributes)))
        _assert_spans_equal(span, subscription_span)

        # check example 1 span attributes
        assert span.pop("id") == span_id
        assert span.pop("name") == "ChatCompletion"
        assert span.pop("statusCode") == "OK"
        assert not span.pop("statusMessage")
        assert span.pop("startTime")
        assert span.pop("endTime")
        assert isinstance(span.pop("latencyMs"), float)
        assert span.pop("parentId") is None
        assert span.pop("spanKind") == "llm"
        assert (context := span.pop("context")).pop("spanId")
        assert context.pop("traceId")
        assert not context
        assert span.pop("metadata") is None
        assert span.pop("numDocuments") == 0
        assert isinstance(token_count_total := span.pop("tokenCountTotal"), int)
        assert isinstance(token_count_prompt := span.pop("tokenCountPrompt"), int)
        assert isinstance(token_count_completion := span.pop("tokenCountCompletion"), int)
        assert token_count_prompt > 0
        assert token_count_completion > 0
        assert token_count_total == token_count_prompt + token_count_completion
        assert (input := span.pop("input")).pop("mimeType") == "json"
        assert (input_value := input.pop("value"))
        assert not input
        assert "api_key" not in input_value
        assert "apiKey" not in input_value
        assert (output := span.pop("output")).pop("mimeType") == "text"
        assert output.pop("value")
        assert not output
        assert not span.pop("events")
        assert isinstance(
            cumulative_token_count_total := span.pop("cumulativeTokenCountTotal"), float
        )
        assert isinstance(
            cumulative_token_count_prompt := span.pop("cumulativeTokenCountPrompt"), float
        )
        assert isinstance(
            cumulative_token_count_completion := span.pop("cumulativeTokenCountCompletion"), float
        )
        assert cumulative_token_count_total == token_count_total
        assert cumulative_token_count_prompt == token_count_prompt
        assert cumulative_token_count_completion == token_count_completion
        assert span.pop("propagatedStatusCode") == "OK"
        assert not span

        assert attributes.pop(OPENINFERENCE_SPAN_KIND) == LLM
        assert isinstance(invocation_paramaters := attributes.pop(LLM_INVOCATION_PARAMETERS), str)
        assert json.loads(invocation_paramaters) == {}
        assert attributes.pop(LLM_MODEL_NAME) == "gpt-4-0613"
        assert attributes.pop(LLM_REQUEST_MODEL_NAME) == "gpt-4"
        assert attributes.pop(LLM_RESPONSE_MODEL_NAME) == "gpt-4-0613"
        assert attributes.pop(LLM_TOKEN_COUNT_TOTAL) == token_count_total
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT) == token_count_prompt
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION) == token_count_completion
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ) == 0
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING) == 0
        assert attributes.pop(INPUT_VALUE)
        assert attributes.pop(INPUT_MIME_TYPE) == JSON
        assert attributes.pop(OUTPUT_VALUE)
        assert attributes.pop(OUTPUT_MIME_TYPE) == TEXT
        assert attributes.pop(LLM_INPUT_MESSAGES) == [
            {
                "message": {
                    "role": "user",
                    "content": "What country is Paris in? Answer in one word, no punctuation.",
                }
            }
        ]
        assert attributes.pop(LLM_OUTPUT_MESSAGES) == [
            {"message": {"role": "assistant", "content": "France"}}
        ]
        assert attributes.pop(LLM_PROVIDER) == "openai"
        assert attributes.pop(LLM_SYSTEM) == "openai"
        assert attributes.pop(URL_FULL) == "https://api.openai.com/v1/chat/completions"
        assert attributes.pop(URL_PATH) == "chat/completions"
        assert not attributes

        # check example 2 span
        example_id = example_ids[1]
        span_id = subscription_spans[example_id]["id"]
        response = await gql_client.execute(
            query=self.QUERY, variables={"spanId": span_id}, operation_name="SpanQuery"
        )
        assert (data := response.data) is not None
        span = data["span"]
        subscription_span = subscription_spans[example_id]
        assert json.loads(attributes := span.pop("attributes")) == json.loads(
            subscription_span.pop("attributes")
        )
        attributes = dict(flatten(json.loads(attributes)))
        _assert_spans_equal(span, subscription_span)

        # check example 2 span attributes
        assert span.pop("id") == span_id
        assert span.pop("name") == "ChatCompletion"
        assert span.pop("statusCode") == "OK"
        assert not span.pop("statusMessage")
        assert span.pop("startTime")
        assert span.pop("endTime")
        assert isinstance(span.pop("latencyMs"), float)
        assert span.pop("parentId") is None
        assert span.pop("spanKind") == "llm"
        assert (context := span.pop("context")).pop("spanId")
        assert context.pop("traceId")
        assert not context
        assert span.pop("metadata") is None
        assert span.pop("numDocuments") == 0
        assert isinstance(token_count_total := span.pop("tokenCountTotal"), int)
        assert isinstance(token_count_prompt := span.pop("tokenCountPrompt"), int)
        assert isinstance(token_count_completion := span.pop("tokenCountCompletion"), int)
        assert token_count_prompt > 0
        assert token_count_completion > 0
        assert token_count_total == token_count_prompt + token_count_completion
        assert (input := span.pop("input")).pop("mimeType") == "json"
        assert (input_value := input.pop("value"))
        assert not input
        assert "api_key" not in input_value
        assert "apiKey" not in input_value
        assert (output := span.pop("output")).pop("mimeType") == "text"
        assert output.pop("value")
        assert not output
        assert not span.pop("events")
        assert isinstance(
            cumulative_token_count_total := span.pop("cumulativeTokenCountTotal"), float
        )
        assert isinstance(
            cumulative_token_count_prompt := span.pop("cumulativeTokenCountPrompt"), float
        )
        assert isinstance(
            cumulative_token_count_completion := span.pop("cumulativeTokenCountCompletion"), float
        )
        assert cumulative_token_count_total == token_count_total
        assert cumulative_token_count_prompt == token_count_prompt
        assert cumulative_token_count_completion == token_count_completion
        assert span.pop("propagatedStatusCode") == "OK"
        assert not span

        assert attributes.pop(OPENINFERENCE_SPAN_KIND) == LLM
        assert isinstance(invocation_paramaters := attributes.pop(LLM_INVOCATION_PARAMETERS), str)
        assert json.loads(invocation_paramaters) == {}
        assert attributes.pop(LLM_MODEL_NAME) == "gpt-4-0613"
        assert attributes.pop(LLM_REQUEST_MODEL_NAME) == "gpt-4"
        assert attributes.pop(LLM_RESPONSE_MODEL_NAME) == "gpt-4-0613"
        assert attributes.pop(LLM_TOKEN_COUNT_TOTAL) == token_count_total
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT) == token_count_prompt
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION) == token_count_completion
        assert attributes.pop(LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ) == 0
        assert attributes.pop(LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING) == 0
        assert attributes.pop(INPUT_VALUE)
        assert attributes.pop(INPUT_MIME_TYPE) == JSON
        assert attributes.pop(OUTPUT_VALUE)
        assert attributes.pop(OUTPUT_MIME_TYPE) == TEXT
        assert attributes.pop(LLM_INPUT_MESSAGES) == [
            {
                "message": {
                    "role": "user",
                    "content": "What country is Tokyo in? Answer in one word, no punctuation.",
                }
            }
        ]
        assert attributes.pop(LLM_OUTPUT_MESSAGES) == [
            {"message": {"role": "assistant", "content": "Japan"}}
        ]
        assert attributes.pop(LLM_PROVIDER) == "openai"
        assert attributes.pop(LLM_SYSTEM) == "openai"
        assert attributes.pop(URL_FULL) == "https://api.openai.com/v1/chat/completions"
        assert attributes.pop(URL_PATH) == "chat/completions"
        assert not attributes

        # check that example 3 has no span (template error, no Result payload)
        example_id = example_ids[2]
        assert example_id not in subscription_spans

        # check experiment
        response = await gql_client.execute(
            query=self.QUERY,
            variables={"experimentId": experiment_id},
            operation_name="ExperimentQuery",
        )
        assert (data := response.data) is not None
        experiment = data["experiment"]
        assert experiment.pop("id") == experiment_id
        type_name, _ = from_global_id(GlobalID.from_id(experiment_id))
        assert type_name == Experiment.__name__
        assert experiment.pop("name") == "playground-experiment"
        project_name = experiment.pop("projectName")
        assert is_experiment_project_name(project_name)
        assert experiment.pop("isEphemeral") is True
        assert experiment.pop("metadata") == {}
        assert isinstance(created_at := experiment.pop("createdAt"), str)
        assert isinstance(updated_at := experiment.pop("updatedAt"), str)
        experiment.pop("description")
        assert created_at == updated_at
        runs = {run["run"]["id"]: run["run"] for run in experiment.pop("runs")["edges"]}
        assert len(runs) == 3

        # check example 1 run
        example_id = example_ids[0]
        subscription_run = subscription_runs[example_id]
        run_id = subscription_run["id"]
        run = runs.pop(run_id)
        assert run == subscription_run
        assert run.pop("id") == run_id
        assert isinstance(experiment_id := run.pop("experimentId"), str)
        type_name, _ = from_global_id(GlobalID.from_id(experiment_id))
        assert type_name == Experiment.__name__
        assert datetime.fromisoformat(run.pop("startTime")) <= datetime.fromisoformat(
            run.pop("endTime")
        )
        assert run.pop("error") is None
        assert isinstance(run_output := run.pop("output"), dict)
        assert set(run_output.keys()) == {"messages", "available_tools"}
        assert (trace_id := run.pop("traceId")) is not None
        trace = run.pop("trace")
        assert trace.pop("id")
        assert trace.pop("traceId") == trace_id
        project = trace.pop("project")
        assert project["name"] == project_name
        assert not trace
        assert not run

        # check example 2 run
        example_id = example_ids[1]
        subscription_run = subscription_runs[example_id]
        run_id = subscription_run["id"]
        run = runs.pop(run_id)
        assert run == subscription_run
        assert run.pop("id") == run_id
        assert isinstance(experiment_id := run.pop("experimentId"), str)
        type_name, _ = from_global_id(GlobalID.from_id(experiment_id))
        assert type_name == Experiment.__name__
        assert datetime.fromisoformat(run.pop("startTime")) <= datetime.fromisoformat(
            run.pop("endTime")
        )
        assert run.pop("error") is None
        assert isinstance(run_output := run.pop("output"), dict)
        assert set(run_output.keys()) == {"messages", "available_tools"}
        assert (trace_id := run.pop("traceId")) is not None
        trace = run.pop("trace")
        assert trace.pop("id")
        assert trace.pop("traceId") == trace_id
        project = trace.pop("project")
        assert project["name"] == project_name
        assert not trace
        assert not run

        # check example 3 run (template error — no Result broadcast, verify via DB only)
        example_id = example_ids[2]
        assert example_id not in subscription_runs
        # find the error run from the DB query
        error_runs = [r for r in runs.values() if r.get("error")]
        assert len(error_runs) == 1
        run = error_runs[0]
        run_id = run["id"]
        runs.pop(run_id)
        assert run.pop("id") == run_id
        assert isinstance(experiment_id := run.pop("experimentId"), str)
        type_name, _ = from_global_id(GlobalID.from_id(experiment_id))
        assert type_name == Experiment.__name__
        assert datetime.fromisoformat(run.pop("startTime")) <= datetime.fromisoformat(
            run.pop("endTime")
        )
        assert run.pop("error") == "Missing template variable(s): city"
        assert run.pop("output") is None
        assert run.pop("traceId") is None
        assert run.pop("trace") is None
        assert not run
        assert not runs
        assert not experiment

    async def test_all_spans_yielded_when_number_of_examples_exceeds_batch_size(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        cities_and_countries: list[tuple[str, str]],
        playground_city_and_country_dataset: None,
        custom_vcr: CustomVCR,
        db: DbSessionFactory,
    ) -> None:
        dataset_id = str(GlobalID(type_name=Dataset.__name__, node_id=str(1)))
        version_id = str(GlobalID(type_name=DatasetVersion.__name__, node_id=str(1)))
        variables: dict[str, Any] = {
            "input": {
                "datasetId": dataset_id,
                "datasetVersionId": version_id,
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [
                                                {
                                                    "text": {
                                                        "text": (
                                                            "What country is {city} in? "
                                                            "Answer with the country name only without punctuation."
                                                        )
                                                    }
                                                }
                                            ],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-4o",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                        },
                    },
                ],
                "repetitions": 1,
            }
        }
        payloads: dict[Optional[str], list[Any]] = {}
        custom_vcr.register_matcher(
            _request_bodies_contain_same_city.__name__, _request_bodies_contain_same_city
        )  # a custom request matcher is needed since the requests are concurrent
        with custom_vcr.use_cassette(match_on=[_request_bodies_contain_same_city.__name__]):
            async for payload in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                if (
                    dataset_example_id := payload["experimentsOverDataset"]["datasetExampleId"]
                ) not in payloads:
                    payloads[dataset_example_id] = []
                payloads[dataset_example_id].append(payload)

        # check subscription payloads
        cities_to_countries = dict(cities_and_countries)
        num_examples = len(cities_to_countries)
        example_ids = [
            str(GlobalID(type_name=DatasetExample.__name__, node_id=str(index)))
            for index in range(1, num_examples + 1)
        ]
        assert set(payloads.keys()) == set(example_ids) | {None}

        # check span payloads
        for example_id in example_ids:
            assert (span_payload := payloads[example_id].pop()["experimentsOverDataset"])[
                "__typename"
            ] == ChatCompletionSubscriptionResult.__name__
            assert all(
                payload["experimentsOverDataset"]["__typename"] == TextChunk.__name__
                for payload in payloads[example_id]
            )
            assert (span := span_payload["span"])
            assert isinstance(span["attributes"], str)
            attributes = json.loads(span["attributes"])
            assert isinstance(
                input_messages := get_attribute_value(attributes, LLM_INPUT_MESSAGES),
                list,
            )
            assert len(input_messages) == 1
            assert isinstance(input_message_content := input_messages[0]["message"]["content"], str)
            assert (city := _extract_city(input_message_content)) in cities_to_countries
            assert isinstance(
                output_messages := get_attribute_value(attributes, LLM_OUTPUT_MESSAGES),
                list,
            )
            assert len(output_messages) == 1
            assert isinstance(
                output_message_content := output_messages[0]["message"]["content"], str
            )
            assert output_message_content == cities_to_countries[city]
            response_text = "".join(
                payload["experimentsOverDataset"]["content"] for payload in payloads[example_id]
            )
            assert response_text == output_message_content

        # check experiment payload
        assert len(payloads[None]) == 1
        assert (experiment := payloads[None].pop()["experimentsOverDataset"]["experiment"])
        experiment_id = experiment["id"]
        assert isinstance(experiment_id, str)

        async with db() as session:
            await verify_experiment_examples_junction_table(session, experiment_id)

    async def test_experiment_with_single_split_filters_examples(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        playground_dataset_with_splits: None,
        custom_vcr: CustomVCR,
        db: DbSessionFactory,
    ) -> None:
        """Test that providing a single split ID filters examples correctly."""
        dataset_id = str(GlobalID(type_name=Dataset.__name__, node_id=str(1)))
        version_id = str(GlobalID(type_name=DatasetVersion.__name__, node_id=str(1)))
        train_split_id = str(GlobalID(type_name="DatasetSplit", node_id=str(1)))

        variables: dict[str, Any] = {
            "input": {
                "datasetId": dataset_id,
                "datasetVersionId": version_id,
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [
                                                {
                                                    "text": {
                                                        "text": "What country is {city} in? Answer in one word, no punctuation."
                                                    }
                                                }
                                            ],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-4o",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                        },
                    },
                ],
                "repetitions": 1,
                "splitIds": [train_split_id],  # Only train split
            }
        }

        payloads: dict[Optional[str], list[Any]] = {}
        custom_vcr.register_matcher(
            _request_bodies_contain_same_city.__name__, _request_bodies_contain_same_city
        )
        with custom_vcr.use_cassette(match_on=[_request_bodies_contain_same_city.__name__]):
            async for payload in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                if (
                    dataset_example_id := payload["experimentsOverDataset"]["datasetExampleId"]
                ) not in payloads:
                    payloads[dataset_example_id] = []
                payloads[dataset_example_id].append(payload)

        # Should only have examples 1, 2, 3 (train split) + experiment payload
        # Examples 4 and 5 (test split) should NOT be present
        train_example_ids = [
            str(GlobalID(type_name=DatasetExample.__name__, node_id=str(i))) for i in range(1, 4)
        ]
        test_example_ids = [
            str(GlobalID(type_name=DatasetExample.__name__, node_id=str(i))) for i in range(4, 6)
        ]

        assert set(payloads.keys()) == set(train_example_ids) | {None}
        for test_id in test_example_ids:
            assert test_id not in payloads, f"Test example {test_id} should not be in results"
        assert not [
            payload
            for example_payloads in payloads.values()
            for payload in example_payloads
            if payload["experimentsOverDataset"]["__typename"]
            == ChatCompletionSubscriptionError.__name__
        ]

        # Verify experiment payload exists
        assert len(payloads[None]) == 1
        assert (experiment_payload := payloads[None][0]["experimentsOverDataset"])[
            "__typename"
        ] == ChatCompletionSubscriptionExperiment.__name__
        experiment_id = experiment_payload["experiment"]["id"]

        # Verify experiment has the correct split association in DB
        async with db() as session:
            _, exp_id = from_global_id(GlobalID.from_id(experiment_id))
            result = await session.execute(
                select(models.ExperimentDatasetSplit).where(
                    models.ExperimentDatasetSplit.experiment_id == exp_id
                )
            )
            split_links = result.scalars().all()
            assert len(split_links) == 1
            assert split_links[0].dataset_split_id == 1  # train split

    async def test_experiment_with_multiple_splits(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        playground_dataset_with_splits: None,
        custom_vcr: CustomVCR,
        db: DbSessionFactory,
    ) -> None:
        """Test that providing multiple split IDs includes examples from all specified splits."""
        dataset_id = str(GlobalID(type_name=Dataset.__name__, node_id=str(1)))
        version_id = str(GlobalID(type_name=DatasetVersion.__name__, node_id=str(1)))
        train_split_id = str(GlobalID(type_name="DatasetSplit", node_id=str(1)))
        test_split_id = str(GlobalID(type_name="DatasetSplit", node_id=str(2)))

        variables: dict[str, Any] = {
            "input": {
                "datasetId": dataset_id,
                "datasetVersionId": version_id,
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [
                                                {
                                                    "text": {
                                                        "text": "What country is {city} in? Answer in one word, no punctuation."
                                                    }
                                                }
                                            ],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-4o",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                        },
                    },
                ],
                "repetitions": 1,
                "splitIds": [train_split_id, test_split_id],  # Both splits
            }
        }

        payloads: dict[Optional[str], list[Any]] = {}
        custom_vcr.register_matcher(
            _request_bodies_contain_same_city.__name__, _request_bodies_contain_same_city
        )
        with custom_vcr.use_cassette(match_on=[_request_bodies_contain_same_city.__name__]):
            async for payload in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                if (
                    dataset_example_id := payload["experimentsOverDataset"]["datasetExampleId"]
                ) not in payloads:
                    payloads[dataset_example_id] = []
                payloads[dataset_example_id].append(payload)

        # Should have all examples 1-5 + experiment payload
        all_example_ids = [
            str(GlobalID(type_name=DatasetExample.__name__, node_id=str(i))) for i in range(1, 6)
        ]
        assert set(payloads.keys()) == set(all_example_ids) | {None}

        # Verify experiment has both split associations in DB
        assert len(payloads[None]) == 1
        experiment_id = payloads[None][0]["experimentsOverDataset"]["experiment"]["id"]

        async with db() as session:
            _, exp_id = from_global_id(GlobalID.from_id(experiment_id))
            result = await session.execute(
                select(models.ExperimentDatasetSplit)
                .where(models.ExperimentDatasetSplit.experiment_id == exp_id)
                .order_by(models.ExperimentDatasetSplit.dataset_split_id)
            )
            split_links = result.scalars().all()
            assert len(split_links) == 2
            assert split_links[0].dataset_split_id == 1  # train split
            assert split_links[1].dataset_split_id == 2  # test split

    async def test_example_dispatched_as_previous_example_finishes_is_not_dropped(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        playground_dataset_with_splits: None,
        custom_vcr: CustomVCR,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The last example is not lost when dispatched while the previous one finishes.

        The runner's token bucket starts with a single token, so the last example is
        dispatched only after the others have run. Dispatch hands the work item to the
        daemon's task group with start_soon(), so the worker that runs it only begins
        one event-loop turn later. If the previous example finishes in that turn, its
        completion check must still see the dispatched item as pending work.
        Otherwise the experiment completes and the subscription stream closes without
        the last result. The interleaving is pinned with events rather than timing.
        """
        example_5_popped = anyio.Event()
        examples_1_to_3_unregistered = anyio.Event()
        example_4_unregistered = anyio.Event()
        unregistered_example_ids: set[int] = set()

        original_try_get = RunningExperiment.try_get_ready_work_item

        async def try_get_and_flag_example_5(
            running_experiment: RunningExperiment,
        ) -> Optional[WorkItem]:
            work_item = await original_try_get(running_experiment)
            if _dataset_example_id(work_item) == 5:
                example_5_popped.set()
            return work_item

        monkeypatch.setattr(
            RunningExperiment, "try_get_ready_work_item", try_get_and_flag_example_5
        )

        original_execute = TaskWorkItem.execute

        # Example 4 must be the only other item in flight when it finishes, and it must
        # finish after example 5 has been popped but before example 5's task starts.
        async def execute_and_hold_example_4(work_item: TaskWorkItem) -> None:
            await original_execute(work_item)
            if _dataset_example_id(work_item) == 4:
                with anyio.fail_after(30):  # fail rather than hang if the roles change
                    await examples_1_to_3_unregistered.wait()
                    await example_5_popped.wait()

        monkeypatch.setattr(TaskWorkItem, "execute", execute_and_hold_example_4)

        original_unregister = RunningExperiment.unregister_cancel_scope

        async def unregister_and_track(
            running_experiment: RunningExperiment, work_item: WorkItem
        ) -> None:
            await original_unregister(running_experiment, work_item)
            if (example_id := _dataset_example_id(work_item)) is not None:
                unregistered_example_ids.add(example_id)
            if {1, 2, 3} <= unregistered_example_ids:
                examples_1_to_3_unregistered.set()
            if example_id == 4:
                example_4_unregistered.set()

        monkeypatch.setattr(RunningExperiment, "unregister_cancel_scope", unregister_and_track)

        original_run_and_release = ExperimentRunner._run_and_release

        async def start_example_5_after_example_4_unregistered(
            runner: ExperimentRunner, work_item: WorkItem
        ) -> None:
            if _dataset_example_id(work_item) == 5:
                with anyio.fail_after(30):
                    await example_4_unregistered.wait()
            await original_run_and_release(runner, work_item)

        monkeypatch.setattr(
            ExperimentRunner, "_run_and_release", start_example_5_after_example_4_unregistered
        )

        dataset_id = str(GlobalID(type_name=Dataset.__name__, node_id=str(1)))
        version_id = str(GlobalID(type_name=DatasetVersion.__name__, node_id=str(1)))
        train_split_id = str(GlobalID(type_name="DatasetSplit", node_id=str(1)))
        test_split_id = str(GlobalID(type_name="DatasetSplit", node_id=str(2)))

        variables: dict[str, Any] = {
            "input": {
                "datasetId": dataset_id,
                "datasetVersionId": version_id,
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [
                                                {
                                                    "text": {
                                                        "text": "What country is {city} in? Answer in one word, no punctuation."
                                                    }
                                                }
                                            ],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-4o",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                        },
                    },
                ],
                "repetitions": 1,
                "splitIds": [train_split_id, test_split_id],
            }
        }

        payloads: dict[Optional[str], list[Any]] = {}
        custom_vcr.register_matcher(
            _request_bodies_contain_same_city.__name__, _request_bodies_contain_same_city
        )
        with (
            custom_vcr.use_cassette(match_on=[_request_bodies_contain_same_city.__name__]),
            anyio.fail_after(120),  # the stream must end on its own; never hang CI
        ):
            async for payload in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                dataset_example_id = payload["experimentsOverDataset"]["datasetExampleId"]
                payloads.setdefault(dataset_example_id, []).append(payload)

        all_example_ids = [
            str(GlobalID(type_name=DatasetExample.__name__, node_id=str(i))) for i in range(1, 6)
        ]
        assert set(payloads.keys()) == set(all_example_ids) | {None}
        for example_id in all_example_ids:
            result_payloads = [
                p["experimentsOverDataset"]
                for p in payloads[example_id]
                if p["experimentsOverDataset"]["__typename"]
                == ChatCompletionSubscriptionResult.__name__
            ]
            assert len(result_payloads) == 1, f"expected one result for {example_id}"

    async def test_experiment_without_splits_includes_all_examples(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        playground_dataset_with_splits: None,
        custom_vcr: CustomVCR,
        db: DbSessionFactory,
    ) -> None:
        """Test backward compatibility: when no splits are specified, all examples are included."""
        dataset_id = str(GlobalID(type_name=Dataset.__name__, node_id=str(1)))
        version_id = str(GlobalID(type_name=DatasetVersion.__name__, node_id=str(1)))

        variables: dict[str, Any] = {
            "input": {
                "datasetId": dataset_id,
                "datasetVersionId": version_id,
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [
                                                {
                                                    "text": {
                                                        "text": "What country is {city} in? Answer in one word, no punctuation."
                                                    }
                                                }
                                            ],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-4o",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                        },
                    },
                ],
                "repetitions": 1,
                # No splitIds provided
            }
        }

        payloads: dict[Optional[str], list[Any]] = {}
        custom_vcr.register_matcher(
            _request_bodies_contain_same_city.__name__, _request_bodies_contain_same_city
        )
        with custom_vcr.use_cassette(match_on=[_request_bodies_contain_same_city.__name__]):
            async for payload in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                if (
                    dataset_example_id := payload["experimentsOverDataset"]["datasetExampleId"]
                ) not in payloads:
                    payloads[dataset_example_id] = []
                payloads[dataset_example_id].append(payload)

        # Should have all examples 1-5 + experiment payload
        all_example_ids = [
            str(GlobalID(type_name=DatasetExample.__name__, node_id=str(i))) for i in range(1, 6)
        ]
        assert set(payloads.keys()) == set(all_example_ids) | {None}

        # Verify experiment has NO split associations in DB
        assert len(payloads[None]) == 1
        experiment_id = payloads[None][0]["experimentsOverDataset"]["experiment"]["id"]

        async with db() as session:
            _, exp_id = from_global_id(GlobalID.from_id(experiment_id))
            result = await session.execute(
                select(models.ExperimentDatasetSplit).where(
                    models.ExperimentDatasetSplit.experiment_id == exp_id
                )
            )
            split_links = result.scalars().all()
            assert len(split_links) == 0  # No splits associated

    @pytest.mark.seeded_model_costs
    async def test_evaluator_emits_evaluation_chunk_and_persists_annotation(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        single_example_dataset: models.Dataset,
        assign_correctness_llm_evaluator_to_dataset: Callable[
            [int], Awaitable[models.DatasetEvaluators]
        ],
        assign_exact_match_builtin_evaluator_to_dataset: Callable[
            [int], Awaitable[models.DatasetEvaluators]
        ],
        custom_vcr: CustomVCR,
        db: DbSessionFactory,
    ) -> None:
        llm_dataset_evaluator = await assign_correctness_llm_evaluator_to_dataset(
            single_example_dataset.id
        )
        # An evaluator prompt has no connection config, so a custom provider is how it pins
        # the API its cassette was recorded against.
        async with db() as session:
            chat_completions_provider = models.GenerativeModelCustomProvider(
                name="openai-chat-completions",
                provider="openai",
                sdk="openai",
                config=EncryptionService().encrypt(
                    GenerativeModelCustomerProviderConfig(
                        root=OpenAICustomProviderConfig(
                            openai_authentication_method=AuthenticationMethodApiKey(
                                api_key=openai_api_key
                            ),
                            openai_api_type="chat_completions",
                        )
                    )
                    .model_dump_json()
                    .encode()
                ),
            )
            session.add(chat_completions_provider)
            await session.flush()
            llm_evaluator = await session.get(
                models.LLMEvaluator, llm_dataset_evaluator.evaluator_id
            )
            assert llm_evaluator is not None
            await session.execute(
                update(models.PromptVersion)
                .where(models.PromptVersion.prompt_id == llm_evaluator.prompt_id)
                .values(custom_provider_id=chat_completions_provider.id)
            )
        llm_evaluator_gid = str(
            GlobalID(type_name=DatasetEvaluator.__name__, node_id=str(llm_dataset_evaluator.id))
        )
        builtin_dataset_evaluator = await assign_exact_match_builtin_evaluator_to_dataset(
            single_example_dataset.id
        )
        builtin_evaluator_gid = str(
            GlobalID(
                type_name=DatasetEvaluator.__name__,
                node_id=str(builtin_dataset_evaluator.id),
            )
        )

        dataset_gid = str(
            GlobalID(type_name=Dataset.__name__, node_id=str(single_example_dataset.id))
        )
        version_gid = str(GlobalID(type_name=DatasetVersion.__name__, node_id=str(1)))
        variables: dict[str, Any] = {
            "input": {
                "datasetId": dataset_gid,
                "datasetVersionId": version_gid,
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [
                                                {
                                                    "text": {
                                                        "text": "What country is {city} in? Answer in one word, no punctuation."
                                                    }
                                                }
                                            ],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-4o",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                            "evaluators": [
                                {
                                    "id": llm_evaluator_gid,
                                    "name": "correctness",
                                    "inputMapping": {"literalMapping": {}, "pathMapping": {}},
                                },
                                {
                                    "id": builtin_evaluator_gid,
                                    "name": "exact-match",
                                    "inputMapping": {"literalMapping": {}, "pathMapping": {}},
                                },
                            ],
                        },
                    },
                ],
                "repetitions": 1,
            }
        }

        payloads: dict[Optional[str], list[Any]] = {}
        evaluation_chunks: list[Any] = []

        with custom_vcr.use_cassette():
            async for payload in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                typename = payload["experimentsOverDataset"]["__typename"]
                if typename == EvaluationChunk.__name__:
                    evaluation_chunks.append(payload["experimentsOverDataset"])
                else:
                    dataset_example_id = payload["experimentsOverDataset"]["datasetExampleId"]
                    if dataset_example_id not in payloads:
                        payloads[dataset_example_id] = []
                    payloads[dataset_example_id].append(payload)

        assert len(evaluation_chunks) == 2
        llm_chunk = next(
            chunk
            for chunk in evaluation_chunks
            if chunk["experimentRunEvaluation"]["name"] == "correctness-evaluator"
        )
        assert llm_chunk["__typename"] == EvaluationChunk.__name__
        llm_annotation = llm_chunk["experimentRunEvaluation"]
        assert llm_annotation is not None
        assert llm_annotation["annotatorKind"] == "LLM"
        builtin_chunk = next(
            chunk
            for chunk in evaluation_chunks
            if chunk["experimentRunEvaluation"]["name"] == "exact-match"
        )
        assert builtin_chunk["__typename"] == EvaluationChunk.__name__
        builtin_annotation = builtin_chunk["experimentRunEvaluation"]
        assert builtin_annotation is not None
        assert builtin_annotation["annotatorKind"] == "CODE"

        async with db() as session:
            result = await session.execute(select(models.ExperimentRunAnnotation))
            annotations = result.scalars().all()
            assert len(annotations) == 2

            llm_annotation_orm = next(
                annotation
                for annotation in annotations
                if annotation.name == "correctness-evaluator"
            )
            assert llm_annotation_orm.annotator_kind == "LLM"
            assert llm_annotation_orm.experiment_run_id is not None

            builtin_annotation_orm = next(
                annotation for annotation in annotations if annotation.name == "exact-match"
            )
            assert builtin_annotation_orm.annotator_kind == "CODE"
            assert builtin_annotation_orm.experiment_run_id is not None

            llm_traces_result = await session.scalars(
                select(models.Trace).where(
                    models.Trace.project_rowid == llm_dataset_evaluator.project_id,
                )
            )
            llm_traces = llm_traces_result.all()
            assert len(llm_traces) == 1
            llm_evaluator_trace = llm_traces[0]

            llm_spans_result = await session.execute(
                select(models.Span).where(
                    models.Span.trace_rowid == llm_evaluator_trace.id,
                )
            )
            llm_spans = llm_spans_result.scalars().all()
            assert len(llm_spans) == 5

            builtin_traces_result = await session.scalars(
                select(models.Trace).where(
                    models.Trace.project_rowid == builtin_dataset_evaluator.project_id,
                )
            )
            builtin_traces = builtin_traces_result.all()
            assert len(builtin_traces) == 1
            builtin_evaluator_trace = builtin_traces[0]

            builtin_spans_result = await session.execute(
                select(models.Span).where(
                    models.Span.trace_rowid == builtin_evaluator_trace.id,
                )
            )
            builtin_spans = builtin_spans_result.scalars().all()
            assert len(builtin_spans) == 4

            # Parse LLM evaluator spans
            llm_evaluator_span = None
            llm_input_mapping_span = None
            llm_prompt_span = None
            llm_llm_span = None
            llm_parse_span = None
            for span in llm_spans:
                if span.span_kind == "EVALUATOR":
                    llm_evaluator_span = span
                elif span.span_kind == "CHAIN" and span.name == "Input Mapping":
                    llm_input_mapping_span = span
                elif span.span_kind == "PROMPT" and span.name.startswith("Prompt:"):
                    llm_prompt_span = span
                elif span.span_kind == "LLM":
                    llm_llm_span = span
                elif span.span_kind == "CHAIN" and span.name == "Parse Eval Result":
                    llm_parse_span = span

            assert llm_evaluator_span is not None
            assert llm_evaluator_span.parent_id is None
            assert llm_input_mapping_span is not None
            assert llm_input_mapping_span.parent_id == llm_evaluator_span.span_id
            assert llm_prompt_span is not None
            assert llm_prompt_span.parent_id == llm_evaluator_span.span_id
            assert llm_llm_span is not None
            assert llm_llm_span.parent_id == llm_evaluator_span.span_id
            assert llm_parse_span is not None
            assert llm_parse_span.parent_id == llm_evaluator_span.span_id

            # LLM evaluator span
            assert llm_evaluator_span.name == "Evaluator: correctness-evaluator"
            assert llm_evaluator_span.span_kind == "EVALUATOR"
            attributes = dict(flatten(llm_evaluator_span.attributes, recurse_on_sequence=True))
            assert attributes.pop(OPENINFERENCE_SPAN_KIND) == "EVALUATOR"
            raw_input_value = attributes.pop(INPUT_VALUE)
            assert raw_input_value is not None
            input_value = json.loads(raw_input_value)
            assert set(input_value.keys()) == {"input", "output", "reference", "metadata"}
            assert attributes.pop(INPUT_MIME_TYPE) == JSON
            raw_output_value = attributes.pop(OUTPUT_VALUE)
            assert raw_output_value is not None
            output_value = json.loads(raw_output_value)
            assert set(output_value.keys()) == {"results"}
            assert len(output_value["results"]) == 1
            assert set(output_value["results"][0].keys()) == {
                "name",
                "label",
                "score",
                "explanation",
            }
            assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
            assert not attributes
            assert not llm_evaluator_span.events
            assert llm_evaluator_span.status_code == "OK"
            assert not llm_evaluator_span.status_message

            # input mapping span
            assert llm_input_mapping_span.name == "Input Mapping"
            assert llm_input_mapping_span.span_kind == "CHAIN"
            assert llm_input_mapping_span.status_code == "OK"
            assert not llm_input_mapping_span.status_message
            assert not llm_input_mapping_span.events
            attributes = dict(flatten(llm_input_mapping_span.attributes, recurse_on_sequence=True))
            assert attributes.pop(OPENINFERENCE_SPAN_KIND) == "CHAIN"
            input_value = json.loads(attributes.pop(INPUT_VALUE))
            assert input_value == {
                "input_mapping": {
                    "path_mapping": {"input": "$.input", "output": "$.output"},
                    "literal_mapping": {},
                },
                "template_variables": {
                    "input": {"city": "Paris"},
                    "output": {
                        "available_tools": [],
                        "messages": [{"content": "France", "role": "assistant"}],
                    },
                    "reference": {"country": "France"},
                    "metadata": {},
                },
            }
            assert attributes.pop(INPUT_MIME_TYPE) == JSON
            output_value = json.loads(attributes.pop(OUTPUT_VALUE))
            assert output_value == {
                "input": '{"city": "Paris"}',
                "output": '{"messages": [{"role": "assistant", "content": "France"}], "available_tools": []}',
            }
            assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
            assert not attributes

            # Prompt span
            assert llm_prompt_span.name == "Prompt: correctness-evaluator"
            assert llm_prompt_span.span_kind == "PROMPT"
            assert llm_prompt_span.status_code == "OK"
            assert not llm_prompt_span.status_message
            assert not llm_prompt_span.events
            attributes = dict(flatten(llm_prompt_span.attributes, recurse_on_sequence=True))
            assert attributes.pop(OPENINFERENCE_SPAN_KIND) == "PROMPT"
            input_value = json.loads(attributes.pop(INPUT_VALUE))
            assert input_value == {
                "input": '{"city": "Paris"}',
                "output": '{"messages": [{"role": "assistant", "content": "France"}], "available_tools": []}',
            }
            assert attributes.pop(INPUT_MIME_TYPE) == JSON
            output_value = json.loads(attributes.pop(OUTPUT_VALUE))
            assert output_value == {
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an evaluator that assesses the correctness of outputs.",
                    },
                    {
                        "role": "user",
                        "content": (
                            'Input: {"city": "Paris"}\n\n'
                            'Output: {"messages": [{"role": "assistant", "content": "France"}], '
                            '"available_tools": []}\n\n'
                            "Is this output correct?"
                        ),
                    },
                ]
            }
            assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
            assert not attributes

            # llm span
            assert llm_llm_span.name == "ChatCompletion"
            assert llm_llm_span.span_kind == "LLM"
            assert llm_llm_span.status_code == "OK"
            assert not llm_llm_span.status_message
            assert llm_llm_span.llm_token_count_prompt is not None
            assert llm_llm_span.llm_token_count_prompt > 0
            assert llm_llm_span.llm_token_count_completion is not None
            assert llm_llm_span.llm_token_count_completion > 0
            assert llm_llm_span.cumulative_llm_token_count_prompt > 0
            assert llm_llm_span.cumulative_llm_token_count_completion > 0
            attributes = dict(flatten(llm_llm_span.attributes, recurse_on_sequence=True))
            assert attributes.pop(OPENINFERENCE_SPAN_KIND) == "LLM"
            assert attributes.pop(LLM_MODEL_NAME) == "gpt-4-0613"
            assert attributes.pop(LLM_REQUEST_MODEL_NAME) == "gpt-4o"
            assert attributes.pop(LLM_RESPONSE_MODEL_NAME) == "gpt-4-0613"
            assert attributes.pop(LLM_PROVIDER) == "openai"
            assert attributes.pop(LLM_SYSTEM) == "openai"
            assert attributes.pop(URL_FULL) == "https://api.openai.com/v1/chat/completions"
            assert attributes.pop(URL_PATH) == "chat/completions"
            assert attributes.pop(f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}") == "system"
            assert (
                "evaluator" in attributes.pop(f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}").lower()
            )
            assert attributes.pop(f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_ROLE}") == "user"
            assert "Paris" in attributes.pop(f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_CONTENT}")
            token_count_attribute_keys = [
                attribute_key
                for attribute_key in attributes
                if attribute_key.startswith("llm.token_count.")
            ]
            for key in token_count_attribute_keys:
                assert isinstance(attributes.pop(key), int)
            assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
            raw_output_value = attributes.pop(OUTPUT_VALUE)
            output_value = json.loads(raw_output_value)
            assert output_value == {
                "id": "chatcmpl-DQenkImJhoauMjqwwwqLeZGXyTXmE",
                "object": "chat.completion",
                "created": 1775245740,
                "model": "gpt-4-0613",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "id": "call_4q0aw0YpXJlp7wsm38rZs30l",
                                    "type": "function",
                                    "function": {
                                        "name": "correctness",
                                        "arguments": '{\n"label": "incorrect"\n}',
                                    },
                                }
                            ],
                            "annotations": [],
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 104,
                    "completion_tokens": 11,
                    "total_tokens": 115,
                    "prompt_tokens_details": {
                        "cached_tokens": 0,
                        "audio_tokens": 0,
                    },
                    "completion_tokens_details": {
                        "reasoning_tokens": 0,
                        "audio_tokens": 0,
                        "accepted_prediction_tokens": 0,
                        "rejected_prediction_tokens": 0,
                    },
                },
                "service_tier": "default",
            }
            assert attributes.pop(f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}") == "assistant"
            assert isinstance(
                attributes.pop(
                    f"{LLM_OUTPUT_MESSAGES}.0.{MessageAttributes.MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_ID}"
                ),
                str,
            )
            assert (
                attributes.pop(
                    f"{LLM_OUTPUT_MESSAGES}.0.{MessageAttributes.MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_NAME}"
                )
                == "correctness"
            )
            arguments = attributes.pop(
                f"{LLM_OUTPUT_MESSAGES}.0.{MessageAttributes.MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_ARGUMENTS}"
            )
            assert arguments is not None
            assert json.loads(arguments) == {"label": "incorrect"}
            assert attributes.pop(INPUT_MIME_TYPE) == JSON
            assert isinstance(attributes.pop(INPUT_VALUE), str)
            assert isinstance(attributes.pop(LLM_INVOCATION_PARAMETERS), str)
            tool_json_schema = json.loads(attributes.pop(f"{LLM_TOOLS}.0.{TOOL_JSON_SCHEMA}"))
            assert tool_json_schema["type"] == "function"
            assert tool_json_schema["function"]["name"] == "correctness"
            assert not attributes

            # span costs for evaluator trace
            span_costs_result = await session.execute(
                select(models.SpanCost).where(models.SpanCost.trace_rowid == llm_evaluator_trace.id)
            )
            span_costs = span_costs_result.scalars().all()
            assert len(span_costs) == 1
            span_cost = span_costs[0]
            assert span_cost.span_rowid == llm_llm_span.id
            assert span_cost.trace_rowid == llm_llm_span.trace_rowid
            assert span_cost.model_id is not None
            assert span_cost.span_start_time == llm_llm_span.start_time
            assert span_cost.total_cost is not None
            assert span_cost.total_cost > 0
            assert span_cost.total_tokens == (
                llm_llm_span.llm_token_count_prompt + llm_llm_span.llm_token_count_completion
            )
            assert span_cost.prompt_tokens == llm_llm_span.llm_token_count_prompt
            assert span_cost.prompt_cost is not None
            assert span_cost.prompt_cost > 0
            assert span_cost.completion_tokens == llm_llm_span.llm_token_count_completion
            assert span_cost.completion_cost is not None
            assert span_cost.completion_cost > 0

            # span cost details for evaluator trace
            span_cost_details_result = await session.execute(
                select(models.SpanCostDetail).where(
                    models.SpanCostDetail.span_cost_id == span_cost.id
                )
            )
            span_cost_details = span_cost_details_result.scalars().all()
            assert len(span_cost_details) >= 2
            input_detail = next(
                d for d in span_cost_details if d.is_prompt and d.token_type == "input"
            )
            output_detail = next(
                d for d in span_cost_details if not d.is_prompt and d.token_type == "output"
            )
            assert input_detail.span_cost_id == span_cost.id
            assert input_detail.token_type == "input"
            assert input_detail.is_prompt is True
            assert input_detail.tokens == llm_llm_span.llm_token_count_prompt
            assert input_detail.cost is not None
            assert input_detail.cost > 0
            assert input_detail.cost_per_token is not None
            assert output_detail.span_cost_id == span_cost.id
            assert output_detail.token_type == "output"
            assert output_detail.is_prompt is False
            assert output_detail.tokens == llm_llm_span.llm_token_count_completion
            assert output_detail.cost is not None
            assert output_detail.cost > 0
            assert output_detail.cost_per_token is not None

            # chain span
            assert llm_parse_span.name == "Parse Eval Result"
            assert llm_parse_span.span_kind == "CHAIN"
            assert llm_parse_span.status_code == "OK"
            assert not llm_parse_span.status_message
            assert not llm_parse_span.events
            attributes = dict(flatten(llm_parse_span.attributes, recurse_on_sequence=True))
            assert attributes.pop(OPENINFERENCE_SPAN_KIND) == "CHAIN"
            input_value = json.loads(attributes.pop(INPUT_VALUE))
            assert set(input_value.keys()) == {"tool_calls", "output_configs"}
            tool_calls = input_value["tool_calls"]
            assert len(tool_calls) == 1
            tool_call = next(iter(tool_calls.values()))
            assert tool_call["name"] == "correctness"
            assert input_value["output_configs"] == {
                "correctness": {
                    "values": [
                        {"label": "correct", "score": 1.0},
                        {"label": "incorrect", "score": 0.0},
                    ]
                }
            }
            assert attributes.pop(INPUT_MIME_TYPE) == JSON
            output_value = json.loads(attributes.pop(OUTPUT_VALUE))
            assert output_value == {
                "results": [
                    {
                        "name": "correctness-evaluator",
                        "label": "incorrect",
                        "score": 0.0,
                        "explanation": None,
                    }
                ]
            }
            assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
            assert not attributes

            # built-in evaluator spans
            builtin_evaluator_span = None
            builtin_input_mapping_span = None
            builtin_execution_span = None
            builtin_parse_span = None
            for span in builtin_spans:
                if span.span_kind == "EVALUATOR":
                    builtin_evaluator_span = span
                elif span.span_kind == "CHAIN":
                    if span.name == "Input Mapping":
                        builtin_input_mapping_span = span
                    elif span.name == "exact_match":
                        builtin_execution_span = span
                    elif span.name == "Parse Eval Result":
                        builtin_parse_span = span

            assert builtin_evaluator_span is not None
            assert builtin_input_mapping_span is not None
            assert builtin_execution_span is not None
            assert builtin_parse_span is not None

            # Verify span hierarchy
            assert builtin_evaluator_span.parent_id is None
            assert builtin_input_mapping_span.parent_id == builtin_evaluator_span.span_id
            assert builtin_execution_span.parent_id == builtin_evaluator_span.span_id
            assert builtin_parse_span.parent_id == builtin_evaluator_span.span_id

            # Built-in evaluator span
            assert builtin_evaluator_span.name == "Evaluator: exact-match"
            assert builtin_evaluator_span.span_kind == "EVALUATOR"
            assert builtin_evaluator_span.status_code == "OK"
            assert not builtin_evaluator_span.status_message
            assert not builtin_evaluator_span.events
            attributes = dict(flatten(builtin_evaluator_span.attributes, recurse_on_sequence=True))
            assert attributes.pop(OPENINFERENCE_SPAN_KIND) == "EVALUATOR"
            assert json.loads(attributes.pop(INPUT_VALUE)) == {
                "input": {"city": "Paris"},
                "output": {
                    "messages": [{"role": "assistant", "content": "France"}],
                    "available_tools": [],
                },
                "reference": {"country": "France"},
                "metadata": {},
            }
            assert attributes.pop(INPUT_MIME_TYPE) == JSON
            assert json.loads(attributes.pop(OUTPUT_VALUE)) == {
                "label": "true",
                "score": 1.0,
                "explanation": "expected matches actual",
            }
            assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
            assert not attributes

            # Built-in input mapping span
            assert builtin_input_mapping_span.name == "Input Mapping"
            assert builtin_input_mapping_span.span_kind == "CHAIN"
            assert builtin_input_mapping_span.status_code == "OK"
            assert not builtin_input_mapping_span.status_message
            assert not builtin_input_mapping_span.events
            attributes = dict(
                flatten(builtin_input_mapping_span.attributes, recurse_on_sequence=True)
            )
            assert attributes.pop(OPENINFERENCE_SPAN_KIND) == "CHAIN"
            assert json.loads(attributes.pop(INPUT_VALUE)) == {
                "input_mapping": {
                    "path_mapping": {"actual": "$.output.messages[0].content"},
                    "literal_mapping": {"expected": "France"},
                },
                "template_variables": {
                    "input": {"city": "Paris"},
                    "output": {
                        "messages": [{"role": "assistant", "content": "France"}],
                        "available_tools": [],
                    },
                    "reference": {"country": "France"},
                    "metadata": {},
                },
            }
            assert attributes.pop(INPUT_MIME_TYPE) == JSON
            assert json.loads(attributes.pop(OUTPUT_VALUE)) == {
                "expected": "France",
                "actual": "France",
            }
            assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
            assert not attributes

            assert builtin_execution_span.name == "exact_match"
            assert builtin_execution_span.span_kind == "CHAIN"
            assert builtin_execution_span.status_code == "OK"
            assert not builtin_execution_span.status_message
            assert not builtin_execution_span.events
            attributes = dict(flatten(builtin_execution_span.attributes, recurse_on_sequence=True))
            assert attributes.pop(OPENINFERENCE_SPAN_KIND) == "CHAIN"
            assert json.loads(attributes.pop(INPUT_VALUE)) == {
                "expected": "France",
                "actual": "France",
                "case_sensitive": True,
            }
            assert attributes.pop(INPUT_MIME_TYPE) == JSON
            assert json.loads(attributes.pop(OUTPUT_VALUE)) is True
            assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
            assert not attributes

            # Built-in parse span (Parse Eval Result)
            assert builtin_parse_span.name == "Parse Eval Result"
            assert builtin_parse_span.span_kind == "CHAIN"
            assert not builtin_parse_span.status_message
            assert not builtin_parse_span.events
            attributes = dict(flatten(builtin_parse_span.attributes, recurse_on_sequence=True))
            assert attributes.pop(OPENINFERENCE_SPAN_KIND) == "CHAIN"
            assert json.loads(attributes.pop(INPUT_VALUE)) is True
            assert attributes.pop(INPUT_MIME_TYPE) == JSON
            output_value = json.loads(attributes.pop(OUTPUT_VALUE))
            assert output_value == {
                "label": "true",
                "score": 1.0,
                "explanation": "expected matches actual",
            }
            assert attributes.pop(OUTPUT_MIME_TYPE) == JSON
            assert not attributes

    async def test_evaluator_not_emitted_when_task_errors(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        single_example_dataset: models.Dataset,
        assign_correctness_llm_evaluator_to_dataset: Callable[
            [int], Awaitable[models.DatasetEvaluators]
        ],
        custom_vcr: CustomVCR,
        db: DbSessionFactory,
    ) -> None:
        dataset_evaluator = await assign_correctness_llm_evaluator_to_dataset(
            single_example_dataset.id
        )
        evaluator_gid = str(
            GlobalID(type_name=DatasetEvaluator.__name__, node_id=str(dataset_evaluator.id))
        )
        dataset_gid = str(
            GlobalID(type_name=Dataset.__name__, node_id=str(single_example_dataset.id))
        )
        version_gid = str(GlobalID(type_name=DatasetVersion.__name__, node_id=str(1)))
        variables: dict[str, Any] = {
            "input": {
                "datasetId": dataset_gid,
                "datasetVersionId": version_gid,
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [
                                                {
                                                    "text": {
                                                        "text": "What country is {city} in? Answer in one word, no punctuation."
                                                    }
                                                }
                                            ],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-nonexistent-model",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                            "evaluators": [
                                {
                                    "id": evaluator_gid,
                                    "name": "correctness",
                                    "inputMapping": {
                                        "literalMapping": {},
                                        "pathMapping": {
                                            "input": "$.input",
                                            "output": "$.output",
                                        },
                                    },
                                }
                            ],
                        },
                    },
                ],
                "repetitions": 1,
            }
        }

        error_chunks: list[Any] = []
        evaluation_chunks: list[Any] = []

        with custom_vcr.use_cassette():
            async for payload in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                typename = payload["experimentsOverDataset"]["__typename"]
                if typename == ChatCompletionSubscriptionError.__name__:
                    error_chunks.append(payload["experimentsOverDataset"])
                elif typename == EvaluationChunk.__name__:
                    evaluation_chunks.append(payload["experimentsOverDataset"])

        # Verify we got an error chunk (message may mention model or be a connection/API error)
        assert len(error_chunks) == 1
        assert len(error_chunks[0]["message"]) > 0

        # Verify no evaluation chunks were emitted
        assert len(evaluation_chunks) == 0

        # Verify no experiment run annotations were persisted
        async with db() as session:
            result = await session.execute(select(models.ExperimentRunAnnotation))
            annotations = result.scalars().all()
            assert len(annotations) == 0

    async def test_a_dataset_evaluator_that_cannot_run_is_refused_by_name_before_any_experiment(
        self,
        gql_client: AsyncGraphQLClient,
        single_example_dataset: models.Dataset,
        assign_correctness_llm_evaluator_to_dataset: Callable[
            [int], Awaitable[models.DatasetEvaluators]
        ],
        db: DbSessionFactory,
    ) -> None:
        dataset_evaluator = await assign_correctness_llm_evaluator_to_dataset(
            single_example_dataset.id
        )
        variables: dict[str, Any] = {
            "input": {
                "datasetId": str(GlobalID(Dataset.__name__, str(single_example_dataset.id))),
                "datasetVersionId": str(GlobalID(DatasetVersion.__name__, "1")),
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [{"text": {"text": "Where is {city}?"}}],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-4",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                            "evaluators": [
                                {
                                    "id": str(
                                        GlobalID(
                                            DatasetEvaluator.__name__, str(dataset_evaluator.id)
                                        )
                                    ),
                                    "name": "correctness",
                                    "inputMapping": {"literalMapping": {}, "pathMapping": {}},
                                }
                            ],
                        },
                    },
                ],
                "repetitions": 1,
            }
        }

        with (
            patch(
                "phoenix.server.evaluators.resolution.get_chat_client",
                AsyncMock(side_effect=BadRequest("The server has no OpenAI API key.")),
            ),
            pytest.raises(
                RuntimeError,
                match=re.escape(
                    f'Evaluator "{dataset_evaluator.name.root}": The server has no OpenAI API key.'
                ),
            ),
        ):
            async for _ in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                pass

        async with db() as session:
            assert (await session.scalars(select(models.Experiment.id))).all() == []

    async def test_a_task_without_a_key_points_to_the_api_keys_menu(
        self,
        gql_client: AsyncGraphQLClient,
        single_example_dataset: models.Dataset,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
        variables: dict[str, Any] = {
            "input": {
                "datasetId": str(GlobalID(Dataset.__name__, str(single_example_dataset.id))),
                "datasetVersionId": str(GlobalID(DatasetVersion.__name__, "1")),
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [{"text": {"text": "Where is {city}?"}}],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-4",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                        },
                    },
                ],
                "credentials": [],
                "repetitions": 1,
            }
        }

        with pytest.raises(
            RuntimeError,
            match=re.escape(
                "OpenAI needs an API key. Add one under API Keys, or choose another model."
            ),
        ):
            async for _ in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                pass

    async def test_single_output_annotation_is_named_after_the_binding(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        single_example_dataset: models.Dataset,
        assign_exact_match_builtin_evaluator_to_dataset: Callable[
            ..., Awaitable[models.DatasetEvaluators]
        ],
        custom_vcr: CustomVCR,
        db: DbSessionFactory,
    ) -> None:
        builtin_dataset_evaluator = await assign_exact_match_builtin_evaluator_to_dataset(
            single_example_dataset.id,
            input_mapping=InputMapping(
                literal_mapping={"expected": "test", "actual": "test"},
                path_mapping={},
            ),
            output_configs=[
                CategoricalOutputConfig(
                    type=AnnotationType.CATEGORICAL.value,
                    name="my-dataset-exact-match",
                    optimization_direction=OptimizationDirection.MAXIMIZE,
                    values=[
                        CategoricalAnnotationValue(label="true", score=1.0),
                        CategoricalAnnotationValue(label="false", score=0.0),
                    ],
                )
            ],
        )
        evaluator_gid = str(
            GlobalID(
                type_name=DatasetEvaluator.__name__,
                node_id=str(builtin_dataset_evaluator.id),
            )
        )
        dataset_gid = str(
            GlobalID(type_name=Dataset.__name__, node_id=str(single_example_dataset.id))
        )
        version_gid = str(GlobalID(type_name=DatasetVersion.__name__, node_id=str(1)))
        variables: dict[str, Any] = {
            "input": {
                "datasetId": dataset_gid,
                "datasetVersionId": version_gid,
                "tasks": [
                    {
                        "prompt": {
                            "promptVersion": {
                                "templateFormat": "F_STRING",
                                "template": {
                                    "messages": [
                                        {
                                            "role": "USER",
                                            "content": [
                                                {
                                                    "text": {
                                                        "text": "What country is {city} in? Answer in one word, no punctuation."
                                                    }
                                                }
                                            ],
                                        }
                                    ]
                                },
                                "modelProvider": "OPENAI",
                                "modelName": "gpt-4o",
                                "invocationParameters": {"openai": {}},
                                "tools": None,
                            },
                            "evaluators": [
                                {
                                    "id": evaluator_gid,
                                    "name": "my-dataset-exact-match",
                                    "inputMapping": {"literalMapping": {}, "pathMapping": {}},
                                }
                            ],
                        },
                    },
                ],
                "repetitions": 1,
            }
        }

        evaluation_chunks: list[Any] = []

        custom_vcr.register_matcher(
            _request_bodies_contain_same_city.__name__, _request_bodies_contain_same_city
        )
        with custom_vcr.use_cassette():
            async for payload in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            ):
                typename = payload["experimentsOverDataset"]["__typename"]
                if typename == EvaluationChunk.__name__:
                    evaluation_chunks.append(payload["experimentsOverDataset"])

        assert len(evaluation_chunks) == 1
        eval_chunk = evaluation_chunks[0]
        eval_annotation = eval_chunk["experimentRunEvaluation"]
        assert eval_annotation["name"] == builtin_dataset_evaluator.name.root
        assert eval_annotation["annotatorKind"] == "CODE"

        async with db() as session:
            result = await session.execute(select(models.ExperimentRunAnnotation))
            annotations = result.scalars().all()
            assert len(annotations) == 1

            annotation = annotations[0]
            assert annotation.name == builtin_dataset_evaluator.name.root
            assert annotation.annotator_kind == "CODE"


class TestExperimentsOverDatasetSubscription:
    QUERY = """
      subscription ExperimentsOverDatasetSubscription($input: ExperimentsOverDatasetInput!) {
        experimentsOverDataset(input: $input) {
          __typename
          experimentId
          datasetExampleId
          ... on ChatCompletionSubscriptionExperiment {
            experiment {
              id
              name
            }
          }
          ... on ChatCompletionSubscriptionResult {
            experimentRun {
              id
              output
              error
            }
          }
          ... on ChatCompletionSubscriptionError {
            message
          }
          ... on EvaluationChunk {
            evaluatorName
            error
            experimentRunEvaluation {
              id
              name
              label
              score
              annotatorKind
            }
          }
        }
      }
    """

    @staticmethod
    def _prompt_task(template_text: str, *, prompt_name: Optional[str] = None) -> dict[str, Any]:
        return {
            "prompt": {
                "promptName": prompt_name,
                "promptVersion": {
                    "templateFormat": "F_STRING",
                    "template": {
                        "messages": [
                            {"role": "USER", "content": [{"text": {"text": template_text}}]}
                        ]
                    },
                    "modelProvider": "OPENAI",
                    "modelName": "gpt-4o",
                    "invocationParameters": {"openai": {}},
                    "tools": None,
                },
            }
        }

    @staticmethod
    def _evaluator_task(sandbox_config_id: str, **evaluator_fields: Any) -> dict[str, Any]:
        return {
            "evaluator": {
                "evaluator": {
                    "inlineCodeEvaluator": {
                        "name": "answer-length",
                        "language": "PYTHON",
                        "sourceCode": "def evaluate(output):\n    return len(output)",
                        "sandboxConfigId": sandbox_config_id,
                        "outputConfigs": [
                            {
                                "continuous": {
                                    "name": "length",
                                    "optimizationDirection": "MAXIMIZE",
                                    "lowerBound": 0,
                                }
                            }
                        ],
                    }
                },
                "inputMapping": {"literalMapping": {}, "pathMapping": {"output": "$.input"}},
                **evaluator_fields,
            }
        }

    @staticmethod
    def _decision_evaluator_task(evaluator_id: GlobalID, source: dict[str, str]) -> dict[str, Any]:
        return {
            "evaluator": {
                "evaluator": {"decisionEvaluatorId": str(evaluator_id)},
                "inputMapping": {"literalMapping": {"ticket": "hi"}, "pathMapping": {}},
                "source": source,
            }
        }

    @staticmethod
    async def _saved_decision_evaluators(
        gql_client: AsyncGraphQLClient, db: DbSessionFactory
    ) -> dict[str, GlobalID]:
        binding_ids = [await _bind_judge(gql_client, name=name) for name in ("triage", "other")]
        async with db() as session:
            evaluators = []
            for binding_id in binding_ids:
                binding = await session.get(models.DatasetEvaluators, binding_id)
                assert binding is not None
                evaluator = await session.get(models.DecisionEvaluator, binding.evaluator_id)
                assert evaluator is not None
                evaluators.append(evaluator)
        return {
            "evaluator": GlobalID("DecisionEvaluator", str(evaluators[0].id)),
            "version": GlobalID("DecisionVersion", str(evaluators[0].selected_version.id)),
            "binding": GlobalID("DatasetEvaluator", str(binding_ids[0])),
            "deleted_binding": GlobalID("DatasetEvaluator", "999"),
            "other_evaluator": GlobalID("DecisionEvaluator", str(evaluators[1].id)),
            "other_version": GlobalID("DecisionVersion", str(evaluators[1].selected_version.id)),
            "other_binding": GlobalID("DatasetEvaluator", str(binding_ids[1])),
            "code_evaluator": GlobalID("CodeEvaluator", "1"),
            "prompt_version": GlobalID("PromptVersion", "1"),
            "project_binding": GlobalID("ProjectEvaluator", "1"),
        }

    @staticmethod
    def _input(tasks: list[dict[str, Any]], **fields: Any) -> dict[str, Any]:
        return {
            "input": {
                "datasetId": str(GlobalID(type_name=Dataset.__name__, node_id="1")),
                "datasetVersionId": str(GlobalID(type_name=DatasetVersion.__name__, node_id="1")),
                "repetitions": 1,
                "tasks": tasks,
                **fields,
            }
        }

    async def _collect(
        self, gql_client: AsyncGraphQLClient, variables: dict[str, Any]
    ) -> list[dict[str, Any]]:
        return [
            payload["experimentsOverDataset"]
            async for payload in gql_client.subscription(
                query=self.QUERY,
                variables=variables,
                operation_name="ExperimentsOverDatasetSubscription",
            )
        ]

    async def test_two_prompt_tasks_become_two_experiments_emitted_in_task_order(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        playground_dataset_with_patch_revision: None,
        db: DbSessionFactory,
    ) -> None:
        # A template variable no example has: every run fails while formatting, so the
        # experiments complete without a model call.
        variables = self._input(
            [
                self._prompt_task("Where is {country}?", prompt_name="first"),
                self._prompt_task("Where is {country}?", prompt_name="second"),
            ]
        )

        payloads = await self._collect(gql_client, variables)

        experiment_payloads, run_payloads = payloads[:2], payloads[2:]
        assert [p["__typename"] for p in experiment_payloads] == [
            ChatCompletionSubscriptionExperiment.__name__
        ] * 2
        assert [p["experiment"]["name"] for p in experiment_payloads] == [
            "playground-experiment prompt:first",
            "playground-experiment prompt:second",
        ]
        experiment_ids = [p["experimentId"] for p in experiment_payloads]
        assert len(set(experiment_ids)) == 2
        assert [p["experiment"]["id"] for p in experiment_payloads] == experiment_ids
        assert run_payloads
        assert all(
            p["__typename"] == ChatCompletionSubscriptionError.__name__ for p in run_payloads
        )
        assert all("country" in p["message"] for p in run_payloads)
        # every payload names its experiment, and each experiment covers the three examples
        assert Counter(p["experimentId"] for p in run_payloads) == {
            experiment_ids[0]: 3,
            experiment_ids[1]: 3,
        }

        db_experiment_ids = [int(GlobalID.from_id(gid).node_id) for gid in experiment_ids]
        async with db() as session:
            prompt_tasks = (
                await session.scalars(
                    select(models.ExperimentPromptTask).where(
                        models.ExperimentPromptTask.id.in_(db_experiment_ids)
                    )
                )
            ).all()
            assert len(prompt_tasks) == 2
            runs = (
                await session.scalars(
                    select(models.ExperimentRun).where(
                        models.ExperimentRun.experiment_id.in_(db_experiment_ids)
                    )
                )
            ).all()
            assert len(runs) == 6
            assert all(run.error for run in runs)

    async def test_example_ids_scope_each_experiment_to_those_examples(
        self,
        gql_client: AsyncGraphQLClient,
        openai_api_key: str,
        playground_dataset_with_patch_revision: None,
        db: DbSessionFactory,
    ) -> None:
        # A row's play button: the tasks run on one example, as experiments whose
        # snapshot holds only that example. The missing template variable fails the
        # run while formatting, so no model is called.
        example_id = str(GlobalID(type_name=DatasetExample.__name__, node_id="2"))
        variables = self._input(
            [self._prompt_task("Where is {country}?")],
            exampleIds=[example_id],
        )

        payloads = await self._collect(gql_client, variables)

        experiment_payload, *run_payloads = payloads
        assert experiment_payload["__typename"] == ChatCompletionSubscriptionExperiment.__name__
        assert [p["datasetExampleId"] for p in run_payloads] == [example_id]

        db_experiment_id = int(GlobalID.from_id(experiment_payload["experimentId"]).node_id)
        async with db() as session:
            snapshot = (
                await session.scalars(
                    select(models.ExperimentDatasetExample.dataset_example_id).where(
                        models.ExperimentDatasetExample.experiment_id == db_experiment_id
                    )
                )
            ).all()
            assert list(snapshot) == [2]
            runs = (
                await session.scalars(
                    select(models.ExperimentRun).where(
                        models.ExperimentRun.experiment_id == db_experiment_id
                    )
                )
            ).all()
            assert len(runs) == 1

    async def test_code_evaluator_task_persists_runs_and_annotations_and_emits_chunks(
        self,
        gql_client: AsyncGraphQLClient,
        playground_dataset_with_patch_revision: None,
        sandbox_config: models.SandboxConfig,
        db: DbSessionFactory,
    ) -> None:
        # A stateless backend takes the ephemeral execution path in the daemon too
        backend = AsyncMock(spec=BaseNoSessionBackend)
        backend.execute_with_inputs = AsyncMock(
            return_value=ExecutionResult(
                stdout=f"{PHOENIX_RESULT_BEGIN}\n0.75\n{PHOENIX_RESULT_END}\n",
                stderr="",
                error=None,
            )
        )
        sandbox_config_id = str(GlobalID("SandboxConfig", str(sandbox_config.id)))
        # A draft that was never saved: the client sends a source with every id null
        source = {
            "evaluatorId": None,
            "promptVersionId": None,
            "datasetEvaluatorId": None,
            "projectEvaluatorId": None,
        }
        variables = self._input([self._evaluator_task(sandbox_config_id, source=source)])

        with patch(
            "phoenix.server.evaluators.resolution.build_sandbox_backend", return_value=backend
        ):
            payloads = await self._collect(gql_client, variables)

        experiment_payload = payloads[0]
        assert experiment_payload["__typename"] == ChatCompletionSubscriptionExperiment.__name__
        assert experiment_payload["experiment"]["name"] == (
            "playground-experiment evaluator:answer-length"
        )
        experiment_id = experiment_payload["experimentId"]
        assert all(p["experimentId"] == experiment_id for p in payloads)
        results = [
            p for p in payloads if p["__typename"] == ChatCompletionSubscriptionResult.__name__
        ]
        chunks = [p for p in payloads if p["__typename"] == EvaluationChunk.__name__]
        assert len(payloads) == 1 + len(results) + len(chunks)
        assert len(results) == 3
        assert len(chunks) == 3
        for result in results:
            assert result["experimentRun"]["error"] is None
            # ExperimentRun.output resolves to the stored task_output
            verdict = result["experimentRun"]["output"]
            assert (verdict["name"], verdict["score"]) == ("answer-length", 0.75)
        for chunk in chunks:
            assert chunk["evaluatorName"] == "answer-length"
            assert chunk["error"] is None
            evaluation = chunk["experimentRunEvaluation"]
            assert (evaluation["name"], evaluation["score"], evaluation["annotatorKind"]) == (
                "answer-length",
                0.75,
                "CODE",
            )
        # each example's run arrives before its evaluation
        for example_id in {p["datasetExampleId"] for p in results}:
            assert [p["__typename"] for p in payloads if p["datasetExampleId"] == example_id] == [
                ChatCompletionSubscriptionResult.__name__,
                EvaluationChunk.__name__,
            ]

        db_experiment_id = int(GlobalID.from_id(experiment_id).node_id)
        async with db() as session:
            evaluator_task = await session.get(models.ExperimentEvaluatorTask, db_experiment_id)
            assert evaluator_task is not None
            assert evaluator_task.name == Identifier("answer-length")
            assert evaluator_task.evaluator_kind == "CODE"
            assert evaluator_task.definition.type == "inline_code_evaluator"
            assert evaluator_task.definition.source is None
            assert evaluator_task.input_mapping.path_mapping == {"output": "$.input"}
            assert [config.name for config in evaluator_task.output_configs] == ["length"]
            runs = (
                await session.scalars(
                    select(models.ExperimentRun).where(
                        models.ExperimentRun.experiment_id == db_experiment_id
                    )
                )
            ).all()
            assert len(runs) == 3
            annotations = (
                await session.scalars(
                    select(models.ExperimentRunAnnotation).where(
                        models.ExperimentRunAnnotation.experiment_run_id.in_(
                            [run.id for run in runs]
                        )
                    )
                )
            ).all()
            assert [(a.name, a.annotator_kind, a.score) for a in annotations] == [
                ("answer-length", "CODE", 0.75)
            ] * 3

    async def test_mixed_task_kinds_are_rejected(
        self,
        gql_client: AsyncGraphQLClient,
        playground_dataset_with_patch_revision: None,
        sandbox_config: models.SandboxConfig,
    ) -> None:
        sandbox_config_id = str(GlobalID("SandboxConfig", str(sandbox_config.id)))
        variables = self._input(
            [self._prompt_task("Where is {city}?"), self._evaluator_task(sandbox_config_id)]
        )

        with pytest.raises(
            RuntimeError, match="Tasks must all be prompt or decision tasks or all evaluators"
        ):
            await self._collect(gql_client, variables)

    async def test_an_llm_evaluator_task_without_output_configs_is_refused_before_any_experiment(
        self,
        gql_client: AsyncGraphQLClient,
        playground_dataset_with_patch_revision: None,
        db: DbSessionFactory,
    ) -> None:
        label = {"type": "string", "enum": ["correct", "incorrect"]}
        task = {
            "evaluator": {
                "evaluator": {
                    "inlineLlmEvaluator": {
                        "name": "correctness",
                        "promptVersion": {
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "Is {{input}} right?"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {}},
                            "tools": {
                                "tools": [
                                    {
                                        "function": {
                                            "name": "correctness",
                                            "parameters": {
                                                "type": "object",
                                                "properties": {"label": label},
                                                "required": ["label"],
                                            },
                                        }
                                    }
                                ],
                                "toolChoice": {"functionName": "correctness"},
                            },
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4",
                        },
                        "outputConfigs": [],
                    }
                },
                "inputMapping": {"literalMapping": {}, "pathMapping": {"input": "$.input"}},
            }
        }

        with (
            patch(
                "phoenix.server.evaluators.resolution.get_chat_client",
                AsyncMock(return_value=MagicMock()),
            ),
            pytest.raises(RuntimeError, match="At least one output config is required."),
        ):
            await self._collect(gql_client, self._input([task]))

        async with db() as session:
            assert (await session.scalars(select(models.Experiment.id))).all() == []

    async def test_dataset_evaluators_cannot_be_attached_to_an_evaluator_task(
        self,
        gql_client: AsyncGraphQLClient,
        playground_dataset_with_patch_revision: None,
        sandbox_config: models.SandboxConfig,
    ) -> None:
        sandbox_config_id = str(GlobalID("SandboxConfig", str(sandbox_config.id)))
        variables = self._input([self._evaluator_task(sandbox_config_id, evaluators=[])])

        with pytest.raises(RuntimeError, match="evaluators"):
            await self._collect(gql_client, variables)

    async def test_a_built_in_evaluator_task_rejects_a_source(
        self,
        gql_client: AsyncGraphQLClient,
        playground_dataset_with_patch_revision: None,
    ) -> None:
        task = {
            "evaluator": {
                "evaluator": {"builtInEvaluatorId": str(GlobalID("BuiltInEvaluator", "1"))},
                "inputMapping": {"literalMapping": {}, "pathMapping": {}},
                "source": {"datasetEvaluatorId": str(GlobalID("DatasetEvaluator", "1"))},
            }
        }

        with pytest.raises(RuntimeError, match="built-in evaluator task does not take a source"):
            await self._collect(gql_client, self._input([task]))

    @pytest.mark.parametrize(
        "source, binding",
        [
            pytest.param({}, None, id="empty"),
            pytest.param({"decisionVersionId": "version"}, None, id="version-only"),
            pytest.param({"datasetEvaluatorId": "binding"}, "binding", id="binding-only"),
            pytest.param(
                {
                    "evaluatorId": "evaluator",
                    "decisionVersionId": "version",
                    "datasetEvaluatorId": "binding",
                },
                "binding",
                id="matching-ids",
            ),
            pytest.param(
                {"datasetEvaluatorId": "deleted_binding"}, "deleted_binding", id="deleted-binding"
            ),
        ],
    )
    async def test_a_decision_evaluator_task_keeps_its_evaluator_and_version_as_its_source(
        self,
        gql_client: AsyncGraphQLClient,
        playground_dataset_with_patch_revision: None,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        source: dict[str, str],
        binding: Optional[str],
    ) -> None:
        ids = await self._saved_decision_evaluators(gql_client, db)
        answers = DecisionResponse(
            model="tev1",
            answers={"urgent": PredicateAnswer(probability=0.7), "team": RefusalAnswer()},
            input_tokens=1,
            output_tokens=1,
        )
        monkeypatch.setattr(TypeSafeDecisionClient, "invoke", AsyncMock(return_value=answers))
        task = self._decision_evaluator_task(
            ids["evaluator"], {field: str(ids[name]) for field, name in source.items()}
        )
        variables = self._input(
            [task], credentials=[{"envVarName": "TYPESAFE_API_KEY", "value": "test"}]
        )

        payloads = await self._collect(gql_client, variables)

        db_experiment_id = int(GlobalID.from_id(payloads[0]["experimentId"]).node_id)
        async with db() as session:
            evaluator_task = await session.get(models.ExperimentEvaluatorTask, db_experiment_id)
        assert evaluator_task is not None
        assert isinstance(evaluator_task.definition, InlineDecisionEvaluatorDefinition)
        assert evaluator_task.definition.source == EvaluatorSource(
            evaluator_id=int(ids["evaluator"].node_id),
            decision_version_id=int(ids["version"].node_id),
            dataset_evaluator_id=int(ids[binding].node_id) if binding else None,
        )

    @pytest.mark.parametrize(
        "source, message",
        [
            pytest.param(
                {"evaluatorId": "other_evaluator"},
                "source evaluator is not the evaluator this task runs",
                id="conflicting-evaluator",
            ),
            pytest.param(
                {"decisionVersionId": "other_version"},
                "source decision version is not the version this task runs",
                id="conflicting-version",
            ),
            pytest.param(
                {"datasetEvaluatorId": "other_binding"},
                "source binding is for a different evaluator",
                id="mismatched-binding",
            ),
            pytest.param(
                {"evaluatorId": "code_evaluator"},
                "Expected a DecisionEvaluator id for the source evaluator",
                id="evaluator-of-another-kind",
            ),
            pytest.param(
                {"promptVersionId": "prompt_version"},
                "Only an LLM evaluator task's source takes a prompt version",
                id="prompt-version",
            ),
            pytest.param(
                {"datasetEvaluatorId": "binding", "projectEvaluatorId": "project_binding"},
                "dataset evaluator or a project evaluator, not both",
                id="both-bindings",
            ),
        ],
    )
    async def test_a_decision_evaluator_task_rejects_a_source_that_disagrees_with_it(
        self,
        gql_client: AsyncGraphQLClient,
        playground_dataset_with_patch_revision: None,
        db: DbSessionFactory,
        source: dict[str, str],
        message: str,
    ) -> None:
        ids = await self._saved_decision_evaluators(gql_client, db)
        task = self._decision_evaluator_task(
            ids["evaluator"], {field: str(ids[name]) for field, name in source.items()}
        )

        with pytest.raises(RuntimeError, match=message):
            await self._collect(gql_client, self._input([task]))

    async def test_a_code_evaluator_task_source_rejects_a_decision_version(
        self,
        gql_client: AsyncGraphQLClient,
        playground_dataset_with_patch_revision: None,
        sandbox_config: models.SandboxConfig,
    ) -> None:
        sandbox_config_id = str(GlobalID("SandboxConfig", str(sandbox_config.id)))
        source = {"decisionVersionId": str(GlobalID("DecisionVersion", "1"))}

        with pytest.raises(
            RuntimeError, match="Only a decision evaluator task's source takes a decision version"
        ):
            await self._collect(
                gql_client, self._input([self._evaluator_task(sandbox_config_id, source=source)])
            )

    async def test_ephemeral_experiments_are_stopped_when_the_stream_closes(
        self,
        db: DbSessionFactory,
        openai_api_key: str,
        playground_dataset_with_patch_revision: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Closing the stream stops every ephemeral experiment the run created.

        The HTTP test client cannot leave a multipart stream early, so this drives the
        subscription's generator directly against a real runner.
        """
        stopped: list[int] = []
        original_stop = ExperimentRunner.stop_experiment

        async def stop_and_record(runner: ExperimentRunner, experiment_id: int) -> bool:
            stopped.append(experiment_id)
            return await original_stop(runner, experiment_id)

        monkeypatch.setattr(ExperimentRunner, "stop_experiment", stop_and_record)

        # Hold every task, so both experiments are still running when the client leaves
        task_started = anyio.Event()

        async def hold(work_item: TaskWorkItem) -> None:
            task_started.set()
            await anyio.sleep_forever()

        monkeypatch.setattr(TaskWorkItem, "execute", hold)

        runner = ExperimentRunner(
            db,
            decrypt=lambda b: b,
            tracer_factory=lambda: Tracer(span_cost_calculator=cast(Any, MagicMock())),
            sandbox_session_manager=cast(Any, MagicMock(replica_id="replica-1")),
            sandbox_runtime=cast(Any, None),
        )
        info = MagicMock()
        info.context.db = db
        info.context.decrypt = lambda b: b
        info.context.sandbox_runtime = None
        info.context.experiment_runner = runner
        info.context.user_id = None
        prompt_task = ExperimentTaskInput(
            prompt=PromptTaskInput(
                prompt_version=ChatPromptVersionInput(
                    template_format=PromptTemplateFormat.F_STRING,
                    template=PromptChatTemplateInput(
                        messages=[
                            PromptMessageInput(
                                role=PromptMessageRole.USER,
                                content=[
                                    ContentPartInput(
                                        text=TextContentValueInput(text="Where is {city}?")
                                    )
                                ],
                            )
                        ],
                    ),
                    invocation_parameters=PromptInvocationParametersInput(
                        openai=PromptOpenAIInvocationParametersInput()
                    ),
                    model_provider=GenerativeProviderKey.OPENAI,
                    model_name="gpt-4",
                    tools=None,
                ),
            )
        )
        input = ExperimentsOverDatasetInput(
            dataset_id=GlobalID(Dataset.__name__, "1"),
            dataset_version_id=GlobalID(DatasetVersion.__name__, "1"),
            repetitions=1,
            create_ephemeral_experiment=True,
            tasks=[prompt_task, prompt_task],
        )

        async with runner:
            stream = _stream_experiments_over_dataset(cast(Any, info), input)
            experiment_ids: list[int] = []
            for _ in range(2):
                payload = await stream.__anext__()
                assert isinstance(payload, ChatCompletionSubscriptionExperiment)
                assert payload.experiment_id is not None
                experiment_ids.append(int(payload.experiment_id.node_id))
            # The next payload starts both experiments and then waits on their streams
            next_payload = asyncio.ensure_future(stream.__anext__())
            with anyio.fail_after(30):
                await task_started.wait()
            assert set(runner._experiments) == set(experiment_ids)

            next_payload.cancel()  # the client leaves
            await asyncio.gather(next_payload, return_exceptions=True)

            assert sorted(stopped) == sorted(experiment_ids)
            assert runner._experiments == {}


def _request_bodies_contain_same_city(request1: VCRRequest, request2: VCRRequest) -> None:
    assert _extract_city(request1.body.decode()) == _extract_city(request2.body.decode())


def _extract_city(body: str) -> str:
    if match := re.search(r"What country is (\w+) in\?", body):
        return match.group(1)
    raise ValueError(f"Could not extract city from body: {body}")


def _dataset_example_id(work_item: object) -> Optional[int]:
    """Dataset example ID of a task work item, or None for anything else."""
    if isinstance(work_item, TaskWorkItem):
        return int(work_item.dataset_example_revision.dataset_example_id)
    return None


# Pins the OpenAI API type so cassettes stay on /v1/chat/completions regardless of
# the model-name routing default.
CHAT_COMPLETIONS_CONNECTION_CONFIG = {"openaiApiType": "CHAT_COMPLETIONS"}

# span kind values
LLM = OpenInferenceSpanKindValues.LLM.value
JSON = OpenInferenceMimeTypeValues.JSON.value
TEXT = OpenInferenceMimeTypeValues.TEXT.value

# message attributes
MESSAGE_CONTENT = MessageAttributes.MESSAGE_CONTENT
MESSAGE_ROLE = MessageAttributes.MESSAGE_ROLE


# span attributes
OPENINFERENCE_SPAN_KIND = SpanAttributes.OPENINFERENCE_SPAN_KIND
LLM_MODEL_NAME = SpanAttributes.LLM_MODEL_NAME
LLM_REQUEST_MODEL_NAME = SpanAttributes.LLM_REQUEST_MODEL_NAME
LLM_RESPONSE_MODEL_NAME = SpanAttributes.LLM_RESPONSE_MODEL_NAME
LLM_SYSTEM = SpanAttributes.LLM_SYSTEM
LLM_INVOCATION_PARAMETERS = SpanAttributes.LLM_INVOCATION_PARAMETERS
LLM_TOKEN_COUNT_TOTAL = SpanAttributes.LLM_TOKEN_COUNT_TOTAL
LLM_TOKEN_COUNT_PROMPT = SpanAttributes.LLM_TOKEN_COUNT_PROMPT
LLM_TOKEN_COUNT_COMPLETION = SpanAttributes.LLM_TOKEN_COUNT_COMPLETION
LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ = SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ
LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING = (
    SpanAttributes.LLM_TOKEN_COUNT_COMPLETION_DETAILS_REASONING
)
LLM_TOKEN_COUNT_PROMPT_DETAILS_AUDIO = SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_AUDIO
LLM_TOKEN_COUNT_COMPLETION_DETAILS_AUDIO = SpanAttributes.LLM_TOKEN_COUNT_COMPLETION_DETAILS_AUDIO
LLM_INPUT_MESSAGES = SpanAttributes.LLM_INPUT_MESSAGES
LLM_OUTPUT_MESSAGES = SpanAttributes.LLM_OUTPUT_MESSAGES
LLM_PROVIDER = SpanAttributes.LLM_PROVIDER
LLM_TOOLS = SpanAttributes.LLM_TOOLS
INPUT_VALUE = SpanAttributes.INPUT_VALUE
INPUT_MIME_TYPE = SpanAttributes.INPUT_MIME_TYPE
OUTPUT_VALUE = SpanAttributes.OUTPUT_VALUE
OUTPUT_MIME_TYPE = SpanAttributes.OUTPUT_MIME_TYPE
PROMPT_TEMPLATE_VARIABLES = SpanAttributes.LLM_PROMPT_TEMPLATE_VARIABLES

# tool attributes
TOOL_JSON_SCHEMA = ToolAttributes.TOOL_JSON_SCHEMA

# tool call attributes
TOOL_CALL_ID = ToolCallAttributes.TOOL_CALL_ID
TOOL_CALL_FUNCTION_ARGUMENTS = ToolCallAttributes.TOOL_CALL_FUNCTION_ARGUMENTS_JSON
TOOL_CALL_FUNCTION_NAME = ToolCallAttributes.TOOL_CALL_FUNCTION_NAME

# mime type values
JSON = OpenInferenceMimeTypeValues.JSON.value
