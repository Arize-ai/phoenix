# pyright: reportPrivateUsage=false
from typing import Any

import pytest

from phoenix.client.experiments import create_evaluator
from phoenix.client.resources.experiments import _evaluators_by_name


def test_reused_decorator_names_each_evaluator_after_its_own_function() -> None:
    code_evaluator = create_evaluator(kind="CODE")

    @code_evaluator
    def is_short(output: str) -> bool:
        return len(output) < 5

    @code_evaluator
    def has_digit(output: str) -> bool:
        return any(character.isdigit() for character in output)

    evaluators = _evaluators_by_name([is_short, has_digit])

    assert list(evaluators) == ["is_short", "has_digit"]
    assert evaluators["is_short"].evaluate(output="hello 1") == {"score": 0.0, "label": "False"}
    assert evaluators["has_digit"].evaluate(output="hello 1") == {"score": 1.0, "label": "True"}


@pytest.mark.anyio
async def test_reused_decorator_names_async_evaluators_after_their_own_functions() -> None:
    code_evaluator = create_evaluator(kind="CODE")

    @code_evaluator
    async def first(output: Any) -> bool:
        return True

    @code_evaluator
    async def second(output: Any) -> bool:
        return False

    assert (first.name, second.name) == ("first", "second")
    assert await second.async_evaluate(output="x") == {"score": 0.0, "label": "False"}


def test_explicit_name_is_kept() -> None:
    @create_evaluator(kind="CODE", name="custom-name")
    def evaluator(output: Any) -> bool:
        return True

    assert evaluator.name == "custom-name"
