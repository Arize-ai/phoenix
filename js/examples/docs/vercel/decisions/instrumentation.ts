import { OpenTelemetry } from "@ai-sdk/otel";
import { register } from "@arizeai/phoenix-otel";
import { enrichSpanWithOpenInference } from "@arizeai/phoenix-otel/vercel";
import { registerTelemetry } from "ai";

export const provider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "my-ai-sdk-app",
});

registerTelemetry(
  new OpenTelemetry({
    headers: false,
    experimental_decision: true,
    enrichSpan: enrichSpanWithOpenInference,
  })
);
