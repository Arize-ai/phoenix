// Vercel / Next.js environment instrumentation
import { OpenTelemetry } from "@ai-sdk/otel";
import { SEMRESATTRS_PROJECT_NAME } from "@arizeai/openinference-semantic-conventions";
import {
  isOpenInferenceSpan,
  OpenInferenceSimpleSpanProcessor,
} from "@arizeai/openinference-vercel";
import { OTLPHttpProtoTraceExporter, registerOTel } from "@vercel/otel";
import { registerTelemetry } from "ai";

// e.g. http://localhost:6006
// e.g. https://your-phoenix.example.com
const COLLECTOR_ENDPOINT =
  process.env.PHOENIX_COLLECTOR_ENDPOINT ?? "http://localhost:6006";
// The project name that appears in Phoenix
const SERVICE_NAME =
  process.env.PHOENIX_PROJECT_NAME ?? "phoenix-vercel-ai-sdk-app";

/**
 * Register function used by Next.js to instantiate instrumentation
 * correctly in all environments that Next.js can be deployed to
 */
export function register() {
  // Register the AI SDK telemetry integration. Header capture is disabled
  // because request headers can contain credentials.
  registerTelemetry(new OpenTelemetry({ headers: false }));

  registerOTel({
    serviceName: SERVICE_NAME,
    attributes: {
      [SEMRESATTRS_PROJECT_NAME]: SERVICE_NAME,
    },
    spanProcessors: [
      new OpenInferenceSimpleSpanProcessor({
        exporter: new OTLPHttpProtoTraceExporter({
          url: `${COLLECTOR_ENDPOINT}/v1/traces`,
          // Only needed when Phoenix has auth enabled.
          headers: process.env.PHOENIX_API_KEY
            ? { Authorization: `Bearer ${process.env.PHOENIX_API_KEY}` }
            : undefined,
        }),
        spanFilter: isOpenInferenceSpan,
      }),
    ],
  });
}
