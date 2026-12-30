import { BeeAIInstrumentation } from "@arizeai/openinference-instrumentation-beeai";
import { register } from "@arizeai/phoenix-otel";
import * as beeaiFramework from "beeai-framework";

// docs:start tracer-provider
const customTracerProvider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "beeai-project",
  global: false,
});

const beeAIInstrumentation = new BeeAIInstrumentation({
  tracerProvider: customTracerProvider,
});
beeAIInstrumentation.manuallyInstrument(beeaiFramework);
// docs:end tracer-provider

await customTracerProvider.shutdown();
