---
name: phoenix-cli
description: Debug LLM applications using the Phoenix CLI (`px`, from @arizeai/phoenix-cli). Fetch traces, spans, and sessions, annotate them, analyze errors, measure how often a failure or pattern occurs across traces, inspect datasets, review experiments, query annotation configs, and use the GraphQL API. Use whenever the user works with a Phoenix instance from the terminal, or wants to measure or investigate something in Phoenix with the CLI.
license: Apache-2.0
compatibility: Requires Node.js (for npx) or global install of @arizeai/phoenix-cli. Optionally requires jq for JSON processing.
metadata:
  targets: "agents"
  author: arize-ai
  version: "3.5.0"
---

# Phoenix CLI

## Invocation

```bash
px <resource> <action>                          # if installed globally
npx @arizeai/phoenix-cli <resource> <action>    # no install required
```

The CLI uses singular resource commands with subcommands like `list` and `get`:

```bash
px trace list
px trace get <trace-id>
px trace annotate <trace-id>
px trace add-note <trace-id>
px trace delete <trace-identifier>
px trace-annotations delete
px span list
px span annotate <span-id>
px span add-note <span-id>
px span delete <span-identifier>
px span-annotations delete
px session list
px session get <session-id>
px session annotate <session-id>
px session add-note <session-id>
px session delete <session-id>
px session-annotations delete
px dataset list
px dataset get <name>
px dataset upload <file> --name <name> --input-keys <column>
px dataset-versions list <dataset-identifier>
px dataset delete <dataset-identifier>
px dataset-labels list --dataset <name-or-id>
px dataset-labels add --dataset <name-or-id> --label <label-id>
px dataset-labels remove --dataset <name-or-id> --label <label-id>
px dataset-labels replace --dataset <name-or-id> --label <label-id>
px experiment list
px experiment get <id>
px experiment export <id> --format csv|json [--output <file>]
px experiment delete <experiment-id>
px prompt list
px prompt get <prompt-identifier>
px prompt create --name <name> --template <text>
px prompt-versions list <prompt-identifier>
px prompt tag <prompt-version-id> --tag <name>
px prompt delete <prompt-identifier>
px decision list
px decision get <decision-identifier>
px decision delete <decision-identifier>
px project list
px project get <name>
px project create --name <name>
px project delete <project-identifier>
px annotation-config list
px annotation-config get <identifier>
px annotation-config create
px annotation-config update <identifier>
px annotation-config delete <id>
px evaluator list
px evaluator get <evaluator-id>
px evaluator create
px evaluator update <evaluator-id>
px evaluator delete <evaluator-id>
px evaluator version list <evaluator-id>
px evaluator version create <evaluator-id>
px dataset evaluator list <dataset-identifier>
px dataset evaluator get <dataset-evaluator-id>
px dataset evaluator create <dataset-identifier>
px dataset evaluator update <dataset-evaluator-id>
px dataset evaluator delete <dataset-evaluator-id...>
px project evaluator list <project-identifier>
px project evaluator get <project-evaluator-id>
px project evaluator create <project-identifier>
px project evaluator update <project-evaluator-id>
px project evaluator delete <project-evaluator-id...>
px sandbox-config list
px auth login
px auth logout
px auth status
px profile list
px profile show [name]
px profile create <name>
px profile use <name>
px profile edit <name>
px profile delete <name>
px api graphql <query>
px docs fetch
px setup
px self update
```

Every `delete` above is gated: it requires
`PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true` in the environment and prompts for
confirmation unless `-y`/`--yes` is passed (`px profile delete` is local-only and
takes `--yes` without the env gate). Without the env var the command exits
without deleting anything.

## Setup

```bash
export PHOENIX_ENDPOINT=http://localhost:6006
export PHOENIX_PROJECT=my-project
export PHOENIX_API_KEY=your-api-key  # if auth is enabled
```

`PHOENIX_ENDPOINT` is the base URL for API access. It usually holds the same URL as `PHOENIX_COLLECTOR_ENDPOINT`; when only the collector variable is set, the CLI uses it for API access too.

For interactive local use, `px auth login` stores an OAuth session in the selected profile; the session acts with the permissions of the user who logged in. API keys take precedence over OAuth tokens when both are configured.
OAuth access tokens are refreshed automatically for REST, GraphQL, and PXI
requests, and rotated tokens are persisted to the selected profile.

Always use `--format raw --no-progress` when piping to `jq`.

### `px setup` — onboarding

`px setup` connects the app in the current directory to a Phoenix deployment
and writes `.env.phoenix` (mode 0600, gitignored). The interactive flow is for
humans — it prompts, launches coding agents, and polls for traces. **From an
agent, always pass `--no-input`:**

```bash
# Register only: connection + .env.phoenix, no source changes.
px setup --no-input --endpoint http://localhost:6006 --project my-app --format raw
```

Headless requires a clean git repo and, by default, stops after writing the
files — it will not touch source unless you ask. If auth is enabled, also set
`PHOENIX_API_KEY`. The project doesn't need to exist — Phoenix creates it on
first trace. Missing inputs exit `3` with exact remediation; cancel exits `2`.

To also instrument the app, name the lane — headless has no prompt to pick one
from, so `--instrument` requires `--agent`:

```bash
px setup --no-input --instrument --agent claude --yolo --format raw
```

`--yolo` matters: a background agent has no terminal to approve its edits on,
so without it the run stalls until trace verification times out. `--language
python` skips the agent's language detection. `--docs-mcp` connects the
Phoenix docs MCP server to the hand-off agent (`claude mcp add` for claude,
config-file merge for cursor/opencode; codex unsupported) and skips the
`.px/docs` download — the agent searches docs on demand instead; any failure
falls back to the download. `--no-docs-mcp` suppresses the interactive offer.
`--format raw` prints
`{"endpoint","project","files","instrumentation","tracesVerified","tracesUrl"}`
— check `tracesVerified`, which is set only when the API confirmed a trace
arriving, not when the agent claims it finished.

A run whose wait ran out with no trace exits `6`, not `0`: the configuration and
edits are real, but tracing is not confirmed working. Treat that as a failure to
report, not a success — and do not substitute the hand-off agent's own exit code
or summary for the verdict. Registering without `--instrument`, and a human
answering "verify later" at the timeout prompt, both exit `0`.

`tracesVerified` is `false` for a registration-only run too, so it alone can't
tell "nothing to verify" from "no trace arrived". Read `verification`
(`verified` / `notVerified` / `deferred`, absent when there was nothing to
verify) when you need the difference.

Re-runnable slices, so an already-registered repo skips the questions:

```bash
px setup instrument --agent claude   # instrument + verify only
px setup skills                      # install the Phoenix coding-agent skills
```

### `px setup mcp` — register the remote MCP server

Wire the Phoenix remote MCP server (`<endpoint>/mcp`) into a coding agent so it
can query Phoenix data. The endpoint is inferred from `--endpoint`, the active
profile, or `PHOENIX_ENDPOINT`. Bare command prompts for scope (global default) then
agent; `--agent` skips both prompts.

```bash
px setup mcp --agent codex --no-input --format raw
px setup mcp --agent claude --local            # write this repo's .mcp.json
```

Agents: `claude`, `codex`, `gemini`, `cursor`, `opencode`, `vscode`. Scope is
`--global` (default) or `--local` (repo; Codex is global-only). Auth is OAuth by
default (URL-only config, browser login on first use); pass `--header "Name:
value"` (repeatable) for an API-key bearer fallback — for Codex a
`Authorization: Bearer ${VAR}` header becomes `bearer_token_env_var`. `--format
raw` prints `{"endpoint","url","serverName","agent","scope","auth","file?"}`.

### `px setup doctor` — diagnose a broken connection

Run this first when `px` commands fail and the cause is unclear. It checks, in
order, config (settings file, `--profile`, endpoint URL), connectivity, server
version, and auth; checks after a failed config, connectivity, or version
check are skipped.

```bash
px setup doctor --format raw
px setup doctor --profile staging --format raw
```

`--format raw` prints `{"checks":[{"name","status","message","fix?"}]}` with
`status` of `pass`, `fail`, or `skip`. The exit code reflects the first failure:
`3` invalid config, `5` server unreachable or not Phoenix, `4` credentials
missing or rejected, `1` anything else.

## Auth

```bash
px auth login                                 # browser-based OAuth login
px auth login --no-browser                    # print URL for SSH/headless use
px auth logout                                # clear OAuth tokens; leaves API keys
px auth status                                # check connection and authentication
px auth status --endpoint http://other:6006   # check a specific endpoint
px auth status --profile staging              # check a named profile's connection
px auth status --format raw                   # machine-readable credential source
```

`auth status` reports the credential source (`flag`, `env`, `profile-key`, `oauth`, or `none`). OAuth status includes the token expiry.

When the stored credential source is `oauth` and the authenticated probe fails,
`auth status` retries once without credentials and reports anonymous access only
if the server explicitly says access is anonymous. This keeps a stale or expired
profile token from being reported as an auth failure against a deployment that
has since switched from OAuth to anonymous access.

## Profiles

Named profiles let you switch between multiple Phoenix instances (local, staging, cloud) without juggling environment variables. Profiles are stored in `~/.px/settings.json` (or `$XDG_CONFIG_HOME/px/settings.json`).

Configuration priority (highest to lowest): CLI flags > env vars > active profile > nearest `.env.phoenix` file > built-in defaults.

The CLI also discovers the nearest `.env.phoenix` file at or above the current working directory (the same file `px setup` writes). Credentials are resolved as one group, so a process API key is never combined with file-provided headers. Set `PHOENIX_DISCOVER_CONFIG=false` to disable discovery.

```bash
px profile list                              # list all profiles (shows active profile)
px profile show                              # show the active profile's settings
px profile show staging                      # show a named profile's settings
px profile create prod --endpoint https://app.phoenix.arize.com --api-key <key> --activate
px profile create local --endpoint http://localhost:6006 --project my-app
px profile use prod                          # switch the active profile
px profile edit prod                         # open profile JSON in $EDITOR (lists every field; validates on save)
px profile delete prod --yes                 # delete a profile (--yes skips confirmation)
```

Only `px auth login`, `px auth logout`, `px auth status`, `px setup mcp` and `px setup doctor` take `--profile <name>`. Other commands use the active profile, so to run one against another profile, switch to it with `px profile use` first:

```bash
px auth status --profile prod                # check a named profile without switching
px profile use staging
px trace list --limit 10 --format raw --no-progress | jq .
```

`px profile create` options: `--endpoint <url>`, `--project <name>`, `--api-key <key>`, `--header <key=value>` (repeatable), `--activate`.

`px profile edit` opens every editable field, with `null` for unset ones, and prints each field's description to stderr. Leave a field `null` or remove it to unset it. Tokens from `px auth login` aren't in the buffer and are kept, unless the edit changes `endpoint`; then they're removed and you run `px auth login --profile <name>` again.

## Projects

```bash
px project list                                            # list all projects (table view)
px project list --format raw --no-progress | jq '.[].name' # project names as JSON
px project list --name-contains prod                       # filter by name substring (case-insensitive)
px project get my-project --format raw --no-progress       # single record by exact name
px project get my-project --format raw --no-progress | jq -r '.id'  # extract project id
px project create --name my-project                        # prints "Created project 'my-project' (id: <id>)"
```

`project list` accepts `--limit <n>` (projects fetched per page) and
`--name-contains <filter>`, which filters server-side on a case-insensitive name
substring. Use it instead of piping `list` through `grep` when you only know part
of a project's name.

`project get` exits with `ExitCode.FAILURE` (1) on a name miss and writes a `StructuredError` `{error, code: "FAILURE", hint}` to stderr in `--format json|raw`.

## Traces

```bash
px trace list --limit 20 --format raw --no-progress | jq .
px trace list --error --last-n-minutes 60 --limit 20 --format raw --no-progress | jq .  # only traces with an ERROR span (server-side; Phoenix >= 20.12.0)
px trace list --no-error --limit 20 --format raw --no-progress | jq .  # only traces with no ERROR spans
px trace list --since 2025-01-15T00:00:00Z --limit 50 --format raw --no-progress | jq .
px trace list --since 2025-01-15T00:00:00Z --until 2025-01-16T00:00:00Z --limit 50 --format raw --no-progress | jq .  # time range (until is exclusive)
px trace list --format raw --no-progress | jq 'sort_by(-.duration) | .[0:5]'
px trace list --include-notes --format raw --no-progress | jq '.[].notes'
px trace get <trace-id> --format raw | jq .
px trace get <trace-id> --format raw | jq '.spans[] | select(.status_code != "OK")'
px trace get <trace-id> --include-notes --format raw | jq '.notes'
px trace annotate <trace-id> --name reviewer --label pass
px trace annotate <trace-id> --name reviewer --score 0.9 --format raw --no-progress
px trace annotate <trace-id> --name reviewer --label pass --identifier "<coding-annotation-id>"  # tag with a coding annotation identifier
px trace add-note <trace-id> --text "needs follow-up"
px trace add-note <trace-id> --text "needs follow-up" --identifier "<coding-annotation-id>"  # tag + upsert on identifier
px trace-annotations delete --identifier "<coding-annotation-id>" --all -y            # nuke every annotation tied to this coding annotation identifier
```

`px trace get` takes the full OpenTelemetry trace ID, not a prefix, and returns every span in the trace.

`px <entity>-annotations delete` requires `--all` or both `--start-time` and `--end-time` and emits `{deleted: true, target, filter}` on success.

### Trace JSON shape

```
Trace
  traceId, status ("OK"|"ERROR"), duration (ms), startTime, endTime
  annotations[] (with --include-annotations, excludes note)
    name, result { score, label, explanation }
  notes[] (with --include-notes)
    name="note", result { explanation }
  rootSpan  — top-level span (parent_id: null)
  spans[]
    name, span_kind ("LLM"|"CHAIN"|"TOOL"|"RETRIEVER"|"EMBEDDING"|"AGENT"|"RERANKER"|"GUARDRAIL"|"EVALUATOR"|"DECISION"|"UNKNOWN")
    status_code ("OK"|"ERROR"|"UNSET"), parent_id, context.span_id
    notes[] (with --include-notes)
      name="note", result { explanation }
    attributes
      input.value, output.value          — raw input/output
      llm.model_name, llm.provider
      llm.token_count.prompt/completion/total
      llm.token_count.prompt_details.cache_read
      llm.token_count.completion_details.reasoning
      llm.input_messages.{N}.message.role/content
      llm.output_messages.{N}.message.role/content
      llm.invocation_parameters          — JSON string (temperature, etc.)
      exception.message                  — set if span errored
```

## Spans

```bash
px span list --limit 20                                    # recent spans (table view)
px span list --last-n-minutes 60 --limit 50                # spans from last hour
px span list --since 2025-01-15T00:00:00Z --limit 50       # spans since a timestamp
px span list --since 2025-01-15T00:00:00Z --until 2025-01-16T00:00:00Z --limit 50  # time range (until is exclusive)
px span list --span-kind LLM --limit 10                    # only LLM spans
px span list --status-code ERROR --limit 20                # only errored spans
px span list --name chat_completion --limit 10             # filter by span name
px span list --trace-id <id> --format raw --no-progress | jq .   # all spans for a trace
px span list --span-id <id> <id> --format raw --no-progress | jq .  # fetch specific spans by ID (server >= 19.6.0)
px span list --parent-id null --limit 10                   # only root spans
px span list --parent-id <span-id> --limit 10              # only children of a span
px span list --include-annotations --limit 10              # include annotation scores
px span list --include-notes --limit 10                    # include span notes
px span list --attribute llm.model_name:gpt-4 --limit 10  # filter by string attribute
px span list --attribute llm.token_count.total:500 --limit 10  # filter by numeric attribute
px span list --attribute 'user.id:"12345"' --limit 10     # force string match for numeric-looking value
px span list --attribute session.id:sess:abc:123 --limit 20  # colon in value OK (split on first colon only)
px span list --attribute llm.model_name:gpt-4 --attribute session.id:abc --limit 10  # AND multiple filters
px span list output.json --limit 100                       # save to JSON file
px span list --format raw --no-progress | jq '.[] | select(.status_code == "ERROR")'
px span annotate <span-id> --name reviewer --label pass
px span annotate <span-id> --name checker --score 1 --annotator-kind CODE  # HUMAN (default), LLM, CODE, DECISION, AGENT
px span annotate <span-id> --name reviewer --label pass --annotator-kind AGENT     # an agent is recording the verdict (server >= 21.0.0)
px span annotate <span-id> --name reviewer --label pass --identifier "<coding-annotation-id>"  # tag with a coding annotation identifier
px span add-note <span-id> --text "verified by agent"
px span add-note <span-id> --text "verified by agent" --identifier "<coding-annotation-id>"  # tag + upsert on identifier
px span-annotations delete --identifier "<coding-annotation-id>" --all -y           # nuke every annotation tied to this coding annotation identifier
```

`span list` orders by ingestion (newest first), not `start_time`; they diverge for late-arriving spans (backfills, replays). To sort by `start_time` (server >= 20.16.0), call REST and keep `sort`/`order` fixed across `next_cursor` pages:

```bash
curl -s -H "Authorization: Bearer $PHOENIX_API_KEY" \
  "$PHOENIX_ENDPOINT/v1/projects/my-project/spans?sort=start_time&order=desc&limit=20"
```

### Span JSON shape

```
Span
  name, span_kind ("LLM"|"CHAIN"|"TOOL"|"RETRIEVER"|"EMBEDDING"|"AGENT"|"RERANKER"|"GUARDRAIL"|"EVALUATOR"|"DECISION"|"UNKNOWN")
  status_code ("OK"|"ERROR"|"UNSET"), status_message
  context.span_id, context.trace_id, parent_id
  start_time, end_time
  attributes
    input.value, output.value          — raw input/output
    llm.model_name, llm.provider
    llm.token_count.prompt/completion/total
    llm.input_messages.{N}.message.role/content
    llm.output_messages.{N}.message.role/content
    llm.invocation_parameters          — JSON string (temperature, etc.)
    exception.message                  — set if span errored
  annotations[] (with --include-annotations, excludes note)
    name, result { score, label, explanation }
  notes[] (with --include-notes)
    name="note", result { explanation }
```

## Sessions

```bash
px session list --limit 10 --format raw --no-progress | jq .
px session list --order asc --format raw --no-progress | jq '.[].session_id'
px session list --include-annotations --include-notes --format raw --no-progress | jq '.[].notes'
px session get <session-id> --format raw | jq .
px session get <session-id> --include-annotations --format raw | jq '.session.annotations'
px session get <session-id> --include-notes --format raw | jq '.session.notes'
px session annotate <session-id> --name reviewer --label pass
px session annotate <session-id> --name reviewer --score 0.9 --format raw --no-progress
px session annotate <session-id> --name reviewer --label pass --identifier "<coding-annotation-id>"  # tag with a coding annotation identifier
px session add-note <session-id> --text "verified by agent"
px session add-note <session-id> --text "verified by agent" --identifier "<coding-annotation-id>"  # tag + upsert on identifier
px session-annotations delete --identifier "<coding-annotation-id>" --all -y              # nuke every annotation tied to this coding annotation identifier
px session delete <session-id> -y                                                        # requires PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true
```

`session list` has no filter flag. To select sessions by shape — error counts,
token totals, tool use, annotation labels — use the session filter expression
language through GraphQL (see [Session filter expressions](#session-filter-expressions)).

### Session JSON shape

```
SessionData
  id, session_id, project_id
  start_time, end_time
  token_count_prompt, token_count_completion, token_count_total  — cumulative across all LLM spans in the session (int, default 0)
  annotations[] (with --include-annotations, excludes note)
    name, result { score, label, explanation }
  notes[] (with --include-notes)
    name="note", result { explanation }
  traces[]
    id, trace_id, start_time, end_time
```

## Datasets / Experiments / Prompts

```bash
px dataset list --format raw --no-progress | jq '.[].name'
px dataset get <name> --format raw | jq '.examples[] | {input, output: .expected_output}'
px dataset get <name> --split train --format raw | jq .    # filter by split
px dataset get <name> --version <version-id> --format raw | jq .
px dataset upload rows.jsonl --name <name> --input-keys question --format raw --no-progress | jq .dataset_id
px dataset-versions list <name-or-id> --format raw --no-progress | jq '.[].version_id'
px dataset-labels list --dataset <name-or-id> --format raw --no-progress | jq '.[].name'
px dataset-labels add --dataset <name-or-id> --label <label-id>
px dataset-labels remove --dataset <name-or-id> --label <label-id>
px dataset-labels replace --dataset <name-or-id> --label <label-id> --label <another-label-id>
px dataset-labels replace --dataset <name-or-id> --clear
px experiment list --dataset <name> --format raw --no-progress | jq '.[] | {id, name, failed_run_count}'
px experiment get <id> --format raw --no-progress | jq '.[] | select(.error != null) | {input, error}'
px experiment export <id> --format csv --output runs.csv   # the server's JSON or CSV export of the runs, written as is
px prompt list --format raw --no-progress | jq '.[].name'
px prompt get <name> --format text --no-progress   # plain text, ideal for piping to AI
px prompt get <name> --format json --no-progress | jq '.invocation_parameters[.invocation_parameters.type].temperature = 0' | px prompt create --name <name> --file - --format raw --no-progress | jq -r .id   # edit a prompt and save it as a new version
px prompt-versions list <name-or-id> --limit 10 --format raw --no-progress | jq '.[].id'
px prompt tag <version-id> --tag production --description "Current release" --format raw --no-progress
px decision list --name triage --format raw --no-progress | jq '.[].name'
px decision list --label support --format raw --no-progress   # --label takes a label name or ID
px decision get <name> --tag production --format raw --no-progress | jq '{version_number, variables, questions: [.questions[].name]}'
```

`dataset-versions list` fetches all pages unless `--limit` is set. JSON/raw output
is an array of full version objects (`version_id`, `description`, `metadata`,
`created_at`). A dataset with no versions yet returns `[]`; unknown dataset names
exit nonzero. Use the IDs with `dataset get --version`.

`dataset-labels` manages assignments of existing labels (Phoenix server >= 17.16.0).
Dataset names and GlobalIDs are accepted directly; labels use GlobalIDs.
Find label IDs with `GET /v1/dataset_labels`, or use the configured CLI connection:

```bash
px api graphql '{ datasetLabels(first: 50) { edges { node { id name } } pageInfo { hasNextPage endCursor } } }'
```

Use `node.id` with `--label`. If `hasNextPage` is true, repeat with `after: "<endCursor>"`.
Add/remove are idempotent. Remove preserves the global label. Replace sets all
assignments; `--clear` explicitly removes them all and cannot be combined with `--label`.
JSON/raw output is a label array for list/replace, a label object for add, and
`{dataset_identifier, label_id}` for remove (the API returns no body).
HTTP failures preserve the server's JSON or plain-text detail so agents can distinguish dataset and label errors.

`prompt-versions list` fetches all pages unless `--limit` is set. JSON/raw output is
an array of full version objects. `created_at` is absent on older servers (blank
in pretty output); tags are not included. Use the IDs with `prompt get --version`.
Missing prompts exit nonzero. JSON/raw errors go to stderr as
`{ error, code, hint? }`.

`prompt tag` creates the tag, or moves it if another version of the prompt has it,
and prints `{ prompt_version_id, name }` plus `description` only when one was
sent (no create/move flag; the server returns no body). Omitting `--description`
keeps the tag's existing description. Tag names: lowercase letters, digits,
`-`, `_`.

## Annotation Configs

Full CRUD: `list`, `get`, `create`, `update`, `delete`. Types are `CATEGORICAL` (labels + optional scores), `CONTINUOUS` (numeric range), `FREEFORM` (free text).

```bash
px annotation-config list                                                # all configs (table view)
px annotation-config list --format raw --no-progress | jq -r '.[].name' # config names as JSON
px annotation-config get response-quality --format raw --no-progress     # one config by name or ID

# create — categorical (scored labels), continuous (numeric range), or freeform (free text)
px annotation-config create --type CATEGORICAL --name response-quality --value good=1 --value bad=0
px annotation-config create --type CONTINUOUS --name confidence --lower-bound 0 --upper-bound 1
px annotation-config create --type FREEFORM --name reviewer-notes --description 'Free-form reviewer feedback'

# update by name or ID — only the fields you pass change; type is immutable
px annotation-config update response-quality --name answer-quality --optimization-direction MAXIMIZE
px annotation-config update response-quality --value good=1 --value acceptable=0.5 --value bad=0
px annotation-config update response-quality --description "Updated" --format raw --no-progress | jq -r '.id'

# delete by ID — requires PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true; --yes skips the prompt
px annotation-config delete QW5ub3RhdGlvbkNvbmZpZzoxMjM= --yes
```

Categorical values are specified the same way in `create` and `update`: repeatable `--value label[=score]` (score optional), or a single `--values '<json>'` payload — mutually exclusive. `update` fetches the existing config, merges your flags, and writes the full body back via `PUT /v1/annotation_configs/{id}`; it requires at least one field flag. Other type-specific flags: `--lower-bound`/`--upper-bound` (CONTINUOUS/FREEFORM), `--threshold` (FREEFORM). Invalid input (bad flags, type mismatches, malformed values) exits `3` (`INVALID_ARGUMENT`) with a `{error, code, hint?}` JSON envelope on stderr in `raw`/`json` mode. `get`/`create`/`update` output the config object (single object in `raw`/`json`, not an array).

## Evaluators

Shared evaluator definitions (LLM, code, built-in) that projects and datasets bind. Requires Phoenix server >= 21.0.0; older servers fail fast with exit `1` and a message naming the required version. Ids are typed GlobalIDs (`CodeEvaluator:…`, `LLMEvaluator:…`, `BuiltInEvaluator:…`). Create a definition here, then bind it to projects and datasets by its id; deleting a binding never deletes the definition.

```bash
px evaluator list --format raw --no-progress | jq '.[] | {id, type, name}'
px evaluator list --type code --name exact-match --format raw --no-progress | jq -r '.[0].id'   # --type llm|code|builtin
px evaluator get Q29kZUV2YWx1YXRvcjoy --format raw --no-progress                                 # one definition; inspect .type

# create an LLM evaluator that runs an existing prompt version (create the prompt through the prompts API first)
px evaluator create --type llm --name correctness --prompt-version-id <prompt-version-id> --description correctness \
  --output-configs '[{"type":"CATEGORICAL","name":"correctness","optimization_direction":"MAXIMIZE","values":[{"label":"correct","score":1},{"label":"incorrect","score":0}]}]'

# create a code evaluator from a file; find a sandbox first, and --if-not-exists reuses an evaluator that already has the name
px sandbox-config list --language PYTHON --format raw --no-progress | jq -r 'map(select(.is_usable))[0].id'
px evaluator create --type code --name exact-match --language PYTHON --sandbox-config-id <id> --file evaluator.py --input-mapping '{"literal_mapping":{},"path_mapping":{"output":"output"}}' \
  --output-configs '[{"type":"CONTINUOUS","name":"score","optimization_direction":"MAXIMIZE"}]' --if-not-exists --format raw --no-progress | jq -r '.id'

# update fields; --type llm|code picks the patch shape
px evaluator update Q29kZUV2YWx1YXRvcjoy --type code --description "Exact string match"

# deploy new source as a new immutable version; unchanged source returns the existing version
px evaluator version list Q29kZUV2YWx1YXRvcjoy --format raw --no-progress | jq '.[0].id'
px evaluator version create Q29kZUV2YWx1YXRvcjoy --file evaluator.py --expected-current-version <version-id>

# delete an unbound LLM or code evaluator (an LLM evaluator's prompt is kept) — requires PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true; refused with 409 while bound
px evaluator delete Q29kZUV2YWx1YXRvcjoy --yes
```

An LLM evaluator's prompt version must define a function tool named after each output config, with a `tool_choice` that lets the model call all of them (such as `one_or_more`). The model answers each output by calling its tool with one of the output's labels. A `create`, or an `update` that changes the prompt version or output configs, that breaks this rule is refused with `invalid_argument`, and the message names the outputs left unanswered and the tools the prompt defines.

Errors carry the server's explanation and exit `1` for any of these — not found, a name clash, a validation error, and so on; only invalid flags (`3`) and rejected credentials (`4`) get their own codes. In `raw`/`json` mode they are a `{error, code, status, problem_code, problem_reason, existing_id, problem}` JSON envelope on stderr: `problem_code` is the server's stable code (`already_exists`, `validation_error`, `conflict`, `not_found`, `invalid_argument`), `problem_reason` is a finer condition under it when the server sends one (e.g. `still_bound`), `existing_id` names the resource holding a taken name, and `problem` is the full parsed body, every field included. `--if-not-exists` on `create` sidesteps the name-clash case rather than requiring a stderr parse.

### Dataset bindings

Attach evaluators to a dataset so experiments on it are scored. Ids are `DatasetEvaluator:…` GlobalIDs; the dataset is a name or GlobalID. A binding references an existing definition by `--evaluator-id`; create LLM and code definitions with `px evaluator create` first. A taken name fails with `already_exists` and the envelope's `existing_id`.

```bash
px dataset evaluator list golden-questions --format raw --no-progress | jq '.[] | {id, name, evaluator_id}'
px dataset evaluator get RGF0YXNldEV2YWx1YXRvcjox --format raw --no-progress

# attach an existing LLM, code, or built-in evaluator
px dataset evaluator create golden-questions --name exact-match --evaluator-id Q29kZUV2YWx1YXRvcjoy --input-mapping '{"literal_mapping":{},"path_mapping":{"output":"output"}}'

# change binding overrides only; --inherit-* flags send null to fall back to the definition
px dataset evaluator update RGF0YXNldEV2YWx1YXRvcjox --description "Exact match on answer" --inherit-output-configs

# detach — requires PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true.
# Removes the dedicated evaluator trace project and recorded evaluator traces;
# the definition, prompt, and dataset remain.
px dataset evaluator delete RGF0YXNldEV2YWx1YXRvcjox --yes
px dataset evaluator delete RGF0YXNldEV2YWx1YXRvcjox RGF0YXNldEV2YWx1YXRvcjoy --dataset golden-questions --yes
```

### Project bindings (online evaluators)

Attach evaluators to a project so incoming spans, traces, or sessions are scored as they arrive. Ids are `ProjectEvaluator:…` GlobalIDs. A binding references an existing LLM or code definition by `--evaluator-id` (create one with `px evaluator create`). `--evaluation-target span|trace|session` is fixed at creation; `--sampling-rate` is a fraction in 0..1; `--filter-condition` is written in the target's filter language; `--evaluation-delay-seconds` (trace and session only, at least 10) is how long the record must be quiet first; `--no-tracing` stops writing a trace of each evaluation, which saves storage but leaves the binding's cost and evaluation time unmeasured. Invalid numbers exit `3` before any request.

```bash
px project evaluator list support-bot --format raw --no-progress | jq '.[] | {id, name, evaluation_target, enabled}'
px project evaluator get UHJvamVjdEV2YWx1YXRvcjox --format raw --no-progress

# attach an existing evaluator to score LLM spans, sampling a quarter of them
px project evaluator create support-bot --name toxicity --evaluation-target span --sampling-rate 0.25 --evaluator-id Q29kZUV2YWx1YXRvcjox --filter-condition "span_kind == 'LLM'"

# pause, resume, or retune a binding; --default-evaluation-delay sends null to restore the server default
px project evaluator update UHJvamVjdEV2YWx1YXRvcjox --disabled
px project evaluator update UHJvamVjdEV2YWx1YXRvcjox --enabled --sampling-rate 1
# stop (or resume) writing a trace of each evaluation
px project evaluator update UHJvamVjdEV2YWx1YXRvcjox --no-tracing
# the quiet period applies to trace and session bindings; a span binding rejects it
px project evaluator update UHJvamVjdEV2YWx1YXRvcjoy --evaluation-delay-seconds 120

# detach — requires PHOENIX_CLI_DANGEROUSLY_ENABLE_DELETES=true.
# Removes the dedicated evaluator trace project and recorded evaluator traces;
# the definition, prompt, source project, and its original traces remain.
px project evaluator delete UHJvamVjdEV2YWx1YXRvcjox --yes
px project evaluator delete UHJvamVjdEV2YWx1YXRvcjox UHJvamVjdEV2YWx1YXRvcjoy --project support-bot --yes
```

To see what a binding scored, query its `evaluations` over GraphQL. Each node is one span, trace, or session the binding judged, newest first by the trace's or session's start time, with the latest annotation under each of the binding's annotation names in `results` and the binding's own trace of that evaluation in `evaluatorTrace` (null when tracing is off):

```bash
px api graphql '{ node(id: "UHJvamVjdEV2YWx1YXRvcjox") { ... on ProjectEvaluator { evaluations(timeRange: {start: "2026-12-01T00:00:00Z"}, first: 50) { edges { node { startTime target { __typename ... on Span { spanId } ... on Trace { traceId } ... on ProjectSession { sessionId } } results { name label score explanation } evaluatorTrace { traceId } } } } } } }' | jq '.data.node.evaluations.edges[].node'
```

## GraphQL

For ad-hoc queries not covered by the commands above. Output is `{"data": {...}}`.

```bash
px api graphql '{ projectCount datasetCount promptCount evaluatorCount }'
px api graphql '{ projects(first: 50) { edges { node { name traceCount tokenCountTotal } } } }' | jq '.data.projects.edges[].node'
px api graphql '{ datasets(first: 50) { edges { node { name exampleCount experimentCount } } } }' | jq '.data.datasets.edges[].node'
px api graphql '{ evaluators(first: 50) { edges { node { name kind } } } }' | jq '.data.evaluators.edges[].node'
# evaluator kind values: "LLM" | "CODE" | "BUILTIN"
# CODE = server-side code evaluator running in a sandbox; BUILTIN = pre-built server evaluator

# Introspect any type
px api graphql '{ __type(name: "Project") { fields { name type { name } } } }' | jq '.data.__type.fields[]'
```

Key root fields: `projects`, `getProjectByName(name:)`, `datasets`, `prompts`, `evaluators`, `projectCount`, `datasetCount`, `promptCount`, `evaluatorCount`, `viewer`.

Every connection field (`projects`, `datasets`, `spans`, ...) requires `first`, at most 1000. To get the next page, pass `pageInfo { endCursor }` as `after`. Page sizes of nested connections multiply, and the server rejects an operation whose estimate exceeds 1,100,000 nodes; reduce page sizes or split the query.

`getProjectByName(name:)` targets one project; `projects(first: 1)` picks an
arbitrary one. There is no `traces` connection: to list traces, query `spans`
with `filterCondition: "parent_span is None"`, which keeps root spans, as the
UI's traces table does. See [Filter expressions](#filter-expressions) below.

### Filter expressions

`spans`, `sessions`, and the project aggregates take filter conditions: Python
boolean expressions compiled server-side. There are three languages, and the
argument picks the language. Read
[references/filter-expressions.md](references/filter-expressions.md) before
writing a condition; it has the full vocabulary, operators, and compiled
examples for each.

| Argument | Matches | Names come from |
| -------- | ------- | --------------- |
| `filterCondition` | individual spans | the exhaustive table in the reference |
| `traceFilterCondition` | whole traces | `traceFilterVocabulary` |
| `sessionFilterCondition` | sessions | `sessionFilterVocabulary` |

**Root spans.** There is no `traces` connection and no root-span argument.
`filterCondition: "parent_span is None"` keeps root spans, including orphans
whose parent was never received, and is what the UI's traces table runs;
`parent_id is None` keeps only spans with no parent id. A root span is usually
one per trace, and either clause composes with the rest of the filter:

```bash
px api graphql '{
  getProjectByName(name: "default") { spans(
    first: 20
    filterCondition: "parent_id is None and status_code == \"ERROR\""
    sort: { col: startTime, dir: desc }
  ) { edges { node { spanId name latencyMs } } } }
}' | jq '.data.getProjectByName.spans.edges[].node'
```

**Annotations.** The accessor picks the level, and the wrong level matches
nothing:

| Accessor | Matches annotations on | Written by |
| -------- | ---------------------- | ---------- |
| `annotations["name"]` | the span itself | `px span annotate`, `px span add-note` |
| `trace_annotations["name"]` | the span's parent trace | `px trace annotate`, `px trace add-note` |
| `session_annotations["name"]` | the session (session filter only) | `px session annotate`, `px session add-note` |

```bash
px api graphql '{
  getProjectByName(name: "default") { spans(
    first: 20
    filterCondition: "parent_id is None and trace_annotations[\"quality\"].label == \"poor\""
  ) { edges { node { spanId name } } } }
}' | jq '.data.getProjectByName.spans.edges[].node'
```

**Traces.** `traceFilterCondition` keeps the spans of matching traces and
composes with `filterCondition`:

```bash
px api graphql '{
  getProjectByName(name: "default") { spans(
    first: 20
    filterCondition: "parent_id is None"
    traceFilterCondition: "error_count > 0 and latency_ms > 1000"
  ) { edges { node { spanId name latencyMs } } } }
}' | jq '.data.getProjectByName.spans.edges[].node'
```

**Sessions.** `px session list` has no filter flag, so selecting sessions by
shape goes through GraphQL:

```bash
px api graphql '{
  projects(first: 1) { edges { node { sessions(
    first: 10
    sessionFilterCondition: "num_traces > 5 and any(span.status_code == \"ERROR\" for span in spans)"
  ) { edges { node { sessionId numTraces numTracesWithError } } } } } }
}' | jq '.data.projects.edges[0].node.sessions.edges[].node'
```

**Discover names and validate.** The vocabularies are generated from the
compiler's own bindings, so they always match what compiles:

```bash
px api graphql '{ projects(first: 1) { edges { node { traceFilterVocabulary {
  name type category description iterableName } } } } }' \
  | jq '.data.projects.edges[0].node.traceFilterVocabulary[] | {name, type, category}'

px api graphql '{ projects(first: 1) { edges { node {
  validateSpanFilterCondition(condition: "parent_id is None") { isValid errorMessage }
  validateTraceFilterCondition(condition: "error_count > 0") { isValid errorMessage }
  validateSessionFilterCondition(condition: "num_traces > 5") { isValid errorMessage }
} } } }'
```

On fields that accept both levels (e.g. `Project.recordCount`),
`sessionFilterCondition` and `filterCondition` are mutually exclusive.

## Docs

Download Phoenix documentation markdown for local use by coding agents.

```bash
px docs fetch                                # fetch default workflow docs to .px/docs
px docs fetch --workflow tracing             # fetch only tracing docs
px docs fetch --workflow tracing --workflow evaluation
px docs fetch --dry-run                      # preview what would be downloaded
px docs fetch --refresh                      # clear .px/docs and re-download
px docs fetch --output-dir ./my-docs         # custom output directory
```

Key options: `--workflow` (repeatable, values: `tracing`, `evaluation`, `datasets`, `prompts`, `integrations`, `sdk`, `self-hosting`, `all`), `--dry-run`, `--refresh`, `--output-dir` (default `.px/docs`), `--workers` (default 10).
