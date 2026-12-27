import os

from agent_framework.observability import enable_instrumentation
from openinference.instrumentation.agent_framework import (
    AgentFrameworkToOpenInferenceProcessor,
)
from phoenix.otel import HTTPSpanExporter, SimpleSpanProcessor, register

# Agent Framework reads the global tracer provider, so start with register()
# to make Phoenix's provider the process-wide default.
tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "microsoft-agent-framework-app"),
)

# This processor rewrites Agent Framework's native spans into OpenInference
# spans, so it must run before the exporter that sends spans to Phoenix.
# Adding a processor replaces Phoenix's default exporter, so add it back after.
tracer_provider.add_span_processor(AgentFrameworkToOpenInferenceProcessor())
tracer_provider.add_span_processor(SimpleSpanProcessor(HTTPSpanExporter()))

# enable_sensitive_data=True captures message content in spans. Required for
# full observability; only enable when you trust the trace destination.
enable_instrumentation(enable_sensitive_data=True)
