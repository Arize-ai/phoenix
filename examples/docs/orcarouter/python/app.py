"""Trace an OrcaRouter chat completion through the OpenAI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "orcarouter-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import openai

client = openai.OpenAI(
    base_url="https://api.orcarouter.ai/v1",
    api_key=os.environ["ORCAROUTER_API_KEY"],
)

response = client.chat.completions.create(
    model="orcarouter/auto",
    messages=[{"role": "user", "content": "Write a haiku about observability."}],
)
print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
