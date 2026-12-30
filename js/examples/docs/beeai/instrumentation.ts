import { BeeAIInstrumentation } from "@arizeai/openinference-instrumentation-beeai";
import { register } from "@arizeai/phoenix-otel";
import * as beeaiFramework from "beeai-framework";

// Reads PHOENIX_COLLECTOR_ENDPOINT and PHOENIX_API_KEY from the environment.
export const provider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "beeai-project",
});

// ES module imports bypass the require hook, so instrument the module by hand.
const beeAIInstrumentation = new BeeAIInstrumentation();
beeAIInstrumentation.manuallyInstrument(beeaiFramework);
