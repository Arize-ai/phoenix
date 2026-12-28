from typing import Any

import pytest

from phoenix.client.helpers.sdk.google_genai.generate_content import to_chat_messages_and_kwargs


def _config(provider: str, parameters: dict[str, Any]) -> dict[str, Any]:
    prompt_version: Any = {
        "model_provider": "GOOGLE",
        "model_name": "gemini-2.5-flash",
        "template": {"type": "chat", "messages": [{"role": "user", "content": "hi"}]},
        "template_type": "CHAT",
        "template_format": "NONE",
        "invocation_parameters": {"type": provider, provider: parameters},
    }
    _, kwargs = to_chat_messages_and_kwargs(prompt_version)
    return kwargs["config"].model_dump(exclude_none=True)


@pytest.mark.parametrize(
    "provider",
    [
        "openai",
        "azure_openai",
        "deepseek",
        "xai",
        "ollama",
        "cerebras",
        "fireworks",
        "groq",
        "moonshot",
        "perplexity",
        "together",
        "zai",
        "meta",
    ],
)
@pytest.mark.parametrize("max_tokens_name", ["max_tokens", "max_completion_tokens"])
def test_keeps_openai_style_parameters(provider: str, max_tokens_name: str) -> None:
    parameters = {
        "temperature": 0.0,
        "top_p": 0.9,
        "frequency_penalty": 0.1,
        "presence_penalty": 0.2,
        max_tokens_name: 50,
        "stop": ["END"],
        "seed": 7,
    }

    assert _config(provider, parameters) == {
        "temperature": 0.0,
        "top_p": 0.9,
        "frequency_penalty": 0.1,
        "presence_penalty": 0.2,
        "max_output_tokens": 50,
        "stop_sequences": ["END"],
    }


@pytest.mark.parametrize("provider", ["anthropic", "aws"])
def test_keeps_anthropic_style_parameters(provider: str) -> None:
    parameters = {"max_tokens": 50, "temperature": 0.2, "top_p": 0.9, "stop_sequences": ["END"]}

    assert _config(provider, parameters) == {
        "max_output_tokens": 50,
        "temperature": 0.2,
        "top_p": 0.9,
        "stop_sequences": ["END"],
    }


def test_google_parameters_are_unchanged() -> None:
    parameters = {"max_output_tokens": 50, "top_k": 40, "stop_sequences": ["END"]}

    assert _config("google", parameters) == parameters
