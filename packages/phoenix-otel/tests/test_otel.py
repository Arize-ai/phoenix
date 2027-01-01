import os
from pathlib import Path
from typing import Any, Generator, Literal, Optional, Type, Union
from unittest.mock import MagicMock, Mock, patch
from urllib.parse import urlparse

import pytest
from opentelemetry import trace as trace_api
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import BatchSpanProcessor as _BatchSpanProcessor
from opentelemetry.sdk.trace.export import SimpleSpanProcessor as _SimpleSpanProcessor
from opentelemetry.sdk.trace.export import SpanExporter

from phoenix.otel.otel import (
    PROJECT_NAME,
    BatchSpanProcessor,
    GRPCSpanExporter,
    HTTPSpanExporter,
    OTLPTransportProtocol,
    SimpleSpanProcessor,
    TracerProvider,
    _construct_http_endpoint,
    _construct_phoenix_cloud_endpoint,
    _exporter_headers,
    register,
)
from phoenix.otel.settings import clear_env_file_cache


def _get_exporter_from_processor(span_processor: Any) -> Optional[SpanExporter]:
    """
    Helper function to get the exporter from a span processor.
    Handles both old and new OpenTelemetry versions.
    OpenTelemetry v1.34.0+ moved exporter from span_exporter to _batch_processor._exporter
    """
    return getattr(getattr(span_processor, "_batch_processor", None), "_exporter", None) or getattr(
        span_processor, "span_exporter", None
    )


def _get_batch_attr(span_processor: _BatchSpanProcessor, attr_name: str) -> Any:
    """Read a batch configuration attribute across OpenTelemetry SDK versions."""
    target = getattr(span_processor, "_batch_processor", span_processor)
    return getattr(target, f"_{attr_name}", getattr(target, attr_name, None))


def _normalized_exporter_headers(exporter: Optional[SpanExporter]) -> dict[str, str]:
    assert exporter is not None
    return {
        header_name.lower(): header_value
        for header_name, header_value in _exporter_headers(exporter).items()
    }


@pytest.fixture(autouse=True)
def reset_tracer_provider() -> Generator[None, None, None]:
    """Reset OpenTelemetry tracer provider for test isolation."""
    with patch.dict("os.environ", {}, clear=True):
        with patch("phoenix.otel.otel.get_env_grpc_port", return_value=4317):
            yield


class TestRegister:
    def test_register_basic(self) -> None:
        tracer_provider = register(verbose=False, set_global_tracer_provider=False)

        assert isinstance(tracer_provider, TracerProvider)
        assert tracer_provider._default_processor

        processors = tracer_provider._active_span_processor._span_processors
        assert len(processors) == 1
        assert isinstance(processors[0], _SimpleSpanProcessor)

        exporter = _get_exporter_from_processor(processors[0])
        assert isinstance(exporter, GRPCSpanExporter)

    def test_register_with_project_name(self) -> None:
        project_name = "test-project"
        tracer_provider = register(
            project_name=project_name, verbose=False, set_global_tracer_provider=False
        )

        assert tracer_provider.resource.attributes.get(PROJECT_NAME) == project_name

    def test_register_with_batch_processor(self) -> None:
        tracer_provider = register(batch=True, verbose=False, set_global_tracer_provider=False)

        processors = tracer_provider._active_span_processor._span_processors
        assert len(processors) == 1
        assert isinstance(processors[0], _BatchSpanProcessor)

        exporter = _get_exporter_from_processor(processors[0])
        assert isinstance(exporter, GRPCSpanExporter)

    def test_register_with_simple_processor(self) -> None:
        tracer_provider = register(batch=False, verbose=False, set_global_tracer_provider=False)

        processors = tracer_provider._active_span_processor._span_processors
        assert len(processors) == 1
        assert isinstance(processors[0], _SimpleSpanProcessor)

    def test_register_without_global_tracer(self) -> None:
        tracer_provider = register(set_global_tracer_provider=False, verbose=False)

        assert trace_api.get_tracer_provider() != tracer_provider
        assert isinstance(tracer_provider, TracerProvider)

    def test_register_with_http_endpoint(self) -> None:
        endpoint = "http://custom-endpoint:4318/v1/traces"
        tracer_provider = register(
            endpoint=endpoint, verbose=False, set_global_tracer_provider=False
        )

        processors = tracer_provider._active_span_processor._span_processors
        assert len(processors) == 1

        exporter = _get_exporter_from_processor(processors[0])
        assert isinstance(exporter, HTTPSpanExporter)
        assert exporter._endpoint == endpoint

    def test_register_with_grpc_endpoint(self) -> None:
        endpoint = "grpc://custom-endpoint:4317"
        tracer_provider = register(
            endpoint=endpoint, verbose=False, set_global_tracer_provider=False
        )

        processors = tracer_provider._active_span_processor._span_processors
        assert len(processors) == 1

        exporter = _get_exporter_from_processor(processors[0])
        assert isinstance(exporter, GRPCSpanExporter)

    @patch("phoenix.otel.otel.get_env_client_headers")
    def test_register_with_headers(self, mock_env_headers: Any) -> None:
        mock_env_headers.return_value = None
        headers = {"Authorization": "Bearer token123"}

        tracer_provider = register(headers=headers, verbose=False, set_global_tracer_provider=False)

        processors = tracer_provider._active_span_processor._span_processors
        exporter = _get_exporter_from_processor(processors[0])

        assert "authorization" in [h[0].lower() for h in exporter._headers]

    @pytest.mark.parametrize(
        "endpoint,protocol",
        [
            ("http://localhost:6006/v1/traces", "http/protobuf"),
            ("http://localhost:4317", "grpc"),
        ],
    )
    @pytest.mark.parametrize("headers", [None, {}])
    def test_register_with_api_key_preserves_env_client_headers(
        self,
        endpoint: str,
        protocol: Literal["http/protobuf", "grpc"],
        headers: Optional[dict[str, str]],
    ) -> None:
        with patch.dict(os.environ, {"PHOENIX_CLIENT_HEADERS": "x-custom-tenant=acme"}):
            tracer_provider = register(
                endpoint=endpoint,
                protocol=protocol,
                headers=headers,
                api_key="test-key",
                verbose=False,
                set_global_tracer_provider=False,
            )
        try:
            processors = tracer_provider._active_span_processor._span_processors
            exporter = _get_exporter_from_processor(processors[0])
            assert exporter is not None
            exporter_headers = {
                key.lower(): value for key, value in _exporter_headers(exporter).items()
            }
            assert exporter_headers == {
                "x-custom-tenant": "acme",
                "authorization": "Bearer test-key",
            }
        finally:
            tracer_provider.shutdown()

    @pytest.mark.parametrize(
        "endpoint,protocol",
        [
            ("http://localhost:6006/v1/traces", "http/protobuf"),
            ("http://localhost:4317", "grpc"),
        ],
    )
    def test_register_with_api_key_overrides_env_authorization_header(
        self,
        endpoint: str,
        protocol: Literal["http/protobuf", "grpc"],
    ) -> None:
        env_headers = "Authorization=Bearer%20env-token,x-custom-tenant=acme"
        with patch.dict(os.environ, {"PHOENIX_CLIENT_HEADERS": env_headers}):
            tracer_provider = register(
                endpoint=endpoint,
                protocol=protocol,
                api_key="test-key",
                verbose=False,
                set_global_tracer_provider=False,
            )
        try:
            processors = tracer_provider._active_span_processor._span_processors
            exporter = _get_exporter_from_processor(processors[0])
            assert exporter is not None
            exporter_headers = {
                key.lower(): value for key, value in _exporter_headers(exporter).items()
            }
            assert exporter_headers == {
                "x-custom-tenant": "acme",
                "authorization": "Bearer test-key",
            }
        finally:
            tracer_provider.shutdown()

    def test_register_with_explicit_headers_and_api_key_ignores_env_client_headers(
        self,
    ) -> None:
        headers = {"X-Explicit": "yes", "Authorization": "Bearer old-token"}
        with patch.dict(os.environ, {"PHOENIX_CLIENT_HEADERS": "x-custom-tenant=acme"}):
            tracer_provider = register(
                endpoint="http://localhost:6006/v1/traces",
                protocol="http/protobuf",
                headers=headers,
                api_key="test-key",
                verbose=False,
                set_global_tracer_provider=False,
            )
        try:
            processors = tracer_provider._active_span_processor._span_processors
            exporter = _get_exporter_from_processor(processors[0])
            assert exporter is not None
            exporter_headers = {
                key.lower(): value for key, value in _exporter_headers(exporter).items()
            }
            assert exporter_headers == {
                "x-explicit": "yes",
                "authorization": "Bearer test-key",
            }
            assert headers == {"X-Explicit": "yes", "Authorization": "Bearer old-token"}
        finally:
            tracer_provider.shutdown()

    @pytest.mark.parametrize(
        "endpoint,protocol",
        [
            ("http://localhost:6006/v1/traces", "http/protobuf"),
            ("http://localhost:4317", "grpc"),
            (None, None),
        ],
    )
    @pytest.mark.parametrize("headers", [None, {}])
    @pytest.mark.parametrize(
        "env_var",
        ["OTEL_EXPORTER_OTLP_HEADERS", "OTEL_EXPORTER_OTLP_TRACES_HEADERS"],
    )
    def test_register_with_api_key_preserves_otlp_env_headers(
        self,
        endpoint: Optional[str],
        protocol: Optional[Literal["http/protobuf", "grpc"]],
        headers: Optional[dict[str, str]],
        env_var: str,
    ) -> None:
        with patch.dict(os.environ, {env_var: "x-custom-tenant=acme"}):
            tracer_provider = register(
                endpoint=endpoint,
                protocol=protocol,
                headers=headers,
                api_key="test-key",
                verbose=False,
                set_global_tracer_provider=False,
            )
        try:
            (processor,) = tracer_provider._active_span_processor._span_processors
            assert _normalized_exporter_headers(_get_exporter_from_processor(processor)) == {
                "x-custom-tenant": "acme",
                "authorization": "Bearer test-key",
            }
        finally:
            tracer_provider.shutdown()

    @pytest.mark.parametrize(
        "endpoint,protocol",
        [
            ("http://localhost:6006/v1/traces", "http/protobuf"),
            ("http://localhost:4317", "grpc"),
        ],
    )
    def test_register_with_api_key_overrides_otlp_env_authorization_header(
        self,
        endpoint: str,
        protocol: Literal["http/protobuf", "grpc"],
    ) -> None:
        env_headers = "Authorization=Bearer%20env-token,x-custom-tenant=acme"
        with patch.dict(os.environ, {"OTEL_EXPORTER_OTLP_HEADERS": env_headers}):
            tracer_provider = register(
                endpoint=endpoint,
                protocol=protocol,
                api_key="test-key",
                verbose=False,
                set_global_tracer_provider=False,
            )
        try:
            (processor,) = tracer_provider._active_span_processor._span_processors
            assert _normalized_exporter_headers(_get_exporter_from_processor(processor)) == {
                "x-custom-tenant": "acme",
                "authorization": "Bearer test-key",
            }
        finally:
            tracer_provider.shutdown()

    def test_register_with_explicit_headers_and_api_key_ignores_otlp_env_headers_on_grpc(
        self,
    ) -> None:
        explicit_headers = {"X-Explicit": "yes", "Authorization": "Bearer old-token"}
        with patch.dict(os.environ, {"OTEL_EXPORTER_OTLP_HEADERS": "x-custom-tenant=acme"}):
            tracer_provider = register(
                endpoint="http://localhost:4317",
                protocol="grpc",
                headers=explicit_headers,
                api_key="test-key",
                verbose=False,
                set_global_tracer_provider=False,
            )
        try:
            (processor,) = tracer_provider._active_span_processor._span_processors
            assert _normalized_exporter_headers(_get_exporter_from_processor(processor)) == {
                "x-explicit": "yes",
                "authorization": "Bearer test-key",
            }
            assert explicit_headers == {"X-Explicit": "yes", "Authorization": "Bearer old-token"}
        finally:
            tracer_provider.shutdown()

    @pytest.mark.parametrize(
        "endpoint,protocol",
        [
            ("http://localhost:6006/v1/traces", "http/protobuf"),
            ("http://localhost:4317", "grpc"),
        ],
    )
    @pytest.mark.parametrize("batch", [False, True], ids=["simple", "batch"])
    def test_register_with_env_api_key_preserves_otlp_env_headers(
        self,
        endpoint: str,
        protocol: Literal["http/protobuf", "grpc"],
        batch: bool,
    ) -> None:
        with patch.dict(
            os.environ,
            {
                "OTEL_EXPORTER_OTLP_HEADERS": "x-custom-tenant=acme",
                "PHOENIX_API_KEY": "env-key",
            },
        ):
            tracer_provider = register(
                endpoint=endpoint,
                protocol=protocol,
                batch=batch,
                verbose=False,
                set_global_tracer_provider=False,
            )
        try:
            (processor,) = tracer_provider._active_span_processor._span_processors
            assert _normalized_exporter_headers(_get_exporter_from_processor(processor)) == {
                "x-custom-tenant": "acme",
                "authorization": "Bearer env-key",
            }
        finally:
            tracer_provider.shutdown()

    def test_register_with_http_endpoint_masks_headers_in_tracing_details(self) -> None:
        tracer_provider = register(
            endpoint="http://localhost:6006/v1/traces",
            headers={"Authorization": "Bearer token123"},
            verbose=False,
            set_global_tracer_provider=False,
        )

        details = tracer_provider._tracing_details()

        assert "Transport: HTTP + protobuf" in details
        assert "Transport Headers: {'authorization': '****'}" in details
        assert "token123" not in details

    def test_register_with_http_protocol(self) -> None:
        tracer_provider = register(
            protocol="http/protobuf", verbose=False, set_global_tracer_provider=False
        )

        processors = tracer_provider._active_span_processor._span_processors
        exporter = _get_exporter_from_processor(processors[0])
        assert isinstance(exporter, HTTPSpanExporter)

    def test_register_with_grpc_protocol(self) -> None:
        tracer_provider = register(protocol="grpc", verbose=False, set_global_tracer_provider=False)

        processors = tracer_provider._active_span_processor._span_processors
        exporter = _get_exporter_from_processor(processors[0])
        assert isinstance(exporter, GRPCSpanExporter)

    @patch("phoenix.otel.otel._auto_instrument_installed_openinference_libraries")
    def test_register_with_auto_instrument(self, mock_auto_instrument: Any) -> None:
        tracer_provider = register(
            auto_instrument=True, verbose=False, set_global_tracer_provider=False
        )

        mock_auto_instrument.assert_called_once_with(tracer_provider)

    @patch("builtins.print")
    def test_register_verbose_output(self, mock_print: Any) -> None:
        register(verbose=True, set_global_tracer_provider=False)

        mock_print.assert_called()
        output = str(mock_print.call_args)
        assert "OpenTelemetry Tracing Details" in output

    def test_register_with_custom_resource_no_project_name(self) -> None:
        custom_resource = Resource.create(
            {"service.name": "my-service", "service.version": "1.0.0"}
        )

        with patch("phoenix.otel.otel.get_env_project_name", return_value="env-project"):
            tracer_provider = register(
                resource=custom_resource, verbose=False, set_global_tracer_provider=False
            )

        assert tracer_provider.resource.attributes.get("service.name") == "my-service"
        assert tracer_provider.resource.attributes.get("service.version") == "1.0.0"
        assert tracer_provider.resource.attributes.get(PROJECT_NAME) == "env-project"

    def test_register_with_custom_resource_and_project_name(self) -> None:
        custom_resource = Resource.create(
            {"service.name": "my-service", "service.version": "1.0.0"}
        )

        tracer_provider = register(
            project_name="explicit-project",
            resource=custom_resource,
            verbose=False,
            set_global_tracer_provider=False,
        )

        assert tracer_provider.resource.attributes.get("service.name") == "my-service"
        assert tracer_provider.resource.attributes.get("service.version") == "1.0.0"
        assert tracer_provider.resource.attributes.get(PROJECT_NAME) == "explicit-project"

    def test_register_with_custom_resource_overrides_project_name(self) -> None:
        custom_resource = Resource.create(
            {"service.name": "my-service", PROJECT_NAME: "resource-project"}
        )

        tracer_provider = register(
            project_name="explicit-project",
            resource=custom_resource,
            verbose=False,
            set_global_tracer_provider=False,
        )

        assert tracer_provider.resource.attributes.get("service.name") == "my-service"
        assert tracer_provider.resource.attributes.get(PROJECT_NAME) == "explicit-project"

    def test_register_passes_through_kwargs_to_tracer_provider(self) -> None:
        from opentelemetry.sdk.trace.id_generator import IdGenerator
        from opentelemetry.sdk.trace.sampling import ALWAYS_OFF

        mock_id_generator = Mock(spec=IdGenerator)

        tracer_provider = register(
            project_name="test-project",
            sampler=ALWAYS_OFF,
            id_generator=mock_id_generator,
            verbose=False,
            set_global_tracer_provider=False,
        )

        assert tracer_provider.sampler == ALWAYS_OFF
        assert tracer_provider.id_generator == mock_id_generator

    def test_register_with_custom_id_generator(self) -> None:
        from opentelemetry.sdk.trace.id_generator import IdGenerator

        class CustomIdGenerator(IdGenerator):
            def generate_span_id(self) -> int:
                return 0x1234567890ABCDEF

            def generate_trace_id(self) -> int:
                return 0x12345678901234567890123456789012

        custom_id_gen = CustomIdGenerator()

        tracer_provider = register(
            project_name="test-project",
            id_generator=custom_id_gen,
            verbose=False,
            set_global_tracer_provider=False,
        )

        assert tracer_provider.id_generator is custom_id_gen

    def test_register_with_span_limits(self) -> None:
        from opentelemetry.sdk.trace import SpanLimits

        custom_limits = SpanLimits(max_attributes=50, max_events=20, max_links=10)

        tracer_provider = register(
            project_name="test-project",
            span_limits=custom_limits,
            verbose=False,
            set_global_tracer_provider=False,
        )

        assert tracer_provider._span_limits == custom_limits
        assert tracer_provider._span_limits.max_attributes == 50
        assert tracer_provider._span_limits.max_events == 20
        assert tracer_provider._span_limits.max_links == 10

    def test_register_with_multiple_kwargs(self) -> None:
        from opentelemetry.sdk.trace import SpanLimits
        from opentelemetry.sdk.trace.id_generator import IdGenerator
        from opentelemetry.sdk.trace.sampling import TraceIdRatioBased

        custom_resource = Resource.create(
            {"service.name": "test-service", "deployment.environment": "testing"}
        )

        custom_sampler = TraceIdRatioBased(0.5)
        custom_limits = SpanLimits(max_attributes=100)
        mock_id_generator = Mock(spec=IdGenerator)

        tracer_provider = register(
            project_name="multi-test-project",
            resource=custom_resource,
            sampler=custom_sampler,
            span_limits=custom_limits,
            id_generator=mock_id_generator,
            verbose=False,
            set_global_tracer_provider=False,
        )

        assert tracer_provider.sampler == custom_sampler
        assert tracer_provider._span_limits == custom_limits
        assert tracer_provider.id_generator == mock_id_generator

        assert tracer_provider.resource.attributes.get("service.name") == "test-service"
        assert tracer_provider.resource.attributes.get("deployment.environment") == "testing"
        assert tracer_provider.resource.attributes.get(PROJECT_NAME) == "multi-test-project"

    def test_register_tracer_provider_verbose_is_always_false(self) -> None:
        with patch("phoenix.otel.otel.TracerProvider") as mock_tracer_provider:
            mock_instance = Mock()
            mock_tracer_provider.return_value = mock_instance
            mock_instance._default_processor = True
            mock_instance._tracing_details.return_value = "test details"

            register(verbose=True, set_global_tracer_provider=False)

            call_args = mock_tracer_provider.call_args
            assert not call_args.kwargs["verbose"]

    def test_register_with_global_tracer_provider_enabled(self) -> None:
        """Test that register can still set global tracer provider when requested."""
        trace_api.get_tracer_provider()
        try:
            tracer_provider = register(verbose=False, set_global_tracer_provider=True)

            assert isinstance(tracer_provider, TracerProvider)
            try:
                assert trace_api.get_tracer_provider() == tracer_provider
            except Exception:
                pytest.skip("OpenTelemetry prevented global tracer provider override")
        finally:
            try:
                if hasattr(tracer_provider, "shutdown"):
                    tracer_provider.shutdown()
            except Exception:
                pass


class TestTracerProvider:
    def test_tracer_provider_creation(self) -> None:
        tracer_provider = TracerProvider(verbose=False)

        assert isinstance(tracer_provider, TracerProvider)
        assert tracer_provider._default_processor

        processors = tracer_provider._active_span_processor._span_processors
        assert len(processors) == 1

    def test_tracer_provider_with_resource(self) -> None:
        resource = Resource.create({"custom.attribute": "value"})
        tracer_provider = TracerProvider(resource=resource, verbose=False)

        assert tracer_provider.resource == resource

    def test_tracer_provider_with_http_endpoint(self) -> None:
        endpoint = "http://localhost:4318/v1/traces"
        tracer_provider = TracerProvider(endpoint=endpoint, verbose=False)

        processors = tracer_provider._active_span_processor._span_processors
        assert len(processors) == 1

        exporter = _get_exporter_from_processor(processors[0])
        assert isinstance(exporter, HTTPSpanExporter)
        assert exporter._endpoint == endpoint

    def test_tracer_provider_with_grpc_endpoint(self) -> None:
        endpoint = "localhost:4317"
        tracer_provider = TracerProvider(endpoint=endpoint, verbose=False)

        processors = tracer_provider._active_span_processor._span_processors
        assert len(processors) == 1

        exporter = _get_exporter_from_processor(processors[0])
        assert isinstance(exporter, GRPCSpanExporter)

    def test_add_span_processor_replaces_default(self) -> None:
        tracer_provider = TracerProvider(verbose=False)
        assert tracer_provider._default_processor

        custom_processor = Mock(spec=_SimpleSpanProcessor)
        tracer_provider.add_span_processor(custom_processor)

        assert not tracer_provider._default_processor
        # The default processor should have been removed
        assert custom_processor in tracer_provider._active_span_processor._span_processors

    def test_add_span_processor_without_replace(self) -> None:
        tracer_provider = TracerProvider(verbose=False)
        assert tracer_provider._default_processor

        initial_count = len(tracer_provider._active_span_processor._span_processors)

        custom_processor = Mock(spec=_SimpleSpanProcessor)
        tracer_provider.add_span_processor(custom_processor, replace_default_processor=False)

        assert tracer_provider._default_processor
        # Both processors should be present
        assert len(tracer_provider._active_span_processor._span_processors) == initial_count + 1

    def test_add_span_processor_replaces_only_default(self) -> None:
        tracer_provider = TracerProvider(verbose=False)
        default_processor = tracer_provider._active_span_processor._span_processors[0]
        first_custom_processor = Mock(spec=_SimpleSpanProcessor)
        tracer_provider.add_span_processor(first_custom_processor, replace_default_processor=False)

        second_custom_processor = Mock(spec=_SimpleSpanProcessor)
        tracer_provider.add_span_processor(second_custom_processor)

        processors = tracer_provider._active_span_processor._span_processors
        assert default_processor not in processors
        assert processors == (first_custom_processor, second_custom_processor)
        first_custom_processor.shutdown.assert_not_called()

    def test_add_span_processor_removes_default_before_shutdown(self) -> None:
        tracer_provider = TracerProvider(verbose=False)
        default_processor = tracer_provider._default_processor
        assert default_processor is not None

        def assert_default_is_inactive() -> None:
            assert default_processor not in tracer_provider._active_span_processor._span_processors
            assert tracer_provider._default_processor is None

        with patch.object(default_processor, "shutdown", side_effect=assert_default_is_inactive):
            tracer_provider.add_span_processor(Mock(spec=_SimpleSpanProcessor))

    @patch("builtins.print")
    def test_tracer_provider_verbose(self, mock_print: Any) -> None:
        TracerProvider(verbose=True)

        mock_print.assert_called()
        output = str(mock_print.call_args)
        assert "OpenTelemetry Tracing Details" in output


class TestSpanProcessors:
    def test_simple_span_processor_http(self) -> None:
        endpoint = "http://localhost:4318/v1/traces"
        processor = SimpleSpanProcessor(endpoint=endpoint)

        assert isinstance(processor, _SimpleSpanProcessor)
        assert isinstance(processor.span_exporter, HTTPSpanExporter)
        assert processor.span_exporter._endpoint == endpoint

    def test_simple_span_processor_grpc(self) -> None:
        endpoint = "localhost:4317"
        processor = SimpleSpanProcessor(endpoint=endpoint, protocol="grpc")

        assert isinstance(processor, _SimpleSpanProcessor)
        assert isinstance(processor.span_exporter, GRPCSpanExporter)
        assert processor.span_exporter._endpoint == endpoint

    def test_simple_span_processor_with_exporter(self) -> None:
        mock_exporter = MagicMock()
        processor = SimpleSpanProcessor(span_exporter=mock_exporter)

        assert processor.span_exporter == mock_exporter

    def test_batch_span_processor_http(self) -> None:
        endpoint = "http://localhost:4318/v1/traces"
        processor = BatchSpanProcessor(endpoint=endpoint)

        assert isinstance(processor, _BatchSpanProcessor)
        exporter = _get_exporter_from_processor(processor)
        assert isinstance(exporter, HTTPSpanExporter)
        assert exporter._endpoint == endpoint

    def test_batch_span_processor_grpc(self) -> None:
        endpoint = "localhost:4317"
        processor = BatchSpanProcessor(endpoint=endpoint, protocol="grpc")

        assert isinstance(processor, _BatchSpanProcessor)
        exporter = _get_exporter_from_processor(processor)
        assert isinstance(exporter, GRPCSpanExporter)
        assert exporter._endpoint == endpoint

    def test_batch_span_processor_forwards_batch_config(self) -> None:
        endpoint = "http://localhost:4318/v1/traces"
        processor = BatchSpanProcessor(
            endpoint=endpoint,
            max_queue_size=2048,
            schedule_delay_millis=5000,
            max_export_batch_size=512,
            export_timeout_millis=15000,
        )
        try:
            assert _get_batch_attr(processor, "max_queue_size") == 2048
            assert _get_batch_attr(processor, "schedule_delay_millis") == 5000
            assert _get_batch_attr(processor, "max_export_batch_size") == 512
            assert _get_batch_attr(processor, "export_timeout_millis") == 15000
        finally:
            processor.shutdown()

    def test_batch_span_processor_validates_batch_config(self) -> None:
        mock_exporter = MagicMock(spec=SpanExporter)
        with pytest.raises(
            ValueError, match="max_export_batch_size must be less than or equal to max_queue_size"
        ):
            BatchSpanProcessor(
                span_exporter=mock_exporter,
                max_queue_size=10,
                max_export_batch_size=20,
            )

    def test_batch_span_processor_preserves_env_defaults(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OTEL_BSP_MAX_QUEUE_SIZE", "1024")
        monkeypatch.setenv("OTEL_BSP_SCHEDULE_DELAY", "2500")
        monkeypatch.setenv("OTEL_BSP_MAX_EXPORT_BATCH_SIZE", "256")
        monkeypatch.setenv("OTEL_BSP_EXPORT_TIMEOUT", "12000")
        mock_exporter = MagicMock(spec=SpanExporter)
        processor = BatchSpanProcessor(span_exporter=mock_exporter)
        try:
            assert _get_batch_attr(processor, "max_queue_size") == 1024
            assert _get_batch_attr(processor, "schedule_delay_millis") == 2500
            assert _get_batch_attr(processor, "max_export_batch_size") == 256
            assert _get_batch_attr(processor, "export_timeout_millis") == 12000
        finally:
            processor.shutdown()


class TestSpanExporters:
    @patch("phoenix.otel.otel.get_env_client_headers")
    @patch("phoenix.otel.otel.get_env_phoenix_auth_header")
    def test_http_span_exporter_env_headers(
        self, mock_auth_header: Any, mock_client_headers: Any
    ) -> None:
        mock_client_headers.return_value = {"X-Custom": "value"}
        mock_auth_header.return_value = {"Authorization": "Bearer token"}

        exporter = HTTPSpanExporter()

        mock_client_headers.assert_called_once()
        mock_auth_header.assert_called_once()

        # Check headers were set
        headers_dict = {h.lower(): v for h, v in _exporter_headers(exporter).items()}
        assert headers_dict.get("x-custom") == "value"
        assert headers_dict.get("authorization") == "Bearer token"

    @patch("phoenix.otel.otel.get_env_client_headers")
    @patch("phoenix.otel.otel.get_env_phoenix_auth_header")
    def test_grpc_span_exporter_env_headers(
        self, mock_auth_header: Any, mock_client_headers: Any
    ) -> None:
        mock_client_headers.return_value = {"X-Custom": "value"}
        mock_auth_header.return_value = {"Authorization": "Bearer token"}

        exporter = GRPCSpanExporter()

        mock_client_headers.assert_called_once()
        mock_auth_header.assert_called_once()

        # Check headers were set (gRPC uses list of tuples)
        if exporter._headers:
            headers_dict = {h[0].lower(): h[1] for h in exporter._headers}
            assert headers_dict.get("x-custom") == "value"
            assert headers_dict.get("authorization") == "Bearer token"

    def test_http_span_exporter_with_explicit_headers(self) -> None:
        headers = {"Custom-Header": "custom-value"}
        exporter = HTTPSpanExporter(headers=headers)

        headers_dict = {h.lower(): v for h, v in _exporter_headers(exporter).items()}
        assert headers_dict.get("custom-header") == "custom-value"

    def test_grpc_span_exporter_with_explicit_headers(self) -> None:
        headers = {"Custom-Header": "custom-value"}
        exporter = GRPCSpanExporter(headers=headers)

        if exporter._headers:
            headers_dict = {h[0].lower(): h[1] for h in exporter._headers}
            assert headers_dict.get("custom-header") == "custom-value"

    @pytest.mark.parametrize(
        "env,expected_headers",
        [
            pytest.param(
                {
                    "OTEL_EXPORTER_OTLP_HEADERS": "x-custom-tenant=acme",
                    "PHOENIX_API_KEY": "env-key",
                },
                {"x-custom-tenant": "acme", "authorization": "Bearer env-key"},
                id="otlp-headers-with-api-key",
            ),
            pytest.param(
                {
                    "OTEL_EXPORTER_OTLP_TRACES_HEADERS": "x-trace=acme",
                    "OTEL_EXPORTER_OTLP_HEADERS": "x-general=ignored",
                    "PHOENIX_API_KEY": "env-key",
                },
                {"x-trace": "acme", "authorization": "Bearer env-key"},
                id="traces-headers-precedence-with-api-key",
            ),
            pytest.param(
                {
                    "OTEL_EXPORTER_OTLP_TRACES_HEADERS": "",
                    "OTEL_EXPORTER_OTLP_HEADERS": "x-general=acme",
                    "PHOENIX_API_KEY": "env-key",
                },
                {"x-general": "acme", "authorization": "Bearer env-key"},
                id="empty-traces-headers-falls-back-to-otlp-headers",
            ),
            pytest.param(
                {
                    "OTEL_EXPORTER_OTLP_HEADERS": "Authorization=Bearer%20old,x-custom-tenant=acme",
                    "PHOENIX_API_KEY": "env-key",
                },
                {"x-custom-tenant": "acme", "authorization": "Bearer env-key"},
                id="api-key-overrides-otlp-authorization",
            ),
            pytest.param(
                {
                    "OTEL_EXPORTER_OTLP_HEADERS": "x-otel=1,x-shared=otel",
                    "PHOENIX_CLIENT_HEADERS": "x-phoenix=2,x-shared=phoenix",
                },
                {"x-otel": "1", "x-shared": "phoenix", "x-phoenix": "2"},
                id="client-headers-overlay-otlp-headers",
            ),
        ],
    )
    @pytest.mark.parametrize("headers", [None, {}], ids=["headers-none", "headers-empty"])
    def test_grpc_span_exporter_preserves_otlp_env_headers_matching_http(
        self,
        env: dict[str, str],
        expected_headers: dict[str, str],
        headers: Optional[dict[str, str]],
    ) -> None:
        with patch.dict(os.environ, env):
            grpc_exporter = GRPCSpanExporter(headers=headers)
            http_exporter = HTTPSpanExporter(headers=headers)
        try:
            grpc_headers = _normalized_exporter_headers(grpc_exporter)
            http_headers = _normalized_exporter_headers(http_exporter)
            assert grpc_headers == expected_headers
            assert grpc_headers == http_headers
        finally:
            grpc_exporter.shutdown()
            http_exporter.shutdown()

    def test_grpc_span_exporter_targets_ipv6_collector_host_with_brackets(self) -> None:
        with patch.dict(os.environ, {"PHOENIX_COLLECTOR_ENDPOINT": "http://[::1]:6006"}):
            exporter = GRPCSpanExporter()

        assert exporter._endpoint == "[::1]:4317"

    def test_grpc_span_exporter_targets_host_port_env_endpoint_without_scheme(self) -> None:
        # A bare `host:port` value in the environment must resolve to the real host
        # instead of being parsed as `scheme:path` and rendered as `None:4317`.
        with patch.dict(os.environ, {"PHOENIX_COLLECTOR_ENDPOINT": "localhost:6006"}):
            exporter = GRPCSpanExporter()

        assert exporter._endpoint == "localhost:4317"

    def test_grpc_span_exporter_targets_bare_host_env_endpoint(self) -> None:
        # A bare host without a port follows the same authority parsing and uses
        # the gRPC port from PHOENIX_GRPC_PORT (4317 under the test fixture).
        with patch.dict(os.environ, {"PHOENIX_COLLECTOR_ENDPOINT": "my-phoenix.internal"}):
            exporter = GRPCSpanExporter()

        assert exporter._endpoint == "my-phoenix.internal:4317"

    def test_explicit_headers_with_file_endpoint_warns_and_continues(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        env_file = tmp_path / ".env.phoenix"
        env_file.write_text("PHOENIX_COLLECTOR_ENDPOINT=http://file-host:6006\n")
        env_file.chmod(0o600)
        clear_env_file_cache()

        with patch.dict(os.environ, {}, clear=True):
            with caplog.at_level("WARNING"):
                exporter = HTTPSpanExporter(headers={"Authorization": "Bearer explicit-token"})

        assert exporter._endpoint == "http://file-host:6006/v1/traces"
        assert [record.message for record in caplog.records if record.levelname == "WARNING"] == [
            "Credentials from explicit arguments will be sent to "
            f"PHOENIX_COLLECTOR_ENDPOINT set by {env_file}."
        ]

    @pytest.mark.parametrize("batch", [False, True], ids=["simple", "batch"])
    @pytest.mark.parametrize(
        "file_endpoint, expected_endpoint",
        [
            pytest.param("http://file-host:6006", "file-host:4317", id="grpc-file-endpoint"),
            pytest.param(
                "http://file-host:6006/v1/traces",
                "http://file-host:6006/v1/traces",
                id="http-file-endpoint",
            ),
        ],
    )
    @pytest.mark.parametrize(
        "cred_kwargs",
        [
            pytest.param({"api_key": "explicit-token"}, id="api-key"),
            pytest.param({"headers": {"Authorization": "Bearer explicit-token"}}, id="headers"),
        ],
    )
    def test_register_explicit_credentials_with_file_endpoint_warns(
        self,
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
        batch: bool,
        file_endpoint: str,
        expected_endpoint: str,
        cred_kwargs: dict[str, Any],
    ) -> None:
        env_file = tmp_path / ".env.phoenix"
        env_file.write_text(f"PHOENIX_COLLECTOR_ENDPOINT={file_endpoint}\n")
        env_file.chmod(0o600)
        clear_env_file_cache()

        with patch.dict(os.environ, {}, clear=True):
            with caplog.at_level("WARNING"):
                tracer_provider = register(
                    batch=batch,
                    verbose=False,
                    set_global_tracer_provider=False,
                    **cred_kwargs,
                )
        try:
            (processor,) = tracer_provider._active_span_processor._span_processors
            exporter = _get_exporter_from_processor(processor)
            assert exporter is not None
            assert getattr(exporter, "_endpoint", None) == expected_endpoint
        finally:
            tracer_provider.shutdown()

        assert [record.message for record in caplog.records if record.levelname == "WARNING"] == [
            "Credentials from explicit arguments will be sent to "
            f"PHOENIX_COLLECTOR_ENDPOINT set by {env_file}."
        ]

    @pytest.mark.parametrize(
        "processor_cls",
        [SimpleSpanProcessor, BatchSpanProcessor],
        ids=["simple", "batch"],
    )
    def test_span_processor_explicit_headers_with_file_endpoint_warns(
        self,
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
        processor_cls: Type[Union[SimpleSpanProcessor, BatchSpanProcessor]],
    ) -> None:
        env_file = tmp_path / ".env.phoenix"
        env_file.write_text("PHOENIX_COLLECTOR_ENDPOINT=http://file-host:6006/v1/traces\n")
        env_file.chmod(0o600)
        clear_env_file_cache()

        with patch.dict(os.environ, {}, clear=True):
            with caplog.at_level("WARNING"):
                processor = processor_cls(headers={"Authorization": "Bearer explicit-token"})
        try:
            exporter = _get_exporter_from_processor(processor)
            assert isinstance(exporter, HTTPSpanExporter)
            assert exporter._endpoint == "http://file-host:6006/v1/traces"
        finally:
            processor.shutdown()

        assert [record.message for record in caplog.records if record.levelname == "WARNING"] == [
            "Credentials from explicit arguments will be sent to "
            f"PHOENIX_COLLECTOR_ENDPOINT set by {env_file}."
        ]

    def test_register_explicit_endpoint_does_not_warn_for_file_endpoint(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        env_file = tmp_path / ".env.phoenix"
        env_file.write_text("PHOENIX_COLLECTOR_ENDPOINT=http://file-host:6006\n")
        env_file.chmod(0o600)
        clear_env_file_cache()

        with patch.dict(os.environ, {"PHOENIX_API_KEY": "env-secret"}, clear=True):
            with caplog.at_level("WARNING"):
                tracer_provider = register(
                    endpoint="http://explicit-host:6006/v1/traces",
                    verbose=False,
                    set_global_tracer_provider=False,
                )
        try:
            (processor,) = tracer_provider._active_span_processor._span_processors
            exporter = _get_exporter_from_processor(processor)
            assert isinstance(exporter, HTTPSpanExporter)
            assert exporter._endpoint == "http://explicit-host:6006/v1/traces"
        finally:
            tracer_provider.shutdown()

        assert [record.message for record in caplog.records if record.levelname == "WARNING"] == []

    def test_register_explicit_credentials_override_process_warning_source(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        env_file = tmp_path / ".env.phoenix"
        env_file.write_text("PHOENIX_COLLECTOR_ENDPOINT=http://file-host:6006\n")
        env_file.chmod(0o600)
        clear_env_file_cache()

        with patch.dict(os.environ, {"PHOENIX_API_KEY": "env-secret"}, clear=True):
            with caplog.at_level("WARNING"):
                tracer_provider = register(
                    api_key="explicit-token",
                    verbose=False,
                    set_global_tracer_provider=False,
                )
        tracer_provider.shutdown()

        assert [record.message for record in caplog.records if record.levelname == "WARNING"] == [
            "Credentials from explicit arguments will be sent to "
            f"PHOENIX_COLLECTOR_ENDPOINT set by {env_file}."
        ]


class TestEndpointNormalization:
    def test_normalized_endpoint_http_explicit(self) -> None:
        from phoenix.otel.otel import _normalized_endpoint

        parsed, endpoint = _normalized_endpoint("http://localhost:6006/v1/traces", use_http=True)

        assert parsed.scheme == "http"
        assert parsed.netloc == "localhost:6006"
        assert parsed.path == "/v1/traces"
        assert endpoint == "http://localhost:6006/v1/traces"

    def test_normalized_endpoint_grpc_explicit(self) -> None:
        from phoenix.otel.otel import _normalized_endpoint

        parsed, endpoint = _normalized_endpoint("localhost:4317", use_http=False)

        assert endpoint == "localhost:4317"

    def test_normalized_endpoint_known_provider(self) -> None:
        from phoenix.otel.otel import _normalized_endpoint

        with patch(
            "phoenix.otel.otel.get_env_collector_endpoint",
            return_value="https://app.phoenix.arize.com",
        ):
            parsed, endpoint = _normalized_endpoint(None)

            assert parsed.scheme == "https"
            assert parsed.netloc == "app.phoenix.arize.com"
            assert parsed.path == "/v1/traces"

    def test_normalized_endpoint_none_defaults(self) -> None:
        from phoenix.otel.otel import _normalized_endpoint

        with patch("phoenix.otel.otel.get_env_collector_endpoint", return_value=None):
            with patch("phoenix.otel.otel.get_env_grpc_port", return_value=4317):
                parsed, endpoint = _normalized_endpoint(None, use_http=True)
                assert parsed.scheme == "http"
                assert parsed.netloc == "localhost:6006"
                assert parsed.path == "/v1/traces"

                parsed, endpoint = _normalized_endpoint(None, use_http=False)
                assert parsed.scheme == "http"
                assert parsed.netloc == "localhost:4317"

    def test_normalized_endpoint_grpc_keeps_ipv6_brackets(self) -> None:
        from phoenix.otel.otel import _normalized_endpoint

        with patch(
            "phoenix.otel.otel.get_env_collector_endpoint", return_value="http://[::1]:6006"
        ):
            parsed, endpoint = _normalized_endpoint(None, use_http=False)

        assert endpoint == "http://[::1]:4317"
        assert parsed.hostname == "::1"
        assert parsed.port == 4317

    def test_normalized_endpoint_env_host_port_without_scheme(self) -> None:
        from phoenix.otel.otel import _normalized_endpoint

        with patch(
            "phoenix.otel.otel.get_env_collector_endpoint",
            return_value="localhost:6006",
        ):
            with patch("phoenix.otel.otel.get_env_grpc_port", return_value=4317):
                parsed, _endpoint = _normalized_endpoint(None, use_http=False)

        assert parsed.hostname == "localhost"
        assert parsed.netloc == "localhost:4317"

    def test_construct_http_endpoint_preserves_path_prefix(self) -> None:
        parsed = urlparse("http://example.com/phoenix")

        result = _construct_http_endpoint(parsed)

        assert result.geturl() == "http://example.com/phoenix/v1/traces"

    def test_construct_http_endpoint_preserves_path_prefix_with_trailing_slash(self) -> None:
        parsed = urlparse("http://example.com/phoenix/")

        result = _construct_http_endpoint(parsed)

        assert result.geturl() == "http://example.com/phoenix/v1/traces"

    def test_construct_http_endpoint_keeps_existing_traces_path(self) -> None:
        parsed = urlparse("http://example.com/v1/traces")

        result = _construct_http_endpoint(parsed)

        assert result.geturl() == "http://example.com/v1/traces"

    def test_construct_http_endpoint_normalizes_traces_path_with_trailing_slash(self) -> None:
        parsed = urlparse("http://example.com/v1/traces/")

        result = _construct_http_endpoint(parsed)

        assert result.geturl() == "http://example.com/v1/traces"

    def test_construct_http_endpoint_keeps_prefixed_traces_path(self) -> None:
        parsed = urlparse("http://example.com/phoenix/v1/traces/")

        result = _construct_http_endpoint(parsed)

        assert result.geturl() == "http://example.com/phoenix/v1/traces"


class TestProtocolInference:
    @pytest.mark.parametrize(
        "env_endpoint, protocol, exporter_cls, expected_endpoint",
        [
            pytest.param(
                "http://localhost:6006",
                None,
                GRPCSpanExporter,
                "localhost:4317",
                id="bare-origin-uses-grpc",
            ),
            pytest.param(
                "http://localhost:6006/",
                None,
                GRPCSpanExporter,
                "localhost:4317",
                id="trailing-slash-is-bare-origin",
            ),
            pytest.param(
                "http://localhost:6006/v1/traces",
                None,
                HTTPSpanExporter,
                "http://localhost:6006/v1/traces",
                id="v1-traces-path-keeps-http-port",
            ),
            pytest.param(
                "http://example.com/phoenix",
                None,
                HTTPSpanExporter,
                "http://example.com/phoenix/v1/traces",
                id="path-prefix-uses-http",
            ),
            pytest.param(
                "http://example.com/phoenix/v1/traces",
                None,
                HTTPSpanExporter,
                "http://example.com/phoenix/v1/traces",
                id="path-prefix-with-v1-traces-uses-http",
            ),
            pytest.param(
                "http://localhost:6006/v1/traces",
                "grpc",
                GRPCSpanExporter,
                "localhost:4317",
                id="explicit-grpc-beats-path",
            ),
            pytest.param(
                "http://localhost:6006",
                "http/protobuf",
                HTTPSpanExporter,
                "http://localhost:6006/v1/traces",
                id="explicit-http-beats-bare-origin",
            ),
            pytest.param(
                "http://localhost:4317",
                None,
                GRPCSpanExporter,
                "localhost:4317",
                id="grpc-port-uses-grpc",
            ),
            pytest.param(
                "https://app.phoenix.arize.com/s/myspace",
                None,
                HTTPSpanExporter,
                "https://app.phoenix.arize.com/s/myspace/v1/traces",
                id="phoenix-cloud-space-uses-http",
            ),
        ],
    )
    @pytest.mark.parametrize("batch", [False, True], ids=["simple", "batch"])
    def test_register_with_env_endpoint(
        self,
        env_endpoint: str,
        protocol: Optional[Literal["http/protobuf", "grpc"]],
        exporter_cls: Type[Union[HTTPSpanExporter, GRPCSpanExporter]],
        expected_endpoint: str,
        batch: bool,
        monkeypatch: pytest.MonkeyPatch,
        recwarn: pytest.WarningsRecorder,
    ) -> None:
        monkeypatch.setenv("PHOENIX_COLLECTOR_ENDPOINT", env_endpoint)

        tracer_provider = register(
            protocol=protocol, batch=batch, verbose=False, set_global_tracer_provider=False
        )

        (processor,) = tracer_provider._active_span_processor._span_processors
        exporter = _get_exporter_from_processor(processor)
        tracer_provider.shutdown()
        assert isinstance(exporter, exporter_cls)
        assert exporter._endpoint == expected_endpoint
        assert not recwarn.list

    @pytest.mark.parametrize(
        "endpoint, exporter_cls, expected_endpoint",
        [
            pytest.param(
                "http://example.com/phoenix/v1/traces",
                HTTPSpanExporter,
                "http://example.com/phoenix/v1/traces",
                id="path-prefix-uses-http",
            ),
            pytest.param(
                "https://app.phoenix.arize.com/s/myspace/v1/traces",
                HTTPSpanExporter,
                "https://app.phoenix.arize.com/s/myspace/v1/traces",
                id="phoenix-cloud-space-uses-http",
            ),
            pytest.param(
                "http://localhost:4317",
                GRPCSpanExporter,
                "localhost:4317",
                id="grpc-port-uses-grpc",
            ),
            pytest.param(
                "http://localhost:9999",
                GRPCSpanExporter,
                "localhost:9999",
                id="bare-origin-uses-grpc-as-given",
            ),
        ],
    )
    def test_explicit_endpoint(
        self,
        endpoint: str,
        exporter_cls: Type[Union[HTTPSpanExporter, GRPCSpanExporter]],
        expected_endpoint: str,
        recwarn: pytest.WarningsRecorder,
    ) -> None:
        tracer_provider = TracerProvider(endpoint=endpoint, verbose=False)
        batch_processor = BatchSpanProcessor(endpoint=endpoint)
        batch_processor.shutdown()
        processors = (
            *tracer_provider._active_span_processor._span_processors,
            SimpleSpanProcessor(endpoint=endpoint),
            batch_processor,
        )

        for processor in processors:
            exporter = _get_exporter_from_processor(processor)
            assert isinstance(exporter, exporter_cls)
            assert exporter._endpoint == expected_endpoint
        assert not recwarn.list


class TestPhoenixCloudEndpoint:
    def test_space_path_basic(self) -> None:
        parsed = urlparse("https://app.phoenix.arize.com/s/testspace")
        result = _construct_phoenix_cloud_endpoint(parsed)

        assert result.path == "/s/testspace/v1/traces"

    def test_space_path_with_trailing_slash(self) -> None:
        parsed = urlparse("https://app.phoenix.arize.com/s/my-space_01/")
        result = _construct_phoenix_cloud_endpoint(parsed)

        assert result.path == "/s/my-space_01/v1/traces"

    def test_space_path_with_additional_components(self) -> None:
        parsed = urlparse("https://app.phoenix.arize.com/s/space123/extra/path")
        result = _construct_phoenix_cloud_endpoint(parsed)

        assert result.path == "/s/space123/v1/traces"

    def test_non_space_path_defaults(self) -> None:
        parsed = urlparse("https://app.phoenix.arize.com/some/other/path")
        result = _construct_phoenix_cloud_endpoint(parsed)

        assert result.path == "/v1/traces"

    def test_empty_space_id_defaults(self) -> None:
        parsed = urlparse("https://app.phoenix.arize.com/s/")
        result = _construct_phoenix_cloud_endpoint(parsed)

        assert result.path == "/v1/traces"


class TestOTLPTransportProtocol:
    def test_valid_protocols(self) -> None:
        assert OTLPTransportProtocol("http/protobuf") == OTLPTransportProtocol.HTTP_PROTOBUF
        assert OTLPTransportProtocol("grpc") == OTLPTransportProtocol.GRPC
        assert OTLPTransportProtocol("infer") == OTLPTransportProtocol.INFER
        assert OTLPTransportProtocol(None) == OTLPTransportProtocol.INFER

    def test_invalid_protocols(self) -> None:
        with pytest.raises(ValueError) as exc_info:
            OTLPTransportProtocol("http")
        assert "Did you mean 'http/protobuf'?" in str(exc_info.value)

        with pytest.raises(ValueError) as exc_info:
            OTLPTransportProtocol("invalid")
        assert "Must one of" in str(exc_info.value)

        with pytest.raises(ValueError) as exc_info:
            OTLPTransportProtocol(123)
        assert "Must be a string" in str(exc_info.value)
