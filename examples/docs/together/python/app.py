"""Trace a chat completion through the Together AI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "together-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from together import Together

client = Together()
response = client.chat.completions.create(
    model="meta-llama/Llama-3.3-70B-Instruct-Turbo",
    messages=[{"role": "user", "content": "Why is the sky blue?"}],
)
message = response.choices[0].message
if message is not None:
    print(message.content)
# docs:end run

tracer_provider.force_flush()
