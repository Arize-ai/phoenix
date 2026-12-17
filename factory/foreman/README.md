# Foreman

Mention Foreman in Slack, GitHub, or Linear to start a Claude Managed Agents session for that thread.

## Run locally

Install Bun and PostgreSQL. Copy [.env.example](.env.example) to `.env` and configure a local database and credentials.

```sh
bun install
bun run db:migrate
bun run start
```

Run `bun run typecheck`, `bun run lint`, and `bun run test`. Lint and tests migrate `DATABASE_URL` if set.

Pull requests that change the migrations get a Foreman schema comment with the database diff, a
link to download the interactive view, and the view in the pull request's Artifacts tab. CI builds the schema from a throwaway Postgres migrated to
each commit, so no generated schema files are checked in.

## Deploy

Run the [migration image](Dockerfile) first, then one service instance. Locks and queues live in memory.
Use `/healthz` and `/readyz` for probes.

Send Anthropic’s `session.status_idled` events to `/webhooks/anthropic` and platform events to
`/webhooks/slack`, `/webhooks/github`, or `/webhooks/linear`.
