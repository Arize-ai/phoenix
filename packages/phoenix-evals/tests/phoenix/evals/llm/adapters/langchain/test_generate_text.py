"""``LangChainModelAdapter`` text generation, without a dependency on LangChain."""

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from phoenix.evals.llm._adapters.langchain.adapter import LangChainModelAdapter

# The blocks langchain-anthropic returns when a reply contains thinking.
_ANTHROPIC_THINKING = {"type": "thinking", "thinking": "2 + 2 is 4", "signature": "sig"}
# The blocks langchain-openai returns from the Responses API.
_OPENAI_REASONING = {"type": "reasoning", "id": "rs_1", "summary": []}
_OPENAI_TEXT = {"type": "text", "text": "4", "annotations": [], "id": "msg_1"}
_OPENAI_REFUSAL = {"type": "refusal", "refusal": "I can't help with that.", "id": "msg_1"}


async def _generate_text(response: Any, is_async: bool) -> str:
    client = MagicMock(invoke=MagicMock(return_value=response))
    client.ainvoke = AsyncMock(return_value=response)
    adapter = LangChainModelAdapter(client=client, model="model")
    if is_async:
        return await adapter.async_generate_text("2 + 2?")
    return adapter.generate_text("2 + 2?")


@pytest.mark.parametrize("is_async", [False, True], ids=["sync", "async"])
class TestGenerateText:
    @pytest.mark.parametrize(
        "content, expected",
        [
            pytest.param("4", "4", id="string"),
            pytest.param("", "", id="empty-string"),
            pytest.param([_OPENAI_REASONING, _OPENAI_TEXT], "4", id="openai-responses-api"),
            pytest.param(
                [_ANTHROPIC_THINKING, {"type": "text", "text": "4"}], "4", id="anthropic-thinking"
            ),
            pytest.param(
                [{"type": "text", "text": "The answer "}, "is ", {"type": "text", "text": "4"}],
                "The answer is 4",
                id="several-blocks",
            ),
        ],
    )
    async def test_returns_the_text_of_the_message(
        self, content: Any, expected: str, is_async: bool
    ) -> None:
        assert await _generate_text(SimpleNamespace(content=content), is_async) == expected

    @pytest.mark.parametrize(
        "content",
        [[], [_ANTHROPIC_THINKING], [_OPENAI_REFUSAL]],
        ids=["empty", "thinking-only", "refusal"],
    )
    async def test_raises_when_the_blocks_hold_no_text(self, content: Any, is_async: bool) -> None:
        with pytest.raises(ValueError, match="no text"):
            await _generate_text(SimpleNamespace(content=content), is_async)

    async def test_returns_a_plain_string_response(self, is_async: bool) -> None:
        assert await _generate_text("4", is_async) == "4"
