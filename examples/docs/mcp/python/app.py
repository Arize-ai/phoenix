"""Trace an MCP client and server under one trace."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "mcp-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import asyncio
from pathlib import Path

from agents import Agent, Runner
from agents.mcp import MCPServer, MCPServerStdio

# Start a span for the agent run, so its model calls and the server's spans
# share one trace.
tracer = tracer_provider.get_tracer(__name__)


async def run(mcp_server: MCPServer) -> None:
    agent = Agent(
        name="Assistant",
        instructions="Use the tools to answer the users question.",
        mcp_servers=[mcp_server],
    )
    question = "Analyze the stock ticker AAPL briefly."
    with tracer.start_as_current_span("Assistant", openinference_span_kind="agent") as span:
        span.set_input(question)
        result = await Runner.run(starting_agent=agent, input=question)
        span.set_output(result.final_output)
    print(result.final_output)


async def main() -> None:
    async with MCPServerStdio(
        name="Financial Analysis Server",
        params={
            "command": "fastmcp",
            "args": ["run", str(Path(__file__).with_name("server.py"))],
            # The server process inherits only a few environment variables by default,
            # so pass the whole environment on to it: the OpenAI key and the Phoenix settings.
            "env": dict(os.environ),
        },
        client_session_timeout_seconds=30,
    ) as server:
        await run(server)


if __name__ == "__main__":
    asyncio.run(main())
# docs:end run

tracer_provider.force_flush()
