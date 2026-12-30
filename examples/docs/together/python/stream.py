"""Trace a streamed chat completion through the Together AI SDK."""

import os

from phoenix.otel import register
from together import Together

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "together-app"),
    auto_instrument=True,
)
client = Together()

# docs:start stream
stream = client.chat.completions.create(
    model="meta-llama/Llama-3.3-70B-Instruct-Turbo",
    messages=[{"role": "user", "content": "Write a haiku about observability."}],
    stream=True,
)
for chunk in stream:
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
# docs:end stream
print()

tracer_provider.force_flush()
