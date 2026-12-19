"""Trace calls to Baseten through the OpenAI SDK and its OpenAI-compatible API."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "baseten-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import openai

client = openai.OpenAI(
    base_url="https://inference.baseten.co/v1",
    api_key=os.environ["BASETEN_API_KEY"],
)

response = client.chat.completions.create(
    model=os.environ["BASETEN_MODEL"],
    messages=[
        {
            "role": "user",
            "content": "Explain one benefit of tracing LLM calls in production.",
        },
    ],
)
print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
