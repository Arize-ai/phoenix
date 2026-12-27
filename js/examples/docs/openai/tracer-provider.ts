import { OpenAIInstrumentation } from "@arizeai/openinference-instrumentation-openai";
import { register, registerInstrumentations } from "@arizeai/phoenix-otel";
import OpenAI from "openai";

// docs:start tracer-provider
const tracerProvider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "openai-app",
});

const instrumentation = new OpenAIInstrumentation({ tracerProvider });
instrumentation.manuallyInstrument(OpenAI);
registerInstrumentations({ instrumentations: [instrumentation], tracerProvider });
// docs:end tracer-provider

await tracerProvider.shutdown();
