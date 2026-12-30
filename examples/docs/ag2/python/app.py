"""Trace an AG2 1.x agent through its built-in TelemetryMiddleware."""

# docs:start connect
import os

from phoenix.otel import register

# register() returns an OpenTelemetry TracerProvider that exports to Phoenix.
tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "ag2-app"),
)
# docs:end connect

# docs:start run
import asyncio

from ag2 import Agent
from ag2.config import OpenAIConfig
from ag2.middleware.builtin import TelemetryMiddleware

agent = Agent(
    "assistant",
    prompt="You are a helpful assistant.",
    config=OpenAIConfig(model="gpt-4o-mini"),
    middleware=[
        TelemetryMiddleware(tracer_provider=tracer_provider, agent_name="assistant"),
    ],
)


async def main() -> None:
    reply = await agent.ask("What is the capital of France?")
    print(reply.body)


asyncio.run(main())
# docs:end run

tracer_provider.force_flush()
