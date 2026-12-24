"""Trace a chat completion sent through the Gravitee LLM Proxy with the OpenAI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "gravitee-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import openai

# Point the OpenAI client at the Gravitee LLM Proxy context path.
client = openai.OpenAI(
    base_url=os.environ["GRAVITEE_BASE_URL"],
    # An API Key plan reads the subscription key from a custom header, so the
    # `api_key` argument is unused. The OpenAI client still requires a value.
    api_key="unused",
    default_headers={"X-Gravitee-Api-Key": os.environ["GRAVITEE_API_KEY"]},
)

response = client.chat.completions.create(
    # Model IDs are namespaced by context path, such as llmtest:gpt-5.4-mini.
    # List yours with `curl $GRAVITEE_BASE_URL/models`.
    model=os.environ["GRAVITEE_MODEL"],
    messages=[
        {
            "role": "user",
            "content": "Why is the ocean salty? Answer in two sentences.",
        },
    ],
)
print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
