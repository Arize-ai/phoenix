"""Trace a Microsoft Agent Framework agent."""

# docs:start run
# Importing instrumentation first ensures tracing is set up
# before `agent_framework` is imported.
from instrumentation import tracer_provider  # noqa: I001

import asyncio

from agent_framework.openai import OpenAIChatClient


async def main() -> None:
    # OpenAIChatClient reads OPENAI_API_KEY from the environment.
    agent = OpenAIChatClient(model="gpt-5.6-sol").as_agent(
        instructions="You are a concise factual assistant.",
    )
    response = await agent.run("Why is the ocean salty? Answer in two sentences.")
    print(response.text)


asyncio.run(main())
# docs:end run

tracer_provider.force_flush()
