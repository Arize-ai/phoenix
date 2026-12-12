from typing import Any

from phoenix.client.helpers.sdk.anthropic.messages import (
    create_prompt_version_from_anthropic,
    to_chat_messages_and_kwargs,
)


def test_create_prompt_version_from_anthropic_preserves_server_and_custom_tools() -> None:
    weather_tool: dict[str, Any] = {
        "name": "get_weather",
        "description": "Get weather for a city",
        "input_schema": {"type": "object", "properties": {"city": {"type": "string"}}},
    }
    custom_tool: dict[str, Any] = {
        "type": "custom",
        "name": "get_time",
        "description": "Get current time",
        "input_schema": {"type": "object", "properties": {"tz": {"type": "string"}}},
        "strict": True,
    }
    web_search_tool: dict[str, Any] = {
        "type": "web_search_20250305",
        "name": "web_search",
        "max_uses": 3,
    }
    obj: dict[str, Any] = {
        "model": "claude-sonnet-4-5",
        "max_tokens": 64,
        "messages": [{"role": "user", "content": "hi"}],
        "tools": [weather_tool, custom_tool, web_search_tool],
        "tool_choice": {"type": "any"},
    }

    prompt_version = create_prompt_version_from_anthropic(obj)  # type: ignore[arg-type]

    assert "tools" in prompt_version
    prompt_tools = prompt_version["tools"]["tools"]
    assert [t["type"] for t in prompt_tools] == ["function", "function", "raw"]
    assert prompt_tools[0] == {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get weather for a city",
            "parameters": {"type": "object", "properties": {"city": {"type": "string"}}},
        },
    }
    assert prompt_tools[1] == {
        "type": "function",
        "function": {
            "name": "get_time",
            "description": "Get current time",
            "parameters": {"type": "object", "properties": {"tz": {"type": "string"}}},
            "strict": True,
        },
    }
    assert prompt_tools[2] == {
        "type": "raw",
        "raw": web_search_tool,
    }

    _, kwargs = to_chat_messages_and_kwargs(prompt_version)
    assert "tools" in kwargs
    assert kwargs["tools"] == [
        weather_tool,
        {
            "name": "get_time",
            "description": "Get current time",
            "input_schema": {"type": "object", "properties": {"tz": {"type": "string"}}},
            "strict": True,
        },
        web_search_tool,
    ]
    assert kwargs.get("tool_choice") == {"type": "any"}


def test_create_prompt_version_from_anthropic_preserves_server_tool_only_and_tool_choice() -> None:
    web_search_tool: dict[str, Any] = {
        "type": "web_search_20250305",
        "name": "web_search",
        "max_uses": 3,
    }
    obj: dict[str, Any] = {
        "model": "claude-sonnet-4-5",
        "max_tokens": 64,
        "messages": [{"role": "user", "content": "search the web"}],
        "tools": [web_search_tool],
        "tool_choice": {"type": "auto"},
    }

    prompt_version = create_prompt_version_from_anthropic(obj)  # type: ignore[arg-type]

    assert "tools" in prompt_version
    assert prompt_version["tools"]["tools"] == [{"type": "raw", "raw": web_search_tool}]
    assert prompt_version["tools"].get("tool_choice") == {"type": "zero_or_more"}

    _, kwargs = to_chat_messages_and_kwargs(prompt_version)
    assert kwargs.get("tools") == [web_search_tool]
    assert kwargs.get("tool_choice") == {"type": "auto"}


def test_create_prompt_version_from_anthropic_omits_empty_tools() -> None:
    obj: dict[str, Any] = {
        "model": "claude-sonnet-4-5",
        "max_tokens": 64,
        "messages": [{"role": "user", "content": "hi"}],
        "tools": [],
        "tool_choice": {"type": "auto"},
    }

    prompt_version = create_prompt_version_from_anthropic(obj)  # type: ignore[arg-type]

    assert "tools" not in prompt_version
    _, kwargs = to_chat_messages_and_kwargs(prompt_version)
    assert "tools" not in kwargs
    assert "tool_choice" not in kwargs
