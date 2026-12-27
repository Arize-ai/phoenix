"""Trace a Claude Agent SDK query without recording its inputs and outputs."""

# docs:start privacy
import os

from openinference.instrumentation import TraceConfig
from openinference.instrumentation.claude_agent_sdk import ClaudeAgentSDKInstrumentor
from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "claude-agent-sdk"),
)

ClaudeAgentSDKInstrumentor().instrument(
    tracer_provider=tracer_provider,
    config=TraceConfig(hide_inputs=True, hide_outputs=True),
)
# docs:end privacy

import asyncio

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query


async def main() -> None:
    async for message in query(
        prompt="What files are in the current directory?",
        options=ClaudeAgentOptions(allowed_tools=["Glob"]),
    ):
        if isinstance(message, ResultMessage):
            print(message.result)


asyncio.run(main())

tracer_provider.force_flush()
