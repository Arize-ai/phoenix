// Observe Your Agent: register Phoenix tracing and instrument OpenAI.

// docs:start register
import OpenAI from "openai";
import { OpenAIInstrumentation } from "@arizeai/openinference-instrumentation-openai";
import { register, registerInstrumentations } from "@arizeai/phoenix-otel";

export const provider = register({
  projectName: "support-agent",
  url: "http://localhost:6006/v1/traces",
  // apiKey: "<your-api-key>", // only if Phoenix has authentication on
});

const instrumentation = new OpenAIInstrumentation();
instrumentation.manuallyInstrument(OpenAI);
registerInstrumentations({ instrumentations: [instrumentation] });
// docs:end register
