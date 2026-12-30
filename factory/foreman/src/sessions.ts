import type { StateAdapter } from "chat";
import { sql } from "./db.ts";

export async function findAgentSessionId(threadId: string): Promise<string | undefined> {
  const rows = await sql<{ agent_session_id: string }[]>`
    SELECT agent_session_id FROM sessions WHERE thread_id = ${threadId}
  `;
  return rows[0]?.agent_session_id;
}

export async function insertSession(threadId: string, agentSessionId: string): Promise<void> {
  await sql`
    INSERT INTO sessions (thread_id, agent_session_id)
    VALUES (${threadId}, ${agentSessionId})
  `;
}

export async function findThreadId(agentSessionId: string): Promise<string | undefined> {
  const rows = await sql<{ thread_id: string }[]>`
    SELECT thread_id FROM sessions WHERE agent_session_id = ${agentSessionId}
  `;
  return rows[0]?.thread_id;
}

export async function withSessionLock<T>(agentSessionId: string, work: () => Promise<T>): Promise<T> {
  return sql.begin(async (tx) => {
    await tx`SELECT pg_advisory_xact_lock(hashtext(${agentSessionId}))`;
    return work();
  });
}

export async function restoreSubscriptions(state: StateAdapter): Promise<void> {
  const sessions = await sql<{ thread_id: string }[]>`SELECT thread_id FROM sessions`;
  for (const { thread_id } of sessions) {
    await state.subscribe(thread_id);
  }
}
