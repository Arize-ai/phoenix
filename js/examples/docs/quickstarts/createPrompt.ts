// Create a prompt with prompt metadata and prompt version metadata.

// docs:start create
import { createPrompt, promptVersion } from "@arizeai/phoenix-client/prompts";

const promptTemplate = `
You're an expert educator in {{ topic }}. Summarize the following article
in a few concise bullet points that are easy for beginners to understand.

{{ article }}
`;

await createPrompt({
  name: "article-bullet-summarizer",
  metadata: { team: "docs", use_case: "article-summary" },
  version: promptVersion({
    modelProvider: "OPENAI",
    modelName: "gpt-5.6-terra",
    metadata: { agent: "support", dependencies: ["retriever"] },
    template: [
      {
        role: "user",
        content: promptTemplate,
      },
    ],
  }),
});
// docs:end create
