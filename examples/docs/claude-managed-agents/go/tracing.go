package main

import (
	"context"
	"os"
	"strings"

	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracehttp"
	"go.opentelemetry.io/otel/propagation"
	"go.opentelemetry.io/otel/sdk/resource"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	semconv "go.opentelemetry.io/otel/semconv/v1.26.0"
)

func phoenixTraceEndpoint(endpoint string) string {
	endpoint = strings.TrimRight(endpoint, "/")
	if strings.HasSuffix(endpoint, "/v1/traces") {
		return endpoint
	}
	return endpoint + "/v1/traces"
}

func initTracer(ctx context.Context) (*sdktrace.TracerProvider, error) {
	project := os.Getenv("PHOENIX_PROJECT_NAME")
	if project == "" {
		project = "claude-managed-agents-example"
	}
	endpoint := os.Getenv("PHOENIX_COLLECTOR_ENDPOINT")
	if endpoint == "" {
		endpoint = "http://localhost:6006"
	}
	headers := map[string]string{"x-project-name": project}
	if apiKey := os.Getenv("PHOENIX_API_KEY"); apiKey != "" {
		headers["Authorization"] = "Bearer " + apiKey
	}
	exporter, err := otlptracehttp.New(
		ctx,
		otlptracehttp.WithEndpointURL(phoenixTraceEndpoint(endpoint)),
		otlptracehttp.WithHeaders(headers),
	)
	if err != nil {
		return nil, err
	}
	res, err := resource.New(ctx, resource.WithAttributes(
		semconv.ServiceName(project),
	))
	if err != nil {
		return nil, err
	}
	tp := sdktrace.NewTracerProvider(
		sdktrace.WithBatcher(exporter),
		sdktrace.WithResource(res),
	)
	otel.SetTracerProvider(tp)
	// The Claude SDK needs the W3C trace context propagator to link its
	// spans to the API's spans. Go does not register one by default.
	otel.SetTextMapPropagator(propagation.TraceContext{})
	return tp, nil
}
