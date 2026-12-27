"""Trace an Agno agent."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "agno-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from agno.agent import Agent
from agno.models.openai import OpenAIChat

agent = Agent(
    model=OpenAIChat(id="gpt-4o-mini"),
    markdown=True,
)

response = agent.run("Say hello in one short sentence.")
print(response.content)
# docs:end run

tracer_provider.force_flush()
