import { bot } from "./bot.ts";
import { sql } from "./db.ts";
import { app, drainBackgroundTasks } from "./server.ts";
import { restoreSubscriptions } from "./sessions.ts";

await bot.initialize();
await restoreSubscriptions(bot.getState());

const server = Bun.serve({ port: Number(process.env.PORT ?? 3000), fetch: app.fetch });
console.log(`Foreman listening on ${server.url}`);

async function shutDown(signal: NodeJS.Signals): Promise<void> {
  console.log(`${signal}: finishing in-flight work before exiting`);
  await server.stop();
  await drainBackgroundTasks();
  await bot.shutdown();
  await sql.close();
  process.exit(0);
}

for (const signal of ["SIGTERM", "SIGINT"] as const) process.once(signal, () => void shutDown(signal));
