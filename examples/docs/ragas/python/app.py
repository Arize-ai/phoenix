"""Evaluate an OpenAI Agents SDK agent with Ragas metrics in a Phoenix experiment."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "ragas-agent"),
    auto_instrument=True,
)
# docs:end connect

# docs:start tool
from agents import function_tool


@function_tool
def solve_equation(equation: str) -> str:
    """Use python to evaluate the math equation, instead of thinking about it yourself.

    Args:
       equation: string to pass into eval() in python
    """
    return str(eval(equation))


# docs:end tool

# docs:start agent
from agents import Agent

agent = Agent(
    name="Math Solver",
    instructions="You solve math problems by evaluating them with python and returning the result",
    tools=[solve_equation],
)
# docs:end agent

# docs:start convert
import json
from typing import Any, Union

from ragas.messages import AIMessage, HumanMessage, ToolCall, ToolMessage


def conversation_to_ragas_messages(
    messages: list[dict[str, Any]],
) -> list[Union[HumanMessage, AIMessage, ToolMessage]]:
    ragas_messages: list[Union[HumanMessage, AIMessage, ToolMessage]] = []
    for message in messages:
        item_type = message.get("type", "message")
        if item_type == "function_call":
            tool_call = ToolCall(name=message["name"], args=json.loads(message["arguments"]))
            ragas_messages.append(AIMessage(content="", tool_calls=[tool_call]))
        elif item_type == "function_call_output":
            ragas_messages.append(ToolMessage(content=str(message["output"])))
        elif message.get("role") == "user":
            ragas_messages.append(HumanMessage(content=str(message["content"])))
        elif message.get("role") == "assistant":
            text = "".join(part.get("text", "") for part in message["content"])
            ragas_messages.append(AIMessage(content=text))
    return ragas_messages


# docs:end convert


# docs:start task
import asyncio

from agents import Runner


async def solve_math_problem(input: Any) -> dict[str, Any]:
    if isinstance(input, dict):
        input = next(iter(input.values()))
    result = await Runner.run(agent, input)
    return {"final_output": result.final_output, "messages": result.to_input_list()}


# docs:end task

# docs:start evaluators
from openai import AsyncOpenAI
from ragas.llms import llm_factory
from ragas.metrics.collections import AgentGoalAccuracyWithReference, ToolCallAccuracy

tool_call_accuracy = ToolCallAccuracy()
goal_accuracy = AgentGoalAccuracyWithReference(llm=llm_factory("gpt-4o", client=AsyncOpenAI()))


async def tool_call_evaluator(input: dict[str, Any], output: dict[str, Any]) -> float:
    result = await tool_call_accuracy.ascore(
        user_input=conversation_to_ragas_messages(output["messages"]),
        reference_tool_calls=[
            ToolCall(name="solve_equation", args={"equation": input["question"]})
        ],
    )
    return float(result.value)


async def goal_evaluator(output: dict[str, Any], expected: dict[str, Any]) -> float:
    result = await goal_accuracy.ascore(
        user_input=conversation_to_ragas_messages(output["messages"]),
        reference=expected["final_output"],
    )
    return float(result.value)


# docs:end evaluators

# docs:start dataset
import pandas as pd
from phoenix.client import Client

conversations = [
    {"question": "(12 + 8) * 3", "final_output": "60"},
    {"question": "2 ** 10 - 24", "final_output": "1000"},
    {"question": "144 / (6 * 4)", "final_output": "6.0"},
]

dataset_df = pd.DataFrame(
    {
        "question": [conv["question"] for conv in conversations],
        "final_output": [conv["final_output"] for conv in conversations],
    }
)

dataset = Client().datasets.create_dataset(
    name="math-questions",
    dataframe=dataset_df,
    input_keys=["question"],
    output_keys=["final_output"],
)
# docs:end dataset

# docs:start experiment
from phoenix.client.experiments import async_run_experiment

experiment = asyncio.run(
    async_run_experiment(
        dataset=dataset,
        task=solve_math_problem,
        evaluators=[goal_evaluator, tool_call_evaluator],
    )
)
# docs:end experiment

tracer_provider.force_flush()
