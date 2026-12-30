"""Export a Graphite app's spans with Graphite's own tracing setup."""

# docs:start setup-tracing
from grafi.common.instrumentations.tracing import TracingOptions, setup_tracing
from grafi.runtime import ExecutionServices, GrafiRuntime

# Reads OTEL_COLLECTOR_ENDPOINT and OTEL_COLLECTOR_PORT (default localhost:4317).
tracer = setup_tracing(tracing_options=TracingOptions.OTLP)
runtime = GrafiRuntime(ExecutionServices(tracer=tracer))
# docs:end setup-tracing

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider

tracer_provider = trace.get_tracer_provider()
if isinstance(tracer_provider, TracerProvider):
    tracer_provider.force_flush()
