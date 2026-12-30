"""Trace calls to Cerebras Inference through the OpenAI SDK and its OpenAI-compatible API."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "cerebras-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import openai

client = openai.OpenAI(
    base_url="https://api.cerebras.ai/v1",
    api_key=os.environ["CEREBRAS_API_KEY"],
)

response = client.chat.completions.create(
    model=os.environ["CEREBRAS_MODEL"],
    messages=[
        {
            "role": "user",
            "content": "Summarize why fast inference still needs observability.",
        },
    ],
)
print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
