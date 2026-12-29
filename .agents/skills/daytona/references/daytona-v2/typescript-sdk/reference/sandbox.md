# Sandbox (TypeScript SDK reference)

## Contents

- [Sandbox](#sandbox)
- [SandboxMcpService](#sandboxmcpservice)
- [UpdateEnvOptions](#updateenvoptions)
- [SandboxEventsConfig](#sandboxeventsconfig)
- [SandboxLastError](#sandboxlasterror)
- [SandboxState](#sandboxstate)
- [SandboxWaitState](#sandboxwaitstate)
- [SandboxClass](#sandboxclass)
- [SandboxLifecycle](#sandboxlifecycle)
- [SandboxLifecycleJSON](#sandboxlifecyclejson)
- [SandboxHandleJSON](#sandboxhandlejson)
- [WaitOptions](#waitoptions)
- [SandboxSearchFilters](#sandboxsearchfilters)
- [SandboxSecretAttachment](#sandboxsecretattachment)
- [SandboxSecretBinding](#sandboxsecretbinding)
- [SandboxSecretsInfo](#sandboxsecretsinfo)
- [PreviewEndpoint](#previewendpoint)
- [PreviewLink](#previewlink)
- [SignedPreviewLink](#signedpreviewlink)
- [CreateAccessTokenOptions](#createaccesstokenoptions)
- [SandboxAccessToken](#sandboxaccesstoken)
- [SystemMetrics](#systemmetrics)
- [IfMatchOptions](#ifmatchoptions)
- [ForkOptions](#forkoptions)
- [MacBootMode](#macbootmode)
- [GpuType](#gputype)

## Sandbox

### Constructors

#### Constructor

```ts
new Sandbox(token: Internal, init: never): Sandbox;
```

Built by the SDK: get a sandbox from `daytona.v2.create*()`, `get()` or `list()`.

**Parameters**:

- `token` _Internal_
- `init` _never_

**Returns**:

- `Sandbox`

### Methods

#### \[Symbol.asyncDispose\]()

```ts
[Symbol.asyncDispose](): Promise<void>;
```

Dispose by deleting the sandbox when constructed with `autoDelete`.

**Returns**:

- `Promise<void>`

#### accessToken

```ts
get accessToken(): string | undefined;
```

The sandbox-scoped bearer currently used: from create, a caller override, or minting.
Undefined until known; never serialized.

**Returns**:

- `string | undefined`

#### accessTokenExpiresAt

```ts
get accessTokenExpiresAt(): string | undefined;
```

Expiry of `accessToken` (RFC 3339), when known. Undefined for the
opaque `dtnv_` create token (no known expiry) and for
handles without a token.

**Returns**:

- `string | undefined`

#### buildLogs()

```ts
buildLogs(): Promise<string>;
```

Return retained build output as one-shot text, not a live follower.
The body includes the current build state and available output.
A sandbox with no image build (for example a registry image) throws
`NotFoundError`. Output can be incomplete while the build is in progress;
truncation is indicated in the text.
Use followBuildLogs for live output and completeness metadata.

**Returns**:

- `Promise<string>`

#### caCertificateFingerprints

```ts
get caCertificateFingerprints(): readonly string[];
```

macOS only: the lowercase hex SHA-256 fingerprints of the CA certificates
the sandbox was created with (`createMacos({ caCertificates })`), in
request order without duplicates, as of the handle's last read; empty when
it has none or no read has reported them. Not part of `toJSON()` (as the
SSH gateway is not): `get()` reads them again.

**Returns**:

- `readonly string[]`

#### captureImage()

```ts
captureImage(options: CaptureImageOptions = {}): Promise<Image>;
```

Snapshot this sandbox's filesystem as a new `Image`
(`POST /sandboxes/{id}/images`). The result boots new sandboxes
(`daytona.create(image.id)`); a Linux sandbox keeps running. A macOS sandbox must be persistent and
stopped; the capture answers `DISK_NOT_READY` while its disk is not ready
yet (retry later). The credential needs `write:sandboxes` in addition to
`write:images`; without it the capture throws `ForbiddenError` (403).
While the sandbox is still starting (Linux, Windows) or stopping (macOS),
submission retries `SANDBOX_TRANSITION_IN_PROGRESS` (409) for up to
30 seconds; other conflicts are raised immediately.

**Parameters**:

- `options` _CaptureImageOptions = \{\}_

**Returns**:

- `Promise<Image>`

#### computerUse

```ts
get computerUse(): ComputerUseService;
```

**Returns**:

- `ComputerUseService`

#### cpu

```ts
get cpu(): number | undefined;
```

Reserved CPU (the guarantee), in cores (1 core = 2 vCPUs; a macOS core is one Mac CPU).

**Returns**:

- `number | undefined`

#### cpuMax

```ts
get cpuMax(): number | undefined;
```

CPU limit (the boot shape), in cores; undefined when the API did not report it.

**Returns**:

- `number | undefined`

#### createAccessToken()

```ts
createAccessToken(options: CreateAccessTokenOptions = {}): Promise<SandboxAccessToken>;
```

Mint a scoped, short-lived access token for THIS sandbox.

The token authorizes sandbox services (toolbox, SSH, desktop,
private previews) and the self-service API routes, for exactly the
granted operations and ports — hand it to a collaborator, a CI job, or a
browser instead of a project API key. It expires at `expiresAt`, cannot be
refreshed, and can never mint further credentials; mint a fresh one here
instead. An unknown operation or an over-cap `ttlSeconds` is a 400, never a
silent narrowing.

**Parameters**:

- `options` _CreateAccessTokenOptions = \{\}_

**Returns**:

- `Promise<SandboxAccessToken>`

#### createdAt

```ts
get createdAt(): string | undefined;
```

When the sandbox was created (RFC 3339, the server's string verbatim);
undefined until a read reports it (a `create*()` or `fork()` handle whose
wait read nothing).

**Returns**:

- `string | undefined`

#### createSnapshot()

```ts
createSnapshot(name: string): Promise<Snapshot>;
```

Capture this sandbox, memory and disk, as a new `Snapshot`
(`POST /sandboxes/{id}/snapshots`). Linux sandboxes only, and only while
running: a macOS sandbox throws `NotSupportedForClassError` (409). For a
persistent macOS sandbox, pausing it keeps its memory instead, and
`captureImage()` captures its disk once it is stopped; a macOS sandbox
that is not persistent has neither option.
The API also refuses with `ConflictError` (409) a sandbox that is not
running, one whose saved state is unavailable, one with an attached
volume, and a snapshot name that already exists.
The credential needs `write:sandboxes`
in addition to `write:snapshots`; without it the capture throws
`ForbiddenError` (403).
While the sandbox is still starting, submission retries
`SANDBOX_TRANSITION_IN_PROGRESS` (409) for up to 30 seconds;
other conflicts are raised immediately.

**Parameters**:

- `name` _string_

**Returns**:

- `Promise<Snapshot>`

#### delete()

```ts
delete(options: LifecycleWaitOptions = {}): Promise<void>;
```

Delete the sandbox and wait until destroyed (or no longer found). Delete
also cancels a create that is still queued or booting, and deletes the
sandbox and its data even while a start or resume is pending (use
`stop()` to cancel only the pending start). An
`error` state throws `SandboxTerminalStateError`; one the events hub
reports is confirmed with one read first while the wait has budget left,
and a confirming read, plain or batched, that refutes it leaves the wait
going, the report read again on the back-off the README describes while
the stream repeats it; with the budget spent, or when that read fails,
the reported state is thrown; an `error` that a batched read made while
no stream can decide shows ends the wait at once. Refused credentials
(`AuthenticationError`, `ForbiddenError`; the events stream's own
refusals as `wait()` describes), a closed client (`ClientClosedError`), a
response that breaks the API contract (`BadRequestError`) and an
unexpected error that is not a `DaytonaError` end the wait with their own
error instead. "No longer found" is a plain read of the sandbox answering
404, a complete batched read whose successful answer omits it, or the events stream's not-found, which ends the wait only when
the stream knew the sandbox (`was_known=true`) or this client has already
seen a snapshot or event of it (a not-found for an id the stream has not
seen yet leaves the wait to the batched reads, and one from a stream
chosen from an earlier API response, a learned endpoint, is no answer:
the sandbox is subscribed again on its region's stream first). A batched read request that fails is
never a missing sandbox and never completes the delete: a transient
failure is retried within the budget, and any other ends the wait with
its error (the request's own 404 as `NotSupportedError`, 501).
Deleting the sandbox's image or snapshot right afterwards may still be
refused with 409 for a while: `images.delete()` and `snapshots.delete()`
retry it when the API answers `SANDBOX_TRANSITION_IN_PROGRESS`, and throw a
plain `CONFLICT` at once.

**Parameters**:

- `options` _LifecycleWaitOptions = \{\}_

**Returns**:

- `Promise<void>`

#### desktop

```ts
get desktop(): SandboxHandleJSON['desktop'];
```

The desktop settings the sandbox was created with, or for a forked or
snapshot-restored sandbox the ones captured from its source
(`DesktopSettings`).
Not live state: `computerUse.display.info()` reports the live display size.
Read from every response that carries it: `get()`, `refreshData()` and
`list()` / `search()` items. Undefined for a sandbox without a desktop, and
on a `create*()` or `fork()` handle until a read (`refreshData()`), since
those responses have no such field. A wait's batched read, whose items
omit it, keeps the value the handle has. A `list()` / `search()` item
also keeps its own value when the detail read for its toolbox omits the
field, while `refreshData()` takes the detail as it is: one that omits
the field clears the value.

**Returns**:

- `SandboxHandleJSON['desktop']`

#### ~~disk~~

```ts
get disk(): number | undefined;
```

**Returns**:

- `number | undefined`

#### ~~diskMax~~

```ts
get diskMax(): number | undefined;
```

**Returns**:

- `number | undefined`

#### diskMaxMib

```ts
get diskMaxMib(): number | undefined;
```

Scratch disk limit in MiB; undefined when not reported.

**Returns**:

- `number | undefined`

#### diskMib

```ts
get diskMib(): number | undefined;
```

Scratch disk in MiB; undefined until reported by the API.

**Returns**:

- `number | undefined`

#### docker

```ts
get docker(): DockerService;
```

Docker Engine status inside the sandbox; see `DockerService`.

**Returns**:

- `DockerService`

#### entrypointLogs()

```ts
entrypointLogs(): Promise<string>;
```

Return the sandbox entrypoint log as plain text.

**Returns**:

- `Promise<string>`

#### error

```ts
get error(): string | undefined;
```

**Returns**:

- `string | undefined`

#### exec()

```ts
exec(command: ProcessCommand, options: RunOptions = {}): Promise<ProcessResult>;
```

Run a command, wait for its shell to exit, and collect its output.

A convenience alias for `ProcessService.run` — identical behaviour,
same parameters, same return value.

**Shell selection.** Passing a string runs the command through the sandbox
shell: `bash` when the image has it, else `sh`. Pass `shell` to pin another
interpreter, and quote globs and brackets (`pip install -e '.[test]'`)
so the command means the same under any shell. Pass `{ argv: [...] }` to
bypass the shell entirely, which is the safe form for untrusted arguments.
Use `process.createSession()` when commands need shared shell state.

**Background processes.** The call returns when the shell exits. If the
command launches a background child that holds its output descriptors open
(e.g. `python3 -m http.server 8000 &`), execution waits at most ~2
seconds for output to drain and then returns; output the child writes later
is not part of the result. For a long-running server use
`ProcessService.start`, which returns a `ProcessHandle`
immediately (logs, wait, kill). Alternatively redirect:
`nohup cmd > server.log 2>&1 &`.

**Parameters**:

- `command` _ProcessCommand_ - Shell command string, or `{ argv }` for shell-free execution.
- `options` _RunOptions = \{\}_

**Returns**:

- `Promise<ProcessResult>`

#### followBuildLogs()

```ts
followBuildLogs(options: BuildLogFollowOptions): Promise<BuildLogFollowResult>;
```

Observe this sandbox's build without changing its execution lifetime.
An HTTP error of the initial discovery request, including a 404 for a
sandbox with no image build, throws its typed error (`NotFoundError`, ...)
unchanged; once the follower is running, a failure throws
BuildLogInterruptedError with the last cursor. It does not fall back to
another log source.

**Parameters**:

- `options` _BuildLogFollowOptions_

**Returns**:

- `Promise<BuildLogFollowResult>`

#### fork()

```ts
fork(options: ForkOptions = {}): Promise<Sandbox>;
```

Fork this sandbox and return the fork handle. Only a persistent sandbox
(`persistent: true` on create) without attached volumes can be forked;
otherwise the API throws `ConflictError` (409).

By default the fork continues from the source's memory (running processes
included). `memory: false` copies only the disk, after which the fork boots
fresh. A stopped sandbox is always forked
disk-only. Only a fork of a RUNNING sandbox is started automatically; a
fork of a paused source rests `paused` (memory fork, call `resume()`) or
`stopped` (`memory: false`), and a fork of a stopped source rests
`stopped` — call `start()` on those.

A macOS fork copies the disk only: omit `memory` or pass `memory: false`
(`memory: true` is refused with `NOT_SUPPORTED_FOR_CLASS`). A fork of a
running macOS sandbox boots with a fresh machine identity; a fork of a
paused or stopped one rests `stopped`. A macOS fork answers
`DISK_NOT_READY` while the source's disk is not ready yet; retry later.

`waitSeconds` defaults to 60; 0 returns at acceptance without any GET,
and a value above about 24.8 days waits without a deadline. A running
source's fork waits for `started`, past a macOS fork's temporary `stopped`
state while the source releases its disk. A paused or stopped macOS
source's fork waits for `stopped`; Linux uses the resting states above.
A fork that waits reads its source just before the request; a source read
while it moves (`queued`, `creating` or `starting` toward `started`,
`pausing` toward `paused`, `stopping` toward `stopped`) counts as the
state it moves to, since the API forks it from there, and a source read as
`unknown`, `error`, `destroying` or `destroyed` waits for the first of
`started`, `paused` and `stopped`.
Like `create()`, the wait returns the handle when its budget expires or
the fork fails: even the default 60 seconds may return a not-yet-started
handle. Check the returned handle's `state`.

While the source is still starting, stopping or pausing, submission retries
`SANDBOX_TRANSITION_IN_PROGRESS` (409) for up to 30 seconds. Other conflicts
are raised immediately; the readiness budget starts after acceptance.

**Parameters**:

- `options` _ForkOptions = \{\}_

**Returns**:

- `Promise<Sandbox>`

#### forkedFrom

```ts
get forkedFrom(): string | undefined;
```

**Returns**:

- `string | undefined`

#### fs

```ts
get fs(): FileSystemService;
```

**Returns**:

- `FileSystemService`

#### getNetworkPolicy()

```ts
getNetworkPolicy(): Promise<NetworkPolicyInfo>;
```

**Returns**:

- `Promise<NetworkPolicyInfo>`

#### getSecrets()

```ts
getSecrets(): Promise<SandboxSecretsInfo>;
```

Read this sandbox's attached secret names and their apply state (`GET /sandboxes/{id}/secrets`).
Returns names and revisions only, never values. `etag` is the `ifMatch` value for
`replaceSecrets`; `status` is `pending` until the sandbox has applied `desiredRevision`.

**Returns**:

- `Promise<SandboxSecretsInfo>`

#### git

```ts
get git(): GitService;
```

**Returns**:

- `GitService`

#### gpuCount

```ts
get gpuCount(): number | undefined;
```

The number of GPUs the API reports for the sandbox. `undefined` when no
read has reported it (a create response does not carry it); `0` is a
reported count, as a Linux or macOS sandbox may report it.

**Returns**:

- `number | undefined`

#### gpuType

```ts
get gpuType(): GpuType | (string & {}) | undefined;
```

The GPU type the API reports for the sandbox, such as `'h100'`, or
`'gb10'` for a DGX Spark (a `GpuType`; a type this SDK does not list
is kept as reported). `undefined` when no read has reported it (a create
response does not carry it), for a sandbox without GPUs, and while the
platform does not know a GPU sandbox's type yet (before it is placed on a
machine).

**Parameters**:

- `): GpuType | (string & {}`

**Returns**:

- `GpuType | (string & {}) | undefined`

#### id

```ts
get id(): string;
```

The sandbox id, fixed for the handle's lifetime (read-only at run time too).

**Returns**:

- `string`

#### image

```ts
get image(): ImageRef | undefined;
```

The image the sandbox booted; undefined for a snapshot restore or before it is known.

**Returns**:

- `ImageRef | undefined`

#### imageBuildId

```ts
get imageBuildId(): string | undefined;
```

**Returns**:

- `string | undefined`

#### interpreter

```ts
get interpreter(): InterpreterService;
```

**Returns**:

- `InterpreterService`

#### kvm

```ts
get kvm(): boolean | undefined;
```

Whether the sandbox was created with nested virtualization, so it has
`/dev/kvm` (`create({ kvm: true })`); undefined until known. A `create()` /
`createFromBuild()` handle holds the requested value (undefined when the
create left it to the server default) until a read reports it; `get()`,
`refreshData()` and `list()` / `search()` items report it. A read that
omits it keeps the value the handle already knows.

**Returns**:

- `boolean | undefined`

#### labels

```ts
get labels(): Readonly<Record<string, string>> | undefined;
```

The sandbox labels; undefined until the API has reported them (a
`create*()` handle whose wait read nothing, or a `fork()` handle whose
detail read failed or was skipped, holds only what the create or fork
response carries: call `refreshData()` to load them). Replace them with
`setLabels()`.

**Returns**:

- `Readonly<Record<string, string>> | undefined`

#### lastError

```ts
get lastError(): SandboxLastError | undefined;
```

Why the last accepted start, resume or restart ended without running the
sandbox: `'QUEUE_TIMEOUT'` when no runner took it before its queue
deadline (`'unknown'` for a value this SDK does not know; the wire value
is on `rawLastError`). Undefined when there is none; a new start clears it.

**Returns**:

- `SandboxLastError | undefined`

#### lifecyclePolicy

```ts
get lifecyclePolicy(): SandboxLifecycle | undefined;
```

**Returns**:

- `SandboxLifecycle | undefined`

#### macBootMode

```ts
get macBootMode(): MacBootMode | undefined;
```

macOS only: how the sandbox resumed, as reported by the API. Undefined
for any other class and for a sandbox not resumed since it last booted.

**Returns**:

- `MacBootMode | undefined`

#### mcp

```ts
get mcp(): SandboxMcpService;
```

Connection details for handing this sandbox to an agent's MCP client.

**Returns**:

- `SandboxMcpService`

#### ~~memory~~

```ts
get memory(): number | undefined;
```

**Returns**:

- `number | undefined`

#### ~~memoryMax~~

```ts
get memoryMax(): number | undefined;
```

**Returns**:

- `number | undefined`

#### memoryMaxMib

```ts
get memoryMaxMib(): number | undefined;
```

Memory limit in MiB; undefined when not reported.

**Returns**:

- `number | undefined`

#### memoryMib

```ts
get memoryMib(): number | undefined;
```

Memory in MiB; undefined until reported by the API.

**Returns**:

- `number | undefined`

#### metrics()

```ts
metrics(): Promise<SystemMetrics>;
```

A snapshot of the sandbox's CPU, memory and disk usage.

**Returns**:

- `Promise<SystemMetrics>`

#### name

```ts
get name(): string | undefined;
```

**Returns**:

- `string | undefined`

#### pause()

```ts
pause(options: LifecycleWaitOptions = {}): Promise<void>;
```

Pause the sandbox with its memory and wait until it is paused.
A return to started means the pause failed; this then throws
`SandboxTerminalStateError` once that state is confirmed (see the README's
"How waits work"; without the events stream, up to one 30-second held read
later). A paused macOS sandbox keeps
its memory on its Mac. With auto-renew on, it keeps its reservation
renewing; otherwise the sandbox is stopped, with its disk, before the
reservation ends. Only a persistent sandbox can pause (`persistent: true`
on create); on one that is not, the API throws `ConflictError` (409).

**Parameters**:

- `options` _LifecycleWaitOptions = \{\}_

**Returns**:

- `Promise<void>`

#### persistent

```ts
get persistent(): boolean | undefined;
```

Whether the sandbox keeps writable state across stop/start and memory
across pause/resume; undefined until known.

**Returns**:

- `boolean | undefined`

#### ports

```ts
get ports(): PortsService;
```

Listening ports and preview URLs; see `PortsService`.

A URL that opens without any credential: `ports.expose(port, { public: true })`.
`ports.previewLink(port)` gives a private URL plus a token to send in the
`X-Daytona-Preview-Token` header. `ports.signedPreviewLink(port)` gives a
private, time-limited URL that carries a token.

**Returns**:

- `PortsService`

#### process

```ts
get process(): ProcessService;
```

**Returns**:

- `ProcessService`

#### pty

```ts
get pty(): PtyService;
```

**Returns**:

- `PtyService`

#### rawLastError

```ts
get rawLastError(): string | undefined;
```

The `last_error` the API reported, verbatim; see `lastError`.

**Returns**:

- `string | undefined`

#### rawSandboxClass

```ts
get rawSandboxClass(): string | undefined;
```

**Returns**:

- `string | undefined`

#### rawState

```ts
get rawState(): string | undefined;
```

**Returns**:

- `string | undefined`

#### refreshData()

```ts
refreshData(): Promise<void>;
```

Refresh sandbox metadata from the API.

**Returns**:

- `Promise<void>`

#### region

```ts
get region(): string | undefined;
```

**Returns**:

- `string | undefined`

#### replaceSecrets()

```ts
replaceSecrets(
   secrets: readonly (string | SandboxSecretAttachment)[],
   options: IfMatchOptions): Promise<SandboxSecretsInfo>;
```

Replace the full set of project secrets attached to this sandbox (`PUT /sandboxes/{id}/secrets`).
`secrets` accepts project secret names or attachments with environment aliases. An omitted, `null`
or empty `env` preserves an existing alias. `ifMatch` is the
`etag` of the last read; a stale one throws `PreconditionFailedError`. The change applies
asynchronously: poll `getSecrets` until `status` is `applied`. Running processes keep their
environment; processes started afterwards see the new names.

**Parameters**:

- `secrets` _readonly (string \| SandboxSecretAttachment)\[\]_
- `options` _IfMatchOptions_

**Returns**:

- `Promise<SandboxSecretsInfo>`

#### reservationId

```ts
get reservationId(): string | undefined;
```

macOS only: the ID of the reservation selected for this sandbox.
Unset before a reservation is selected, and on search results
(`search()`), which omit it; `refreshData()` reads it.

**Returns**:

- `string | undefined`

#### resetIdleTimer()

```ts
resetIdleTimer(): Promise<SandboxLifecycle>;
```

Reset this sandbox's idle timer: an explicit keepalive for work the
platform cannot see.

Bumps the sandbox's activity clock (`lastActivityAt`, attributed
server-side to the `api` source), which restarts the idle countdown —
`idleTimeoutAt` re-anchors to now + `idleExpirySeconds`. The wall-clock
`timeoutAt` is NOT affected. Succeeds whether or not an idle timeout is
armed (an unarmed sandbox echoes `idleTimeoutAt: undefined`), and in any
state but deleting or deleted — a never-started sandbox already carries
its creation-time activity stamp, which the reset advances. A sandbox
that is deleted or being deleted throws `ConflictError` (`CONFLICT`).

The echo is the full post-reset lifecycle, the same shape
`updateLifecyclePolicy()` returns. Advance-only: a newer concurrent activity bump
keeps the clock, and what comes back is the state that won.

**Returns**:

- `Promise<SandboxLifecycle>`

#### resetNetworkPolicy()

```ts
resetNetworkPolicy(options: IfMatchOptions): Promise<NetworkPolicyInfo>;
```

**Parameters**:

- `options` _IfMatchOptions_

**Returns**:

- `Promise<NetworkPolicyInfo>`

#### restart()

```ts
restart(options: WakeOptions = {}): Promise<void>;
```

Restart a running sandbox and wait until it is up again.

A persistent Linux or Windows sandbox stops, keeping its disk, then starts
again, and the wait ends when it is `started` again. A GPU sandbox that
runs in a virtual machine reboots in place instead, keeping its GPUs,
address and disk: it stays `started` throughout, and the wait ends once
its toolbox answers again (the sandbox's own setup, such as its user and
environment, may still be finishing for a moment). Either way running
processes and memory are not kept. `timeoutSeconds` is the wait budget,
counted from the restart's acceptance (default 60; `0`, or a value above
about 24.8 days, = no deadline); there is no option to return without
waiting.

The start after the stop waits for capacity on the platform as
`start` describes: `queueTimeoutSeconds` bounds that wait (server
default one day), a start no runner took in time throws
`QueueTimeoutError` (`operation: 'restart'`) with the sandbox `stopped`
and its disk kept, `stop()` cancels the pending start, and a
`timeoutSeconds` that runs out first throws `RequestTimeoutError` while the
restart goes on server-side. When the server versions its answer, every
step below ignores the observations from before the restart (so the
`started` before it never ends a step, and one the first step sees is the
restarted sandbox), a sandbox at rest with the start still pending keeps
a step waiting, and one at rest with the start over ends the wait
(`QueueTimeoutError` for a queue timeout, else
`SandboxTerminalStateError`).

The API's answer says which restart it is: `running` for a reboot in
place, `stopping` (or any other status) for a stop and a start. For a
reboot in place the wait asks the sandbox's toolbox for its version, at
most every half second; an answer that fails transiently (no response, a
client timeout, HTTP 429 other than `LIMIT_EXCEEDED`, a 5xx other than
501: the rebooting guest) is asked again with back-off within the budget,
and the timeout (`RequestTimeoutError`) then carries the last failure as
its `cause`. A toolbox that answers that the sandbox is not running
(`SandboxNotRunningError`) or that it failed to start
(`SandboxStartFailedError`, the answer after a reboot that failed) ends
the wait with one read of the sandbox: a state other than `started`
(`error` after a failed reboot) throws `SandboxTerminalStateError` with
the sandbox's reason, else the toolbox's error is thrown. A read older
than the restart's answer (below its `version`) or than one the handle
already took (below the highest version it has seen) decides nothing and
is not taken: the toolbox is asked again within the budget, and the timeout
then carries the toolbox's answer as its `cause`. Any other failure is thrown at once. A handle with no toolbox URL
(one built from an id) reads the sandbox once first.

For a stop and a start, the wait counts `started` only after it has seen
the sandbox leave it (`stopping`, `stopped` or a start state), so the
`started` before the
restart never ends it. Each step waits as the README's "How waits work"
describes: a terminal report is confirmed by one read only while budget
remains, and with the budget spent, or when that read fails, the reported
state is thrown; a target state the events stream already held when a step
began (possibly from before the restart) counts only once a fresh snapshot
shows it. A confirming read can also refute the report (it shows a state
the step goes on through): the step keeps waiting, and a report the stream
keeps repeating is read again on the back-off the README describes.
Refused credentials (`AuthenticationError`, `ForbiddenError`; the events
stream's own refusals as `wait()` describes), a closed client
(`ClientClosedError`), a missing sandbox (`NotFoundError`, as `wait()`
describes), a response that breaks the API contract (`BadRequestError`)
and an unexpected error that is not a `DaytonaError` end the wait with
their own error instead, with one exception: when the events stream
reported `destroyed` and the confirming read no longer finds the sandbox,
that confirms the report and `SandboxTerminalStateError` is thrown. (A
missing sandbox a batched read finds with no stream is `NotFoundError`;
only `delete()` takes it as done.)

Reaching `error`, `destroying` or `destroyed` throws `SandboxTerminalStateError`; so
does a return to `stopped` or `paused` once the wait has seen the start
begin. The wait runs out (`RequestTimeoutError`) when the start after the
stop is refused, or fails before the wait sees it begin, and the sandbox
stays `stopped` (the reason is in `error`), and when the sandbox stops and
starts again between two of the wait's observations (reads or events).
Reads are not always in order: a read that shows a start state before the
stop can let the `started` before the restart end the wait.

Whether the sandbox can restart is the API's decision; a refusal surfaces
as its typed error: a sandbox class that cannot restart (macOS, or a GPU
sandbox that does not run in a virtual machine) throws
`NotSupportedForClassError` (`NOT_SUPPORTED_FOR_CLASS`), a sandbox that is
not persistent, not running or already restarting `ConflictError`
(`CONFLICT`), a suspended organization `OrgSuspendedError`, a project at
its monthly budget `ProjectBudgetExceededError`. `ServiceUnavailableError`
(503) means the platform could not start the restart or, for a GPU
sandbox, that a restart is still under way: check the sandbox (its
toolbox answers again once the reboot is done) before retrying, since a
retry reboots it again. An answer without a
`status` string throws `BadRequestError` (source `SDK`) with nothing
waited for.

**Parameters**:

- `options` _WakeOptions = \{\}_

**Returns**:

- `Promise<void>`

#### resume()

```ts
resume(options: WakeOptions = {}): Promise<void>;
```

Resume a paused sandbox with its saved memory and running processes, and
wait until it is started. Unlike `start()`, this does not cold boot from disk.
The resume waits for capacity on the platform as `start` describes:
`queueTimeoutSeconds` bounds that wait (server default one day), a resume
no runner took in time throws `QueueTimeoutError` (`operation: 'resume'`)
with the sandbox `paused` again and its memory kept, `stop()` cancels a
pending resume, and a `timeoutSeconds` that runs out first throws
`RequestTimeoutError` while the resume goes on server-side. Capacity
refusals retry with the same policy as `start`: refused attempts and
pauses reduce readiness, 0 leaves both retries and readiness unlimited,
and an admitted POST is not cancelled when the budget expires. A return
to stopped means the resume failed; this then throws
`SandboxTerminalStateError`. A macOS sandbox is read once more after the
events stream reports `started`, while budget remains, for its boot mode
and reservation; a failed read keeps the observed success. Other fields,
`startedAt`, `spotEvictedAt` and the lifecycle-policy deadlines included,
are as of the last read.

Whether the sandbox can resume is the API's decision; a refusal surfaces
as its typed error. A sandbox that is not paused, or whose saved state is
unavailable, throws `ConflictError` with `CONFLICT`, and a sandbox class
that cannot resume throws `NotSupportedForClassError`
(`NOT_SUPPORTED_FOR_CLASS`). A paused macOS sandbox whose Mac reservation
is ending throws `ConflictError` with `NO_ACTIVE_RESERVATION`: its memory
is on that Mac, so another reservation cannot take it over. The sandbox
is stopped with its disk when the reservation ends, and `start()` can then
start it under another reservation. A suspended organization throws
`OrgSuspendedError`, a project at its monthly budget
`ProjectBudgetExceededError`, and a resume the platform cannot take now
`ServiceUnavailableError`.

**Parameters**:

- `options` _WakeOptions = \{\}_

**Returns**:

- `Promise<void>`

#### rotateSigningKey()

```ts
rotateSigningKey(): Promise<void>;
```

Rotate the sandbox's signing key: every pre-signed URL minted so far stops
working within ~30 s; new URLs from presignedDownloadUrl/UploadUrl use the
new key. The key itself is never returned.

**Returns**:

- `Promise<void>`

#### runCode()

```ts
runCode(code: string, options: InterpreterRunOptions = {}): Promise<InterpreterResult>;
```

Execute code and return its result: an alias for `InterpreterService.run`, same options and errors.

**Parameters**:

- `code` _string_
- `options` _InterpreterRunOptions = \{\}_

**Returns**:

- `Promise<InterpreterResult>`

#### sandboxClass

```ts
get sandboxClass(): SandboxClass | 'unknown' | undefined;
```

Undefined before the class is known; future wire classes normalize to `unknown`.

**Returns**:

- `SandboxClass | 'unknown' | undefined`

#### setLabels()

```ts
setLabels(labels: Record<string, string>): Promise<Readonly<Record<string, string>>>;
```

Replace the sandbox's labels; pass `{}` to clear all but `name`. Resolves
to the applied labels. The reserved `name` label, which `findByName()` and
a `name` label search match, is kept unless `labels` sets it: without a
`name` key the sandbox is read first (one more request, which also
refreshes this handle's metadata) and the `name` label it reports, if any,
is sent along (a read without labels reports none); the read and the write are not atomic. The `name` label cannot
be removed. An empty label key is refused with `BadRequestError` before
any request. A sandbox that is deleted or being deleted throws
`ConflictError` (`CONFLICT`); one the API no longer finds throws
`NotFoundError`.

**Parameters**:

- `labels` _Record\<string, string\>_

**Returns**:

- `Promise<Readonly<Record<string, string>>>`

#### snapshot

```ts
get snapshot(): SnapshotRef | undefined;
```

The memory snapshot the sandbox resumed; undefined when it booted an image or before it is known.

**Returns**:

- `SnapshotRef | undefined`

#### spot

```ts
get spot(): boolean | undefined;
```

**Returns**:

- `boolean | undefined`

#### spotEvictedAt

```ts
get spotEvictedAt(): string | undefined;
```

**Returns**:

- `string | undefined`

#### sshGatewayHost

```ts
get sshGatewayHost(): string | undefined;
```

The host of the SSH gateway for the sandbox's region, as of the handle's
last read; undefined until a read reports it. The detail read
(`refreshData()`, `get()`) reports it; list and search items may omit it,
and a `create*()` or `fork()` handle whose wait read nothing carries none:
call `refreshData()`. Not part of `toJSON()`.

Connect as the user `<sandbox id>#<token>`, with a token from
`createAccessToken({ operations: ['ssh'] })`:
`ssh -p <sshGatewayPort> '<sandbox id>#<token>@<sshGatewayHost>'`.

**Returns**:

- `string | undefined`

#### sshGatewayPort

```ts
get sshGatewayPort(): number | undefined;
```

The port of the SSH gateway for the sandbox's region, as of the handle's
last read; undefined until a read reports it (see `sshGatewayHost`). A
reported `0` is no port, undefined.

**Returns**:

- `number | undefined`

#### start()

```ts
start(options: WakeOptions = {}): Promise<void>;
```

Cold start a stopped or paused sandbox from disk and wait until it is started.
Starting a paused sandbox discards its saved memory and running processes;
use `resume()` instead to preserve them.
Sends a start request immediately, without first reading the sandbox,
regardless of cached state. The API decides whether a running or
transitioning sandbox can start; its typed refusal propagates unchanged.
HTTP 503 (any code, the platform's "no runner free right now") and 429
except `LIMIT_EXCEEDED` retry within `timeoutSeconds` (default 60), each
attempt with the same `queueTimeoutSeconds` body. Zero or above the timer
maximum leaves both retries and readiness unlimited. Only refused
attempts and retry pauses reduce the readiness budget; the accepted
POST's duration does not. A body/header retry hint wins; otherwise pauses
double from 1 to at most 10 seconds. Other errors propagate. An admitted
POST keeps its normal request deadline and actual outcome even when the
budget expires.

An accepted start waits on the platform for capacity, up to
`queueTimeoutSeconds` (sent only when passed; the server's default is one
day, capped by the deployment). When no runner takes it in time the call
throws `QueueTimeoutError` (`operation: 'start'`, `timeoutAt` the
deadline) and the sandbox is `stopped` again with its data intact. While
the start is pending, `stop()` cancels it. `timeoutSeconds` (default 60;
`0`, or a value above about 24.8 days, = no deadline) is only this call's
wait: when it runs out first the call throws `RequestTimeoutError` (`sandbox
<id> is still waiting to start; it will start when capacity frees up, or
call stop() to cancel`), and the start goes on server-side. Closing the
client or abandoning the call never cancels it.

The wait after acceptance is the wait every call makes (the README's "How
waits work"), with one difference: a state the events stream held from
before the accepted start decides nothing. A fresh target event needs no
read except on macOS. A sandbox back at rest with no start pending (a start
that ended without running it for another reason) throws
`SandboxTerminalStateError` with the sandbox's error. With a server that
does not version its answer, a `started` the stream already held ends the
wait only once the snapshot of a fresh subscribe (or a live event) shows
it, and a sandbox that stays `stopped` or `paused` runs the budget out.

A stopped or paused macOS sandbox starts with its disk and size on any Mac of the
organization (the handle reads the sandbox once more after the events
stream reports `started`, while budget remains, for its boot mode and
reservation; a failed read keeps the observed success). Other fields,
`startedAt`, `spotEvictedAt` and the lifecycle-policy deadlines included,
are as of the last read. After a start on a different Mac, iCloud asks the user to sign in again. It throws `ConflictError` with `DISK_NOT_READY` while its
disk is not ready yet (retry later), `NO_FREE_SLOT` when no Mac of the
organization has space for its size, `MAC_DISK_FULL` when the Mac with
space is low on free disk space, and `NO_ACTIVE_RESERVATION` when the
organization has no Mac reservation in the region and auto-reserve is off.
When the organization has no Mac reservation in the region and
auto-reserve is on, the start buys one, so it can fail as a create that
buys one does:
`LimitExceededError` with `limit === 'max_mac_reservations'` at the
organization's Mac reservation limit, `AUTO_RESERVE_LIMIT_REACHED`,
`NO_MAC_AVAILABLE`, `INSUFFICIENT_BALANCE` or `CHARGE_FAILED`.

**Parameters**:

- `options` _WakeOptions = \{\}_

**Returns**:

- `Promise<void>`

#### startedAt

```ts
get startedAt(): string | undefined;
```

When the sandbox most recently started, as of the handle's last read. A
lifecycle wait decided by a sandbox-state event updates only the state and
the error, so after `start()` this can still be the value read before it:
call `refreshData()` for the new one.

**Returns**:

- `string | undefined`

#### startPending

```ts
get startPending(): boolean;
```

Whether a start, resume or restart the sandbox accepted has not reached
`started` yet (it may be waiting for capacity); `false` when no read or
event has said. `stop()` cancels the pending start.

**Returns**:

- `boolean`

#### startTimeoutAt

```ts
get startTimeoutAt(): string | undefined;
```

When the pending start, resume or restart stops waiting for capacity (RFC
3339, the server's string verbatim); undefined when none is pending or no
read or start response has reported it.

**Returns**:

- `string | undefined`

#### state

```ts
get state(): SandboxState;
```

The last observed state; `unknown` before any read and for a state this SDK does not know.

**Returns**:

- `SandboxState`

#### stop()

```ts
stop(options: LifecycleWaitOptions = {}): Promise<void>;
```

Stop the sandbox and wait until it is stopped. While it is stopped, toolbox
calls (process, files, git, …) and its preview URLs answer
`SandboxNotRunningError` (409, `SANDBOX_NOT_RUNNING`); `start()` it first.
Stop requires persistence and is unavailable on GPU. Disk survives
stop/start; memory and running processes do not. The API decides support.

Stop also cancels a start, resume or restart that is still pending
(waiting for capacity): the sandbox returns to its resting state
(`stopped`, or `paused` for a pending resume) with its data kept. When
the API answers that the sandbox rests `paused` (a resume no runner had
taken yet), the wait ends at `paused` instead of `stopped`.
Closing the client, abandoning a call or timing out its wait never
cancels anything server-side; `stop()` is the way to.

**Parameters**:

- `options` _LifecycleWaitOptions = \{\}_

**Returns**:

- `Promise<void>`

#### stoppedAt

```ts
get stoppedAt(): string | undefined;
```

When the sandbox most recently stopped, as of the handle's last read (like
`startedAt`, not refreshed by a wait an event decided).

**Returns**:

- `string | undefined`

#### toJSON()

```ts
toJSON(): SandboxHandleJSON;
```

The sandbox's data as JSON. A snapshot, not a way back: resume a stored
sandbox with `daytona.get(info.sandboxId)`. It carries no toolbox URL —
where a credential goes always comes from the API or an explicit
caller option, never from stored data.

**Returns**:

- `SandboxHandleJSON`

#### toString()

```ts
toString(): string;
```

The handle's identity, `Sandbox(id='…', state='…')` with the last
observed state; `util.inspect()` and `console.log` show the same. It
never includes a credential.

**Returns**:

- `string`

#### updatedAt

```ts
get updatedAt(): string | undefined;
```

When the sandbox was last updated, as of the handle's last read
(`refreshData()`, `get()`, a list or search page).

**Returns**:

- `string | undefined`

#### updateEnv()

```ts
updateEnv(
   env: Record<string, string> = {},
   options: UpdateEnvOptions = {}): Promise<void>;
```

Update the extra environment layer used by processes created after this call.
The processes, PTYs and sessions started afterwards can read these
variables: pass credentials for HTTPS APIs as project secrets attached to
the sandbox instead.

**Parameters**:

- `env` _Record\<string, string\> = \{\}_
- `options` _UpdateEnvOptions = \{\}_

**Returns**:

- `Promise<void>`

#### updateLifecyclePolicy()

```ts
updateLifecyclePolicy(options: LifecyclePolicyOptions): Promise<SandboxLifecycle>;
```

Update this sandbox's lifecycle policy; omitted knobs stay unchanged.

`timeoutSeconds` re-anchors the deadline from now (`>= 1`; the timeout cannot
be disabled). `idleExpirySeconds: DISABLED` clears the idle pair; arming it on
a sandbox with no idle policy requires `onIdleTimeout`.

Setting either action to `'delete'` — or touching a pair whose current or
resulting action is `'delete'` — requires the API key to hold
`delete:sandboxes` in addition to `write:sandboxes`. A sandbox that is
deleted or being deleted throws `ConflictError` (`CONFLICT`).

**Parameters**:

- `options` _LifecyclePolicyOptions_

**Returns**:

- `Promise<SandboxLifecycle>`

#### updateNetworkPolicy()

```ts
updateNetworkPolicy(
   networkPolicy: NetworkPolicyInput,
   options: IfMatchOptions): Promise<NetworkPolicyInfo>;
```

Replace the sandbox's whole network policy. Fields left out are not kept
from the current policy: an update with only `outboundProxy` drops
`blockAll` and the allow lists (open egress through the proxy), and one
without `outboundProxy` removes the proxy. `ifMatch` is the `etag` of the
last read or update.

**Parameters**:

- `networkPolicy` _NetworkPolicyInput_
- `options` _IfMatchOptions_

**Returns**:

- `Promise<NetworkPolicyInfo>`

#### user

```ts
get user(): string | undefined;
```

**Returns**:

- `string | undefined`

#### volumes

```ts
get volumes(): SandboxVolumesService;
```

**Returns**:

- `SandboxVolumesService`

#### wait()

```ts
wait(options: WaitOptions = {}): Promise<this>;
```

Wait for one or more public sandbox states.

`timeoutSeconds` is a caller wait budget in seconds. The default is 60; `0`,
or a value above about 24.8 days (the timer maximum), waits without a deadline. Timeout raises `RequestTimeoutError`, and
a terminal state before the target raises `SandboxTerminalStateError`.
How the wait observes the sandbox (the events stream, the one read that
confirms a terminal report while budget remains, the final check, the
batched reads with no stream, the macOS read after `started`) is described
in the README's "How waits work". A target state the stream reports ends
the wait with no read; a terminal report that is not the wait's target
is confirmed by one read while budget remains, and with the budget spent,
or when that read fails, the reported state is thrown. Refused
credentials (`AuthenticationError`, `ForbiddenError`), a closed client
(`ClientClosedError`), a missing sandbox (`NotFoundError`: a read
answering 404, a complete batched read that omits it, or the events stream's not-found, which ends the wait only when
the stream knew the sandbox (`was_known=true`) or this client has already
seen a snapshot or event of it (a not-found for an id the stream has not
seen yet leaves the wait to the batched reads, and one from a stream
chosen from an earlier API response, a learned endpoint, is no answer:
the sandbox is subscribed again on its region's stream first)),
a response that breaks the API contract (`BadRequestError`) and an
unexpected error that is not a `DaytonaError` end the wait with their own
error instead (a missing sandbox after a reported `destroyed` confirms it:
that throws `SandboxTerminalStateError`). An id no request can carry, or
an id of another kind, throws `BadRequestError` before any request. The
events stream's own credential refusals
end the wait without batched reads: its first two closes refusing the
credential (code `4401`) are retried after the reconnect back-off, and
the third in a row throws `AuthenticationError` (401, `UNAUTHORIZED`,
source `SDK`); a stream ticket refused with 401 or 403 throws that API
error. A batched
read that fails transiently is retried within the budget; the confirming
read and the final check's one read are not. The same rules hold for the
other lifecycle waits; the
create and fork waits observe the same way, but once the request was
accepted they return the handle when their wait ends with an SDK error.
The handle takes a stream report's state and error
message, keeping its other fields as of the last read (`refreshData()`
reloads them); a batched read also replaces every field it carries.

**Parameters**:

- `options` _WaitOptions = \{\}_

**Returns**:

- `Promise<this>`

***

## SandboxMcpService

Sandbox-scoped MCP connection helper; obtain it from sandbox.mcp.

### Constructors

#### Constructor

```ts
new SandboxMcpService(token: Internal, ...init: never[]): SandboxMcpService;
```

Built by the SDK: get it from a sandbox.

**Parameters**:

- `token` _Internal_
- `...init: never[]`

**Returns**:

- `SandboxMcpService`

### Methods

#### endpoint()

```ts
endpoint(options: McpEndpointOptions = {}): Promise<McpEndpoint>;
```

Mint a new, restricted bearer; this does not contact or resume the MCP server.

**Parameters**:

- `options` _McpEndpointOptions = \{\}_

**Returns**:

- `Promise<McpEndpoint>`

***

## UpdateEnvOptions

**Properties**:

- `unset?` _readonly string\[\]_

***

## SandboxEventsConfig

Configuration for the sandbox-state events hub (WebSocket-based waiting).

`enabled` defaults to `true`. `reconcileIntervalSeconds` defaults to 60;
`0` disables the periodic re-subscribe timer. `idleCloseSeconds` closes the
events socket that long after its last waiter leaves; unset, the socket
stays open. In Node an idle socket does not keep the process alive, so a
script that never calls `daytona.close()` still exits; a runtime where the
socket cannot be released that way (no `ws` package) closes it after
10 seconds instead. `0` keeps the socket open until `close()`. Many
processes that share one API key (or one user's platform tokens) can set
`idleCloseSeconds` to stay under the server's socket limit, which is per API
key, or per user across that user's platform tokens.

**Properties**:

- `enabled?` _boolean \| null_ - Enable WebSocket-based waiting; default `true`. `null` keeps the default
  (`true`), unlike Python's `enabled=None`, which turns events off.
- `reconcileIntervalSeconds?` _number \| null_ - Reconcile timer interval in seconds; default 60; `0` disables. `null`
  disables the timer too, as Python's `reconcile_interval=None` does (it is
  not the default). A negative or non-finite value is a `BadRequestError`;
  values above about 24 days clamp to that maximum.
- `idleCloseSeconds?` _number \| null_ - Close an idle events socket after this many seconds. Default: never,
  except 10 seconds where an idle socket would keep the process alive.
  `0` = never. `null` keeps the default, as Python's `idle_close=None`
  does. A negative or non-finite value is a `BadRequestError`;
  values above about 24 days clamp to that maximum.

***

## SandboxLastError

```ts
type SandboxLastError = (typeof API_SANDBOX_LAST_ERRORS)[number] | 'unknown'
```

Why the last start, resume or restart a sandbox accepted ended without
running it (`sandbox.lastError`): `QUEUE_TIMEOUT` when no runner took it
before its queue deadline. A value this SDK does not know reads `unknown`
(the wire value is on `rawLastError`).

***

## SandboxState

```ts
type SandboxState =
  | 'queued'
  | 'creating'
  | 'starting'
  | 'started'
  | 'pausing'
  | 'stopping'
  | 'stopped'
  | 'paused'
  | 'destroying'
  | 'destroyed'
  | 'error'
  | 'unknown'
```

***

## SandboxWaitState

```ts
type SandboxWaitState = Exclude<SandboxState, 'creating' | 'error' | 'unknown'>
```

***

## SandboxClass

```ts
type SandboxClass = 'linux' | 'macos' | 'gpu'
```

***

## SandboxLifecycle

Lifecycle policy as the API reports it.

`timeoutSeconds` is the re-arm budget in seconds; `timeoutAt` is the
current absolute deadline it derives.
`timeoutAt`, `idleTimeoutAt`, `lastActivityAt` and `lastActivitySource`
are server-derived and read-only. An action the SDK does
not know yet (a newer server) is passed through as its wire string.

**Properties**:

- `wakeOnRequest` _boolean_ - Whether incoming authenticated toolbox, SSH and private-preview requests start or resume the sandbox. Set it with `lifecyclePolicy.wakeOnRequest` or `updateLifecyclePolicy()`.
- `timeoutSeconds?` _number_
- `onTimeout?` _string_
- `timeoutAt?` _string_ - The current absolute timeout deadline. On a handle `create*()` returned,
  it is the value as the create set it. The server restarts the countdown
  and the idle clock when the sandbox first starts, which can happen after
  the create returned even when the handle's `state` already reads
  `started`; then it, `idleTimeoutAt` and `lastActivityAt` move, and
  `refreshData()` reads the new values.
- `idleExpirySeconds?` _number_
- `onIdleTimeout?` _string_
- `idleTimeoutAt?` _string_ - When `onIdleTimeout` becomes eligible to fire:
  `lastActivityAt + idleExpirySeconds`, server-derived and read-only.
  Undefined when the idle pair is not armed or the sandbox has never been
  active. Any activity — traffic, SSH, a non-PTY process or code execution
  started through the process API that is still running (`exec`,
  `process.start`, `runCode` and interpreter cells included), or
  `sandbox.resetIdleTimer()` — advances `lastActivityAt` and pushes it.
- `lastActivityAt?` _string_
- `lastActivitySource?` _string_

***

## SandboxLifecycleJSON

```ts
type SandboxLifecycleJSON = SandboxLifecycle
```

Credential-free lifecycle snapshot carried by SandboxHandleJSON.

***

## SandboxHandleJSON

**Properties**:

- `sandboxId` _string_
- `name?` _string_
- `image?` _ImageRef_
- `snapshot?` _SnapshotRef_
- `cpu?` _number_
- `cpuMax?` _number_
- `memoryMib?` _number_ - Memory in MiB, as last reported by the API.
- `memoryMaxMib?` _number_ - Memory limit in MiB; absent when not reported.
- `diskMib?` _number_ - Scratch disk in MiB, as last reported by the API.
- `diskMaxMib?` _number_ - Scratch disk limit in MiB; absent when not reported.
- `memory?` _number_
- `memoryMax?` _number_
- `disk?` _number_
- `diskMax?` _number_
- `state?` _SandboxState_
- `rawState?` _string_
- `error?` _string_
- `imageBuildId?` _string_
- `sandboxClass?` _SandboxClass \| 'unknown'_
- `rawSandboxClass?` _string_
- `labels?` _Readonly\<Record\<string, string\>\>_
- `region?` _string_
- `persistent?` _boolean_
- `kvm?` _boolean_ - Whether the sandbox was created with nested virtualization (`/dev/kvm`); absent until known.
- `desktop?` _DesktopSettings_ - The stored desktop settings, once a response carried them (create and fork
  responses have no such field): those of the create, or for a sandbox
  restored from a snapshot or forked, those captured from its source. Not
  live display state.
- `spot?` _boolean_
- `spotEvictedAt?` _string_
- `gpuCount?` _number_ - The number of GPUs the API reports; absent when no read has reported it, while `0` is a reported count.
- `gpuType?` _GpuType \| (string & \{\})_ - The GPU type the API reports (a `GpuType`, or a type this SDK does
  not list, kept as reported); absent when no read has reported it, for a
  sandbox without GPUs, and while a GPU sandbox is not yet placed.
- `lifecyclePolicy?` _SandboxLifecycleJSON_
- `forkedFrom?` _string_
- `reservationId?` _string_
- `user?` _string_
- `createdAt?` _string_ - RFC 3339 timestamps, the server's strings verbatim, as of the handle's last read.
- `updatedAt?` _string_
- `startedAt?` _string_
- `stoppedAt?` _string_

***

## WaitOptions

**Properties**:

- `until?` _SandboxWaitState \| readonly SandboxWaitState\[\]_
- `timeoutSeconds?` _number_

***

## SandboxSearchFilters

Filters for `Daytona.search()`.

`states`, `sandboxClass` and `region` take a single value or a list. `states`
uses the SDK lifecycle names. `labels` is sent as a JSON object string
(containment match); numeric bounds and timestamp starts are inclusive;
timestamp ends are exclusive.

**Properties**:

- `q?` _string_ - Free text, matched word by word: a sandbox matches when any word of `q` is
  a word of its name or image reference (whole words, no prefix matching:
  use `namePrefix` / `imageRefPrefix`). A `q` shaped like a sandbox id also
  matches that sandbox. Results follow `sort` / `order` (newest first by
  default), not relevance.
- `states?` _Exclude\<SandboxState, 'unknown'\> \| readonly Exclude\<SandboxState, 'unknown'\>\[\]_ - SDK lifecycle states; `creating` and `error` each match multiple server states.
- `sandboxClass?` _SandboxClass \| readonly SandboxClass\[\]_ - A single value or a list (any-of).
- `region?` _string \| readonly string\[\]_ - A single value or a list (any-of) over region IDs. A region that contains
  other regions (a geo group, or `earth`) matches every region inside it; an
  unknown region is a `BadRequestError` from the API.
- `imageRef?` _string_
- `imageRefPrefix?` _string_
- `labels?` _Readonly\<Record\<string, string\>\>_ - Containment: every listed label must match.
- `persistent?` _boolean_ - Filter by persistence; omitted (or JavaScript null) leaves both kinds.
- `spot?` _boolean_
- `forkedFrom?` _string_ - Sandboxes forked from this sandbox id.
- `minCores?` _number_ - Inclusive bounds on `cores_max` (the CPU limit), in cores (1 core = 2 vCPUs).
- `maxCores?` _number_
- `minMemoryMib?` _number_
- `maxMemoryMib?` _number_
- `minDiskMib?` _number_
- `maxDiskMib?` _number_
- `createdStartAt?` _SearchTimestamp_
- `createdEndAt?` _SearchTimestamp_
- `updatedStartAt?` _SearchTimestamp_
- `updatedEndAt?` _SearchTimestamp_
- `lastActivityStartAt?` _SearchTimestamp_
- `lastActivityEndAt?` _SearchTimestamp_
- `sort?` _SearchSort_ - Defaults to `created_at`.
- `order?` _SearchOrder_ - Defaults to `desc`.

***

## SandboxSecretAttachment

A project secret to attach, optionally under an environment variable alias.
An alias other than `name` needs server support for aliases.

**Properties**:

- `name` _string_
- `env?` _string \| null_ - The environment variable to expose the secret as. Omitted, `null` or `''`
  sends no alias: create uses `name`, and replacement keeps an already
  attached secret's current alias.

***

## SandboxSecretBinding

An attached secret and the environment variable it is injected under.

**Properties**:

- `name` _string_
- `env` _string_

***

## SandboxSecretsInfo

**Properties**:

- `secrets` _readonly string\[\]_
- `desiredRevision` _number_
- `etag` _string_
- `appliedRevision?` _number_
- `status?` _string_
- `error?` _string_
- `captureStatus?` _string_
- `captureUnresolvedCount?` _number_
- `bindings` _readonly SandboxSecretBinding\[\]_ - Each attached secret and the variable it is injected under, in the order
  of `secrets`; empty when the response carries none.

***

## PreviewEndpoint

A sandbox HTTP preview endpoint. When `public` is `true`, `url` opens without
any credential (see `PortsService.expose`); otherwise it needs a
preview token.

**Properties**:

- `port` _number_
- `public` _boolean_
- `url` _string_
- `createdAt?` _string_

***

## PreviewLink

Preview URL plus an access token for one sandbox port.

Send `token` in the `X-Daytona-Preview-Token` header to reach a private
endpoint; without a credential the request returns 401. When `token` is a
sandbox access token (a JWT) it also works as `Authorization: Bearer` or
`?daytona_token=`; an opaque preview token works only in the header.
Public endpoints set `token` to `''` and need no credential.

For a private URL that carries its own token (no headers, time-limited), use
`PortsService.signedPreviewLink`. For a URL that opens without any
credential, expose the port with `{ public: true }` (`PortsService.expose`).

**Example:**

```ts
const link = await sandbox.ports.previewLink(8080)
const response = await fetch(link.url, {
  headers: { 'X-Daytona-Preview-Token': link.token },
})
```

**Properties**:

- `url` _string_
- `token` _string_
- `expiresAt?` _string_ - Absent when the preview token has no readable expiry.

***

## SignedPreviewLink

Private, time-limited URL for one sandbox port that carries its own token.

The token is embedded in the hostname, so no request headers are needed, but
the URL is not credential-free: anyone who holds it can open the port until
it expires. For a URL that needs no credential, expose the port with
`{ public: true }` (`PortsService.expose`). The link expires at
`expiresAt` (RFC 3339). Expire it early with
`PortsService.expireSignedPreviewLinks`, which expires every signed
preview link of the sandbox.

**Properties**:

- `url` _string_
- `token` _string_
- `expiresAt` _string_ - When the link stops resolving (RFC 3339). The contract requires it: a
  response without it is a `BadRequestError`.

***

## CreateAccessTokenOptions

Options for `Sandbox.createAccessToken`.

**Properties**:

- `operations?` _readonly string\[\]_ - Requested operation subset (the sandbox-operation vocabulary: `toolbox`,
  `toolbox:exec`, `toolbox:fs`, `toolbox:git`, `desktop`, `ssh`,
  `sandbox:stop`, `sandbox:pause`, `sandbox:delete`). Omitted = the
  minter's full grantable set; `[]` is a valid ports-only grant. Unknown
  operations are a 400, never a silent narrowing. `toolbox:git` without
  `toolbox:exec` covers the git operations except writing git config:
  `git.setConfig()` with such a token throws `ForbiddenError` (403);
  `git.getConfig()` still works.
- `ports?` _readonly number\[\]_ - Private-preview ports the token may reach. Omitted = all; `[]` = none.
  The sandbox daemon's ports 2280, 2281 and 22220 are never preview ports
  and are refused with `BadRequestError` before any request.
- `ttlSeconds?` _number_ - Token lifetime in seconds; omitted = the deployment default, capped server-side.

***

## SandboxAccessToken

A short-lived per-sandbox access token (`POST …/access-token`).

`accessToken` is a bearer for sandbox services (toolbox, SSH, desktop,
 private previews) and for the self-service API routes named by
`operations`. It expires at `expiresAt` (RFC 3339) and cannot be refreshed —
mint a fresh one with `Sandbox.createAccessToken` instead. `ports` is
the granted private-preview port set; `undefined` means every port.

**Properties**:

- `accessToken` _string_
- `tokenType` _string_
- `expiresAt` _string_
- `operations` _readonly string\[\]_
- `ports?` _readonly number\[\]_

***

## SystemMetrics

**Properties**:

- `timestamp` _string_
- `cpuCount` _number_
- `cpuUtilization` _number_
- `memoryUsageBytes` _number_
- `memoryTotalBytes` _number_
- `diskUsageBytes` _number_
- `diskTotalBytes` _number_

***

## IfMatchOptions

**Properties**:

- `ifMatch` _string_

***

## ForkOptions

**Properties**:

- `name?` _string_
- `memory?` _boolean_
- `waitSeconds?` _number_ - Wait budget in seconds; default 60; `0` returns immediately after acceptance; a value above about 24.8 days (the timer maximum) waits with no deadline.
- `autoDelete?` _boolean_
- `idempotencyKey?` _string_ - Reuse the key with the same source and fork options to get the same sandbox.
  Omitting it generates a fresh key per call, even for named forks.
  A different fork with the same key throws `ConflictError`. If the original
  fork is no longer available, the API throws `GoneError`. Deleting the fork
  releases its key.

***

## MacBootMode

```ts
type MacBootMode = string
```

How a macOS sandbox resumed, as reported by the API.

***

## GpuType

```ts
type GpuType = 'gb10' | 'h100' | 'rtx-pro-6000'
```

GPU types the platform offers, for `createGpu()` and a sandbox's
`gpuType`: `'gb10'` (a whole NVIDIA DGX Spark, one GPU), `'h100'`
(NVIDIA H100) and `'rtx-pro-6000'` (NVIDIA RTX PRO 6000). Open: `createGpu`
also takes any other type name, sent unchanged, so a type the platform adds
later works before this SDK lists it, and a sandbox reports such a type as
the string it is.
