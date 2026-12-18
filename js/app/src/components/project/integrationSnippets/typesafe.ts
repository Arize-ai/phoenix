export function getTypeSafeCodePython({
  projectName,
}: {
  projectName: string;
}): string {
  return `from phoenix.otel import register

tracer_provider = register(
  project_name="${projectName}",
  auto_instrument=True
)

# SDK imports must come after register() so auto-instrumentation can patch them
from typesafe_sdk import Choice, Noul, TypeSafeClient

client = TypeSafeClient()
response = client.system_one(
  state={"document": "I was charged twice. Please fix this ASAP."},
  questions={
    "billing": Noul(instructions="Is this ticket about billing?"),
    "tone": Choice(
      instructions="What is the customer's tone?",
      criteria={"calm": None, "frustrated": None, "angry": None},
    ),
  },
)`;
}

export function getTypeSafeCodeTypescript({
  projectName,
}: {
  projectName: string;
}): string {
  return `import { register } from "@arizeai/phoenix-otel";
import { TypeSafeInstrumentation } from "@arizeai/openinference-instrumentation-typesafe";
import * as TypeSafe from "@typesafe-ai/sdk";

const provider = register({
  projectName: "${projectName}",
});

const instrumentation = new TypeSafeInstrumentation({ tracerProvider: provider });
instrumentation.manuallyInstrument(TypeSafe);

const client = new TypeSafe.TypeSafeClient();
const response = await client.systemOne({
  state: { document: "I was charged twice. Please fix this ASAP." },
  questions: {
    category: TypeSafe.choice("What is this ticket about?", {
      billing: null,
      technical: null,
      other: null,
    }),
  },
});

// Flush pending traces before the process exits
await provider.forceFlush();`;
}
