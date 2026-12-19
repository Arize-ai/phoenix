"""Trace an AG2 1.x agent without message content, tool arguments or tool results."""

import asyncio
import os

from ag2 import Agent
from ag2.config import OpenAIConfig
from ag2.middleware.builtin import TelemetryMiddleware
from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "ag2-app"),
)

agent = Agent(
    "assistant",
    prompt="You are a helpful assistant.",
    config=OpenAIConfig(model="gpt-4o-mini"),
    middleware=[
        # docs:start redact
        TelemetryMiddleware(
            tracer_provider=tracer_provider,
            agent_name="assistant",
            capture_content=False,
        ),
        # docs:end redact
    ],
)


async def main() -> None:
    reply = await agent.ask("What is the capital of France?")
    print(reply.body)


asyncio.run(main())
tracer_provider.force_flush()
