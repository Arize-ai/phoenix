"""Trace a chat completion with tools through the Together AI SDK."""

import os

from phoenix.otel import register
from together import Together

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "together-app"),
    auto_instrument=True,
)
client = Together()

# docs:start tools
from together.types import ToolsParam

tools: list[ToolsParam] = [
    {
        "type": "function",
        "function": {
            "name": "get_current_weather",
            "description": "Get the current weather in a given city",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "The city, e.g. Paris"},
                },
                "required": ["city"],
            },
        },
    }
]

response = client.chat.completions.create(
    model="meta-llama/Llama-3.3-70B-Instruct-Turbo",
    messages=[{"role": "user", "content": "What is the weather in Paris right now?"}],
    tools=tools,
)
message = response.choices[0].message
if message is not None and message.tool_calls:
    for tool_call in message.tool_calls:
        print(f"tool call: {tool_call.function.name}({tool_call.function.arguments})")
elif message is not None:
    print(message.content)
# docs:end tools

tracer_provider.force_flush()
