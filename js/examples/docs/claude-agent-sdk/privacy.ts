import * as ClaudeAgentSDKModule from "@anthropic-ai/claude-agent-sdk";
import { ClaudeAgentSDKInstrumentation } from "@arizeai/openinference-instrumentation-claude-agent-sdk";
import { register } from "@arizeai/phoenix-otel";

const tracerProvider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "claude-agent-sdk-app",
});

// docs:start privacy
const instrumentation = new ClaudeAgentSDKInstrumentation({
  traceConfig: {
    hideInputs: true, // Omit input content from spans
    hideOutputs: true, // Omit output content from spans
  },
});
export const ClaudeAgentSDK =
  instrumentation.manuallyInstrument(ClaudeAgentSDKModule);
// docs:end privacy

await tracerProvider.shutdown();
