"""Load the Claude Code tracing plugin into a Claude Agent SDK session.

The plugin, not this process, sends the spans to Phoenix. It reads the Phoenix
connection from the settings file. Set CLAUDE_CODE_TRACING_PLUGIN_PATH to the
plugin directory and CLAUDE_CODE_SETTINGS_PATH to the settings file.
"""

# docs:start client
import asyncio
import os

from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient

PLUGIN_PATH = os.environ.get(
    "CLAUDE_CODE_TRACING_PLUGIN_PATH",
    "./coding-harness-tracing/claude-code-tracing",  # or your install path
)
SETTINGS_PATH = os.environ.get("CLAUDE_CODE_SETTINGS_PATH", "./settings.local.json")

options = ClaudeAgentOptions(
    plugins=[{"type": "local", "path": PLUGIN_PATH}],
    settings=SETTINGS_PATH,
)


async def main() -> None:
    async with ClaudeSDKClient(options=options) as client:
        await client.query("Your prompt here")
        async for message in client.receive_response():
            print(message)


asyncio.run(main())
# docs:end client
