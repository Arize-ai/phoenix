"""Trace a PopNow chat completion through the OpenAI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "popnow-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import openai

client = openai.OpenAI(
    base_url="https://api.popnow.ai/v1",
    api_key=os.environ["POPNOW_API_KEY"],
)

response = client.chat.completions.create(
    model="google/gemini-3.8-flash/chat",
    messages=[{"role": "user", "content": "Write a haiku about observability."}],
)
print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
