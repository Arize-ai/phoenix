# Daytona (TypeScript SDK reference)

## Contents

- [Daytona](#daytona)
- [DaytonaV2Client](#daytonav2client)
- [DaytonaV0Client](#daytonav0client)
- [DaytonaConfig](#daytonaconfig)
- [OtelApiLike](#otelapilike)
- [RegistryKind](#registrykind)
- [Resources](#resources)
- [JsonValue](#jsonvalue)
- [SnapshotKind](#snapshotkind)
- [SnapshotClass](#snapshotclass)
- [SnapshotRef](#snapshotref)
- [CreateRequestBaseOptions](#createrequestbaseoptions)
- [CreateSandboxOptions](#createsandboxoptions)
- [LifecycleAction](#lifecycleaction)
- [CreateSandboxFromSnapshotOptions](#createsandboxfromsnapshotoptions)
- [LifecyclePolicyOptions](#lifecyclepolicyoptions)
- [SandboxConnectOptions](#sandboxconnectoptions)
- [ListResult](#listresult)
- [NetworkPolicyInput](#networkpolicyinput)
- [NetworkPolicy](#networkpolicy)
- [NetworkPolicyInfo](#networkpolicyinfo)
- [CpuArch](#cpuarch)
- [AuditActionList](#auditactionlist)
- [AuditActionGroup](#auditactiongroup)
- [ProjectApiKey](#projectapikey)
- [ProjectApiKeyContext](#projectapikeycontext)
- [UsageLimit](#usagelimit)
- [SandboxLimits](#sandboxlimits)
- [ImageBuildLimits](#imagebuildlimits)
- [StorageLimits](#storagelimits)
- [SandboxResourceLimits](#sandboxresourcelimits)
- [MemberLimits](#memberlimits)
- [ProjectBudget](#projectbudget)
- [OrganizationLimits](#organizationlimits)
- [ListSandboxesOptions](#listsandboxesoptions)
- [LifecycleWaitOptions](#lifecyclewaitoptions)
- [WakeOptions](#wakeoptions)
- [CreateFromBuildOptions](#createfrombuildoptions)
- [FindByNameOptions](#findbynameoptions)
- [CreateMacosSandboxOptions](#createmacossandboxoptions)
- [CreateGpuSandboxOptions](#creategpusandboxoptions)
- [GetLimitsOptions](#getlimitsoptions)
- [DEFAULT\_V2\_API\_URL](#defaultv2apiurl)
- [V0\_API\_URL](#v0apiurl)
- [DEFAULT\_V2\_API\_URL](#defaultv2apiurl)
- [DISABLED](#disabled)

## Daytona

### Constructors

#### Constructor

```ts
new Daytona(config?: DaytonaConfig): Daytona;
```

**Parameters**:

- `config?` _DaytonaConfig_

**Returns**:

- `Daytona`

### Methods

#### \[Symbol.asyncDispose\]()

```ts
[Symbol.asyncDispose](): Promise<void>;
```

`await using daytona = new Daytona()` calls `close()` at the end of the scope.

**Returns**:

- `Promise<void>`

#### close()

```ts
close(): Promise<void>;
```

Close the namespace clients built so far: the v2 client (its sandbox-state
events socket) and the v0 client (its event socket and, with `otelEnabled`,
its OpenTelemetry SDK, through v0's `[Symbol.asyncDispose]()`). Optional for
short scripts — neither keeps a Node process alive — but long-running
processes should call it. Idempotent; a later `root.v0` / `root.v2` builds
a fresh client. Both are closed even if one fails; the first error is
re-thrown (Python parity).
Stored v2 clients and their handles throw `ClientClosedError` on new requests.

**Returns**:

- `Promise<void>`

#### v0

```ts
get v0(): DaytonaV0Client;
```

The v0 namespace: the v0 SDK's own `Daytona` client (the 0.x SDK bundled at
a pinned release), the same instance on every access. Built on first access,
which loads the v0 SDK synchronously in Node (about 100 ms, once per
process); Node code that only uses `v2` never loads it. Browser builds
bundle the v0 SDK statically into apps that import the root and evaluate
it when the root loads, so `daytona.v0` works there too. A failed
load is not cached: the next access retries.

**Returns**:

- `DaytonaV0Client`

#### v2

```ts
get v2(): DaytonaV2Client;
```

**Returns**:

- `DaytonaV2Client`

***

## DaytonaV2Client

**Properties**:

- `images` _ImagesService_
- `snapshots` _SnapshotsService_
- `volumes` _VolumesService_
- `secrets` _SecretsService_
- `registries` _RegistriesService_ - Container-registry credentials (write-only passwords).
- `reservations` _ReservationsService_
- `macModels` _MacModelsService_ - The Mac model registry that `reservations.create({ model })` draws from.

### Methods

#### close()

```ts
close(): Promise<void>;
```

Close this client. New requests on stored clients and their handles throw
`ClientClosedError`; closing the root lets `root.v2` build a fresh client.

**Returns**:

- `Promise<void>`

#### create()

```ts
create(): Promise<Sandbox>;
```

Create a Linux sandbox from a registered image name or `img_…` id.
Repeating the same `name` and request (same options) at the same regional
API endpoint is a permanent get-or-create operation, including a failed
sandbox until it is deleted. Changed options give 409; an explicit
`idempotencyKey` wins over the name-derived key.
Capacity refusals (HTTP 503, or 429 except `LIMIT_EXCEEDED`) retry with
the same body and idempotency key. `waitSeconds` (default 60) is one
admission/readiness budget; 0 disables retries and readiness, and a value
above the timer maximum is unlimited. A server retry hint is honored;
otherwise pauses double from 1 to at most 10 seconds. Other errors throw.
The budget admits attempts, never cancels an admitted POST. Only refused
attempts and retry pauses reduce readiness, along with the reported server
hold; the accepted POST's duration is not charged.

Omitting the image (`create()` or `create(options)`) boots the platform
default image, the Linux image Daytona marks as default
(`images.list({ platform: 'true' })` shows it with `default: true`). When
no default is configured the create fails with
`DEFAULT_IMAGE_NOT_CONFIGURED` (400). An empty or whitespace-only image is
still an error, thrown before any request.

**Returned metadata.** The handle holds what the create response reports
(id, name, state, image, reservation, and the lifecycle policy when the
response carries one) plus what the request fixed (the class, the region,
an `img_` / `snap_` id you passed). The rest (`cpu`, `memory`, `disk` and their limits, `labels`,
`user`, ...) is `undefined` (unknown, not empty) until a detail read.
A terminal response (wire statuses `failed`, `lost`, `deleting` or `deleted`)
throws `SandboxTerminalStateError`, even with `waitSeconds: 0`. The error
exposes mapped `state`, wire `rawState`, and the server's `reason`.
Otherwise a create returns with no wait and no read when its response already
reports the sandbox started, when `waitSeconds` is 0, or when refused
attempts, retry pauses and the server's hold used up a finite `waitSeconds`. Otherwise it
waits as every wait does (the README's "How waits work"): a target state
the events stream reports ends it with no further request, except that a
macOS sandbox seen reaching `started` is read once more for its boot mode
and reservation; a terminal
report is confirmed by a first read only while budget remains (with the
budget spent, or when that read fails, the reported state stands; a read
that no longer finds the sandbox is not a failed read: it confirms a
reported `destroyed`, and otherwise ends the wait as not found), and a
report that read refutes is read again on a back-off while the stream
keeps repeating it; a wait still undecided goes on through the stream (a
bounded one with its final check) or, while no stream can decide, the
batched reads (which make no final check), except after the stream
refuses the credential (three `4401` closes in a row, or a stream ticket
refused with 401 or 403): that ends the wait with `AuthenticationError`
or the API's own error, with no batched reads; a plain read it makes (a confirming read made alone) fills
these fields in, while a batched read (confirming reads made together
included) updates only the fields its item carries.
A terminal state during the wait, or a sandbox no longer found, throws
`SandboxTerminalStateError` with `operation: 'create'` and `sandboxId`
for recovery (`get()` or `delete()`). Otherwise, once accepted, the call
returns the handle on a spent budget or an SDK or API read failure, with
no terminal report pending (refused
credentials and a closed client included). The
fallback batch rounds retry a transient failure within the budget; the
confirming reads and the final check's read do not. An unexpected error
that is not a `DaytonaError` and cancellation propagate. So call
`sandbox.refreshData()` before reading them. The
same holds for `createFromSnapshot`, `createFromBuild`,
`createMacos` and `createGpu`.

An accepted create may wait queued for capacity (a `queued` status is
normal; no queue position or estimate is exposed) for up to
`createTimeoutSeconds` (server default: the organization's default queue
timeout when one is set, otherwise one day). A create never placed in
time throws `QueueTimeoutError` (a `SandboxTerminalStateError` with
`reason: 'queue_timed_out'`), also with `waitSeconds: 0` once the response
or an idempotent replay reports it; one placed but not booted in time
throws `SandboxTerminalStateError` with `reason: 'boot_timed_out'`. A
retry with the same idempotency key within one hour returns the same
failed sandbox: retry with a new key, or delete it first. `429`
`LIMIT_EXCEEDED` (`LimitExceededError`) is never retried; see that class
for which limit it names.

When Linux sandboxes are not enabled for the organization, the API answers
`403` `FEATURE_NOT_ENABLED` (thrown as `FeatureNotEnabledError`).

**Returns**:

- `Promise<Sandbox>`

#### create()

```ts
create(image: string | undefined, options?: CreateSandboxOptions): Promise<Sandbox>;
```

**Parameters**:

- `image` _string \| undefined_
- `options?` _CreateSandboxOptions_

**Returns**:

- `Promise<Sandbox>`

#### create()

```ts
create(options: CreateSandboxOptions): Promise<Sandbox>;
```

**Parameters**:

- `options` _CreateSandboxOptions_

**Returns**:

- `Promise<Sandbox>`

#### createFromBuild()

```ts
createFromBuild(
   builder: ImageBuilder,
   options: CreateFromBuildOptions = {}): Promise<Sandbox>;
```

Build an anonymous image, wait for it, then create the sandbox from it.
Only the sandbox submission retries capacity refusals as on `create`;
its `waitSeconds` covers admission and readiness, not the separate build.
`region` selects the region for BOTH legs: a Dockerfile-built image lives
in one region and can only boot there, so it is built where the
sandbox will run. `buildTimeoutSeconds` bounds the image build separately;
the sandbox create always receives the caller's full `waitSeconds`.
For a Dockerfile build, an explicit positive `createTimeoutSeconds` budgets
waiting for a builder and then sandbox capacity, excluding the build's
reported run time (with no last build reported, the whole image wait counts). It starts
after build submission and the first status read of the image, not during
local uploads. A pending image that
spends that budget, or a ready image with less than one second remaining,
throws `ImageBuildTimeoutError`; no sandbox is created. At sandbox create,
`createTimeoutSeconds` is replaced by the remaining budget; `waitSeconds`
stays unchanged. Omitted or `null`
keeps the server default, and `-1` keeps the server maximum, for the
sandbox create step only. An explicit `0` throws `BadRequestError` before
build submission, for any builder.
For a bare registry import, only `buildTimeoutSeconds` bounds the image wait;
the full create timeout applies to the sandbox step.
Local files are archived and uploaded before submission. Each part upload
fails once no bytes move for the client's request timeout (0: never); each
completion attempt uses the greater of that timeout and 600 seconds (0: no
bound). No total deadline bounds the upload. A suspended organization
(`OrgSuspendedError`) or a project at its monthly budget
(`ProjectBudgetExceededError`) refuses a new Dockerfile build; a bare
registry builder is an import, not refused there, and only the sandbox
create can refuse it.

**Parameters**:

- `builder` _ImageBuilder_
- `options` _CreateFromBuildOptions = \{\}_

**Returns**:

- `Promise<Sandbox>`

#### createFromSnapshot()

```ts
createFromSnapshot(
   snapshot: string,
   options: CreateSandboxFromSnapshotOptions = {}): Promise<Sandbox>;
```

Create a sandbox from a snapshot.
Capacity refusals retry as on `create`, sharing `waitSeconds` with
readiness and preserving the request body and idempotency key.

When Linux sandboxes are not enabled for the organization, the API answers
`403` `FEATURE_NOT_ENABLED` (thrown as `FeatureNotEnabledError`).

**Parameters**:

- `snapshot` _string_
- `options` _CreateSandboxFromSnapshotOptions = \{\}_

**Returns**:

- `Promise<Sandbox>`

#### createGpu()

```ts
createGpu(image: string, options: CreateGpuSandboxOptions = {}): Promise<Sandbox>;
```

Create a GPU sandbox (`POST /sandboxes/gpu`) from a registered image name
or `img_…` id.
Capacity refusals retry as on `create`, sharing `waitSeconds` with
readiness and preserving the request body and idempotency key.

`gpuType` picks the accelerator: a `GpuType` such as `'gb10'`, any
other type name (sent unchanged, so a type newer than this SDK works
without an upgrade), or a list of them in order of preference. Omitted,
the platform's default type is used. `gpuCount` is the number of GPUs to
attach (default 1). Only their shape is checked locally (an integer
count; type names that are strings with no lone surrogate); the API
validates the values and answers `400` with the valid ones.

`'gb10'` takes a whole NVIDIA DGX Spark. The API currently refuses with
`400` (`BadRequestError`) a GB10 create whose `gpuCount` is not 1, whose
`gpuType` lists GB10 beside another type, whose image was not imported
from a registry, or that sets `env`, `secrets`, `user`, `ports` or
`volumes`. A Spark runs one sandbox at a time: when every Spark in the
region holds one, the create throws `ServiceUnavailableError`, which is
retryable.

The handle's `sandboxClass` stays `undefined` until a read of the sandbox
reports it (`refreshData()`, or a read made by the wait): the class
can depend on the type the API picked (a GB10 sandbox is expected to
report `'linux'`).
A waiting `fork()` reads it first, as it does for any handle whose class
is not known.

GPU sandboxes are never persistent and run on fixed hardware, so there is
no `persistent`, `spot`, `cpuArch` or `cpuType`; `stop()`, `start()` and
`pause()` do not apply to the sandbox, and a lifecycle policy with
`onTimeout: 'stop'` or `'pause'` is refused. Every other option, the wait,
and the returned handle behave as on `create`.

Creating GPU sandboxes requires GPU access enabled for the organization;
otherwise the API answers `403` `FEATURE_NOT_ENABLED` (thrown as
`FeatureNotEnabledError`). While its GPU access is under review the API
answers `403` `GPU_ACCESS_UNDER_REVIEW` (`ForbiddenError`), and without a
paid balance that covers GPU usage `402` `INSUFFICIENT_BALANCE` (a
`DaytonaError` with that `code`).

**Parameters**:

- `image` _string_
- `options` _CreateGpuSandboxOptions = \{\}_

**Returns**:

- `Promise<Sandbox>`

#### createMacos()

```ts
createMacos(image: string, options: CreateMacosSandboxOptions = {}): Promise<Sandbox>;
```

Create a macOS sandbox (`POST /sandboxes/macos`) on a Mac the organization
has reserved (`daytona.reservations`), from a macOS image name.
Capacity refusals retry as on `create`, sharing `waitSeconds` with
readiness and preserving the request body and idempotency key.
`reservation` picks the Mac reservation: omitted uses any fitting reservation of the
organization in the region (or lets the organization's auto-reserve buy
one), `'new'` buys a reservation of the cheapest model that fits, and a
reservation id uses only that reservation. With no reservation to use it fails
with `ConflictError` (`NO_ACTIVE_RESERVATION`, `NO_FREE_SLOT`,
`MAC_DISK_FULL`, `AUTO_RESERVE_LIMIT_REACHED`, `NO_MAC_AVAILABLE`).
`RESERVATION_UNAVAILABLE`, also a `ConflictError`, means that the Mac of the
reservation you named isn't starting sandboxes at the moment: create without
`reservation` to use another of your Macs, or name another reservation.
A reservation it buys (`reservation: 'new'` or auto-reserve) throws `LimitExceededError` (a `RateLimitError`) with `limit === 'max_mac_reservations'` when the organization holds its Mac reservation limit.
`resources.cpu` (cores), `resources.memoryMib` and `resources.diskMib` (integer MiB)
size the sandbox; each omitted
axis uses the Mac model's default size (`defaultSize` in `macModels.list()`);
a create from a captured image that omits `diskMib` gets the image's disk size, and a smaller
`diskMib` is refused. The size is fixed at creation, and the sandbox reports
it once a Mac takes the sandbox. `name`,
`idempotencyKey`, `waitSeconds` and `createTimeoutSeconds` behave as on
`create`. `networkPolicy` sets the outbound network policy as on
`create`; a sandbox with a policy runs only on a Mac that can
enforce it.

Creating macOS sandboxes must be enabled for the organization;
otherwise the API answers `403` `FEATURE_NOT_ENABLED`
(thrown as `FeatureNotEnabledError`).

Find regions and their regional API endpoints with `daytona region list` (the CLI);
discover Mac models and prices with `macModels.catalog({ region: '<region>' })`.
To select a regional API endpoint, set `DAYTONA_V2_API_URL` before creating
the client. An API that does not serve the region answers `ConflictError`;
the SDK does not reroute.

**Parameters**:

- `image` _string_
- `options` _CreateMacosSandboxOptions = \{\}_

**Returns**:

- `Promise<Sandbox>`

#### currentApiKey()

```ts
currentApiKey(): Promise<ProjectApiKey>;
```

Describe the API key this client authenticates with: its name, masked
display parts, the project and organization it acts in, its permissions,
expiry and last use. The token itself is never returned.

**Returns**:

- `Promise<ProjectApiKey>`

#### delete()

```ts
delete(sandbox: Sandbox | string, options: LifecycleWaitOptions = {}): Promise<void>;
```

Delete and wait for completion; also cancels a queued or booting create.
Deleting the sandbox's image or snapshot right afterwards may still be
refused with 409 for a while; see `Sandbox.delete()`.

**Parameters**:

- `sandbox` _Sandbox \| string_
- `options` _LifecycleWaitOptions = \{\}_

**Returns**:

- `Promise<void>`

#### findByName()

```ts
findByName(name: string, options: FindByNameOptions = {}): Promise<readonly Sandbox[]>;
```

Find every live sandbox created with `{ name }`, across all matching pages.

Uses the exact `labels.name` value every `create*({ name })` stamps. Names
are not unique, so this is an array: a get-or-create caller takes `[0]`
when it is non-empty and calls `create(image, { name })` otherwise — and
because that create derives the same key as the first one, a lost race
between two such callers still yields one sandbox. Sandboxes that are
`deleted` or `deleting` are left out. The lookup goes through sandbox
search, where a new sandbox appears shortly after its create, and a
deployment without search answers `SearchNotConfiguredError` (501).

This all-matches lookup is the exception to the one-page list rule.
`region` selects a region the way it selects one for a create: a named
region returns only sandboxes in that region (sent as the search's
`region_ids` filter, alongside the selector a create sends; an unknown
region is the API's 400). Omitting it, a blank value or `'local'`
applies no region filter: every region is searched.

**Parameters**:

- `name` _string_
- `options` _FindByNameOptions = \{\}_

**Returns**:

- `Promise<readonly Sandbox[]>`

#### get()

```ts
get(id: string, options: SandboxConnectOptions = {}): Promise<Sandbox>;
```

Fetch a sandbox by id.

**Parameters**:

- `id` _string_
- `options` _SandboxConnectOptions = \{\}_

**Returns**:

- `Promise<Sandbox>`

#### getLimits()

```ts
getLimits(options: GetLimitsOptions = {}): Promise<OrganizationLimits>;
```

Return the organization's limits and current usage. An undefined `limit` means
unlimited, except on the deprecated sandbox and storage counts, whose limit is
not returned. With an API key the organization defaults to the key's own,
looked up once and cached; with `jwtToken` authentication pass
`organizationId`. The credential needs `read:limits`. Member counts
(`members`) are not included: they are served to signed-in members only.

**Parameters**:

- `options` _GetLimitsOptions = \{\}_

**Returns**:

- `Promise<OrganizationLimits>`

#### getProjectBudget()

```ts
getProjectBudget(): Promise<ProjectBudget>;
```

Return the monthly spend budget of the API key's project. An unset budget
has undefined limit and period fields. The key needs `read:spending`.
Spend is calculated at list price, before credits, and lags usage by
several minutes. While the project is over its budget, creating,
starting, resuming, restarting or forking a sandbox in it, reserving or
renewing a Mac, or starting a Dockerfile image build throws
`ProjectBudgetExceededError`.

**Returns**:

- `Promise<ProjectBudget>`

#### iter()

```ts
iter(options: ListSandboxesOptions = {}): AsyncIterable<Sandbox>;
```

Every sandbox, reading page by page. The total scales with the
organization's running quota plus up to ten times that in queued creates,
plus about a day of creates that timed out in the queue (they stay
listed as `error` until deleted): consume it as a stream rather than
collecting it whole.

**Parameters**:

- `options` _ListSandboxesOptions = \{\}_

**Returns**:

- `AsyncIterable<Sandbox>`

#### list()

```ts
list(options: ListSandboxesOptions = {}): Promise<ListResult<Sandbox>>;
```

List sandboxes as one page `{ items, nextCursor }`.

`cursor` and `limit` are the only options. One page, newest first, read
from `GET /sandboxes/search` (every region) and, on a deployment without
search, from `GET /sandboxes`. Where search serves the list it is
eventually consistent: a sandbox you just created may be missing until
the index catches up (`get` reads it at once). Walk further pages with
`iter` or the returned cursor.

Use `search` for filters, prefixes, resource bounds, and sorting.

**Parameters**:

- `options` _ListSandboxesOptions = \{\}_

**Returns**:

- `Promise<ListResult<Sandbox>>`

#### listAuditActions()

```ts
listAuditActions(): Promise<AuditActionList>;
```

Return the actions the audit log can record for each target type.

**Returns**:

- `Promise<AuditActionList>`

#### pause()

```ts
pause(sandbox: Sandbox | string, options: LifecycleWaitOptions = {}): Promise<void>;
```

**Parameters**:

- `sandbox` _Sandbox \| string_
- `options` _LifecycleWaitOptions = \{\}_

**Returns**:

- `Promise<void>`

#### restart()

```ts
restart(sandbox: Sandbox | string, options: WakeOptions = {}): Promise<void>;
```

Restart and wait until it is up again; the start waits for capacity up to `queueTimeoutSeconds` (see `Sandbox.restart`).

**Parameters**:

- `sandbox` _Sandbox \| string_
- `options` _WakeOptions = \{\}_

**Returns**:

- `Promise<void>`

#### resume()

```ts
resume(sandbox: Sandbox | string, options: WakeOptions = {}): Promise<void>;
```

Resume a paused sandbox with its saved memory and running processes.
Capacity refusals retry as `Sandbox.resume` describes, sharing
`timeoutSeconds` with readiness (0 leaves both unlimited); the accepted
resume waits for capacity up to `queueTimeoutSeconds`.

**Parameters**:

- `sandbox` _Sandbox \| string_
- `options` _WakeOptions = \{\}_

**Returns**:

- `Promise<void>`

#### search()

```ts
search(options: SearchSandboxesOptions = {}): Promise<SearchResult<Sandbox>>;
```

Search sandboxes across every region (`GET /sandboxes/search`).

Every option is optional and they combine as AND; an omitted option is
no filter, while an empty `states` / `sandboxClass` / `region` array or
empty `labels` is refused (`BadRequestError`) rather than read as no
filter. `q` is free text
matched word by word: a sandbox matches when any word of `q` is a word of
its name or image reference (whole words, no prefix matching), and a `q`
shaped like a sandbox id also matches that sandbox. Results follow
`sort` / `order` only, never relevance. `namePrefix`/`idPrefix` select prefixes.
`states`, `sandboxClass`, and `region` accept a single value or a list
(any-of); a `region` that contains other regions (a geo group, or `earth`)
matches every region inside it. States use public names such as `started`; `creating` matches
pending or assigned sandboxes, and `error` matches failed or lost sandboxes.
`unknown` is not searchable. `labels` is a containment match; the
`min*`/`max*` bounds are inclusive, the `*StartAt` timestamp bounds are
inclusive and the `*EndAt` bounds are exclusive, timestamps as RFC 3339
timestamps without a leap second (year 0001-9999, a real calendar date) or
`Date` objects in those years (a `Date` is serialized in UTC — a whole day is
`createdStartAt` that day and `createdEndAt` the next). `sort` defaults to `created_at` and
`order` to `desc`; `limit` must be an integer from 1 to 200, else
`BadRequestError` before any request. Resolves to a
`SearchResult` whose `items` are the same `Sandbox` handles
`list` returns.

Consistency: search is **eventually consistent**. A create,
update or delete may not appear immediately, so a sandbox you just
created may not be in the result yet — use `get` for
read-your-writes. Results span every region.

Cursor: `nextCursor` is opaque and bound to the exact filter and sort that
produced it — presenting it with a different filter or sort is a 400, never
a silent reset. Paging is best-effort under concurrent mutation: a sandbox
whose sort field (`name`,
`memory_mib`, `updated_at`, ...) changes between two page fetches can appear on
both pages or on neither, and creates or deletes mid-walk shift later pages.

Errors: 400 (`BadRequestError`) for a malformed or mismatched cursor,
an unknown `states`/`sandboxClass`/`sort` value or region, a non-object `labels` or one
with an empty key, or a `min` above its `max`; 501 (`SearchNotConfiguredError` with
`code === 'SEARCH_NOT_CONFIGURED'`) when search is not configured;
503 (`SearchUnavailableError` with `code === 'SEARCH_UNAVAILABLE'`)
when search is unavailable. The error body is the unified envelope
`{ code, message, source, trace_id }` — the class is dispatched from
`(source, code)`. On 501 callers may fall back to `list`, which
reads the plain list route on a deployment without search — without
search options: `list()` takes only `cursor` and `limit`, so the fallback
returns every sandbox unfiltered.

**Parameters**:

- `options` _SearchSandboxesOptions = \{\}_

**Returns**:

- `Promise<SearchResult<Sandbox>>`

#### searchIter()

```ts
searchIter(options: SearchSandboxesOptions = {}): AsyncIterable<Sandbox>;
```

Every sandbox `search` matches, walking its pages one by one.

Takes `search`'s options (`limit` is the page size; `cursor` starts
the walk at that page) and reads one page per step, only as far as the
caller iterates. Pages are retried and resumed as `iter`'s are: a
transient failure is read again, up to three reads, and the error that
ends the walk carries `pageCursor`; `searchIter({ ...options, cursor:
error.pageCursor })` resumes with that page. A next cursor already seen
ends the walk. Search is eventually consistent (see `search`).

**Parameters**:

- `options` _SearchSandboxesOptions = \{\}_

**Returns**:

- `AsyncIterable<Sandbox>`

#### start()

```ts
start(sandbox: Sandbox | string, options: WakeOptions = {}): Promise<void>;
```

Submit a cold-start request without a preliminary read, then wait for started.
Discards paused memory; use `resume()` to preserve it. The API decides
whether running or transitioning sandboxes can start; typed refusals propagate.
HTTP 503 and 429 except `LIMIT_EXCEEDED` retry as `Sandbox.start`
describes; only refused attempts and pauses reduce readiness (0 is unlimited).
The accepted start waits for capacity up to `queueTimeoutSeconds` and
throws `QueueTimeoutError` when none was found in time, as
`Sandbox.start` describes.

**Parameters**:

- `sandbox` _Sandbox \| string_
- `options` _WakeOptions = \{\}_

**Returns**:

- `Promise<void>`

#### stop()

```ts
stop(sandbox: Sandbox | string, options: LifecycleWaitOptions = {}): Promise<void>;
```

Stop and wait for `stopped`; also cancels a pending start, resume or restart (see `Sandbox.stop`).

**Parameters**:

- `sandbox` _Sandbox \| string_
- `options` _LifecycleWaitOptions = \{\}_

**Returns**:

- `Promise<void>`

***

## DaytonaV0Client

```ts
type DaytonaV0Client = InstanceType<V0ModuleTypes['RootOnlyClientV0']>
```

The v0 SDK's own `Daytona` instance type: what `daytona.v0` returns. The
bundle exports the class under the private `RootOnlyClientV0`, read only here
because SDK 2.x builds a v0 client only through the root.

***

## DaytonaConfig

```ts
type DaytonaConfig = {
  /** Both namespaces. `undefined` or `null` read `DAYTONA_API_KEY` (unless `jwtToken` is set). */
  readonly apiKey?: string | null
  /** Both namespaces. `undefined` or `null` read `DAYTONA_JWT_TOKEN` (unless `apiKey` is set). */
  readonly jwtToken?: string | null
  /** v0 only: scopes a JWT to an organization. `null` is unset. */
  readonly organizationId?: string | null
  /**
   * The v0 client's default region (`v2` takes a per-create `region`).
   * @deprecated Applies only to the v0 namespace. Pass `target` per v0 sandbox
   * create (`d.v0.create({ target })`) or `regionId` per v0 snapshot create
   * instead. Setting it still works and emits a runtime deprecation warning;
   * `null` is unset and emits none.
   */
  readonly target?: string | null
  /** v2 only: scopes a JWT to a project. `undefined` or `null` read `DAYTONA_PROJECT_ID`. */
  readonly projectId?: string | null
  /**
   * v2 only: the total time one ordinary request may take, in seconds
   * (default 60; `0`, or a value above 2,147,483.647 (about 24.8 days), means
   * no limit). Waits and long polls use their own budget,
   * streams are bounded only until their response headers arrive, and file
   * transfers have no total bound but fail once no bytes move for this long
   * (with `0`, transfers are not bounded at all). `undefined` or `null` keep
   * the default.
   */
  readonly requestTimeoutSeconds?: number | null
  /**
   * v2 only: the cap on a response body the SDK holds in memory whole, in
   * bytes (an integer up to `Number.MAX_SAFE_INTEGER`; `undefined` or `null` keep the 1 GiB default, `0` means no limit, and any other value (negative, fractional, boolean, string, too large) is a `BadRequestError`). See the v2
   * `DaytonaConfig.maxResponseBytes`.
   */
  readonly maxResponseBytes?: number | null
  /** Both namespaces. `undefined` or `null` read `DAYTONA_OTEL_ENABLED` (default off). */
  readonly otelEnabled?: boolean | null
  /**
   * v2 only. `undefined` or `null`: the SDK resolves it in Node; a bundled
   * browser app with `otelEnabled` must pass it.
   */
  readonly otelApi?: OtelApiLike | null
  /**
   * v0 only: the absolute path of a directory the v0 client also loads the
   * OpenTelemetry packages from when `otelEnabled` is on, as if a file in it
   * required them (its `node_modules`, then those of its parent directories).
   * The v0 client looks where the SDK is installed first, then here, then
   * from the app's entry script (the file passed to `node`: its directory's
   * `node_modules` and those of its parents); the process working directory
   * is never a location of its own. So a bundle started directly with `node`
   * finds packages installed next to it, or in a parent directory, whatever
   * directory it is started from. Set this, for example to
   * `import.meta.dirname` (`__dirname` in CommonJS), when the app is bundled
   * without keeping the SDK's location and is started by a launcher whose
   * own entry script lives elsewhere (a function runtime, a process manager). Read only from this object, never from the environment. A
   * relative path is a `BadRequestError` when `d.v0` is built. `undefined` or
   * `null` is unset.
   */
  readonly otelPackagesDir?: string | null
  /** v2 only (v0 at the pinned release has no pool-size setting). `undefined` or `null` keep the default. */
  readonly connectionPoolMaxsize?: number | null
  /**
   * v2 only: share the sandbox-state events hub with matching clients
   * (default `true`). `null` keeps the default, unlike Python's
   * `shared_hub=None`, which gives a private hub.
   */
  readonly sharedHub?: boolean | null
  /**
   * v2 only: sandbox-state events hub settings (`SandboxEventsConfig` from
   * `@daytona/sdk/v2`). `undefined` or `null` use the defaults.
   */
  readonly events?: SandboxEventsConfig | null
}
```

Configuration shared by both namespaces. Routing per field (also
`ROOT_CONFIG_ROUTING`): `apiKey`, `jwtToken`, `otelEnabled` reach v0 and v2;
`organizationId`, `otelPackagesDir` and the deprecated `target` are v0-only; `projectId`,
`requestTimeoutSeconds`, `maxResponseBytes`, `otelApi`,
`connectionPoolMaxsize`, `sharedHub` and `events` are v2-only.

`new Daytona(config)` copies the fields: changing the object afterwards has
no effect on the client. An unknown field is a `BadRequestError`, and a
renamed one names its replacement (`requestTimeout` → `requestTimeoutSeconds`).
A top-level `null` field reads as `undefined` (unset); each field says what
that means (`sharedHub: null` keeps the default `true`). Inside `events`,
`null` means what the v2 `SandboxEventsConfig` says per field:
`enabled: null` keeps the default `true`, while
`reconcileIntervalSeconds: null` disables the timer.
There is no API URL field: `DAYTONA_V2_API_URL` (a regional endpoint or a test environment)
selects the v2 endpoint; `DAYTONA_API_URL` belongs to the 0.x SDK: SDK 2.x
never routes with it and only warns once when it names a non-Cloud URL.

**Properties**:

- `apiKey?` _string \| null_ - Both namespaces. `undefined` or `null` read `DAYTONA_API_KEY` (unless `jwtToken` is set).
- `jwtToken?` _string \| null_ - Both namespaces. `undefined` or `null` read `DAYTONA_JWT_TOKEN` (unless `apiKey` is set).
- `organizationId?` _string \| null_ - v0 only: scopes a JWT to an organization. `null` is unset.
- `target?` _string \| null_ - The v0 client's default region (`v2` takes a per-create `region`).
- `projectId?` _string \| null_ - v2 only: scopes a JWT to a project. `undefined` or `null` read `DAYTONA_PROJECT_ID`.
- `requestTimeoutSeconds?` _number \| null_ - v2 only: the total time one ordinary request may take, in seconds
  (default 60; `0`, or a value above 2,147,483.647 (about 24.8 days), means
  no limit). Waits and long polls use their own budget,
  streams are bounded only until their response headers arrive, and file
  transfers have no total bound but fail once no bytes move for this long
  (with `0`, transfers are not bounded at all). `undefined` or `null` keep
  the default.
- `maxResponseBytes?` _number \| null_ - v2 only: the cap on a response body the SDK holds in memory whole, in
  bytes (an integer up to `Number.MAX_SAFE_INTEGER`; `undefined` or `null` keep the 1 GiB default, `0` means no limit, and any other value (negative, fractional, boolean, string, too large) is a `BadRequestError`). See the v2
  `DaytonaConfig.maxResponseBytes`.
- `otelEnabled?` _boolean \| null_ - Both namespaces. `undefined` or `null` read `DAYTONA_OTEL_ENABLED` (default off).
- `otelApi?` _OtelApiLike \| null_ - v2 only. `undefined` or `null`: the SDK resolves it in Node; a bundled
  browser app with `otelEnabled` must pass it.
- `otelPackagesDir?` _string \| null_ - v0 only: the absolute path of a directory the v0 client also loads the
  OpenTelemetry packages from when `otelEnabled` is on, as if a file in it
  required them (its `node_modules`, then those of its parent directories).
  The v0 client looks where the SDK is installed first, then here, then
  from the app's entry script (the file passed to `node`: its directory's
  `node_modules` and those of its parents); the process working directory
  is never a location of its own. So a bundle started directly with `node`
  finds packages installed next to it, or in a parent directory, whatever
  directory it is started from. Set this, for example to
  `import.meta.dirname` (`__dirname` in CommonJS), when the app is bundled
  without keeping the SDK's location and is started by a launcher whose
  own entry script lives elsewhere (a function runtime, a process manager). Read only from this object, never from the environment. A
  relative path is a `BadRequestError` when `d.v0` is built. `undefined` or
  `null` is unset.
- `connectionPoolMaxsize?` _number \| null_ - v2 only (v0 at the pinned release has no pool-size setting). `undefined` or `null` keep the default.
- `sharedHub?` _boolean \| null_ - v2 only: share the sandbox-state events hub with matching clients
  (default `true`). `null` keeps the default, unlike Python's
  `shared_hub=None`, which gives a private hub.
- `events?` _SandboxEventsConfig \| null_ - v2 only: sandbox-state events hub settings (`SandboxEventsConfig` from
  `@daytona/sdk/v2`). `undefined` or `null` use the defaults.

***

## OtelApiLike

Structural subset of `@opentelemetry/api` the SDK uses. Pass your app's
`import * as otel from '@opentelemetry/api'` as `otelApi` to skip the SDK's
own module resolution (required in bundled browser apps).

**Properties**:

- `trace` _\{ getTracer(name: string, version: string): OtelTracerLike; setSpan(context: OtelContextLike, span: OtelSpanLike): OtelContextLike \}_
- `context` _\{ active(): OtelContextLike \}_
- `propagation` _\{ inject(context: OtelContextLike, carrier: OtelCarrier): void \}_
- `SpanKind` _\{ readonly CLIENT: number \}_
- `SpanStatusCode` _\{ readonly OK: number; readonly ERROR: number \}_

***

## RegistryKind

```ts
type RegistryKind = (typeof REGISTRY_KINDS)[number] | 'unknown'
```

How a registry credential authenticates; `unknown` for a kind this release does not know (see `rawKind`).

***

## Resources

Sandbox resources; CPU is cores (1 core = 2 vCPUs), memory and disk are MiB.
`cpu`/`memoryMib`/`diskMib` are the request: what is reserved and
billed as a floor. `cpuMax`/`memoryMaxMib`/`diskMaxMib` are the limits, the
system cap when omitted: the sandbox boots with `cpuMax * 2` vCPUs. Linux memory
can start smaller and grow on demand up to `memoryMaxMib` (see
`CreateSandboxOptions`, "Visible resources"). A GPU sandbox holds all its
memory from boot; `memoryMaxMib`, when given, equals `memoryMib`.
Set each limit equal to its request for a fixed shape. Requests below the platform minimums are
raised to them, so a fixed shape below a minimum is refused. MiB values
are integers from 1 to 2147483647.

**Properties**:

- `cpu?` _number_ - CPU request in cores (1 core = 2 vCPUs), fractional allowed.
- `cpuMax?` _number_ - CPU limit in cores, a multiple of 0.5: the sandbox boots `cpuMax * 2` vCPUs.
- `memoryMib?` _number_ - Memory request in integer MiB.
- `memoryMaxMib?` _number_ - Memory limit in integer MiB.
- `diskMib?` _number_ - Scratch disk request in integer MiB.
- `diskMaxMib?` _number_ - Scratch disk limit in integer MiB.
- `memory?` _number_
- `memoryMax?` _number_
- `disk?` _number_
- `diskMax?` _number_

***

## JsonValue

```ts
type JsonValue = string | number | boolean | null | readonly JsonValue[] | { readonly [key: string]: JsonValue }
```

***

## SnapshotKind

```ts
type SnapshotKind = (typeof API_SNAPSHOT_KINDS)[number] | 'unknown'
```

***

## SnapshotClass

```ts
type SnapshotClass = 'linux' | 'unknown'
```

***

## SnapshotRef

**Properties**:

- `id` _string_
- `name?` _string_

***

## CreateRequestBaseOptions

**Properties**:

- `name?` _string_
- `labels?` _Readonly\<Record\<string, string\>\>_
- `ports?` _readonly PortMapping\[\]_
- `lifecyclePolicy?` _LifecyclePolicyOptions \| null_ - `null` is accepted and means "no policy", exactly like omitting the key —
  a JSON config round-trip produces it, and the Python SDK's `None` (the same
  argument in the same position) already reads that way.
- `region?` _string_ - Region selector for this create request.
- `waitSeconds?` _number_ - Shared capacity-admission/readiness budget in seconds (default 60).
  `0` disables retries and readiness; above the timer maximum is unlimited.
  Only refused attempts, retry pauses and the reported server hold reduce
  readiness, not the accepted POST's duration.
- `createTimeoutSeconds?` _number_ - How long, in seconds, the platform keeps trying to place and boot the
  sandbox before it fails the create: `-1` for the deployment's maximum.
  Omitted, the server's default applies: the organization's default queue
  timeout when one is set, otherwise one day (86400). An accepted
  create may wait queued for capacity (a `queued` status is normal); there
  is no queue position or estimate. A short value (for example 10 to 30) is
  the fail-fast choice for a caller that tries another region next.

  A create never placed in time throws `QueueTimeoutError`
  (`reason: 'queue_timed_out'`); one placed but not booted in time throws
  `SandboxTerminalStateError` with `reason: 'boot_timed_out'`. Either way
  the sandbox stays readable as `error` until deleted. A retry with the same
  `idempotencyKey` within one hour returns that same failed sandbox (and
  throws again): retry with a new key, or delete it first. `delete()`
  cancels a create that is still queued or booting; closing the client or
  timing out the client's wait (`waitSeconds`) never does.
- `autoDelete?` _boolean_ - Delete on disposal only when explicitly enabled; default false.
- `idempotencyKey?` _string_ - Identifies this create to the server: a second `create()` with the same
  key and request (in the same project and API endpoint) returns the
  sandbox the first one made instead
  of a new one, so a create whose response was lost can be retried safely.
  Reusing a key with changed parameters can return `ConflictError`.
  Reuse the same parameters when retrying and use a fresh key for a
  different sandbox. A retried create returns
  no fresh access token; the project API key manages the sandbox as usual.
  When omitted the SDK mints a random key per call and reports it on
  `SandboxCreateRequestTimeoutError` / `SandboxCreateConnectionError`
  if the request itself fails before the server answers. The key is sent
  verbatim; the server rejects a blank key, a key longer than 256 characters,
  or one with characters outside printable ASCII with `400 BAD_REQUEST` (it
  travels as an HTTP header).

***

## CreateSandboxOptions

Options for `Daytona.create`.

**Visible resources.** A sandbox boots with its CPU limit,
`resources.cpuMax * 2` vCPUs (the deployment cap when omitted), so `nproc`
reports that, not the guaranteed `cpu`. Tools that size themselves
from the CPU count (`pytest -n auto`, `make -j$(nproc)`) start one worker
per visible CPU; pass an explicit worker count when you need the guarantee
instead of the limit. Memory can instead start small and grow on demand up
to `memoryMaxMib` (the deployment cap when omitted): `/proc/meminfo` and
`free` then show the memory present now
(about the guaranteed `memoryMib` plus some headroom at first), not the limit,
while `sandbox.metrics()` reports the limit as the total. Programs that
size themselves from total memory at startup (a JVM's default heap, for
example) see the smaller figure; size them explicitly.

**Properties**:

- `name?` _string_
- `labels?` _Readonly\<Record\<string, string\>\>_
- `ports?` _readonly PortMapping\[\]_
- `lifecyclePolicy?` _LifecyclePolicyOptions \| null_ - `null` is accepted and means "no policy", exactly like omitting the key —
  a JSON config round-trip produces it, and the Python SDK's `None` (the same
  argument in the same position) already reads that way.
- `region?` _string_ - Region selector for this create request.
- `waitSeconds?` _number_ - Shared capacity-admission/readiness budget in seconds (default 60).
  `0` disables retries and readiness; above the timer maximum is unlimited.
  Only refused attempts, retry pauses and the reported server hold reduce
  readiness, not the accepted POST's duration.
- `createTimeoutSeconds?` _number_ - How long, in seconds, the platform keeps trying to place and boot the
  sandbox before it fails the create: `-1` for the deployment's maximum.
  Omitted, the server's default applies: the organization's default queue
  timeout when one is set, otherwise one day (86400). An accepted
  create may wait queued for capacity (a `queued` status is normal); there
  is no queue position or estimate. A short value (for example 10 to 30) is
  the fail-fast choice for a caller that tries another region next.

  A create never placed in time throws `QueueTimeoutError`
  (`reason: 'queue_timed_out'`); one placed but not booted in time throws
  `SandboxTerminalStateError` with `reason: 'boot_timed_out'`. Either way
  the sandbox stays readable as `error` until deleted. A retry with the same
  `idempotencyKey` within one hour returns that same failed sandbox (and
  throws again): retry with a new key, or delete it first. `delete()`
  cancels a create that is still queued or booting; closing the client or
  timing out the client's wait (`waitSeconds`) never does.
- `autoDelete?` _boolean_ - Delete on disposal only when explicitly enabled; default false.
- `idempotencyKey?` _string_ - Identifies this create to the server: a second `create()` with the same
  key and request (in the same project and API endpoint) returns the
  sandbox the first one made instead
  of a new one, so a create whose response was lost can be retried safely.
  Reusing a key with changed parameters can return `ConflictError`.
  Reuse the same parameters when retrying and use a fresh key for a
  different sandbox. A retried create returns
  no fresh access token; the project API key manages the sandbox as usual.
  When omitted the SDK mints a random key per call and reports it on
  `SandboxCreateRequestTimeoutError` / `SandboxCreateConnectionError`
  if the request itself fails before the server answers. The key is sent
  verbatim; the server rejects a blank key, a key longer than 256 characters,
  or one with characters outside printable ASCII with `400 BAD_REQUEST` (it
  travels as an HTTP header).
- `persistent?` _boolean_ - Preserve disk across stop/start and memory and processes across pause/resume.
  Linux stop, start, pause, resume and fork require persistence.
  Persistent Linux creation accepts volumes, but attached volumes prevent
  pause and fork (409). Forks inherit persistence. When neither a per-create
  policy nor a project lifecycle default overrides it, the platform lifetime
  timeout pauses after 300 seconds instead of deleting.
  Omitted or null uses the server default (false).
- `kvm?` _boolean_ - Create the sandbox with nested virtualization: it boots with `/dev/kvm`,
  so it can run virtual machines of its own (an Android emulator, a nested
  hypervisor). Omitted or null uses the server default (false). The
  organization must have kvm sandboxes enabled; otherwise the create
  rejects with `FeatureNotEnabledError` (403 `FEATURE_NOT_ENABLED`). A kvm
  sandbox cannot be persistent and cannot have volumes, project secrets, a
  desktop or a network policy; the API rejects such a create with
  `BadRequestError`. `sandbox.kvm` reports the setting.
- `desktop?` _DesktopConfig_ - Provision a Linux desktop (`DesktopConfig`); `{}` asks for the
  server's default, XFCE at 1280x720. Whether desktop creates are available
  depends on the deployment: where they are not, the create rejects with
  `FeatureNotEnabledError` (403 `FEATURE_NOT_ENABLED`). The sandbox's limits
  (`resources.cpuMax` / `resources.memoryMaxMib`, or their defaults) must be at
  least 1 core and 2048 MiB for XFCE, 2 cores and 8192 MiB for GNOME; lower limits
  reject with `BadRequestError`.
- `volumes?` _readonly VolumeMount\[\]_
- `env?` _Readonly\<Record\<string, string\>\>_ - Environment variables, readable by any code in the sandbox: pass credentials
  for HTTPS APIs as `secrets` instead, which reach only HTTPS requests to each
  secret's allowed domains and never enter the sandbox.
- `resources?` _Resources_
- `cpuArch?` _CpuArch_
- `cpuType?` _string_
- `secrets?` _readonly (string \| SandboxSecretAttachment)\[\]_
- `spot?` _boolean_
- `user?` _string_
- `networkPolicy?` _NetworkPolicyInput \| null_

***

## LifecycleAction

```ts
type LifecycleAction = 'stop' | 'pause' | 'delete'
```

The action a lifecycle trigger fires: `onTimeout` / `onIdleTimeout`.

`delete` is available for every sandbox; `stop` requires persistence and
is unavailable on GPU sandboxes. `pause` requires a persistent Linux sandbox.

***

## CreateSandboxFromSnapshotOptions

**Properties**:

- `name?` _string_
- `labels?` _Readonly\<Record\<string, string\>\>_
- `ports?` _readonly PortMapping\[\]_
- `lifecyclePolicy?` _LifecyclePolicyOptions \| null_ - `null` is accepted and means "no policy", exactly like omitting the key —
  a JSON config round-trip produces it, and the Python SDK's `None` (the same
  argument in the same position) already reads that way.
- `region?` _string_ - Region selector for this create request.
- `waitSeconds?` _number_ - Shared capacity-admission/readiness budget in seconds (default 60).
  `0` disables retries and readiness; above the timer maximum is unlimited.
  Only refused attempts, retry pauses and the reported server hold reduce
  readiness, not the accepted POST's duration.
- `createTimeoutSeconds?` _number_ - How long, in seconds, the platform keeps trying to place and boot the
  sandbox before it fails the create: `-1` for the deployment's maximum.
  Omitted, the server's default applies: the organization's default queue
  timeout when one is set, otherwise one day (86400). An accepted
  create may wait queued for capacity (a `queued` status is normal); there
  is no queue position or estimate. A short value (for example 10 to 30) is
  the fail-fast choice for a caller that tries another region next.

  A create never placed in time throws `QueueTimeoutError`
  (`reason: 'queue_timed_out'`); one placed but not booted in time throws
  `SandboxTerminalStateError` with `reason: 'boot_timed_out'`. Either way
  the sandbox stays readable as `error` until deleted. A retry with the same
  `idempotencyKey` within one hour returns that same failed sandbox (and
  throws again): retry with a new key, or delete it first. `delete()`
  cancels a create that is still queued or booting; closing the client or
  timing out the client's wait (`waitSeconds`) never does.
- `autoDelete?` _boolean_ - Delete on disposal only when explicitly enabled; default false.
- `idempotencyKey?` _string_ - Identifies this create to the server: a second `create()` with the same
  key and request (in the same project and API endpoint) returns the
  sandbox the first one made instead
  of a new one, so a create whose response was lost can be retried safely.
  Reusing a key with changed parameters can return `ConflictError`.
  Reuse the same parameters when retrying and use a fresh key for a
  different sandbox. A retried create returns
  no fresh access token; the project API key manages the sandbox as usual.
  When omitted the SDK mints a random key per call and reports it on
  `SandboxCreateRequestTimeoutError` / `SandboxCreateConnectionError`
  if the request itself fails before the server answers. The key is sent
  verbatim; the server rejects a blank key, a key longer than 256 characters,
  or one with characters outside printable ASCII with `400 BAD_REQUEST` (it
  travels as an HTTP header).

***

## LifecyclePolicyOptions

Per-sandbox lifecycle policy: a wall-clock timeout and an idle timeout, each
paired with the action it fires.

`timeoutSeconds` (`>= 1`, never disabled) fires `onTimeout` after that many seconds
after create, after an `updateLifecyclePolicy()` that supplies it, and again after
every accepted transition to running (start or resume) — the full budget
re-arms each time. Omitted `onTimeout` uses the server's default for the
sandbox class and persistence.

`idleExpirySeconds` is opt-in and fires `onIdleTimeout` after that many seconds
without activity; `DISABLED` clears it. `onIdleTimeout` has no default —
arming `idleExpirySeconds` from nothing requires it.

At Linux create, each field you omit is inherited first from the project's
lifecycle defaults (set in the dashboard's project settings), then — for
`timeoutSeconds` only — from the platform default timeout when enabled.
macOS uses platform defaults, not project lifecycle defaults.
An action follows its own interval: a
`timeoutSeconds` you pass without `onTimeout` gets the class default, not the
project's action. Pass `DISABLED` as `idleExpirySeconds` to opt out of an
inherited idle timeout. Project defaults apply to new sandboxes only;
`updateLifecyclePolicy()` never consults them.

Rejected before posting when inapplicable to the sandbox class: see
`LifecycleAction` for the supported actions, and `wakeOnRequest: true`
outside a persistent Linux sandbox.

A deadline is the earliest time its action runs, not an exact time: the
platform acts on it shortly after it passes, so a sandbox can still be
running for some seconds after `timeoutAt` / `idleTimeoutAt`.

**Properties**:

- `wakeOnRequest?` _boolean_ - Start a stopped or resume a paused sandbox on authenticated toolbox, SSH and private-preview
  requests.
  `true` requires a persistent Linux sandbox and is rejected locally
  otherwise; `false` is always accepted.
- `timeoutSeconds?` _number_
- `onTimeout?` _LifecycleAction_
- `idleExpirySeconds?` _number_
- `onIdleTimeout?` _LifecycleAction_

***

## SandboxConnectOptions

**Properties**:

- `toolboxUrl?` _string_ - Toolbox URL already scoped to this sandbox.
  The SDK sends this sandbox's toolbox credential there (the API key, a
  project token, or a minted sandbox token), so pass only a URL you trust —
  never one read from stored or user-supplied data. Omit it to use the URL
  the API returns. It must be an absolute `http` / `https` URL with a host,
  an optional port up to 65535 and no query or fragment; a `{sandboxId}` or
  `{sandbox_id}` placeholder may appear only in its path. Whitespace and
  control characters are refused anywhere, and the host must be an IPv6
  literal or a name of ASCII letters, digits, `-._~!$&'()*+,;=` and
  non-ASCII characters. The URL is checked before any request.
- `accessToken?` _string_ - Token override for this sandbox's toolbox requests. A caller-supplied token is
  used verbatim and never silently replaced: its expiry surfaces as a 401.
  Without one, a handle with an API key or a JWT client's project token mints and refreshes
  short-lived sandbox access tokens transparently.
- `autoDelete?` _boolean_ - Auto-delete when disposed with `await using`; defaults to false.

***

## ListResult

**Properties**:

- `items` _readonly T\[\]_
- `nextCursor?` _string_

***

## NetworkPolicyInput

**Properties**:

- `blockAll?` _boolean \| null_
- `allowCidrs?` _readonly string\[\]_
- `allowDomains?` _readonly string\[\] \| null_
- `outboundProxy?` _OutboundProxyInput \| null_ - Sends web egress through a forward proxy. `null` sends an explicit "not proxied".
- `passthroughDomains?` _readonly string\[\]_ - Entries of `allowDomains` whose TCP 443 connections are relayed by SNI
  without TLS termination: HTTP is not inspected there, and secrets are
  never substituted on them. Omitted or empty terminates every allowed
  domain. The API checks that each entry is in `allowDomains` and overlaps
  no attached secret's allowed domains.

***

## NetworkPolicy

**Properties**:

- `version` _number_
- `blockAll` _boolean_
- `allowCidrs` _readonly string\[\]_
- `allowDomains?` _readonly string\[\]_
- `outboundProxy?` _OutboundProxy_ - Absent when egress is not proxied.
- `passthroughDomains?` _readonly string\[\]_ - Allowed domains relayed without TLS termination; empty when every allowed
  domain is terminated. Policies the SDK reads always carry it.

***

## NetworkPolicyInfo

**Properties**:

- `desired?` _NetworkPolicy_
- `desiredRevision` _number_
- `etag` _string_
- `applied?` _NetworkPolicy_
- `appliedRevision?` _number_
- `appliedStartId?` _string_
- `status?` _string_
- `error?` _string_

***

## CpuArch

```ts
type CpuArch = 'amd64' | 'arm64'
```

***

## AuditActionList

**Properties**:

- `targets` _readonly AuditActionGroup\[\]_

***

## AuditActionGroup

**Properties**:

- `targetType` _string_
- `actions` _readonly string\[\]_

***

## ProjectApiKey

**Properties**:

- `id` _string_
- `name` _string_
- `projectId` _string_
- `projectPermissions` _readonly string\[\]_
- `createdAt` _string_
- `createdBy?` _string_
- `expiresAt?` _string_
- `lastUsedAt?` _string_
- `revokedAt?` _string_
- `keyPrefix?` _string_
- `keySuffix?` _string_
- `serviceAccountId?` _string_
- `serviceAccountName?` _string_
- `context` _ProjectApiKeyContext_

***

## ProjectApiKeyContext

**Properties**:

- `orgId` _string_
- `orgName` _string_
- `projectName` _string_

***

## UsageLimit

**Properties**:

- `limit?` _number_
- `usage` _number_

***

## SandboxLimits

**Properties**:

- `concurrent` _UsageLimit_ - Sandboxes holding a concurrent slot: running ones and admitted ones still starting (queued or pending included).
- `queued?` _UsageLimit_ - Work waiting for admission without holding a concurrent slot (creates and wakes waiting
  for capacity). Never also counted in `concurrent`, so the two are never summed. `limit` is
  `undefined` while queued work has no limit of its own. Absent when the server does not report it.
- `total` _UsageLimit_

***

## ImageBuildLimits

**Properties**:

- `concurrent` _UsageLimit_

***

## StorageLimits

**Properties**:

- `volumes` _UsageLimit_
- `images` _UsageLimit_
- `snapshots` _UsageLimit_

***

## SandboxResourceLimits

Per-sandbox maximums for Linux sandboxes: `maxCores` in cores and `maxMemoryMib` in MiB.

**Properties**:

- `maxCores` _number_
- `maxMemoryMib` _number_

***

## MemberLimits

**Properties**:

- `limit?` _number_
- `usage` _number_
- `pendingInvitations` _number_

***

## ProjectBudget

**Properties**:

- `monthlyLimitCents?` _number_
- `periodStartDate?` _string_
- `spentCents?` _number_
- `createdAt?` _string_
- `updatedAt?` _string_
- `evaluatedAt?` _string_
- `exceededAt?` _string_
- `stopAt?` _string_

***

## OrganizationLimits

**Properties**:

- `sandboxes` _SandboxLimits_
- `imageBuilds` _ImageBuildLimits_
- `storage` _StorageLimits_
- `secretsPerProject` _UsageLimit_
- `apiKeysPerProject` _UsageLimit_
- `apiKeysPerOrganization` _UsageLimit_
- `sandboxResources?` _SandboxResourceLimits_
- `macReservations?` _UsageLimit_ - Mac reservations the organization holds: pending, active or ending. Renewals do not count again.
- `members?` _MemberLimits_

***

## ListSandboxesOptions

One page of `Daytona.list()`; filtering belongs to `search()`.

**Properties**:

- `cursor?` _string_
- `limit?` _number_

***

## LifecycleWaitOptions

**Properties**:

- `timeoutSeconds?` _number_ - Wait budget in seconds; default 60; `0`, or a value above about 24.8 days,
  leaves retries and readiness without a deadline. For start/resume only
  refused attempts and retry pauses reduce readiness, not the accepted POST.

***

## WakeOptions

Options of `start()`, `resume()` and `restart()`: the wait budget plus the server-side queue wait.

**Properties**:

- `timeoutSeconds?` _number_ - Wait budget in seconds; default 60; `0`, or a value above about 24.8 days,
  leaves retries and readiness without a deadline. For start/resume only
  refused attempts and retry pauses reduce readiness, not the accepted POST.
- `queueTimeoutSeconds?` _number_ - How long, in seconds, the platform keeps the start waiting for capacity
  before it gives up: `-1` for the deployment's maximum, otherwise 1 to
  86400. Omitted, the server's default applies (one day, capped by the
  deployment). When it passes, the call throws `QueueTimeoutError` and the
  sandbox is back at rest (`stopped`, or `paused` for a resume) with its
  data intact. A short value (for example 10 to 30) is the fail-fast choice
  for a caller that tries another region next. Independent of
  `timeoutSeconds`, the client's own wait.

***

## CreateFromBuildOptions

**Properties**:

- `name?` _string_
- `labels?` _Readonly\<Record\<string, string\>\>_
- `ports?` _readonly PortMapping\[\]_
- `lifecyclePolicy?` _LifecyclePolicyOptions \| null_ - `null` is accepted and means "no policy", exactly like omitting the key —
  a JSON config round-trip produces it, and the Python SDK's `None` (the same
  argument in the same position) already reads that way.
- `region?` _string_ - Region selector for this create request.
- `waitSeconds?` _number_ - Shared capacity-admission/readiness budget in seconds (default 60).
  `0` disables retries and readiness; above the timer maximum is unlimited.
  Only refused attempts, retry pauses and the reported server hold reduce
  readiness, not the accepted POST's duration.
- `createTimeoutSeconds?` _number_ - How long, in seconds, the platform keeps trying to place and boot the
  sandbox before it fails the create: `-1` for the deployment's maximum.
  Omitted, the server's default applies: the organization's default queue
  timeout when one is set, otherwise one day (86400). An accepted
  create may wait queued for capacity (a `queued` status is normal); there
  is no queue position or estimate. A short value (for example 10 to 30) is
  the fail-fast choice for a caller that tries another region next.

  A create never placed in time throws `QueueTimeoutError`
  (`reason: 'queue_timed_out'`); one placed but not booted in time throws
  `SandboxTerminalStateError` with `reason: 'boot_timed_out'`. Either way
  the sandbox stays readable as `error` until deleted. A retry with the same
  `idempotencyKey` within one hour returns that same failed sandbox (and
  throws again): retry with a new key, or delete it first. `delete()`
  cancels a create that is still queued or booting; closing the client or
  timing out the client's wait (`waitSeconds`) never does.
- `autoDelete?` _boolean_ - Delete on disposal only when explicitly enabled; default false.
- `idempotencyKey?` _string_ - Identifies this create to the server: a second `create()` with the same
  key and request (in the same project and API endpoint) returns the
  sandbox the first one made instead
  of a new one, so a create whose response was lost can be retried safely.
  Reusing a key with changed parameters can return `ConflictError`.
  Reuse the same parameters when retrying and use a fresh key for a
  different sandbox. A retried create returns
  no fresh access token; the project API key manages the sandbox as usual.
  When omitted the SDK mints a random key per call and reports it on
  `SandboxCreateRequestTimeoutError` / `SandboxCreateConnectionError`
  if the request itself fails before the server answers. The key is sent
  verbatim; the server rejects a blank key, a key longer than 256 characters,
  or one with characters outside printable ASCII with `400 BAD_REQUEST` (it
  travels as an HTTP header).
- `persistent?` _boolean_ - Preserve disk across stop/start and memory and processes across pause/resume.
  Linux stop, start, pause, resume and fork require persistence.
  Persistent Linux creation accepts volumes, but attached volumes prevent
  pause and fork (409). Forks inherit persistence. When neither a per-create
  policy nor a project lifecycle default overrides it, the platform lifetime
  timeout pauses after 300 seconds instead of deleting.
  Omitted or null uses the server default (false).
- `kvm?` _boolean_ - Create the sandbox with nested virtualization: it boots with `/dev/kvm`,
  so it can run virtual machines of its own (an Android emulator, a nested
  hypervisor). Omitted or null uses the server default (false). The
  organization must have kvm sandboxes enabled; otherwise the create
  rejects with `FeatureNotEnabledError` (403 `FEATURE_NOT_ENABLED`). A kvm
  sandbox cannot be persistent and cannot have volumes, project secrets, a
  desktop or a network policy; the API rejects such a create with
  `BadRequestError`. `sandbox.kvm` reports the setting.
- `desktop?` _DesktopConfig_ - Provision a Linux desktop (`DesktopConfig`); `{}` asks for the
  server's default, XFCE at 1280x720. Whether desktop creates are available
  depends on the deployment: where they are not, the create rejects with
  `FeatureNotEnabledError` (403 `FEATURE_NOT_ENABLED`). The sandbox's limits
  (`resources.cpuMax` / `resources.memoryMaxMib`, or their defaults) must be at
  least 1 core and 2048 MiB for XFCE, 2 cores and 8192 MiB for GNOME; lower limits
  reject with `BadRequestError`.
- `volumes?` _readonly VolumeMount\[\]_
- `env?` _Readonly\<Record\<string, string\>\>_ - Environment variables, readable by any code in the sandbox: pass credentials
  for HTTPS APIs as `secrets` instead, which reach only HTTPS requests to each
  secret's allowed domains and never enter the sandbox.
- `resources?` _Resources_
- `cpuArch?` _CpuArch_
- `cpuType?` _string_
- `secrets?` _readonly (string \| SandboxSecretAttachment)\[\]_
- `spot?` _boolean_
- `user?` _string_
- `networkPolicy?` _NetworkPolicyInput \| null_
- `idleExpirySeconds?` _number_
- `buildTimeoutSeconds?` _number_ - Image build budget in seconds; omitted, `0` or a value above about 24.8 days waits without a deadline.

***

## FindByNameOptions

**Properties**:

- `region?` _string_

***

## CreateMacosSandboxOptions

Options for a macOS create. `resources` sizes the sandbox; omitted axes use
the API defaults.
CPU selectors do not apply.

**Properties**:

- `name?` _string_
- `labels?` _Readonly\<Record\<string, string\>\>_
- `ports?` _readonly PortMapping\[\]_
- `lifecyclePolicy?` _LifecyclePolicyOptions \| null_ - `null` is accepted and means "no policy", exactly like omitting the key —
  a JSON config round-trip produces it, and the Python SDK's `None` (the same
  argument in the same position) already reads that way.
- `region?` _string_ - Region selector for this create request.
- `waitSeconds?` _number_ - Shared capacity-admission/readiness budget in seconds (default 60).
  `0` disables retries and readiness; above the timer maximum is unlimited.
  Only refused attempts, retry pauses and the reported server hold reduce
  readiness, not the accepted POST's duration.
- `createTimeoutSeconds?` _number_ - How long, in seconds, the platform keeps trying to place and boot the
  sandbox before it fails the create: `-1` for the deployment's maximum.
  Omitted, the server's default applies: the organization's default queue
  timeout when one is set, otherwise one day (86400). An accepted
  create may wait queued for capacity (a `queued` status is normal); there
  is no queue position or estimate. A short value (for example 10 to 30) is
  the fail-fast choice for a caller that tries another region next.

  A create never placed in time throws `QueueTimeoutError`
  (`reason: 'queue_timed_out'`); one placed but not booted in time throws
  `SandboxTerminalStateError` with `reason: 'boot_timed_out'`. Either way
  the sandbox stays readable as `error` until deleted. A retry with the same
  `idempotencyKey` within one hour returns that same failed sandbox (and
  throws again): retry with a new key, or delete it first. `delete()`
  cancels a create that is still queued or booting; closing the client or
  timing out the client's wait (`waitSeconds`) never does.
- `autoDelete?` _boolean_ - Delete on disposal only when explicitly enabled; default false.
- `idempotencyKey?` _string_ - Identifies this create to the server: a second `create()` with the same
  key and request (in the same project and API endpoint) returns the
  sandbox the first one made instead
  of a new one, so a create whose response was lost can be retried safely.
  Reusing a key with changed parameters can return `ConflictError`.
  Reuse the same parameters when retrying and use a fresh key for a
  different sandbox. A retried create returns
  no fresh access token; the project API key manages the sandbox as usual.
  When omitted the SDK mints a random key per call and reports it on
  `SandboxCreateRequestTimeoutError` / `SandboxCreateConnectionError`
  if the request itself fails before the server answers. The key is sent
  verbatim; the server rejects a blank key, a key longer than 256 characters,
  or one with characters outside printable ASCII with `400 BAD_REQUEST` (it
  travels as an HTTP header).
- `volumes?` _readonly VolumeMount\[\]_ - Read-write disk volumes. Cannot be combined with `persistent: true`.
- `env?` _Readonly\<Record\<string, string\>\>_ - Environment variables, readable by any code in the sandbox: pass credentials
  for HTTPS APIs as `secrets` instead, which reach only HTTPS requests to each
  secret's allowed domains and never enter the sandbox.
- `secrets?` _readonly (string \| SandboxSecretAttachment)\[\]_ - Project secret names or attachments with environment aliases, as on `create`.
  Values are write-only and restricted to each secret's allowed domains. Needs `read:secrets` permission.
- `resources?` _MacosResources_ - Physical cores and MiB; omitted axes use the platform defaults.
- `persistent?` _boolean_ - Keep the sandbox's disk and machine across stop and start, and its memory
  across pause and resume. A start can run on any Mac of the organization;
  after a start on a different Mac, iCloud asks the user to sign in again.
  Delete erases the disk. A reservation end or a Mac failure stops a
  persistent sandbox that has started and never deletes it; a Mac failure
  can lose its most recent writes.
- `reservation?` _'new' \| (string & \{\})_ - Which Mac reservation the sandbox runs on. Omitted: any fitting reservation of the
  organization in the region; when none fits and the organization's
  auto-reserve setting allows it, the server buys a reservation. `'new'`: buy a
  reservation of the cheapest model that fits. Any other value is a reservation
  id as `reservations.list()` returns it.
  A reservation ID uses only that reservation. An accepted create can wait
  for space on a Mac until `createTimeoutSeconds`.
- `autoRenew?` _boolean_ - Only with `reservation: 'new'`: whether the bought reservation renews itself
  each period. The server defaults it to the organization's auto-reserve
  setting. Rejected before posting otherwise.
- `model?` _string_ - Only with `reservation: 'new'`: the ID of the Mac model to buy
  (`macModels.list()`; case and surrounding spaces are ignored). Omitted
  buys the cheapest available model that fits; a blank one is refused before
  the request (it names no model). The API answers `400` when
  the sandbox cannot fit it and `ConflictError` `NO_MAC_AVAILABLE` when it is
  unavailable. Rejected before posting without `reservation: 'new'`.
- `caCertificates?` _readonly string\[\]_ - CA certificates to trust for TLS in the sandbox, each one PEM-encoded X.509
  certificate, at most 4. Processes the sandbox's daemon starts trust them
  through the usual CA bundle environment variables (`SSL_CERT_FILE`,
  `REQUESTS_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS` and others), and the
  platform's egress proxy trusts them for this sandbox's upstream
  connections; apps that use the macOS system trust store do not. The API
  validates the certificates.
- `networkPolicy?` _NetworkPolicyInput \| null_ - Network policy, as on `create`, effective from the sandbox's first boot.
  Change it later with `sandbox.updateNetworkPolicy`.

***

## CreateGpuSandboxOptions

Options for a GPU create. Every option shared with `CreateSandboxOptions`
behaves as it does there. GPU sandboxes are never persistent and run on fixed
hardware, so there is no `persistent`, `spot`, `cpuArch` or `cpuType`.

**Properties**:

- `name?` _string_
- `labels?` _Readonly\<Record\<string, string\>\>_
- `ports?` _readonly PortMapping\[\]_
- `lifecyclePolicy?` _LifecyclePolicyOptions \| null_ - `null` is accepted and means "no policy", exactly like omitting the key —
  a JSON config round-trip produces it, and the Python SDK's `None` (the same
  argument in the same position) already reads that way.
- `region?` _string_ - Region selector for this create request.
- `waitSeconds?` _number_ - Shared capacity-admission/readiness budget in seconds (default 60).
  `0` disables retries and readiness; above the timer maximum is unlimited.
  Only refused attempts, retry pauses and the reported server hold reduce
  readiness, not the accepted POST's duration.
- `createTimeoutSeconds?` _number_ - How long, in seconds, the platform keeps trying to place and boot the
  sandbox before it fails the create: `-1` for the deployment's maximum.
  Omitted, the server's default applies: the organization's default queue
  timeout when one is set, otherwise one day (86400). An accepted
  create may wait queued for capacity (a `queued` status is normal); there
  is no queue position or estimate. A short value (for example 10 to 30) is
  the fail-fast choice for a caller that tries another region next.

  A create never placed in time throws `QueueTimeoutError`
  (`reason: 'queue_timed_out'`); one placed but not booted in time throws
  `SandboxTerminalStateError` with `reason: 'boot_timed_out'`. Either way
  the sandbox stays readable as `error` until deleted. A retry with the same
  `idempotencyKey` within one hour returns that same failed sandbox (and
  throws again): retry with a new key, or delete it first. `delete()`
  cancels a create that is still queued or booting; closing the client or
  timing out the client's wait (`waitSeconds`) never does.
- `autoDelete?` _boolean_ - Delete on disposal only when explicitly enabled; default false.
- `idempotencyKey?` _string_ - Identifies this create to the server: a second `create()` with the same
  key and request (in the same project and API endpoint) returns the
  sandbox the first one made instead
  of a new one, so a create whose response was lost can be retried safely.
  Reusing a key with changed parameters can return `ConflictError`.
  Reuse the same parameters when retrying and use a fresh key for a
  different sandbox. A retried create returns
  no fresh access token; the project API key manages the sandbox as usual.
  When omitted the SDK mints a random key per call and reports it on
  `SandboxCreateRequestTimeoutError` / `SandboxCreateConnectionError`
  if the request itself fails before the server answers. The key is sent
  verbatim; the server rejects a blank key, a key longer than 256 characters,
  or one with characters outside printable ASCII with `400 BAD_REQUEST` (it
  travels as an HTTP header).
- `gpuType?` _GpuType \| (string & \{\}) \| readonly (GpuType \| (string & \{\}))\[\]_ - The GPU type: a `GpuType`, any other type name (sent unchanged), or
  several in order of preference. Omitted or null uses the platform's
  default type. The API checks the names and answers `400` with the valid
  ones.
- `gpuCount?` _number_ - The number of GPUs to attach (default 1). Only its type is checked
  locally (an integer); the API owns the range.
- `volumes?` _readonly VolumeMount\[\]_
- `env?` _Readonly\<Record\<string, string\>\>_ - Environment variables, readable by any code in the sandbox: pass credentials
  for HTTPS APIs as `secrets` instead, which reach only HTTPS requests to each
  secret's allowed domains and never enter the sandbox. A GB10 create takes
  neither `env` nor `secrets` yet.
- `resources?` _Resources_
- `secrets?` _readonly (string \| SandboxSecretAttachment)\[\]_
- `user?` _string_
- `networkPolicy?` _NetworkPolicyInput \| null_

***

## GetLimitsOptions

Options for `Daytona.getLimits`.

**Properties**:

- `organizationId?` _string_ - The organization to read. Defaults to the API key's organization;
  required when the client authenticates with `jwtToken`.

***

## DEFAULT\_V2\_API\_URL

```ts
const DEFAULT_V2_API_URL = 'https://api.daytona.com'
```

The default Daytona Cloud v2 API, used unless `DAYTONA_V2_API_URL` (a
regional endpoint or a test environment) selects another one. `DAYTONA_API_URL` belongs to
the 0.x SDK; SDK 2.x ignores it for routing (the root warns on custom values).

***

## V0\_API\_URL

```ts
const V0_API_URL = 'https://app.daytona.io/api'
```

***

## DEFAULT\_V2\_API\_URL

```ts
export { DEFAULT_V2_API_URL as DEFAULT_V2_API_URL }
```

Alias of `DEFAULT_V2_API_URL`.

***

## DISABLED

```ts
const DISABLED = -1
```

Clears `LifecyclePolicyOptions.idleExpirySeconds` — and ONLY that field.

`idleExpirySeconds` value space, identical at create and on
`sandbox.updateLifecyclePolicy()`: omitted = unchanged / disabled (create);
`DISABLED` (-1) = clear the idle pair (`onIdleTimeout` with it);
`n > 0` = whole seconds, sent verbatim on the wire; a value
below 60 raised to 60 server-side and read back
raised; `0` and anything below -1 are rejected.

`timeoutSeconds` does NOT accept it: the timeout cannot be disabled, so
`timeoutSeconds` must be `>= 1` (`-1` and `0` are rejected).
