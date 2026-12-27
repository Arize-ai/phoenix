"""Trace OpenAI SDK calls that go through Cloudflare AI Gateway's OpenAI-compatible endpoint."""

# docs:start connect
import os

from openinference.instrumentation.openai import OpenAIInstrumentor
from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "cloudflare-ai-gateway"),
)
OpenAIInstrumentor().instrument(tracer_provider=tracer_provider)
# docs:end connect

# docs:start run
from openai import OpenAI

client = OpenAI(
    base_url=(
        "https://gateway.ai.cloudflare.com/v1/"
        f"{os.environ['CLOUDFLARE_ACCOUNT_ID']}/"
        f"{os.environ['CLOUDFLARE_AI_GATEWAY_NAME']}/compat"
    ),
    api_key=os.environ["OPENAI_API_KEY"],
)

response = client.chat.completions.create(
    model="openai/gpt-5-mini",
    messages=[{"role": "user", "content": "Hello from Cloudflare AI Gateway"}],
)
print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
