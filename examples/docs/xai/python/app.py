"""Trace an xAI Grok chat completion through the OpenAI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "xai-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from openai import OpenAI

client = OpenAI(
    base_url="https://api.x.ai/v1",
    api_key=os.environ["XAI_API_KEY"],
)

response = client.chat.completions.create(
    model="grok-4.6",
    messages=[
        {
            "role": "user",
            "content": "What can traces reveal about a failed AI agent run?",
        },
    ],
)

print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
