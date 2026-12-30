import json
from typing import Any

import pytest
from openinference.semconv.trace import (
    DocumentAttributes,
    MessageAttributes,
    MessageContentAttributes,
    OpenInferenceMimeTypeValues,
    OpenInferenceSpanKindValues,
    SpanAttributes,
    ToolAttributes,
    ToolCallAttributes,
)

from phoenix.db.models import Span
from phoenix.server.api.helpers.dataset_helpers import (
    _get_message,
    _merge_assistant_output_items,
    get_dataset_example_input,
    get_dataset_example_output,
    get_experiment_example_output,
)
from phoenix.trace.attributes import unflatten

# DocumentAttributes
DOCUMENT_CONTENT = DocumentAttributes.DOCUMENT_CONTENT
DOCUMENT_ID = DocumentAttributes.DOCUMENT_ID
DOCUMENT_SCORE = DocumentAttributes.DOCUMENT_SCORE

# MessageAttributes
MESSAGE_CONTENT = MessageAttributes.MESSAGE_CONTENT
MESSAGE_CONTENTS = MessageAttributes.MESSAGE_CONTENTS
MESSAGE_FUNCTION_CALL_ARGUMENTS_JSON = MessageAttributes.MESSAGE_FUNCTION_CALL_ARGUMENTS_JSON
MESSAGE_FUNCTION_CALL_NAME = MessageAttributes.MESSAGE_FUNCTION_CALL_NAME
MESSAGE_NAME = MessageAttributes.MESSAGE_NAME
MESSAGE_ROLE = MessageAttributes.MESSAGE_ROLE
MESSAGE_TOOL_CALL_ID = MessageAttributes.MESSAGE_TOOL_CALL_ID
MESSAGE_TOOL_CALLS = MessageAttributes.MESSAGE_TOOL_CALLS

# MessageContentAttributes (OpenAI Responses API output format)
MESSAGE_CONTENT_TEXT = MessageContentAttributes.MESSAGE_CONTENT_TEXT
MESSAGE_CONTENT_TYPE = MessageContentAttributes.MESSAGE_CONTENT_TYPE

# OpenInferenceMimeTypeValues
JSON = OpenInferenceMimeTypeValues.JSON.value
TEXT = OpenInferenceMimeTypeValues.TEXT.value

# OpenInferenceSpanKindValues
CHAIN = OpenInferenceSpanKindValues.CHAIN.value
LLM = OpenInferenceSpanKindValues.LLM.value
RETRIEVER = OpenInferenceSpanKindValues.RETRIEVER.value

# SpanAttributes
INPUT_MIME_TYPE = SpanAttributes.INPUT_MIME_TYPE
INPUT_VALUE = SpanAttributes.INPUT_VALUE
LLM_INPUT_MESSAGES = SpanAttributes.LLM_INPUT_MESSAGES
LLM_OUTPUT_MESSAGES = SpanAttributes.LLM_OUTPUT_MESSAGES
LLM_PROMPT_TEMPLATE_VARIABLES = SpanAttributes.LLM_PROMPT_TEMPLATE_VARIABLES
OPENINFERENCE_SPAN_KIND = SpanAttributes.OPENINFERENCE_SPAN_KIND
OUTPUT_MIME_TYPE = SpanAttributes.OUTPUT_MIME_TYPE
OUTPUT_VALUE = SpanAttributes.OUTPUT_VALUE
RETRIEVAL_DOCUMENTS = SpanAttributes.RETRIEVAL_DOCUMENTS

# ToolCallAttributes
TOOL_CALL_FUNCTION_ARGUMENTS_JSON = ToolCallAttributes.TOOL_CALL_FUNCTION_ARGUMENTS_JSON
TOOL_CALL_FUNCTION_NAME = ToolCallAttributes.TOOL_CALL_FUNCTION_NAME
TOOL_CALL_ID = ToolCallAttributes.TOOL_CALL_ID


@pytest.mark.parametrize(
    "span, expected_input_value",
    [
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (OPENINFERENCE_SPAN_KIND, LLM),
                        (INPUT_VALUE, "plain-text-input"),
                        (INPUT_MIME_TYPE, TEXT),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (
                            LLM_PROMPT_TEMPLATE_VARIABLES,
                            json.dumps({"variable_name": "variable-value"}),
                        ),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "123"),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_NAME}", "xyz"),
                        (f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_CONTENT}", "user-message"),
                        (f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_ROLE}", "user"),
                        (f"{LLM_INPUT_MESSAGES}.2.{MESSAGE_ROLE}", "assistant"),
                        (f"{LLM_INPUT_MESSAGES}.2.{MESSAGE_FUNCTION_CALL_NAME}", "add"),
                        (
                            f"{LLM_INPUT_MESSAGES}.2.{MESSAGE_FUNCTION_CALL_ARGUMENTS_JSON}",
                            json.dumps({"a": 363, "b": 42}),
                        ),
                        (f"{LLM_INPUT_MESSAGES}.3.{MESSAGE_CONTENT}", "user-message"),
                        (f"{LLM_INPUT_MESSAGES}.3.{MESSAGE_ROLE}", "user"),
                        (f"{LLM_INPUT_MESSAGES}.4.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{LLM_INPUT_MESSAGES}.4.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_NAME}",
                            "multiply",
                        ),
                        (
                            f"{LLM_INPUT_MESSAGES}.4.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                            json.dumps({"a": 121, "b": 3}),
                        ),
                        (
                            f"{LLM_INPUT_MESSAGES}.4.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_FUNCTION_NAME}",
                            "add",
                        ),
                        (
                            f"{LLM_INPUT_MESSAGES}.4.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                            json.dumps({"a": 363, "b": 42}),
                        ),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "assistant-message"),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                    )
                ),
            ),
            {
                "messages": [
                    {"content": "123", "role": "assistant", "name": "xyz"},
                    {"content": "user-message", "role": "user"},
                    {
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "type": "function",
                                "function": {
                                    "name": "add",
                                    "arguments": json.dumps({"a": 363, "b": 42}),
                                },
                            },
                        ],
                    },
                    {"content": "user-message", "role": "user"},
                    {
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "type": "function",
                                "function": {
                                    "name": "multiply",
                                    "arguments": json.dumps({"a": 121, "b": 3}),
                                },
                            },
                            {
                                "type": "function",
                                "function": {
                                    "name": "add",
                                    "arguments": json.dumps({"a": 363, "b": 42}),
                                },
                            },
                        ],
                    },
                ],
                "variable_name": "variable-value",
            },
            id="llm-span-with-input-messages-and-prompt-template-variables",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}", "user"),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "Weather in SF and NYC?"),
                        (f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_ID}",
                            "call_sf",
                        ),
                        (
                            f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_NAME}",
                            "get_weather",
                        ),
                        (
                            f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                            json.dumps({"city": "SF"}),
                        ),
                        (
                            f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_ID}",
                            "call_nyc",
                        ),
                        (
                            f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_FUNCTION_NAME}",
                            "get_weather",
                        ),
                        (
                            f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                            json.dumps({"city": "NYC"}),
                        ),
                        (f"{LLM_INPUT_MESSAGES}.2.{MESSAGE_ROLE}", "tool"),
                        (f"{LLM_INPUT_MESSAGES}.2.{MESSAGE_TOOL_CALL_ID}", "call_sf"),
                        (f"{LLM_INPUT_MESSAGES}.2.{MESSAGE_CONTENT}", "65F"),
                        (f"{LLM_INPUT_MESSAGES}.3.{MESSAGE_ROLE}", "tool"),
                        (f"{LLM_INPUT_MESSAGES}.3.{MESSAGE_TOOL_CALL_ID}", "call_nyc"),
                        (f"{LLM_INPUT_MESSAGES}.3.{MESSAGE_CONTENT}", "58F"),
                    )
                ),
            ),
            {
                "messages": [
                    {"role": "user", "content": "Weather in SF and NYC?"},
                    {
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "id": "call_sf",
                                "type": "function",
                                "function": {
                                    "name": "get_weather",
                                    "arguments": json.dumps({"city": "SF"}),
                                },
                            },
                            {
                                "id": "call_nyc",
                                "type": "function",
                                "function": {
                                    "name": "get_weather",
                                    "arguments": json.dumps({"city": "NYC"}),
                                },
                            },
                        ],
                    },
                    {"role": "tool", "tool_call_id": "call_sf", "content": "65F"},
                    {"role": "tool", "tool_call_id": "call_nyc", "content": "58F"},
                ],
            },
            id="llm-span-with-linked-tool-calls-and-tool-responses",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, "plain-text-input"),
                        (INPUT_MIME_TYPE, TEXT),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "user-message"),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}", "user"),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "assistant-message"),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                    )
                ),
            ),
            {
                "messages": [{"content": "user-message", "role": "user"}],
            },
            id="llm-span-with-input-messages-and-no-prompt-template-variables",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, "plain-text-input"),
                        (INPUT_MIME_TYPE, TEXT),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "assistant-message"),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                    )
                ),
            ),
            {"input": "plain-text-input"},
            id="llm-span-with-no-input-messages-and-plain-text-input",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, "plain-text-input"),
                        (INPUT_MIME_TYPE, TEXT),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (
                            LLM_PROMPT_TEMPLATE_VARIABLES,
                            json.dumps({"variable_name": "variable-value"}),
                        ),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "assistant-message"),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                    )
                ),
            ),
            {
                "input": "plain-text-input",
                "variable_name": "variable-value",
            },
            id="llm-span-with-no-input-messages-and-plain-text-input-with-prompt-template-variables",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, json.dumps({"llm-span-input": "llm-input"})),
                        (INPUT_MIME_TYPE, JSON),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "assistant-message"),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                    )
                ),
            ),
            {"llm-span-input": "llm-input"},
            id="llm-span-with-no-input-messages-and-json-input",
        ),
        pytest.param(
            Span(
                span_kind="CHAIN",
                attributes=unflatten(
                    (
                        (INPUT_VALUE, "plain-text-input"),
                        (INPUT_MIME_TYPE, TEXT),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "assistant-message"),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                    )
                ),
            ),
            {"input": "plain-text-input"},
            id="chain-span-with-plain-text-input",
        ),
        pytest.param(
            Span(
                span_kind="CHAIN",
                attributes=unflatten(
                    (
                        (INPUT_VALUE, json.dumps({"chain_input": "chain-input"})),
                        (INPUT_MIME_TYPE, JSON),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "assistant-message"),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                    )
                ),
            ),
            {"chain_input": "chain-input"},
            id="chain-span-with-json-input",
        ),
    ],
)
def test_get_dataset_example_input(span: Span, expected_input_value: dict[str, Any]) -> None:
    input_value = get_dataset_example_input(span)
    assert expected_input_value == input_value


@pytest.mark.parametrize(
    "message, expected",
    [
        pytest.param(
            unflatten([(MESSAGE_ROLE, "user")]),
            {"role": "user"},
            id="role_only",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "assistant"),
                    (MESSAGE_CONTENT, "hi"),
                    (MESSAGE_NAME, "bot"),
                ]
            ),
            {"role": "assistant", "content": "hi", "name": "bot"},
            id="content_and_name",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "assistant"),
                    (MESSAGE_FUNCTION_CALL_NAME, "add"),
                    (MESSAGE_FUNCTION_CALL_ARGUMENTS_JSON, json.dumps({"a": 1, "b": 2})),
                ]
            ),
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "type": "function",
                        "function": {"name": "add", "arguments": json.dumps({"a": 1, "b": 2})},
                    },
                ],
            },
            id="function_call_json_string_preserved",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "assistant"),
                    (MESSAGE_FUNCTION_CALL_NAME, "add"),
                    (MESSAGE_FUNCTION_CALL_ARGUMENTS_JSON, "not valid json"),
                ]
            ),
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "type": "function",
                        "function": {"name": "add", "arguments": "not valid json"},
                    },
                ],
            },
            id="function_call_invalid_json_left_as_string",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "assistant"),
                    (MESSAGE_FUNCTION_CALL_NAME, "ping"),
                ]
            ),
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "type": "function",
                        "function": {"name": "ping", "arguments": "{}"},
                    },
                ],
            },
            id="function_call_missing_arguments_defaults_to_empty_object_json",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "assistant"),
                    (
                        MESSAGE_TOOL_CALLS,
                        [
                            unflatten(
                                [
                                    (TOOL_CALL_FUNCTION_NAME, "multiply"),
                                    (
                                        TOOL_CALL_FUNCTION_ARGUMENTS_JSON,
                                        json.dumps({"x": 10}),
                                    ),
                                ]
                            ),
                        ],
                    ),
                ]
            ),
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "type": "function",
                        "function": {"name": "multiply", "arguments": json.dumps({"x": 10})},
                    },
                ],
            },
            id="tool_calls_json_string_preserved_without_fabricating_id",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "assistant"),
                    (
                        MESSAGE_TOOL_CALLS,
                        [
                            unflatten(
                                [
                                    (TOOL_CALL_ID, "call_1"),
                                    (TOOL_CALL_FUNCTION_NAME, "get_weather"),
                                    (
                                        TOOL_CALL_FUNCTION_ARGUMENTS_JSON,
                                        json.dumps({"city": "SF"}),
                                    ),
                                ]
                            ),
                            unflatten(
                                [
                                    (TOOL_CALL_ID, "call_2"),
                                    (TOOL_CALL_FUNCTION_NAME, "get_time"),
                                    (
                                        TOOL_CALL_FUNCTION_ARGUMENTS_JSON,
                                        json.dumps({"tz": "UTC"}),
                                    ),
                                ]
                            ),
                        ],
                    ),
                ]
            ),
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "get_weather",
                            "arguments": json.dumps({"city": "SF"}),
                        },
                    },
                    {
                        "id": "call_2",
                        "type": "function",
                        "function": {
                            "name": "get_time",
                            "arguments": json.dumps({"tz": "UTC"}),
                        },
                    },
                ],
            },
            id="tool_calls_with_distinct_ids",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "assistant"),
                    (
                        MESSAGE_TOOL_CALLS,
                        [
                            unflatten(
                                [
                                    (TOOL_CALL_ID, ""),
                                    (TOOL_CALL_FUNCTION_NAME, "ping"),
                                ]
                            ),
                        ],
                    ),
                ]
            ),
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "type": "function",
                        "function": {"name": "ping", "arguments": "{}"},
                    },
                ],
            },
            id="tool_calls_empty_id_omitted_and_missing_arguments_defaulted",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "assistant"),
                    (
                        MESSAGE_TOOL_CALLS,
                        [
                            unflatten(
                                [
                                    (TOOL_CALL_ID, "call_dict"),
                                    (TOOL_CALL_FUNCTION_NAME, "search"),
                                    (
                                        TOOL_CALL_FUNCTION_ARGUMENTS_JSON,
                                        {"query": "phoenix"},
                                    ),
                                ]
                            ),
                        ],
                    ),
                ]
            ),
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "call_dict",
                        "type": "function",
                        "function": {
                            "name": "search",
                            "arguments": json.dumps({"query": "phoenix"}),
                        },
                    },
                ],
            },
            id="tool_calls_dict_arguments_serialized_to_json_string",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "tool"),
                    (MESSAGE_TOOL_CALL_ID, "call_1"),
                    (MESSAGE_CONTENT, "72F and sunny"),
                ]
            ),
            {
                "role": "tool",
                "tool_call_id": "call_1",
                "content": "72F and sunny",
            },
            id="tool_message_preserves_tool_call_id",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "tool"),
                    (MESSAGE_CONTENT, "72F and sunny"),
                ]
            ),
            {
                "role": "tool",
                "content": "72F and sunny",
            },
            id="tool_message_without_tool_call_id_omits_it",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "assistant"),
                    (
                        MESSAGE_TOOL_CALLS,
                        [
                            unflatten(
                                [
                                    (TOOL_CALL_FUNCTION_NAME, "run"),
                                    (
                                        TOOL_CALL_FUNCTION_ARGUMENTS_JSON,
                                        "{broken",
                                    ),
                                ]
                            ),
                        ],
                    ),
                ]
            ),
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "type": "function",
                        "function": {"name": "run", "arguments": "{broken"},
                    },
                ],
            },
            id="tool_calls_invalid_json_left_as_string",
        ),
        pytest.param(
            unflatten(
                [
                    (MESSAGE_ROLE, "assistant"),
                    (f"{MESSAGE_CONTENTS}.0.{MESSAGE_CONTENT_TYPE}", "reasoning"),
                    (f"{MESSAGE_CONTENTS}.0.{MESSAGE_CONTENT_TEXT}", "Thinking it over."),
                    (f"{MESSAGE_CONTENTS}.1.{MESSAGE_CONTENT_TYPE}", "text"),
                    (f"{MESSAGE_CONTENTS}.1.{MESSAGE_CONTENT_TEXT}", "The answer."),
                ]
            ),
            {"role": "assistant", "content": "The answer."},
            id="reasoning_content_block_excluded",
        ),
        pytest.param(
            unflatten([(MESSAGE_ROLE, "user"), (MESSAGE_TOOL_CALLS, [])]),
            {"role": "user"},
            id="empty_tool_calls_omitted",
        ),
        pytest.param(
            unflatten([(MESSAGE_ROLE, "user"), (MESSAGE_TOOL_CALLS, None)]),
            {"role": "user"},
            id="none_tool_calls_omitted",
        ),
    ],
)
def test_get_message(message: dict[str, Any], expected: dict[str, Any]) -> None:
    assert _get_message(message) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        pytest.param(
            [],
            [],
            id="empty_input",
        ),
        pytest.param(
            [{"role": "assistant", "content": "hello"}],
            [{"role": "assistant", "content": "hello"}],
            id="single_assistant_passthrough",
        ),
        pytest.param(
            [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hey"}],
            [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hey"}],
            id="non_assistant_not_merged",
        ),
        pytest.param(
            [
                {"role": "assistant", "content": "I will call the tool."},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "call_weather",
                            "type": "function",
                            "function": {"name": "get_weather", "arguments": '{"loc": "SF"}'},
                        }
                    ],
                },
            ],
            [
                {
                    "role": "assistant",
                    "content": "I will call the tool.",
                    "tool_calls": [
                        {
                            "id": "call_weather",
                            "type": "function",
                            "function": {"name": "get_weather", "arguments": '{"loc": "SF"}'},
                        }
                    ],
                }
            ],
            id="content_and_tool_call_merged",
        ),
        pytest.param(
            [
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "c1",
                            "type": "function",
                            "function": {"name": "tool_a", "arguments": "{}"},
                        },
                    ],
                },
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "c2",
                            "type": "function",
                            "function": {"name": "tool_b", "arguments": "{}"},
                        },
                    ],
                },
            ],
            [
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "c1",
                            "type": "function",
                            "function": {"name": "tool_a", "arguments": "{}"},
                        },
                        {
                            "id": "c2",
                            "type": "function",
                            "function": {"name": "tool_b", "arguments": "{}"},
                        },
                    ],
                }
            ],
            id="multiple_tool_calls_merged",
        ),
        pytest.param(
            [
                {"role": "user", "content": "question"},
                {"role": "assistant", "content": "answer"},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "type": "function",
                            "function": {"name": "search", "arguments": '{"q": "x"}'},
                        }
                    ],
                },
                {"role": "tool", "tool_call_id": "call_1", "content": "result"},
                {"role": "assistant", "content": "done"},
            ],
            [
                {"role": "user", "content": "question"},
                {
                    "role": "assistant",
                    "content": "answer",
                    "tool_calls": [
                        {
                            "type": "function",
                            "function": {"name": "search", "arguments": '{"q": "x"}'},
                        }
                    ],
                },
                {"role": "tool", "tool_call_id": "call_1", "content": "result"},
                {"role": "assistant", "content": "done"},
            ],
            id="interleaved_roles_merge_only_within_runs",
        ),
        pytest.param(
            [
                {
                    "role": "assistant",
                    "tool_calls": [
                        {"type": "function", "function": {"name": "fn", "arguments": "{}"}}
                    ],
                },
            ],
            [
                {
                    "role": "assistant",
                    "tool_calls": [
                        {"type": "function", "function": {"name": "fn", "arguments": "{}"}}
                    ],
                },
            ],
            id="tool_calls_only_no_content",
        ),
        pytest.param(
            [{"role": "assistant"}, {"role": "assistant"}],
            [{"role": "assistant"}],
            id="consecutive_empty_assistants_merged",
        ),
        pytest.param(
            [
                {"role": "assistant"},
                {"role": "assistant", "content": "late content"},
            ],
            [{"role": "assistant", "content": "late content"}],
            id="content_from_later_item_adopted",
        ),
        pytest.param(
            [
                {"role": "assistant", "name": "planner", "content": "calling tool"},
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": "call_plan",
                            "type": "function",
                            "function": {"name": "plan", "arguments": '{"step": 1}'},
                        }
                    ],
                },
            ],
            [
                {
                    "role": "assistant",
                    "name": "planner",
                    "content": "calling tool",
                    "tool_calls": [
                        {
                            "id": "call_plan",
                            "type": "function",
                            "function": {"name": "plan", "arguments": '{"step": 1}'},
                        }
                    ],
                }
            ],
            id="assistant_name_and_tool_call_fields_preserved",
        ),
    ],
)
def test_merge_assistant_output_items(
    raw: list[dict[str, Any]], expected: list[dict[str, Any]]
) -> None:
    assert _merge_assistant_output_items(raw) == expected  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "span, expected_output_value",
    [
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, "plain-text-input"),
                        (INPUT_MIME_TYPE, TEXT),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (
                            LLM_PROMPT_TEMPLATE_VARIABLES,
                            json.dumps({"variable_name": "variable-value"}),
                        ),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "user-message"),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}", "user"),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "assistant-message"),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                    )
                ),
            ),
            {"messages": [{"content": "assistant-message", "role": "assistant"}]},
            id="llm-span-with-output-messages",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, "plain-text-input"),
                        (INPUT_MIME_TYPE, TEXT),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "user-message"),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}", "user"),
                        # OpenAI Responses API stores output under message.contents.*.message_content.text
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENTS}.0.{MESSAGE_CONTENT_TEXT}",
                            "Responses API output text",
                        ),
                    )
                ),
            ),
            {"messages": [{"content": "Responses API output text", "role": "assistant"}]},
            id="llm-span-with-output-messages-responses-api-format",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENTS}.0.{MESSAGE_CONTENT_TEXT}",
                            "First block",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENTS}.1.{MESSAGE_CONTENT_TEXT}",
                            "Second block",
                        ),
                    )
                ),
            ),
            {"messages": [{"content": "First block\n\nSecond block", "role": "assistant"}]},
            id="llm-span-with-output-messages-responses-api-format-multiple-parts",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, "plain-text-input"),
                        (INPUT_MIME_TYPE, TEXT),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "user-message"),
                        (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}", "user"),
                    )
                ),
            ),
            {"output": "plain-text-output"},
            id="llm-span-with-no-output-messages-but-with-plain-text-output",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, "plain-text-input"),
                        (INPUT_MIME_TYPE, TEXT),
                        (OUTPUT_VALUE, json.dumps({"llm-span-output": "value"})),
                        (OUTPUT_MIME_TYPE, JSON),
                    )
                ),
            ),
            {"llm-span-output": "value"},
            id="llm-span-with-no-output-messages-and-json-output",
        ),
        pytest.param(
            Span(
                span_kind=RETRIEVER,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, json.dumps({"retriever-input": "retriever-input"})),
                        (INPUT_MIME_TYPE, JSON),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (f"{RETRIEVAL_DOCUMENTS}.0.{DOCUMENT_ID}", "1"),
                        (f"{RETRIEVAL_DOCUMENTS}.0.{DOCUMENT_SCORE}", 0.5),
                        (f"{RETRIEVAL_DOCUMENTS}.0.{DOCUMENT_CONTENT}", "document-content"),
                    )
                ),
            ),
            {"documents": [{"id": "1", "score": 0.5, "content": "document-content"}]},
            id="retriever-span-with-retrieval-documents",
        ),
        pytest.param(
            Span(
                span_kind=RETRIEVER,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, json.dumps({"retriever-input": "retriever-input"})),
                        (INPUT_MIME_TYPE, JSON),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                    )
                ),
            ),
            {"output": "plain-text-output"},
            id="retriever-span-with-plain-text-output-and-no-retrieval-documents",
        ),
        pytest.param(
            Span(
                span_kind=RETRIEVER,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, json.dumps({"retriever-input": "retriever-input"})),
                        (INPUT_MIME_TYPE, JSON),
                        (OUTPUT_VALUE, json.dumps({"retriever_output": "retriever-output"})),
                        (OUTPUT_MIME_TYPE, JSON),
                    )
                ),
            ),
            {"retriever_output": "retriever-output"},
            id="retriever-span-with-json-output-and-no-retrieval-documents",
        ),
        pytest.param(
            Span(
                span_kind=CHAIN,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, json.dumps({"chain_input": "chain-input"})),
                        (INPUT_MIME_TYPE, JSON),
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                    )
                ),
            ),
            {"output": "plain-text-output"},
            id="chain-span-with-plain-text-output",
        ),
        pytest.param(
            Span(
                span_kind=CHAIN,
                attributes=unflatten(
                    (
                        (INPUT_VALUE, json.dumps({"chain_input": "chain-input"})),
                        (INPUT_MIME_TYPE, JSON),
                        (OUTPUT_VALUE, json.dumps({"chain_output": "chain-output"})),
                        (OUTPUT_MIME_TYPE, JSON),
                    )
                ),
            ),
            {"chain_output": "chain-output"},
            id="chain-span-with-json-output",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "No tools here."),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                    )
                ),
            ),
            {"messages": [{"content": "No tools here.", "role": "assistant"}]},
            id="llm-span-without-tools",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "Calling get_weather."),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_ID}",
                            "call_weather",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_NAME}",
                            "get_weather",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                            '{"location": "SF"}',
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_ID}",
                            "call_time",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_FUNCTION_NAME}",
                            "get_time",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                            "{}",
                        ),
                    )
                ),
            ),
            {
                "messages": [
                    {
                        "content": "Calling get_weather.",
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "id": "call_weather",
                                "type": "function",
                                "function": {
                                    "name": "get_weather",
                                    "arguments": '{"location": "SF"}',
                                },
                            },
                            {
                                "id": "call_time",
                                "type": "function",
                                "function": {
                                    "name": "get_time",
                                    "arguments": "{}",
                                },
                            },
                        ],
                    }
                ]
            },
            id="llm-span-with-output-messages-and-tool-calls-including-id",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        # Responses API: first item = message with content
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENTS}.0.{MESSAGE_CONTENT_TEXT}",
                            "I will call the tool.",
                        ),
                        # Second item = function_call (single tool at MESSAGE_TOOL_CALLS.0)
                        (f"{LLM_OUTPUT_MESSAGES}.1.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_ID}",
                            "call_fetch",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_NAME}",
                            "fetch_data",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                            '{"q": "x"}',
                        ),
                        # Third item = another function_call
                        (f"{LLM_OUTPUT_MESSAGES}.2.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.2.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_ID}",
                            "call_other",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.2.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_NAME}",
                            "other_tool",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.2.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                            "{}",
                        ),
                    )
                ),
            ),
            {
                "messages": [
                    {
                        "content": "I will call the tool.",
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "id": "call_fetch",
                                "type": "function",
                                "function": {
                                    "name": "fetch_data",
                                    "arguments": '{"q": "x"}',
                                },
                            },
                            {
                                "id": "call_other",
                                "type": "function",
                                "function": {
                                    "name": "other_tool",
                                    "arguments": "{}",
                                },
                            },
                        ],
                    }
                ]
            },
            id="llm-span-responses-api-merged-message-and-tool-calls",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        # Responses API: first item = reasoning with a summary
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENTS}.0.{MESSAGE_CONTENT_TYPE}",
                            "reasoning",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENTS}.0.{MESSAGE_CONTENT_TEXT}",
                            "The user wants the capital of France.",
                        ),
                        # Second item = message with the reply
                        (f"{LLM_OUTPUT_MESSAGES}.1.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.1.{MESSAGE_CONTENTS}.0.{MESSAGE_CONTENT_TYPE}",
                            "text",
                        ),
                        (
                            f"{LLM_OUTPUT_MESSAGES}.1.{MESSAGE_CONTENTS}.0.{MESSAGE_CONTENT_TEXT}",
                            "Paris.",
                        ),
                    )
                ),
            ),
            {"messages": [{"content": "Paris.", "role": "assistant"}]},
            id="llm-span-responses-api-reasoning-summary-not-used-as-content",
        ),
    ],
)
def test_get_dataset_example_output(span: Span, expected_output_value: dict[str, Any]) -> None:
    output_value = get_dataset_example_output(span)
    assert expected_output_value == output_value


@pytest.mark.parametrize(
    "span, expected_output_value",
    [
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "I can help with weather."),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{SpanAttributes.LLM_TOOLS}.0.{ToolAttributes.TOOL_JSON_SCHEMA}",
                            json.dumps(
                                {
                                    "type": "function",
                                    "function": {
                                        "name": "get_weather",
                                        "description": "Get current weather",
                                        "parameters": {
                                            "type": "object",
                                            "properties": {"location": {"type": "string"}},
                                            "required": ["location"],
                                        },
                                    },
                                }
                            ),
                        ),
                    )
                ),
            ),
            {
                "messages": [{"content": "I can help with weather.", "role": "assistant"}],
                "available_tools": [
                    {
                        "type": "function",
                        "function": {
                            "name": "get_weather",
                            "description": "Get current weather",
                            "parameters": {
                                "type": "object",
                                "properties": {"location": {"type": "string"}},
                                "required": ["location"],
                            },
                        },
                    }
                ],
            },
            id="llm-span-with-output-messages-and-single-tool",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "I have multiple tools."),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                        (
                            f"{SpanAttributes.LLM_TOOLS}.0.{ToolAttributes.TOOL_JSON_SCHEMA}",
                            json.dumps(
                                {
                                    "type": "function",
                                    "function": {
                                        "name": "get_weather",
                                        "parameters": {"type": "object"},
                                    },
                                }
                            ),
                        ),
                        (
                            f"{SpanAttributes.LLM_TOOLS}.1.{ToolAttributes.TOOL_JSON_SCHEMA}",
                            json.dumps(
                                {
                                    "type": "function",
                                    "function": {
                                        "name": "send_email",
                                        "parameters": {"type": "object"},
                                    },
                                }
                            ),
                        ),
                    )
                ),
            ),
            {
                "messages": [{"content": "I have multiple tools.", "role": "assistant"}],
                "available_tools": [
                    {
                        "type": "function",
                        "function": {"name": "get_weather", "parameters": {"type": "object"}},
                    },
                    {
                        "type": "function",
                        "function": {"name": "send_email", "parameters": {"type": "object"}},
                    },
                ],
            },
            id="llm-span-with-output-messages-and-multiple-tools",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "No tools here."),
                        (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                    )
                ),
            ),
            {
                "messages": [{"content": "No tools here.", "role": "assistant"}],
                "available_tools": [],
            },
            id="llm-span-without-tools",
        ),
        pytest.param(
            Span(
                span_kind=LLM,
                attributes=unflatten(
                    (
                        (OUTPUT_VALUE, "plain-text-output"),
                        (OUTPUT_MIME_TYPE, TEXT),
                        (
                            f"{SpanAttributes.LLM_TOOLS}.0.{ToolAttributes.TOOL_JSON_SCHEMA}",
                            json.dumps(
                                {
                                    "type": "function",
                                    "function": {
                                        "name": "calculator",
                                        "parameters": {"type": "object"},
                                    },
                                }
                            ),
                        ),
                    )
                ),
            ),
            {
                "output": "plain-text-output",
                "available_tools": [
                    {
                        "type": "function",
                        "function": {"name": "calculator", "parameters": {"type": "object"}},
                    }
                ],
            },
            id="llm-span-with-plain-text-output-and-tools",
        ),
    ],
)
def test_get_experiment_example_output(span: Span, expected_output_value: dict[str, Any]) -> None:
    output_value = get_experiment_example_output(span)
    assert expected_output_value == output_value


def test_llm_span_messages_preserve_chat_completions_tool_call_linking() -> None:
    first_args = {"city": "San Francisco", "units": "celsius"}
    second_args = {"city": "Tokyo", "units": "celsius"}
    span = Span(
        span_kind=LLM,
        attributes=unflatten(
            (
                (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_ROLE}", "user"),
                (f"{LLM_INPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "Compare weather in SF and Tokyo."),
                (f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_ROLE}", "assistant"),
                (f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_ID}", "call_sf"),
                (
                    f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_NAME}",
                    "get_weather",
                ),
                (
                    f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.0.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                    json.dumps(first_args),
                ),
                (f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_ID}", "call_tokyo"),
                (
                    f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_FUNCTION_NAME}",
                    "get_weather",
                ),
                (
                    f"{LLM_INPUT_MESSAGES}.1.{MESSAGE_TOOL_CALLS}.1.{TOOL_CALL_FUNCTION_ARGUMENTS_JSON}",
                    json.dumps(second_args),
                ),
                (f"{LLM_INPUT_MESSAGES}.2.{MESSAGE_ROLE}", "tool"),
                (f"{LLM_INPUT_MESSAGES}.2.{MESSAGE_TOOL_CALL_ID}", "call_sf"),
                (f"{LLM_INPUT_MESSAGES}.2.{MESSAGE_CONTENT}", '{"temp": 18}'),
                (f"{LLM_INPUT_MESSAGES}.3.{MESSAGE_ROLE}", "tool"),
                (f"{LLM_INPUT_MESSAGES}.3.{MESSAGE_TOOL_CALL_ID}", "call_tokyo"),
                (f"{LLM_INPUT_MESSAGES}.3.{MESSAGE_CONTENT}", '{"temp": 24}'),
                (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_ROLE}", "assistant"),
                (f"{LLM_OUTPUT_MESSAGES}.0.{MESSAGE_CONTENT}", "Tokyo is warmer than SF."),
            )
        ),
    )

    input_messages = get_dataset_example_input(span)["messages"]
    assistant_tool_calls = input_messages[1]["tool_calls"]
    assert len(assistant_tool_calls) == 2
    assert [call["id"] for call in assistant_tool_calls] == ["call_sf", "call_tokyo"]
    assert all(call["type"] == "function" for call in assistant_tool_calls)
    assert all(isinstance(call["function"]["arguments"], str) for call in assistant_tool_calls)
    assert json.loads(assistant_tool_calls[0]["function"]["arguments"]) == first_args
    assert json.loads(assistant_tool_calls[1]["function"]["arguments"]) == second_args

    tool_messages = input_messages[2:]
    assert [message["tool_call_id"] for message in tool_messages] == [
        call["id"] for call in assistant_tool_calls
    ]

    output_messages = get_dataset_example_output(span)["messages"]
    assert output_messages == [{"role": "assistant", "content": "Tokyo is warmer than SF."}]
