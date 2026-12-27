"""Trace a call to Claude through the Anthropic SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "anthropic-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import anthropic

client = anthropic.Anthropic(open_telemetry=False)

message = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=1000,
    messages=[{"role": "user", "content": "Why is the ocean salty?"}],
)
print(message.content)
# docs:end run

tracer_provider.force_flush()
