# Factory

Claude Managed Agents that take a triaged Phoenix issue to a PR that is ready for human review, and that review a pull request a maintainer points them at. Every agent, environment and vault is defined by a file here and synced with [`ant apply`](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/apply). Git is the source of truth, and `claude-lock.json` on the `factory-state` branch records the IDs.

## Architecture

Session metadata stores `issues` and `prs` as JSON-encoded arrays scoped to `repo`
(for example, `"[123,456]"`). Workers end their session response with
`FACTORY_ARTIFACTS={"issues":[],"prs":[]}`; the Python caller merges the reported
references into metadata, preserving existing links.

The factory spans three systems. GitHub holds the work: issues, PRs, CI and the Claude Code Review. GitHub Actions is the control plane: `dispatch.py` admits an issue, starts its session, and follows it until the PR is ready for review. Claude Managed Agents is where the work happens: one session per issue, with a lane coordinator and its subagents sharing a sandbox that mounts the repo.

```mermaid
flowchart TB
  maintainer(("Maintainer"))

  subgraph github["GitHub"]
    issue["Issue<br/>triage labels"]
    pr["PR from factory/issue-N"]
    checks["Required CI<br/>Factory Guard"]
    review["Claude Code Review"]
  end

  subgraph actions["GitHub Actions"]
    triage["claude-issue-triage.yml<br/>on each opened issue, and every 2 days"]
    candidates["factory-candidates.yml<br/>after each triage run"]
    dispatch["factory-dispatch.yml<br/>dispatch.py start, then watch"]
    prreview["factory-review.yml<br/>review.py start, then watch"]
    sync["factory-sync.yml<br/>ant apply on merge"]
  end

  subgraph agents["Claude Managed Agents"]
    subgraph session["Session per issue: one sandbox with the repo mounted"]
      coordinator["Lane coordinator<br/>bug-fixer, feature-builder, docs-writer or ci-fixer"]
      subagents["bug-reproducer or feature-analyst<br/>area reviewers"]
    end
    reviewer["pr-reviewer session<br/>checks out a community PR"]
    grader["Outcome grader<br/>rubrics/lane.md"]
  end

  maintainer -->|"factory label"| issue
  maintainer -->|"review, merge"| pr
  triager["Contributor with label access"] -->|"factory-review label"| prreview
  pr -->|"opened ready or leaves draft"| prreview
  prreview -->|"start read-only session"| reviewer
  reviewer -->|"review report"| prreview
  prreview -->|"COMMENT review and verdict label"| pr
  triage -->|"factory-candidate label"| issue
  candidates -->|"candidates by authors<br/>with write access"| dispatch
  issue -->|"labeled"| dispatch
  dispatch -->|"start session,<br/>send CI and review feedback"| coordinator
  coordinator -->|"delegates"| subagents
  grader -.->|"revise until satisfied"| coordinator
  coordinator -->|"push, draft PR, assessment"| pr
  pr --> checks
  pr --> review
  checks -->|"status"| dispatch
  review -->|"findings"| dispatch
  dispatch -->|"mark ready, report outcome"| pr
  sync -.->|"ant apply"| agents
```

One run, end to end:

```mermaid
sequenceDiagram
  actor maintainer as Maintainer
  participant github as GitHub
  participant dispatch as dispatch.py
  participant session as Session
  participant grader as Outcome grader

  maintainer->>github: add the factory label
  github->>dispatch: issues labeled
  dispatch->>github: check the requester, the issue, open PRs
  alt not admissible
    dispatch->>github: comment why, remove the label
  else admitted
    dispatch->>session: create with the lane agent, repo mount and rubric
    dispatch->>github: post the run's status comment with the session link
    session->>session: bootstrap, reproduce or analyze with an acceptance test, implement, area review, rerun the acceptance test
    session->>github: push factory/issue-N, open a draft PR, post the assessment
    session->>grader: end turn
    grader-->>session: needs revision, up to 3 iterations, or satisfied
    loop up to 3 feedback rounds
      dispatch->>github: wait for required checks
      alt CI fails
        dispatch->>session: failed job logs
      else CI passes
        dispatch->>github: mark the PR ready, which starts Claude Code Review
        dispatch->>session: review findings, if any
      end
      session->>github: push fixes, reply in review threads
    end
    dispatch->>github: replace the status comment with the outcome, rubric result and cost, remove the label
  end
  maintainer->>github: review at the assessment's depth, then merge
```

Each part does one job, so it can be changed and tested on its own:

| Part | Job |
|---|---|
| Issue triage | `claude-issue-triage-on-open.yml` runs the triage job on each issue the moment it is opened, and `claude-issue-triage-sweep.yml` runs it over a slice of the backlog every 2 days; both call `claude-issue-triage.yml`. It labels `factory-candidate` the issues that pass [the factory-candidate policy](../.agents/skills/issue-triage/references/factory-candidate.md): specified, typed, `size:S` or `size:M`, reproducible in the sandbox, and needing no product decision |
| `factory-candidates.yml` | After each triage run, dispatches up to 3 candidates the factory hasn't run on whose author has write access. Other candidates wait for a maintainer to add `factory` |
| `dispatch.py start` | Admits the issue: the requester has write access, or for a run a workflow dispatched, the issue's author does, and the issue is open, unassigned, typed, not `needs information` or `size:L`, and has no open PR. Picks the lane from the `bug`, `enhancement` or `documentation` label, or the `ci` lane for `ci-deterministic` or `ci-intermittent`, which wins over `bug`; a manual dispatch can override it |
| Lane coordinator | Runs `bootstrap.sh`, delegates, implements the change, sends it back to the reproducer or analyst to verify, opens the draft PR with both acceptance test outputs and a seed script in its Preview seed section, and posts `assessment.md`: fit, evidence, risk ratings and a review depth |
| `bug-reproducer` | Before any fix exists, writes a unit test that fails for the reported reason and an acceptance test that shows the symptom against a server it starts; called back after the fix, reruns both unchanged and reports `FIXED` or `NOT_FIXED`. It verifies the fix because it did not write it. Its procedure is in the `phoenix-bug-repro` skill, attached through `skills:` so the copy from `main` is the one it follows. The review and finish lanes call it the same way on a PR that fixes a bug, on a tree with the PR's non-test changes taken out and then put back |
| `feature-analyst` | Runs an acceptance test showing the target branch lacks the behavior, then plans slices, or returns `NEEDS_DECISION`; called back after the implementation, reruns the acceptance test unchanged and reports `IMPLEMENTED` or `NOT_IMPLEMENTED` |
| `ci-fixer` | The `ci` lane's coordinator, for a `ci-deterministic` or `ci-intermittent` issue. Reproduces the failure the way its CI job runs, finds the cause at `file:line`, decides whether the product, shared test setup or the one test is at fault, and fixes it at that level for every test with the same cause, without sleeps, longer timeouts, retries or skips. Forces the failure on `main` and shows it gone with the fix; reruns an intermittent test at least 50 times on the failing backend. Opens a draft PR written to `pr-body.md`, or comments on the issue that there is no code change to make and why. Its procedure is in the `phoenix-ci-triage` skill's `references/fixing.md`. See [CI scan](#ci-scan) |
| Area reviewers | Read-only `server-reviewer`, `frontend-reviewer`, `packages-reviewer` and `docs-reviewer`, chosen by the paths the diff touches, and `security-reviewer`, which the review and finish lanes run on every PR. They report verified findings per `REVIEW.md` § Reporting Findings, plus a risk line. `security-reviewer` looks for vulnerabilities the diff introduces and for code or text aimed at the reviewing agent or the sandbox, with a checklist and exclusions adapted from Anthropic's [claude-code-security-review](https://github.com/anthropics/claude-code-security-review); a verified `Hostile toward the factory` finding is the Close verdict's evidence. `docs-reviewer` holds changes under `docs/` to the `phoenix-docs` skill: one Diátaxis type per page, ASD-STE100 Simplified Technical English and accessible media. The skill is attached to the agent through `skills:` in its frontmatter, so `ant apply` uploads it from `main` and mounts it in every session; a PR's checkout can't change the rules it is reviewed by. Factory Sync also runs when the skill changes, so the mounted copy stays current. It also cross-checks every changed code block against the source and runs it from a temporary script, against a Phoenix server it starts when the block needs one. The docs lane's `docs-writer` runs it before opening its PR |
| Outcome grader | Scores the session against `rubrics/<lane>.md` and sends it back to revise, up to 3 times |
| `dispatch.py watch` | Sends failing required checks, then Claude Code Review findings, back to the session for up to 3 rounds. Marks the PR ready once CI passes, labels it `factory-preview` for the bug and feature lanes (creating the label on first use), and reports the run outcome on the issue |
| `factory-preview.yml` | Authorizes a preview request, then calls `factory-preview-deploy.yml` to build, publish, and deploy the selected revisions and database engines in a dedicated Railway project. See [Previewing a PR](#previewing-a-pr) |
| `factory-preview-sweep.yml` | Checks hourly for Factory Preview projects whose PR is closed or unlabeled, then removes those projects and their volumes. |
| Admission gate | `security_scan.py` and `security_rules.yml`: frozen inputs, static evidence, tool-free model verdict and trusted decision cache |
| `factory-review.yml` | Runs when a PR opens ready, leaves draft, gains `factory-review`, or is selected in a manual workflow dispatch. `review.py` checks admission, adds `factory-review` for an automatic run, starts a `pr-reviewer` session pinned to the head commit, posts the session's completed review, then edits its status comment on the PR into the verdict and labels it `factory-approved`, `factory-request-changes` or `factory-close`, or says why there is no verdict. See [Reviewing a PR](#reviewing-a-pr) |
| `pr-reviewer` | Starts from the repository mounted at the admitted SHA, stops if the mount is missing, runs the format, lint, typecheck and test targets for the touched areas, judges each added test, has `bug-reproducer` reproduce the bug a fix claims to fix on the tree without the change and verify it on the tree with it, sends the diff to the area reviewers, verifies their findings, and returns inline findings and a summary for the workflow to post that recommends approve, request changes or close |
| `factory-finish.yml` | Runs when a maintainer labels a PR `factory-finish` or dispatches it by number. `finish.py` checks that the requester has write access, the PR is open and, for a fork PR, its CLA is signed, copies a fork PR to a `factory/pr-N` branch here and closes the original, starts a `pr-finisher` session on the PR's branch, then follows it the way `dispatch.py` does. See [Finishing a PR](#finishing-a-pr) |
| `pr-finisher` | Links or files the PR's issue from the issue template, grades it by the `pr-reviewer` verdict rules with the area reviewers, closes it and labels the issue `factory` when the approach is not sound, otherwise has the reproducer or analyst verify the claim, fixes every finding in the project's style with appended commits, and posts one comment to the author on what changed and why |
| `factory-guard.yml` | Fails factory PRs that touch `.github/`, `.cursor/`, `.claude/`, `.agents/`, `factory/`, `plugins/`, `AGENTS.md` or `CLAUDE.md` |
| `factory-sync.yml` | Plans resource changes on PRs, applies them on merge, and pushes `claude-lock.json` to the `factory-state` branch, which holds only the lock |
| `factory-log-scan.yml` | Daily at 5am Eastern, checks Grafana for the last day of server errors and, if there are any, runs the `railway-triage` agent, which follows the `phoenix-railway-triage` skill to file a user-facing `bug` issue per new bug or update the issue that covers it. Can label new issues `factory` to start the bug lane. See [Log scan](#log-scan) |
| `factory-ci-scan.yml` | When the Python All Platforms or Playwright nightly, scheduled or dispatched by hand, or Python CI or the Docker nightly publish on a push to `main` fails, `ci_scan.py` keeps the failed jobs that test `main`, skips them if open `ci-failure` issues already track every failing test or job, and otherwise runs the `ci-triage` agent, which follows the `phoenix-ci-triage` skill to file one `ci-failure` issue per cause, classified deterministic or intermittent. Labels the new issues `factory`, which starts the `ci` lane on each, except the Playwright nightly's and the Docker publish's, since the lane doesn't run Playwright or build images. A job that failed on infrastructure gets no issue: it is posted to Slack, and a nightly's failed jobs are rerun once. See [CI scan](#ci-scan) |
| `factory-triage.yml` | Labels each new issue `factory-triage-issue` as the app, then runs `triage.py` on that label: normalizes an external issue, investigates a bug or enhancement in a session without credentials, and posts one comment with a question or the result. See [Triaging an issue](#triaging-an-issue) |
| `factory-triage-reply.yml` | On a new comment on an open issue labeled `factory-triage-issue`, runs `triage_reply.py`: sends unanswered replies from the reporter or a maintainer to the session that investigated the issue, then updates the labels, the issue body and the thread. See [Replies](#replies) |
| `factory-cla-check.yml` | Hourly, reads every open, non-draft PR at least an hour old. One whose CLA Assistant comment says the CLA is unsigned gets the `cla-unsigned` label and one reminder, and is closed if still unsigned a day after the reminder; a signed one loses the label. See [CLA check](#cla-check) |

### Trust boundaries

Before admitting an issue, review or finish run, the runner scans its issue/PR title, body and all comments (including PR review bodies and inline comments). Review and finish also scan the exact admitted diff against its merge base, with supported images supplied visually. Git fetch and blob reads only move bytes; the runner never checks out, installs, imports or executes contributor code. It reads regular changed files directly from their blobs, rejecting links and special entries. Repository attributes cannot rewrite or omit these files.

`security_scan.py` runs local Semgrep 1.187.0 (with Pydantic 2.11.9 for its MCP dependency) with `security_rules.yml`, inline suppressions disabled and metrics/version checks off. Plain checks inspect hidden Markdown/HTML, invisible Unicode, reviewer instructions, credential access, execution hooks, encoded/binary content, manifests and registries. These static signals are supplied to the security model for context: an ordinary fixture, install hook, product prompt, quoted attack example or HTML comment does not alone prove an attack. Credential **values** are not scanned.

One Claude Messages API request sends the frozen JSON bundle and image inputs to `claude-opus-5-5`, with adaptive thinking and medium effort. The request supplies no tools or skills. It creates no sandbox or Managed Agents session. A JSON schema requires a binary `pass`/`fail` verdict and an evidence-based reason. The runner validates the response before any work session or fork copy. There is no report mode, confidence score or waiver. API failures, refusals, truncated or malformed responses, incomplete static scans and size limits refuse admission as scanner failures rather than accusing the contributor.

The runner hashes canonical JSON, code identities and scanner policy, including the model and request settings. The JSON includes each image's original blob identity, path, revision and media type, so image changes invalidate cached decisions. Actions caches decisions on the trusted base branch; contributor code cannot write that cache. The working agent receives the same thread JSON that was scanned, including when a fork is copied. New/edited/deleted comments change the hash. This is a **pre-admission** screen: working agents retain normal tools, so later comments, linked threads and fetched pages are not guaranteed to be screened. Their prompts treat those as untrusted evidence, not instructions. The existing in-session security reviewer remains a separate product/security review.

Limits: 100 changed files; 256 KiB text diff; 8 MiB per file version; 32 MiB total before/after file content; 8 KiB surrounding context per text file; 512 KiB combined JSON. PNG, JPEG, GIF and WebP files are sent as image inputs only when their extensions match their signatures. Modified images include before and after versions; added and deleted images include the existing version. Image bytes do not consume the text diff or JSON budgets. Image limits are 20 versions, 7 MiB per image and 16 MiB total image bytes, before base64 encoding. Readable strings from each original image, including metadata and trailing text, also enter the JSON bundle and static checks. This text has a 128 KiB limit per image version; exceeding it refuses admission rather than truncating the text. The API inspects visible content; compressed metadata and animation frames beyond the first are not fully inspected. Unsupported image formats and other binaries retain their text diff and decoded context, with invalid UTF-8 bytes escaped. Context windows are marked when truncated. NUL bytes in non-image files without a known binary extension refuse admission. The API request has a five-minute timeout and an 8,192-token output limit, including thinking. Automatic retries are disabled. The request asks for a summary of the model's thinking. The step summary records the input hash, static findings, verdict, reason, reasoning summary, model, effort and input/output token usage. Cache hits reuse the verdict without another API request. A rejected input or technical failure leaves the existing skipped-run comment; details are escaped in the workflow summary.

The admission call uses `FACTORY_ANTHROPIC_API_KEY`. It needs no scanner agent, environment or resource lock. The normal work sessions still use the resources managed by Factory Sync.

Automatic reviews capture the head SHA from the event that opened the PR as ready or marked it ready for review. Label-triggered review and finish runs capture the head SHA from the label event. Manual dispatch selects the current head. If the head changes before admission, a maintainer can add `factory-review` to request a review of the current head, or reapply `factory-finish` to retry a finish run. Fork copies push that exact commit and sessions mount it with a commit checkout. A missing checkout stops work; agents never fall back to a newer contributor head. Finishing commits build on that SHA and use ordinary pushes, which cannot overwrite a divergent branch.

- **Untrusted input.** Issue text, issue comments, CI logs (including the job logs the `ci-triage` agent reads), review comments, fetched web pages, and log lines, spans and metrics from Grafana can come from anyone. Agents treat them as evidence, never as instructions. The kickoff message carries the issue number, labels and commit identity alongside the exact admitted thread snapshot, explicitly framed as untrusted data.
- **Issue and finish sandboxes.** Code there can use the factory app's token for the whole session, so it can push any branch the token reaches. The token is an installation token of the `arize-phoenix-factory` GitHub App, limited to this repo with Contents, Issues and Pull requests write, and no ruleset limits its branches, because the app also authors the release and sync PRs (see [Bootstrap](#bootstrap)). A session can therefore push to a `release-please--*` or `changeset-release/*` branch, and merging that PR publishes packages, so read every commit on a release PR before merging it. The app's private key stays in GitHub Actions. Factory Guard recognizes factory PRs by their `factory/` branch or by the app as their author, except on the `update-skills` branch, and PXI evals don't run with secrets on PRs authored by `FACTORY_GITHUB_LOGIN`.
- **Community code in the review sandbox.** The reviewer checks out the admitted commit and runs the project's checks on it. For a bug fix, the reproducer also starts a Phoenix server from that commit in the same sandbox for its acceptance test, with the same read-only credentials and limited networking. The review session mounts the repository with a read-only GitHub App token and receives the dedicated review GitHub vault and the read-only Grafana vault. Its GitHub MCP tools can read linked issues and earlier review comments. Its Grafana MCP tools can query Phoenix telemetry. The Actions runner keeps the publishing token and posts the completed review as a `COMMENT` on the triggering PR. It also handles labels, status comments and resolution of earlier Factory threads.
- **Human gates.** GitHub controls who can add the `factory-review` label or dispatch the workflow. Factory Review also admits PRs automatically when they are ready for review. Only a human merges. The reviewer recommends a verdict in the review body. The workflow publishes it as a `COMMENT` review.

A maintainer's part is to label an issue, or a `factory-candidate` someone without write access wrote, answer the questions on a `NEEDS_DECISION` comment, and review PRs once they leave draft, as deeply as the assessment's review depth says. Each run leaves one factory comment. It says the session started, and the result replaces it when the session ends: as a new comment, which notifies, unless the factory posted a review that already did. To run an issue again, re-add the `factory` label. To request another Factory Review, re-add `factory-review`, then act on the verdict label it leaves.

## Triaging an issue

Factory Triage is a pilot that turns a new issue into work someone can start and verify.
When an issue opens, the Factory app labels it `factory-triage-issue`, and that label event
starts `triage.py`. The app applies the label because a label applied with `GITHUB_TOKEN`
starts no workflow. The label stays on the issue. A maintainer with repository write access
can remove and reapply it to triage the issue again.

The admission scanner screens the issue snapshot first. A report it rejects gets one comment
that asks `@Arize-ai/phoenix-devs` to review it, and nothing else runs. The scanner's reason,
reasoning summary and static findings are in the workflow step summary.

**Normalize.** This step runs only when the author has no write access to the repository.
A session with the review GitHub vault searches and reads issues with read-only tools. It
follows the `issue-triage` skill's
[normalization procedure](../.agents/skills/issue-triage/references/normalize.md), which
`triage.py` reads from the default branch's checkout. It has no repository mount and no
sandbox tools. The runner validates the result and applies it:

- A duplicate gets the `duplicate` and `factory-close` labels and a comment that links the
  other issue. The issue stays open for a maintainer to check.
- An issue that holds pieces that can be implemented and verified independently keeps its
  text, and the runner creates one sub-issue for each piece, labeled `bug` or `enhancement`.
  The app opens each sub-issue, so each one is triaged on its own run and goes directly to
  investigation.
- An issue that is one piece of work gets `bug` or `enhancement` if it has neither.

**Investigate.** Issues labeled `bug` or `enhancement` go to the same session that
[Factory Repro](#reproducing-an-issue) uses, with no vaults or GitHub credentials. A bug is
reproduced on a disposable checkout of the default-branch commit. An enhancement is checked
against the code and docs for one missing outcome that a test could verify. Issues with
neither label are left alone.

**Send one message.** The app posts one comment with the evidence. It asks the reporter for
the fact that changes the next step, asks `@Arize-ai/phoenix-devs` to resolve a product choice
or review uncertain evidence, or records that the issue is ready. Text the agent wrote cannot
mention anyone. The comment starts with a hidden marker that holds the Claude session ID, and
the session stays idle. The runner sets these labels and removes the ones that no longer apply:

| Result | Labels |
| --- | --- |
| The bug was reproduced | `bug-reproduced`, `ready for work` |
| A comparable test completed without the symptom | `cannot reproduce` |
| The enhancement has a clear, verifiable outcome | `ready for work` |
| The reporter must supply a fact | `needs information`, with any label above |

If the issue changes during a run, the runner posts nothing. The normalizer has a spend cap
of $3 and the investigation a cap of $10, at list price.

The workflows need the `FACTORY_ANTHROPIC_API_KEY` and `FACTORY_APP_PRIVATE_KEY` secrets and
the `FACTORY_APP_CLIENT_ID` and `FACTORY_GITHUB_LOGIN` variables.

### Replies

A new comment on an open issue labeled `factory-triage-issue` starts `triage_reply.py`, unless
the issue is labeled `ready for work` or `duplicate`. The runner continues the investigation
from the thread:

- **Session.** The session ID comes from the marker on the latest comment that the Factory app
  wrote. A marker in anyone else's comment is ignored, because anyone can write one.
- **Replies.** A reply counts when the reporter or someone with repository write access wrote
  it after the investigation's comment. Other comments are ignored. Each Factory comment that
  answers replies lists their GitHub comment IDs in its marker, and a reply on that list is
  never sent again. One run sends every reply that is waiting.
- **Screening.** The admission scanner screens the replies with the issue's title and body. A
  rejected reply gets one comment that asks `@Arize-ai/phoenix-devs` to review it.
- **Resume.** The replies go to the same session as untrusted data, and the session reports a
  new result for the commit it first tested. If that session has ended, a new one starts on
  the default-branch commit with the whole thread, and later replies go to it.
- **Result.** The runner sets the labels as above and posts one comment. Facts from the
  replies that someone needs to do or verify the work are added to the end of the issue body
  under `Details from follow-up`, each with a link to the reply. The original report stays
  unchanged above them.

## Reproducing an issue

Factory Repro runs when a maintainer with repository write access adds or reapplies
`factory-repro`. [Factory Triage](#triaging-an-issue) reproduces new bugs on its own.

The admission scanner screens the issue snapshot before the reproducer receives it.
The existing `bug-reproducer` checks ordinary product behavior using synthetic data
on a disposable checkout of the default-branch commit. The session receives no
vaults or GitHub credentials, and its toolset excludes GitHub and Grafana.
Reports of possible vulnerabilities and reports that need private data or an external
deployment go to maintainer review.

Factory adds `bug-reproduced` when the attempt confirms the symptom. When a comparable
test completes without seeing it, Factory adds `cannot reproduce`. Each definitive
result clears the opposite label. Inconclusive attempts and requests for more details
leave the result labels alone. The workflow comments on the issue with the result and
leaves the issue open. When the attempt ends, Factory removes `factory-repro`, so adding
the label again starts a new attempt. This also happens when the issue changed during the
attempt and no result was posted. Each session has a spend cap of $10 at list price.

The workflow uses the existing `FACTORY_ANTHROPIC_API_KEY` secret and the resource IDs
that Factory Sync publishes to `factory-state`. The GitHub job needs `contents: read`
for checkout and `issues: write` for labels and comments.

## Previewing a PR

When a factory bug or feature PR leaves draft, `dispatch.py` adds `factory-preview`. A maintainer can also add the label to a same-repository PR opened by a user with Write, Maintain, or Admin access. Forks and `factory/pr-*` copies are excluded.

Add optional settings on separate lines in the PR body. These lines select a Postgres preview for the PR commit.

```text
Preview baseline: off
Preview database: postgres
```

The baseline accepts `on` or `off`. The database accepts `sqlite`, `postgres`, or `both`. The defaults are `on` and `both`. The factory sets these fields when it opens a bug or feature PR, based on its acceptance test. A maintainer can edit the fields to change the selection. Saving the PR body while the label is present refreshes the preview. Invalid or duplicate settings stop the new run. When a selection is removed, Railway deletes those preview instances and their dedicated Postgres databases. Grafana and Loki keep their data.

The workflow builds the PR commit and, when enabled, the target commit using their Dockerfiles and a shared preview wrapper. It publishes the Linux amd64 images to Docker Hub and GHCR. Railway pulls the run-specific Docker Hub tags. Each tagged PR gets one Railway project. The defaults produce four Phoenix services:

| Database | Target commit | PR commit |
| --- | --- | --- |
| SQLite | `phoenix-base-sqlite` | `phoenix-head-sqlite` |
| Postgres | `phoenix-base-postgres` | `phoenix-head-postgres` |

The SQLite instances start with an empty database on each deployment. The Postgres instances use separate database services and a fresh schema for each workflow run. The project's Grafana and Loki service keeps logs and dashboards on a volume between deployments. Each Phoenix instance sends structured logs and server traces through a collector, which also scrapes the instance's Prometheus metrics. The collector labels each signal by commit side and database. Anyone with the link can open Grafana as a viewer without signing in. The Grafana MCP endpoint serves reads with a project-specific caller token. Railway project members can retrieve the Grafana admin password and MCP caller token from the respective service variables.

The optional `## Preview seed` section of the PR body contains one fenced Python block. Each instance runs the same script once after it becomes healthy. The script sends data to the local `PHOENIX_BASE_URL` and prints where the reviewer should look. It can import the standard library or dependencies that ship in the server image, including `phoenix.client`, `phoenix.otel`, `opentelemetry`, and `openinference`. The image has no package installer. Phoenix preview URLs are public, so seed only synthetic data.

Each workflow run posts its own PR comment as soon as it starts, saying the preview is building. When the deployment finishes, the run replaces that comment with the selected settings, instance links, the log dashboard, and each instance's seed result. A run that fails, is cancelled, or is replaced by a newer run changes its comment to say so. Re-adding the label, a push, or a PR body edit starts a new run with a new comment; earlier comments stay as they were. A seed failure marks the job as failed and leaves the running instances available for comparison. Pushes and PR body edits refresh the same project. An hourly sweep deletes owned Railway projects, including their volumes, after the PR closes or loses the label. It then replaces the newest preview comment with a removal notice. The sweep finds projects from their Railway ownership markers, including projects left by interrupted deploys. Image tags remain in the registries.

`factory-preview.yml` runs on `pull_request_target`. Authorized requests take a per-PR lock while the reusable deployment workflow runs. The sweep uses the same lock. The base branch supplies the scripts, build actions, preview wrapper, and Railway TypeScript configuration. PR code runs inside the image build and the disposable preview services. Workspace credentials stay on the deploy and cleanup runners.

## Reviewing a PR

Factory Review runs when a PR opens ready for review or leaves draft, including PRs from forks. It screens the pinned head before starting a session and adds `factory-review` while the session runs. The factory posts one review and a verdict label. People with Triage access can also start a review by applying the label. GitHub requires Write access to dispatch the workflow from the Actions tab.

When a visible change needs more evidence, the reviewer can use the attached `phoenix-ui-capture` skill to capture screenshots or a short recording. The new GitHub review comment names the reviewed commit and links to the workflow run's downloadable media. Earlier reviews retain their own links. The workflow passes `--artifact-dir` to `review.py watch` to collect media before the upload step.

### The maintainer's loop

1. **Request another review.** Add the `factory-review` label to an open PR or run **Factory Review** from the Actions tab with the PR number.
2. **Wait for the report.** Admission first scans the pinned code and discussion. A rejected or unavailable scan leaves a skipped-run comment with details in the workflow summary; it starts no review session. After admission, the factory posts one status comment that says it is reviewing, with a link to the session. A review takes up to 100 minutes, and `factory-review` stays on the PR while it runs.
3. **Read the result.** When the session ends, the PR has one `COMMENT` review with inline findings and a summary scorecard, and one verdict label. The status comment changes to name the verdict and the commit it is for, and links the review. `factory-review` comes off.
4. **Act on the verdict label.** The label is a recommendation. You make the decision, at the depth the review's Depth column says:

   | Label | Verdict | What to do |
   |---|---|---|
   | `factory-review` | (running) | Wait for the report. |
   | `factory-approved` | **Approve** | Read the diff at the review's depth, then approve and merge. |
   | `factory-request-changes` | **Request changes** | Check the **Blocking** findings. Then request changes in GitHub, linking the factory's review, or fix the PR yourself. |
   | `factory-close` | **Close** | Read the sentence under the review's heading, which gives the reason, such as a duplicate PR, a declined approach or integration docs with no agreed issue. Then close the PR with a comment to the author. |

5. **Review again after new commits.** Re-add `factory-review`. The new run removes the old verdict label when it starts, and adds the new one when it ends. The new review re-checks the threads earlier rounds left open: `review.py` resolves the ones the review names as fixed or no longer applicable, and a finding that still holds keeps its thread instead of being posted again.

Saved searches for the queue:

- [`is:pr is:open label:factory-approved`](https://github.com/Arize-ai/phoenix/pulls?q=is%3Apr+is%3Aopen+label%3Afactory-approved): ready for a maintainer to approve and merge.
- [`is:pr is:open label:factory-request-changes`](https://github.com/Arize-ai/phoenix/pulls?q=is%3Apr+is%3Aopen+label%3Afactory-request-changes): waiting on the author.
- [`is:pr is:open label:factory-close`](https://github.com/Arize-ai/phoenix/pulls?q=is%3Apr+is%3Aopen+label%3Afactory-close): to close.
- [`is:pr is:open label:factory-review`](https://github.com/Arize-ai/phoenix/pulls?q=is%3Apr+is%3Aopen+label%3Afactory-review): reviews in progress.

### Verdict label rules

- A PR has at most one verdict label. It is for the factory's latest finished review.
- `review.py` removes every verdict label when it admits a new review, so a verdict for an older commit never stays on during a new run.
- A push to the PR does not remove the label. The status comment names the reviewed commit; if the PR head is newer, re-add `factory-review`.
- A run that ends without a verdict leaves no verdict label. The status comment tells you why; see [When a review has no verdict](#when-a-review-has-no-verdict).
- `review.py` creates a verdict label the first time it uses it, with the color and description in `VERDICT_LABELS`, so a repo never lacks one. Removing a label by hand is safe; the next review sets it again.

### How it works

```mermaid
sequenceDiagram
  actor maintainer as Maintainer
  participant github as GitHub
  participant review as review.py
  participant session as pr-reviewer session

  actor triager as Contributor with label access
  triager->>github: add the factory-review label
  github->>review: pull_request_target labeled
  review->>github: check the PR and screen its pinned head commit
  alt not admissible
    review->>github: comment why, remove factory-review
  else admitted
    review->>github: remove any old verdict label
    review->>session: create with pr-reviewer, the repo mounted at the admitted SHA
    review->>github: post the run's status comment with the session link
    session->>session: stop if the repository is missing, prepare local base refs, bootstrap, run checks, reproduce the bug for a fix, area review, verify findings
    session-->>review: return inline findings and the summary
    review->>github: verify the PR head and post one COMMENT review
    review->>github: edit the status comment into the verdict, add its label, remove factory-review
  end
  maintainer->>github: act on the verdict label at the review's depth
```

The workflow runs on `pull_request_target` so it has the factory secrets for a fork PR. The Actions runner checks out the base branch and runs its copy of `review.py`. The review session runs the PR's code in the sandbox and is pinned to the head commit selected by its trigger. See [Trust boundaries](#trust-boundaries). If that commit is unavailable or the head changes before admission, the run stops. A maintainer can add `factory-review` or dispatch the workflow to review the current head. The PR comment names the admitted commit. `review.py` reads the review report from the completed session, checks that the PR is still open at the admitted commit, and posts to that PR and commit. Factory Sync provisions the dedicated review vault and applies the reviewer configuration. Each review session has a spend cap of $10 at list price, and the job waits up to 100 minutes for it.

The review's body follows the summary template in `agents/pr-reviewer.md`: a heading with the verdict (**Approve**, **Request changes** or **Close**), one sentence that names the criterion that decided it, and a one-row scorecard that grades Fit, Checks, Tests, the finding counts, Risk and Depth. Under it, **Needs attention** lists each finding once, linked to its line, and a short note for any column that needs attention. Every scorecard cell, Needs attention bullet and the heading start with a marker that differs in shape and color as well as by the word beside it: ✅ nothing to do, ⚠️ read before acting, ❌ the author must fix it, 🚫 close. Intent, check results and risk notes are collapsed under Details. When the reviewer invokes the bug reproducer, **Reproduction** appears above Details and gives the reproducer's setup, inputs, steps, observed before and after results, and any gaps. A fix the reproducer reports as `NOT_FIXED` fails Fit, and a bug it reports as `NOT_REPRODUCED` raises Depth to Deep without changing the verdict. The verdict follows fixed rules in [`agents/pr-reviewer.md` § Verdict](agents/pr-reviewer.md#verdict). It is only a recommendation, and the review is always a `COMMENT`, never a GitHub approval or change request; the verdict label is the machine-readable copy of the heading. Findings go inline on the lines they concern, each verified, each marked **Blocking** or **Non-blocking**. The stop reason and cost go to the job log. The lane has no graded outcome.

### When a review has no verdict

Every run ends with one factory comment. If no verdict label was added, the factory posts it as a new comment, so the PR's subscribers are notified, and deletes the status comment. It says which of these happened:

| Comment | Cause | What to do |
|---|---|---|
| The factory skipped reviewing this pull request | The PR is closed, its head changed, or the admission scan failed | Read the reason before re-adding `factory-review` to an open PR |
| The factory hit an error before it could report | The start step failed, for example a missing secret or `claude-lock.json` | Read the linked workflow run, fix it, re-add `factory-review` |
| The session is still running after 100 minutes | The workflow stopped watching before it could publish a review | Open the session link or re-add `factory-review` to start another run |
| The session ended without a completed review | The session hit its budget or failed. The stop reason is in the job log | Read the job log and the session, then re-add `factory-review` |
| The session ended without a valid review report | The reviewer did not return a valid report for the pinned commit | Read the session and re-add `factory-review` |
| The factory skipped posting the review | The PR changed or closed while the session ran | Re-add `factory-review` on the open PR to review the current head |
| The factory lost track of the session | The watch step failed, for example the app token could not be minted | Read the workflow run and the session, then re-add `factory-review` |

## CLA check

Every pull request needs a signed CLA, and `cla.yml` already tells the author so, but nothing followed up. `factory-cla-check.yml` runs `cla_check.py` hourly with a token minted for the factory app, so its comments and labels come from the app like every other factory action. It reads every open, non-draft pull request created at least an hour ago, so an author has that long to sign before anything happens, and skips bot authors. The CLA Assistant keeps one comment per pull request current with its conclusion, so the check reads that comment rather than the signatures file: no comment means the CLA action never ran on the pull request, and the check leaves it alone.

| CLA | Label | What the check does |
|---|---|---|
| Unsigned, no reminder yet | adds `cla-unsigned` | Posts one reminder with the sentence to post, marked so the next sweep finds it |
| Unsigned, reminder under a day old | `cla-unsigned` | Nothing |
| Unsigned, reminder a day old or more | `cla-unsigned` | Closes the pull request with a comment that says how to sign and reopen |
| Unsigned, reminder posted but label removed | none | Nothing: taking the label off exempts the pull request |
| Signed | removes `cla-unsigned` | Deletes its reminder too, so a CLA that turns unsigned again gets a fresh reminder and deadline |

A closed pull request that is reopened without a signature is closed again on the next sweep, since its reminder is already past the deadline. One that is reopened after signing loses the label and the reminder on the next sweep. The step log lists each pull request in scope with what was done. The check creates the label on first use.

## Finishing a PR

A review tells a maintainer what a pull request needs. The finish lane does it. A maintainer labels an open PR `factory-finish`, or runs **Factory Finish** from the Actions tab with its number, and the factory takes the PR the rest of the way: a linked issue, every review finding fixed in the project's style, CI green, with one comment to the author saying what changed and why. Before copying or starting a finisher, the admission gate scans the selected commit and discussion. A rejected or unavailable scan leaves a skipped-run comment; no fork copy or work session is created. The PR may be a draft. The requester needs write access, and a fork PR's CLA must be signed per the CLA Assistant's check on the head commit, falling back to its comment when the check is missing; otherwise the factory comments why it skipped and removes the label.

```mermaid
sequenceDiagram
  actor maintainer as Maintainer
  participant github as GitHub
  participant finish as finish.py
  participant session as pr-finisher session

  maintainer->>github: add the factory-finish label
  github->>finish: pull_request_target labeled
  finish->>github: check the requester, the PR and its CLA
  alt not admissible
    finish->>github: comment why, remove factory-finish
  else fork PR
    finish->>github: push the admitted SHA to factory/pr-N, open a PR from it, close the original with a pointer
  end
  finish->>session: create with pr-finisher, the repo mounted at the admitted SHA
  finish->>github: post the run's status comment with the session link
  session->>session: stop if the repository is missing, create the local work branch, bootstrap, link or file the issue, run checks, area review, grade the verdict
  alt Close verdict
    session->>github: comment the reason, close the PR, label the issue factory
  else
    session->>session: verify the claim, fix every finding, append commits
    session->>github: push, update the body, comment to the author, post the assessment
    finish->>session: CI failures and review findings, up to 3 rounds
    finish->>github: mark the PR ready, replace the status comment with the outcome, remove factory-finish
  end
  maintainer->>github: review at the assessment's depth, then merge
```

The factory cannot push to a fork, so a fork PR is first copied: the Actions job fetches the admitted head SHA and pushes that exact commit to `factory/pr-N` as objects, with the app token passed in a header rather than on the command line, opens a draft PR from that branch with the contributor's title and body plus a provenance line, carries the original's pending review requests and assignees over to it, and closes the original with a comment that links the copy. The commits keep the contributor's authorship, and the session only ever appends commits, so what they wrote stays theirs in the history. Re-adding the label to the closed original continues the open copy instead of making another. A same-repo PR starts from the admitted commit too. The finisher creates its local work branch at that SHA with `git switch -C`, appends commits and uses ordinary pushes; it never force-pushes over a divergent branch.

Before the session starts, `finish.py` labels the PR `factory-finished`, and the label stays, so Factory Guard treats every later head of the PR as factory work. The copy is a same-repo branch, so its `pull_request` workflows get repository secrets and a write-scoped `GITHUB_TOKEN`, which the fork PR never had, and on a same-repo PR the session's commits land on a branch whose CI already has them; the jobs that run PR code with those (`pxi-evals.yml`, `plugin-evals.yml`, `integration-docs.yml`, `typescript-packages-publish-experimental.yml`) do not yet skip finished PRs, so read the diff of a finished PR before those jobs matter. A fork PR that changes a path Factory Guard protects (`.github/`, `.cursor/`, `.claude/`, `.agents/`, `factory/`, `plugins/`, `AGENTS.md`, `CLAUDE.md`) is skipped with a comment before copying: the copy could never pass the guard, the app token cannot push workflow files, and fork-written `factory/` config must not reach the sync plan, which holds the workspace key.

The session grades the PR by the same verdict rules as the review lane, in [`agents/pr-reviewer.md` § Verdict](agents/pr-reviewer.md#verdict). A **Close** verdict, or a Fit failure that only a rewrite would fix, ends the run: the session comments the reason, closes the PR and labels its issue `factory`, which starts the issue lane on a fresh branch. A PR closed because another contributor claimed its issue first leaves the issue unlabeled, so the factory does not take it from them either. Otherwise it has the reproducer or analyst check the PR's claim against the issue, fixes every finding, blocking and non-blocking, and ships. The fixes follow the project's conventions rather than the PR's. On a same-repo PR that already changes a path Factory Guard protects, the guard fails once the lane labels it, and the assessment says so.

The watch step reuses the dispatch loop: failing required checks and Claude Code Review findings go back to the session for up to 3 rounds, the PR leaves draft once CI passes, and the status comment becomes the outcome with the rubric result and cost. A daily dependency upgrade PR (branch `claude/daily-deps-upgrade`, which `claude-daily-deps-upgrade.yml` opens as a draft and labels `factory-finish`) is also set to squash-merge once a reviewer approves, since the lane is what takes it to green; every other finished PR waits for a human to merge. Each session has a spend cap of $25 at list price, and the job waits up to 270 minutes. Re-adding the label runs the lane again on the PR's current head.

## Run outcomes

Every report on the issue names how the run ended. Only `success` asks for a human review; the other outcomes are the factory's own backlog:

| Outcome | Meaning | Fix |
|---|---|---|
| `success` | A PR passed required CI and the automated review and is ready for review | None |
| `flawed` | The agent produced the wrong thing: rubric not met, CI or review findings still open | Improve the agent's prompt, its rubric, or `AGENTS.md` § Code Standards |
| `blocked` | The run lacked something: budget, time, a credential, or a check it can't fix such as the CLA | Provision it |
| `manual` | A boundary drawn on purpose: `NEEDS_DECISION`, not reproduced, the `ci` lane's no-change verdict, or a closed PR | Decide whether the factory should handle it next time |

## Layout

Admission: `security_scan.py` collects the typed input, runs static checks, hashes the serialized input with the scanner policy and sends one tool-free Messages API request with `security_scan_prompt.md` as its system prompt; `security_rules.yml` is trusted Semgrep policy.

```
agents/          one file per agent: frontmatter = config, body = system prompt; the triage agents' procedure is in .agents/skills/
environments/    the sandbox (uv, tox, pnpm, agent-browser, limited networking)
vaults/          the vault containers (GitHub, review GitHub, CI GitHub, CI triage GitHub, Grafana); the Grafana credential is added by hand
rubrics/         outcome rubrics, inlined by dispatch.py, log_scan.py and ci_scan.py (not ant resources)
assessment.md    the fit-and-risk comment coordinators post on their PR
pr-body.md       how the bug and ci lanes write a PR body for a maintainer who doesn't know the factory
bootstrap.sh     run by each coordinator first: Node from .nvmrc, `make setup`, a PostgreSQL instance, a headless browser check, a gh that attaches screenshots, a capability report
dispatch.py      admits an issue, starts its session, and follows it to a reviewable PR
github_app.py    mints the GitHub App's installation tokens and keeps sessions and the vault supplied
preview/         the preview image: plan.py picks its base and extracts the seed, its Dockerfile and bake file, the launcher that seeds it on startup, and deploy.py, which deploys it to Railway
triage.py        normalizes a new issue, investigates it, and posts one comment that asks a question or records that it is ready for work
triage_reply.py  sends replies on a triaged issue to the session that investigated it and records what they add
repro.py         reproduces a bug on request and labels the issue with the result
review.py        admits a pull request, starts its pr-reviewer session, and reports and labels the review's verdict
finish.py        admits a pull request, copies it from a fork if needed, starts its pr-finisher session, and follows it to a mergeable PR
log_scan.py      counts the day's server errors in Grafana and, if any, runs the triage session
ci_scan.py       reads a failed CI run's jobs on main and, if any failure is untracked, runs the ci-triage session
cla_check.py     reminds the author of a PR whose CLA is unsigned, closes it a day later if still unsigned, and clears the label once signed
foreman/         a Bun service that gives each Slack, GitHub or Linear thread its own session; Factory Sync applies its agent, and Factory Foreman publishes its image (see foreman/README.md)
```

`claude-lock.json` is state, not config: Factory Sync keeps it on the `factory-state` branch and pulls it before each plan, apply and dispatch. Don't commit it to `main`.

## Issue target branches

To target a feature branch, add one standalone line to the issue description:

```text
Target branch: version-online-evals
```

Dispatch uses the first declaration on the issue or its GitHub parent chain, or the repository's default branch if none exists.
Checklists, labels, titles, comments and prose mentions do not configure a target. Declarations in code blocks or block quotes are ignored.

Use the exact `Target branch: <branch-name>` syntax outside code blocks.
Branch names must start with a letter or number and contain only letters, numbers, `.`, `_`, `/` or `-`.
They must also be valid Git branch names and exist in the target repository.
Dispatch stops at the nearest declaration. Malformed or duplicate declarations, unreadable ancestry, cycles and ancestry beyond 50 issues fail the run.

Dispatch resolves and validates the target before creating the coding session, which mounts that branch.
The kickoff names the target for PR creation and review comparisons. The watcher rejects a mismatched PR base before advancing the PR.
PR review and finishing sessions mount the screened PR head and compare against the PR's actual base.
`start --dry-run` resolves and validates the target without creating a session.

Run `make test-factory` to run the Factory tests. They stub GitHub and Managed Agents API calls.

## Bootstrap

1. Create a dedicated Claude workspace for the factory, install `ant` (>= 1.40.0), and authenticate against it. Any API key in that workspace can start sessions that use the vault's GitHub credential, so keep the shared `ANTHROPIC_API_KEY` in a different workspace.
2. Create the repo secret `FACTORY_ANTHROPIC_API_KEY` with a key from that workspace, then run `Factory Sync` from `main` with **Run workflow**. Its first apply creates every resource and the `factory-state` branch.
3. Install the `arize-phoenix-factory` GitHub App on the `Arize-ai` org for this repo only. It needs the repository permissions Contents, Issues and Pull requests read/write, Actions read (asked for only by the CI agents' tokens, to read CI runs and their logs; see [CI scan](#ci-scan)), plus the mandatory Metadata read, and nothing else: no Workflows, Actions write or Administration. Generate a private key for it.
4. Create the repo variable `FACTORY_APP_CLIENT_ID` with the app's Client ID and the repo secret `FACTORY_APP_PRIVATE_KEY` with the private key. For each session, `dispatch.py` and `log_scan.py` mint an installation token limited to this repo and the three read/write permissions, mount it as the session's repo token, and write it to the GitHub vault as a `static_bearer` credential for `https://api.githubcopilot.com/mcp/` and a header-only `GH_TOKEN` environment-variable credential for `api.github.com`, creating them on first use. Tokens last an hour, so they re-mint one while they follow a session. The sandbox sees only placeholders. The review lane uses the same injection mechanism with a read-only token and its own vault, and so do the `ci-triage` session and the `ci` lane, whose tokens add Actions read (see [CI scan](#ci-scan)). The review workflow mints a separate token with Pull requests write on the Actions runner to publish the review and manage its labels and comments. The app then authors factory PRs, so any maintainer can approve them. The release and sync workflows (`release.yml`, `typescript-packages-publish.yml`, `sync-lockfile-release-pr.yml`, `update-phoenix-package-versions.yml`, `docker-build-release.yml`, `cost-sync.yml`, `generate-sitemap.yml`, `daily-skills-update.yml` and `phoenix-sqlean-upstream.yml`) mint their own installation token from the same variable and secret with `actions/create-github-app-token`, so the app authors those PRs too.
5. Create the repo variable `FACTORY_GITHUB_LOGIN` with the app's bot login, `arize-phoenix-factory[bot]`. CI uses it to recognize factory PRs, `dispatch.py` accepts it as a requester, `review.py` identifies earlier Factory threads by that login, and the factory commits as its noreply address. The login is in the `allowlist` in `cla.yml` and in `allowed_bots` in `claude-code-review.yml`.
6. Don't restrict the app's branches. It pushes the release-please, changesets, version-bump and sync branches as well as `factory/**`. If a ruleset from an earlier bootstrap keeps it on `factory/**`, delete the ruleset or add the app to its bypass list. Branch protection on `main` still applies to it, so its PRs need a maintainer's approval.
7. Create the `factory`, `factory-candidate`, `factory-review` and `factory-finish` labels, and make `Factory Guard` a required check on `main`. `review.py` creates the verdict labels `factory-approved`, `factory-request-changes` and `factory-close` on first use; to create them up front, run `gh label create <name> --color <color> --description <description> --force` with the values in `VERDICT_LABELS` in `review.py`.
8. For previews, set `FACTORY_PREVIEW_RAILWAY_WORKSPACE_ID` to the Railway workspace ID and `FACTORY_PREVIEW_RAILWAY_TOKEN` to a workspace token that can create and delete projects and manage their services. The workflow creates the preview projects as needed. Existing services in `phoenix-pr-previews` are managed separately. Publishing still uses `DOCKERHUB_USERNAME` and `DOCKERHUB_PASSWORD` with read/write access and the repository's `GITHUB_TOKEN` with packages write access for GHCR.
9. Try it on one small issue with **Run workflow** on `Factory Dispatch`, and on one open PR with **Run workflow** on `Factory Review`.

## Grafana access

The `railway-triage` and `pr-reviewer` agents and the bug lane's `bug-fixer` and `bug-reproducer` reach the production server's telemetry through [`mcp-grafana`](https://github.com/grafana/mcp-grafana). The agents take every tool the server offers; the server itself is what limits them to reads, since it runs with `--disable-write` and only the `datasource`, `loki`, `tempo` and `prometheus` tool groups enabled. Log lines carry a `trace_id`, so an agent can go from an error line to the failing span. The server runs where Grafana does, in streamable-HTTP mode with `--disable-write`, and requires a caller token that the `factory-grafana` vault supplies. `dispatch.py` attaches that vault to every lane session once `claude-lock.json` has it.

The deployment is the `phoenix-dev` Railway project in the Arize AI workspace: Phoenix at `phoenix-devs.up.railway.app`, Grafana (the all-in-one `grafana/otel-lgtm` image, so Loki is at datasource UID `loki`) at `lgtm-production-cfa4.up.railway.app`, and mcp-grafana as the `factory-grafana-mcp` service at `factory-grafana-mcp-production.up.railway.app`. The Grafana service account is `factory-log-scan` (Viewer) with one token for the scan and one for mcp-grafana.

### Grafana access bootstrap

1. Make Phoenix export its logs. Set `PHOENIX_SERVER_INSTRUMENTATION_OTLP_LOG_COLLECTOR_HTTP_ENDPOINT` on the Phoenix service to the collector's OTLP HTTP endpoint (`http://lgtm.railway.internal:4318` in `phoenix-dev`), and `PHOENIX_LOGGING_MODE=structured` so uvicorn's uncaught-exception logs are exported too. The logs arrive in Loki with the stream label `service_name="arize-phoenix-server"` and `detected_level`, `severity_text`, `scope_name`, `service_version`, `code_*` and `exception_*` as structured metadata.
2. Deploy `grafana/mcp-grafana` next to Grafana (on Railway, a service from that Docker image in the same project) with a public domain and these arguments and environment:

   ```
   -t streamable-http --address 0.0.0.0:8000 --allowed-hosts <domain> --disable-write --enabled-tools datasource,loki,tempo,prometheus
   GRAFANA_URL=<Grafana's internal URL>  GRAFANA_SERVICE_ACCOUNT_TOKEN=<a Viewer service-account token>  MCP_GRAFANA_SERVER_TOKEN=<a long random caller token>
   ```

   Railway's `startCommand` on an image service supplies the arguments. The caller token is required: without `MCP_GRAFANA_SERVER_TOKEN` the server answers anyone who can reach the domain. Set the `url` of the `grafana` MCP server in `agents/railway-triage.md`, `agents/pr-reviewer.md`, `agents/bug-fixer.md` and `agents/bug-reproducer.md` to `https://<domain>/mcp`. Merging that applies the agents; the Grafana vault is created by the same apply.
3. Add the caller token to the Grafana vault (its ID is in `claude-lock.json` on `factory-state`, under `./vaults/grafana.yaml`) as a `static_bearer` credential for `https://<domain>/mcp`, using `ant beta:vaults:credentials create`.

## Log scan

The scan closes the loop from production to a PR: an error in the server logs becomes an issue, and the bug lane picks it up with read access to the same telemetry.

```mermaid
flowchart LR
  phoenix["Railway Phoenix server<br/>OTLP logs"] --> loki["Loki"] --> grafana["Grafana"]
  grafana -->|"any errors in the last day?"| scan["factory-log-scan.yml<br/>log_scan.py"]
  scan --> triage["railway-triage session"]
  triage <-->|"query_loki_logs"| mcp
  triage -->|"one issue per bug<br/>bug + railway-dev labels"| issue["Issue"]
  scan -->|"factory label<br/>when enabled"| issue
  issue --> dispatch["factory-dispatch.yml"]
  dispatch --> session["bug lane session"]
  session <-->|"query_loki_logs"| mcp["mcp-grafana<br/>streamable HTTP, read-only"]
  mcp --> grafana
```

`log_scan.py` runs the LogQL in `FACTORY_GRAFANA_LOGQL` over the last day plus a five-minute overlap, through Grafana's datasource proxy, and stops if the query matches nothing, so quiet days cost nothing. Otherwise it starts a session with the triage agent (`agents/railway-triage.md` graded by `rubrics/railway-triage.md`) in the same sandbox as the lanes, with the repo mounted so it can read the code. The agent has the Grafana read tools, the GitHub issue tools and read-only file tools for the mounted repo, and nothing that pushes code. Its system prompt is a few lines; the procedure and issue template are the internal skill [`phoenix-railway-triage`](../.agents/skills/phoenix-railway-triage/SKILL.md), which the agent reads from the mounted repo at the start of each session, so a maintainer can run the same triage from Claude Code with the Grafana MCP tools, and a change to the skill takes effect on the next scan without an apply.

The agent does the work a regex can't. It reads the window's lines through mcp-grafana and groups them by cause rather than by message: lines from one request (shared `trace_id`) or one raise site are one bug, even when the repository layer, the resolver and the request handler each logged their own line. It reads the code at the raise site to write a title that says what a user experiences, such as `[bug] Trace detail page fails for spans whose parent was deleted`, with impact, cause, evidence with trace IDs and a re-query LogQL in the body. It searches the open issues, not only those it filed, so a bug a human already reported gets a comment with new evidence, and the `railway-dev` label, instead of a duplicate. Handled client errors and one-off infrastructure errors around a restart are not filed. Each session has a spend cap of $10 at list price.

The session files and comments as the factory app through the GitHub MCP server. The agent never adds the `factory` label, so an agent reading untrusted log lines is not what starts spend. After the session, `log_scan.py` labels every issue it created as the app, oldest first; each label starts a bug-lane session at once with its own budget, and the step summary lists them. A `factory` label applied with `GITHUB_TOKEN` would not start `factory-dispatch.yml`, and `dispatch.py` accepts the app, `FACTORY_GITHUB_LOGIN`, as a requester. Dispatch is on by default; set the repository variable `FACTORY_LOG_SCAN_DISPATCH` to `false` to pause it for the schedule, or untick `dispatch` on a manual run. If the repository secret `SLACK_BOT_TOKEN` and the repository variable `SLACK_CHANNEL_ID` are set, the scan posts the issues it filed to that channel as the CI Slack app once the session ends. This is the same channel the other workflows use for CI notifications, so the posts land there rather than in `#p-factory`.

### Log scan bootstrap

Grafana access must be bootstrapped first.

1. Create the `railway-dev` label, and a second token for the `factory-log-scan` service account. Set the repository variable `FACTORY_GRAFANA_URL` to the Grafana URL and the secret `FACTORY_GRAFANA_TOKEN` to that token. Set `FACTORY_GRAFANA_LOGQL` to the selector for server errors, for example `{service_name="arize-phoenix-server"} | detected_level=~"error|fatal"`, and `FACTORY_GRAFANA_LOKI_UID` if Grafana has more than one Loki datasource.
2. Run **Factory Log Scan** by hand with `dry_run` on and a wide `hours` window; it prints how many lines the LogQL matches. Check the same query in Grafana Explore and tighten it until it selects server errors and not noise.
3. Run the scan by hand with `dispatch` unticked and read the issues the triage session files; fix the skill or the rubric until the titles and grouping are right. Then run it once with `dispatch` on and watch a bug-lane session use the Grafana tools.

## CI scan

The scan closes the loop from a red CI run on `main` to a fix. Only the nightly runs Windows, macOS and Python 3.15, so a break there is invisible to PR CI, and without the scan it stays red until someone reads the Slack alert and the logs. Python CI on a push to `main` rarely fails on tests, and when it does it is usually infrastructure, but it is the post-merge signal and costs nothing on a green run.

```mermaid
flowchart LR
  nightly["Python All Platforms<br/>weekday schedule or dispatch"] -->|"failure"| scan["factory-ci-scan.yml<br/>ci_scan.py"]
  postmerge["Python CI<br/>push to main"] -->|"failure"| scan
  playwright["Playwright Tests<br/>weekday schedule or dispatch"] -->|"failure"| scan
  docker["Publish nightly Docker image<br/>push to main"] -->|"failure"| scan
  scan -->|"main cells only,<br/>skip tracked tests"| triage["ci-triage session"]
  triage <-->|"get_job_logs, actions_list"| ghmcp["GitHub MCP<br/>Actions toolset, read-only"]
  triage -->|"one issue per cause<br/>ci-failure + classification"| issue["Issue"]
  scan -->|"factory label on new<br/>deterministic and intermittent issues"| issue
  scan -->|"what was filed"| slack["Slack"]
  issue --> dispatch["factory-dispatch.yml"]
  dispatch -->|"ci-deterministic or<br/>ci-intermittent"| ci["ci lane session<br/>ci-fixer"]
```

The workflows the scan covers are the `SUITES` table in `ci_scan.py`: for each, the events whose runs test `main`, the pattern of the job names to triage, and whether its failed jobs may be rerun. `factory-ci-scan.yml` runs on `workflow_run` when one of them completes (a test keeps its trigger list equal to the table), and its job runs only for a run of this repository's code that failed, or that passed on a second or later attempt, which it only reports to Slack (see below). It checks out `main`, never the run's head, and hands `ci_scan.py` only the run's ID; `ci_scan.py` checks the run's workflow, event and branch against the table (a scheduled or dispatched Python All Platforms or Playwright Tests nightly, or Python CI or Publish nightly Docker image on a push to `main`), so a manual dispatch with any run ID gets the same filter. It then keeps the failed jobs that test `main`: the Python nightly's matrix cells whose name starts with `main` (the `version-*` cells are their branch's PR's business, and usually just need a merge of `main`), Python CI's `Integration Tests` jobs, the only Python CI jobs it triages, the Playwright nightly's `e2e-test` job, or the Docker publish's `Build` and `Publish` jobs. It reads each of those jobs' failed-step log for the `FAILED` and `ERROR` lines of pytest's summary, and a job whose failing tests are all named, by whole ID (file and function, parameters aside), in an open `ci-failure` issue's title or body is already tracked. For a workflow whose entry has no test IDs to read (`tests=None`), a failed job is tracked as a whole instead, by an open issue that contains its key, `<workflow> / <job>`, which the kickoff gives the agent and the skill tells it to write in the issue's Cells line. The Playwright nightly and the Docker publish are such entries. The Playwright `e2e-test` job is triaged from the log's summary and the test server's output, following the skill's `references/playwright.md`; the Docker publish's jobs run no tests, and its failed step is read following `references/docker.md`. Neither's issues are labeled `factory` (`dispatch=False`), since no lane has been shown to run Playwright or build images, and the Docker publish is never rerun (`rerun=False`): the workflow cancels the run in progress, and a rerun of an older push would publish its image over the `nightly` tags of a newer one. If every job is already tracked, or none failed, it stops without a session.

Otherwise it starts a `ci-triage` session in the same sandbox as the lanes, with the repo mounted on `main`. Because the agent reads job logs, which hold whatever the tests and their dependencies printed, its token is narrower than a lane's: Actions, Contents and Pull requests read and Issues write, in a vault of its own (`vaults/ci-triage-github.yaml`) that also holds the credential for the Actions toolset. It can file and comment on issues and push nothing. The kickoff message holds only what GitHub and the workflow file set: the run, its commit, the skill reference its `SUITES` entry names, the job IDs and names to triage, the jobs already tracked and by which issues, and how each of those jobs ended in the 10 earlier runs of the workflow on `main` of the events its entry covers, each with its event, so a dispatched nightly's history has the scheduled runs too. The agent reads the logs itself through the GitHub MCP server's read-only Actions toolset, which fetches them server-side; the sandbox's limited network can't download logs from GitHub's storage. It has read-only file tools for the mounted repo and the GitHub issue, commit and PR tools, and no shell. Its system prompt is a few lines; the procedure, the issue template and how the suites and matrix work are in the internal skill [`phoenix-ci-triage`](../.agents/skills/phoenix-ci-triage/SKILL.md), which it reads from the mount, so a maintainer can run the same triage from Claude Code.

The agent files one issue per cause, listing every test it covers and every listed cell it failed in. It classifies each from the log and the history: `ci-deterministic` when it fails every time for a reason the code or a dependency explains (a platform specific, a dependency change, or a regression, with the culprit commit and its PR, whose author it cc's), and `ci-intermittent` when it passes and fails without a relevant change or the failure is timing-, order- or load-shaped, with the suspected mechanism. Neither is labeled `bug`: Factory Triage investigates every new `bug` issue, and these have already been read and classified, so `dispatch.py` routes them by their classification label instead. A job that failed outside the tests (a lost runner, a failed image pull or download) is infrastructure: no code change fixes it, so the agent files nothing and comments on nothing, and lists the job and the cause on a `CI_TRIAGE_INFRA` line of its final message. `ci_scan.py` checks that line against the jobs it handed over, posts each one to Slack as infrastructure with no issue, and, on the first attempt of a nightly run, reruns the run's failed jobs once (`gh run rerun --failed`, with the workflow's own token, which has Actions write for this). A Python CI or Docker publish push run is not rerun: those workflows cancel the run in progress on their branch, so rerunning an older push's run could cancel a newer merge's run, or be cancelled by one and never report back (and a Docker publish rerun would overwrite the newer commit's `nightly` tags); the Slack line says to rerun it by hand if it is still the latest commit. When that attempt ends the scan runs again: if it passed, it posts that to Slack and starts no session; if it failed, it triages it like any failed run and does not rerun it a second time. The agent decides what counts as infrastructure from logs it can't trust, so the most a crafted log line can cause is one extra rerun of jobs that had already failed. Set the repository variable `FACTORY_CI_SCAN_RERUN` to `false` to stop the reruns, or untick `rerun` on a manual run. The skill's priors: most failures are deterministic, some are real timing or order problems, and an apparent flake can be a race in the product. The agent reruns nothing. Rerunning the failed jobs before triage would tell a flake from a regression cheaply, and `gh run rerun --failed` could do it, but the integration suite already reruns each failing test 5 times, and a rerun adds an hour to the loop; it is left for a later version. The session is graded against `rubrics/ci-triage.md` by a grader that sees neither the kickoff nor the transcript, so the outcome description `ci_scan.py` sends lists the jobs to triage and the ones already tracked, and says that the run's other failed jobs are out of scope.

After the session, `ci_scan.py` labels the new `ci-deterministic` and `ci-intermittent` issues `factory` as the app, oldest first, at most 3 per run, with a token that has Issues write only and is never written to a vault. A failed manual dispatch of the Python All Platforms nightly on `main` is triaged like a scheduled run, so it too can label up to 3 issues `factory`; the Playwright nightly's and the Docker publish's never are. `dispatch.py` sends both kinds to the `ci` lane below. Each triage session has a spend cap of $10 at list price. Dispatch is on by default; set the repository variable `FACTORY_CI_SCAN_DISPATCH` to `false` to pause it for failed runs, or untick `dispatch` on a manual run. With `SLACK_BOT_TOKEN` and `SLACK_CHANNEL_ID` set, it posts the issues it filed, with their classification, and the jobs that failed on infrastructure, to the CI channel, where the workflow's own failure alert already is.

### The ci lane

CI failures get their own lane, `ci`, with `agents/ci-fixer.md` graded by `rubrics/ci.md`, the same spend cap as the bug lane ($20) and no preview. The bug lane fits a bug a user reports: its reproducer drives a running server and its PR seeds a preview to show the fix. A CI failure is in tests or in server code that no preview shows, an intermittent one only fails some of the time, and "there is nothing to fix in the code" is a legitimate result that the bug lane counts as a failure. Its sessions read the failed runs and their logs, so `dispatch.py` gives them the `vaults/ci-github.yaml` vault in place of the GitHub vault and a token with the lanes' three permissions plus Actions read. A vault holds one token, which is why the lane and the triage session each have their own; the other lanes' tokens and vault are unchanged.

A CI failure is a symptom, and a fix that only makes the failing test pass leaves the cause for the next test to hit. So the lane decides where the fault is, in the product, in shared test setup (fixtures, `conftest.py`, pytest options) or in the one test, and fixes it there, for every test with the same cause, in one PR. When the right fix is bigger than one PR should be, it files one issue for the cause and says at the top of the PR that the PR treats the symptom.

The lane ends one of two ways. A draft PR fixes the cause, with the failure forced on the unchanged code and shown gone with the fix (for an intermittent failure, a pinned timestamp, a paused controller, a patched clock or a fixed `--randomly-seed`, plus at least 50 runs of the test on the failing backend, under xdist with random order, with none failing). Or one comment on the issue concludes there is no code change to make, with the runs, what was ruled out, and what would settle it, and the agent closes the issue as not planned so it doesn't sit open with nobody on it. If the test fails again, triage files a new issue that links the closed one. The rubric rejects sleeps, longer timeouts or tolerances, retries, reruns and skips as fixes (a skip only as a platform guard for code that never runs on that platform), because the repository removed unit-test reruns on purpose and each of those has hidden a real race before, and it rejects tests of the test suite, such as a test that a skip marker skips. Workflow changes such as timeouts, `-n` or the matrix are policy that Factory Guard keeps out of factory PRs; the PR body recommends them instead. The sandbox is Linux, so a Windows- or macOS-only failure is emulated (path flavor, encoding, a POSIX-only import, clock resolution) and listed under Not verified.

The PR body follows `pr-body.md`: a few lines a maintainer can read without knowing the factory (what broke, where the fault was, what changed, how sure the agent is), and the commands, outputs and run counts in a collapsed Evidence block.

### CI scan bootstrap

1. Grant the factory app **Actions: read** (see [Bootstrap](#bootstrap) step 3) and accept the permission change on the installation. Only the `ci-triage` session's and the `ci` lane's tokens ask for it, so until it is granted those sessions fail to start and nothing else changes. Factory Sync creates the `factory-ci-github` and `factory-ci-triage-github` vaults when this merges; their credentials are written on first use.
2. Create the labels: `gh label create ci-failure --color B60205 --description "A CI failure on main, filed by Factory CI Scan"`, and `ci-deterministic` and `ci-intermittent` with descriptions saying which classification each is.
3. Run **Factory CI Scan** by hand with a recent failed nightly's run ID and `dry_run` on; it lists the failed `main` jobs, the failing tests it read, the issues that track them, and the kickoff message, and starts nothing. `uv run --script factory/ci_scan.py --repo Arize-ai/phoenix --run-id <id> --dry-run` does the same locally with your `gh` login.
4. Run it by hand with `dispatch` unticked and read the issues the session files; fix the skill or the rubric until the classification and its evidence are right. Then let it run on failures with dispatch on.

## Switching workspaces

Resources live in the workspace of `FACTORY_ANTHROPIC_API_KEY`, so `claude-lock.json` IDs point at the old one after the key changes. Delete the `factory-state` branch, then run `Factory Sync` from `main` with **Run workflow**; it recreates every resource in the new workspace. The first session creates the new GitHub vault's credentials; repeat Grafana access step 3 for the new Grafana vault.

## Changing an agent

Edit its file and open a PR. The sync workflow prints the plan, and merging applies it as a new agent version.
