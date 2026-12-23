import { BedrockInstrumentation } from "@arizeai/openinference-instrumentation-bedrock";
import { register } from "@arizeai/phoenix-otel";
import * as BedrockRuntime from "@aws-sdk/client-bedrock-runtime";

// Reads PHOENIX_COLLECTOR_ENDPOINT and PHOENIX_API_KEY from the environment.
export const provider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "bedrock-app",
});

const instrumentation = new BedrockInstrumentation();
instrumentation.manuallyInstrument(BedrockRuntime);
