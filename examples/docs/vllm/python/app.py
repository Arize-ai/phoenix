"""Trace a call to a vLLM OpenAI-compatible server through the OpenAI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "vllm-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("VLLM_BASE_URL", "http://localhost:8000/v1"),
    api_key=os.environ.get("VLLM_API_KEY", "EMPTY"),
)

response = client.chat.completions.create(
    model=os.environ["VLLM_MODEL"],  # the model name that vLLM serves
    messages=[
        {
            "role": "user",
            "content": "Name two signals that help debug inference latency.",
        }
    ],
)

print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
