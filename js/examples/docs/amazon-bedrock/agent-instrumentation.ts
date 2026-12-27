import { BedrockAgentInstrumentation } from "@arizeai/openinference-instrumentation-bedrock-agent-runtime";
import { register } from "@arizeai/phoenix-otel";
import * as BedrockAgentRuntime from "@aws-sdk/client-bedrock-agent-runtime";

// Reads PHOENIX_COLLECTOR_ENDPOINT and PHOENIX_API_KEY from the environment.
export const provider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "bedrock-agent-app",
});

const instrumentation = new BedrockAgentInstrumentation();
instrumentation.manuallyInstrument(BedrockAgentRuntime);
