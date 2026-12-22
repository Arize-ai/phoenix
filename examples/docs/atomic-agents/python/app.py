"""Trace two Atomic Agents and a tool under one parent span."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "atomic-agents-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import ast
import operator
from collections.abc import Callable

import instructor
import openai
from atomic_agents import (
    AgentConfig,
    AtomicAgent,
    BaseIOSchema,
    BaseTool,
    BaseToolConfig,
    BasicChatInputSchema,
    BasicChatOutputSchema,
)
from pydantic import Field

tracer = tracer_provider.get_tracer(__name__)
client = instructor.from_openai(openai.OpenAI())


class CalculationPlanSchema(BaseIOSchema):
    """An arithmetic expression that answers the user's question."""

    expression: str = Field(
        ..., description="A Python arithmetic expression, for example '12 * 7 + 3'."
    )


class CalculatorInputSchema(BaseIOSchema):
    """Expression to evaluate."""

    expression: str = Field(...)


class CalculatorOutputSchema(BaseIOSchema):
    """Result of the evaluation."""

    result: str = Field(...)


BINARY_OPERATORS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
UNARY_OPERATORS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def evaluate_arithmetic(node: ast.expr) -> float:
    """Evaluate numbers and + - * / only, so that model output never runs as code."""
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        if isinstance(node.value, bool):
            raise ValueError(f"Unsupported expression: {ast.unparse(node)}")
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in BINARY_OPERATORS:
        return BINARY_OPERATORS[type(node.op)](
            evaluate_arithmetic(node.left), evaluate_arithmetic(node.right)
        )
    if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY_OPERATORS:
        return UNARY_OPERATORS[type(node.op)](evaluate_arithmetic(node.operand))
    raise ValueError(f"Unsupported expression: {ast.unparse(node)}")


class CalculatorTool(BaseTool[CalculatorInputSchema, CalculatorOutputSchema]):
    def run(self, params: CalculatorInputSchema) -> CalculatorOutputSchema:
        expression = ast.parse(params.expression, mode="eval").body
        return CalculatorOutputSchema(result=str(evaluate_arithmetic(expression)))


class CalculationResultSchema(BaseIOSchema):
    """The question together with the evaluated expression."""

    question: str = Field(...)
    expression: str = Field(...)
    result: str = Field(...)


planner = AtomicAgent[BasicChatInputSchema, CalculationPlanSchema](
    AgentConfig(
        client=client,
        model="gpt-5.6-terra",
        name="planner",
        model_api_parameters={"reasoning_effort": "none"},
    )
)
answerer = AtomicAgent[CalculationResultSchema, BasicChatOutputSchema](
    AgentConfig(
        client=client,
        model="gpt-5.6-terra",
        name="answerer",
        model_api_parameters={"reasoning_effort": "none"},
    )
)
calculator = CalculatorTool(BaseToolConfig(title="calculator"))

question = "If 3 friends split a 47 euro bill and add a 15 percent tip, how much does each pay?"

with tracer.start_as_current_span("answer_question", openinference_span_kind="chain") as turn:
    turn.set_input(question)
    plan = planner.run(BasicChatInputSchema(chat_message=question))
    calculation = calculator.run(CalculatorInputSchema(expression=plan.expression))
    answer = answerer.run(
        CalculationResultSchema(
            question=question, expression=plan.expression, result=calculation.result
        )
    )
    turn.set_output(answer.chat_message)

print(answer.chat_message)
# docs:end run

tracer_provider.force_flush()
