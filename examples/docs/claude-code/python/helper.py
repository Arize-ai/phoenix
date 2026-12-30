"""Start a Claude Agent SDK session with the harness's pre-configured options.

The `tracing` package comes with the harness that the curl and local installers
set up in ~/.arize/harness. It is not on PyPI, so run this file where that
package is importable, for example: PYTHONPATH=~/.arize/harness python helper.py
"""

# pyright: reportMissingImports=false

# docs:start helper
import asyncio

from claude_agent_sdk import ClaudeSDKClient
from tracing.claude_code.agent_sdk import claude_options


async def main() -> None:
    async with ClaudeSDKClient(options=claude_options()) as client:
        await client.query("Your prompt here")
        async for message in client.receive_response():
            print(message)


asyncio.run(main())
# docs:end helper
