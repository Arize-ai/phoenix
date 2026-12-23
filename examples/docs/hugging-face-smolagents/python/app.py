"""Trace a smolagents agent."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "smolagents-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from smolagents import CodeAgent, OpenAIServerModel

model = OpenAIServerModel(model_id="gpt-4o-mini")
agent = CodeAgent(tools=[], model=model)
print(agent.run("Why is the ocean salty? Answer in two sentences."))
# docs:end run

tracer_provider.force_flush()
