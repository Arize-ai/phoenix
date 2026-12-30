import os

from livekit.agents.telemetry import set_tracer_provider
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.util.types import AttributeValue
from phoenix.otel import BatchSpanProcessor, register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "livekit-agents"),
)

# When you pass metadata, LiveKit adds its own span processor to the provider,
# which would replace register()'s default exporter. Add the Phoenix exporter
# explicitly so it stays in place.
tracer_provider.add_span_processor(BatchSpanProcessor())


def configure_livekit_tracing(
    metadata: dict[str, AttributeValue] | None = None,
) -> TracerProvider:
    set_tracer_provider(tracer_provider, metadata=metadata)
    return tracer_provider
