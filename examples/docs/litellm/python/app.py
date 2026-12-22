"""Trace a LiteLLM completion."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "litellm-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import litellm

completion_response = litellm.completion(
    model="openai/gpt-5.6-terra",
    messages=[{"content": "What's the capital of China?", "role": "user"}],
)
print(completion_response)
# docs:end run

tracer_provider.force_flush()
