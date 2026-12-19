import { TypeSafeInstrumentation } from "@arizeai/openinference-instrumentation-typesafe";
import { register } from "@arizeai/phoenix-otel";

// Reads PHOENIX_COLLECTOR_ENDPOINT and PHOENIX_API_KEY from the environment.
export const provider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "typesafe-app",
});

// Exported so the app can patch the SDK module after it imports it.
export const instrumentation = new TypeSafeInstrumentation({
  tracerProvider: provider,
});
