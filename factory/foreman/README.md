# Foreman

Mention Foreman in Slack, GitHub, or Linear to start a Claude Managed Agents session.
Foreman forwards follow-up messages to the same session and posts replies in the thread.
On startup, it restores thread subscriptions from the Postgres `sessions` table.

## Local development

Install Bun and PostgreSQL, then run the checks from this directory.

```sh
bun install
bun run typecheck
bun run lint
bun run test
```

Lint and tests start a temporary Postgres instance unless `DATABASE_URL` is set.
If set, they apply migrations to that database. Use a disposable database.

To run Foreman, copy [.env.example](.env.example) to `.env` and fill in the credentials
for the platforms you want to enable. Run `bun run db:migrate`, then `bun run start`.
The default port is 3000.

## Deployment

**Run one instance, even during rollouts.** Locks and queues live in memory.
A crash loses queued messages. Send `SIGTERM` to finish in-flight work before shutdown.

The [build workflow](../../.github/workflows/factory-foreman.yml) publishes both images
on merges to `main`. Pin both by digest from the same commit.

1. Run `ghcr.io/arize-ai/phoenix-factory-foreman-migrate` as an init container.
   Use a direct database connection as the schema owner.
2. Start `ghcr.io/arize-ai/phoenix-factory-foreman` with the variables in [.env.example](.env.example).
   The service needs only `SELECT` and `INSERT` on `sessions`.
3. Probe `/healthz` for liveness and `/readyz` for database connectivity.

## Webhooks

Register these paths on Foreman’s public URL for the platforms you use.

- **Anthropic** — Subscribe `/webhooks/anthropic` to `session.status_idled` and save the
  signing secret as `ANTHROPIC_WEBHOOK_SIGNING_KEY`.
- **Slack** — Set the Event Subscriptions request URL to `/webhooks/slack`.
- **GitHub App** — Use `/webhooks/github`.
- **Linear** — Use `/webhooks/linear`.
