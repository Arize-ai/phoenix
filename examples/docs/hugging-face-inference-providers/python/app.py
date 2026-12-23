"""Trace calls to the Hugging Face router through the OpenAI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "hugging-face-inference-providers-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import openai

client = openai.OpenAI(
    base_url="https://router.huggingface.co/v1",
    api_key=os.environ["HF_TOKEN"],
)

response = client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[
        {
            "role": "user",
            "content": "Give one reason to monitor model provider latency.",
        },
    ],
)
print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
