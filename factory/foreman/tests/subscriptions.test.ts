import { createMemoryState } from "@chat-adapter/state-memory";
import { expect, test } from "bun:test";
import { sql } from "../src/db.ts";
import { insertSession, restoreSubscriptions } from "../src/sessions.ts";

test("a fresh adapter follows every saved thread and ignores unknown threads", async () => {
  const firstThread = crypto.randomUUID();
  const secondThread = crypto.randomUUID();
  const state = createMemoryState();
  await state.connect();
  try {
    await insertSession(firstThread, crypto.randomUUID());
    await insertSession(secondThread, crypto.randomUUID());

    await restoreSubscriptions(state);

    expect(await state.isSubscribed(firstThread)).toBe(true);
    expect(await state.isSubscribed(secondThread)).toBe(true);
    expect(await state.isSubscribed(crypto.randomUUID())).toBe(false);
  } finally {
    await state.disconnect();
    await sql`DELETE FROM sessions WHERE thread_id IN (${firstThread}, ${secondThread})`;
  }
});
