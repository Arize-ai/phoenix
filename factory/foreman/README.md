# Foreman

A chat bot that gives each Slack, GitHub or Linear thread its own Claude Managed Agents session.
It runs on Bun in a distroless container on our own infrastructure, with `Bun.SQL` as the Postgres client.

When someone mentions the bot, it subscribes to that thread. From then on, every message in the
thread is sent to the thread's agent session. The agent decides whether to answer. When it
answers, it calls the `reply` tool. Managed Agents then sends a webhook, and the bot posts the
reply and returns the tool result.

The `sessions` table maps each thread ID to its agent session ID. The Chat SDK's Postgres state
adapter keeps thread subscriptions, locks and queues in `chat_state_*` tables in the same database.
The migrations create all of these tables. The adapter runs with `autoCreateSchema: false`, so the
service never changes the schema.

## Layout

| Path | What it is |
| --- | --- |
| `src/main.ts` | Starts `Bun.serve` and, on `SIGTERM`, finishes in-flight webhook work before exiting |
| `src/server.ts` | Hono routes: `/webhooks/{slack,github,linear}`, `/webhooks/anthropic`, `/healthz`, `/readyz` |
| `src/bot.ts` | Chat SDK setup; each platform is enabled only when its credentials are set |
| `src/agent.ts` | Creates sessions, forwards messages, settles `reply` calls and approval pauses |
| `src/sessions.ts` | Raw SQL for the `sessions` table, type-checked by SafeQL |
| `db/migrations/` | dbmate migrations in raw SQL, for `sessions` and the Chat SDK's tables |
| `agents/foreman/` | The agent and environment, applied by Factory Sync with the rest of `factory/` |

## Development

```sh
bun install
bun run typecheck
bun run lint          # SafeQL checks each query against a throwaway, migrated Postgres
bun run start         # serves on PORT (default 3000)
```

`scripts/with-temp-db.sh` starts a temporary Postgres with `initdb`, runs the migrations, and then
runs the given command against it. If `DATABASE_URL` is already set, as in CI, it uses that
database instead.

Pull requests that change the migrations get a Foreman schema comment with the database diff and a
link to download the interactive view. CI builds the schema from a throwaway Postgres migrated to
each commit, so no generated schema files are checked in.

## Deploying

The [Factory Foreman workflow](../../.github/workflows/factory-foreman.yml) checks each change and,
on a merge to `main`, builds two images from the [Dockerfile](Dockerfile) and publishes both, tagged
with the commit SHA:

| Image | Target | What it runs |
| --- | --- | --- |
| `ghcr.io/arize-ai/phoenix-factory-foreman` | `service` | Foreman on distroless Bun |
| `ghcr.io/arize-ai/phoenix-factory-foreman-migrate` | `migrate` | `dbmate migrate` on the migrations |

Deploy both images from the same commit, pinned by digest, so a rollout names exactly the code and
schema it runs.

1. Run the migration image as an init container before the service starts. Give it
   `DATABASE_URL` for a role that owns the schema, on a direct (unpooled) connection. It waits for
   the database to accept connections, applies pending migrations, and exits.
2. Run the service image with the variables in `.env.example`. Its `DATABASE_URL` needs only
   read and write access to the tables and use of their sequences, not schema ownership. On
   startup the Chat SDK adapter checks those privileges and fails if any are missing. The agent
   and environment live in the factory's Managed Agents workspace, so `ANTHROPIC_API_KEY` is a key
   for that workspace, and `FOREMAN_AGENT_ID` and `FOREMAN_ENVIRONMENT_ID` come from
   `claude-lock.json` on the `factory-state` branch.
3. Probe `/healthz` for liveness (the process is up) and `/readyz` for readiness (it can reach
   Postgres). Send `SIGTERM` to stop it; it stops accepting requests, finishes the webhook work it
   has started, and exits.
4. Register the webhooks at the service's public URL:
   - Managed Agents (Console → Manage → Webhooks): `/webhooks/anthropic`, subscribed to
     `session.status_idled`. Copy its signing secret into `ANTHROPIC_WEBHOOK_SIGNING_KEY`.
   - Slack (Event Subscriptions): `/webhooks/slack`
   - GitHub App: `/webhooks/github`
   - Linear: `/webhooks/linear`
