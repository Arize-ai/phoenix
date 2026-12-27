"""Trace OpenAI calls that go through the Portkey AI Gateway."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "portkey-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from openai import OpenAI
from portkey_ai import PORTKEY_GATEWAY_URL, createHeaders

client = OpenAI(
    api_key=os.environ["OPENAI_API_KEY"],
    base_url=PORTKEY_GATEWAY_URL,
    default_headers=createHeaders(
        provider="openai",
        api_key=os.environ["PORTKEY_API_KEY"],
    ),
)

response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "What is artificial intelligence?"}],
)

print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
