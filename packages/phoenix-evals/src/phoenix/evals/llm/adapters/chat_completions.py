"""Shared response extraction and diagnostics for OpenAI-compatible chat completions."""

import json
from typing import Any, Dict, cast


def _extract_choice_message(response: Any, provider: str, *, action: str) -> tuple[Any, str | None]:
    """Validate response choices/message and raise on model safety refusals."""
    choices = getattr(response, "choices", None)
    if not choices:
        raise ValueError(f"{provider} returned no choices")

    choice = choices[0]
    message = getattr(choice, "message", None)
    if message is None:
        raise ValueError(f"{provider} returned no message")

    refusal = getattr(message, "refusal", None)
    if isinstance(refusal, str) and refusal:
        raise ValueError(f"{provider} refused {action}: {refusal}")

    raw_finish_reason = getattr(choice, "finish_reason", None)
    finish_reason = raw_finish_reason if isinstance(raw_finish_reason, str) else None
    return message, finish_reason


def _raise_if_incomplete_object(finish_reason: str | None, provider: str) -> None:
    if finish_reason == "length":
        raise ValueError(
            f"{provider} stopped at max_tokens (finish_reason='length') before the object was "
            "complete. Raise max_tokens."
        )
    if finish_reason == "content_filter":
        raise ValueError(f"{provider} blocked the output (finish_reason='content_filter').")


def extract_text_content(response: Any, provider: str, *, empty_message: str) -> str:
    """Extract generated text from a chat-completion response with refusal/cutoff diagnostics."""
    message, finish_reason = _extract_choice_message(response, provider, action="the request")
    content = getattr(message, "content", None)
    if content is None or content == "":
        if finish_reason == "content_filter":
            raise ValueError(f"{provider} blocked the output (finish_reason='content_filter').")
        if finish_reason == "length":
            raise ValueError(
                f"{provider} stopped at max_tokens (finish_reason='length') before writing any "
                "text. Raise max_tokens."
            )
        if content is None:
            raise ValueError(empty_message)
    return cast(str, content)


def extract_structured_output(
    response: Any, provider: str, *, empty_message: str
) -> Dict[str, Any]:
    """Extract and parse structured JSON output from a chat-completion response."""
    message, finish_reason = _extract_choice_message(
        response, provider, action="to generate the object"
    )
    _raise_if_incomplete_object(finish_reason, provider)
    content = getattr(message, "content", None)
    if content is None:
        raise ValueError(empty_message)
    return cast(Dict[str, Any], json.loads(content))


def extract_tool_call_arguments(response: Any, provider: str) -> Dict[str, Any]:
    """Extract and parse tool-call arguments from a chat-completion response."""
    message, finish_reason = _extract_choice_message(
        response, provider, action="to generate the object"
    )
    _raise_if_incomplete_object(finish_reason, provider)
    tool_calls = getattr(message, "tool_calls", None)
    if not tool_calls:
        raise ValueError("No tool calls in response")

    tool_call = tool_calls[0]
    arguments = tool_call.function.arguments
    if isinstance(arguments, str):
        return cast(Dict[str, Any], json.loads(arguments))
    return cast(Dict[str, Any], arguments)
