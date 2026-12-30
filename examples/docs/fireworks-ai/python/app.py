"""Trace a Fireworks AI chat completion through the OpenAI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "fireworks-ai-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import openai

client = openai.OpenAI(
    base_url="https://api.fireworks.ai/inference/v1",
    api_key=os.environ["FIREWORKS_API_KEY"],
)

response = client.chat.completions.create(
    model=os.environ["FIREWORKS_MODEL"],
    messages=[
        {
            "role": "user",
            "content": "Name two signals an LLM trace should capture.",
        },
    ],
)
print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
