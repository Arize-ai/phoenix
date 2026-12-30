import { TypeSafeInstrumentation } from "@arizeai/openinference-instrumentation-typesafe";
import { register } from "@arizeai/phoenix-otel";
import * as TypeSafe from "@typesafe-ai/sdk";

const provider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "typesafe-app",
});

// docs:start trace-config
const instrumentation = new TypeSafeInstrumentation({
  tracerProvider: provider,
  traceConfig: {
    hideInputs: true,
    hideOutputs: true,
  },
});
// docs:end trace-config
instrumentation.manuallyInstrument(TypeSafe);

const client = new TypeSafe.TypeSafeClient();

try {
  const { data } = await client
    .systemOne({
      state: { document: "I was charged twice. Please fix this ASAP." },
      questions: {
        category: TypeSafe.choice("What is this ticket about?", {
          billing: null,
          technical: null,
          other: null,
        }),
      },
    })
    .withResponse();
  console.log(data.answers.category);
} finally {
  await provider.shutdown();
}
