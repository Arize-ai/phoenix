import { OpenTelemetry } from "@ai-sdk/otel";
import { register } from "@arizeai/phoenix-otel";
import { registerTelemetry } from "ai";

// Phoenix base URL; register() appends the OTLP /v1/traces path.
const ENDPOINT = process.env.PHOENIX_ENDPOINT ?? process.env.PHOENIX_HOST;
const PROJECT_NAME = "experiments-tutorial-ts";

if (!ENDPOINT) {
  // eslint-disable-next-line no-console
  console.warn("⚠️  PHOENIX_ENDPOINT not set, tracing will not be enabled");
} else {
  register({
    url: ENDPOINT,
    projectName: PROJECT_NAME,
    apiKey: process.env.PHOENIX_API_KEY,
    batch: false,
  });

  // Point the AI SDK's telemetry at OpenTelemetry. headers: false keeps
  // outgoing LLM request headers (which can contain credentials) off of spans.
  registerTelemetry(new OpenTelemetry({ headers: false }));
}
