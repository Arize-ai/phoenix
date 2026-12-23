import * as ClaudeAgentSDKModule from "@anthropic-ai/claude-agent-sdk";
import { ClaudeAgentSDKInstrumentation } from "@arizeai/openinference-instrumentation-claude-agent-sdk";
import { register } from "@arizeai/phoenix-otel";

// Reads PHOENIX_COLLECTOR_ENDPOINT and PHOENIX_API_KEY from the environment.
export const tracerProvider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "claude-agent-sdk-app",
});

const instrumentation = new ClaudeAgentSDKInstrumentation();

// manuallyInstrument() returns an instrumented copy of the SDK module.
// Export it and use it in your application instead of importing the SDK directly.
export const ClaudeAgentSDK =
  instrumentation.manuallyInstrument(ClaudeAgentSDKModule);
