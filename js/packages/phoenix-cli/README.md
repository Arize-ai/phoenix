<h1 align="center" style="border-bottom: none">
    <div>
        <a href="https://phoenix.arize.com/?utm_medium=github&utm_content=header_img&utm_campaign=phoenix-cli">
            <picture>
                <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Arize-ai/phoenix-assets/refs/heads/main/logos/Phoenix/phoenix.svg">
                <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/Arize-ai/phoenix-assets/refs/heads/main/logos/Phoenix/phoenix-white.svg">
                <img alt="Arize Phoenix logo" src="https://raw.githubusercontent.com/Arize-ai/phoenix-assets/refs/heads/main/logos/Phoenix/phoenix.svg" width="100" />
            </picture>
        </a>
        <br>
        @arizeai/phoenix-cli
    </div>
</h1>

<p align="center">
    <a href="https://www.npmjs.com/package/@arizeai/phoenix-cli">
        <img src="https://img.shields.io/npm/v/%40arizeai%2Fphoenix-cli" alt="NPM Version">
    </a>
    <a href="https://arize.com/docs/phoenix/">
        <img src="https://img.shields.io/badge/docs-blue?logo=typescript&logoColor=white" alt="Documentation">
    </a>
    <img referrerpolicy="no-referrer-when-downgrade" src="https://static.scarf.sh/a.png?x-pxid=8e8e8b34-7900-43fa-a38f-1f070bd48c64&page=js/packages/phoenix-cli/README.md" />
</p>

A command-line interface for [Arize Phoenix](https://github.com/Arize-ai/phoenix). Fetch traces, inspect datasets, query experiments, and access prompts directly from your terminal—or pipe them into AI coding agents like Claude Code, Cursor, Codex, and Gemini CLI.

## Installation

```bash
npm install -g @arizeai/phoenix-cli
# or run without installing:
npx @arizeai/phoenix-cli

# once installed globally, update in place:
px self update
```

## Configuration

```bash
export PHOENIX_ENDPOINT=http://localhost:6006
export PHOENIX_PROJECT=my-project
export PHOENIX_API_KEY=your-api-key  # if authentication is enabled
```

CLI flags (`--endpoint`, `--project`, `--api-key`) override environment variables. For interactive local use, `px auth login` stores an OAuth session in your active profile; the session acts with the permissions of the user who logged in. API keys take precedence when both are configured.

| Variable                                 | Description                                                                                    |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------- |
| `PHOENIX_ENDPOINT`                       | Phoenix base URL (canonical)                                                                   |
| `PHOENIX_COLLECTOR_ENDPOINT`             | Trace-export base URL, usually the same as `PHOENIX_ENDPOINT`; `px` uses it when that is unset |
| `PHOENIX_HOST`                           | Legacy fallback for the base URL                                                               |
| `PHOENIX_PROJECT`                        | Project name or ID (canonical)                                                                 |
| `PHOENIX_PROJECT_NAME`                   | Project name or ID (alias for above)                                                           |
| `PHOENIX_API_KEY`                        | API key (if auth is enabled)                                                                   |
| `PHOENIX_CLIENT_HEADERS`                 | Custom headers as JSON string                                                                  |
| `PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES` | Enable CLI delete commands when set to `true`                                                  |

Delete commands are disabled by default and require `PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true`.

The CLI also discovers the nearest `.env.phoenix` file at or above the current
working directory. Configuration precedence is: CLI flags, process environment,
active profile, `.env.phoenix`, then built-in defaults. Credentials are resolved
as one group, so a process API key is never combined with file-provided client
headers. If a higher-priority credential is paired with an endpoint from the
file, the CLI warns once and continues. Set
`PHOENIX_DISCOVER_CONFIG=false` to disable discovery.

## Profiles

A profile saves the endpoint, project, API key, and headers for a Phoenix instance under a name like `prod` or `staging`. Activate a profile and every `px` command picks up those settings without re-exporting environment variables. Environment variables and CLI flags still override the active profile, so existing scripts keep working.

```bash
px profile create prod --endpoint https://phoenix.example.com --project main \
                       --api-key sk-xxx --activate
px profile list                # all profiles, kubectl-style "current" column
px profile show                # the active profile (or pass <name>)
px profile use prod            # switch the active profile
px profile edit prod           # open in $EDITOR, validates on save
px profile delete prod         # remove a profile (--yes to skip prompt)
```

Pass `--profile <name>` to `auth login`, `auth logout`, `auth status`, or `setup doctor` to scope a single invocation to a profile other than the active one.

### Editor autocompletion via `$schema`

The CLI writes a `$schema` field automatically the first time it creates
your `settings.json`, so editors like VS Code and JetBrains validate and
autocomplete the file out of the box:

```json
{
  "$schema": "https://raw.githubusercontent.com/Arize-ai/phoenix/main/schemas/phoenix-cli-settings.json",
  "activeProfile": "prod",
  "profiles": { ... }
}
```

If you remove the line by hand, the CLI won't add it back. The schema
lives at `schemas/phoenix-cli-settings.json` in the Phoenix repository
and tracks the published Zod schema. The pointer is currently pinned to
`main`; we'll switch to a SchemaStore entry once registered.

For VS Code project-wide association add to `.vscode/settings.json`:

```json
{
  "json.schemas": [
    {
      "fileMatch": ["settings.json"],
      "url": "https://raw.githubusercontent.com/Arize-ai/phoenix/main/schemas/phoenix-cli-settings.json"
    }
  ]
}
```

## Commands

### `pxi`

Open **PXI** (Phoenix Intelligence), an interactive terminal chat with the Phoenix
agent. It connects to a running Phoenix instance and is the same server-side agent
that powers the in-browser assistant — investigate failing traces, iterate on
prompts, and drive Phoenix from your terminal.

```bash
pxi                                                          # uses PHOENIX_ENDPOINT / PHOENIX_API_KEY
pxi --endpoint http://localhost:6006 --provider OPENAI --model gpt-5.4
npx -y @arizeai/phoenix-cli pxi                              # run without installing
```

`pxi` requires a Phoenix server on version **20.0.0 or newer**. It checks the server
version at startup and exits with an upgrade message against an older server.

Inside the chat, slash commands (`/help`, `/clear`, `/new`, `/temporary`,
`/sessions`, `/model`, `/compact`, `/exit`) are handled locally. See the
[PXI documentation](https://arize.com/docs/phoenix/pxi) for the full flag and
slash-command reference, model setup, and privacy controls.

---

### `px setup`

Wire your app up to Phoenix. Run it from the app root:

```bash
px setup                                          # interactive
px setup --endpoint https://phoenix.example.com   # skip the endpoint prompt
npx -y @arizeai/phoenix-cli setup                 # try without installing
```

Setup saves the connection to a gitignored `.env.phoenix`, then optionally
hands a coding agent (Claude Code, Codex, Cursor, OpenCode) an instrumentation
task and waits until a real trace appears. After that it can point `px` at the
new project and install Phoenix skills so the agent can query what you captured.

Along the way it offers to connect the Phoenix docs MCP server to the agent
doing the hand-off — through the agent's own CLI where it has one (`claude mcp
add`), else its per-project config file (`.cursor/mcp.json`, `opencode.json`).
Taking the offer skips the `.px/docs` download entirely — the agent searches
the docs on demand instead, which is faster to set up and cheaper in tokens.
Any failure falls back to the download. Pass `--docs-mcp` to take the offer
without being asked, `--no-docs-mcp` to never ask.

For CI or agents, pass flags instead of answering prompts:

```bash
# Connection only — write .env.phoenix, no source changes
px setup --no-input --endpoint http://localhost:6006 --project my-app

# Instrument too — requires --agent when there's no TTY to choose one
px setup --no-input --instrument --agent claude --yolo --language python --format raw

# Same, but connect the docs MCP instead of downloading the docs
px setup --no-input --instrument --agent claude --yolo --docs-mcp --format raw
```

A run that instruments is only a success if a trace actually arrived — the
agent's own claim that it finished doesn't count. Every output says so, and so
does the exit code:

| Exit | Meaning                                                              |
| ---- | -------------------------------------------------------------------- |
| `0`  | Verified, registered only, or you chose "verify later" at the prompt |
| `1`  | Unexpected error                                                     |
| `2`  | Cancelled                                                            |
| `3`  | Missing or invalid flags (the error prints the correct invocation)   |
| `4`  | Not authenticated, or the credentials lack permission                |
| `5`  | Could not reach the Phoenix endpoint                                 |
| `6`  | The wait ran out with no trace — tracing is not confirmed working    |

Only a wait that ran out gives `6`. Registering without `--instrument`, and
answering "Finish setup — I'll verify later" at the timeout prompt, both exit
`0` — so `px setup && npm run dev` and `set -e` scripts keep working when you
deliberately defer.

In `--format json|raw`, `verification` is `verified`, `notVerified`, or
`deferred`, and is absent when there was nothing to verify; `tracesVerified` is
the boolean shorthand for `verification == "verified"`. `--format pretty`
prints a `traces:` line. Don't score a run on the hand-off agent's own exit
code — it may edit the app correctly and then exit badly, or exit cleanly
having delivered nothing.

Re-run pieces later with:

```bash
px setup instrument --agent codex   # instrument and verify again
px setup skills                     # install coding-agent skills only
```

#### `px setup mcp`

Register the Phoenix **remote MCP server** (`<endpoint>/mcp`) with a coding
agent, so the agent can search, query, and operate on your Phoenix data. The
endpoint is inferred from `--endpoint`, the active profile, or `PHOENIX_ENDPOINT` —
you never re-type it.

```bash
px setup mcp                        # pick scope (global default) + agent, interactively
px setup mcp --agent codex          # configure one agent
px setup mcp --agent claude --local # write this repo's config (.mcp.json)
```

Supported agents: `claude`, `codex`, `gemini`, `cursor`, `opencode`, `vscode`.
Where an agent ships an `mcp add` (Claude, Codex, Gemini, VS Code global) the
CLI drives it; the rest get a merge into their config file (`~/.cursor/mcp.json`,
`~/.config/opencode/opencode.json`, `.vscode/mcp.json`). Scope is `--global`
(user-wide, the default) or `--local` (this repo — Codex is global-only).

Auth defaults to **OAuth**: the config is URL-only and the agent opens Phoenix's
browser login on first use. For headless clients, pass an API-key bearer header
with `--header` (repeatable):

```bash
px setup mcp --agent codex --no-input --format raw
px setup mcp --agent claude --header 'Authorization: Bearer ${PHOENIX_API_KEY}'
```

#### `px setup doctor`

Diagnose why `px` cannot work with your Phoenix server. Four checks run in
order, each reporting pass, fail, or skip with a fix hint: **config** (the
settings file parses, the `--profile` exists, the endpoint is a valid URL),
**connectivity** (the server responds), **version** (the server answers as
Phoenix and reports its version), and **auth** (credentials are accepted, or the
server allows anonymous access). Once config, connectivity, or version fails,
the later checks are skipped, so the first failure is the one to fix.

```bash
px setup doctor
px setup doctor --profile staging
px setup doctor --format raw        # {"checks":[{"name","status","message","fix"?}]}
```

```
✓ config        Using http://localhost:6006
✗ connectivity  Could not reach http://localhost:6006: TypeError: fetch failed
    fix: Start the Phoenix server, or point px at it with --endpoint or PHOENIX_ENDPOINT
- version       Skipped: connectivity check failed
- auth          Skipped: connectivity check failed
```

The exit code reflects the first failure: `3` invalid config, `5` server
unreachable or not Phoenix, `4` credentials missing or rejected, `1` anything
else, and `0` when nothing failed.

---

### `px self update`

Check the npm registry for the latest CLI release and update the installed
global CLI in place when a newer version is available.

```bash
px self update          # show current/latest and update if needed
px self update --check  # show current/latest without installing
```

Automatic updates are supported for global `npm`, `pnpm`, `bun`, and standard
`deno install -g` wrapper installs.

### `px trace list [directory]`

Fetch recent traces from the configured project. All output is JSON. With
`--format json` or `raw`, no matching traces prints `[]`.

```bash
px trace list --limit 10                          # stdout (pretty)
px trace list --format raw --no-progress | jq    # pipe-friendly compact JSON
px trace list ./my-traces --limit 50             # save as JSON files to directory
px trace list --last-n-minutes 60 --limit 20     # filter by time window
px trace list --since 2026-01-13T10:00:00Z       # since ISO timestamp
px trace list --since 2026-01-13T10:00:00Z --until 2026-01-14T10:00:00Z # time range
px trace list --error --last-n-minutes 60        # only traces with an ERROR span
px trace list --no-error --limit 20              # only traces with no ERROR spans
```

| Option                      | Description                                                  | Default  |
| --------------------------- | ------------------------------------------------------------ | -------- |
| `[directory]`               | Save traces as JSON files to directory                       | stdout   |
| `-n, --limit <number>`      | Number of traces (newest first)                              | 10       |
| `--last-n-minutes <number>` | Only traces from the last N minutes                          | —        |
| `--since <timestamp>`       | Traces since ISO timestamp                                   | —        |
| `--until <timestamp>`       | Traces whose spans started before ISO timestamp (exclusive)  | —        |
| `--error`                   | Only traces with at least one ERROR span (server >= 20.12.0) | —        |
| `--no-error`                | Only traces with no ERROR spans (server >= 20.12.0)          | —        |
| `--format <format>`         | `pretty`, `json`, or `raw`                                   | `pretty` |
| `--no-progress`             | Suppress progress output                                     | —        |
| `--include-annotations`     | Include trace and span annotations                           | —        |
| `--include-notes`           | Include trace and span notes                                 | —        |

```bash
# Find ERROR traces (filtered on the server; Phoenix >= 20.12.0)
px trace list --error --limit 50 --format raw --no-progress | jq .

# Sort by duration, take top 5 slowest
px trace list --limit 20 --format raw --no-progress | jq 'sort_by(-.duration) | .[0:5]'

# Extract LLM model names used
px trace list --limit 50 --format raw --no-progress | \
  jq -r '.[].spans[] | select(.span_kind == "LLM") | .attributes["llm.model_name"]' | sort -u
```

---

### `px trace get <trace-id>`

Fetch a single trace by ID.

```bash
px trace get abc123def456
px trace get abc123def456 --format raw | jq '.spans[] | select(.status_code != "OK")'
px trace get abc123def456 --file trace.json
px trace get abc123def456 --include-notes --format raw | jq '{traceNotes: .notes, spanNotes: [.spans[].notes]}'
```

---

### `px trace annotate <trace-id>`

Create or update a human trace annotation by OpenTelemetry trace ID.

```bash
px trace annotate abc123def456 --name reviewer --label pass
px trace annotate abc123def456 --name reviewer --score 0.9 --format raw --no-progress
px trace annotate abc123def456 --name evaluator --label pass --annotator-kind LLM
px trace annotate abc123def456 --name reviewer --explanation "needs follow-up"
```

---

### `px trace add-note <trace-id>`

Add a note to a trace by OpenTelemetry trace ID.

```bash
px trace add-note abc123def456 --text "needs follow-up"
px trace add-note abc123def456 --text "agent triage complete" --format raw --no-progress
```

---

### `px trace-annotations delete`

Delete trace annotations for the configured project. Requires `--all` (delete every matching row) **or** both `--start-time` and `--end-time` to bound the delete to a `[start_time, end_time)` window — `--name`, `--identifier`, and `--annotator-kind` are narrowing filters and never authorize the request on their own. Deletes are disabled by default; set `PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true` first.

```bash
px trace-annotations delete --identifier "$PHOENIX_CODING_IDENTIFIER" --all -y
px trace-annotations delete --identifier "$PHOENIX_CODING_IDENTIFIER" --all -y --format raw --no-progress
px trace-annotations delete --start-time 2026-01-01T00:00:00Z --end-time 2026-01-02T00:00:00Z -y
```

Output (json/raw): `{ deleted: true, target: "trace", filter: { identifier?, name?, annotator_kind?, start_time?, end_time?, all? } }`.

---

### `px span list [file]`

Fetch spans for the configured project with filtering options. Output is JSON.

```bash
px span list --limit 50                                    # stdout (pretty)
px span list --span-kind LLM --limit 20                    # only LLM spans
px span list --status-code ERROR --format raw --no-progress # pipe-friendly error spans
px span list --name chat_completion --trace-id abc123       # filter by name and trace
px span list --span-id abc123 def456                        # fetch specific spans by ID
px span list --parent-id null                               # root spans only
px span list spans.json --limit 100 --include-annotations   # save to file with annotations
px span list --last-n-minutes 30 --span-kind TOOL RETRIEVER # multiple span kinds
px span list --since 2026-07-01T00:00:00Z --until 2026-07-02T00:00:00Z # time range
```

| Option                      | Description                                                                                                                                  | Default  |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| `[file]`                    | Save spans as JSON to file                                                                                                                   | stdout   |
| `-n, --limit <number>`      | Maximum number of spans (newest first)                                                                                                       | `100`    |
| `--last-n-minutes <number>` | Only spans from the last N minutes                                                                                                           | —        |
| `--since <timestamp>`       | Spans since ISO timestamp                                                                                                                    | —        |
| `--until <timestamp>`       | Spans started before ISO timestamp (exclusive)                                                                                               | —        |
| `--span-kind <kinds...>`    | Filter by span kind (`LLM`, `CHAIN`, `TOOL`, `RETRIEVER`, `EMBEDDING`, `AGENT`, `RERANKER`, `GUARDRAIL`, `EVALUATOR`, `DECISION`, `UNKNOWN`) | —        |
| `--status-code <codes...>`  | Filter by status code (`OK`, `ERROR`, `UNSET`)                                                                                               | —        |
| `--name <names...>`         | Filter by span name(s)                                                                                                                       | —        |
| `--trace-id <ids...>`       | Filter by trace ID(s)                                                                                                                        | —        |
| `--span-id <ids...>`        | Filter by OpenTelemetry span ID(s). Requires Phoenix server >= 19.6.0.                                                                       | —        |
| `--parent-id <id>`          | Filter by parent span ID (use `"null"` for root spans only)                                                                                  | —        |
| `--include-annotations`     | Include span annotations in the output                                                                                                       | —        |
| `--include-notes`           | Include span notes in the output                                                                                                             | —        |
| `--format <format>`         | `pretty`, `json`, or `raw`                                                                                                                   | `pretty` |
| `--no-progress`             | Suppress progress output                                                                                                                     | —        |

```bash
# Find all ERROR spans
px span list --status-code ERROR --format raw --no-progress | jq '.[] | {name, status_code}'

# Get LLM spans with token counts
px span list --span-kind LLM --format raw --no-progress | \
  jq '.[] | {name, model: .attributes["llm.model_name"], tokens: (.attributes["llm.token_count.prompt"] + .attributes["llm.token_count.completion"])}'

# Root spans only, sorted by name
px span list --parent-id null --format raw --no-progress | jq 'sort_by(.name)'
```

---

### `px span annotate <span-id>`

Create or update a human span annotation by OpenTelemetry span ID.

```bash
px span annotate 7e2f08cb43bbf521 --name reviewer --label pass
px span annotate 7e2f08cb43bbf521 --name reviewer --score 0.9 --format raw --no-progress
px span annotate 7e2f08cb43bbf521 --name checker --score 1 --annotator-kind CODE
px span annotate 7e2f08cb43bbf521 --name reviewer --explanation "looks good"
```

---

### `px span add-note <span-id>`

Add a note to a span by OpenTelemetry span ID.

```bash
px span add-note 7e2f08cb43bbf521 --text "double-check tool output"
px span add-note 7e2f08cb43bbf521 --text "verified by agent" --format raw --no-progress
```

---

### `px span-annotations delete`

Delete span annotations for the configured project. Same authorization gate as `px trace-annotations delete` — requires `--all` or both `--start-time` and `--end-time`.

```bash
px span-annotations delete --identifier "$PHOENIX_CODING_IDENTIFIER" --all -y
```

---

### `px dataset list`

List all datasets.

```bash
px dataset list --format raw --no-progress | jq '.[].name'
```

---

### `px dataset get <dataset-identifier>`

Fetch examples from a dataset.

```bash
px dataset get my-dataset --format raw | jq '.examples[].input'
px dataset get my-dataset --split train --split test
px dataset get my-dataset --version <version-id>
px dataset get my-dataset --file dataset.json
```

Use `px dataset-versions list <dataset-identifier>` to discover version IDs for
`--version`.

---

### `px dataset upload <file>`

Create a dataset from a CSV, JSONL, JSON, or Arrow file. With `--append`, add
the examples to the dataset named by `--name`, creating it if needed. Rows
identical to examples already in the dataset are skipped, so appending an
unchanged file creates nothing, and the output says so. A file with no rows is
refused instead of creating an empty dataset. The format is detected from the
extension; use `--file-format` to override it. A `.json` file must contain an
array of row objects, and an `.arrow` file must be in the Arrow IPC stream
format. Progress output shows the row count and file size before the upload and
the elapsed time after it.

```bash
px dataset upload examples.csv --name qa --input-keys question --output-keys answer
px dataset upload more.jsonl --name qa --input-keys question --output-keys answer --append
px dataset upload rows.json --name qa --input-keys question --input-keys context --metadata-keys source --format raw --no-progress | jq .dataset_id
```

---

### `px dataset-versions list <dataset-identifier>`

List all versions of a dataset by name or ID, newest first. The table shows each
version's ID, description, and creation date in local date/time formatting. A
dataset that has no versions yet prints `No dataset versions found`.

```bash
px dataset-versions list my-dataset
px dataset-versions list my-dataset --limit 10 --format json
px dataset-versions list my-dataset --format raw --no-progress | jq '.[].version_id'
```

Without `--limit`, fetches all pages. JSON and raw output contain an array of full
version objects, including `metadata`, and preserve the original timestamp string.

| Option              | Description                         | Default             |
| ------------------- | ----------------------------------- | ------------------- |
| `--limit <number>`  | Maximum number of versions to fetch | All versions        |
| `--format <format>` | `pretty`, `json`, or `raw`          | `pretty`            |
| `--endpoint <url>`  | Phoenix API endpoint                | Configured endpoint |
| `--api-key <key>`   | Phoenix API key                     | Configured API key  |
| `--no-progress`     | Suppress progress output            | Progress enabled    |

---

### `px dataset export <dataset-identifier>`

Export a dataset's examples as the file Phoenix renders for them. The identifier is a dataset name or its ID as shown in the UI. Output goes to stdout unless `--output` names a file.

```bash
px dataset export my-dataset                              # JSONL to stdout
px dataset export my-dataset --format csv --output data.csv
px dataset export my-dataset --format openai-ft           # OpenAI fine-tuning JSONL
px dataset export my-dataset --format openai-evals --version <version-id>
px dataset export RGF0YXNldDox --no-progress | head -5    # by ID, piped
```

| Option              | Description                                              | Default             |
| ------------------- | -------------------------------------------------------- | ------------------- |
| `--format <format>` | `csv`, `jsonl`, `openai-evals`, or `openai-ft`           | `jsonl`             |
| `--output <path>`   | Write the export to a file; `-` writes to stdout         | stdout              |
| `--version <id>`    | Export a specific version; it must belong to the dataset | Latest version      |
| `--endpoint <url>`  | Phoenix API endpoint                                     | Configured endpoint |
| `--api-key <key>`   | Phoenix API key                                          | Configured API key  |
| `--no-progress`     | Suppress progress output                                 | Progress enabled    |

The body is written exactly as the server returns it, so `> data.csv` and `--output data.csv` produce the same file. CSV columns are `id`, `node_id`, `input.*`, `output.*`, and `metadata.*`, plus `splits` when the dataset has splits. To copy a dataset, upload the export again and name its own columns (here a dataset with a `question` input, an `answer` output, and a `source` metadata field):

```bash
px dataset export my-dataset --format csv --output data.csv
px dataset upload data.csv --name my-dataset-copy \
  --input-keys input.question --output-keys output.answer \
  --metadata-keys metadata.source --split-key splits
```

Leave out `--split-key splits` when the dataset has no splits. Columns you do not name are not copied.

---

### `px dataset-labels list|add|remove|replace --dataset <name-or-id>`

Manage assignments of existing labels to a dataset. These commands require Phoenix server 17.16.0 or later.
They accept dataset names or GlobalIDs directly. Label arguments must be label GlobalIDs.
Removing an assignment preserves the global label and the dataset.

Find label GlobalIDs with `GET /v1/dataset_labels`, or use the CLI's authenticated GraphQL command:

```bash
px api graphql '{ datasetLabels(first: 50) { edges { node { id name } } pageInfo { hasNextPage endCursor } } }'
```

Use the returned `node.id` values with `--label`. If `hasNextPage` is true, repeat the query with `after: "<endCursor>"`.

```bash
px dataset-labels list --dataset my-dataset
px dataset-labels add --dataset my-dataset --label RGF0YXNldExhYmVsOjE=
px dataset-labels remove --dataset my-dataset --label RGF0YXNldExhYmVsOjE=
px dataset-labels replace --dataset my-dataset --label RGF0YXNldExhYmVsOjE= --label RGF0YXNldExhYmVsOjI=
px dataset-labels replace --dataset my-dataset --clear
px dataset-labels list --dataset my-dataset --format raw --no-progress | jq '.[].name'
```

Adding an assigned label or removing an unassigned label succeeds without changing the assignment set.
Replacement sets the complete assignment set. Provide one or more `--label` flags, or use `--clear` to remove all assignments.
The command rejects `--clear` combined with `--label` and replacement without either option.

All four commands support `--format pretty|json|raw`, `--endpoint`, `--api-key`, and `--no-progress`.
Pretty output shows a label table. JSON/raw output returns a label array for list/replace and one label object for add.
Remove returns `{ "dataset_identifier": "...", "label_id": "..." }` to acknowledge the request because its API response has no body.
Errors go to stderr, with structured JSON in json/raw mode and the CLI's semantic exit codes.
HTTP error messages include the server's JSON or plain-text detail when available, so callers can identify the invalid dataset or label.

---

### `px dataset evaluator list <dataset-identifier>`

List the evaluators bound to a dataset. Requires Phoenix server >= 23.0.0.

```bash
px dataset evaluator list golden-questions
px dataset evaluator list golden-questions --format raw --no-progress | jq -r '.[].id'
```

---

### `px dataset evaluator get <dataset-evaluator-id>`

Show a single binding. Output is a single record.

```bash
px dataset evaluator get RGF0YXNldEV2YWx1YXRvcjox --format json
```

---

### `px dataset evaluator create <dataset-identifier>`

Bind an existing evaluator definition to a dataset. A binding registers the evaluator to run against the dataset's experiments; it does not run an experiment. Create LLM and code definitions with `px evaluator create` first, or bind a built-in evaluator by ID; one definition can back many bindings. A name the dataset already uses is refused with a conflict whose envelope carries `existing_id`.

```bash
px dataset evaluator create golden-questions --name exact-match --evaluator-id Q29kZUV2YWx1YXRvcjoy --input-mapping '{"literal_mapping":{},"path_mapping":{"output":"output"}}'
```

| Option                    | Description                                                                                                        | Default  |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------ | -------- |
| `--name <name>`           | Binding name, unique within the dataset (required)                                                                 | —        |
| `--input-mapping <json>`  | JSON object with `literal_mapping` and `path_mapping` (required)                                                   | —        |
| `--evaluator-id <id>`     | The LLM, code, or built-in evaluator to bind (required)                                                            | —        |
| `--description <text>`    | Description override for this binding                                                                              | —        |
| `--output-configs <json>` | JSON array of at least one output configuration that overrides the definition's (LLM evaluators: categorical only) | —        |
| `--format <format>`       | `pretty`, `json`, or `raw`                                                                                         | `pretty` |

---

### `px dataset evaluator update <dataset-evaluator-id>`

Update a binding. Only the flags you pass are sent; omitted fields keep their values.

```bash
px dataset evaluator update RGF0YXNldEV2YWx1YXRvcjox --description "Runs against the nightly golden set"
px dataset evaluator update RGF0YXNldEV2YWx1YXRvcjox --input-mapping '{"literal_mapping":{},"path_mapping":{"output":"output.text"}}'
```

Accepts `--name`, `--description`, `--input-mapping`, and `--output-configs` as in `create`. `--inherit-description` and `--inherit-output-configs` drop the binding's overrides so it inherits the shared definition's values again.

---

### `px dataset evaluator delete <dataset-evaluator-id...>`

Delete one or more bindings and their trace projects and recorded traces. Evaluator definitions and prompts are kept. Several IDs need `--dataset` and are deleted in one transaction. Requires `PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true`.

```bash
px dataset evaluator delete RGF0YXNldEV2YWx1YXRvcjox --yes
px dataset evaluator delete RGF0YXNldEV2YWx1YXRvcjox RGF0YXNldEV2YWx1YXRvcjoy --dataset golden-questions --yes
```

| Option                           | Description                                                   | Default  |
| -------------------------------- | ------------------------------------------------------------- | -------- |
| `--dataset <dataset-identifier>` | Dataset the bindings belong to; required for more than one ID | —        |
| `--format <format>`              | Output format for a refusal: `pretty`, `json`, or `raw`       | `pretty` |
| `-y, --yes`                      | Skip the confirmation prompt                                  | —        |

---

### `px experiment list --dataset <name-or-id>`

List experiments for a dataset.

```bash
px experiment list --dataset my-dataset --format raw --no-progress | \
  jq '.[] | {id, successful_run_count, failed_run_count}'
```

---

### `px experiment get <experiment-id>`

Fetch a single experiment with all run data (inputs, outputs, evaluations, trace IDs).

```bash
# Find failed runs
px experiment get RXhwZXJpbWVudDox --format raw --no-progress | \
  jq '.[] | select(.error != null) | {input, error}'

# Average latency
px experiment get RXhwZXJpbWVudDox --format raw --no-progress | \
  jq '[.[].latency_ms] | add / length'
```

---

### `px experiment export <experiment-id>`

Export an experiment's runs as the JSON or CSV file Phoenix renders for them, to stdout or a file.

```bash
# Print an experiment as JSON
px experiment export RXhwZXJpbWVudDox

# Write an experiment to a CSV file
px experiment export RXhwZXJpbWVudDox --format csv --output experiment.csv
```

| Option              | Description                                      | Default             |
| ------------------- | ------------------------------------------------ | ------------------- |
| `--format <format>` | `json` or `csv`                                  | `json`              |
| `--output <path>`   | Write the export to a file; `-` writes to stdout | stdout              |
| `--endpoint <url>`  | Phoenix API endpoint                             | Configured endpoint |
| `--api-key <key>`   | Phoenix API key                                  | Configured API key  |
| `--no-progress`     | Suppress progress output                         | Progress enabled    |

The body is written exactly as the server returns it, so `> runs.csv` and `--output runs.csv` produce the same file.

---

### `px prompt list`

List all prompts.

```bash
px prompt list --format raw --no-progress | jq '.[].name'
```

---

### `px prompt-versions list <prompt-identifier>`

List all versions of a prompt by name or ID, newest first. The table shows each
version's ID, description, model provider, model name, and creation date. Creation
dates use local date/time formatting and are blank when connected to an older
server. Tags are not included.

```bash
px prompt-versions list my-evaluator
px prompt-versions list my-evaluator --limit 10 --format json
px prompt-versions list my-evaluator --format raw --no-progress | jq '.[].id'
```

Without `--limit`, fetches all pages. JSON and raw output contain an array of full
version objects; `created_at` is only present when the server returns it.
JSON and raw output preserve the original timestamp string.

| Option              | Description                         | Default             |
| ------------------- | ----------------------------------- | ------------------- |
| `--limit <number>`  | Maximum number of versions to fetch | All versions        |
| `--format <format>` | `pretty`, `json`, or `raw`          | `pretty`            |
| `--endpoint <url>`  | Phoenix API endpoint                | Configured endpoint |
| `--api-key <key>`   | Phoenix API key                     | Configured API key  |
| `--no-progress`     | Suppress progress output            | Progress enabled    |

---

### `px prompt get <prompt-identifier>`

Fetch a prompt. The `text` format is ideal for piping to AI assistants.

```bash
px prompt get my-evaluator --format text --no-progress | claude -p "Review this prompt"
px prompt get my-evaluator --tag production --format json | jq '.template'
```

| Option              | Description                        | Default  |
| ------------------- | ---------------------------------- | -------- |
| `--tag <name>`      | Get version by tag                 | —        |
| `--version <id>`    | Get specific version               | latest   |
| `--format <format>` | `pretty`, `json`, `raw`, or `text` | `pretty` |

Use `px prompt-versions list <prompt-identifier>` to discover version IDs for
`--version`.

---

### `px prompt create`

Create a prompt version from a JSON file, from message flags, or from both. If the prompt name already exists, the CLI adds the version as the new latest version. To print the existing latest version instead, pass `--if-not-exists`. The command prints the created or existing prompt version.

```bash
px prompt create --name greeting --template 'Hello {{name}}'
px prompt create --name qa --system 'You answer briefly.' --template '{{question}}' --param temperature=0.2
px prompt create --name qa --model-provider ANTHROPIC --model-name claude-sonnet-5-5 --message 'user={{question}}' --param max_tokens=1024
px prompt get qa --format json --no-progress > qa.json   # Edit qa.json, then save it as a new version
px prompt create --name qa --file qa.json
cat qa.json | px prompt create --name qa --file - --if-not-exists --format raw --no-progress | jq -r '.id'
```

| Option                           | Description                                                                                                                                                                                                                                                 | Default                                                                         |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| `--name <name>`                  | Prompt name (required)                                                                                                                                                                                                                                      | —                                                                               |
| `--if-not-exists`                | If the prompt exists, print its latest version instead of adding one                                                                                                                                                                                        | —                                                                               |
| `--file <path>`                  | Prompt version JSON, such as the output of `px prompt get --format json`, or `-` for stdin                                                                                                                                                                  | —                                                                               |
| `--system <text>`                | System message, placed first                                                                                                                                                                                                                                | —                                                                               |
| `--messages-file <path>`         | JSON array of messages, or `-` for stdin                                                                                                                                                                                                                    | —                                                                               |
| `--message <role=text>`          | One message, such as `user=Hello`. You can use this flag more than one time                                                                                                                                                                                 | —                                                                               |
| `--template <text>`              | User message, placed last                                                                                                                                                                                                                                   | —                                                                               |
| `--template-file <path>`         | Read the user message from a file, or from stdin with `-`                                                                                                                                                                                                   | —                                                                               |
| `--model-provider <provider>`    | Model provider, such as `OPENAI`, `ANTHROPIC`, or `GOOGLE`                                                                                                                                                                                                  | The file's provider, then `OPENAI`                                              |
| `--model-name <name>`            | Model name. Required when no default applies                                                                                                                                                                                                                | The file's model if the provider is unchanged, then `gpt-5.6-luna` for `OPENAI` |
| `--invocation-parameters <json>` | Invocation parameters as a JSON object                                                                                                                                                                                                                      | —                                                                               |
| `--param <key=value>`            | One invocation parameter, such as `temperature=0`. It sets a field inside `invocation_parameters.<provider>`. The CLI parses the value as JSON. If the value is not valid JSON, the CLI uses the text as a string. You can use this flag more than one time | —                                                                               |
| `--tools-file <path>`            | Tools JSON: a tools object, or an array of function tools such as `[{"type": "function", "function": {"name": "search", "parameters": {...}}}]`, or `-` for stdin                                                                                           | —                                                                               |
| `--response-format-file <path>`  | Response format JSON, or `-` for stdin                                                                                                                                                                                                                      | —                                                                               |
| `--template-format <format>`     | `MUSTACHE`, `F_STRING`, or `NONE`                                                                                                                                                                                                                           | The file's format, then `MUSTACHE`                                              |
| `--description <text>`           | Version description. The server also uses it for a new prompt                                                                                                                                                                                               | —                                                                               |
| `--metadata <json>`              | Prompt metadata as a JSON object. The server uses it only for a new prompt                                                                                                                                                                                  | —                                                                               |
| `--format <format>`              | `pretty`, `json`, `raw`, or `text`                                                                                                                                                                                                                          | `pretty`                                                                        |
| `--endpoint <url>`               | Phoenix API endpoint                                                                                                                                                                                                                                        | From env                                                                        |
| `--api-key <key>`                | Phoenix API key                                                                                                                                                                                                                                             | From env                                                                        |
| `--no-progress`                  | Disable progress indicators                                                                                                                                                                                                                                 | —                                                                               |

The CLI puts messages in this order: `--system`, `--messages-file`, each `--message`, then `--template`. Message flags replace the messages from `--file`. Other flags replace the matching fields from `--file`. Invocation parameters merge in this order: `--file`, `--invocation-parameters`, then each `--param`. If `--model-provider` changes to a provider with different parameters, for example from `ANTHROPIC` to `OPENAI`, the CLI drops the parameters from `--file`.

The server validates the provider and the invocation parameters. For example, `ANTHROPIC` requires `max_tokens`. Pass at most one of `--template` or `--template-file`. Only one flag can read from stdin. Names can contain only lowercase letters, digits, `-`, and `_`. They must start and end with a letter or digit, for example `my-prompt`.

---

### `px prompt tag <prompt-version-id>`

Tag a prompt version. Tag names are unique within a prompt: if another version
of the same prompt already has the tag, it moves to this version.

```bash
px prompt tag UHJvbXB0VmVyc2lvbjox --tag production --description "Current release"
px prompt tag UHJvbXB0VmVyc2lvbjox --tag staging --format raw --no-progress
# {"prompt_version_id":"UHJvbXB0VmVyc2lvbjox","name":"staging","description":null}
```

The description is replaced on every call, so **omitting `--description`
clears an existing description** on the tag. Output echoes the applied tag;
Phoenix returns no body, so it does not say whether the tag was created or moved.
Tag names use lowercase letters, digits, `-` and `_`, and must start and end
with a letter or digit.

| Option                 | Description                | Default  |
| ---------------------- | -------------------------- | -------- |
| `--tag <name>`         | Tag name (required)        | —        |
| `--description <text>` | Tag description            | cleared  |
| `--format <format>`    | `pretty`, `json`, or `raw` | `pretty` |

---

### `px decision list`

List saved decisions, newest first.

```bash
px decision list --name triage --format raw --no-progress | jq '.[].name'
```

| Option              | Description                                                | Default  |
| ------------------- | ---------------------------------------------------------- | -------- |
| `--name <text>`     | Only decisions whose name contains this, any case          | —        |
| `--label <label>`   | Only decisions with this label, by name or ID (repeatable) | —        |
| `--limit <number>`  | Maximum number of decisions to fetch                       | all      |
| `--format <format>` | `pretty`, `json`, or `raw`                                 | `pretty` |

---

### `px decision get <decision-identifier>`

Show a version of a saved decision: its state template, questions, variables, model, and tags. Without `--tag` or `--version`, shows the latest version.

```bash
px decision get ticket-triage --tag production
px decision get ticket-triage --tag production --format raw --no-progress | jq -r '.variables[]'
```

| Option              | Description                                             | Default  |
| ------------------- | ------------------------------------------------------- | -------- |
| `--tag <name>`      | Show the version this tag points to                     | —        |
| `--version <id>`    | Show this version; it must belong to the named decision | latest   |
| `--format <format>` | `pretty`, `json`, or `raw`                              | `pretty` |

`--tag` and `--version` are mutually exclusive.

---

### `px decision delete <decision-identifier>`

Delete a saved decision with its versions, tags, and labels. Requires `PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true`; `--yes` skips the confirmation. A decision an evaluator runs is refused (409, `problem_reason: referenced_by_evaluator`); delete the evaluator first.

```bash
px decision delete ticket-triage --yes
```

---

### `px evaluator list`

List shared evaluator definitions, newest first. Every definition is listed whether or not a project or dataset uses it. Requires Phoenix server >= 23.0.0.

```bash
px evaluator list
px evaluator list --name exact-match --format raw --no-progress | jq -r '.[0].id'
```

| Option                        | Description                             | Default |
| ----------------------------- | --------------------------------------- | ------- |
| `--type <llm\|code\|builtin>` | Only one kind of evaluator              | all     |
| `--name <name>`               | Only the evaluator with this exact name | —       |
| `--limit <number>`            | Maximum number of evaluators to fetch   | all     |

### `px evaluator get <evaluator-id>`

Show a shared evaluator definition. Output is a single record; `type` is `llm`, `code`, or `builtin`. Built-in definitions are read-only. Requires Phoenix server >= 23.0.0.

```bash
px evaluator get Q29kZUV2YWx1YXRvcjoy
px evaluator get Q29kZUV2YWx1YXRvcjoy --format raw --no-progress | jq -r '.source_code'
```

### `px evaluator create`

Create an LLM or code evaluator that nothing binds yet. Bind it to a project or dataset afterwards by its `id`. An LLM evaluator runs an existing prompt version, created through the prompts API or the Phoenix UI first; a code evaluator is created with its first version.

```bash
px evaluator create --type llm --name correctness --prompt-version-id UHJvbXB0VmVyc2lvbjo3 --description correctness \
  --output-configs '[{"type":"CATEGORICAL","name":"correctness","optimization_direction":"MAXIMIZE","values":[{"label":"correct","score":1},{"label":"incorrect","score":0}]}]'
px evaluator create --type code --name exact-match --file evaluator.py --language PYTHON \
  --sandbox-config-id U2FuZGJveENvbmZpZzox --input-mapping '{"literal_mapping":{},"path_mapping":{"output":"output"}}' \
  --output-configs '[{"type":"CONTINUOUS","name":"score","optimization_direction":"MAXIMIZE"}]' --if-not-exists
```

| Option                     | Description                                                                     | Default |
| -------------------------- | ------------------------------------------------------------------------------- | ------- |
| `--type <llm\|code>`       | Kind of evaluator (required)                                                    | —       |
| `--name <name>`            | Name, unique among evaluators (required)                                        | —       |
| `--prompt-version-id <id>` | (llm) Prompt version to run (required)                                          | —       |
| `--file <path>`            | (code) Read the source from a file (or `--source-code <text>`)                  | —       |
| `--language <language>`    | (code) `PYTHON` or `TYPESCRIPT` (required)                                      | —       |
| `--sandbox-config-id <id>` | (code) Sandbox configuration to run in (required; see `px sandbox-config list`) | —       |
| `--input-mapping <json>`   | (code) JSON object with `literal_mapping` and `path_mapping` (required)         | —       |
| `--description <text>`     | Description                                                                     | —       |
| `--output-configs <json>`  | JSON array of output configurations, at least one (required)                    | —       |
| `--if-not-exists`          | Print the evaluator that already holds the name instead of failing              | —       |

A server-side failure on any `px evaluator` command — not found, a name clash, a validation error, and so on — exits `ExitCode.FAILURE` (1); only auth and bad-argument problems get their own codes. To tell these apart, pass `--format raw` or `json` and read `status`, `problem_code`, and `problem_reason` from the stderr envelope: `problem_code` is the server's own code (`not_found`, `conflict`, `already_exists`, `validation_error`, ...) and `problem_reason` is a finer condition under it when the server sends one (e.g. `still_bound`). The full parsed body is under `problem`, including recovery fields like `existing_id` or `binding_counts`. `--if-not-exists` on `create` covers the name-clash case without inspecting the envelope.

### `px evaluator update <evaluator-id>`

Update a shared evaluator definition. The change applies to every project and dataset that uses the evaluator. Only the flags you pass are sent; omitted fields keep their values.

```bash
px evaluator update TExNRXZhbHVhdG9yOjE= --type llm --name toxicity
px evaluator update TExNRXZhbHVhdG9yOjE= --type llm --prompt-version-id UHJvbXB0VmVyc2lvbjo3
px evaluator update Q29kZUV2YWx1YXRvcjoy --type code --input-mapping '{"literal_mapping":{},"path_mapping":{"output":"output"}}'
```

| Option                     | Description                                                       | Default |
| -------------------------- | ----------------------------------------------------------------- | ------- |
| `--type <llm\|code>`       | Kind of evaluator (required, must match the server)               | —       |
| `--name <name>`            | New name                                                          | —       |
| `--description <text>`     | New description                                                   | —       |
| `--clear-description`      | Remove the description                                            | —       |
| `--output-configs <json>`  | JSON array of output configs (LLM evaluators: categorical only)   | —       |
| `--prompt-version-id <id>` | (llm) Run an existing prompt version                              | —       |
| `--sandbox-config-id <id>` | (code) Sandbox configuration to run in                            | —       |
| `--clear-sandbox-config`   | (code) Detach the sandbox configuration                           | —       |
| `--input-mapping <json>`   | (code) JSON object with `literal_mapping` and `path_mapping` keys | —       |

Prompt content is not edited here. Create a new version of the evaluator's prompt through the Phoenix UI or the client SDKs, then pass its ID with `--prompt-version-id`. Nothing checks the description or output configs against the prompt.

### `px evaluator delete <evaluator-id>`

Delete an LLM or code evaluator that nothing binds. A code evaluator's version history goes with it; an LLM evaluator's prompt is kept. An evaluator still bound by a project or dataset is refused with a conflict: delete those bindings first. Requires `PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true`. `--format` controls how a refusal is rendered; `raw` and `json` carry the structured error.

```bash
px evaluator delete Q29kZUV2YWx1YXRvcjoy --yes
```

### `px sandbox-config list`

List the sandbox configurations code evaluators can run in; pass an `id` as `--sandbox-config-id`. Only configurations with `is_usable` accept new code. Provider credentials are never shown.

```bash
px sandbox-config list --language PYTHON
px sandbox-config list --language PYTHON --format raw --no-progress | jq -r 'map(select(.is_usable))[0].id'
```

In `raw`/`json` mode a failed request's error envelope also carries the HTTP `status`, the server's `problem_code` (for example `already_exists` or `validation_error`), and, for a taken name, the `existing_id` holding it.

### `px evaluator version list <evaluator-id>`

List a code evaluator's versions, newest first. The first entry is the version the evaluator currently runs. `pretty` output omits the source; use `--format json` or `raw` to see it.

```bash
px evaluator version list Q29kZUV2YWx1YXRvcjoy
px evaluator version list Q29kZUV2YWx1YXRvcjoy --limit 2 --format raw --no-progress | jq -r '.[1].source_code'
```

### `px evaluator version create <evaluator-id>`

Append a new immutable version of a code evaluator's source. Configuration passed alongside is applied in the same request, so bindings never run the new code with the old sandbox, input mapping, or outputs. If the source matches the current version, the existing version is returned and `was_created` is `false`.

```bash
px evaluator version create Q29kZUV2YWx1YXRvcjoy --file evaluator.py
px evaluator version create Q29kZUV2YWx1YXRvcjoy --file evaluator.py \
  --expected-current-version Q29kZUV2YWx1YXRvclZlcnNpb246MQ== --output-configs '[{"type":"FREEFORM","name":"notes"}]'
px evaluator version create Q29kZUV2YWx1YXRvcjoy --file evaluator.py --format raw --no-progress | jq -r '.id'
```

| Option                            | Description                                                          | Default |
| --------------------------------- | -------------------------------------------------------------------- | ------- |
| `--file <path>`                   | Read the source from a file (or `--source-code <text>`)              | —       |
| `--expected-current-version <id>` | Refuse to deploy if another version has been appended since this one | —       |
| `--description <text>`            | Description applied with the new code                                | keep    |
| `--sandbox-config-id <id>`        | Sandbox the new code runs in                                         | keep    |
| `--input-mapping <json>`          | Default input mapping for the new code                               | keep    |
| `--output-configs <json>`         | Outputs the new code produces                                        | keep    |

---

### `px project list`

List all available Phoenix projects.

```bash
px project list                                           # pretty output
px project list --format raw --no-progress | jq '.[].name'
px project list --limit 5
```

| Option              | Description                         | Default  |
| ------------------- | ----------------------------------- | -------- |
| `--limit <number>`  | Maximum number of projects per page | —        |
| `--format <format>` | `pretty`, `json`, or `raw`          | `pretty` |
| `--no-progress`     | Suppress progress output            | —        |

---

### `px project get <name>`

Fetch a single Phoenix project by exact name. Output is a single record (not an array) — JSON and raw modes emit a bare object. On a name miss, exits with `ExitCode.FAILURE` (1) and writes a `StructuredError` JSON envelope to stderr in `--format json|raw`.

```bash
px project get my-project
px project get my-project --format raw --no-progress | jq -r '.id'
px project get my-project --format json
```

| Option              | Description                         | Default  |
| ------------------- | ----------------------------------- | -------- |
| `--format <format>` | `pretty`, `json`, or `raw`          | `pretty` |
| `--limit <number>`  | Page size for the underlying lookup | `100`    |
| `--no-progress`     | Suppress progress output            | —        |

Miss-case stderr (raw): `{"error":"Project 'foo' not found","code":"FAILURE","hint":"px project list --format raw"}`.

---

### `px project create`

Create a Phoenix project. On success, prints a confirmation with the new project's ID to stdout. Exits with `ExitCode.INVALID_ARGUMENT` (3) when `--name` is missing.

```bash
px project create --name my-project
px project create --name my-project --no-progress
```

| Option             | Description                        | Default |
| ------------------ | ---------------------------------- | ------- |
| `--name <name>`    | Project name (required)            | —       |
| `--endpoint <url>` | Phoenix API endpoint               | —       |
| `--api-key <key>`  | Phoenix API key for authentication | —       |
| `--no-progress`    | Suppress progress output           | —       |

---

### `px project evaluator list <project-identifier>`

List the evaluators bound to a project. Requires Phoenix server >= 23.0.0.

```bash
px project evaluator list support-bot
px project evaluator list support-bot --format raw --no-progress | jq -r '.[] | select(.enabled) | .id'
```

---

### `px project evaluator get <project-evaluator-id>`

Show a single binding. Output is a single record.

```bash
px project evaluator get UHJvamVjdEV2YWx1YXRvcjox --format json
```

---

### `px project evaluator create <project-identifier>`

Bind an existing evaluator definition to a project so it runs on incoming traces. `SPAN` evaluators run on matching sampled spans as they arrive. `TRACE` and `SESSION` evaluators run once per trace or session, after it has been quiet for the evaluation delay; the delay is reported as `0` for `SPAN` bindings, which evaluate spans as they arrive. Create LLM and code definitions with `px evaluator create` first; one definition can back many bindings. A name the project already uses is refused with a conflict whose envelope carries `existing_id`.

```bash
px project evaluator create support-bot --name toxicity --evaluation-target SPAN --sampling-rate 0.25 --evaluator-id Q29kZUV2YWx1YXRvcjox --filter-condition "span_kind == 'LLM'"
px project evaluator create support-bot --name resolution --evaluation-target SESSION --sampling-rate 1 --evaluator-id Q29kZUV2YWx1YXRvcjoy --input-mapping '{"literal_mapping":{},"path_mapping":{"transcript":"metadata.turns"}}' --evaluation-delay-seconds 600
```

| Option                           | Description                                                                                                    | Default  |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------- | -------- |
| `--name <name>`                  | Binding name, unique within the project (required)                                                             | —        |
| `--evaluation-target <target>`   | `SPAN`, `TRACE`, or `SESSION` (required)                                                                       | —        |
| `--sampling-rate <number>`       | Fraction of matching records to evaluate, 0 to 1 (required)                                                    | —        |
| `--evaluator-id <id>`            | The LLM or code evaluator to bind (required)                                                                   | —        |
| `--filter-condition <expr>`      | Filter expression records must match, in the language of the evaluation target                                 | —        |
| `--disabled`                     | Create the binding paused                                                                                      | —        |
| `--no-tracing`                   | Write annotations only, without a trace of each evaluation; saves storage, but cost and time are not measured  | tracing  |
| `--input-mapping <json>`         | JSON object with `literal_mapping` and `path_mapping` (omit to use the definition's; LLM evaluators have none) | —        |
| `--evaluation-delay-seconds <n>` | For `TRACE` and `SESSION` targets, quiet period before evaluation (rejected for `SPAN`)                        | server   |
| `--format <format>`              | `pretty`, `json`, or `raw`                                                                                     | `pretty` |

---

### `px project evaluator update <project-evaluator-id>`

Update a binding. Only the flags you pass are sent; omitted fields keep their values.

```bash
px project evaluator update UHJvamVjdEV2YWx1YXRvcjox --disabled
px project evaluator update UHJvamVjdEV2YWx1YXRvcjox --sampling-rate 0.5 --filter-condition "span_kind == 'LLM'"
```

Accepts `--name`, `--sampling-rate`, `--filter-condition`, `--enabled` / `--disabled`, `--tracing` / `--no-tracing`, `--input-mapping`, and `--evaluation-delay-seconds`. The evaluation target cannot change. `--inherit-input-mapping` drops the binding's mapping so the evaluator uses the definition's again, and `--default-evaluation-delay` restores the server's default delay for the target.

---

### `px project evaluator delete <project-evaluator-id...>`

Delete one or more bindings and their trace projects and recorded traces. Evaluator definitions and prompts are kept. Several IDs need `--project` and are deleted in one transaction. Requires `PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true`.

```bash
px project evaluator delete UHJvamVjdEV2YWx1YXRvcjox --yes
px project evaluator delete UHJvamVjdEV2YWx1YXRvcjox UHJvamVjdEV2YWx1YXRvcjoy --project support-bot --yes
```

| Option                           | Description                                                   | Default  |
| -------------------------------- | ------------------------------------------------------------- | -------- |
| `--project <project-identifier>` | Project the bindings belong to; required for more than one ID | —        |
| `--format <format>`              | Output format for a refusal: `pretty`, `json`, or `raw`       | `pretty` |
| `-y, --yes`                      | Skip the confirmation prompt                                  | —        |

---

### `px session list`

List sessions for a project.

```bash
px session list                                            # latest 10 sessions
px session list --limit 20 --order asc                     # oldest first
px session list --format raw --no-progress | jq '.[].session_id'
px session list --include-annotations --include-notes --format raw | jq '.[].notes'
```

| Option                  | Description                                  | Default  |
| ----------------------- | -------------------------------------------- | -------- |
| `-n, --limit <number>`  | Maximum number of sessions                   | `10`     |
| `--order <order>`       | Sort order: `asc` or `desc`                  | `desc`   |
| `--include-annotations` | Include session annotations, excluding notes | —        |
| `--include-notes`       | Include session notes when present           | —        |
| `--format <format>`     | `pretty`, `json`, or `raw`                   | `pretty` |
| `--no-progress`         | Suppress progress output                     | —        |

---

### `px session get <session-id>`

View a session's conversation flow.

```bash
px session get my-session-id
px session get my-session-id --file session.json
px session get my-session-id --include-annotations --format raw | jq '.session.annotations'
px session get my-session-id --include-notes --format raw | jq '.session.notes'
```

| Option                  | Description                                  | Default  |
| ----------------------- | -------------------------------------------- | -------- |
| `--file <path>`         | Save session to file instead of stdout       | —        |
| `--include-annotations` | Include session annotations, excluding notes | —        |
| `--include-notes`       | Include session notes when present           | —        |
| `--format <format>`     | `pretty`, `json`, or `raw`                   | `pretty` |
| `--no-progress`         | Suppress progress output                     | —        |

---

### `px session annotate <session-id>`

Create or update a human session annotation by GlobalID or user-provided `session_id`.

```bash
px session annotate my-session-id --name reviewer --label pass
px session annotate my-session-id --name reviewer --score 0.9 --format raw --no-progress
px session annotate my-session-id --name evaluator --label pass --annotator-kind LLM
px session annotate my-session-id --name reviewer --explanation "needs follow-up"
```

---

### `px session add-note <session-id>`

Add a note to a session by GlobalID or user-provided `session_id`. Requires Phoenix server `14.17.0` or newer.

```bash
px session add-note my-session-id --text "needs follow-up"
px session add-note my-session-id --text "agent triage complete" --format raw --no-progress
```

---

### `px session-annotations delete`

Delete session annotations for the configured project. Same authorization gate as the trace/span equivalents — requires `--all` or both `--start-time` and `--end-time`.

```bash
px session-annotations delete --identifier "$PHOENIX_CODING_IDENTIFIER" --all -y
```

---

Annotation configs come in three types — `CATEGORICAL` (a fixed set of labels, each with an optional numeric score), `CONTINUOUS` (a numeric range), and `FREEFORM` (free text). The `create`, `get`, `update`, and `delete` commands round out full CRUD alongside `list`.

#### Specifying categorical values

`create` and `update` accept categorical labels the same way, so you only learn it once. Prefer the repeatable, shell-friendly flag; the JSON form is a bulk/agent alternative.

```bash
# Repeatable flag: label with an optional score (label=score, or just label)
--value good=1 --value bad=0 --value needs-review

# JSON payload (handy for agents or large label sets)
--values '[{"label":"good","score":1},{"label":"bad","score":0}]'
```

The two forms are mutually exclusive — pass one or the other, not both.

---

### `px annotation-config list`

List annotation configurations defined in your Phoenix instance.

```bash
# Show all annotation configs as a table
px annotation-config list

# Extract config names as JSON (agent-friendly)
px annotation-config list --format raw --no-progress | jq -r '.[].name'

# Fetch at most 10 configs
px annotation-config list --limit 10
```

| Option              | Description                | Default  |
| ------------------- | -------------------------- | -------- |
| `--format <format>` | `pretty`, `json`, or `raw` | `pretty` |
| `--no-progress`     | Suppress progress output   | —        |

---

### `px annotation-config get <config-identifier>`

Fetch a single annotation configuration by name or ID. The config is written to stdout in the selected `--format` (a single object for `raw`/`json`).

```bash
# Look up a config by name
px annotation-config get response-quality

# Resolve a config name to its ID (agent-friendly)
px annotation-config get response-quality --format raw --no-progress | jq -r '.id'

# Inspect the labels of a categorical config
px annotation-config get response-quality --format raw --no-progress | jq '.values'
```

| Option              | Description                | Default  |
| ------------------- | -------------------------- | -------- |
| `--format <format>` | `pretty`, `json`, or `raw` | `pretty` |
| `--no-progress`     | Suppress progress output   | —        |

---

### `px annotation-config create`

Create a new annotation configuration via `POST /v1/annotation_configs`. The created config is written to stdout in the selected `--format`.

```bash
# Pass/fail quality rating with scored labels (higher is better)
px annotation-config create --type CATEGORICAL --name response-quality \
  --value good=1 --value bad=0 --optimization-direction MAXIMIZE

# Sentiment labels without scores
px annotation-config create --type CATEGORICAL --name sentiment \
  --value positive --value neutral --value negative

# Confidence score between 0 and 1
px annotation-config create --type CONTINUOUS --name confidence --lower-bound 0 --upper-bound 1

# Free-text feedback from human reviewers
px annotation-config create --type FREEFORM --name reviewer-notes --description 'Free-form reviewer feedback'

# Create from a JSON payload and capture the new config ID (agent-friendly)
px annotation-config create --type CATEGORICAL --name response-quality \
  --values '[{"label":"good","score":1},{"label":"bad","score":0}]' \
  --format raw --no-progress | jq -r '.id'
```

| Option                           | Description                                           | Default  |
| -------------------------------- | ----------------------------------------------------- | -------- |
| `--type <type>`                  | `CATEGORICAL`, `CONTINUOUS`, or `FREEFORM` (required) | —        |
| `--name <name>`                  | Annotation config name (required)                     | —        |
| `--description <description>`    | Description                                           | —        |
| `--optimization-direction <dir>` | `MINIMIZE`, `MAXIMIZE`, or `NONE`                     | `NONE`   |
| `--value <label[=score]>`        | Categorical label (repeatable; CATEGORICAL configs)   | —        |
| `--values <json>`                | Categorical values as JSON (CATEGORICAL configs)      | —        |
| `--lower-bound <number>`         | Lower bound (CONTINUOUS/FREEFORM configs)             | —        |
| `--upper-bound <number>`         | Upper bound (CONTINUOUS/FREEFORM configs)             | —        |
| `--threshold <number>`           | Threshold (FREEFORM configs)                          | —        |
| `--format <format>`              | `pretty`, `json`, or `raw`                            | `pretty` |
| `--no-progress`                  | Suppress progress output                              | —        |

`--type` and `--name` are required; a `CATEGORICAL` config also requires at least one value. `--type` and `--optimization-direction` are case-insensitive. Invalid input — including flags that don't apply to the chosen type — exits with `INVALID_ARGUMENT`.

---

### `px annotation-config update <config-identifier>`

Update an annotation configuration by name or ID. Only the fields you pass are changed — the command fetches the existing config, merges your flags, and writes the result back via `PUT /v1/annotation_configs/{id}`. The config `type` is immutable; to change it, delete and recreate the config. The updated config is written to stdout in the selected `--format`.

```bash
# Change only the description; every other field is preserved
px annotation-config update response-quality --description 'Pass/fail rating from human review'

# Rename a config and set its optimization direction
px annotation-config update response-quality --name answer-quality --optimization-direction MAXIMIZE

# Replace the label set of a categorical config
px annotation-config update response-quality --value good=1 --value acceptable=0.5 --value bad=0

# Widen the range of a continuous config
px annotation-config update confidence --lower-bound -1 --upper-bound 1

# Update and capture the config ID (agent-friendly)
px annotation-config update response-quality --description 'Updated' --format raw --no-progress | jq -r '.id'
```

| Option                           | Description                                         | Default  |
| -------------------------------- | --------------------------------------------------- | -------- |
| `--name <name>`                  | New name                                            | —        |
| `--description <description>`    | New description                                     | —        |
| `--optimization-direction <dir>` | `MINIMIZE`, `MAXIMIZE`, or `NONE`                   | —        |
| `--value <label[=score]>`        | Categorical label (repeatable; CATEGORICAL configs) | —        |
| `--values <json>`                | Categorical values as JSON (CATEGORICAL configs)    | —        |
| `--lower-bound <number>`         | Lower bound (CONTINUOUS/FREEFORM configs)           | —        |
| `--upper-bound <number>`         | Upper bound (CONTINUOUS/FREEFORM configs)           | —        |
| `--threshold <number>`           | Threshold (FREEFORM configs)                        | —        |
| `--format <format>`              | `pretty`, `json`, or `raw`                          | `pretty` |
| `--no-progress`                  | Suppress progress output                            | —        |

At least one field flag is required. Invalid input — including flags that don't apply to the config's type (e.g. `--value` on a continuous config) — exits with `INVALID_ARGUMENT`.

---

### `px annotation-config delete <config-id>`

Delete an annotation configuration by ID. Like all delete commands, this is disabled unless `PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true` is set, and prompts for confirmation unless `--yes` is passed.

```bash
# Delete with an interactive confirmation prompt
px annotation-config delete QW5ub3RhdGlvbkNvbmZpZzoxMjM=

# Skip the confirmation prompt (for scripts and agents)
px annotation-config delete QW5ub3RhdGlvbkNvbmZpZzoxMjM= --yes

# Resolve a name to its ID, then delete it
px annotation-config get response-quality --format raw --no-progress | jq -r '.id' | xargs px annotation-config delete --yes
```

| Option          | Description              | Default |
| --------------- | ------------------------ | ------- |
| `-y, --yes`     | Skip confirmation prompt | —       |
| `--no-progress` | Suppress progress output | —       |

---

### `px auth login`

Log in with the browser-based OAuth flow and store tokens on the selected profile. The URL is always printed to stderr, so SSH and headless users can open it manually. OAuth CLI sessions act with the permissions of the user who logged in.

The CLI refreshes expiring access tokens automatically for REST, GraphQL, and
PXI requests. A request rejected with `401` triggers one refresh and retry;
rotated tokens are persisted back to the selected profile.

```bash
px auth login
px auth login --no-browser
px auth login --profile staging --format raw
```

| Option              | Description                            | Default  |
| ------------------- | -------------------------------------- | -------- |
| `--endpoint <url>`  | Phoenix API endpoint                   | —        |
| `--api-key <key>`   | Phoenix API key                        | —        |
| `--profile <name>`  | Profile to store OAuth tokens in       | active   |
| `--no-browser`      | Print URL without opening a browser    | —        |
| `--no-input`        | Do not prompt for pasted redirect URLs | —        |
| `--format <format>` | `pretty`, `json`, or `raw`             | `pretty` |

### `px auth logout`

Clear OAuth tokens from the selected profile. Logout best-effort revokes the refresh token on the server and leaves any configured API key untouched.

```bash
px auth logout
px auth logout --profile staging
px auth logout --format raw
```

### `px auth status`

Show current Phoenix authentication status, including the configured endpoint, credential source, identity, and OAuth access level/expiry when applicable.

```bash
px auth status
px auth status --endpoint http://localhost:6006
px auth status --profile staging --format raw
```

| Option              | Description                | Default  |
| ------------------- | -------------------------- | -------- |
| `--endpoint <url>`  | Phoenix API endpoint       | —        |
| `--api-key <key>`   | Phoenix API key            | —        |
| `--profile <name>`  | Profile to use             | active   |
| `--format <format>` | `pretty`, `json`, or `raw` | `pretty` |

---

### `px api graphql <query>`

Make authenticated GraphQL queries against the Phoenix API. Output is `{"data": {...}}` JSON — pipe with `jq '.data.<field>'` to extract values. Only queries are permitted; mutations and subscriptions are rejected.

List fields such as `projects`, `datasets`, and `evaluators` return pages of results. They require `first`, the page size, with a maximum of 1000. To get the next page, pass the `pageInfo { endCursor }` value as `after`.

```bash
px api graphql '<query>' [--endpoint <url>] [--api-key <key>]
```

Preview the exact HTTP request as `curl` without executing it:

```bash
px api graphql '{ projects(first: 50) { edges { node { name } } } }' --curl
px api graphql '{ projects(first: 50) { edges { node { name } } } }' --curl --show-token
```

`--curl` prints the equivalent request to stdout and exits without making a network call. Authorization headers are masked by default, including values supplied through `PHOENIX_API_KEY` or `PHOENIX_CLIENT_HEADERS`. Use `--show-token` only when you explicitly need the raw credential in the generated command.

Current scope and behavior:

- `--curl` is currently implemented for `px api graphql` only.
- `--curl` prints the request without executing it.
- `--show-token` is only valid with `--curl`.
- Authorization masking and header normalization are designed to match the live request behavior used by `fetch`.

Use introspection to discover what fields are available:

```bash
$ px api graphql '{ __schema { queryType { fields { name } } } }' | jq '.data.__schema.queryType.fields[].name'
"projects"
"datasets"
"prompts"
"evaluators"
"projectCount"
"datasetCount"
...

$ px api graphql '{ __type(name: "Experiment") { fields { name type { name } } } }' | \
    jq '.data.__type.fields[] | {name, type: .type.name}'
{"name":"id","type":"ID"}
{"name":"name","type":"String"}
{"name":"runCount","type":"Int"}
{"name":"errorRate","type":"Float"}
{"name":"averageRunLatencyMs","type":"Float"}
```

**Projects:**

```bash
$ px api graphql '{ projects(first: 50) { edges { node { name traceCount tokenCountTotal } } } }' | \
    jq '.data.projects.edges[].node'
{"name": "default", "traceCount": 1482, "tokenCountTotal": 219083}
```

**Datasets:**

```bash
$ px api graphql '{ datasets(first: 50) { edges { node { name exampleCount experimentCount } } } }' | \
    jq '.data.datasets.edges[].node'
{"name": "eval-golden-set", "exampleCount": 120, "experimentCount": 4}
{"name": "rag-test-cases", "exampleCount": 50, "experimentCount": 1}
```

**Experiments:**

```bash
# List experiments per dataset with error rate and avg latency
$ px api graphql '{
  datasets(first: 50) {
    edges {
      node {
        name
        experiments(first: 50) {
          edges {
            node { name runCount errorRate averageRunLatencyMs }
          }
        }
      }
    }
  }
}' | jq '.data.datasets.edges[].node | {dataset: .name, experiments: [.experiments.edges[].node]}'

# Find experiments with failures
$ px api graphql '{
  datasets(first: 50) { edges { node { name experiments(first: 50) { edges { node { name errorRate runCount } } } } } }
}' | jq '.. | objects | select(.errorRate? > 0) | {name, errorRate, runCount}'
```

**Counts at a glance:**

```bash
$ px api graphql '{ projectCount datasetCount promptCount evaluatorCount }'
{"data": {"projectCount": 1, "datasetCount": 12, "promptCount": 3, "evaluatorCount": 2}}
```

---

### `px docs fetch`

Download Phoenix documentation markdown files for use by coding agents. Fetches pages from the [llms.txt](https://arize.com/docs/phoenix/llms.txt) index, filtered by workflow category, and writes them to a local directory with auto-generated index files.

```bash
px docs fetch                                # fetch default workflows
px docs fetch --workflow tracing             # fetch only tracing docs
px docs fetch --workflow tracing --workflow evaluation
px docs fetch --dry-run                      # preview without downloading
px docs fetch --refresh                      # clear output dir and re-download
```

| Option               | Description                                                                                                                                    | Default                                                        |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| `--workflow <name>`  | Filter by workflow category (repeatable). Values: `tracing`, `evaluation`, `datasets`, `prompts`, `integrations`, `sdk`, `self-hosting`, `all` | `tracing`, `evaluation`, `datasets`, `prompts`, `integrations` |
| `--output-dir <dir>` | Output directory for downloaded docs                                                                                                           | `.px/docs`                                                     |
| `--dry-run`          | Discover links only; do not write files                                                                                                        | `false`                                                        |
| `--refresh`          | Clear output directory before downloading                                                                                                      | `false`                                                        |
| `--strict`           | Fail command if any page download fails                                                                                                        | `false`                                                        |
| `--workers <n>`      | Number of concurrent download workers                                                                                                          | `10`                                                           |

---

## JSON output shape

All commands output JSON. Use `--format raw` for compact JSON and `--no-progress` to suppress stderr when piping:

```bash
px trace list --format raw --no-progress | jq ...
px dataset list --format raw --no-progress | jq ...
```

Trace JSON structure:

```json
{
  "traceId": "abc123def456",
  "status": "OK",
  "duration": 1250,
  "spans": [
    {
      "name": "chat_completion",
      "span_kind": "LLM",
      "status_code": "OK",
      "attributes": {
        "llm.model_name": "gpt-4",
        "llm.token_count.prompt": 512,
        "llm.token_count.completion": 256,
        "input.value": "What is the weather?",
        "output.value": "The weather is sunny..."
      }
    }
  ]
}
```

`px api graphql` output always wraps results in `{"data": {...}}`. Pipe with `jq '.data.<field>'` to extract.

---

## Community

- 📚 [Documentation](https://arize.com/docs/phoenix)
- 🌟 [GitHub](https://github.com/Arize-ai/phoenix)
- 🐞 [Report bugs](https://github.com/Arize-ai/phoenix/issues)
- 𝕏 [@ArizePhoenix](https://twitter.com/ArizePhoenix)
- 💼 [LinkedIn](https://www.linkedin.com/showcase/113218220)
