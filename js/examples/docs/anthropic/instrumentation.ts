import Anthropic from "@anthropic-ai/sdk";
import { AnthropicInstrumentation } from "@arizeai/openinference-instrumentation-anthropic";
import { register } from "@arizeai/phoenix-otel";

// Reads PHOENIX_COLLECTOR_ENDPOINT and PHOENIX_API_KEY from the environment.
export const provider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "anthropic-app",
});

const instrumentation = new AnthropicInstrumentation();
instrumentation.manuallyInstrument(Anthropic);
