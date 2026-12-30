"""Send the traces of a Prompt Flow flow to Phoenix."""

# docs:start connect
import os

from opentelemetry.sdk.environment_variables import (
    OTEL_EXPORTER_OTLP_HEADERS,
    OTEL_EXPORTER_OTLP_TRACES_ENDPOINT,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import set_tracer_provider
from promptflow.tracing._start_trace import setup_exporter_from_environ

# Prompt Flow exports to the URL as given, so add the OTLP traces path.
phoenix_endpoint = os.environ.get("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006")
os.environ[OTEL_EXPORTER_OTLP_TRACES_ENDPOINT] = phoenix_endpoint.rstrip("/") + "/v1/traces"
if api_key := os.environ.get("PHOENIX_API_KEY"):
    os.environ[OTEL_EXPORTER_OTLP_HEADERS] = f"authorization=Bearer {api_key}"

# Prompt Flow adds its exporter to this provider. The resource sets the Phoenix project.
tracer_provider = TracerProvider(
    resource=Resource(
        {"openinference.project.name": os.environ.get("PHOENIX_PROJECT_NAME", "prompt-flow-app")}
    )
)
set_tracer_provider(tracer_provider)
setup_exporter_from_environ()
# docs:end connect

# docs:start run
from openai import OpenAI
from promptflow.tracing import trace


@trace
def answer(question: str) -> str:
    # The client reads OPENAI_API_KEY from the environment.
    client = OpenAI()
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": question}],
    )
    return response.choices[0].message.content or ""


print(answer("Why is the ocean salty?"))
# docs:end run

tracer_provider.force_flush()
