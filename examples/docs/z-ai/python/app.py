"""Trace a Z.ai GLM chat completion through the OpenAI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "z-ai-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("ZAI_BASE_URL", "https://api.z.ai/api/paas/v4/"),
    api_key=os.environ["ZAI_API_KEY"],
)

response = client.chat.completions.create(
    model="glm-5.3",
    messages=[
        {
            "role": "user",
            "content": "What production signal should an LLM observability tool capture?",
        },
    ],
)

print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
