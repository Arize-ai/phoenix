// Loads the Claude Code tracing plugin into a Claude Agent SDK session. The
// plugin, not this process, sends the spans to Phoenix: it reads the Phoenix
// connection from the settings file.
// docs:start client
import { query } from "@anthropic-ai/claude-agent-sdk";

const PLUGIN_PATH =
  process.env.CLAUDE_CODE_TRACING_PLUGIN_PATH ??
  "./coding-harness-tracing/claude-code-tracing"; // or your install path
const SETTINGS_PATH =
  process.env.CLAUDE_CODE_SETTINGS_PATH ?? "./settings.local.json";

for await (const message of query({
  prompt: "Your prompt here",
  options: {
    plugins: [{ type: "local", path: PLUGIN_PATH }],
    settings: SETTINGS_PATH,
  },
})) {
  console.log(message);
}
// docs:end client
