import os
from typing import cast

from openinference.instrumentation.openllmetry import OpenInferenceSpanProcessor
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from phoenix.otel import PROJECT_NAME, HTTPSpanExporter, SimpleSpanProcessor
from traceloop.sdk import Traceloop

project_name = os.environ.get("PHOENIX_PROJECT_NAME", "openllmetry")

# HTTPSpanExporter reads PHOENIX_COLLECTOR_ENDPOINT and PHOENIX_API_KEY.
Traceloop.init(
    app_name=project_name,
    disable_batch=True,
    processor=[OpenInferenceSpanProcessor(), SimpleSpanProcessor(HTTPSpanExporter())],
    resource_attributes={PROJECT_NAME: project_name},
)
# Traceloop.init() installs an SDK TracerProvider as the global provider.
tracer_provider = cast(TracerProvider, trace.get_tracer_provider())
