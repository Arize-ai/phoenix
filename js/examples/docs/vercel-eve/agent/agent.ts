import { openai } from "@ai-sdk/openai";
import { defineAgent } from "eve";

export default defineAgent({
  // A direct provider model, so the agent runs with OPENAI_API_KEY alone.
  // A gateway model ID string, such as "openai/gpt-4o-mini", routes through
  // the Vercel AI Gateway instead.
  model: openai("gpt-4o-mini"),
});
