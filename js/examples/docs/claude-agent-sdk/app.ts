import { ClaudeAgentSDK, tracerProvider } from "./instrumentation.js";

try {
  for await (const message of ClaudeAgentSDK.query({
    prompt: "What files are in this directory?",
    options: {
      allowedTools: ["Glob"],
    },
  })) {
    if (message.type === "result" && message.subtype === "success") {
      console.log(message.result);
    }
  }
} finally {
  // Export buffered spans before the process exits
  await tracerProvider.shutdown();
}
