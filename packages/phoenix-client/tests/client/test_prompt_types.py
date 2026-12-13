import pytest

from phoenix.client.__generated__ import v1
from phoenix.client.types.prompts import OpenAIPrompt, PromptVersion


@pytest.mark.parametrize("has_id", [False, True])
def test_from_dict_preserves_prompt_version_data(has_id: bool) -> None:
    data: v1.PromptVersionData | v1.PromptVersion = {
        "model_provider": "OPENAI",
        "model_name": "gpt-4o",
        "template_type": "CHAT",
        "template_format": "MUSTACHE",
        "template": {"type": "chat", "messages": [{"role": "user", "content": "Hi {{name}}"}]},
        "invocation_parameters": {"type": "openai", "openai": {"temperature": 0.2}},
        "metadata": {"team": "support"},
        "description": "Greeting",
        "tools": {
            "type": "tools",
            "tools": [{"type": "function", "function": {"name": "get_weather"}}],
            "tool_choice": {"type": "zero_or_more"},
        },
    }
    if has_id:
        data = v1.PromptVersion(**data, id="version-1", created_at="2026-11-24T00:00:00+00:00")

    prompt = PromptVersion.from_dict(data)

    assert prompt.id == ("version-1" if has_id else None)
    assert prompt.metadata == {"team": "support"}
    formatted = prompt.format(variables={"name": "Ada"})
    assert formatted["model"] == "gpt-4o"
    assert formatted["messages"] == [{"role": "user", "content": "Hi Ada"}]
    assert formatted["temperature"] == 0.2
    assert formatted["tools"] == [{"type": "function", "function": {"name": "get_weather"}}]


def test_minimax_prompt_uses_openai_format() -> None:
    prompt = PromptVersion(
        [{"role": "user", "content": "Hello"}],
        model_name="MiniMax-M3",
        model_provider="MINIMAX",
    )

    assert isinstance(prompt.format(), OpenAIPrompt)


def test_from_openai_carries_version_metadata() -> None:
    metadata = {"agent": "support", "dependencies": ["retriever"]}

    prompt = PromptVersion.from_openai(
        {"model": "gpt-4o", "messages": [{"role": "user", "content": "Hello"}]},
        metadata=metadata,
    )

    assert prompt.metadata == metadata


def test_from_anthropic_carries_version_metadata() -> None:
    metadata = {"agent": "support"}

    prompt = PromptVersion.from_anthropic(
        {
            "model": "claude-opus-4-5",
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": "Hello"}],
        },
        metadata=metadata,
    )

    assert prompt.metadata == metadata


def test_from_google_genai_carries_version_metadata() -> None:
    from google.genai import types as genai_types

    metadata = {"agent": "support"}

    prompt = PromptVersion.from_google_genai(
        "gemini-2.5-pro",
        [genai_types.Content(role="user", parts=[genai_types.Part(text="Hello")])],
        metadata=metadata,
    )

    assert prompt.metadata == metadata


def test_omitted_version_metadata_defaults_to_empty() -> None:
    prompt = PromptVersion.from_openai(
        {"model": "gpt-4o", "messages": [{"role": "user", "content": "Hello"}]},
    )

    assert prompt.metadata == {}


@pytest.mark.parametrize("parallel_tool_calls", [False, True])
def test_openai_prompt_preserves_parallel_tool_call_setting(parallel_tool_calls: bool) -> None:
    prompt = PromptVersion.from_openai(
        {
            "model": "gpt-6-luna",
            "messages": [{"role": "user", "content": "Classify this input."}],
            "tools": [
                {
                    "type": "function",
                    "function": {"name": "classify", "parameters": {"type": "object"}},
                }
            ],
            "parallel_tool_calls": parallel_tool_calls,
        }
    )
    assert prompt.format()["parallel_tool_calls"] is parallel_tool_calls


def test_custom_provider_id_round_trips_through_dumps_and_loads() -> None:
    prompt = PromptVersion(
        [{"role": "user", "content": "Hello"}],
        model_name="my-model",
        model_provider="OPENAI",
        custom_provider_id="R2VuZXJhdGl2ZU1vZGVsQ3VzdG9tUHJvdmlkZXI6MQ==",
    )

    dumped = prompt._dumps()  # pyright: ignore[reportPrivateUsage]
    assert dumped.get("custom_provider_id") == "R2VuZXJhdGl2ZU1vZGVsQ3VzdG9tUHJvdmlkZXI6MQ=="

    loaded = PromptVersion._loads(dumped)  # pyright: ignore[reportPrivateUsage]
    assert loaded.custom_provider_id == "R2VuZXJhdGl2ZU1vZGVsQ3VzdG9tUHJvdmlkZXI6MQ=="


def test_custom_provider_id_is_omitted_when_unset() -> None:
    prompt = PromptVersion(
        [{"role": "user", "content": "Hello"}],
        model_name="gpt-4o",
    )

    assert prompt.custom_provider_id is None
    assert "custom_provider_id" not in prompt._dumps()  # pyright: ignore[reportPrivateUsage]


def test_mustache_prompt_format_renders_nested_dotted_variables_and_literal_braces() -> None:
    prompt = PromptVersion(
        [
            {"role": "system", "content": "Context: {{ input.context }}"},
            {
                "role": "user",
                "content": "Query: {{ input.query }} | Raw: {{ note }}",
            },
        ],
        model_name="gpt-4o",
        template_format="MUSTACHE",
    )
    variables = {
        "input": {"context": "docs", "query": "hello"},
        "note": "literal {{ input.query }}",
    }

    openai_formatted = prompt.format(variables=variables, sdk="openai")
    assert openai_formatted["messages"] == [
        {"role": "system", "content": "Context: docs"},
        {"role": "user", "content": "Query: hello | Raw: literal {{ input.query }}"},
    ]

    anthropic_formatted = prompt.format(variables=variables, sdk="anthropic")
    assert anthropic_formatted["system"] == "Context: docs"
    assert anthropic_formatted["messages"] == [
        {"role": "user", "content": "Query: hello | Raw: literal {{ input.query }}"}
    ]
