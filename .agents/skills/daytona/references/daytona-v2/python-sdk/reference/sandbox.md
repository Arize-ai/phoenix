# Sandbox (Python SDK reference)

## Contents

- [SandboxMcpService](#sandboxmcpservice)
- [AsyncSandboxMcpService](#asyncsandboxmcpservice)
- [Sandbox](#sandbox)
- [AsyncSandbox](#asyncsandbox)
- [SandboxEventsConfig](#sandboxeventsconfig)
- [SandboxSecretAttachment](#sandboxsecretattachment)
- [SandboxSecretBinding](#sandboxsecretbinding)
- [SandboxSecretsInfo](#sandboxsecretsinfo)
- [SandboxLifecycleJSON](#sandboxlifecyclejson)
- [SandboxHandleJSON](#sandboxhandlejson)
- [SandboxLimits](#sandboxlimits)
- [SandboxResourceLimits](#sandboxresourcelimits)
- [SandboxLifecycle](#sandboxlifecycle)
- [SystemMetrics](#systemmetrics)
- [PreviewEndpoint](#previewendpoint)
- [PreviewLink](#previewlink)
- [SignedPreviewLink](#signedpreviewlink)
- [SandboxAccessToken](#sandboxaccesstoken)
- [SandboxSearchFilters](#sandboxsearchfilters)
- [UsageLimit](#usagelimit)
- [SandboxLastError](#sandboxlasterror)
- [SandboxState](#sandboxstate)
- [SandboxWaitState](#sandboxwaitstate)
- [SandboxClass](#sandboxclass)
- [MacBootMode](#macbootmode)

## SandboxMcpService

```python
class SandboxMcpService()
```

Create sandbox-scoped MCP connections for an agent framework.

#### SandboxMcpService.\_\_init\_\_

```python
def __init__() -> None
```

#### SandboxMcpService.endpoint

```python
def endpoint(*, ttl_seconds: int | None = None) -> McpEndpoint
```

Mint a Sandbox MCP endpoint, optionally valid for up to 3,600 seconds.

With no lifetime, the deployment's default applies (normally one hour).
The sandbox's region must serve the Sandbox MCP at its toolbox URL
plus `/mcp`; a region without it answers 403 or 404. Explicit `toolbox:exec` and `toolbox:fs` operations
select all eight tools, without granting private preview ports or the
bare `toolbox` wildcard. A token's operations decide which tools the
agent sees; mint a token with either operation for a narrower agent.

Call this again before `expires_at` for a longer run. Agent frameworks
should set a tool-approval policy and the recommended 660-second client
timeout; annotations alone do not enforce approval.

## AsyncSandboxMcpService

```python
class AsyncSandboxMcpService()
```

Create sandbox-scoped MCP connections for an agent framework.

#### AsyncSandboxMcpService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncSandboxMcpService.endpoint

```python
async def endpoint(*, ttl_seconds: int | None = None) -> McpEndpoint
```

Mint a Sandbox MCP endpoint, optionally valid for up to 3,600 seconds.

With no lifetime, the deployment's default applies (normally one hour).
The sandbox's region must serve the Sandbox MCP at its toolbox URL
plus `/mcp`; a region without it answers 403 or 404. Explicit `toolbox:exec` and `toolbox:fs` operations
select all eight tools, without granting private preview ports or the
bare `toolbox` wildcard. A token's operations decide which tools the
agent sees; mint a token with either operation for a narrower agent.

Call this again before `expires_at` for a longer run. Agent frameworks
should set a tool-approval policy and the recommended 660-second client
timeout; annotations alone do not enforce approval.

## Sandbox

```python
class Sandbox()
```

A sandbox handle with process/fs/git/interpreter/pty namespaces.

Built by the client (`create*()`, `get()`, `list()`, `fork()`); the
constructor is internal. Observed metadata is read-only and changes only
when the SDK reads the sandbox again (`refresh_data()`, a wait).

#### Sandbox.\_\_init\_\_

```python
def __init__() -> None
```

#### Sandbox.build\_logs

```python
def build_logs() -> str
```

Return retained build output as one-shot text, not a live follower.

The body includes a state line and the currently available build tail.
A sandbox with no image build (for example a registry image) raises
`NotFoundError`. Retained-tail truncation is indicated in the text.
Use `follow_build_logs` for live output and completeness metadata.

#### Sandbox.capture\_image

```python
def capture_image(*,
                  name: Optional[str] = None,
                  idle_expiry_seconds: Optional[int] = None) -> Image
```

Capture this sandbox's filesystem as a new `Image` (`POST /sandboxes/{id}/images`).

The result boots new sandboxes (`daytona.create(image.id)`); a Linux
sandbox keeps running. A macOS
sandbox must be persistent and stopped; the capture answers
`DISK_NOT_READY` while its disk is not ready yet (retry later).
While a sandbox is still starting (Linux, Windows) or stopping (macOS), this submission
retries `SANDBOX_TRANSITION_IN_PROGRESS` for up to 30 seconds;
other conflicts are raised immediately.
The credential needs `write:sandboxes` in addition to `write:images`;
without it the capture raises `ForbiddenError` (403).

`name` makes the image named and permanent (same name rules as
`images.build`; a name that already exists raises
`ImageNameTakenError`). `idle_expiry_seconds` is
the idle-retention window of an ANONYMOUS capture: it is deleted once
that long has passed without a sandbox being created from it (every
create restarts the clock). Same rule as `images.build`: omitted or
`-1` ⇒ the server maximum (7 days by default); above it ⇒ 400.
Promote the image to keep it. `idle_expiry_seconds` with `name` is
a 400. Returns once the API accepts the capture; wait for readiness
with `images.get(image.id, wait="ready")`.

#### Sandbox.create\_access\_token

```python
def create_access_token(*,
                        operations: Optional[Sequence[str]] = None,
                        ports: Optional[Sequence[int]] = None,
                        ttl_seconds: Optional[int] = None) -> SandboxAccessToken
```

Mint a scoped, short-lived access token for THIS sandbox.

The token authorizes sandbox services (toolbox, SSH, desktop,
private previews) and the self-service sandbox routes, for exactly the
granted `operations` and `ports` — hand it to a collaborator, a CI
job, or a browser instead of a project API key.

`operations` is the sandbox-operation vocabulary (`toolbox`,
`toolbox:exec`, `toolbox:fs`, `toolbox:git`, `desktop`,
`ssh`, `sandbox:stop`, `sandbox:pause`, `sandbox:delete`);
omitted means the minter's full grantable set, and `[]` is a valid
ports-only grant. `toolbox:git` without
`toolbox:exec` covers the git operations except writing git config:
`git.set_config()` with such a token raises `ForbiddenError`
(403); `git.get_config()` still works. `ports` names the private-preview
ports the token may reach (omitted = all, `[]` = none); the sandbox
daemon's ports 2280, 2281 and 22220 are never preview ports and are
refused with `daytona.v2.errors.BadRequestError` before any
request. `ttl_seconds`
overrides the deployment's default lifetime, capped server-side; an
unknown operation or an over-cap TTL is a 400, never a silent
narrowing. The token cannot be refreshed and cannot mint further
credentials — mint a fresh one here instead.

#### Sandbox.create\_snapshot

```python
def create_snapshot(name: str, /) -> Snapshot
```

Capture this sandbox, memory and disk, as a new `Snapshot`
(`POST /sandboxes/{id}/snapshots`).

Linux sandboxes only, and only while running: a macOS sandbox raises
`NotSupportedForClassError` (409). For a persistent macOS
sandbox, pausing it keeps its memory instead, and `capture_image`
captures its disk once it is stopped; a macOS sandbox that is not
persistent has neither option. The API also
refuses with `ConflictError` (409) a sandbox that is not
running, one whose saved state is unavailable, one with an attached
volume, and a snapshot name that already exists.

While the sandbox is still starting, this submission
retries `SANDBOX_TRANSITION_IN_PROGRESS` for up to 30 seconds;
other conflicts are raised immediately.

The credential needs `write:sandboxes` in addition to
`write:snapshots`; without it the capture raises
`ForbiddenError` (403).

#### Sandbox.delete

```python
def delete(*, timeout: float = 60) -> None
```

Delete the sandbox and wait until it is `destroyed`.

A delete also cancels a create that is still waiting for capacity or
booting, and releases its idempotency key. It deletes the sandbox and
its data even while a start or resume is waiting for capacity: to cancel
only that start and keep the data, call `stop` instead.

`timeout` is the wait budget in seconds (default 60; `0`, or a
value above about 24.8 days, = no deadline); running out raises `RequestTimeoutError`, and an
`error` state raises `SandboxTerminalStateError` (one the
events stream reports is confirmed by one read first while budget
remains, and a confirming read, plain or batched, that refutes it
leaves the wait going, the report read again on the back-off the
README describes while the stream repeats it; with the budget spent,
or when that read fails, the reported state is raised; an `error`
that a batched read made while no stream can decide shows ends the
wait at once). Refused credentials (`AuthenticationError`,
`ForbiddenError`; the events stream's own refusals as
`wait` describes), a closed client (`ClientClosedError`),
a response that breaks the API contract (`BadRequestError`) and
an unexpected error that is not an SDK error end the wait with their
own error instead. A sandbox the server no longer finds while waiting
counts as destroyed: a plain read of it answering 404, a complete
batched read whose successful answer omits it, or the events stream's not-found, which ends the wait only
when the stream knew the sandbox (`was_known=true`) or this client
has already seen a snapshot or event of it (a not-found for an id the
stream has not seen yet leaves the wait to the batched reads, and one
from a stream chosen from an earlier API response, a learned endpoint,
is no answer: the sandbox is subscribed again on its region's stream
first). A batched read request that fails
is never a missing sandbox and never completes the delete: a transient
failure is retried within the budget, and any other ends the wait with
its error (the request's own 404 as `NotSupportedError`, 501).
Deleting the sandbox's image or snapshot
right afterwards may still be refused with 409 for a while:
`images.delete()` and `snapshots.delete()` retry it when the API
answers `SANDBOX_TRANSITION_IN_PROGRESS`, and raise a plain
`CONFLICT` at once.

#### Sandbox.entrypoint\_logs

```python
def entrypoint_logs() -> str
```

Return the sandbox entrypoint-session log as text.

#### Sandbox.exec

```python
def exec(command: Optional[str] = None,
         *,
         argv: Optional[Sequence[str]] = None,
         cwd: Optional[str] = None,
         env: Optional[Mapping[str, str]] = None,
         user: Optional[str] = None,
         shell: Optional[str] = None,
         login: Optional[bool] = None,
         stdin: StdinMode = 'closed',
         timeout: Optional[float] = None,
         execution_timeout: Optional[float] = None,
         name: Optional[str] = None,
         keep_logs: Optional[RunKeepLogs] = None,
         tag: Optional[str] = None) -> ProcessResult
```

Run a command, wait for its shell to exit, and collect its output.

A convenience alias for `process.run` — identical behaviour, same
parameters, same return value.

**Shell selection.** Passing a string `command` runs it through the
sandbox shell: `bash` when the image has it, else `sh`. Pass
`shell=` to pin another interpreter, and quote globs and
brackets (`pip install -e '.[test]'`) so the command means the same
under any shell. Use `argv=` to bypass the shell entirely, which is
the safe form for untrusted arguments. For persistent shell state, use
`process.create_session`.

**Background processes.** The call returns when the shell exits. If the
command launches a background child that holds output open (e.g.
`python3 -m http.server 8000 &`), the call waits at most ~2 seconds
for output to drain and then returns; output the child writes later is not
part of the result. For a long-running server use
`process.start`, which returns a `ProcessHandle` immediately
(logs, wait, kill). Alternatively redirect: `nohup cmd > server.log 2>&1 &`.

:param command: Shell command string; mutually exclusive with `argv`.
:param argv: Argument vector for shell-free execution.
:param cwd: Working directory inside the sandbox.
:param env: Extra environment variables merged into the process environment.
    The process and everything it starts can read them; pass credentials
    for HTTPS APIs as project secrets attached to the sandbox instead.
:param shell: Shell binary to use (e.g. `"bash"`); overrides auto-detection.
:param timeout: Caller wait budget in seconds. Omit to wait until the process
    ends. Does not kill the process; use `execution_timeout` for that.
:param stdin: Only `"closed"` (default); `"open"` is refused, as by
    `process.run`.
:param execution_timeout: Server-side deadline in seconds. The sandbox kills
    the process tree when this expires. Omitted or `0` means no deadline.
:param keep_logs: How long the sandbox keeps the process log: `"on_exit_ttl"`
    (default) or `"until_cleanup"`.
:returns: `daytona.v2.types.ProcessResult` with `stdout`, `stderr`,
    `output`, `logs`, `exit_code`, and `reason`.

#### Sandbox.follow\_build\_logs

```python
def follow_build_logs(*,
                      on_logs: BuildLogsCallback,
                      on_event: Optional[BuildLogEventCallback] = None,
                      cursor: Optional[str] = None,
                      timeout: Optional[float] = None) -> BuildLogFollowResult
```

Observe this sandbox's build without changing its execution lifetime.

`on_logs` receives decoded output; optional `on_event` receives each
typed `BuildLogEvent`. Either callback may return an awaitable, which
is awaited before the next event. `timeout` (seconds) bounds this
observation only; cancelling the awaiting task closes the stream, not
the build. An HTTP error of the initial discovery request, including a
404 for a sandbox with no image build, raises its typed error
(`NotFoundError`, ...) unchanged; once the follower is running, a
failure raises `BuildLogInterruptedError` with the last cursor. It
does not fall back to another log source.

#### Sandbox.fork

```python
def fork(*,
         name: Optional[str] = None,
         memory: Optional[bool] = None,
         wait_seconds: float = 60,
         idempotency_key: Optional[str] = None) -> Sandbox
```

Fork this sandbox and return the fork's handle.

Fork requires a persistent sandbox (`persistent=True` on create);
on one that is not, the API raises `ConflictError` (409).
Sandboxes with attached volumes cannot fork.
While the source is still starting, stopping or pausing, the API may report
`SANDBOX_TRANSITION_IN_PROGRESS`. This submission retries that code
for up to 30 seconds; other conflicts are raised immediately.
Pass `idempotency_key` to retry the same source and fork options
across calls. Omitting it generates a fresh key per call, even for
named forks. Reusing a key for a different fork raises
`ConflictError` (409); a fork that is no longer available
raises `GoneError` (410). Deleting the fork releases its key.
By default the fork continues from the source's memory (running
processes included). `memory=False` copies only the disk, and the
fork boots fresh. A macOS fork copies the disk only: omit `memory`
or pass `memory=False` (`memory=True` is refused with
`NOT_SUPPORTED_FOR_CLASS`); a fork of a running macOS sandbox boots
with a fresh machine identity. A macOS fork answers `DISK_NOT_READY`
while the source's disk is not ready yet; retry later.

`wait_seconds` (default 60; `0` returns as soon as the API accepts
the fork; a value above about 24.8 days, the timer maximum, waits with
no deadline) bounds the wait for the state the fork settles in: a fork of
a running source waits for `started`, even if a macOS fork is
temporarily `stopped` while its source releases the disk. A fork of
a paused or stopped macOS source waits for `stopped`. Forks of a
persistent Linux source otherwise rest `paused` for a memory fork of a paused source, else
`stopped` (call `start()`). A fork that waits reads its source just
before the request; a source read while it moves (`queued`,
`creating` or `starting` toward `started`, `pausing` toward
`paused`, `stopping` toward `stopped`) counts as the state it
moves to, since the API forks it from there, and a source read as
`unknown`, `error`, `destroying` or `destroyed` waits for the
first of `started`, `paused` and `stopped`. Like `create()`, `fork()` never raises
because of how the wait ended: the default 60-second budget may return
a not-yet-started handle. When the budget runs out or the fork fails,
it returns the handle — check `fork.state`.

#### Sandbox.get\_network\_policy

```python
def get_network_policy() -> NetworkPolicyInfo
```

#### Sandbox.get\_secrets

```python
def get_secrets() -> SandboxSecretsInfo
```

Read this sandbox's attached secret names and their apply state (`GET /sandboxes/{id}/secrets`).

Returns names and revisions only, never values. `etag` is the `If-Match` value for
`replace_secrets`; `status` is `pending` until the sandbox has applied
`desired_revision`.

#### Sandbox.metrics

```python
def metrics() -> SystemMetrics
```

A snapshot of the sandbox's CPU, memory and disk usage.

#### Sandbox.pause

```python
def pause(*, timeout: float = 60) -> None
```

Pause the sandbox with its memory and wait until it is `paused`.

Persistence is required; sandboxes with volumes cannot pause. Memory
and processes survive pause/resume, unlike stop/start, which keeps disk.
`timeout` is the wait budget in seconds (default 60; `0`, or a
value above about 24.8 days, = no deadline). A pause that fails returns the sandbox to `started`; this
then raises `SandboxTerminalStateError` once that state is
confirmed (see the README's "How waits work"; without the events
stream, up to one 30-second held read later). A paused macOS sandbox
keeps its memory on its Mac. With auto-renew on, it keeps its
reservation renewing; otherwise the sandbox is stopped, with its disk,
before the reservation ends.

#### Sandbox.refresh\_data

```python
def refresh_data() -> None
```

Read the sandbox's metadata from the API again.

#### Sandbox.replace\_secrets

```python
def replace_secrets(*,
                    secrets: Sequence[Union[str, SandboxSecretAttachment]],
                    if_match: str) -> SandboxSecretsInfo
```

Replace the full set of project secrets attached to this sandbox (`PUT /sandboxes/{id}/secrets`).

`secrets` accepts project secret names or `SandboxSecretAttachment`
objects. An omitted, `None` or empty `env` preserves an existing attachment's alias.
Send `[]` to detach all secrets. `if_match` is the `etag` of the last read;
a stale one raises `PreconditionFailedError`. The change
applies asynchronously: poll `get_secrets` until `status` is `applied`. Running
processes keep their environment; processes started afterwards see the new names.

#### Sandbox.reset\_idle\_timer

```python
def reset_idle_timer() -> SandboxLifecycle
```

Reset this sandbox's idle timer (an explicit out-of-band keepalive).

For work the platform cannot see: bumps the sandbox's activity clock
(`last_activity_at`, attributed
server-side to the `api` source), which restarts the idle countdown —
`idle_timeout_at` re-anchors to now + `idle_expiry_seconds`. The
wall-clock `timeout_at` is NOT affected. Succeeds whether or not an
idle timeout is armed (an unarmed sandbox echoes
`idle_timeout_at=None`), and in any state but deleting or deleted —
a never-started sandbox already carries its creation-time activity
stamp, which the reset advances. A sandbox that is deleted or being
deleted raises `ConflictError` (`CONFLICT`).

The echo is the full post-reset lifecycle, the same shape
`update_lifecycle_policy` returns. Advance-only: a newer concurrent
activity bump keeps the clock, and what comes back is the state that
won.

#### Sandbox.reset\_network\_policy

```python
def reset_network_policy(*, if_match: str) -> NetworkPolicyInfo
```

#### Sandbox.restart

```python
def restart(*, timeout: float = 60, queue_timeout_seconds: Optional[int] = None) -> None
```

Restart a running sandbox and wait until it is up again.

A persistent Linux or Windows sandbox stops, keeping its disk, then starts
again, and the wait ends when it is `started` again. A GPU sandbox that runs
in a virtual machine reboots in place instead, keeping its GPUs, address and
disk: it stays `started` throughout, and the wait ends once its toolbox
answers again (the sandbox's own setup, such as its user and environment, may
still be finishing for a moment). Either way running processes and
memory are not kept. `timeout` is the wait budget in seconds, counted from the
restart's acceptance (default 60; `0`, or a value above about 24.8 days, = no
deadline); there is no option to return without waiting.

The API's answer says which restart it is: `running` for a reboot in place,
`stopping` (or any other status) for a stop and a start. For a reboot in place the wait asks
the sandbox's toolbox for its version, at most every half second; an answer
that fails transiently (no response, a client timeout, HTTP 429 other than
`LIMIT_EXCEEDED`, a 5xx other than 501: the rebooting guest) is asked again
with back-off within the budget, and the timeout
(`RequestTimeoutError`) then carries the last failure as its cause. A
toolbox that answers that the sandbox is not running
(`SandboxNotRunningError`) or that it failed to start
(`SandboxStartFailedError`, the answer after a reboot that failed)
ends the wait with one read of the sandbox: a state other than `started`
(`error` after a failed reboot) raises `SandboxTerminalStateError`
with the sandbox's reason, else the toolbox's error is raised. Any other failure is raised at once. A handle with
no toolbox URL (one built from an id) reads the sandbox once first.

For a stop and a start, the wait counts `started` only after it has seen the
sandbox leave it (`stopping`, `stopped` or a start state), so the `started` before the
restart never ends it. Each step waits as the README's "How waits work"
describes: a terminal report is confirmed by one read only while budget
remains, and with the budget spent, or when that read fails, the
reported state is raised; a target state the events stream already held
when a step began (possibly from before the restart) counts only once a
fresh snapshot shows it. A confirming read can also refute the report
(it shows a state the step goes on through): the step keeps waiting,
and a report the stream keeps repeating is read again on the back-off
the README describes. Refused credentials (`AuthenticationError`,
`ForbiddenError`; the events stream's own refusals as
`wait` describes), a closed client (`ClientClosedError`),
a missing sandbox (`NotFoundError`, as `wait` describes),
a response that breaks the API contract (`BadRequestError`) and
an unexpected error that is not an SDK error end the wait with their
own error instead, with one exception:
when the events stream reported `destroyed` and the
confirming read no longer finds the sandbox, that confirms the report
and `SandboxTerminalStateError` is raised.

The start after the stop waits for capacity as `start` does
(`queue_timeout_seconds`, `start_pending`): when the server
answers with the restart's version, observations older than the
restart are ignored, a `stopped` sandbox whose start is pending keeps
the wait going, and one whose start ended raises
`QueueTimeoutError` when no runner took it in time (the sandbox
stays `stopped`, its disk intact), or `SandboxTerminalStateError`
with its reason otherwise. When `timeout` runs out first this raises
`RequestTimeoutError` saying it is still waiting to start, and
`stop` cancels it. The rest of this paragraph describes a server
that does not answer with the version.

Reaching `error`, `destroying` or `destroyed` raises
`SandboxTerminalStateError`; so does a return to `stopped` or
`paused` once the wait has seen the start begin. The wait runs out
(`RequestTimeoutError`) when the start after the stop is refused, or
fails before the wait sees it begin, and the sandbox stays `stopped` (the
reason is in `error`), and when the sandbox stops and starts again between
two of the wait's observations (reads or events). Reads are not always in order:
a read that shows a start state before the stop can let the `started` before
the restart end the wait.

Whether the sandbox can restart is the API's decision; a refusal surfaces as its
typed error: a sandbox class that cannot restart (macOS, or a GPU sandbox that
does not run in a virtual machine) raises `NotSupportedForClassError`
(`NOT_SUPPORTED_FOR_CLASS`), a sandbox that is not persistent, not running or
already restarting `ConflictError` (`CONFLICT`), a suspended
organization `OrgSuspendedError`, and a project at its monthly budget
`ProjectBudgetExceededError`. `ServiceUnavailableError` (503)
means the platform could not start the restart or, for a GPU sandbox, that a
restart is still under way: check the sandbox (its toolbox answers again once
the reboot is done) before retrying, since a retry reboots it again. An answer
without a `status` string raises `BadRequestError` (source `SDK`)
with nothing waited for.

#### Sandbox.resume

```python
def resume(*, timeout: float = 60, queue_timeout_seconds: Optional[int] = None) -> None
```

Restore a paused sandbox's memory and processes and wait until it is `started`.

Unlike `start`, this preserves saved memory and requires a paused sandbox.

`timeout` is the wait budget in seconds (default 60; `0`, or a
value above about 24.8 days, = no deadline). A resume that cannot finish ends `stopped`; this then
raises `SandboxTerminalStateError`. A macOS sandbox is read once
more after the events stream reports `started`, while budget
remains, for its boot mode and reservation; a failed read keeps the
observed success. Other fields, `started_at`, `spot_evicted_at` and
the `lifecycle_policy` deadlines included, are as of the last read.

A resume waits for capacity as `start` does
(`queue_timeout_seconds`, `start_pending`): when no runner takes
it in time, the sandbox returns to `paused` with its memory intact and
this raises `QueueTimeoutError`; when `timeout` runs out first
this raises `RequestTimeoutError` saying it is still waiting, and
`stop` cancels it.

Whether the sandbox can resume is the API's decision; a refusal
surfaces as its typed error. Capacity refusals retry exactly as on
`start`, sharing `timeout` with readiness; `timeout=0`
leaves both unbounded. A sandbox that is not paused, or whose
saved state is unavailable, raises `ConflictError` with
`CONFLICT`, and a sandbox class that cannot resume raises
`NotSupportedForClassError` (`NOT_SUPPORTED_FOR_CLASS`). A
paused macOS sandbox whose Mac reservation is ending raises
`ConflictError` with
`NO_ACTIVE_RESERVATION`: its memory is on that Mac, so another
reservation cannot take it over. The sandbox is stopped with its disk
when the reservation ends, and `start` can then start it under
another reservation. A suspended organization raises
`OrgSuspendedError`, a project at its monthly budget
`ProjectBudgetExceededError`, and a resume the platform cannot
take now `ServiceUnavailableError`.

#### Sandbox.rotate\_signing\_key

```python
def rotate_signing_key() -> None
```

Rotate the sandbox's signing key, invalidating existing pre-signed URLs.

Every pre-signed URL minted so far stops working within ~30 s; new URLs
from `presigned_download_url` / `presigned_upload_url` use the new
key. The key itself is never returned.

Like minting, this requires the API-provided toolbox URL or a
sandbox-scoped URL template, rather than an arbitrary custom endpoint.

#### Sandbox.run\_code

```python
def run_code(code: str,
             /,
             *,
             language: Optional[str] = None,
             context: str | InterpreterContext | InterpreterContextJSON | None = None,
             isolated: bool = False,
             timeout: Optional[float] = None,
             cwd: Optional[str] = None,
             env: Optional[Mapping[str, str]] = None) -> InterpreterResult
```

Execute code and return its result: an alias for `interpreter.run()`, same parameters and errors.

#### Sandbox.set\_labels

```python
def set_labels(labels: Mapping[str, str], /) -> Mapping[str, str]
```

Replace the sandbox's labels; pass `{}` to clear all but `name`.

The reserved `name` label, which `Daytona.find_by_name` and a
`name` label search match, is kept unless `labels` sets it: without
a `name` key the sandbox is read first (one more request, which also
refreshes this handle's metadata) and the `name` label it reports,
if any, is sent along (a read without labels reports none); the read and the write are not atomic. The `name`
label cannot be removed. Returns the labels the API applied, as a fresh
plain `dict` (typed `Mapping`, as `labels` is): changing it
changes nothing. An empty label key is refused with
`daytona.v2.errors.BadRequestError` before any request. A
sandbox that is deleted or being deleted raises
`ConflictError` (`CONFLICT`); one the API no longer finds raises
`NotFoundError`.

#### Sandbox.start

```python
def start(*, timeout: float = 60, queue_timeout_seconds: Optional[int] = None) -> None
```

Submit a cold start immediately and wait until the sandbox is `started`.

Disk is retained, but saved memory and processes are discarded, including
when the sandbox is paused. Use `resume` to restore paused memory.

`timeout` is the wait budget in seconds (default 60; `0`, or a
value above about 24.8 days, = no deadline); a terminal state raises `SandboxTerminalStateError`;
the wait's other errors are as `wait` describes. Whether the
sandbox can be started is the API's decision: a refusal surfaces as its
typed error unchanged. Every call sends a start request without an
initial read, regardless of cached state: it neither skips a running
sandbox, joins an existing start, nor waits for a stop or pause to
settle (the API answers those with its conflict error). HTTP 503 (any
code) and HTTP 429 other than `LIMIT_EXCEEDED` are retried within
`timeout`, using the server's retry hint or 1-second backoff doubling
to 10 seconds; `timeout=0` or above about 24.8 days leaves retries
and readiness unbounded. The last refusal raises unchanged when another
retry cannot fit (`ServiceUnavailableError` carries the server's
hint in `retry_after_seconds`). Connection failures and client
timeouts are never retried. Retry time from refused attempts and pauses
is deducted from readiness, excluding the accepted request's duration;
with no refusal, the full wait budget starts at acceptance.

**Waiting for capacity.** The platform accepts the start even when no
runner has room now, and the start waits for one: the sandbox reports
`start_pending` (and `start_timeout_at`) meanwhile, in
whatever state it waits in (`stopped` included). `queue_timeout_seconds`
bounds that wait on the server (`-1` the maximum; omitted, the
server's default of one day, capped by the deployment); it is sent
only when passed, never derived from `timeout`. When no runner takes
the start in time, the sandbox returns to `stopped` with its disk
intact (`last_error` `"QUEUE_TIMEOUT"`) and this raises
`QueueTimeoutError`, a `SandboxTerminalStateError`; call
`start` again, later or with a longer `queue_timeout_seconds`.
When `timeout` runs out first this raises `RequestTimeoutError`
saying the sandbox is still waiting to start: the start goes on (it is
not cancelled), and `stop` cancels it. A short
`queue_timeout_seconds` is the fail-fast choice for callers that try
another region instead of waiting. The platform exposes no queue
position or estimate.

The wait after it is the wait every call makes (the README's "How
waits work"), with one difference: a `started` the events stream
already held before the request may be from before it, so it ends the
wait only once the snapshot of a fresh subscribe (or a live event)
shows it; a fresh target event ends the wait with no read, except for
the macOS read below. When the server answers with the start's version,
any observation older than the start is ignored; against a server that
does not, a sandbox that stays `stopped` or `paused` (a start the
platform did not carry out) runs the budget out.

A stopped or paused macOS sandbox starts with its disk and size on any Mac of the
organization (the handle reads the sandbox once more after the events
stream reports `started`, while budget remains, for its boot mode and
reservation; a failed read keeps the observed success). Other fields,
`started_at`, `spot_evicted_at` and the `lifecycle_policy`
deadlines included, are as of the last read. After a start on a different Mac, iCloud asks the user to sign in again. It raises `ConflictError` with
`DISK_NOT_READY` while its disk is not ready yet (retry later),
`NO_FREE_SLOT` when no Mac of the organization has space for its
size, `MAC_DISK_FULL` when the Mac with space is low on free disk
space, and `NO_ACTIVE_RESERVATION` when the organization has no Mac
reservation in the region and auto-reserve is off. When the
organization has no Mac reservation in the region and auto-reserve is
on, the start buys one, so it can fail as a create that buys one does: `LimitExceededError` with
`limit == "max_mac_reservations"` at the organization's Mac
reservation limit, `AUTO_RESERVE_LIMIT_REACHED`,
`NO_MAC_AVAILABLE`, `INSUFFICIENT_BALANCE` or `CHARGE_FAILED`.

#### Sandbox.stop

```python
def stop(*, timeout: float = 60) -> None
```

Stop the sandbox and wait until it is `stopped`.

`timeout` is the wait budget in seconds (default 60; `0`, or a
value above about 24.8 days, = no deadline); running out raises `RequestTimeoutError`, and a
terminal state raises `SandboxTerminalStateError`; the wait's
other errors are as `wait` describes. Which
sandboxes can stop (persistent non-GPU sandboxes, including macOS) is the API's
decision; a refusal surfaces as its typed error. While it is stopped,
toolbox calls (process, files, git, …) and its preview URLs answer
`SandboxNotRunningError` (409, `SANDBOX_NOT_RUNNING`);
`start` it first.

A stop also cancels a start, resume or restart that is still waiting
for capacity (`start_pending`): the sandbox returns to where it
rested and keeps its data: `stopped`, or, when the API answers the
stop with `paused` (a resume no runner had taken yet), `paused`
with its memory, where the wait then ends. Abandoning a wait (a timeout, a cancelled task, a closed
client) never cancels anything on the server; `delete` deletes
the sandbox and its data instead.

#### Sandbox.to\_json

```python
def to_json() -> SandboxHandleJSON
```

The handle's metadata as `SandboxHandleJSON` (camelCase, no URL, no credential).

A snapshot, not a way back: reconnect to a stored sandbox with
`client.get(json["sandboxId"])`. A key is present only when the handle
knows its value; timestamps are RFC 3339 strings.

#### Sandbox.update\_env

```python
def update_env(env: Optional[Mapping[str, str]] = None,
               *,
               unset: Sequence[str] = ()) -> None
```

Update SDK-managed environment entries for new processes, PTYs, and sessions.

Processes, PTYs, and sessions started after this call inherit the updated
environment. Running processes and already-running session kernels keep
their current environment unchanged. `unset` removes only values
previously set through `update_env()`; image-level environment entries
remain untouched. The processes, PTYs and sessions started afterwards can
read these variables; pass credentials for HTTPS APIs as project secrets
attached to the sandbox instead.

#### Sandbox.update\_lifecycle\_policy

```python
def update_lifecycle_policy(*,
                            timeout_seconds: Optional[int] = None,
                            on_timeout: Optional[LifecycleAction] = None,
                            idle_expiry_seconds: Optional[int] = None,
                            on_idle_timeout: Optional[LifecycleAction] = None,
                            wake_on_request: Optional[bool] = None) -> SandboxLifecycle
```

Update this sandbox's lifecycle policy; omitted knobs stay unchanged.

`timeout_seconds` re-anchors the deadline from now (`>= 1`; the timeout
cannot be disabled). `idle_expiry_seconds=DISABLED` clears the idle pair;
arming it on a sandbox with no idle policy requires `on_idle_timeout`.
`wake_on_request=True` enables automatic start/resume on incoming
authenticated toolbox, SSH and private-preview requests for persistent Linux only; `False` disables it.
Setting either action to `"delete"` — or touching a pair whose current
or resulting action is `"delete"` — requires the API key to hold
`delete:sandboxes` in addition to `write:sandboxes`. A sandbox that
is deleted or being deleted raises `ConflictError` (`CONFLICT`).

#### Sandbox.update\_network\_policy

```python
def update_network_policy(*,
                          network_policy: NetworkPolicyInput,
                          if_match: str) -> NetworkPolicyInfo
```

Replace the sandbox's whole network policy.

Fields left out are not kept from the current policy: an update with
only `outbound_proxy` drops `block_all` and the allow lists (open
egress through the proxy), and one without `outbound_proxy` removes
the proxy. `if_match` is the `etag` of the last read or update.

#### Sandbox.wait

```python
def wait(*,
         until: SandboxWaitState | Sequence[SandboxWaitState] = 'started',
         timeout: float = 60) -> Self
```

Wait until the sandbox reaches `until` (one state or any of several) and return `self`.

`timeout` is the wait budget in seconds (default 60; `0`, or a value
above about 24.8 days, waits without a deadline). Running out raises `RequestTimeoutError`;
reaching `destroyed` or `error` first (or `destroying`, unless
`until` includes `destroyed`) raises
`SandboxTerminalStateError`. How the wait observes the sandbox
(the events stream, the confirming read of a terminal report, the
final check, the batched reads without a stream, the macOS read after
`started`) is described in the README's "How waits work" section. A
target state the stream reports ends the wait with no read. A
terminal state the stream reports that is not the wait's target is
confirmed by one read only while budget remains; with the budget
spent, or when that read fails, the reported state is raised. Refused
credentials (`AuthenticationError`, `ForbiddenError`), a
closed client (`ClientClosedError`), a missing sandbox
(`NotFoundError`: a read answering 404, a complete batched read
that omits it, or the events stream's not-found, which ends the wait only
when the stream knew the sandbox (`was_known=true`) or this client
has already seen a snapshot or event of it (a not-found for an id the
stream has not seen yet leaves the wait to the batched reads, and one
from a stream chosen from an earlier API response, a learned endpoint,
is no answer: the sandbox is subscribed again on its region's stream
first)), a
response that breaks the API contract (`BadRequestError`) and
an unexpected error that is not an SDK error end the wait with their
own error instead (a missing sandbox after a reported `destroyed`
confirms it: that raises `SandboxTerminalStateError`). An id no
request can carry, or an id of another kind, raises
`BadRequestError` before any request. The events stream's
own credential refusals end the wait without batched reads: its first
two closes refusing the credential (code `4401`) are retried after
the reconnect back-off, and the third in a row raises
`AuthenticationError` (401, `UNAUTHORIZED`, source `SDK`);
a stream ticket refused with 401 or 403 raises that API error. A
read that fails transiently (no response, a stalled read, HTTP 429
other than `LIMIT_EXCEEDED`, or a 5xx other than 501) is retried
with back-off within the budget, and the timeout then carries the last
failure as its cause; without a deadline (`timeout=0`) it is retried
until the server answers or the caller cancels. The confirming read
and the final check's one read are not retried. Any other failed read
is raised at once.

#### Sandbox.access\_token

```python
@property
def access_token() -> Optional[str]
```

The sandbox-scoped bearer this handle currently authenticates with.

It comes from the create response (returned only by the first call of
a named get-or-create), a caller override (`get(id, access_token=...)`)
or a token the handle minted; `None` until one is known. Never
serialized by `to_json`.

#### Sandbox.access\_token\_expires\_at

```python
@property
def access_token_expires_at() -> Optional[datetime]
```

Expiry of `access_token`, or `None` when not reported.

#### Sandbox.ca\_certificate\_fingerprints

```python
@property
def ca_certificate_fingerprints() -> tuple[str, ...]
```

macOS only: the lowercase hex SHA-256 fingerprints of the CA
certificates the sandbox was created with (`create_macos(ca_certificates=...)`),
in request order without duplicates, as of the handle's last read;
empty when it has none or no read has reported them. Not part of
`to_json` (as the SSH gateway is not): `Daytona.get` reads
them again.

#### Sandbox.computer\_use

```python
@property
def computer_use() -> ComputerUseService
```

#### Sandbox.cpu

```python
@property
def cpu() -> Optional[float]
```

Reserved CPU (the guarantee), in cores (1 core = 2 vCPUs; a macOS core is one Mac CPU).

#### Sandbox.cpu\_max

```python
@property
def cpu_max() -> Optional[float]
```

CPU limit (the boot shape), in cores; `None` when the API did not report it.

#### Sandbox.created\_at

```python
@property
def created_at() -> Optional[datetime]
```

When the sandbox was created; `None` until a read reports it (a
`create*()` or `fork()` handle whose wait read nothing).

#### Sandbox.desktop

```python
@property
def desktop() -> DesktopSettings | None
```

The desktop settings the sandbox was created with, or for a forked or
snapshot-restored sandbox the ones captured from its source
(`DesktopSettings`).

Not live state: `computer_use.display.info()` reports the live
display size. Read from every response that carries it: `get()`,
`refresh_data()` and `list()` / `search()` items. `None` for a
sandbox without a desktop, and on a `create*()` or `fork()` handle
until a read, since those responses have no such field
(`refresh_data()` reads it). A wait's batched read, whose items omit
it, keeps the value the handle has. A `list()` / `search()` item
also keeps its own value when the detail read for its toolbox omits
the field, while `refresh_data()` takes the detail as it is: one
that omits the field clears the value.

#### Sandbox.disk

```python
@property
def disk() -> Optional[float]
```

Deprecated: GiB; use disk_mib.

#### Sandbox.disk\_max

```python
@property
def disk_max() -> Optional[float]
```

Deprecated: GiB; use disk_max_mib.

#### Sandbox.disk\_max\_mib

```python
@property
def disk_max_mib() -> Optional[int]
```

Disk limit in MiB; None when absent.

#### Sandbox.disk\_mib

```python
@property
def disk_mib() -> Optional[int]
```

Reserved disk in MiB; None until reported.

#### Sandbox.docker

```python
@property
def docker() -> DockerService
```

Docker Engine status inside the sandbox; see `DockerService`.

#### Sandbox.error

```python
@property
def error() -> Optional[str]
```

The failure the API recorded, or `None`.

#### Sandbox.forked\_from

```python
@property
def forked_from() -> Optional[str]
```

#### Sandbox.fs

```python
@property
def fs() -> FileSystemService
```

#### Sandbox.git

```python
@property
def git() -> GitService
```

#### Sandbox.gpu\_count

```python
@property
def gpu_count() -> Optional[int]
```

The number of GPUs the API reports for the sandbox.

`None` when no read has reported it (a create response does not
carry it); `0` is a reported count, as a Linux or macOS sandbox may
report it.

#### Sandbox.gpu\_type

```python
@property
def gpu_type() -> Optional[str]
```

The GPU type the API reports for the sandbox, such as `"h100"`, or
`"gb10"` for a DGX Spark; compare it with `GpuType`
(`sandbox.gpu_type == GpuType.GB10`). A type this SDK does not list is
kept as reported.

`None` when no read has reported it (a create response does not carry
it), for a sandbox without GPUs, and while the platform does not know a
GPU sandbox's type yet (before it is placed on a machine).

#### Sandbox.id

```python
@property
def id() -> str
```

#### Sandbox.image

```python
@property
def image() -> Optional[ImageRef]
```

The image the sandbox booted, or `None` (a snapshot restore, or not yet known).

#### Sandbox.image\_build\_id

```python
@property
def image_build_id() -> Optional[str]
```

The image build this sandbox booted from, or `None` for other image sources.

#### Sandbox.interpreter

```python
@property
def interpreter() -> InterpreterService
```

#### Sandbox.kvm

```python
@property
def kvm() -> Optional[bool]
```

Whether the sandbox was created with nested virtualization, so it
has `/dev/kvm` (`create(kvm=True)`); `None` until known.

A `create()` / `create_from_build()` handle holds the requested
value (`None` when the create left it to the server default) until a
read reports it; `get()`, `refresh_data()` and `list()` /
`search()` items report it. A read that omits it keeps the value the
handle already knows.

#### Sandbox.labels

```python
@property
def labels() -> Optional[Mapping[str, str]]
```

The sandbox labels: a fresh copy on every read (changing it changes
nothing); replace them with `set_labels`. `None` until the API
has reported them: a `create*()` handle whose wait read nothing, or a
`fork()` handle whose detail read failed or was skipped, holds only
what the create or fork response carries (call `refresh_data`
to load them).

#### Sandbox.last\_error

```python
@property
def last_error() -> Optional[SandboxLastError]
```

Why the last start or resume the sandbox accepted ended without
running it, or `None`: `"QUEUE_TIMEOUT"` when no runner took it
before its queue deadline (the sandbox is back at rest, data intact);
`"unknown"` for a reason this SDK does not know (see
`raw_last_error`). Cleared when the next start or resume is
accepted.

#### Sandbox.lifecycle\_policy

```python
@property
def lifecycle_policy() -> Optional[SandboxLifecycle]
```

#### Sandbox.mac\_boot\_mode

```python
@property
def mac_boot_mode() -> Optional[MacBootMode]
```

macOS only: how the sandbox resumed, as reported by the API, or None.

#### Sandbox.mcp

```python
@property
def mcp() -> SandboxMcpService
```

Sandbox MCP connections for agent frameworks.

#### Sandbox.memory

```python
@property
def memory() -> Optional[float]
```

Deprecated: GiB; use memory_mib.

#### Sandbox.memory\_max

```python
@property
def memory_max() -> Optional[float]
```

Deprecated: GiB; use memory_max_mib.

#### Sandbox.memory\_max\_mib

```python
@property
def memory_max_mib() -> Optional[int]
```

Memory limit in MiB; None when absent.

#### Sandbox.memory\_mib

```python
@property
def memory_mib() -> Optional[int]
```

Reserved memory in MiB; None until reported.

#### Sandbox.name

```python
@property
def name() -> Optional[str]
```

The sandbox name; `None` until the API reports it.

#### Sandbox.persistent

```python
@property
def persistent() -> Optional[bool]
```

Whether writable state survives stop/start and memory survives
pause/resume; `None` until known.

#### Sandbox.ports

```python
@property
def ports() -> PortsService
```

Listening ports and preview URLs.

A URL that opens without any credential: `ports.expose(port, public=True)`.
`ports.preview_link(port)` gives a private URL plus a token to send in
the `X-Daytona-Preview-Token` header. `ports.signed_preview_link(port)`
gives a private, time-limited URL that carries a token.

#### Sandbox.process

```python
@property
def process() -> ProcessService
```

#### Sandbox.pty

```python
@property
def pty() -> PtyService
```

#### Sandbox.raw\_last\_error

```python
@property
def raw_last_error() -> Optional[str]
```

`last_error` as the API sent it.

#### Sandbox.raw\_sandbox\_class

```python
@property
def raw_sandbox_class() -> Optional[str]
```

The class exactly as the API reported it, or `None` until known.

#### Sandbox.raw\_state

```python
@property
def raw_state() -> Optional[str]
```

Wire status string exactly as the server sent it (`None` before any read).

Informational only — the SDK never branches on this value.  Use
`state` for all flow-control logic; `raw_state` is useful for
logging when `state == "unknown"` (the SDK does not recognize the value).

#### Sandbox.region

```python
@property
def region() -> Optional[str]
```

#### Sandbox.reservation\_id

```python
@property
def reservation_id() -> Optional[str]
```

macOS only: the reservation selected by the current or latest successful claim.

`None` before the first claim, and on search reads (`search()`),
which omit it: `refresh_data()` reads it.

#### Sandbox.sandbox\_class

```python
@property
def sandbox_class() -> Optional[Literal['linux', 'macos', 'gpu', 'unknown']]
```

`"linux"`, `"macos"`, `"gpu"`, or `"unknown"` for a class this SDK does not know
(see `raw_sandbox_class`); `None` until the class is known.

#### Sandbox.snapshot

```python
@property
def snapshot() -> Optional[SnapshotRef]
```

The memory snapshot this sandbox resumed, or `None` when it booted an image.

#### Sandbox.spot

```python
@property
def spot() -> Optional[bool]
```

#### Sandbox.spot\_evicted\_at

```python
@property
def spot_evicted_at() -> Optional[datetime]
```

#### Sandbox.ssh\_gateway\_host

```python
@property
def ssh_gateway_host() -> Optional[str]
```

The host of the SSH gateway for the sandbox's region, as of the
handle's last read; `None` until a read reports it. The detail read
(`refresh_data`, `Daytona.get`) reports it; list and search
items may omit it, and a `create*()` or `fork()` handle whose wait
read nothing carries none: call `refresh_data`. Not part of
`to_json`.

Connect as the user `<sandbox id>#<token>`, with a token from
`create_access_token(operations=["ssh"])`:
`ssh -p <ssh_gateway_port> '<sandbox id>#<token>@<ssh_gateway_host>'`.

#### Sandbox.ssh\_gateway\_port

```python
@property
def ssh_gateway_port() -> Optional[int]
```

The port of the SSH gateway for the sandbox's region, as of the
handle's last read; `None` until a read reports it (see
`ssh_gateway_host`). A reported `0` is no port, `None`.

#### Sandbox.start\_pending

```python
@property
def start_pending() -> bool
```

Whether a start, resume or restart the sandbox accepted has not
reached `started` yet (it may be waiting for capacity, in any state
before `started`, `stopped` included). `stop` cancels it. As of
the handle's last read or event.

#### Sandbox.start\_timeout\_at

```python
@property
def start_timeout_at() -> Optional[datetime]
```

The deadline of the pending start or resume (when it stops waiting
for capacity), or `None` when none is pending.

#### Sandbox.started\_at

```python
@property
def started_at() -> Optional[datetime]
```

When the sandbox most recently started, as of the handle's last read.

A lifecycle wait decided by a sandbox-state event updates only the
state and the error, so after `start()` this can still be the value
read before it: call `refresh_data` for the new one.

#### Sandbox.state

```python
@property
def state() -> SandboxState
```

The last observed state; `"unknown"` before any read and for a state this SDK does not know.

#### Sandbox.stopped\_at

```python
@property
def stopped_at() -> Optional[datetime]
```

When the sandbox most recently stopped, as of the handle's last read
(like `started_at`, not refreshed by a wait an event decided).

#### Sandbox.updated\_at

```python
@property
def updated_at() -> Optional[datetime]
```

When the sandbox was last updated, as of the handle's last read
(`refresh_data`, `Daytona.get`, a list or search page).

#### Sandbox.user

```python
@property
def user() -> Optional[str]
```

#### Sandbox.volumes

```python
@property
def volumes() -> SandboxVolumesService
```

## AsyncSandbox

```python
class AsyncSandbox()
```

A sandbox handle with process/fs/git/interpreter/pty namespaces.

Built by the client (`create*()`, `get()`, `list()`, `fork()`); the
constructor is internal. Observed metadata is read-only and changes only
when the SDK reads the sandbox again (`refresh_data()`, a wait).

#### AsyncSandbox.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncSandbox.id

```python
@property
def id() -> str
```

#### AsyncSandbox.name

```python
@property
def name() -> Optional[str]
```

The sandbox name; `None` until the API reports it.

#### AsyncSandbox.state

```python
@property
def state() -> SandboxState
```

The last observed state; `"unknown"` before any read and for a state this SDK does not know.

#### AsyncSandbox.raw\_state

```python
@property
def raw_state() -> Optional[str]
```

Wire status string exactly as the server sent it (`None` before any read).

Informational only — the SDK never branches on this value.  Use
`state` for all flow-control logic; `raw_state` is useful for
logging when `state == "unknown"` (the SDK does not recognize the value).

#### AsyncSandbox.image

```python
@property
def image() -> Optional[ImageRef]
```

The image the sandbox booted, or `None` (a snapshot restore, or not yet known).

#### AsyncSandbox.snapshot

```python
@property
def snapshot() -> Optional[SnapshotRef]
```

The memory snapshot this sandbox resumed, or `None` when it booted an image.

#### AsyncSandbox.image\_build\_id

```python
@property
def image_build_id() -> Optional[str]
```

The image build this sandbox booted from, or `None` for other image sources.

#### AsyncSandbox.region

```python
@property
def region() -> Optional[str]
```

#### AsyncSandbox.labels

```python
@property
def labels() -> Optional[Mapping[str, str]]
```

The sandbox labels: a fresh copy on every read (changing it changes
nothing); replace them with `set_labels`. `None` until the API
has reported them: a `create*()` handle whose wait read nothing, or a
`fork()` handle whose detail read failed or was skipped, holds only
what the create or fork response carries (call `refresh_data`
to load them).

#### AsyncSandbox.cpu

```python
@property
def cpu() -> Optional[float]
```

Reserved CPU (the guarantee), in cores (1 core = 2 vCPUs; a macOS core is one Mac CPU).

#### AsyncSandbox.cpu\_max

```python
@property
def cpu_max() -> Optional[float]
```

CPU limit (the boot shape), in cores; `None` when the API did not report it.

#### AsyncSandbox.memory

```python
@property
def memory() -> Optional[float]
```

Deprecated: GiB; use memory_mib.

#### AsyncSandbox.memory\_max

```python
@property
def memory_max() -> Optional[float]
```

Deprecated: GiB; use memory_max_mib.

#### AsyncSandbox.disk

```python
@property
def disk() -> Optional[float]
```

Deprecated: GiB; use disk_mib.

#### AsyncSandbox.disk\_max

```python
@property
def disk_max() -> Optional[float]
```

Deprecated: GiB; use disk_max_mib.

#### AsyncSandbox.memory\_mib

```python
@property
def memory_mib() -> Optional[int]
```

Reserved memory in MiB; None until reported.

#### AsyncSandbox.memory\_max\_mib

```python
@property
def memory_max_mib() -> Optional[int]
```

Memory limit in MiB; None when absent.

#### AsyncSandbox.disk\_mib

```python
@property
def disk_mib() -> Optional[int]
```

Reserved disk in MiB; None until reported.

#### AsyncSandbox.disk\_max\_mib

```python
@property
def disk_max_mib() -> Optional[int]
```

Disk limit in MiB; None when absent.

#### AsyncSandbox.sandbox\_class

```python
@property
def sandbox_class() -> Optional[Literal['linux', 'macos', 'gpu', 'unknown']]
```

`"linux"`, `"macos"`, `"gpu"`, or `"unknown"` for a class this SDK does not know
(see `raw_sandbox_class`); `None` until the class is known.

#### AsyncSandbox.raw\_sandbox\_class

```python
@property
def raw_sandbox_class() -> Optional[str]
```

The class exactly as the API reported it, or `None` until known.

#### AsyncSandbox.mac\_boot\_mode

```python
@property
def mac_boot_mode() -> Optional[MacBootMode]
```

macOS only: how the sandbox resumed, as reported by the API, or None.

#### AsyncSandbox.persistent

```python
@property
def persistent() -> Optional[bool]
```

Whether writable state survives stop/start and memory survives
pause/resume; `None` until known.

#### AsyncSandbox.kvm

```python
@property
def kvm() -> Optional[bool]
```

Whether the sandbox was created with nested virtualization, so it
has `/dev/kvm` (`create(kvm=True)`); `None` until known.

A `create()` / `create_from_build()` handle holds the requested
value (`None` when the create left it to the server default) until a
read reports it; `get()`, `refresh_data()` and `list()` /
`search()` items report it. A read that omits it keeps the value the
handle already knows.

#### AsyncSandbox.desktop

```python
@property
def desktop() -> DesktopSettings | None
```

The desktop settings the sandbox was created with, or for a forked or
snapshot-restored sandbox the ones captured from its source
(`DesktopSettings`).

Not live state: `computer_use.display.info()` reports the live
display size. Read from every response that carries it: `get()`,
`refresh_data()` and `list()` / `search()` items. `None` for a
sandbox without a desktop, and on a `create*()` or `fork()` handle
until a read, since those responses have no such field
(`refresh_data()` reads it). A wait's batched read, whose items omit
it, keeps the value the handle has. A `list()` / `search()` item
also keeps its own value when the detail read for its toolbox omits
the field, while `refresh_data()` takes the detail as it is: one
that omits the field clears the value.

#### AsyncSandbox.spot

```python
@property
def spot() -> Optional[bool]
```

#### AsyncSandbox.spot\_evicted\_at

```python
@property
def spot_evicted_at() -> Optional[datetime]
```

#### AsyncSandbox.gpu\_count

```python
@property
def gpu_count() -> Optional[int]
```

The number of GPUs the API reports for the sandbox.

`None` when no read has reported it (a create response does not
carry it); `0` is a reported count, as a Linux or macOS sandbox may
report it.

#### AsyncSandbox.gpu\_type

```python
@property
def gpu_type() -> Optional[str]
```

The GPU type the API reports for the sandbox, such as `"h100"`, or
`"gb10"` for a DGX Spark; compare it with `GpuType`
(`sandbox.gpu_type == GpuType.GB10`). A type this SDK does not list is
kept as reported.

`None` when no read has reported it (a create response does not carry
it), for a sandbox without GPUs, and while the platform does not know a
GPU sandbox's type yet (before it is placed on a machine).

#### AsyncSandbox.lifecycle\_policy

```python
@property
def lifecycle_policy() -> Optional[SandboxLifecycle]
```

#### AsyncSandbox.forked\_from

```python
@property
def forked_from() -> Optional[str]
```

#### AsyncSandbox.created\_at

```python
@property
def created_at() -> Optional[datetime]
```

When the sandbox was created; `None` until a read reports it (a
`create*()` or `fork()` handle whose wait read nothing).

#### AsyncSandbox.updated\_at

```python
@property
def updated_at() -> Optional[datetime]
```

When the sandbox was last updated, as of the handle's last read
(`refresh_data`, `Daytona.get`, a list or search page).

#### AsyncSandbox.started\_at

```python
@property
def started_at() -> Optional[datetime]
```

When the sandbox most recently started, as of the handle's last read.

A lifecycle wait decided by a sandbox-state event updates only the
state and the error, so after `start()` this can still be the value
read before it: call `refresh_data` for the new one.

#### AsyncSandbox.stopped\_at

```python
@property
def stopped_at() -> Optional[datetime]
```

When the sandbox most recently stopped, as of the handle's last read
(like `started_at`, not refreshed by a wait an event decided).

#### AsyncSandbox.reservation\_id

```python
@property
def reservation_id() -> Optional[str]
```

macOS only: the reservation selected by the current or latest successful claim.

`None` before the first claim, and on search reads (`search()`),
which omit it: `refresh_data()` reads it.

#### AsyncSandbox.ca\_certificate\_fingerprints

```python
@property
def ca_certificate_fingerprints() -> tuple[str, ...]
```

macOS only: the lowercase hex SHA-256 fingerprints of the CA
certificates the sandbox was created with (`create_macos(ca_certificates=...)`),
in request order without duplicates, as of the handle's last read;
empty when it has none or no read has reported them. Not part of
`to_json` (as the SSH gateway is not): `Daytona.get` reads
them again.

#### AsyncSandbox.user

```python
@property
def user() -> Optional[str]
```

#### AsyncSandbox.ssh\_gateway\_host

```python
@property
def ssh_gateway_host() -> Optional[str]
```

The host of the SSH gateway for the sandbox's region, as of the
handle's last read; `None` until a read reports it. The detail read
(`refresh_data`, `Daytona.get`) reports it; list and search
items may omit it, and a `create*()` or `fork()` handle whose wait
read nothing carries none: call `refresh_data`. Not part of
`to_json`.

Connect as the user `<sandbox id>#<token>`, with a token from
`create_access_token(operations=["ssh"])`:
`ssh -p <ssh_gateway_port> '<sandbox id>#<token>@<ssh_gateway_host>'`.

#### AsyncSandbox.ssh\_gateway\_port

```python
@property
def ssh_gateway_port() -> Optional[int]
```

The port of the SSH gateway for the sandbox's region, as of the
handle's last read; `None` until a read reports it (see
`ssh_gateway_host`). A reported `0` is no port, `None`.

#### AsyncSandbox.error

```python
@property
def error() -> Optional[str]
```

The failure the API recorded, or `None`.

#### AsyncSandbox.start\_pending

```python
@property
def start_pending() -> bool
```

Whether a start, resume or restart the sandbox accepted has not
reached `started` yet (it may be waiting for capacity, in any state
before `started`, `stopped` included). `stop` cancels it. As of
the handle's last read or event.

#### AsyncSandbox.last\_error

```python
@property
def last_error() -> Optional[SandboxLastError]
```

Why the last start or resume the sandbox accepted ended without
running it, or `None`: `"QUEUE_TIMEOUT"` when no runner took it
before its queue deadline (the sandbox is back at rest, data intact);
`"unknown"` for a reason this SDK does not know (see
`raw_last_error`). Cleared when the next start or resume is
accepted.

#### AsyncSandbox.raw\_last\_error

```python
@property
def raw_last_error() -> Optional[str]
```

`last_error` as the API sent it.

#### AsyncSandbox.start\_timeout\_at

```python
@property
def start_timeout_at() -> Optional[datetime]
```

The deadline of the pending start or resume (when it stops waiting
for capacity), or `None` when none is pending.

#### AsyncSandbox.access\_token

```python
@property
def access_token() -> Optional[str]
```

The sandbox-scoped bearer this handle currently authenticates with.

It comes from the create response (returned only by the first call of
a named get-or-create), a caller override (`get(id, access_token=...)`)
or a token the handle minted; `None` until one is known. Never
serialized by `to_json`.

#### AsyncSandbox.access\_token\_expires\_at

```python
@property
def access_token_expires_at() -> Optional[datetime]
```

Expiry of `access_token`, or `None` when not reported.

#### AsyncSandbox.process

```python
@property
def process() -> AsyncProcessService
```

#### AsyncSandbox.fs

```python
@property
def fs() -> AsyncFileSystemService
```

#### AsyncSandbox.git

```python
@property
def git() -> AsyncGitService
```

#### AsyncSandbox.interpreter

```python
@property
def interpreter() -> AsyncInterpreterService
```

#### AsyncSandbox.pty

```python
@property
def pty() -> AsyncPtyService
```

#### AsyncSandbox.computer\_use

```python
@property
def computer_use() -> AsyncComputerUseService
```

#### AsyncSandbox.docker

```python
@property
def docker() -> AsyncDockerService
```

Docker Engine status inside the sandbox; see `AsyncDockerService`.

#### AsyncSandbox.ports

```python
@property
def ports() -> AsyncPortsService
```

Listening ports and preview URLs.

A URL that opens without any credential: `ports.expose(port, public=True)`.
`ports.preview_link(port)` gives a private URL plus a token to send in
the `X-Daytona-Preview-Token` header. `ports.signed_preview_link(port)`
gives a private, time-limited URL that carries a token.

#### AsyncSandbox.mcp

```python
@property
def mcp() -> AsyncSandboxMcpService
```

Sandbox MCP connections for agent frameworks.

#### AsyncSandbox.volumes

```python
@property
def volumes() -> AsyncSandboxVolumesService
```

#### AsyncSandbox.metrics

```python
async def metrics() -> SystemMetrics
```

A snapshot of the sandbox's CPU, memory and disk usage.

#### AsyncSandbox.exec

```python
async def exec(command: Optional[str] = None,
               *,
               argv: Optional[Sequence[str]] = None,
               cwd: Optional[str] = None,
               env: Optional[Mapping[str, str]] = None,
               user: Optional[str] = None,
               shell: Optional[str] = None,
               login: Optional[bool] = None,
               stdin: StdinMode = 'closed',
               timeout: Optional[float] = None,
               execution_timeout: Optional[float] = None,
               name: Optional[str] = None,
               keep_logs: Optional[RunKeepLogs] = None,
               tag: Optional[str] = None) -> ProcessResult
```

Run a command, wait for its shell to exit, and collect its output.

A convenience alias for `process.run` — identical behaviour, same
parameters, same return value.

**Shell selection.** Passing a string `command` runs it through the
sandbox shell: `bash` when the image has it, else `sh`. Pass
`shell=` to pin another interpreter, and quote globs and
brackets (`pip install -e '.[test]'`) so the command means the same
under any shell. Use `argv=` to bypass the shell entirely, which is
the safe form for untrusted arguments. For persistent shell state, use
`process.create_session`.

**Background processes.** The call returns when the shell exits. If the
command launches a background child that holds output open (e.g.
`python3 -m http.server 8000 &`), the call waits at most ~2 seconds
for output to drain and then returns; output the child writes later is not
part of the result. For a long-running server use
`process.start`, which returns a `ProcessHandle` immediately
(logs, wait, kill). Alternatively redirect: `nohup cmd > server.log 2>&1 &`.

:param command: Shell command string; mutually exclusive with `argv`.
:param argv: Argument vector for shell-free execution.
:param cwd: Working directory inside the sandbox.
:param env: Extra environment variables merged into the process environment.
    The process and everything it starts can read them; pass credentials
    for HTTPS APIs as project secrets attached to the sandbox instead.
:param shell: Shell binary to use (e.g. `"bash"`); overrides auto-detection.
:param timeout: Caller wait budget in seconds. Omit to wait until the process
    ends. Does not kill the process; use `execution_timeout` for that.
:param stdin: Only `"closed"` (default); `"open"` is refused, as by
    `process.run`.
:param execution_timeout: Server-side deadline in seconds. The sandbox kills
    the process tree when this expires. Omitted or `0` means no deadline.
:param keep_logs: How long the sandbox keeps the process log: `"on_exit_ttl"`
    (default) or `"until_cleanup"`.
:returns: `daytona.v2.types.ProcessResult` with `stdout`, `stderr`,
    `output`, `logs`, `exit_code`, and `reason`.

#### AsyncSandbox.run\_code

```python
async def run_code(code: str,
                   /,
                   *,
                   language: Optional[str] = None,
                   context: str | AsyncInterpreterContext | InterpreterContextJSON | None = None,
                   isolated: bool = False,
                   timeout: Optional[float] = None,
                   cwd: Optional[str] = None,
                   env: Optional[Mapping[str, str]] = None) -> InterpreterResult
```

Execute code and return its result: an alias for `interpreter.run()`, same parameters and errors.

#### AsyncSandbox.to\_json

```python
def to_json() -> SandboxHandleJSON
```

The handle's metadata as `SandboxHandleJSON` (camelCase, no URL, no credential).

A snapshot, not a way back: reconnect to a stored sandbox with
`client.get(json["sandboxId"])`. A key is present only when the handle
knows its value; timestamps are RFC 3339 strings.

#### AsyncSandbox.set\_labels

```python
async def set_labels(labels: Mapping[str, str], /) -> Mapping[str, str]
```

Replace the sandbox's labels; pass `{}` to clear all but `name`.

The reserved `name` label, which `Daytona.find_by_name` and a
`name` label search match, is kept unless `labels` sets it: without
a `name` key the sandbox is read first (one more request, which also
refreshes this handle's metadata) and the `name` label it reports,
if any, is sent along (a read without labels reports none); the read and the write are not atomic. The `name`
label cannot be removed. Returns the labels the API applied, as a fresh
plain `dict` (typed `Mapping`, as `labels` is): changing it
changes nothing. An empty label key is refused with
`daytona.v2.errors.BadRequestError` before any request. A
sandbox that is deleted or being deleted raises
`ConflictError` (`CONFLICT`); one the API no longer finds raises
`NotFoundError`.

#### AsyncSandbox.entrypoint\_logs

```python
async def entrypoint_logs() -> str
```

Return the sandbox entrypoint-session log as text.

#### AsyncSandbox.update\_env

```python
async def update_env(env: Optional[Mapping[str, str]] = None,
                     *,
                     unset: Sequence[str] = ()) -> None
```

Update SDK-managed environment entries for new processes, PTYs, and sessions.

Processes, PTYs, and sessions started after this call inherit the updated
environment. Running processes and already-running session kernels keep
their current environment unchanged. `unset` removes only values
previously set through `update_env()`; image-level environment entries
remain untouched. The processes, PTYs and sessions started afterwards can
read these variables; pass credentials for HTTPS APIs as project secrets
attached to the sandbox instead.

#### AsyncSandbox.refresh\_data

```python
async def refresh_data() -> None
```

Read the sandbox's metadata from the API again.

#### AsyncSandbox.wait

```python
async def wait(*,
               until: SandboxWaitState | Sequence[SandboxWaitState] = 'started',
               timeout: float = 60) -> Self
```

Wait until the sandbox reaches `until` (one state or any of several) and return `self`.

`timeout` is the wait budget in seconds (default 60; `0`, or a value
above about 24.8 days, waits without a deadline). Running out raises `RequestTimeoutError`;
reaching `destroyed` or `error` first (or `destroying`, unless
`until` includes `destroyed`) raises
`SandboxTerminalStateError`. How the wait observes the sandbox
(the events stream, the confirming read of a terminal report, the
final check, the batched reads without a stream, the macOS read after
`started`) is described in the README's "How waits work" section. A
target state the stream reports ends the wait with no read. A
terminal state the stream reports that is not the wait's target is
confirmed by one read only while budget remains; with the budget
spent, or when that read fails, the reported state is raised. Refused
credentials (`AuthenticationError`, `ForbiddenError`), a
closed client (`ClientClosedError`), a missing sandbox
(`NotFoundError`: a read answering 404, a complete batched read
that omits it, or the events stream's not-found, which ends the wait only
when the stream knew the sandbox (`was_known=true`) or this client
has already seen a snapshot or event of it (a not-found for an id the
stream has not seen yet leaves the wait to the batched reads, and one
from a stream chosen from an earlier API response, a learned endpoint,
is no answer: the sandbox is subscribed again on its region's stream
first)), a
response that breaks the API contract (`BadRequestError`) and
an unexpected error that is not an SDK error end the wait with their
own error instead (a missing sandbox after a reported `destroyed`
confirms it: that raises `SandboxTerminalStateError`). An id no
request can carry, or an id of another kind, raises
`BadRequestError` before any request. The events stream's
own credential refusals end the wait without batched reads: its first
two closes refusing the credential (code `4401`) are retried after
the reconnect back-off, and the third in a row raises
`AuthenticationError` (401, `UNAUTHORIZED`, source `SDK`);
a stream ticket refused with 401 or 403 raises that API error. A
read that fails transiently (no response, a stalled read, HTTP 429
other than `LIMIT_EXCEEDED`, or a 5xx other than 501) is retried
with back-off within the budget, and the timeout then carries the last
failure as its cause; without a deadline (`timeout=0`) it is retried
until the server answers or the caller cancels. The confirming read
and the final check's one read are not retried. Any other failed read
is raised at once.

#### AsyncSandbox.start

```python
async def start(*,
                timeout: float = 60,
                queue_timeout_seconds: Optional[int] = None) -> None
```

Submit a cold start immediately and wait until the sandbox is `started`.

Disk is retained, but saved memory and processes are discarded, including
when the sandbox is paused. Use `resume` to restore paused memory.

`timeout` is the wait budget in seconds (default 60; `0`, or a
value above about 24.8 days, = no deadline); a terminal state raises `SandboxTerminalStateError`;
the wait's other errors are as `wait` describes. Whether the
sandbox can be started is the API's decision: a refusal surfaces as its
typed error unchanged. Every call sends a start request without an
initial read, regardless of cached state: it neither skips a running
sandbox, joins an existing start, nor waits for a stop or pause to
settle (the API answers those with its conflict error). HTTP 503 (any
code) and HTTP 429 other than `LIMIT_EXCEEDED` are retried within
`timeout`, using the server's retry hint or 1-second backoff doubling
to 10 seconds; `timeout=0` or above about 24.8 days leaves retries
and readiness unbounded. The last refusal raises unchanged when another
retry cannot fit (`ServiceUnavailableError` carries the server's
hint in `retry_after_seconds`). Connection failures and client
timeouts are never retried. Retry time from refused attempts and pauses
is deducted from readiness, excluding the accepted request's duration;
with no refusal, the full wait budget starts at acceptance.

**Waiting for capacity.** The platform accepts the start even when no
runner has room now, and the start waits for one: the sandbox reports
`start_pending` (and `start_timeout_at`) meanwhile, in
whatever state it waits in (`stopped` included). `queue_timeout_seconds`
bounds that wait on the server (`-1` the maximum; omitted, the
server's default of one day, capped by the deployment); it is sent
only when passed, never derived from `timeout`. When no runner takes
the start in time, the sandbox returns to `stopped` with its disk
intact (`last_error` `"QUEUE_TIMEOUT"`) and this raises
`QueueTimeoutError`, a `SandboxTerminalStateError`; call
`start` again, later or with a longer `queue_timeout_seconds`.
When `timeout` runs out first this raises `RequestTimeoutError`
saying the sandbox is still waiting to start: the start goes on (it is
not cancelled), and `stop` cancels it. A short
`queue_timeout_seconds` is the fail-fast choice for callers that try
another region instead of waiting. The platform exposes no queue
position or estimate.

The wait after it is the wait every call makes (the README's "How
waits work"), with one difference: a `started` the events stream
already held before the request may be from before it, so it ends the
wait only once the snapshot of a fresh subscribe (or a live event)
shows it; a fresh target event ends the wait with no read, except for
the macOS read below. When the server answers with the start's version,
any observation older than the start is ignored; against a server that
does not, a sandbox that stays `stopped` or `paused` (a start the
platform did not carry out) runs the budget out.

A stopped or paused macOS sandbox starts with its disk and size on any Mac of the
organization (the handle reads the sandbox once more after the events
stream reports `started`, while budget remains, for its boot mode and
reservation; a failed read keeps the observed success). Other fields,
`started_at`, `spot_evicted_at` and the `lifecycle_policy`
deadlines included, are as of the last read. After a start on a different Mac, iCloud asks the user to sign in again. It raises `ConflictError` with
`DISK_NOT_READY` while its disk is not ready yet (retry later),
`NO_FREE_SLOT` when no Mac of the organization has space for its
size, `MAC_DISK_FULL` when the Mac with space is low on free disk
space, and `NO_ACTIVE_RESERVATION` when the organization has no Mac
reservation in the region and auto-reserve is off. When the
organization has no Mac reservation in the region and auto-reserve is
on, the start buys one, so it can fail as a create that buys one does: `LimitExceededError` with
`limit == "max_mac_reservations"` at the organization's Mac
reservation limit, `AUTO_RESERVE_LIMIT_REACHED`,
`NO_MAC_AVAILABLE`, `INSUFFICIENT_BALANCE` or `CHARGE_FAILED`.

#### AsyncSandbox.stop

```python
async def stop(*, timeout: float = 60) -> None
```

Stop the sandbox and wait until it is `stopped`.

`timeout` is the wait budget in seconds (default 60; `0`, or a
value above about 24.8 days, = no deadline); running out raises `RequestTimeoutError`, and a
terminal state raises `SandboxTerminalStateError`; the wait's
other errors are as `wait` describes. Which
sandboxes can stop (persistent non-GPU sandboxes, including macOS) is the API's
decision; a refusal surfaces as its typed error. While it is stopped,
toolbox calls (process, files, git, …) and its preview URLs answer
`SandboxNotRunningError` (409, `SANDBOX_NOT_RUNNING`);
`start` it first.

A stop also cancels a start, resume or restart that is still waiting
for capacity (`start_pending`): the sandbox returns to where it
rested and keeps its data: `stopped`, or, when the API answers the
stop with `paused` (a resume no runner had taken yet), `paused`
with its memory, where the wait then ends. Abandoning a wait (a timeout, a cancelled task, a closed
client) never cancels anything on the server; `delete` deletes
the sandbox and its data instead.

#### AsyncSandbox.pause

```python
async def pause(*, timeout: float = 60) -> None
```

Pause the sandbox with its memory and wait until it is `paused`.

Persistence is required; sandboxes with volumes cannot pause. Memory
and processes survive pause/resume, unlike stop/start, which keeps disk.
`timeout` is the wait budget in seconds (default 60; `0`, or a
value above about 24.8 days, = no deadline). A pause that fails returns the sandbox to `started`; this
then raises `SandboxTerminalStateError` once that state is
confirmed (see the README's "How waits work"; without the events
stream, up to one 30-second held read later). A paused macOS sandbox
keeps its memory on its Mac. With auto-renew on, it keeps its
reservation renewing; otherwise the sandbox is stopped, with its disk,
before the reservation ends.

#### AsyncSandbox.resume

```python
async def resume(*,
                 timeout: float = 60,
                 queue_timeout_seconds: Optional[int] = None) -> None
```

Restore a paused sandbox's memory and processes and wait until it is `started`.

Unlike `start`, this preserves saved memory and requires a paused sandbox.

`timeout` is the wait budget in seconds (default 60; `0`, or a
value above about 24.8 days, = no deadline). A resume that cannot finish ends `stopped`; this then
raises `SandboxTerminalStateError`. A macOS sandbox is read once
more after the events stream reports `started`, while budget
remains, for its boot mode and reservation; a failed read keeps the
observed success. Other fields, `started_at`, `spot_evicted_at` and
the `lifecycle_policy` deadlines included, are as of the last read.

A resume waits for capacity as `start` does
(`queue_timeout_seconds`, `start_pending`): when no runner takes
it in time, the sandbox returns to `paused` with its memory intact and
this raises `QueueTimeoutError`; when `timeout` runs out first
this raises `RequestTimeoutError` saying it is still waiting, and
`stop` cancels it.

Whether the sandbox can resume is the API's decision; a refusal
surfaces as its typed error. Capacity refusals retry exactly as on
`start`, sharing `timeout` with readiness; `timeout=0`
leaves both unbounded. A sandbox that is not paused, or whose
saved state is unavailable, raises `ConflictError` with
`CONFLICT`, and a sandbox class that cannot resume raises
`NotSupportedForClassError` (`NOT_SUPPORTED_FOR_CLASS`). A
paused macOS sandbox whose Mac reservation is ending raises
`ConflictError` with
`NO_ACTIVE_RESERVATION`: its memory is on that Mac, so another
reservation cannot take it over. The sandbox is stopped with its disk
when the reservation ends, and `start` can then start it under
another reservation. A suspended organization raises
`OrgSuspendedError`, a project at its monthly budget
`ProjectBudgetExceededError`, and a resume the platform cannot
take now `ServiceUnavailableError`.

#### AsyncSandbox.restart

```python
async def restart(*,
                  timeout: float = 60,
                  queue_timeout_seconds: Optional[int] = None) -> None
```

Restart a running sandbox and wait until it is up again.

A persistent Linux or Windows sandbox stops, keeping its disk, then starts
again, and the wait ends when it is `started` again. A GPU sandbox that runs
in a virtual machine reboots in place instead, keeping its GPUs, address and
disk: it stays `started` throughout, and the wait ends once its toolbox
answers again (the sandbox's own setup, such as its user and environment, may
still be finishing for a moment). Either way running processes and
memory are not kept. `timeout` is the wait budget in seconds, counted from the
restart's acceptance (default 60; `0`, or a value above about 24.8 days, = no
deadline); there is no option to return without waiting.

The API's answer says which restart it is: `running` for a reboot in place,
`stopping` (or any other status) for a stop and a start. For a reboot in place the wait asks
the sandbox's toolbox for its version, at most every half second; an answer
that fails transiently (no response, a client timeout, HTTP 429 other than
`LIMIT_EXCEEDED`, a 5xx other than 501: the rebooting guest) is asked again
with back-off within the budget, and the timeout
(`RequestTimeoutError`) then carries the last failure as its cause. A
toolbox that answers that the sandbox is not running
(`SandboxNotRunningError`) or that it failed to start
(`SandboxStartFailedError`, the answer after a reboot that failed)
ends the wait with one read of the sandbox: a state other than `started`
(`error` after a failed reboot) raises `SandboxTerminalStateError`
with the sandbox's reason, else the toolbox's error is raised. Any other failure is raised at once. A handle with
no toolbox URL (one built from an id) reads the sandbox once first.

For a stop and a start, the wait counts `started` only after it has seen the
sandbox leave it (`stopping`, `stopped` or a start state), so the `started` before the
restart never ends it. Each step waits as the README's "How waits work"
describes: a terminal report is confirmed by one read only while budget
remains, and with the budget spent, or when that read fails, the
reported state is raised; a target state the events stream already held
when a step began (possibly from before the restart) counts only once a
fresh snapshot shows it. A confirming read can also refute the report
(it shows a state the step goes on through): the step keeps waiting,
and a report the stream keeps repeating is read again on the back-off
the README describes. Refused credentials (`AuthenticationError`,
`ForbiddenError`; the events stream's own refusals as
`wait` describes), a closed client (`ClientClosedError`),
a missing sandbox (`NotFoundError`, as `wait` describes),
a response that breaks the API contract (`BadRequestError`) and
an unexpected error that is not an SDK error end the wait with their
own error instead, with one exception:
when the events stream reported `destroyed` and the
confirming read no longer finds the sandbox, that confirms the report
and `SandboxTerminalStateError` is raised.

The start after the stop waits for capacity as `start` does
(`queue_timeout_seconds`, `start_pending`): when the server
answers with the restart's version, observations older than the
restart are ignored, a `stopped` sandbox whose start is pending keeps
the wait going, and one whose start ended raises
`QueueTimeoutError` when no runner took it in time (the sandbox
stays `stopped`, its disk intact), or `SandboxTerminalStateError`
with its reason otherwise. When `timeout` runs out first this raises
`RequestTimeoutError` saying it is still waiting to start, and
`stop` cancels it. The rest of this paragraph describes a server
that does not answer with the version.

Reaching `error`, `destroying` or `destroyed` raises
`SandboxTerminalStateError`; so does a return to `stopped` or
`paused` once the wait has seen the start begin. The wait runs out
(`RequestTimeoutError`) when the start after the stop is refused, or
fails before the wait sees it begin, and the sandbox stays `stopped` (the
reason is in `error`), and when the sandbox stops and starts again between
two of the wait's observations (reads or events). Reads are not always in order:
a read that shows a start state before the stop can let the `started` before
the restart end the wait.

Whether the sandbox can restart is the API's decision; a refusal surfaces as its
typed error: a sandbox class that cannot restart (macOS, or a GPU sandbox that
does not run in a virtual machine) raises `NotSupportedForClassError`
(`NOT_SUPPORTED_FOR_CLASS`), a sandbox that is not persistent, not running or
already restarting `ConflictError` (`CONFLICT`), a suspended
organization `OrgSuspendedError`, and a project at its monthly budget
`ProjectBudgetExceededError`. `ServiceUnavailableError` (503)
means the platform could not start the restart or, for a GPU sandbox, that a
restart is still under way: check the sandbox (its toolbox answers again once
the reboot is done) before retrying, since a retry reboots it again. An answer
without a `status` string raises `BadRequestError` (source `SDK`)
with nothing waited for.

#### AsyncSandbox.fork

```python
async def fork(*,
               name: Optional[str] = None,
               memory: Optional[bool] = None,
               wait_seconds: float = 60,
               idempotency_key: Optional[str] = None) -> AsyncSandbox
```

Fork this sandbox and return the fork's handle.

Fork requires a persistent sandbox (`persistent=True` on create);
on one that is not, the API raises `ConflictError` (409).
Sandboxes with attached volumes cannot fork.
While the source is still starting, stopping or pausing, the API may report
`SANDBOX_TRANSITION_IN_PROGRESS`. This submission retries that code
for up to 30 seconds; other conflicts are raised immediately.
Pass `idempotency_key` to retry the same source and fork options
across calls. Omitting it generates a fresh key per call, even for
named forks. Reusing a key for a different fork raises
`ConflictError` (409); a fork that is no longer available
raises `GoneError` (410). Deleting the fork releases its key.
By default the fork continues from the source's memory (running
processes included). `memory=False` copies only the disk, and the
fork boots fresh. A macOS fork copies the disk only: omit `memory`
or pass `memory=False` (`memory=True` is refused with
`NOT_SUPPORTED_FOR_CLASS`); a fork of a running macOS sandbox boots
with a fresh machine identity. A macOS fork answers `DISK_NOT_READY`
while the source's disk is not ready yet; retry later.

`wait_seconds` (default 60; `0` returns as soon as the API accepts
the fork; a value above about 24.8 days, the timer maximum, waits with
no deadline) bounds the wait for the state the fork settles in: a fork of
a running source waits for `started`, even if a macOS fork is
temporarily `stopped` while its source releases the disk. A fork of
a paused or stopped macOS source waits for `stopped`. Forks of a
persistent Linux source otherwise rest `paused` for a memory fork of a paused source, else
`stopped` (call `start()`). A fork that waits reads its source just
before the request; a source read while it moves (`queued`,
`creating` or `starting` toward `started`, `pausing` toward
`paused`, `stopping` toward `stopped`) counts as the state it
moves to, since the API forks it from there, and a source read as
`unknown`, `error`, `destroying` or `destroyed` waits for the
first of `started`, `paused` and `stopped`. Like `create()`, `fork()` never raises
because of how the wait ended: the default 60-second budget may return
a not-yet-started handle. When the budget runs out or the fork fails,
it returns the handle — check `fork.state`.

#### AsyncSandbox.delete

```python
async def delete(*, timeout: float = 60) -> None
```

Delete the sandbox and wait until it is `destroyed`.

A delete also cancels a create that is still waiting for capacity or
booting, and releases its idempotency key. It deletes the sandbox and
its data even while a start or resume is waiting for capacity: to cancel
only that start and keep the data, call `stop` instead.

`timeout` is the wait budget in seconds (default 60; `0`, or a
value above about 24.8 days, = no deadline); running out raises `RequestTimeoutError`, and an
`error` state raises `SandboxTerminalStateError` (one the
events stream reports is confirmed by one read first while budget
remains, and a confirming read, plain or batched, that refutes it
leaves the wait going, the report read again on the back-off the
README describes while the stream repeats it; with the budget spent,
or when that read fails, the reported state is raised; an `error`
that a batched read made while no stream can decide shows ends the
wait at once). Refused credentials (`AuthenticationError`,
`ForbiddenError`; the events stream's own refusals as
`wait` describes), a closed client (`ClientClosedError`),
a response that breaks the API contract (`BadRequestError`) and
an unexpected error that is not an SDK error end the wait with their
own error instead. A sandbox the server no longer finds while waiting
counts as destroyed: a plain read of it answering 404, a complete
batched read whose successful answer omits it, or the events stream's not-found, which ends the wait only
when the stream knew the sandbox (`was_known=true`) or this client
has already seen a snapshot or event of it (a not-found for an id the
stream has not seen yet leaves the wait to the batched reads, and one
from a stream chosen from an earlier API response, a learned endpoint,
is no answer: the sandbox is subscribed again on its region's stream
first). A batched read request that fails
is never a missing sandbox and never completes the delete: a transient
failure is retried within the budget, and any other ends the wait with
its error (the request's own 404 as `NotSupportedError`, 501).
Deleting the sandbox's image or snapshot
right afterwards may still be refused with 409 for a while:
`images.delete()` and `snapshots.delete()` retry it when the API
answers `SANDBOX_TRANSITION_IN_PROGRESS`, and raise a plain
`CONFLICT` at once.

#### AsyncSandbox.update\_lifecycle\_policy

```python
async def update_lifecycle_policy(*,
                                  timeout_seconds: Optional[int] = None,
                                  on_timeout: Optional[LifecycleAction] = None,
                                  idle_expiry_seconds: Optional[int] = None,
                                  on_idle_timeout: Optional[LifecycleAction] = None,
                                  wake_on_request: Optional[bool] = None) -> SandboxLifecycle
```

Update this sandbox's lifecycle policy; omitted knobs stay unchanged.

`timeout_seconds` re-anchors the deadline from now (`>= 1`; the timeout
cannot be disabled). `idle_expiry_seconds=DISABLED` clears the idle pair;
arming it on a sandbox with no idle policy requires `on_idle_timeout`.
`wake_on_request=True` enables automatic start/resume on incoming
authenticated toolbox, SSH and private-preview requests for persistent Linux only; `False` disables it.
Setting either action to `"delete"` — or touching a pair whose current
or resulting action is `"delete"` — requires the API key to hold
`delete:sandboxes` in addition to `write:sandboxes`. A sandbox that
is deleted or being deleted raises `ConflictError` (`CONFLICT`).

#### AsyncSandbox.reset\_idle\_timer

```python
async def reset_idle_timer() -> SandboxLifecycle
```

Reset this sandbox's idle timer (an explicit out-of-band keepalive).

For work the platform cannot see: bumps the sandbox's activity clock
(`last_activity_at`, attributed
server-side to the `api` source), which restarts the idle countdown —
`idle_timeout_at` re-anchors to now + `idle_expiry_seconds`. The
wall-clock `timeout_at` is NOT affected. Succeeds whether or not an
idle timeout is armed (an unarmed sandbox echoes
`idle_timeout_at=None`), and in any state but deleting or deleted —
a never-started sandbox already carries its creation-time activity
stamp, which the reset advances. A sandbox that is deleted or being
deleted raises `ConflictError` (`CONFLICT`).

The echo is the full post-reset lifecycle, the same shape
`update_lifecycle_policy` returns. Advance-only: a newer concurrent
activity bump keeps the clock, and what comes back is the state that
won.

#### AsyncSandbox.get\_network\_policy

```python
async def get_network_policy() -> NetworkPolicyInfo
```

#### AsyncSandbox.update\_network\_policy

```python
async def update_network_policy(*,
                                network_policy: NetworkPolicyInput,
                                if_match: str) -> NetworkPolicyInfo
```

Replace the sandbox's whole network policy.

Fields left out are not kept from the current policy: an update with
only `outbound_proxy` drops `block_all` and the allow lists (open
egress through the proxy), and one without `outbound_proxy` removes
the proxy. `if_match` is the `etag` of the last read or update.

#### AsyncSandbox.reset\_network\_policy

```python
async def reset_network_policy(*, if_match: str) -> NetworkPolicyInfo
```

#### AsyncSandbox.get\_secrets

```python
async def get_secrets() -> SandboxSecretsInfo
```

Read this sandbox's attached secret names and their apply state (`GET /sandboxes/{id}/secrets`).

Returns names and revisions only, never values. `etag` is the `If-Match` value for
`replace_secrets`; `status` is `pending` until the sandbox has applied
`desired_revision`.

#### AsyncSandbox.replace\_secrets

```python
async def replace_secrets(*,
                          secrets: Sequence[Union[str, SandboxSecretAttachment]],
                          if_match: str) -> SandboxSecretsInfo
```

Replace the full set of project secrets attached to this sandbox (`PUT /sandboxes/{id}/secrets`).

`secrets` accepts project secret names or `SandboxSecretAttachment`
objects. An omitted, `None` or empty `env` preserves an existing attachment's alias.
Send `[]` to detach all secrets. `if_match` is the `etag` of the last read;
a stale one raises `PreconditionFailedError`. The change
applies asynchronously: poll `get_secrets` until `status` is `applied`. Running
processes keep their environment; processes started afterwards see the new names.

#### AsyncSandbox.capture\_image

```python
async def capture_image(*,
                        name: Optional[str] = None,
                        idle_expiry_seconds: Optional[int] = None) -> Image
```

Capture this sandbox's filesystem as a new `Image` (`POST /sandboxes/{id}/images`).

The result boots new sandboxes (`daytona.create(image.id)`); a Linux
sandbox keeps running. A macOS
sandbox must be persistent and stopped; the capture answers
`DISK_NOT_READY` while its disk is not ready yet (retry later).
While a sandbox is still starting (Linux, Windows) or stopping (macOS), this submission
retries `SANDBOX_TRANSITION_IN_PROGRESS` for up to 30 seconds;
other conflicts are raised immediately.
The credential needs `write:sandboxes` in addition to `write:images`;
without it the capture raises `ForbiddenError` (403).

`name` makes the image named and permanent (same name rules as
`images.build`; a name that already exists raises
`ImageNameTakenError`). `idle_expiry_seconds` is
the idle-retention window of an ANONYMOUS capture: it is deleted once
that long has passed without a sandbox being created from it (every
create restarts the clock). Same rule as `images.build`: omitted or
`-1` ⇒ the server maximum (7 days by default); above it ⇒ 400.
Promote the image to keep it. `idle_expiry_seconds` with `name` is
a 400. Returns once the API accepts the capture; wait for readiness
with `images.get(image.id, wait="ready")`.

#### AsyncSandbox.create\_snapshot

```python
async def create_snapshot(name: str, /) -> Snapshot
```

Capture this sandbox, memory and disk, as a new `Snapshot`
(`POST /sandboxes/{id}/snapshots`).

Linux sandboxes only, and only while running: a macOS sandbox raises
`NotSupportedForClassError` (409). For a persistent macOS
sandbox, pausing it keeps its memory instead, and `capture_image`
captures its disk once it is stopped; a macOS sandbox that is not
persistent has neither option. The API also
refuses with `ConflictError` (409) a sandbox that is not
running, one whose saved state is unavailable, one with an attached
volume, and a snapshot name that already exists.

While the sandbox is still starting, this submission
retries `SANDBOX_TRANSITION_IN_PROGRESS` for up to 30 seconds;
other conflicts are raised immediately.

The credential needs `write:sandboxes` in addition to
`write:snapshots`; without it the capture raises
`ForbiddenError` (403).

#### AsyncSandbox.build\_logs

```python
async def build_logs() -> str
```

Return retained build output as one-shot text, not a live follower.

The body includes a state line and the currently available build tail.
A sandbox with no image build (for example a registry image) raises
`NotFoundError`. Retained-tail truncation is indicated in the text.
Use `follow_build_logs` for live output and completeness metadata.

#### AsyncSandbox.follow\_build\_logs

```python
async def follow_build_logs(*,
                            on_logs: BuildLogsCallback,
                            on_event: Optional[BuildLogEventCallback] = None,
                            cursor: Optional[str] = None,
                            timeout: Optional[float] = None) -> BuildLogFollowResult
```

Observe this sandbox's build without changing its execution lifetime.

`on_logs` receives decoded output; optional `on_event` receives each
typed `BuildLogEvent`. Either callback may return an awaitable, which
is awaited before the next event. `timeout` (seconds) bounds this
observation only; cancelling the awaiting task closes the stream, not
the build. An HTTP error of the initial discovery request, including a
404 for a sandbox with no image build, raises its typed error
(`NotFoundError`, ...) unchanged; once the follower is running, a
failure raises `BuildLogInterruptedError` with the last cursor. It
does not fall back to another log source.

#### AsyncSandbox.create\_access\_token

```python
async def create_access_token(*,
                              operations: Optional[Sequence[str]] = None,
                              ports: Optional[Sequence[int]] = None,
                              ttl_seconds: Optional[int] = None) -> SandboxAccessToken
```

Mint a scoped, short-lived access token for THIS sandbox.

The token authorizes sandbox services (toolbox, SSH, desktop,
private previews) and the self-service sandbox routes, for exactly the
granted `operations` and `ports` — hand it to a collaborator, a CI
job, or a browser instead of a project API key.

`operations` is the sandbox-operation vocabulary (`toolbox`,
`toolbox:exec`, `toolbox:fs`, `toolbox:git`, `desktop`,
`ssh`, `sandbox:stop`, `sandbox:pause`, `sandbox:delete`);
omitted means the minter's full grantable set, and `[]` is a valid
ports-only grant. `toolbox:git` without
`toolbox:exec` covers the git operations except writing git config:
`git.set_config()` with such a token raises `ForbiddenError`
(403); `git.get_config()` still works. `ports` names the private-preview
ports the token may reach (omitted = all, `[]` = none); the sandbox
daemon's ports 2280, 2281 and 22220 are never preview ports and are
refused with `daytona.v2.errors.BadRequestError` before any
request. `ttl_seconds`
overrides the deployment's default lifetime, capped server-side; an
unknown operation or an over-cap TTL is a 400, never a silent
narrowing. The token cannot be refreshed and cannot mint further
credentials — mint a fresh one here instead.

#### AsyncSandbox.rotate\_signing\_key

```python
async def rotate_signing_key() -> None
```

Rotate the sandbox's signing key, invalidating existing pre-signed URLs.

Every pre-signed URL minted so far stops working within ~30 s; new URLs
from `presigned_download_url` / `presigned_upload_url` use the new
key. The key itself is never returned.

Like minting, this requires the API-provided toolbox URL or a
sandbox-scoped URL template, rather than an arbitrary custom endpoint.

## SandboxEventsConfig

```python
@dataclass(frozen=True, kw_only=True)
class SandboxEventsConfig()
```

Configuration for the sandbox-state events hub.

`enabled` — set to `False` (or `DAYTONA_SANDBOX_EVENTS=0`) to read
every wait with batched reads instead.  `reconcile_interval` is in seconds
(`0` / `None` disables the timer).  `idle_close` (seconds) closes
idle sockets; `None` keeps them open indefinitely.  Many processes that
share one API key (or one user's platform tokens) can set `idle_close`
to stay under the server's socket limit, which is per API key, or per
user across that user's platform tokens.

**Attributes**:

- `enabled` _bool = True_
- `reconcile_interval` _Optional\[float\] = 60.0_
- `idle_close` _Optional\[float\] = None_

## SandboxSecretAttachment

```python
class SandboxSecretAttachment(TypedDict)
```

Attach a project secret by name, optionally under an environment variable alias.

Omitting `env`, or passing `None` or `""`, sends no alias: create uses
`name`, and replacement keeps an already attached secret's current alias.
An alias other than `name` needs server support for aliases.

**Attributes**:

- `name` _str_
- `env` _NotRequired\[Optional\[str\]\]_

## SandboxSecretBinding

```python
@dataclass(frozen=True, kw_only=True)
class SandboxSecretBinding()
```

An attached secret and the environment variable it is injected under.

**Attributes**:

- `name` _str_
- `env` _str_

## SandboxSecretsInfo

```python
@dataclass(frozen=True, kw_only=True)
class SandboxSecretsInfo()
```

**Attributes**:

- `secrets` _tuple\[str, ...\]_
- `desired_revision` _int_
- `etag` _str_
- `applied_revision` _Optional\[int\] = None_
- `status` _Optional\[str\] = None_
- `error` _Optional\[str\] = None_
- `capture_status` _Optional\[str\] = None_
- `capture_unresolved_count` _Optional\[int\] = None_
- `bindings` _tuple\[SandboxSecretBinding, ...\] = ()_

## SandboxLifecycleJSON

```python
class SandboxLifecycleJSON(TypedDict, total=False)
```

The lifecycle policy inside `SandboxHandleJSON` (timestamps RFC 3339).

**Attributes**:

- `timeoutSeconds` _int_
- `onTimeout` _str_
- `timeoutAt` _str_
- `idleExpirySeconds` _int_
- `onIdleTimeout` _str_
- `idleTimeoutAt` _str_
- `lastActivityAt` _str_
- `lastActivitySource` _str_
- `wakeOnRequest` _bool_

## SandboxHandleJSON

```python
class SandboxHandleJSON(TypedDict, total=False)
```

A sandbox handle's metadata as plain JSON: `Sandbox.to_json()`.

The same camelCase shape as the TypeScript SDK's `SandboxHandleJSON`, so a
snapshot stored by one SDK reads the same in the other. A key is present only
when the handle knows its value. It carries no URL and no credential, and it
is a snapshot, not a way back: reconnect with `client.get(json["sandboxId"])`.
Timestamps are RFC 3339 strings.

**Attributes**:

- `sandboxId` _Required\[str\]_
- `name` _str_
- `state` _SandboxState_
- `rawState` _str_
- `image` _ArtifactRefJSON_
- `snapshot` _ArtifactRefJSON_
- `region` _str_
- `labels` _Dict\[str, str\]_
- `cpu` _float_
- `cpuMax` _float_
- `memory` _float_
- `memoryMax` _float_
- `disk` _float_
- `diskMax` _float_
- `memoryMib` _int_
- `memoryMaxMib` _int_
- `diskMib` _int_
- `diskMaxMib` _int_
- `sandboxClass` _Literal\['linux', 'macos', 'gpu', 'unknown'\]_
- `rawSandboxClass` _str_
- `persistent` _bool_
- `kvm` _bool_
- `desktop` _DesktopSettingsJSON_
- `spot` _bool_
- `spotEvictedAt` _str_
- `gpuCount` _int_
- `gpuType` _str_
- `lifecyclePolicy` _SandboxLifecycleJSON_
- `forkedFrom` _str_
- `reservationId` _str_
- `user` _str_
- `error` _str_
- `imageBuildId` _str_
- `createdAt` _str_
- `updatedAt` _str_
- `startedAt` _str_
- `stoppedAt` _str_

## SandboxLimits

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class SandboxLimits()
```

**Attributes**:

- `concurrent` _UsageLimit_
- `total` _UsageLimit_
- `queued` _Optional\[UsageLimit\] = None_

## SandboxResourceLimits

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class SandboxResourceLimits()
```

Per-sandbox maximums for Linux sandboxes: `max_cores` in cores and `max_memory_mib` in MiB.

**Attributes**:

- `max_cores` _float_
- `max_memory_mib` _int_

## SandboxLifecycle

```python
@dataclass(frozen=True, kw_only=True)
class SandboxLifecycle()
```

Lifecycle policy as the API reports it.

`timeout_seconds` is the timeout duration; `timeout_at` is the current absolute deadline it
derives. On a handle a `create*()` method returned, these are the values
as the create set them. The server restarts that countdown and the idle
clock when the sandbox first starts, which can happen after the create
returned even when the handle's `state` already reads `started`; then
`timeout_at`, `idle_timeout_at` and `last_activity_at` move, and
`refresh_data()` reads the new values. `idle_timeout_at` is when `on_idle_timeout` becomes eligible
to fire — `last_activity_at + idle_expiry_seconds` — and any activity
(traffic, SSH, a non-PTY process or code execution started through the
process API that is still running — `exec`, `process.start`,
`run_code` and interpreter executions included — or
`AsyncSandbox.reset_idle_timer`) pushes it; `None`
when the idle pair is not armed or the sandbox has never been active.
`timeout_at`, `idle_timeout_at`, `last_activity_at` and
`last_activity_source` are server-derived and read-only. An action the
SDK does not know yet (a newer server) is passed through as its wire
string. `wake_on_request` reports whether incoming authenticated toolbox, SSH and private-preview
requests start or resume the sandbox; set it with
`update_lifecycle_policy(wake_on_request=...)`.

**Attributes**:

- `wake_on_request` _bool_
- `timeout_seconds` _Optional\[int\] = None_
- `on_timeout` _Optional\[str\] = None_
- `timeout_at` _Optional\[datetime\] = None_
- `idle_expiry_seconds` _Optional\[int\] = None_
- `on_idle_timeout` _Optional\[str\] = None_
- `idle_timeout_at` _Optional\[datetime\] = None_
- `last_activity_at` _Optional\[datetime\] = None_
- `last_activity_source` _Optional\[str\] = None_

## SystemMetrics

```python
@dataclass(frozen=True, kw_only=True)
class SystemMetrics()
```

One snapshot of the sandbox's resource usage (`sandbox.metrics()`).

**Attributes**:

- `timestamp` _datetime_
- `cpu_count` _int_
- `cpu_utilization` _float_ - Fraction of total CPU capacity in use, between 0 and 1.
- `memory_usage_bytes` _int_
- `memory_total_bytes` _int_
- `disk_usage_bytes` _int_
- `disk_total_bytes` _int_

## PreviewEndpoint

```python
@dataclass(frozen=True, kw_only=True)
class PreviewEndpoint()
```

A sandbox HTTP preview endpoint.

When `public` is `True`, `url` opens without any credential (see
`daytona.v2.ports.AsyncPortsService.expose`); otherwise it needs a
preview token.

**Attributes**:

- `port` _int_
- `public` _bool_
- `url` _str_
- `created_at` _Optional\[datetime\] = None_

## PreviewLink

```python
@dataclass(frozen=True, kw_only=True)
class PreviewLink()
```

Preview URL plus an access token for one sandbox port.

Send `token` in the `X-Daytona-Preview-Token` header to reach a private
endpoint; without a credential it answers 401. Public endpoints set
`token` to `""` and need no credential.
`expires_at` is set when the token's expiry is known, else `None`.

Example — curl a private endpoint::

    link = await sandbox.ports.preview_link(8080)
    # curl -H "X-Daytona-Preview-Token: \<link.token>" \<link.url>

For a private URL that carries its own token (no headers, time-limited),
use `daytona.v2.ports.AsyncPortsService.signed_preview_link`. For a
URL that opens without any credential, expose the port with
`public=True` (`daytona.v2.ports.AsyncPortsService.expose`).

**Attributes**:

- `url` _str = field(repr=False)_
- `token` _str = field(repr=False)_
- `expires_at` _Optional\[datetime\] = None_

## SignedPreviewLink

```python
@dataclass(frozen=True, kw_only=True)
class SignedPreviewLink()
```

Private, time-limited URL for one sandbox port that carries its own token.

The token is embedded in the hostname, so no request headers are needed,
but the URL is not credential-free: anyone who holds it can open the port
until it expires. For a URL that needs no credential, expose the port with
`public=True` (`daytona.v2.ports.AsyncPortsService.expose`). The
link expires at `expires_at`, which the contract requires
(a response without it is a `BadRequestError`). Expire it early with
`daytona.v2.ports.AsyncPortsService.expire_signed_preview_links`,
which expires every signed preview link of the sandbox.

**Attributes**:

- `url` _str = field(repr=False)_
- `token` _str = field(repr=False)_
- `expires_at` _datetime_

## SandboxAccessToken

```python
@dataclass(frozen=True, kw_only=True)
class SandboxAccessToken()
```

A short-lived per-sandbox access token (`POST …/access-token`).

`access_token` is a bearer for sandbox services (toolbox, SSH,
desktop, private previews) and for the self-service sandbox routes named
by `operations` (`sandbox:stop` / `sandbox:pause` /
`sandbox:delete`). It expires at `expires_at` and cannot
be refreshed — mint a fresh one with
`daytona.v2.sandbox.AsyncSandbox.create_access_token` instead. `ports`
is the granted private-preview port set; `None` means every port.

**Attributes**:

- `access_token` _str = field(repr=False)_
- `token_type` _str_
- `expires_at` _datetime_
- `operations` _tuple\[str, ...\]_
- `ports` _Optional\[tuple\[int, ...\]\] = None_

## SandboxSearchFilters

```python
@dataclass(frozen=True, kw_only=True)
class SandboxSearchFilters()
```

The `GET /sandboxes/search` filters (`Daytona.search()`).

`states`, `sandbox_class` and `region` take a single value or a list
(any-of); `states` are the SDK's sandbox states (`started`,
`stopped`, ...), sent as the API's status names. `labels` is a
containment match; timestamp starts are inclusive and ends are exclusive.

**Attributes**:

- `q` _Optional\[str\] = None_
- `states` _Optional\[Union\[SearchSandboxState, Sequence\[SearchSandboxState\]\]\] = None_
- `sandbox_class` _Optional\[Union\[SandboxClass, Sequence\[SandboxClass\]\]\] = None_
- `region` _Optional\[Union\[str, Sequence\[str\]\]\] = None_
- `image_ref` _Optional\[str\] = None_
- `image_ref_prefix` _Optional\[str\] = None_
- `labels` _Optional\[Mapping\[str, str\]\] = None_
- `persistent` _Optional\[bool\] = None_
- `spot` _Optional\[bool\] = None_
- `forked_from` _Optional\[str\] = None_
- `min_cores` _Optional\[float\] = None_
- `max_cores` _Optional\[float\] = None_
- `min_memory_mib` _Optional\[int\] = None_
- `max_memory_mib` _Optional\[int\] = None_
- `min_disk_mib` _Optional\[int\] = None_
- `max_disk_mib` _Optional\[int\] = None_
- `created_start_at` _Optional\[SearchTimestamp\] = None_
- `created_end_at` _Optional\[SearchTimestamp\] = None_
- `updated_start_at` _Optional\[SearchTimestamp\] = None_
- `updated_end_at` _Optional\[SearchTimestamp\] = None_
- `last_activity_start_at` _Optional\[SearchTimestamp\] = None_
- `last_activity_end_at` _Optional\[SearchTimestamp\] = None_
- `sort` _Optional\[SearchSort\] = None_
- `order` _Optional\[SearchOrder\] = None_

## UsageLimit

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class UsageLimit()
```

A limit and the usage counted against it; `limit` `None` means no limit, except on a count whose limit is not returned.

**Attributes**:

- `limit` _Optional\[int\]_
- `usage` _int_

## SandboxLastError

```python
SandboxLastError = Literal['QUEUE_TIMEOUT', 'unknown']
```

## SandboxState

```python
SandboxState = Literal['queued', 'creating', 'starting', 'started', 'pausing', 'paused', 'stopping', 'stopped', 'destroying', 'destroyed', 'error', 'unknown']
```

## SandboxWaitState

```python
SandboxWaitState = Literal['queued', 'starting', 'started', 'pausing', 'paused', 'stopping', 'stopped', 'destroying', 'destroyed']
```

## SandboxClass

```python
SandboxClass = Literal['linux', 'macos', 'gpu']
```

## MacBootMode

```python
MacBootMode = str
```
