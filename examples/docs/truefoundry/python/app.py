"""Trace a call to the TrueFoundry AI Gateway through the OpenAI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "truefoundry-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from openai import OpenAI

# Point the OpenAI client at the TrueFoundry AI Gateway endpoint.
client = OpenAI(
    base_url=os.environ.get("TRUEFOUNDRY_BASE_URL", "https://gateway.truefoundry.ai"),
    api_key=os.environ["TRUEFOUNDRY_API_KEY"],
)

response = client.chat.completions.create(
    # Models use a `provider-account/model-name` format. The prefix is the
    # provider account configured in your TrueFoundry workspace.
    model="openai/gpt-4.1-mini",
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
