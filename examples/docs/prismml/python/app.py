"""Trace a call to a local PrismML Bonsai model through the OpenAI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "prismml-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from openai import OpenAI

# Point the OpenAI client at PrismML's local OpenAI-compatible endpoint.
client = OpenAI(
    base_url=os.environ.get("PRISMML_BASE_URL", "http://localhost:8080/v1"),
    api_key="not-needed",
)

response = client.chat.completions.create(
    # The server accepts any model ID and serves the model it loaded.
    model="bonsai",
    messages=[
        {
            "role": "user",
            "content": "Why is the ocean salty? Answer in two sentences.",
        },
    ],
    # Bonsai models think before answering, which can use thousands of tokens.
    max_tokens=8192,
)

print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
