# Daytona (Python SDK reference)

## Contents

- [DaytonaConfig](#daytonaconfig)
- [Daytona](#daytona)
- [AsyncDaytona](#asyncdaytona)
- [DaytonaV2Client](#daytonav2client)
- [AsyncDaytonaV2Client](#asyncdaytonav2client)
- [LifecyclePolicyOptions](#lifecyclepolicyoptions)
- [ListResult](#listresult)
- [Resources](#resources)
- [NetworkPolicyInput](#networkpolicyinput)
- [NetworkPolicy](#networkpolicy)
- [NetworkPolicyInfo](#networkpolicyinfo)
- [SnapshotRef](#snapshotref)
- [ProjectBudget](#projectbudget)
- [AuditActionGroup](#auditactiongroup)
- [AuditActionList](#auditactionlist)
- [RegistryImageSource](#registryimagesource)
- [NamedImageSource](#namedimagesource)
- [ManifestImageSource](#manifestimagesource)
- [ListSandboxesOptions](#listsandboxesoptions)
- [GpuType](#gputype)
- [MacosResources](#macosresources)
- [OutboundProxyInput](#outboundproxyinput)
- [OutboundProxy](#outboundproxy)
- [OrganizationLimits](#organizationlimits)
- [ProjectApiKey](#projectapikey)
- [MemberLimits](#memberlimits)
- [V0\_API\_URL: `Final[str]`](#v0apiurl-finalstr)
- [DEFAULT\_V2\_API\_URL: `Final[str]`](#defaultv2apiurl-finalstr)
- [JsonValue](#jsonvalue)
- [CpuArch](#cpuarch)
- [SnapshotClass](#snapshotclass)
- [SnapshotKind](#snapshotkind)
- [LifecycleAction](#lifecycleaction)
- [DISABLED: `int`](#disabled-int)
- [RegistryKind](#registrykind)

## DaytonaConfig

```python
@dataclass(kw_only=True)
class DaytonaConfig()
```

Configuration shared by every API version.

One credential serves both namespaces: `api_key` (`DAYTONA_API_KEY`)
or `jwt_token` (`DAYTONA_JWT_TOKEN`). A JWT is scoped by
`organization_id` for v0 and `project_id` for v2. Fields left unset
are read from the environment by each namespace.

There is no region or API URL field here. Pass `region=` to a v2 create.
`DAYTONA_V2_API_URL` (a regional endpoint or a test environment) selects the v2 API
endpoint and never reaches v0; `DAYTONA_API_URL` belongs to the 0.x SDK
and SDK 2.x ignores it for routing (a custom value warns once per process).

`Daytona(config)` / `AsyncDaytona(config)` copy the fields when the
client is built: changing the object afterwards has no effect on it.

`target` is deprecated and applies to `.v0` only (the v0 client's
default region). Pass `target` to each v0 sandbox create
(`CreateSandboxFromSnapshotParams(target=...)`) or `region_id` to each
v0 snapshot create instead. Setting it still works and emits a
`DeprecationWarning`.
`request_timeout` (seconds; default 60; `0`, or a value above
2,147,483.647 (about 24.8 days), means no limit) is the total
time one ordinary v2 request may take; waits and streams are not cut by
it, and file transfers are bounded by it only while idle (no bytes moving
for that long; with `0`, not at all). `max_response_bytes` (an integer up to 2**53 - 1; `None` keeps the 1 GiB default, `0` means no limit, and any other value (negative, fractional, boolean, string, too large) is a `BadRequestError`)
caps every v2 response body the SDK holds in memory whole; the in-memory
file reads take it per call too. `request_timeout`, `connection_pool_maxsize` and
`otel_enabled` tune the v2 client's HTTP transport;
`connection_pool_maxsize` and `otel_enabled` reach v0 too.
`shared_hub` and `events` (`daytona.v2.SandboxEventsConfig`) configure
the v2 client's sandbox-state events hub; v0 has no such hub.

**Attributes**:

- `api_key` _Optional\[str\] = field(default=None, repr=False)_
- `jwt_token` _Optional\[str\] = field(default=None, kw_only=True, repr=False)_
- `organization_id` _Optional\[str\] = field(default=None, kw_only=True)_
- `project_id` _Optional\[str\] = field(default=None, kw_only=True)_
- `target` _Optional\[str\] = field(default=None, kw_only=True)_
- `request_timeout` _Optional\[float\] = field(default=None, kw_only=True)_
- `max_response_bytes` _Optional\[int\] = field(default=None, kw_only=True)_
- `connection_pool_maxsize` _Optional\[int\] = field(default=None, kw_only=True)_
- `otel_enabled` _Optional\[bool\] = field(default=None, kw_only=True)_
- `shared_hub` _bool = field(default=True, kw_only=True)_
- `events` _Optional\[SandboxEventsConfig\] = field(default=None, kw_only=True)_

## Daytona

```python
class Daytona(_Root)
```

The synchronous client: `Daytona().v0` and `Daytona().v2`.

Every operation goes through a version namespace; the root itself only
holds the shared configuration. `with Daytona() as d:` (or `close()`)
closes whichever namespace clients were built.

#### Daytona.\_\_init\_\_

```python
def __init__(config: Optional[DaytonaConfig] = None) -> None
```

#### Daytona.v2

```python
@property
def v2() -> _DaytonaV2
```

The v2 client (v2's synchronous client), built on first access.

Owned by the root: close the root, not this client (a closed v2 client
stays cached and its calls fail).

#### Daytona.v0

```python
@property
def v0() -> DaytonaV0Client
```

The v0 client (the bundled 0.x `Daytona`), built on first access.

Needs the `v0-sdk` extra (`pip install "daytona[v0-sdk]"`); raises
`ImportError` naming it otherwise.

#### Daytona.close

```python
def close() -> None
```

Close the namespace clients built so far. Idempotent.

Closes the v2 client and the v0 client. The bundled 0.x sync
`Daytona` has no `close()`, so the root releases its event socket
(and tracer provider) directly.
Stored v2 clients and their handles raise `ClientClosedError` on new
requests. Accessing `root.v2` again builds a fresh working client.

## AsyncDaytona

```python
class AsyncDaytona(_Root)
```

The asynchronous client: `AsyncDaytona().v0` and `AsyncDaytona().v2`.

Same shape as `Daytona`; the namespace clients are the async ones.
`async with AsyncDaytona() as d:` (or `await close()`) closes whichever
namespace clients were built.

#### AsyncDaytona.\_\_init\_\_

```python
def __init__(config: Optional[DaytonaConfig] = None) -> None
```

#### AsyncDaytona.v2

```python
@property
def v2() -> _AsyncDaytonaV2
```

The v2 client (v2's asynchronous client), built on first access.

Owned by the root: close the root, not this client (a closed v2 client
stays cached and its calls fail).

#### AsyncDaytona.v0

```python
@property
def v0() -> AsyncDaytonaV0Client
```

The v0 client (the bundled 0.x `AsyncDaytona`), built on first access.

Needs the `v0-sdk` extra (`pip install "daytona[v0-sdk]"`); raises
`ImportError` naming it otherwise.

#### AsyncDaytona.close

```python
async def close() -> None
```

Close the namespace clients built so far. Idempotent.

Stored v2 clients and their handles raise `ClientClosedError` on new
requests. Accessing `root.v2` again builds a fresh working client.

## DaytonaV2Client

```python
class DaytonaV2Client()
```

The v2 Daytona client.

#### DaytonaV2Client.images

```python
@property
def images() -> ImagesService
```

#### DaytonaV2Client.snapshots

```python
@property
def snapshots() -> SnapshotsService
```

#### DaytonaV2Client.volumes

```python
@property
def volumes() -> VolumesService
```

#### DaytonaV2Client.secrets

```python
@property
def secrets() -> SecretsService
```

#### DaytonaV2Client.registries

```python
@property
def registries() -> RegistriesService
```

#### DaytonaV2Client.reservations

```python
@property
def reservations() -> ReservationsService
```

#### DaytonaV2Client.mac\_models

```python
@property
def mac_models() -> MacModelsService
```

#### DaytonaV2Client.close

```python
def close() -> None
```

Close HTTP resources, then stop the bridge loop. Idempotent; safe from any thread.

#### DaytonaV2Client.create

```python
def create(image: Optional[str] = None,
           /,
           *,
           name: Optional[str] = None,
           env: Optional[Mapping[str, str]] = None,
           labels: Optional[Mapping[str, str]] = None,
           resources: Optional[Resources] = None,
           desktop: DesktopConfig | None = None,
           ports: Optional[Sequence[PortMapping]] = None,
           volumes: Optional[Sequence[VolumeMount]] = None,
           secrets: Optional[Sequence[Union[str, SandboxSecretAttachment]]] = None,
           spot: Optional[bool] = None,
           persistent: Optional[bool] = None,
           kvm: Optional[bool] = None,
           user: Optional[str] = None,
           lifecycle_policy: Optional[LifecyclePolicyOptions] = None,
           network_policy: Optional[NetworkPolicyInput] = _UNSET_NETWORK_POLICY,
           cpu_arch: Optional[str] = None,
           cpu_type: Optional[str] = None,
           region: Optional[str] = None,
           idempotency_key: Optional[str] = None,
           wait_seconds: int = 60,
           create_timeout_seconds: Optional[int] = None) -> Sandbox
```

Create a Linux sandbox from a registered image name or `img_…` id.

Omitting `image` boots the platform default image, the Linux image
Daytona marks as default (`images.list(platform="true")` shows
it with `default=True`); the returned sandbox's `image` names the
image the server booted. When no default is configured the create
fails with `DEFAULT_IMAGE_NOT_CONFIGURED` (400). An empty or
whitespace-only `image` is still an error, raised before any request.
Snapshots and image builds have their own methods:
`create_from_snapshot`, `create_from_build`.

`persistent=True` keeps disk across stop/start and memory and processes
across pause/resume. Omitted or `None` uses the server default (false).
Linux stop/start, pause/resume and fork require persistence;
forks inherit it. Persistent Linux creation accepts volumes, but attached
volumes prevent pause and fork (409). When neither a per-create policy nor
a project lifecycle default overrides it, the platform lifetime timeout
pauses persistent Linux sandboxes after 300 seconds (not an idle timeout);
delete erases their writable state.

`desktop` (`DesktopConfig`) provisions a Linux desktop;
`{}` asks for the server's default, XFCE at 1280x720. Whether desktop
creates are available depends on the deployment: where they are not,
the create raises `FeatureNotEnabledError` (403
`FEATURE_NOT_ENABLED`). The sandbox's limits (`Resources.cpu_max` /
`memory_max_mib`, or their defaults) must be at least 1 core and 2048 MiB
for XFCE, 2 cores and 8192 MiB for GNOME; lower limits raise
`BadRequestError`. Read the settings back with
`sandbox.desktop` after `Sandbox.refresh_data`.

`kvm=True` creates the sandbox with nested virtualization: it boots
with `/dev/kvm`, so it can run virtual machines of its own (an
Android emulator, a nested hypervisor). Omitted or `None` uses the
server default (false). The organization must have kvm sandboxes
enabled; otherwise the create raises `FeatureNotEnabledError`
(403 `FEATURE_NOT_ENABLED`). A kvm sandbox cannot be persistent and
cannot have volumes, project secrets, a desktop or a network policy;
the API refuses such a create with `BadRequestError`.
`sandbox.kvm` reports the setting.

**Waiting.** The server holds this create briefly, so a sandbox that
reaches `started` within that hold returns in one round trip; the SDK
waits for any remainder of `wait_seconds` (whole seconds, default 60).
HTTP 503 (any code) and HTTP 429 other
than `LIMIT_EXCEEDED` retry with the same idempotency key and body,
using the server's retry hint or 1-second backoff doubling to 10 seconds.
`0` disables retries and skips waiting after checking the create response;
above about 24.8 days retries and waits have no deadline. Only refused
attempts and retry pauses reduce readiness, along with the server's
reported hold; with no refusal the existing wait budget is unchanged.
A retry that cannot fit raises the last refusal unchanged.
Connection failures and client timeouts are never retried.
`create_timeout_seconds` is the server's own budget for reaching
`started` (`-1` the maximum; omitted, the organization's default
queue timeout when one is set, otherwise one day). The platform accepts a create even when no runner has room now
(a `202` with status `queued` is normal) and the sandbox waits for
one; a short `create_timeout_seconds` (10 to 30 seconds, say) is the
way to fail fast, for example to try another region. A sandbox never
placed in time raises `QueueTimeoutError` (its state is
`error`, reason `queue_timed_out`); one placed but not booted in
time raises `SandboxTerminalStateError` with reason
`boot_timed_out`. Either stays readable for a day, until deleted.
`Sandbox.delete` cancels a create that is still waiting.
A response or wait reporting
`error`, `destroying` or `destroyed` raises
`SandboxTerminalStateError`, even with `wait_seconds=0`.
`LimitExceededError` (429 `LIMIT_EXCEEDED`) is never retried:
`limit` names the limit reached, today the running quota. Once
queueing of work above the running quota is enabled for the
organization, it is returned only when the queued backlog
(`limit == "max_queued_vms"`) is full too, so do not rely on it at
the running quota. The platform exposes no queue position or estimate.
A sandbox no longer found during the wait raises the same error with
state `destroyed`. Its `sandbox_id` permits recovery.
A spent budget or a failed state read still returns the handle — check
`sandbox.state`. The call also raises when the request fails (validation, authentication,
limits, `SandboxCreateRequestTimeoutError`,
`SandboxCreateConnectionError`).

**Names.** `name` is non-unique display metadata and the handle of the
one-sandbox-per-end-user pattern: a named create stamps
`labels["name"] = name` (`find_by_name` reads it back) and,
unless `idempotency_key` is given, derives its idempotency key from
the name. A repeated or retried `create(image, name="example-user")`
at one regional API endpoint is therefore a get-or-create: the same
sandbox comes back, not a second one — until the first is deleted,
which releases the key. A failed sandbox keeps the key until deleted;
repeating the same request (same options) at the same regional API
endpoint raises again while it remains terminal. A create that timed
out keeps its key for an hour: a retry with the same key within that
hour returns the same timed-out sandbox (and raises again), so retry
with a new key, or delete the sandbox first. After a
`SandboxCreateRequestTimeoutError` or
`SandboxCreateConnectionError`, retry with the error's
`idempotency_key`.
This is permanent behaviour of `name=`. The
guarantee is scoped to a regional API endpoint (creates of one end user
that reach two regional API endpoints make two sandboxes; pin them to
one region), per class, and exact: a same-name create with different
arguments is a 409, never a silent replay of the first sandbox's
parameters. An explicit `idempotency_key` always wins.

**Visible resources.** `resources` sizes the sandbox (cores and integer MiB;
see `Resources`). A sandbox boots with its CPU limit,
`resources.cpu_max * 2` vCPUs (the deployment cap when omitted), so
`nproc` reports that, not the guaranteed `cpu`. Tools that
size themselves from the CPU count (`pytest -n auto`,
`make -j$(nproc)`) start one worker per visible CPU; pass an explicit
worker count when you need the guarantee instead of the limit. Memory
can instead start small and grow on demand up to `memory_max_mib` (the
deployment cap when omitted):
`/proc/meminfo` and `free` then show the memory present now (about
the guaranteed `memory_mib` plus some headroom at first), not the limit,
while `Sandbox.metrics` reports the limit as the total.
Programs that size themselves from total memory at startup (a JVM's
default heap, for example) see the smaller figure; size them
explicitly.

**Returned metadata.** The handle holds what the create response
reports (id, name, state, image, reservation, and the lifecycle policy
when the response carries one) plus what the request fixed (the class,
the region, an `img_` / `snap_` id you passed). The rest (`cpu`,
`memory_mib`, `disk_mib` and their limits, `labels`, `user`, ...) is
`None` (unknown, not empty) until a detail read. After checking for
terminal failure, a create returns
with no wait and no read when its response already reports the sandbox
started, when `wait_seconds=0`, or when the server's hold
(`wait_cap_seconds`) and any retry time used up the finite budget.
Otherwise it waits as every wait does (the README's "How waits work"): a target
state the sandbox events stream reports ends it with no further
request, except that a macOS sandbox seen reaching `started` is read
once more for its boot mode and reservation; a terminal report is confirmed by a first read only while
budget remains (with the budget spent, or when that read fails, the
reported state stands; a read that no longer finds the sandbox is not
a failed read: it confirms a reported `destroyed`, and otherwise
ends the wait as not found), and a report that read refutes is read again
on a back-off while the stream keeps repeating it; a wait still
undecided goes on through the stream (a bounded one with its final
check) or, while no stream can decide, the batched reads (which make
no final check), except after the stream refuses the credential (three
`4401` closes in a row, or a stream ticket refused with 401 or 403):
that ends the wait with `AuthenticationError` or the API's own
error, with no batched reads; a plain read it makes (a confirming read made alone) fills these
fields in, while a batched read (confirming reads made together
included) updates only the fields its item carries. Once the create
request has been accepted, a terminal state or a missing sandbox raises
`SandboxTerminalStateError` with `operation="create"`.
A spent budget or another failed read (refused credentials and a closed
client included) returns the handle. The
fallback batch rounds retry a transient failure within the budget;
the confirming reads and the final check's read do not. Cancellation
and an unexpected error that is not a `DaytonaError`
propagate. Call `Sandbox.refresh_data` before reading metadata
not yet reported. The same holds
for `create_from_snapshot`, `create_from_build` and
`create_macos`.

`network_policy` sets the sandbox's egress policy from its first boot
(`None` sends an explicit "no policy"); change it later with
`Sandbox.update_network_policy`. Its `outbound_proxy`
(`OutboundProxyInput`) sends web egress through an HTTP or HTTPS
forward proxy where outbound proxy support is enabled.

`secrets` accepts project secret names or `SandboxSecretAttachment`
objects with `name` and an optional `env` alias.

Any code in the sandbox can read the values passed in `env`. Pass
credentials for HTTPS APIs in `secrets` instead: the sandbox sees only
a placeholder under each attachment's environment variable, and the
value reaches only HTTPS requests to the secret's allowed domains.
Attaching secrets needs the `read:secrets` permission.

Creating Linux sandboxes requires Linux access enabled for the organization.
Otherwise a caller holding `write:sandboxes` gets
`403` `FEATURE_NOT_ENABLED` (raised as
`FeatureNotEnabledError`).

#### DaytonaV2Client.create\_from\_build

```python
def create_from_build(builder: ImageBuilder,
                      /,
                      *,
                      name: Optional[str] = None,
                      env: Optional[Mapping[str, str]] = None,
                      labels: Optional[Mapping[str, str]] = None,
                      resources: Optional[Resources] = None,
                      desktop: DesktopConfig | None = None,
                      ports: Optional[Sequence[PortMapping]] = None,
                      volumes: Optional[Sequence[VolumeMount]] = None,
                      secrets: Optional[Sequence[Union[str, SandboxSecretAttachment]]] = None,
                      spot: Optional[bool] = None,
                      persistent: Optional[bool] = None,
                      kvm: Optional[bool] = None,
                      user: Optional[str] = None,
                      lifecycle_policy: Optional[LifecyclePolicyOptions] = None,
                      network_policy: Optional[NetworkPolicyInput] = _UNSET_NETWORK_POLICY,
                      cpu_arch: Optional[str] = None,
                      cpu_type: Optional[str] = None,
                      region: Optional[str] = None,
                      idempotency_key: Optional[str] = None,
                      wait_seconds: int = 60,
                      create_timeout_seconds: Optional[int] = None,
                      idle_expiry_seconds: Optional[int] = None,
                      build_timeout: Optional[float] = None) -> Sandbox
```

Build an anonymous image from `builder`, wait for it, then create the sandbox from it.

For a builder with local files, submission first reads and uploads a
deterministic build context. Each upload part fails once no bytes
move for the client's request timeout (`0`: never); each completion
attempt uses the greater of that timeout and 600 seconds (`0`: no
bound). No total deadline bounds the upload.
It then sends the build request, bounded by the client's request
timeout. The build itself is always awaited, bounded by
`build_timeout` (seconds; `None`, `0` or a value above about
24.8 days = no deadline). A failed
build (image status `failed` or `error`) raises
`ImageBuildFailedError` and a build that outlasts
`build_timeout` raises `ImageBuildTimeoutError` (a
`RequestTimeoutError`); both carry the image's `image_id`, and
in both cases no sandbox exists (the timed-out build keeps running).
Exhausting `create_timeout_seconds` while the image is pending, or
finding less than one second left when it is ready, also raises
`ImageBuildTimeoutError` with `image_id` and creates no sandbox.
A suspended organization (`OrgSuspendedError`) or a project at
its monthly budget (`ProjectBudgetExceededError`) refuses a new
Dockerfile build; a bare registry builder is an import, not refused
there, and only the sandbox create can refuse it. Then the sandbox is
created as by `create`, except that an explicit positive
`create_timeout_seconds` on a Dockerfile build is replaced by the
remaining budget. `wait_seconds` is the create's own wait. A terminal
create response or wait raises `SandboxTerminalStateError` with
`operation="create"`; a spent create wait budget or a failed state
read returns the handle.
Only the sandbox create retries HTTP 503 and 429 other than
`LIMIT_EXCEEDED`, within `wait_seconds` with the same key and body
as on `create`; the build submission is not capacity-retried.

For a Dockerfile build, an explicit positive `create_timeout_seconds`
is one budget for waiting for a builder and then for sandbox capacity.
The build's reported run time is not counted; when the image reports
no last build, the whole image wait counts. The clock starts after the
build is submitted and its first status is read. Omitted or `None` leaves
the server default, and `-1` the server maximum, for the sandbox step
only. An explicit `0` raises `BadRequestError` before build
submission, for any builder.
For a bare registry import, only `build_timeout` bounds the image
wait; the full create timeout applies to the sandbox step.

`persistent=True` keeps disk across stop/start and memory and processes
across pause/resume. Linux stop/start, pause/resume and fork
require persistence; forks inherit it. Persistent Linux creation accepts
volumes, but pause and fork with attached volumes are refused (409).
Omitted or `None` uses the server default (false). When neither a
per-create policy nor a project lifecycle default overrides it, the platform
lifetime timeout pauses persistent Linux sandboxes after 300 seconds, not
after 300 idle seconds.

`idle_expiry_seconds` is the anonymous image's idle-retention window
(see `images.build`). `region` and `cpu_arch` apply to both the
build and the create: a Dockerfile-built image boots only in its own
region, so it is built where the sandbox will run. `desktop` and
`kvm` behave as on `create`. Any code in the sandbox can read
the values passed in `env`, so pass credentials for HTTPS APIs in
`secrets` instead, as on `create`.

#### DaytonaV2Client.create\_from\_snapshot

```python
def create_from_snapshot(snapshot: str,
                         /,
                         *,
                         name: Optional[str] = None,
                         labels: Optional[Mapping[str, str]] = None,
                         lifecycle_policy: Optional[LifecyclePolicyOptions] = None,
                         ports: Optional[Sequence[PortMapping]] = None,
                         region: Optional[str] = None,
                         idempotency_key: Optional[str] = None,
                         wait_seconds: int = 60,
                         create_timeout_seconds: Optional[int] = None) -> Sandbox
```

Create a Linux sandbox that resumes a memory snapshot (name or `snap_…` id).

The sandbox continues from the snapshot's memory and disk, so its size,
environment and attachments are the snapshot's own. `name`,
`idempotency_key`, `wait_seconds` and `create_timeout_seconds`
behave as on `create`, including terminal failures raising
`SandboxTerminalStateError` with `operation="create"`.
HTTP 503 and 429 other than `LIMIT_EXCEEDED` retry within
`wait_seconds` with the same key and body, as on `create`.

Creating Linux sandboxes requires Linux access enabled for the organization.
Otherwise a caller holding `write:sandboxes` gets
`403` `FEATURE_NOT_ENABLED` (raised as
`FeatureNotEnabledError`).

#### DaytonaV2Client.create\_gpu

```python
def create_gpu(image: str,
               /,
               *,
               gpu_type: Optional[Union[GpuType, str, Sequence[Union[GpuType, str]]]] = None,
               gpu_count: int = 1,
               name: Optional[str] = None,
               env: Optional[Mapping[str, str]] = None,
               labels: Optional[Mapping[str, str]] = None,
               resources: Optional[Resources] = None,
               ports: Optional[Sequence[PortMapping]] = None,
               volumes: Optional[Sequence[VolumeMount]] = None,
               secrets: Optional[Sequence[Union[str, SandboxSecretAttachment]]] = None,
               user: Optional[str] = None,
               lifecycle_policy: Optional[LifecyclePolicyOptions] = None,
               network_policy: Optional[NetworkPolicyInput] = _UNSET_NETWORK_POLICY,
               region: Optional[str] = None,
               idempotency_key: Optional[str] = None,
               wait_seconds: int = 60,
               create_timeout_seconds: Optional[int] = None) -> Sandbox
```

Create a GPU sandbox from a registered image name or `img_…` id.

`gpu_type` picks the accelerator: a `GpuType` such as
`GpuType.GB10`, any other type name as a string (sent unchanged, so
a type newer than this SDK works without an upgrade), or a list of
them in order of preference. Omitted, the platform's default type is
used. `gpu_count` is the number of GPUs to attach (default 1).
Only their shape is checked locally (an integer count; type names
that are strings with no lone surrogate); the API validates the
values and answers `400` with the valid ones.

`GpuType.GB10` takes a whole NVIDIA DGX Spark. The API currently
refuses with `400` (`BadRequestError`) a GB10 create whose
`gpu_count` is not 1, whose `gpu_type` lists GB10 beside another
type, whose image was not imported from a registry, or that sets
`env`, `secrets`, `user`, `ports` or `volumes`. A Spark runs
one sandbox at a time: when every Spark in the region holds one, the
create raises `ServiceUnavailableError`, which is retryable.

The handle's `Sandbox.sandbox_class` stays `None` until
a read of the sandbox reports it (`refresh_data()`, or a read made by
the wait): the class can depend on the type the API picked (a GB10
sandbox is expected to report `"linux"`). A waiting `fork()` reads it
first, as it does for any handle whose class is not known.

GPU sandboxes are never persistent and run on fixed hardware, so this
method has no `persistent`, `spot`, `cpu_arch` or `cpu_type`;
`stop()`, `start()` and `pause()` do not apply to the sandbox,
and a lifecycle policy with `on_timeout="stop"` or `"pause"` is
refused. Every other option, the wait, and the returned handle behave
as on `create`. Any code in the sandbox can read the values
passed in `env`, so pass credentials for HTTPS APIs in `secrets`
instead (a GB10 create takes neither yet).
HTTP 503 and 429 other than `LIMIT_EXCEEDED` retry within
`wait_seconds` with the same key and body, as on `create`.

Creating GPU sandboxes requires GPU access enabled for the
organization; otherwise the API answers `403`
`FEATURE_NOT_ENABLED` (raised as `FeatureNotEnabledError`).
While its GPU access is under review the API answers `403`
`GPU_ACCESS_UNDER_REVIEW` (`ForbiddenError`), and without a
paid balance that covers GPU usage `402` `INSUFFICIENT_BALANCE`
(a `DaytonaError` with that `code`).

#### DaytonaV2Client.create\_macos

```python
def create_macos(image: str,
                 /,
                 *,
                 resources: Optional[MacosResources] = None,
                 name: Optional[str] = None,
                 env: Optional[Mapping[str, str]] = None,
                 labels: Optional[Mapping[str, str]] = None,
                 secrets: Optional[Sequence[Union[str, SandboxSecretAttachment]]] = None,
                 ports: Optional[Sequence[PortMapping]] = None,
                 persistent: Optional[bool] = None,
                 lifecycle_policy: Optional[LifecyclePolicyOptions] = None,
                 volumes: Optional[Sequence[VolumeMount]] = None,
                 reservation: Optional[str] = None,
                 auto_renew: Optional[bool] = None,
                 region: Optional[str] = None,
                 idempotency_key: Optional[str] = None,
                 wait_seconds: int = 60,
                 create_timeout_seconds: Optional[int] = None,
                 network_policy: Optional[NetworkPolicyInput] = _UNSET_NETWORK_POLICY,
                 model: Optional[str] = None,
                 ca_certificates: Optional[Sequence[str]] = None) -> Sandbox
```

Create a macOS sandbox on a reserved Mac from a macOS image name.

`resources` sizes the sandbox (`MacosResources`: physical CPU
cores, at least 4; `memory_mib` at least 4096; `disk_mib` at least 81920,
macOS included; both integer MiB). Each
omitted value uses the Mac model's default size (`default_size` in
`mac_models.list()`); a create from a captured image that omits `disk_mib` gets the
image's disk size, and a smaller `disk_mib` is refused. The size is fixed
at creation, and the sandbox reports it once a Mac takes the sandbox.

`persistent` keeps the sandbox's disk and machine across stop and start, and its memory across pause and resume. A start can run on any Mac of the organization; after a start on a different Mac, iCloud asks the user to sign in again. Delete erases the disk. A reservation end or a Mac failure stops a persistent sandbox that has started and never deletes it; a Mac failure can lose its most recent writes. An ephemeral sandbox ends with its reservation, or with its Mac when that Mac fails.

`volumes` attaches disk volumes read-write. A sandbox with volumes
cannot be persistent; bucket volumes and `read_only` are rejected
with `BadRequestError`.

`reservation` picks the Mac's reservation (`daytona.reservations`):
`None` uses any fitting reservation of the organization in the region (or
lets the organization's auto-reserve buy one), `"new"` buys a reservation of
the cheapest model that fits.
A reservation ID uses only that reservation. An accepted create can wait for space on a Mac until `create_timeout_seconds`.
`auto_renew` is allowed only with `reservation="new"`, and so is
`model`: the ID of the Mac model to buy (`mac_models.list()`; case
and surrounding spaces are ignored), where omitted buys the cheapest
available model that fits; a blank one is refused before the request
(it names no model). The API answers `400` when the sandbox
cannot fit that model and `ConflictError` `NO_MAC_AVAILABLE`
when it is unavailable. With no reservation
to use it raises `ConflictError` (`NO_ACTIVE_RESERVATION`,
`NO_FREE_SLOT`, `MAC_DISK_FULL`, `AUTO_RESERVE_LIMIT_REACHED`,
`NO_MAC_AVAILABLE`). `RESERVATION_UNAVAILABLE`, also a
`ConflictError`, means that the Mac of the reservation you named
isn't starting sandboxes at the moment: create without `reservation`
to use another of your Macs, or name another reservation.
`name`, `idempotency_key`, `wait_seconds`
and `create_timeout_seconds` behave as on `create`, and like
`create` this raises `SandboxTerminalStateError` for a
terminal response or wait, with `operation="create"`.
HTTP 503 and 429 other than `LIMIT_EXCEEDED` retry within
`wait_seconds` with the same key and body, as on `create`.
A reservation it buys (`reservation="new"` or auto-reserve) raises
`LimitExceededError` (a `RateLimitError`) with
`limit == "max_mac_reservations"` when the organization holds its Mac reservation limit.

Creating macOS sandboxes requires macOS access enabled for the organization;
otherwise the API answers `403`
`FEATURE_NOT_ENABLED` (raised as `FeatureNotEnabledError`).

`secrets` attaches project secrets by name or alias, as on `create`.
Their values are available to HTTPS requests to the secret's allowed
domains without entering the sandbox. Attaching needs `read:secrets`.
Any code in the sandbox can read the values passed in `env`, so pass
credentials for HTTPS APIs in `secrets` instead.

`network_policy` sets the sandbox's egress policy, as on
`create`: it applies from the sandbox's first boot. If the policy
cannot be enforced, the API answers `503`. Change it later with
`Sandbox.update_network_policy`.

`ca_certificates` lists CA certificates to trust for TLS in the
sandbox, each one PEM-encoded X.509 certificate, at most 4. Processes
the sandbox's daemon starts trust them through the usual CA bundle
environment variables (`SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`,
`NODE_EXTRA_CA_CERTS` and others), and the platform's egress proxy
trusts them for this sandbox's upstream connections; apps that use the
macOS system trust store do not. The API validates the certificates.

Find regions and their regional API endpoints with `daytona region list` (the CLI);
discover Mac models and prices with `mac_models.catalog(region="<region>")`.
To select a regional API endpoint, set `DAYTONA_V2_API_URL` before
creating the client. An API that does not serve the region answers
`ConflictError`; the SDK does not reroute.

#### DaytonaV2Client.current\_api\_key

```python
def current_api_key() -> ProjectApiKey
```

Describe the API key this client authenticates with.

Returns its name, masked display parts, the project and organization it
acts in, its permissions, expiry and last use. The token itself is
never returned.

#### DaytonaV2Client.delete

```python
def delete(sandbox: Union[Sandbox, str], /, *, timeout: float = 60) -> None
```

Delete a sandbox by handle or id and wait until it is destroyed (also cancels a queued
create); see `Sandbox.delete`.

#### DaytonaV2Client.find\_by\_name

```python
def find_by_name(name: str, /, *, region: Optional[str] = None) -> tuple[Sandbox, ...]
```

Sandboxes created with `name=name`, newest first; `()` when none.

Exact match on the `labels["name"]` every `create*(name=…)` stamps,
read through sandbox search. Names are not unique, so this is a tuple —
every match, read page by page: the one list method that is not a
single page. A get-or-create caller takes `[0]` when it is non-empty
and calls `create(..., name=name)` otherwise — and because that create
derives the same key as the first one, a lost race between two such
callers still yields one sandbox. A new sandbox becomes searchable
shortly after its create. Sandboxes that are `destroyed` or
`destroying` are left out. A deployment without search raises
`SearchNotConfiguredError` (501). Each page read is retried
after a transient failure as `iter` retries it.

`region` selects a region the way it selects one for a create: a
named region returns only sandboxes in that region (sent as the
search's `region_ids` filter, alongside the same
`x-daytona-region` selector `create*()` sends; an unknown region
is the API's 400). `"local"`, a blank value or omitting it applies no
region filter: every region is searched, as before.

#### DaytonaV2Client.get

```python
def get(sandbox_id: str,
        /,
        *,
        toolbox_url: Optional[str] = None,
        access_token: Optional[str] = None) -> Sandbox
```

Fetch a sandbox by id.

`toolbox_url` overrides the toolbox URL the API returns.
The SDK
sends this sandbox's toolbox credential there (the API key, a project
token, or a minted sandbox token), so pass only a URL you trust —
never one read from stored or user-supplied data.

`access_token` is a sandbox access token the handle sends to sandbox
services instead of minting its own; the handle never replaces it.

Both are checked before any request: `toolbox_url` must be an
absolute `http`/`https` URL with a host and no query or fragment
(a `{sandbox_id}` placeholder only in its path), and `access_token` (sent as a bearer credential)
non-empty printable ASCII with no surrounding whitespace, never
stripped; `None` omits either.

#### DaytonaV2Client.get\_limits

```python
def get_limits(*, organization_id: Optional[str] = None) -> OrganizationLimits
```

Return the organization's limits and current usage.

A null `limit` means unlimited, except on the deprecated sandbox and
storage counts, whose limit is not returned. With an API key the organization
defaults to the key's own, looked up once and cached; with
`jwt_token` authentication pass `organization_id`. The credential
needs the `read:limits` permission. Member counts (`members`) are
not included: they are served to signed-in members only.

#### DaytonaV2Client.get\_project\_budget

```python
def get_project_budget() -> ProjectBudget
```

Return the monthly spend budget of the API key's project.

An unset budget is returned with nullable limit and period fields. The key needs the
`read:spending` permission. Spend is calculated at list price, before
credits, and lags usage by several minutes. While the project is over
its budget, creating, starting, resuming, restarting or forking a
sandbox in it, reserving or renewing a Mac, or starting a Dockerfile
image build raises `ProjectBudgetExceededError`.

#### DaytonaV2Client.iter

```python
def iter(*,
         cursor: Optional[str] = None,
         limit: Optional[int] = None) -> Iterator[Sandbox]
```

Every sandbox, walking `list` page by page (`limit` is the page size).

A page read that fails transiently (a dropped connection, or HTTP
429 other than `LIMIT_EXCEEDED`, 502, 503 or 504) is tried again,
up to three reads; a server retry hint above 10 seconds ends the walk
without a retry. The error the walk itself raises carries
`page_cursor`, the cursor of the page that failed:
`iter(cursor=error.page_cursor)` resumes with that page, after the
items already yielded (`None`: the walk's first page).

#### DaytonaV2Client.list

```python
def list(*,
         cursor: Optional[str] = None,
         limit: Optional[int] = None) -> ListResult[Sandbox]
```

List sandboxes as one page `{items, next_cursor}`, newest first.

Reads `GET /sandboxes/search` (every region) and, on a deployment
without search, `GET /sandboxes`. Where search serves the list it is
eventually consistent: a sandbox you just created may be missing until
the index catches up (`get` reads it at once). Walk further pages with
`iter` or the returned cursor. Filtering is `search`'s job.

#### DaytonaV2Client.list\_audit\_actions

```python
def list_audit_actions() -> AuditActionList
```

Return the actions the audit log can record for each target type.

#### DaytonaV2Client.pause

```python
def pause(sandbox: Union[Sandbox, str], /, *, timeout: float = 60) -> None
```

Pause a sandbox by handle or id; see `Sandbox.pause`.

#### DaytonaV2Client.restart

```python
def restart(sandbox: Union[Sandbox, str],
            /,
            *,
            timeout: float = 60,
            queue_timeout_seconds: Optional[int] = None) -> None
```

Restart a sandbox by handle or id; see `Sandbox.restart`.

#### DaytonaV2Client.resume

```python
def resume(sandbox: Union[Sandbox, str],
           /,
           *,
           timeout: float = 60,
           queue_timeout_seconds: Optional[int] = None) -> None
```

Restore paused memory by handle or id; see `Sandbox.resume`.

#### DaytonaV2Client.search

```python
def search(*,
           q: Optional[str] = None,
           name_prefix: Optional[str] = None,
           id_prefix: Optional[str] = None,
           states: Optional[Union[SearchSandboxState, Sequence[SearchSandboxState]]] = None,
           sandbox_class: Optional[Union[SandboxClass, Sequence[SandboxClass]]] = None,
           region: Optional[Union[str, Sequence[str]]] = None,
           image_ref: Optional[str] = None,
           image_ref_prefix: Optional[str] = None,
           labels: Optional[Mapping[str, str]] = None,
           persistent: Optional[bool] = None,
           spot: Optional[bool] = None,
           forked_from: Optional[str] = None,
           min_cores: Optional[float] = None,
           max_cores: Optional[float] = None,
           min_memory_mib: Optional[int] = None,
           max_memory_mib: Optional[int] = None,
           min_disk_mib: Optional[int] = None,
           max_disk_mib: Optional[int] = None,
           created_start_at: Optional[SearchTimestamp] = None,
           created_end_at: Optional[SearchTimestamp] = None,
           updated_start_at: Optional[SearchTimestamp] = None,
           updated_end_at: Optional[SearchTimestamp] = None,
           last_activity_start_at: Optional[SearchTimestamp] = None,
           last_activity_end_at: Optional[SearchTimestamp] = None,
           sort: Optional[SearchSort] = None,
           order: Optional[SearchOrder] = None,
           limit: Optional[int] = None,
           cursor: Optional[str] = None) -> SearchResult[Sandbox]
```

Search sandboxes across every region (`GET /sandboxes/search`), one page.

Every parameter is optional and they combine as AND; `None` omits a
filter, while an empty `states` / `sandbox_class` / `region` list
or empty `labels` is refused (`BadRequestError`) rather than
read as "no filter". `q` is free text
matched word by word: a sandbox matches when any word of `q` is a
word of its name or image reference (whole words, no prefix matching),
and a `q` shaped like a sandbox id also matches that sandbox. Results
follow `sort` / `order` only, never relevance.
`name_prefix`/`id_prefix` match
the start of the name or id; `states`, `sandbox_class` and
`region` accept a single value or a list (any-of). A `region` that
contains other regions (a geo group, or `earth`) matches every
region inside it. `states` are the
SDK's sandbox states (`started`, `stopped`, `error`, ...), each
sent as the API status names it covers; `"unknown"` is refused.
`persistent` filters by persistence (`None` omits the filter);
`spot` filters by spot tier. `labels` is a containment match;
the `min_*`/`max_*` bounds are
inclusive, `*_start_at` timestamp bounds are inclusive, and
`*_end_at` bounds are exclusive. Timestamps accept RFC 3339 timestamps
without a leap second (year 0001-9999, a real calendar date) or
`datetime` objects (naive values are taken as UTC). `sort` defaults
to `created_at` and `order` to `desc`; `limit` must be an
integer from 1 to 200, else `BadRequestError` before any
request. Returns a `SearchResult` whose `items`
are the same `Sandbox` handles `list` returns.

Consistency: search is **eventually consistent**. Results may be briefly
stale after a create, update or delete, so a sandbox you
just created may not be in the result yet — use `get` for
read-your-writes. Results span every region.

Cursor: `next_cursor` is opaque and bound to the exact filter and sort
that produced it — presenting it with a different filter or sort is a
400, never a silent reset. Paging is best-effort under concurrent
mutation: each page reflects current results, so a sandbox whose sort field
(`status`, `name`, `memory_mib`, `updated_at`, ...) changes between
two page fetches can appear on both pages or on neither, and creates or
deletes mid-walk shift later pages.

Errors: 400 (`BadRequestError`) for a malformed or mismatched
cursor, an unknown `sandbox_class`/`sort` value or region, a
non-object `labels` or one with an empty key, or a `min` above its
`max`; 501
(`SearchNotConfiguredError` with
`code == "SEARCH_NOT_CONFIGURED"`) when the API has search
disabled; 503 (`SearchUnavailableError` with
`code == "SEARCH_UNAVAILABLE"`) when search is unavailable. On 501
callers may fall back to `list`, which reads the plain list
route on a deployment without search.

#### DaytonaV2Client.search\_iter

```python
def search_iter(*,
                q: Optional[str] = None,
                name_prefix: Optional[str] = None,
                id_prefix: Optional[str] = None,
                states: Optional[Union[SearchSandboxState, Sequence[SearchSandboxState]]] = None,
                sandbox_class: Optional[Union[SandboxClass, Sequence[SandboxClass]]] = None,
                region: Optional[Union[str, Sequence[str]]] = None,
                image_ref: Optional[str] = None,
                image_ref_prefix: Optional[str] = None,
                labels: Optional[Mapping[str, str]] = None,
                persistent: Optional[bool] = None,
                spot: Optional[bool] = None,
                forked_from: Optional[str] = None,
                min_cores: Optional[float] = None,
                max_cores: Optional[float] = None,
                min_memory_mib: Optional[int] = None,
                max_memory_mib: Optional[int] = None,
                min_disk_mib: Optional[int] = None,
                max_disk_mib: Optional[int] = None,
                created_start_at: Optional[SearchTimestamp] = None,
                created_end_at: Optional[SearchTimestamp] = None,
                updated_start_at: Optional[SearchTimestamp] = None,
                updated_end_at: Optional[SearchTimestamp] = None,
                last_activity_start_at: Optional[SearchTimestamp] = None,
                last_activity_end_at: Optional[SearchTimestamp] = None,
                sort: Optional[SearchSort] = None,
                order: Optional[SearchOrder] = None,
                limit: Optional[int] = None,
                cursor: Optional[str] = None) -> Iterator[Sandbox]
```

Every sandbox `search` matches, walking its pages one by one.

Takes `search`'s filters, sort and order (`limit` is the page
size; `cursor` starts the walk at that page) and reads one page per
step, only as far as the caller iterates. Pages are retried and
resumed as `iter`'s are: a transient failure is read again, up
to three reads, and the error that ends the walk carries
`page_cursor`; `search_iter(..., cursor=error.page_cursor)` with
the same filters resumes with that page. A next cursor already seen
ends the walk. Search is eventually consistent (see `search`).

#### DaytonaV2Client.start

```python
def start(sandbox: Union[Sandbox, str],
          /,
          *,
          timeout: float = 60,
          queue_timeout_seconds: Optional[int] = None) -> None
```

Submit a cold start without a preflight read, by handle or id; see `Sandbox.start`.

#### DaytonaV2Client.stop

```python
def stop(sandbox: Union[Sandbox, str], /, *, timeout: float = 60) -> None
```

Stop a sandbox by handle or id and wait until it is stopped (also cancels a start
still waiting for capacity, keeping data); see `Sandbox.stop`.

## AsyncDaytonaV2Client

```python
class AsyncDaytonaV2Client()
```

The v2 Daytona client.

#### AsyncDaytonaV2Client.create

```python
async def create(image: Optional[str] = None,
                 /,
                 *,
                 name: Optional[str] = None,
                 env: Optional[Mapping[str, str]] = None,
                 labels: Optional[Mapping[str, str]] = None,
                 resources: Optional[Resources] = None,
                 desktop: DesktopConfig | None = None,
                 ports: Optional[Sequence[PortMapping]] = None,
                 volumes: Optional[Sequence[VolumeMount]] = None,
                 secrets: Optional[Sequence[Union[str, SandboxSecretAttachment]]] = None,
                 spot: Optional[bool] = None,
                 persistent: Optional[bool] = None,
                 kvm: Optional[bool] = None,
                 user: Optional[str] = None,
                 lifecycle_policy: Optional[LifecyclePolicyOptions] = None,
                 network_policy: Optional[NetworkPolicyInput] = _UNSET_NETWORK_POLICY,
                 cpu_arch: Optional[str] = None,
                 cpu_type: Optional[str] = None,
                 region: Optional[str] = None,
                 idempotency_key: Optional[str] = None,
                 wait_seconds: int = 60,
                 create_timeout_seconds: Optional[int] = None) -> AsyncSandbox
```

Create a Linux sandbox from a registered image name or `img_…` id.

Omitting `image` boots the platform default image, the Linux image
Daytona marks as default (`images.list(platform="true")` shows
it with `default=True`); the returned sandbox's `image` names the
image the server booted. When no default is configured the create
fails with `DEFAULT_IMAGE_NOT_CONFIGURED` (400). An empty or
whitespace-only `image` is still an error, raised before any request.
Snapshots and image builds have their own methods:
`create_from_snapshot`, `create_from_build`.

`persistent=True` keeps disk across stop/start and memory and processes
across pause/resume. Omitted or `None` uses the server default (false).
Linux stop/start, pause/resume and fork require persistence;
forks inherit it. Persistent Linux creation accepts volumes, but attached
volumes prevent pause and fork (409). When neither a per-create policy nor
a project lifecycle default overrides it, the platform lifetime timeout
pauses persistent Linux sandboxes after 300 seconds (not an idle timeout);
delete erases their writable state.

`desktop` (`DesktopConfig`) provisions a Linux desktop;
`{}` asks for the server's default, XFCE at 1280x720. Whether desktop
creates are available depends on the deployment: where they are not,
the create raises `FeatureNotEnabledError` (403
`FEATURE_NOT_ENABLED`). The sandbox's limits (`Resources.cpu_max` /
`memory_max_mib`, or their defaults) must be at least 1 core and 2048 MiB
for XFCE, 2 cores and 8192 MiB for GNOME; lower limits raise
`BadRequestError`. Read the settings back with
`sandbox.desktop` after `AsyncSandbox.refresh_data`.

`kvm=True` creates the sandbox with nested virtualization: it boots
with `/dev/kvm`, so it can run virtual machines of its own (an
Android emulator, a nested hypervisor). Omitted or `None` uses the
server default (false). The organization must have kvm sandboxes
enabled; otherwise the create raises `FeatureNotEnabledError`
(403 `FEATURE_NOT_ENABLED`). A kvm sandbox cannot be persistent and
cannot have volumes, project secrets, a desktop or a network policy;
the API refuses such a create with `BadRequestError`.
`sandbox.kvm` reports the setting.

**Waiting.** The server holds this create briefly, so a sandbox that
reaches `started` within that hold returns in one round trip; the SDK
waits for any remainder of `wait_seconds` (whole seconds, default 60).
HTTP 503 (any code) and HTTP 429 other
than `LIMIT_EXCEEDED` retry with the same idempotency key and body,
using the server's retry hint or 1-second backoff doubling to 10 seconds.
`0` disables retries and skips waiting after checking the create response;
above about 24.8 days retries and waits have no deadline. Only refused
attempts and retry pauses reduce readiness, along with the server's
reported hold; with no refusal the existing wait budget is unchanged.
A retry that cannot fit raises the last refusal unchanged.
Connection failures and client timeouts are never retried.
`create_timeout_seconds` is the server's own budget for reaching
`started` (`-1` the maximum; omitted, the organization's default
queue timeout when one is set, otherwise one day). The platform accepts a create even when no runner has room now
(a `202` with status `queued` is normal) and the sandbox waits for
one; a short `create_timeout_seconds` (10 to 30 seconds, say) is the
way to fail fast, for example to try another region. A sandbox never
placed in time raises `QueueTimeoutError` (its state is
`error`, reason `queue_timed_out`); one placed but not booted in
time raises `SandboxTerminalStateError` with reason
`boot_timed_out`. Either stays readable for a day, until deleted.
`AsyncSandbox.delete` cancels a create that is still waiting.
A response or wait reporting
`error`, `destroying` or `destroyed` raises
`SandboxTerminalStateError`, even with `wait_seconds=0`.
`LimitExceededError` (429 `LIMIT_EXCEEDED`) is never retried:
`limit` names the limit reached, today the running quota. Once
queueing of work above the running quota is enabled for the
organization, it is returned only when the queued backlog
(`limit == "max_queued_vms"`) is full too, so do not rely on it at
the running quota. The platform exposes no queue position or estimate.
A sandbox no longer found during the wait raises the same error with
state `destroyed`. Its `sandbox_id` permits recovery.
A spent budget or a failed state read still returns the handle — check
`sandbox.state`. The call also raises when the request fails (validation, authentication,
limits, `SandboxCreateRequestTimeoutError`,
`SandboxCreateConnectionError`).

**Names.** `name` is non-unique display metadata and the handle of the
one-sandbox-per-end-user pattern: a named create stamps
`labels["name"] = name` (`find_by_name` reads it back) and,
unless `idempotency_key` is given, derives its idempotency key from
the name. A repeated or retried `create(image, name="example-user")`
at one regional API endpoint is therefore a get-or-create: the same
sandbox comes back, not a second one — until the first is deleted,
which releases the key. A failed sandbox keeps the key until deleted;
repeating the same request (same options) at the same regional API
endpoint raises again while it remains terminal. A create that timed
out keeps its key for an hour: a retry with the same key within that
hour returns the same timed-out sandbox (and raises again), so retry
with a new key, or delete the sandbox first. After a
`SandboxCreateRequestTimeoutError` or
`SandboxCreateConnectionError`, retry with the error's
`idempotency_key`.
This is permanent behaviour of `name=`. The
guarantee is scoped to a regional API endpoint (creates of one end user
that reach two regional API endpoints make two sandboxes; pin them to
one region), per class, and exact: a same-name create with different
arguments is a 409, never a silent replay of the first sandbox's
parameters. An explicit `idempotency_key` always wins.

**Visible resources.** `resources` sizes the sandbox (cores and integer MiB;
see `Resources`). A sandbox boots with its CPU limit,
`resources.cpu_max * 2` vCPUs (the deployment cap when omitted), so
`nproc` reports that, not the guaranteed `cpu`. Tools that
size themselves from the CPU count (`pytest -n auto`,
`make -j$(nproc)`) start one worker per visible CPU; pass an explicit
worker count when you need the guarantee instead of the limit. Memory
can instead start small and grow on demand up to `memory_max_mib` (the
deployment cap when omitted):
`/proc/meminfo` and `free` then show the memory present now (about
the guaranteed `memory_mib` plus some headroom at first), not the limit,
while `AsyncSandbox.metrics` reports the limit as the total.
Programs that size themselves from total memory at startup (a JVM's
default heap, for example) see the smaller figure; size them
explicitly.

**Returned metadata.** The handle holds what the create response
reports (id, name, state, image, reservation, and the lifecycle policy
when the response carries one) plus what the request fixed (the class,
the region, an `img_` / `snap_` id you passed). The rest (`cpu`,
`memory_mib`, `disk_mib` and their limits, `labels`, `user`, ...) is
`None` (unknown, not empty) until a detail read. After checking for
terminal failure, a create returns
with no wait and no read when its response already reports the sandbox
started, when `wait_seconds=0`, or when the server's hold
(`wait_cap_seconds`) and any retry time used up the finite budget.
Otherwise it waits as every wait does (the README's "How waits work"): a target
state the sandbox events stream reports ends it with no further
request, except that a macOS sandbox seen reaching `started` is read
once more for its boot mode and reservation; a terminal report is confirmed by a first read only while
budget remains (with the budget spent, or when that read fails, the
reported state stands; a read that no longer finds the sandbox is not
a failed read: it confirms a reported `destroyed`, and otherwise
ends the wait as not found), and a report that read refutes is read again
on a back-off while the stream keeps repeating it; a wait still
undecided goes on through the stream (a bounded one with its final
check) or, while no stream can decide, the batched reads (which make
no final check), except after the stream refuses the credential (three
`4401` closes in a row, or a stream ticket refused with 401 or 403):
that ends the wait with `AuthenticationError` or the API's own
error, with no batched reads; a plain read it makes (a confirming read made alone) fills these
fields in, while a batched read (confirming reads made together
included) updates only the fields its item carries. Once the create
request has been accepted, a terminal state or a missing sandbox raises
`SandboxTerminalStateError` with `operation="create"`.
A spent budget or another failed read (refused credentials and a closed
client included) returns the handle. The
fallback batch rounds retry a transient failure within the budget;
the confirming reads and the final check's read do not. Cancellation
and an unexpected error that is not a `DaytonaError`
propagate. Call `AsyncSandbox.refresh_data` before reading metadata
not yet reported. The same holds
for `create_from_snapshot`, `create_from_build` and
`create_macos`.

`network_policy` sets the sandbox's egress policy from its first boot
(`None` sends an explicit "no policy"); change it later with
`AsyncSandbox.update_network_policy`. Its `outbound_proxy`
(`OutboundProxyInput`) sends web egress through an HTTP or HTTPS
forward proxy where outbound proxy support is enabled.

`secrets` accepts project secret names or `SandboxSecretAttachment`
objects with `name` and an optional `env` alias.

Any code in the sandbox can read the values passed in `env`. Pass
credentials for HTTPS APIs in `secrets` instead: the sandbox sees only
a placeholder under each attachment's environment variable, and the
value reaches only HTTPS requests to the secret's allowed domains.
Attaching secrets needs the `read:secrets` permission.

Creating Linux sandboxes requires Linux access enabled for the organization.
Otherwise a caller holding `write:sandboxes` gets
`403` `FEATURE_NOT_ENABLED` (raised as
`FeatureNotEnabledError`).

#### AsyncDaytonaV2Client.create\_from\_snapshot

```python
async def create_from_snapshot(snapshot: str,
                               /,
                               *,
                               name: Optional[str] = None,
                               labels: Optional[Mapping[str, str]] = None,
                               lifecycle_policy: Optional[LifecyclePolicyOptions] = None,
                               ports: Optional[Sequence[PortMapping]] = None,
                               region: Optional[str] = None,
                               idempotency_key: Optional[str] = None,
                               wait_seconds: int = 60,
                               create_timeout_seconds: Optional[int] = None) -> AsyncSandbox
```

Create a Linux sandbox that resumes a memory snapshot (name or `snap_…` id).

The sandbox continues from the snapshot's memory and disk, so its size,
environment and attachments are the snapshot's own. `name`,
`idempotency_key`, `wait_seconds` and `create_timeout_seconds`
behave as on `create`, including terminal failures raising
`SandboxTerminalStateError` with `operation="create"`.
HTTP 503 and 429 other than `LIMIT_EXCEEDED` retry within
`wait_seconds` with the same key and body, as on `create`.

Creating Linux sandboxes requires Linux access enabled for the organization.
Otherwise a caller holding `write:sandboxes` gets
`403` `FEATURE_NOT_ENABLED` (raised as
`FeatureNotEnabledError`).

#### AsyncDaytonaV2Client.create\_macos

```python
async def create_macos(image: str,
                       /,
                       *,
                       resources: Optional[MacosResources] = None,
                       name: Optional[str] = None,
                       env: Optional[Mapping[str, str]] = None,
                       labels: Optional[Mapping[str, str]] = None,
                       secrets: Optional[Sequence[Union[str, SandboxSecretAttachment]]] = None,
                       ports: Optional[Sequence[PortMapping]] = None,
                       persistent: Optional[bool] = None,
                       lifecycle_policy: Optional[LifecyclePolicyOptions] = None,
                       volumes: Optional[Sequence[VolumeMount]] = None,
                       reservation: Optional[str] = None,
                       auto_renew: Optional[bool] = None,
                       region: Optional[str] = None,
                       idempotency_key: Optional[str] = None,
                       wait_seconds: int = 60,
                       create_timeout_seconds: Optional[int] = None,
                       network_policy: Optional[NetworkPolicyInput] = _UNSET_NETWORK_POLICY,
                       model: Optional[str] = None,
                       ca_certificates: Optional[Sequence[str]] = None) -> AsyncSandbox
```

Create a macOS sandbox on a reserved Mac from a macOS image name.

`resources` sizes the sandbox (`MacosResources`: physical CPU
cores, at least 4; `memory_mib` at least 4096; `disk_mib` at least 81920,
macOS included; both integer MiB). Each
omitted value uses the Mac model's default size (`default_size` in
`mac_models.list()`); a create from a captured image that omits `disk_mib` gets the
image's disk size, and a smaller `disk_mib` is refused. The size is fixed
at creation, and the sandbox reports it once a Mac takes the sandbox.

`persistent` keeps the sandbox's disk and machine across stop and start, and its memory across pause and resume. A start can run on any Mac of the organization; after a start on a different Mac, iCloud asks the user to sign in again. Delete erases the disk. A reservation end or a Mac failure stops a persistent sandbox that has started and never deletes it; a Mac failure can lose its most recent writes. An ephemeral sandbox ends with its reservation, or with its Mac when that Mac fails.

`volumes` attaches disk volumes read-write. A sandbox with volumes
cannot be persistent; bucket volumes and `read_only` are rejected
with `BadRequestError`.

`reservation` picks the Mac's reservation (`daytona.reservations`):
`None` uses any fitting reservation of the organization in the region (or
lets the organization's auto-reserve buy one), `"new"` buys a reservation of
the cheapest model that fits.
A reservation ID uses only that reservation. An accepted create can wait for space on a Mac until `create_timeout_seconds`.
`auto_renew` is allowed only with `reservation="new"`, and so is
`model`: the ID of the Mac model to buy (`mac_models.list()`; case
and surrounding spaces are ignored), where omitted buys the cheapest
available model that fits; a blank one is refused before the request
(it names no model). The API answers `400` when the sandbox
cannot fit that model and `ConflictError` `NO_MAC_AVAILABLE`
when it is unavailable. With no reservation
to use it raises `ConflictError` (`NO_ACTIVE_RESERVATION`,
`NO_FREE_SLOT`, `MAC_DISK_FULL`, `AUTO_RESERVE_LIMIT_REACHED`,
`NO_MAC_AVAILABLE`). `RESERVATION_UNAVAILABLE`, also a
`ConflictError`, means that the Mac of the reservation you named
isn't starting sandboxes at the moment: create without `reservation`
to use another of your Macs, or name another reservation.
`name`, `idempotency_key`, `wait_seconds`
and `create_timeout_seconds` behave as on `create`, and like
`create` this raises `SandboxTerminalStateError` for a
terminal response or wait, with `operation="create"`.
HTTP 503 and 429 other than `LIMIT_EXCEEDED` retry within
`wait_seconds` with the same key and body, as on `create`.
A reservation it buys (`reservation="new"` or auto-reserve) raises
`LimitExceededError` (a `RateLimitError`) with
`limit == "max_mac_reservations"` when the organization holds its Mac reservation limit.

Creating macOS sandboxes requires macOS access enabled for the organization;
otherwise the API answers `403`
`FEATURE_NOT_ENABLED` (raised as `FeatureNotEnabledError`).

`secrets` attaches project secrets by name or alias, as on `create`.
Their values are available to HTTPS requests to the secret's allowed
domains without entering the sandbox. Attaching needs `read:secrets`.
Any code in the sandbox can read the values passed in `env`, so pass
credentials for HTTPS APIs in `secrets` instead.

`network_policy` sets the sandbox's egress policy, as on
`create`: it applies from the sandbox's first boot. If the policy
cannot be enforced, the API answers `503`. Change it later with
`AsyncSandbox.update_network_policy`.

`ca_certificates` lists CA certificates to trust for TLS in the
sandbox, each one PEM-encoded X.509 certificate, at most 4. Processes
the sandbox's daemon starts trust them through the usual CA bundle
environment variables (`SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`,
`NODE_EXTRA_CA_CERTS` and others), and the platform's egress proxy
trusts them for this sandbox's upstream connections; apps that use the
macOS system trust store do not. The API validates the certificates.

Find regions and their regional API endpoints with `daytona region list` (the CLI);
discover Mac models and prices with `mac_models.catalog(region="<region>")`.
To select a regional API endpoint, set `DAYTONA_V2_API_URL` before
creating the client. An API that does not serve the region answers
`ConflictError`; the SDK does not reroute.

#### AsyncDaytonaV2Client.create\_gpu

```python
async def create_gpu(image: str,
                     /,
                     *,
                     gpu_type: Optional[Union[GpuType, str, Sequence[Union[GpuType, str]]]] = None,
                     gpu_count: int = 1,
                     name: Optional[str] = None,
                     env: Optional[Mapping[str, str]] = None,
                     labels: Optional[Mapping[str, str]] = None,
                     resources: Optional[Resources] = None,
                     ports: Optional[Sequence[PortMapping]] = None,
                     volumes: Optional[Sequence[VolumeMount]] = None,
                     secrets: Optional[Sequence[Union[str, SandboxSecretAttachment]]] = None,
                     user: Optional[str] = None,
                     lifecycle_policy: Optional[LifecyclePolicyOptions] = None,
                     network_policy: Optional[NetworkPolicyInput] = _UNSET_NETWORK_POLICY,
                     region: Optional[str] = None,
                     idempotency_key: Optional[str] = None,
                     wait_seconds: int = 60,
                     create_timeout_seconds: Optional[int] = None) -> AsyncSandbox
```

Create a GPU sandbox from a registered image name or `img_…` id.

`gpu_type` picks the accelerator: a `GpuType` such as
`GpuType.GB10`, any other type name as a string (sent unchanged, so
a type newer than this SDK works without an upgrade), or a list of
them in order of preference. Omitted, the platform's default type is
used. `gpu_count` is the number of GPUs to attach (default 1).
Only their shape is checked locally (an integer count; type names
that are strings with no lone surrogate); the API validates the
values and answers `400` with the valid ones.

`GpuType.GB10` takes a whole NVIDIA DGX Spark. The API currently
refuses with `400` (`BadRequestError`) a GB10 create whose
`gpu_count` is not 1, whose `gpu_type` lists GB10 beside another
type, whose image was not imported from a registry, or that sets
`env`, `secrets`, `user`, `ports` or `volumes`. A Spark runs
one sandbox at a time: when every Spark in the region holds one, the
create raises `ServiceUnavailableError`, which is retryable.

The handle's `AsyncSandbox.sandbox_class` stays `None` until
a read of the sandbox reports it (`refresh_data()`, or a read made by
the wait): the class can depend on the type the API picked (a GB10
sandbox is expected to report `"linux"`). A waiting `fork()` reads it
first, as it does for any handle whose class is not known.

GPU sandboxes are never persistent and run on fixed hardware, so this
method has no `persistent`, `spot`, `cpu_arch` or `cpu_type`;
`stop()`, `start()` and `pause()` do not apply to the sandbox,
and a lifecycle policy with `on_timeout="stop"` or `"pause"` is
refused. Every other option, the wait, and the returned handle behave
as on `create`. Any code in the sandbox can read the values
passed in `env`, so pass credentials for HTTPS APIs in `secrets`
instead (a GB10 create takes neither yet).
HTTP 503 and 429 other than `LIMIT_EXCEEDED` retry within
`wait_seconds` with the same key and body, as on `create`.

Creating GPU sandboxes requires GPU access enabled for the
organization; otherwise the API answers `403`
`FEATURE_NOT_ENABLED` (raised as `FeatureNotEnabledError`).
While its GPU access is under review the API answers `403`
`GPU_ACCESS_UNDER_REVIEW` (`ForbiddenError`), and without a
paid balance that covers GPU usage `402` `INSUFFICIENT_BALANCE`
(a `DaytonaError` with that `code`).

#### AsyncDaytonaV2Client.create\_from\_build

```python
async def create_from_build(builder: ImageBuilder,
                            /,
                            *,
                            name: Optional[str] = None,
                            env: Optional[Mapping[str, str]] = None,
                            labels: Optional[Mapping[str, str]] = None,
                            resources: Optional[Resources] = None,
                            desktop: DesktopConfig | None = None,
                            ports: Optional[Sequence[PortMapping]] = None,
                            volumes: Optional[Sequence[VolumeMount]] = None,
                            secrets: Optional[Sequence[Union[str, SandboxSecretAttachment]]] = None,
                            spot: Optional[bool] = None,
                            persistent: Optional[bool] = None,
                            kvm: Optional[bool] = None,
                            user: Optional[str] = None,
                            lifecycle_policy: Optional[LifecyclePolicyOptions] = None,
                            network_policy: Optional[NetworkPolicyInput] = _UNSET_NETWORK_POLICY,
                            cpu_arch: Optional[str] = None,
                            cpu_type: Optional[str] = None,
                            region: Optional[str] = None,
                            idempotency_key: Optional[str] = None,
                            wait_seconds: int = 60,
                            create_timeout_seconds: Optional[int] = None,
                            idle_expiry_seconds: Optional[int] = None,
                            build_timeout: Optional[float] = None) -> AsyncSandbox
```

Build an anonymous image from `builder`, wait for it, then create the sandbox from it.

For a builder with local files, submission first reads and uploads a
deterministic build context. Each upload part fails once no bytes
move for the client's request timeout (`0`: never); each completion
attempt uses the greater of that timeout and 600 seconds (`0`: no
bound). No total deadline bounds the upload.
It then sends the build request, bounded by the client's request
timeout. The build itself is always awaited, bounded by
`build_timeout` (seconds; `None`, `0` or a value above about
24.8 days = no deadline). A failed
build (image status `failed` or `error`) raises
`ImageBuildFailedError` and a build that outlasts
`build_timeout` raises `ImageBuildTimeoutError` (a
`RequestTimeoutError`); both carry the image's `image_id`, and
in both cases no sandbox exists (the timed-out build keeps running).
Exhausting `create_timeout_seconds` while the image is pending, or
finding less than one second left when it is ready, also raises
`ImageBuildTimeoutError` with `image_id` and creates no sandbox.
A suspended organization (`OrgSuspendedError`) or a project at
its monthly budget (`ProjectBudgetExceededError`) refuses a new
Dockerfile build; a bare registry builder is an import, not refused
there, and only the sandbox create can refuse it. Then the sandbox is
created as by `create`, except that an explicit positive
`create_timeout_seconds` on a Dockerfile build is replaced by the
remaining budget. `wait_seconds` is the create's own wait. A terminal
create response or wait raises `SandboxTerminalStateError` with
`operation="create"`; a spent create wait budget or a failed state
read returns the handle.
Only the sandbox create retries HTTP 503 and 429 other than
`LIMIT_EXCEEDED`, within `wait_seconds` with the same key and body
as on `create`; the build submission is not capacity-retried.

For a Dockerfile build, an explicit positive `create_timeout_seconds`
is one budget for waiting for a builder and then for sandbox capacity.
The build's reported run time is not counted; when the image reports
no last build, the whole image wait counts. The clock starts after the
build is submitted and its first status is read. Omitted or `None` leaves
the server default, and `-1` the server maximum, for the sandbox step
only. An explicit `0` raises `BadRequestError` before build
submission, for any builder.
For a bare registry import, only `build_timeout` bounds the image
wait; the full create timeout applies to the sandbox step.

`persistent=True` keeps disk across stop/start and memory and processes
across pause/resume. Linux stop/start, pause/resume and fork
require persistence; forks inherit it. Persistent Linux creation accepts
volumes, but pause and fork with attached volumes are refused (409).
Omitted or `None` uses the server default (false). When neither a
per-create policy nor a project lifecycle default overrides it, the platform
lifetime timeout pauses persistent Linux sandboxes after 300 seconds, not
after 300 idle seconds.

`idle_expiry_seconds` is the anonymous image's idle-retention window
(see `images.build`). `region` and `cpu_arch` apply to both the
build and the create: a Dockerfile-built image boots only in its own
region, so it is built where the sandbox will run. `desktop` and
`kvm` behave as on `create`. Any code in the sandbox can read
the values passed in `env`, so pass credentials for HTTPS APIs in
`secrets` instead, as on `create`.

#### AsyncDaytonaV2Client.get

```python
async def get(sandbox_id: str,
              /,
              *,
              toolbox_url: Optional[str] = None,
              access_token: Optional[str] = None) -> AsyncSandbox
```

Fetch a sandbox by id.

`toolbox_url` overrides the toolbox URL the API returns.
The SDK
sends this sandbox's toolbox credential there (the API key, a project
token, or a minted sandbox token), so pass only a URL you trust —
never one read from stored or user-supplied data.

`access_token` is a sandbox access token the handle sends to sandbox
services instead of minting its own; the handle never replaces it.

Both are checked before any request: `toolbox_url` must be an
absolute `http`/`https` URL with a host and no query or fragment
(a `{sandbox_id}` placeholder only in its path), and `access_token` (sent as a bearer credential)
non-empty printable ASCII with no surrounding whitespace, never
stripped; `None` omits either.

#### AsyncDaytonaV2Client.find\_by\_name

```python
async def find_by_name(name: str,
                       /,
                       *,
                       region: Optional[str] = None) -> tuple[AsyncSandbox, ...]
```

Sandboxes created with `name=name`, newest first; `()` when none.

Exact match on the `labels["name"]` every `create*(name=…)` stamps,
read through sandbox search. Names are not unique, so this is a tuple —
every match, read page by page: the one list method that is not a
single page. A get-or-create caller takes `[0]` when it is non-empty
and calls `create(..., name=name)` otherwise — and because that create
derives the same key as the first one, a lost race between two such
callers still yields one sandbox. A new sandbox becomes searchable
shortly after its create. Sandboxes that are `destroyed` or
`destroying` are left out. A deployment without search raises
`SearchNotConfiguredError` (501). Each page read is retried
after a transient failure as `iter` retries it.

`region` selects a region the way it selects one for a create: a
named region returns only sandboxes in that region (sent as the
search's `region_ids` filter, alongside the same
`x-daytona-region` selector `create*()` sends; an unknown region
is the API's 400). `"local"`, a blank value or omitting it applies no
region filter: every region is searched, as before.

#### AsyncDaytonaV2Client.list\_audit\_actions

```python
async def list_audit_actions() -> AuditActionList
```

Return the actions the audit log can record for each target type.

#### AsyncDaytonaV2Client.current\_api\_key

```python
async def current_api_key() -> ProjectApiKey
```

Describe the API key this client authenticates with.

Returns its name, masked display parts, the project and organization it
acts in, its permissions, expiry and last use. The token itself is
never returned.

#### AsyncDaytonaV2Client.get\_project\_budget

```python
async def get_project_budget() -> ProjectBudget
```

Return the monthly spend budget of the API key's project.

An unset budget is returned with nullable limit and period fields. The key needs the
`read:spending` permission. Spend is calculated at list price, before
credits, and lags usage by several minutes. While the project is over
its budget, creating, starting, resuming, restarting or forking a
sandbox in it, reserving or renewing a Mac, or starting a Dockerfile
image build raises `ProjectBudgetExceededError`.

#### AsyncDaytonaV2Client.get\_limits

```python
async def get_limits(*, organization_id: Optional[str] = None) -> OrganizationLimits
```

Return the organization's limits and current usage.

A null `limit` means unlimited, except on the deprecated sandbox and
storage counts, whose limit is not returned. With an API key the organization
defaults to the key's own, looked up once and cached; with
`jwt_token` authentication pass `organization_id`. The credential
needs the `read:limits` permission. Member counts (`members`) are
not included: they are served to signed-in members only.

#### AsyncDaytonaV2Client.list

```python
async def list(*,
               cursor: Optional[str] = None,
               limit: Optional[int] = None) -> ListResult[AsyncSandbox]
```

List sandboxes as one page `{items, next_cursor}`, newest first.

Reads `GET /sandboxes/search` (every region) and, on a deployment
without search, `GET /sandboxes`. Where search serves the list it is
eventually consistent: a sandbox you just created may be missing until
the index catches up (`get` reads it at once). Walk further pages with
`iter` or the returned cursor. Filtering is `search`'s job.

#### AsyncDaytonaV2Client.search

```python
async def search(*,
                 q: Optional[str] = None,
                 name_prefix: Optional[str] = None,
                 id_prefix: Optional[str] = None,
                 states: Optional[Union[SearchSandboxState, Sequence[SearchSandboxState]]] = None,
                 sandbox_class: Optional[Union[SandboxClass, Sequence[SandboxClass]]] = None,
                 region: Optional[Union[str, Sequence[str]]] = None,
                 image_ref: Optional[str] = None,
                 image_ref_prefix: Optional[str] = None,
                 labels: Optional[Mapping[str, str]] = None,
                 persistent: Optional[bool] = None,
                 spot: Optional[bool] = None,
                 forked_from: Optional[str] = None,
                 min_cores: Optional[float] = None,
                 max_cores: Optional[float] = None,
                 min_memory_mib: Optional[int] = None,
                 max_memory_mib: Optional[int] = None,
                 min_disk_mib: Optional[int] = None,
                 max_disk_mib: Optional[int] = None,
                 created_start_at: Optional[SearchTimestamp] = None,
                 created_end_at: Optional[SearchTimestamp] = None,
                 updated_start_at: Optional[SearchTimestamp] = None,
                 updated_end_at: Optional[SearchTimestamp] = None,
                 last_activity_start_at: Optional[SearchTimestamp] = None,
                 last_activity_end_at: Optional[SearchTimestamp] = None,
                 sort: Optional[SearchSort] = None,
                 order: Optional[SearchOrder] = None,
                 limit: Optional[int] = None,
                 cursor: Optional[str] = None) -> SearchResult[AsyncSandbox]
```

Search sandboxes across every region (`GET /sandboxes/search`), one page.

Every parameter is optional and they combine as AND; `None` omits a
filter, while an empty `states` / `sandbox_class` / `region` list
or empty `labels` is refused (`BadRequestError`) rather than
read as "no filter". `q` is free text
matched word by word: a sandbox matches when any word of `q` is a
word of its name or image reference (whole words, no prefix matching),
and a `q` shaped like a sandbox id also matches that sandbox. Results
follow `sort` / `order` only, never relevance.
`name_prefix`/`id_prefix` match
the start of the name or id; `states`, `sandbox_class` and
`region` accept a single value or a list (any-of). A `region` that
contains other regions (a geo group, or `earth`) matches every
region inside it. `states` are the
SDK's sandbox states (`started`, `stopped`, `error`, ...), each
sent as the API status names it covers; `"unknown"` is refused.
`persistent` filters by persistence (`None` omits the filter);
`spot` filters by spot tier. `labels` is a containment match;
the `min_*`/`max_*` bounds are
inclusive, `*_start_at` timestamp bounds are inclusive, and
`*_end_at` bounds are exclusive. Timestamps accept RFC 3339 timestamps
without a leap second (year 0001-9999, a real calendar date) or
`datetime` objects (naive values are taken as UTC). `sort` defaults
to `created_at` and `order` to `desc`; `limit` must be an
integer from 1 to 200, else `BadRequestError` before any
request. Returns a `SearchResult` whose `items`
are the same `AsyncSandbox` handles `list` returns.

Consistency: search is **eventually consistent**. Results may be briefly
stale after a create, update or delete, so a sandbox you
just created may not be in the result yet — use `get` for
read-your-writes. Results span every region.

Cursor: `next_cursor` is opaque and bound to the exact filter and sort
that produced it — presenting it with a different filter or sort is a
400, never a silent reset. Paging is best-effort under concurrent
mutation: each page reflects current results, so a sandbox whose sort field
(`status`, `name`, `memory_mib`, `updated_at`, ...) changes between
two page fetches can appear on both pages or on neither, and creates or
deletes mid-walk shift later pages.

Errors: 400 (`BadRequestError`) for a malformed or mismatched
cursor, an unknown `sandbox_class`/`sort` value or region, a
non-object `labels` or one with an empty key, or a `min` above its
`max`; 501
(`SearchNotConfiguredError` with
`code == "SEARCH_NOT_CONFIGURED"`) when the API has search
disabled; 503 (`SearchUnavailableError` with
`code == "SEARCH_UNAVAILABLE"`) when search is unavailable. On 501
callers may fall back to `list`, which reads the plain list
route on a deployment without search.

#### AsyncDaytonaV2Client.iter

```python
async def iter(*,
               cursor: Optional[str] = None,
               limit: Optional[int] = None) -> AsyncIterator[AsyncSandbox]
```

Every sandbox, walking `list` page by page (`limit` is the page size).

A page read that fails transiently (a dropped connection, or HTTP
429 other than `LIMIT_EXCEEDED`, 502, 503 or 504) is tried again,
up to three reads; a server retry hint above 10 seconds ends the walk
without a retry. The error the walk itself raises carries
`page_cursor`, the cursor of the page that failed:
`iter(cursor=error.page_cursor)` resumes with that page, after the
items already yielded (`None`: the walk's first page).

#### AsyncDaytonaV2Client.search\_iter

```python
async def search_iter(*,
                      q: Optional[str] = None,
                      name_prefix: Optional[str] = None,
                      id_prefix: Optional[str] = None,
                      states: Optional[Union[SearchSandboxState, Sequence[SearchSandboxState]]] = None,
                      sandbox_class: Optional[Union[SandboxClass, Sequence[SandboxClass]]] = None,
                      region: Optional[Union[str, Sequence[str]]] = None,
                      image_ref: Optional[str] = None,
                      image_ref_prefix: Optional[str] = None,
                      labels: Optional[Mapping[str, str]] = None,
                      persistent: Optional[bool] = None,
                      spot: Optional[bool] = None,
                      forked_from: Optional[str] = None,
                      min_cores: Optional[float] = None,
                      max_cores: Optional[float] = None,
                      min_memory_mib: Optional[int] = None,
                      max_memory_mib: Optional[int] = None,
                      min_disk_mib: Optional[int] = None,
                      max_disk_mib: Optional[int] = None,
                      created_start_at: Optional[SearchTimestamp] = None,
                      created_end_at: Optional[SearchTimestamp] = None,
                      updated_start_at: Optional[SearchTimestamp] = None,
                      updated_end_at: Optional[SearchTimestamp] = None,
                      last_activity_start_at: Optional[SearchTimestamp] = None,
                      last_activity_end_at: Optional[SearchTimestamp] = None,
                      sort: Optional[SearchSort] = None,
                      order: Optional[SearchOrder] = None,
                      limit: Optional[int] = None,
                      cursor: Optional[str] = None) -> AsyncIterator[AsyncSandbox]
```

Every sandbox `search` matches, walking its pages one by one.

Takes `search`'s filters, sort and order (`limit` is the page
size; `cursor` starts the walk at that page) and reads one page per
step, only as far as the caller iterates. Pages are retried and
resumed as `iter`'s are: a transient failure is read again, up
to three reads, and the error that ends the walk carries
`page_cursor`; `search_iter(..., cursor=error.page_cursor)` with
the same filters resumes with that page. A next cursor already seen
ends the walk. Search is eventually consistent (see `search`).

#### AsyncDaytonaV2Client.start

```python
async def start(sandbox: Union[AsyncSandbox, str],
                /,
                *,
                timeout: float = 60,
                queue_timeout_seconds: Optional[int] = None) -> None
```

Submit a cold start without a preflight read, by handle or id; see `AsyncSandbox.start`.

#### AsyncDaytonaV2Client.stop

```python
async def stop(sandbox: Union[AsyncSandbox, str], /, *, timeout: float = 60) -> None
```

Stop a sandbox by handle or id and wait until it is stopped (also cancels a start
still waiting for capacity, keeping data); see `AsyncSandbox.stop`.

#### AsyncDaytonaV2Client.pause

```python
async def pause(sandbox: Union[AsyncSandbox, str], /, *, timeout: float = 60) -> None
```

Pause a sandbox by handle or id; see `AsyncSandbox.pause`.

#### AsyncDaytonaV2Client.resume

```python
async def resume(sandbox: Union[AsyncSandbox, str],
                 /,
                 *,
                 timeout: float = 60,
                 queue_timeout_seconds: Optional[int] = None) -> None
```

Restore paused memory by handle or id; see `AsyncSandbox.resume`.

#### AsyncDaytonaV2Client.restart

```python
async def restart(sandbox: Union[AsyncSandbox, str],
                  /,
                  *,
                  timeout: float = 60,
                  queue_timeout_seconds: Optional[int] = None) -> None
```

Restart a sandbox by handle or id; see `AsyncSandbox.restart`.

#### AsyncDaytonaV2Client.delete

```python
async def delete(sandbox: Union[AsyncSandbox, str], /, *, timeout: float = 60) -> None
```

Delete a sandbox by handle or id and wait until it is destroyed (also cancels a queued
create); see `AsyncSandbox.delete`.

#### AsyncDaytonaV2Client.close

```python
async def close() -> None
```

Close HTTP resources; new requests on this client or its handles raise
`ClientClosedError`. Close the root to let later `root.v2` access
build a fresh client.

## LifecyclePolicyOptions

```python
class LifecyclePolicyOptions(TypedDict, total=False)
```

Per-sandbox lifecycle policy: a wall-clock timeout and an idle timeout,
each paired with the action it fires.

`timeout_seconds` (`>= 1`, never disabled) fires `on_timeout` that many
seconds after create, after a `daytona.v2.Sandbox.update_lifecycle_policy` that
supplies it, and again after every accepted transition to running (start,
resume) — the full budget re-arms each time. Omitted `on_timeout`
resolves to the server's class default.

`idle_expiry_seconds` is opt-in and fires `on_idle_timeout` after that many
seconds without activity; `DISABLED` clears it. `on_idle_timeout` has
no default — arming `idle_expiry_seconds` from nothing requires it.

At Linux create, each field you omit is inherited from the project's
lifecycle defaults (set in the dashboard's project settings), then — for
`timeout_seconds` only — from the platform default timeout when enabled.
macOS creates use platform defaults, not project defaults.
An action follows its own interval: a
`timeout_seconds` you pass without `on_timeout` gets the class default, not
the project's action. Pass `DISABLED` as `idle_expiry_seconds` to opt
out of an inherited idle timeout. Project defaults apply to new sandboxes
only; `daytona.v2.Sandbox.update_lifecycle_policy` never consults them.

Settings unavailable for the sandbox's class and persistence are rejected before
sending the request. `delete` is available everywhere; `stop` requires
persistence and is unavailable on GPU sandboxes. `pause` requires a
persistent Linux sandbox. Pause macOS explicitly with `daytona.v2.Sandbox.pause`.
`wake_on_request=True` requires persistent Linux; incoming authenticated toolbox, SSH and private-preview
requests start a stopped or resume a paused sandbox. `False` disables it.

A deadline is the earliest time its action runs, not an exact time: the
platform acts on it shortly after it passes, so a sandbox can still be
running for some seconds after `timeout_at` / `idle_timeout_at`.

**Attributes**:

- `timeout_seconds` _int_
- `on_timeout` _LifecycleAction_
- `idle_expiry_seconds` _int_
- `on_idle_timeout` _LifecycleAction_
- `wake_on_request` _bool_

## ListResult

```python
@dataclass(frozen=True, init=False)
class ListResult(Generic[T])
```

One page of a cursor-paginated list: `items` and the `next_cursor`
to pass for the next page (`None` on the last one). Immutable: `items`
is a tuple (any iterable passed in is copied into one). Keyword-only, and
not iterable: `.items` is the one way to the entries, as in TypeScript.

**Attributes**:

- `items` _Tuple\[T, ...\]_
- `next_cursor` _Optional\[str\] = None_

#### ListResult.\_\_init\_\_

```python
def __init__(*, items: Iterable[T], next_cursor: Optional[str] = None) -> None
```

## Resources

```python
@dataclass(frozen=True, kw_only=True)
class Resources()
```

Linux/GPU resources; CPU is cores (1 core = 2 vCPUs), sizes are integer MiB.

`cpu`/`memory_mib`/`disk_mib` are the request: what is reserved and billed as a
floor. `cpu_max`/`memory_max_mib`/`disk_max_mib` are the limits, the system
cap when omitted: the sandbox boots with `cpu_max * 2` vCPUs. Linux memory can
start smaller and grow on demand up to `memory_max_mib` (see
`AsyncDaytona.create`, "Visible resources"). A GPU sandbox holds all its
memory from boot; `memory_max_mib`, when given, equals `memory_mib`.
Set each limit equal to its request for a fixed shape. Requests below the platform minimums are raised
to them, so a fixed shape below a minimum is refused. `cpu_max` is a
multiple of 0.5 cores: the sandbox boots `cpu_max * 2` vCPUs. A memory or
disk MiB value must be an integer between 1 and 2147483647.

**Attributes**:

- `cpu` _Optional\[float\] = None_
- `cpu_max` _Optional\[float\] = None_
- `memory` _Optional\[float\] = None_
- `memory_max` _Optional\[float\] = None_
- `disk` _Optional\[float\] = None_
- `disk_max` _Optional\[float\] = None_
- `memory_mib` _Optional\[int\] = None_
- `memory_max_mib` _Optional\[int\] = None_
- `disk_mib` _Optional\[int\] = None_
- `disk_max_mib` _Optional\[int\] = None_

## NetworkPolicyInput

```python
class NetworkPolicyInput(TypedDict, total=False)
```

**Attributes**:

- `block_all` _bool \| None_
- `allow_cidrs` _Sequence\[str\]_
- `allow_domains` _Optional\[Sequence\[str\]\]_
- `outbound_proxy` _Optional\[OutboundProxyInput\]_
- `passthrough_domains` _Sequence\[str\]_

## NetworkPolicy

```python
@dataclass(frozen=True, kw_only=True)
class NetworkPolicy()
```

**Attributes**:

- `version` _int_
- `block_all` _bool = False_
- `allow_cidrs` _tuple\[str, ...\] = ()_
- `allow_domains` _Optional\[tuple\[str, ...\]\] = None_
- `outbound_proxy` _Optional\[OutboundProxy\] = None_
- `passthrough_domains` _tuple\[str, ...\] = ()_

## NetworkPolicyInfo

```python
@dataclass(frozen=True, kw_only=True)
class NetworkPolicyInfo()
```

**Attributes**:

- `desired` _Optional\[NetworkPolicy\]_
- `desired_revision` _int_
- `etag` _str_
- `applied` _Optional\[NetworkPolicy\] = None_
- `applied_revision` _Optional\[int\] = None_
- `applied_start_id` _Optional\[str\] = None_
- `status` _Optional\[str\] = None_
- `error` _Optional\[str\] = None_

## SnapshotRef

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class SnapshotRef()
```

**Attributes**:

- `id` _str_
- `name` _Optional\[str\] = None_

## ProjectBudget

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectBudget()
```

The monthly spend budget of a project, in US cents at list price.

`monthly_limit_cents` is `None` when no budget is set. `spent_cents`
and `evaluated_at` are `None` until the first evaluation of the period;
`exceeded_at` is set once the project reaches its budget and `stop_at`
is when its grace period ends.

**Attributes**:

- `period_start_date` _Optional\[date\] = None_
- `monthly_limit_cents` _Optional\[int\] = None_
- `spent_cents` _Optional\[int\] = None_
- `created_at` _Optional\[datetime\] = None_
- `updated_at` _Optional\[datetime\] = None_
- `evaluated_at` _Optional\[datetime\] = None_
- `exceeded_at` _Optional\[datetime\] = None_
- `stop_at` _Optional\[datetime\] = None_

## AuditActionGroup

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class AuditActionGroup()
```

The actions the audit log can record against one target type.

**Attributes**:

- `target_type` _str_
- `actions` _tuple\[str, ...\]_

## AuditActionList

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class AuditActionList()
```

**Attributes**:

- `targets` _tuple\[AuditActionGroup, ...\]_

## RegistryImageSource

```python
@dataclass(frozen=True, kw_only=True, slots=True)
class RegistryImageSource()
```

An image imported from a registry reference.

**Attributes**:

- `ref` _str_
- `type` _Literal\['registry'\] = 'registry'_

## NamedImageSource

```python
@dataclass(frozen=True, kw_only=True, slots=True)
class NamedImageSource()
```

An image that names another image.

**Attributes**:

- `name` _str_
- `type` _Literal\['named'\] = 'named'_

## ManifestImageSource

```python
@dataclass(frozen=True, kw_only=True, slots=True)
class ManifestImageSource()
```

An image described by a named manifest.

**Attributes**:

- `name` _str_
- `type` _Literal\['manifest'\] = 'manifest'_

## ListSandboxesOptions

```python
@dataclass(frozen=True, kw_only=True)
class ListSandboxesOptions()
```

Every `Daytona.list()` / `iter()` parameter: one page of sandboxes.

**Attributes**:

- `cursor` _Optional\[str\] = None_
- `limit` _Optional\[int\] = None_

## GpuType

```python
class GpuType(str, Enum)
```

GPU types the platform offers, for `AsyncDaytona.create_gpu` and
to compare with a sandbox's `gpu_type`.

Open: a `str` enum, so `GpuType.GB10 == "gb10"`, and `create_gpu`
also takes any other type name as a plain string, sent unchanged. A type
the platform adds later works before this SDK lists it, and a sandbox
reports it as the plain string.

**Attributes**:

- `GB10` _'gb10'_ - NVIDIA DGX Spark (GB10): a whole Spark, one GPU.
- `H100` _'h100'_ - NVIDIA H100.
- `RTX_PRO_6000` _'rtx-pro-6000'_ - NVIDIA RTX PRO 6000.

## MacosResources

```python
@dataclass(frozen=True, kw_only=True)
class MacosResources()
```

macOS sandbox size; each omitted value uses the Mac model's default size.

`cpu` is physical Mac CPU cores (Apple Silicon has no SMT), at least 4.
`memory_mib` is integer MiB, at least 4096; `disk_mib` is integer MiB,
at least 81920, macOS included. Both are at most 2147483647.
Omitted values use the model's `default_size` (`mac_models.list()`); a
create from a captured image that omits disk sizing gets the image's disk size. The size is fixed
at creation.

**Attributes**:

- `cpu` _Optional\[int\] = None_
- `memory` _Optional\[float\] = None_
- `disk` _Optional\[float\] = None_
- `memory_mib` _Optional\[int\] = None_
- `disk_mib` _Optional\[int\] = None_

## OutboundProxyInput

```python
class OutboundProxyInput(TypedDict)
```

The HTTP or HTTPS forward proxy a network policy sends web egress through.

`url` is `http://` or `https://`, a host and an optional port.
`credentials_secret` names a project secret whose value is
`username:password`, sent to the proxy as basic proxy authorization; it
needs an `https` URL, and the secret's `allowed_domains` must include
the proxy host (`["*"]` for an IP address host). Omitting it, or passing
`None` or `""`, uses the proxy without credentials.

**Attributes**:

- `url` _str_
- `credentials_secret` _NotRequired\[Optional\[str\]\]_

## OutboundProxy

```python
@dataclass(frozen=True, kw_only=True)
class OutboundProxy()
```

The forward proxy a policy sends egress through, as the API reports it.

`url` is normalized (`<scheme>://<host>:<port>`); `credentials_secret`
is `None` when the proxy is used without credentials.

**Attributes**:

- `url` _str_
- `credentials_secret` _Optional\[str\] = None_

## OrganizationLimits

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class OrganizationLimits()
```

An organization's limits and current usage (`get_limits()`).

**Attributes**:

- `sandboxes` _SandboxLimits_
- `image_builds` _ImageBuildLimits_
- `storage` _StorageLimits_
- `secrets_per_project` _UsageLimit_
- `api_keys_per_project` _UsageLimit_
- `api_keys_per_organization` _UsageLimit_
- `sandbox_resources` _Optional\[SandboxResourceLimits\] = None_
- `mac_reservations` _Optional\[UsageLimit\] = None_
- `members` _Optional\[MemberLimits\] = None_

## ProjectApiKey

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectApiKey()
```

An API key's metadata (`current_api_key()`); the token itself is never returned.

**Attributes**:

- `id` _str_
- `name` _str_
- `project_id` _str_
- `project_permissions` _tuple\[str, ...\]_
- `created_at` _datetime_
- `context` _ProjectApiKeyContext_
- `created_by` _Optional\[str\] = None_
- `expires_at` _Optional\[datetime\] = None_
- `last_used_at` _Optional\[datetime\] = None_
- `revoked_at` _Optional\[datetime\] = None_
- `key_prefix` _Optional\[str\] = None_
- `key_suffix` _Optional\[str\] = None_
- `service_account_id` _Optional\[str\] = None_
- `service_account_name` _Optional\[str\] = None_

## MemberLimits

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class MemberLimits()
```

**Attributes**:

- `limit` _Optional\[int\]_
- `usage` _int_
- `pending_invitations` _int_

## V0\_API\_URL: `Final[str]`

```python
V0_API_URL = 'https://app.daytona.io/api'
```

## DEFAULT\_V2\_API\_URL: `Final[str]`

```python
DEFAULT_V2_API_URL = 'https://api.daytona.com'
```

## JsonValue

```python
JsonValue = Union[JsonScalar, Sequence['JsonValue'], Mapping[str, 'JsonValue']]
```

## CpuArch

```python
CpuArch = Literal['amd64', 'arm64']
```

## SnapshotClass

```python
SnapshotClass = Literal['linux', 'unknown']
```

## SnapshotKind

```python
SnapshotKind = Literal['full', 'unknown']
```

## LifecycleAction

```python
LifecycleAction = Literal['stop', 'pause', 'delete']
```

The action a lifecycle trigger fires: `on_timeout` / `on_idle_timeout`.

Available actions depend on the sandbox's class and persistence; unsupported settings
are rejected before sending the request.

## DISABLED: `int`

```python
DISABLED = -1
```

Clears `LifecyclePolicyOptions.idle_expiry_seconds` — and only that field.

`idle_expiry_seconds` value space, identical at create and on
`daytona.v2.Sandbox.update_lifecycle_policy`: omitted = unchanged (update) /
disabled (create); `DISABLED` (-1) = clear the idle pair (`on_idle_timeout`
with it); `n > 0` = seconds, a value below 60 raised to 60 server-side and
read back raised; `0` and anything below -1 are rejected.

`timeout_seconds` does NOT accept it: the timeout cannot be disabled, so
`timeout_seconds` must be `>= 1` (`-1` and `0` are rejected).

## RegistryKind

```python
RegistryKind = Literal['basic', 'ghcr', 'gcr', 'ecr', 'ecr_role', 'unknown']
```

How a registry credential authenticates; `unknown` for a kind this
release does not know (the wire string is on `raw_kind`).
