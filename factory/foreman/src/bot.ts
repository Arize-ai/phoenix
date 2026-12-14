import { createGitHubAdapter } from "@chat-adapter/github";
import { createLinearAdapter } from "@chat-adapter/linear";
import { createSlackAdapter } from "@chat-adapter/slack";
import { createPostgresState } from "@chat-adapter/state-pg";
import { Chat, type Adapter } from "chat";

const env = process.env;

const platforms = {
  slack: { configured: Boolean(env.SLACK_BOT_TOKEN), create: createSlackAdapter },
  github: { configured: Boolean(env.GITHUB_APP_ID || env.GITHUB_TOKEN), create: createGitHubAdapter },
  linear: { configured: Boolean(env.LINEAR_API_KEY || env.LINEAR_ACCESS_TOKEN), create: createLinearAdapter },
};

function configuredAdapters(): Record<string, Adapter> {
  const adapters: Record<string, Adapter> = {};
  for (const [name, platform] of Object.entries(platforms)) {
    if (!platform.configured) {
      console.log(`${name}: disabled, no credentials set`);
      continue;
    }
    try {
      adapters[name] = platform.create();
    } catch (error) {
      console.warn(`${name}: disabled, ${error instanceof Error ? error.message : error}`);
    }
  }
  return adapters;
}

export const bot = new Chat({
  userName: env.FOREMAN_BOT_USERNAME ?? "foreman",
  adapters: configuredAdapters(),
  state: createPostgresState({ url: env.DATABASE_URL, autoCreateSchema: false }),
  concurrency: "queue",
});
