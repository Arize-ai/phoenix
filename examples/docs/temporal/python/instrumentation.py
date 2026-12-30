import os

from openinference.instrumentation.openai import OpenAIInstrumentor
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from phoenix.otel import PROJECT_NAME, BatchSpanProcessor, HTTPSpanExporter
from temporalio.contrib.opentelemetry import create_tracer_provider

tracer_provider = create_tracer_provider(
    resource=Resource.create(
        {
            PROJECT_NAME: os.environ.get("PHOENIX_PROJECT_NAME", "temporal"),
            "service.name": "temporal-worker",
        }
    )
)

# HTTPSpanExporter reads PHOENIX_COLLECTOR_ENDPOINT and PHOENIX_API_KEY.
tracer_provider.add_span_processor(BatchSpanProcessor(HTTPSpanExporter()))

trace.set_tracer_provider(tracer_provider)
OpenAIInstrumentor().instrument(tracer_provider=tracer_provider)
