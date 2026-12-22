"""Trace an agent run through the OpenAI Agents SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "openai-agents-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from agents import Agent, Runner

agent = Agent(name="Assistant", instructions="You are a helpful assistant")
result = Runner.run_sync(agent, "Write a haiku about recursion in programming.")
print(result.final_output)
# docs:end run

tracer_provider.force_flush()
