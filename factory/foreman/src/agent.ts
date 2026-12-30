import { Anthropic, BadRequestError } from "@anthropic-ai/sdk";
import type { BetaManagedAgentsSessionEvent } from "@anthropic-ai/sdk/resources/beta/sessions/events";
import type { Message } from "chat";
import { bot } from "./bot.ts";
import { findAgentSessionId, findThreadId, insertSession, withSessionLock } from "./sessions.ts";

const REPLY_TOOL = "reply";

export const anthropic = new Anthropic();

function requireEnv(name: string): string {
  const value = process.env[name];
  if (value === undefined || value === "") throw new Error(`Set ${name}.`);
  return value;
}

const agentId = requireEnv("FOREMAN_AGENT_ID");
const environmentId = requireEnv("FOREMAN_ENVIRONMENT_ID");

export async function forwardToAgent(threadId: string, messages: Message[]): Promise<void> {
  const agentSessionId = (await findAgentSessionId(threadId)) ?? (await startSession(threadId));
  const events = messages.map((message) => ({
    type: "user.message" as const,
    content: [{ type: "text" as const, text: describe(message) }],
  }));
  try {
    await anthropic.beta.sessions.events.send(agentSessionId, { events });
  } catch (error) {
    // A session waiting on a reply tool result rejects new messages, so settle it and retry once.
    if (!(error instanceof BadRequestError)) throw error;
    await settlePendingReplies(agentSessionId);
    await anthropic.beta.sessions.events.send(agentSessionId, { events });
  }
}

async function startSession(threadId: string): Promise<string> {
  const session = await anthropic.beta.sessions.create({
    agent: agentId,
    environment_id: environmentId,
    title: threadId,
  });
  await insertSession(threadId, session.id);
  return session.id;
}

function describe(message: Message): string {
  const { fullName, userName, userId } = message.author;
  return `From ${fullName === "" ? userName : fullName} (${userId}) in ${message.threadId}:\n\n${message.text}`;
}

export async function settlePendingReplies(agentSessionId: string): Promise<void> {
  const threadId = await findThreadId(agentSessionId);
  if (threadId === undefined || threadId === "") return;

  await withSessionLock(agentSessionId, async () => {
    for (const event of await pendingActions(agentSessionId)) {
      if (event.type === "agent.custom_tool_use") {
        const result = await runCustomTool(threadId, event.name, event.input);
        await anthropic.beta.sessions.events.send(agentSessionId, {
          events: [
            {
              type: "user.custom_tool_result",
              custom_tool_use_id: event.id,
              content: [{ type: "text", text: result.text }],
              is_error: result.isError,
            },
          ],
        });
      } else {
        // Nobody watches these sessions, so a call that pauses for approval is denied.
        await anthropic.beta.sessions.events.send(agentSessionId, {
          events: [
            {
              type: "user.tool_confirmation",
              tool_use_id: event.id,
              result: "deny",
              deny_message: "Foreman runs unattended and cannot approve this call.",
            },
          ],
        });
      }
    }
  });
}

type PendingAction = Extract<
  BetaManagedAgentsSessionEvent,
  { type: "agent.custom_tool_use" | "agent.tool_use" | "agent.mcp_tool_use" }
>;

async function pendingActions(agentSessionId: string): Promise<PendingAction[]> {
  const [idle] = (
    await anthropic.beta.sessions.events.list(agentSessionId, {
      types: ["session.status_idle"],
      order: "desc",
      limit: 1,
    })
  ).data;
  if (idle?.type !== "session.status_idle" || idle.stop_reason.type !== "requires_action") return [];
  const waitingOn = new Set(idle.stop_reason.event_ids);

  const settled = new Set<string>();
  for await (const event of anthropic.beta.sessions.events.list(agentSessionId, {
    types: ["user.custom_tool_result", "user.tool_confirmation"],
    order: "desc",
  })) {
    if (event.type === "user.custom_tool_result") settled.add(event.custom_tool_use_id);
    if (event.type === "user.tool_confirmation") settled.add(event.tool_use_id);
  }

  const pending: PendingAction[] = [];
  for await (const event of anthropic.beta.sessions.events.list(agentSessionId, {
    types: ["agent.custom_tool_use", "agent.tool_use", "agent.mcp_tool_use"],
    order: "desc",
  })) {
    if (event.type !== "agent.custom_tool_use" && event.type !== "agent.tool_use" && event.type !== "agent.mcp_tool_use") {
      continue;
    }
    if (waitingOn.has(event.id) && !settled.has(event.id)) pending.push(event);
  }
  return pending.reverse();
}

async function runCustomTool(
  threadId: string,
  name: string,
  input: Record<string, unknown>,
): Promise<{ text: string; isError: boolean }> {
  if (name !== REPLY_TOOL) return { text: `Unknown tool: ${name}`, isError: true };
  const text = input.text;
  if (typeof text !== "string" || text.trim() === "") {
    return { text: "The reply tool needs a non-empty `text` string.", isError: true };
  }
  await bot.thread(threadId).post({ markdown: text });
  return { text: "Posted to the thread.", isError: false };
}
