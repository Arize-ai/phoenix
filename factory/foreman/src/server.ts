import { Hono } from "hono";
import { anthropic, forwardToAgent, settlePendingReplies } from "./agent.ts";
import { bot } from "./bot.ts";
import { sql } from "./db.ts";

bot.onNewMention(async (thread, message) => {
  await thread.subscribe();
  await forwardToAgent(thread.id, [message]);
});

bot.onSubscribedMessage(async (thread, message, context) => {
  await forwardToAgent(thread.id, [...(context?.skipped ?? []), message]);
});

// Platforms expect a webhook answered within seconds, so the Chat SDK finishes its work after the
// response. Shutdown waits for that work so a deploy does not drop a message mid-flight.
const backgroundTasks = new Set<Promise<unknown>>();

function runInBackground({ task, label }: { task: Promise<unknown>; label: string }): void {
  const tracked = task
    .catch((error: unknown) => console.error(`${label} failed`, error))
    .finally(() => backgroundTasks.delete(tracked));
  backgroundTasks.add(tracked);
}

export async function drainBackgroundTasks(): Promise<void> {
  while (backgroundTasks.size > 0) await Promise.all(backgroundTasks);
}

export const app = new Hono();

app.get("/healthz", (c) => c.text("ok"));

app.get("/readyz", async (c) => {
  try {
    await bot.initialize();
    await sql<{ ok: number }[]>`SELECT 1 AS ok`;
  } catch (error) {
    console.error("readyz: database unreachable", error);
    return c.text("database unreachable", 503);
  }
  return c.text("ok");
});

app.post("/webhooks/anthropic", async (c) => {
  const body = await c.req.text();
  let event;
  try {
    event = anthropic.beta.webhooks.unwrap(body, { headers: c.req.header() });
  } catch {
    return c.text("invalid signature", 400);
  }
  if (event.data.type === "session.status_idled") {
    await bot.initialize();
    await settlePendingReplies(event.data.id);
  }
  return c.body(null, 204);
});

app.post("/webhooks/:platform", async (c) => {
  const platform = c.req.param("platform");
  const handler = bot.webhooks[platform as keyof typeof bot.webhooks];
  if (!handler) return c.text("unknown platform", 404);
  return handler(c.req.raw, {
    waitUntil: (task) => runInBackground({ task, label: `${platform} webhook task` }),
  });
});
