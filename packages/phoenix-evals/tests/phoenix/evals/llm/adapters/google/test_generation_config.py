# type: ignore
"""Tests that a caller-supplied ``config`` reaches ``GoogleGenAIAdapter`` object generation."""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

genai = pytest.importorskip("google.genai")

from phoenix.evals.llm._adapters.google.adapter import GoogleGenAIAdapter  # noqa: E402
from phoenix.evals.llm.types import ObjectGenerationMethod  # noqa: E402

SIMPLE_SCHEMA = {
    "type": "object",
    "properties": {"label": {"type": "string", "enum": ["yes", "no"]}},
    "required": ["label"],
}


def _structured_response() -> object:
    return MagicMock(text=json.dumps({"label": "yes"}))


def _tool_response() -> object:
    return genai.types.GenerateContentResponse(
        candidates=[
            genai.types.Candidate(
                content=genai.types.Content(
                    role="model",
                    parts=[
                        genai.types.Part(
                            function_call=genai.types.FunctionCall(
                                name="extract_structured_data", args={"label": "yes"}
                            )
                        )
                    ],
                )
            )
        ]
    )


def _make_adapter(*responses: object, is_async: bool = False) -> GoogleGenAIAdapter:
    # The adapter treats a client with an ``aio`` attribute as sync, and one without it as async.
    client = MagicMock(spec=["models", "chats", "model"] + ([] if is_async else ["aio"]))
    client.__module__ = "google.genai"
    client.model = "gemini-1.5-pro"
    client.models = MagicMock()
    mock_class = AsyncMock if is_async else MagicMock
    client.models.generate_content = mock_class(side_effect=list(responses))
    return GoogleGenAIAdapter(client=client, model="gemini-1.5-pro")


def _sent_config(adapter: GoogleGenAIAdapter, call: int = -1) -> object:
    return adapter.client.models.generate_content.call_args_list[call].kwargs["config"]


async def _generate(adapter, method, prompt="prompt", **kwargs):
    if adapter._is_async:
        return await adapter.async_generate_object(prompt, SIMPLE_SCHEMA, method, **kwargs)
    return adapter.generate_object(prompt, SIMPLE_SCHEMA, method, **kwargs)


def _as_config(config_type: str, values: dict) -> object:
    return genai.types.GenerateContentConfig(**values) if config_type == "object" else values


# Values a caller might set that collide with what each generation method needs.
CALLER_CONFIG = {
    "temperature": 0.2,
    "response_mime_type": "text/plain",
    "response_schema": {"type": "string"},
    "response_json_schema": {"type": "string"},
    "tools": [{"function_declarations": [{"name": "caller_tool"}]}],
    "tool_config": {"function_calling_config": {"mode": "NONE"}},
}


def _assert_structured_config(sent) -> None:
    assert sent.temperature == 0.2
    assert sent.response_mime_type == "application/json"
    assert sent.response_schema == SIMPLE_SCHEMA
    assert sent.response_json_schema is None
    assert sent.tools is None
    assert sent.tool_config is None


def _assert_tool_calling_config(sent) -> None:
    assert sent.temperature == 0.2
    assert [d.name for d in sent.tools[0].function_declarations] == ["extract_structured_data"]
    assert sent.tool_config.function_calling_config.mode == "ANY"
    assert sent.response_mime_type is None
    assert sent.response_schema is None
    assert sent.response_json_schema is None


@pytest.mark.parametrize("is_async", [False, True], ids=["sync", "async"])
@pytest.mark.parametrize("config_type", ["dict", "object"])
async def test_structured_output_merges_a_caller_config(config_type: str, is_async: bool) -> None:
    adapter = _make_adapter(_structured_response(), is_async=is_async)
    config = _as_config(config_type, CALLER_CONFIG)

    result = await _generate(adapter, ObjectGenerationMethod.STRUCTURED_OUTPUT, config=config)

    assert result == {"label": "yes"}
    _assert_structured_config(_sent_config(adapter))


@pytest.mark.parametrize("is_async", [False, True], ids=["sync", "async"])
@pytest.mark.parametrize("config_type", ["dict", "object"])
async def test_tool_calling_merges_a_caller_config(config_type: str, is_async: bool) -> None:
    adapter = _make_adapter(_tool_response(), is_async=is_async)
    config = _as_config(config_type, CALLER_CONFIG)

    result = await _generate(adapter, ObjectGenerationMethod.TOOL_CALLING, config=config)

    assert result == {"label": "yes"}
    _assert_tool_calling_config(_sent_config(adapter))


@pytest.mark.parametrize("is_async", [False, True], ids=["sync", "async"])
async def test_auto_fallback_rebuilds_the_config_for_tool_calling(is_async: bool) -> None:
    adapter = _make_adapter(
        genai.errors.APIError(code=400, response_json={"error": {"message": "no structured output"}}),
        _tool_response(),
        is_async=is_async,
    )
    config = dict(CALLER_CONFIG)

    result = await _generate(adapter, ObjectGenerationMethod.AUTO, config=config)

    assert result == {"label": "yes"}
    _assert_structured_config(_sent_config(adapter, 0))
    _assert_tool_calling_config(_sent_config(adapter, 1))
    assert config == CALLER_CONFIG


@pytest.mark.parametrize(
    "prompt,expected",
    [
        ("prompt", "Be terse."),
        (
            [{"role": "system", "content": "Be exact."}, {"role": "user", "content": "prompt"}],
            "Be exact.",
        ),
    ],
    ids=["caller-only", "prompt-wins"],
)
async def test_system_instruction_precedence(prompt, expected: str) -> None:
    adapter = _make_adapter(_structured_response())

    await _generate(
        adapter,
        ObjectGenerationMethod.STRUCTURED_OUTPUT,
        prompt,
        config={"system_instruction": "Be terse."},
    )

    assert _sent_config(adapter).system_instruction == expected


async def test_structured_output_without_a_caller_config_is_unchanged() -> None:
    adapter = _make_adapter(_structured_response())

    await _generate(adapter, ObjectGenerationMethod.STRUCTURED_OUTPUT)

    sent = _sent_config(adapter)
    assert sent.response_mime_type == "application/json"
    assert sent.temperature is None
