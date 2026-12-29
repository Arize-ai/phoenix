"""Send a synthetic trace to a fork preview."""

import os
import time
import urllib.request
from uuid import uuid4

from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
from opentelemetry.proto.common.v1.common_pb2 import AnyValue, KeyValue
from opentelemetry.proto.trace.v1.trace_pb2 import ResourceSpans, ScopeSpans, Span, Status


def main() -> None:
    end_time = time.time_ns()
    span = Span(
        trace_id=uuid4().bytes,
        span_id=uuid4().bytes[:8],
        name="Example LLM call",
        start_time_unix_nano=end_time - 10_000_000,
        end_time_unix_nano=end_time,
        attributes=[
            KeyValue(key="openinference.span.kind", value=AnyValue(string_value="LLM")),
        ],
        status=Status(code=Status.STATUS_CODE_OK),
    )
    payload = ExportTraceServiceRequest(
        resource_spans=[ResourceSpans(scope_spans=[ScopeSpans(spans=[span])])]
    )
    request = urllib.request.Request(
        f"{os.environ['PHOENIX_BASE_URL']}/v1/traces",
        data=payload.SerializeToString(),
        headers={"Content-Type": "application/x-protobuf"},
    )
    with urllib.request.urlopen(request, timeout=10):
        pass


if __name__ == "__main__":
    main()
