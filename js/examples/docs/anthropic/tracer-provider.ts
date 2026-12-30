import Anthropic from "@anthropic-ai/sdk";
import { AnthropicInstrumentation } from "@arizeai/openinference-instrumentation-anthropic";
import { register } from "@arizeai/phoenix-otel";

// docs:start tracer-provider
const tracerProvider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "anthropic-app",
});

const instrumentation = new AnthropicInstrumentation({ tracerProvider });
instrumentation.manuallyInstrument(Anthropic);
// docs:end tracer-provider

await tracerProvider.shutdown();
