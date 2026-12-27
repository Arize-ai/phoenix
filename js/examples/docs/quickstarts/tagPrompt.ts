// Tag a prompt version and get the version by its tag.

// docs:start tag
import { getPrompt, upsertPromptVersionTag } from "@arizeai/phoenix-client/prompts";

// Create or move a tag on a prompt version
await upsertPromptVersionTag({
  prompt: { versionId: "version-123" },
  name: "production",
  description: "Ready for production environment",
});

// Get a prompt version by tag
const prompt = await getPrompt({
  prompt: { name: "my-prompt", tag: "production" },
});
// docs:end tag

console.log(prompt);
