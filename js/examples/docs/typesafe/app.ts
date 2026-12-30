import * as TypeSafe from "@typesafe-ai/sdk";

import { instrumentation, provider } from "./instrumentation.js";

instrumentation.manuallyInstrument(TypeSafe);
const { TypeSafeClient, choice } = TypeSafe;

const client = new TypeSafeClient();

try {
  const { data, requestId } = await client
    .systemOne({
      state: { document: "I was charged twice. Please fix this ASAP." },
      questions: {
        category: choice("What is this ticket about?", {
          billing: null,
          technical: null,
          other: null,
        }),
      },
    })
    .withResponse();
  console.log(data.answers.category, requestId);
} finally {
  await provider.shutdown();
}
