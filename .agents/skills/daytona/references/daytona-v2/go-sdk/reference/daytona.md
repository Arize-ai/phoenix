# Daytona (Go SDK reference)

## Contents

- [Client](#client)
- [AuditActionGroup](#auditactiongroup)
- [AuditActionList](#auditactionlist)
- [CreateFromBuildOptions](#createfrombuildoptions)
- [CreateFromSnapshotOptions](#createfromsnapshotoptions)
- [CreateMacOSOptions](#createmacosoptions)
- [CreateOptions](#createoptions)
- [GetLimitsOptions](#getlimitsoptions)
- [IfMatchOptions](#ifmatchoptions)
- [ImageBuildLimits](#imagebuildlimits)
- [JSONValue](#jsonvalue)
- [LifecycleAction](#lifecycleaction)
- [LifecyclePolicyOptions](#lifecyclepolicyoptions)
- [LifecycleWaitOptions](#lifecyclewaitoptions)
- [ListSandboxesOptions](#listsandboxesoptions)
- [MacOSResources](#macosresources)
- [MemberLimits](#memberlimits)
- [NetworkPolicy](#networkpolicy)
- [NetworkPolicyInfo](#networkpolicyinfo)
- [NetworkPolicySpec](#networkpolicyspec)
- [Option](#option)
- [OrganizationLimits](#organizationlimits)
- [OutboundProxy](#outboundproxy)
- [OutboundProxySpec](#outboundproxyspec)
- [Page](#page)
- [PortMapping](#portmapping)
- [ProjectAPIKey](#projectapikey)
- [ProjectAPIKeyContext](#projectapikeycontext)
- [ProjectBudget](#projectbudget)
- [RegistryKind](#registrykind)
- [Resources](#resources)
- [SandboxEventsConfig](#sandboxeventsconfig)
- [SandboxLimits](#sandboxlimits)
- [SandboxResourceLimits](#sandboxresourcelimits)
- [SandboxTimeoutLimits](#sandboxtimeoutlimits)
- [SearchPage](#searchpage)
- [StorageLimits](#storagelimits)
- [TotalRelation](#totalrelation)
- [UsageLimit](#usagelimit)
- [VolumeMount](#volumemount)
- [NoWait, …](#nowait-)
- [DefaultAPIURL](#defaultapiurl)

## Client

```go
type Client struct {
	// contains filtered or unexported fields
}
```

Client is a concurrency-safe Daytona client. Construct it with New and close
it when finished. Its zero value is not usable.

#### New

```go
func New(opts ...Option) (*Client, error)
```

New resolves options and environment without making a network request.
Exactly one API key or JWT is required. JWT authentication also requires a
project ID. Invalid configuration returns ErrBadRequest; missing credentials
return ErrAuthentication.

**Example**:

```go
client, err := daytona.New(daytona.WithRequestTimeout(2 * time.Minute))
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
```

#### Client.Close

```go
func (c *Client) Close() error
```

Close cancels outstanding work and releases SDK-owned idle connections.
It is idempotent. New calls through this client or its handles return
ErrClientClosed. Injected transports remain owned by the caller.

#### Client.Create

```go
func (c *Client) Create(ctx context.Context, image string, opts *CreateOptions) (*Sandbox, error)
```

Create creates a Linux sandbox from an image of this project, by name or
img_ ID. Empty image boots the platform default image (Python 3 included),
where the deployment configures one; otherwise the create fails with
DEFAULT_IMAGE_NOT_CONFIGURED, so register an image first.
A registry reference such as "python:3.12" is not a create source: import it
once with client.Images().Pull and create from the returned image's name or
ID (an unknown image returns ErrImageNotFound). Whitespace-only images return
ErrBadRequest, as do invalid UTF-8 image identifiers.

HTTP 503 (any code) and 429 (except LIMIT_EXCEEDED) refusals are retried
within Wait, whose default is 60 seconds. Refused attempts and retry pauses
reduce readiness; the accepted request's duration does not.
NoWait disables retries; WaitForever removes the SDK deadline. Retries reuse
the same body and idempotency key. A server retry hint (including zero) sets
the pause; without one, it is 1 second doubling to 10 seconds. A retry that
cannot fit after the full pause returns the last refusal unchanged. Admitted
requests keep the request timeout they would have without retries and the
caller context, even if they outlast Wait;
ambiguous transport failures are never retried automatically.

Waiting for capacity is normal: the API may accept the create as queued
(HTTP 202) and place it when capacity frees up, within CreateTimeout, whose
server default is the organization's default queue timeout when one is set,
otherwise one day (86400 seconds; Info().CreateTimeoutAt is the deadline,
when the API reports it). No queue position or estimate is reported. A short CreateTimeout
(for example 10 to 30 seconds) is the fail-fast choice for callers that fail
over to another region. A create never placed in time returns
*QueueTimeoutError (errors.Is ErrTimeout and ErrConflict; errors.As also
finds its *SandboxTerminalStateError, reason queue_timed_out); one that was
placed but did not boot in time returns *SandboxTerminalStateError with
reason boot_timed_out. A retry with the same idempotency key within one hour
of that failure returns the same failed sandbox and the same error: retry
elsewhere with a new key, or delete it first. Delete cancels a queued create.
LIMIT_EXCEEDED (429) is never retried; today it reports the running quota
(LimitName names it). Once above-quota work queues, it is returned only when
the queued backlog is also full (LimitName "max_queued_vms"), so do not rely
on it firing at the running quota.

Once accepted, error, destroying or destroyed returns *SandboxTerminalStateError
with Operation "create", SandboxID, the raw status and any server reason, as
does a failed create other than the queue's timeout.
A terminal create response fails immediately, even with NoWait or a spent hold.
A sandbox not found during the wait reports destroyed with no raw status.
A wait that times out or otherwise fails a read returns the last observed
handle with a nil error; check State() or Info() before using it. If the server
accepted the request, the returned *Sandbox is non-nil even when err is non-nil:
delete it or keep it. Caller cancellation or deadline expiry remains reachable
through errors.Is. A lost POST response
returns SandboxCreateConnectionError or SandboxCreateRequestTimeoutError,
carrying the idempotency key to reuse with identical options, including when
the caller's context interrupted the POST.
SandboxCreateConnectionError can also report a failure before the POST was
sent, such as bearer exchange failure or client closure. Retrying with the
carried key and identical options is safe in either case.
A name derives a stable idempotency key: repeating it returns the same sandbox,
even after failure, until that sandbox is deleted. Use the non-nil handle or
SandboxTerminalStateError.SandboxID to recover it with Get or delete it.

The handle holds what the create response reports (ID, name, state, image,
reservation and, when reported, the lifecycle policy) plus what the request
fixed (class, region, an img_ ID you passed) until something reads the
sandbox. A create returns with no wait and no read when the response already
reports the sandbox started, with NoWait, or when refused attempts, retry
pauses and the server hold (wait_cap_seconds) used up a finite wait.
Otherwise it waits as every wait
does (the README's "How waits work"): a target state the events stream
reports ends it with no further request, except that a macOS sandbox seen
reaching started is read once more for its boot mode and reservation; a
terminal report gets a first
confirming read while budget remains (none with the budget spent, and a
failed read keeps the reported state; a read that no longer finds the
sandbox is not a failed read: it confirms a reported destroyed, and
otherwise ends the wait as not found), and a report that read refutes is
read again on a back-off while the stream repeats it; the final check of a
bounded wait the stream decides may read once; and the batched reads poll
while no socket can decide (a wait read in batches has no final check).
A plain read it makes (a confirming read made alone) refreshes every detail
field; a batched read (confirming reads made together included) updates
only the fields its item carries, so detail fields it omits stay
unknown. A spent budget or a failed read other than a missing sandbox returns
the handle with a nil error; a terminal state returns the handle and its error.
The fallback batch rounds retry a transient failure within the budget; the
confirming reads and the final check's read do not. The caller's
cancellation or context deadline is returned.
Call Refresh before reading Info().Resources, Info().Labels or other detail
fields. Inside the sandbox, nproc reports the CPU limit
(Resources.CPUMax * 2 vCPUs), while memory can start near
the guarantee and grow on demand up to the memory limit: /proc/meminfo shows
the memory present now, and Metrics reports the limit as the total.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
ctx := context.Background()
sandbox, err := client.Create(ctx, "", nil)
if sandbox != nil {
	defer deleteSandbox(ctx, sandbox)
}
if err != nil {
	log.Print(err)
	return
}
// An accepted create can return before the sandbox is running.
log.Printf("created %s in state %s", sandbox.ID(), sandbox.State())

func deleteSandbox(ctx context.Context, sandbox *daytona.Sandbox) {
	if err := sandbox.Delete(context.WithoutCancel(ctx), nil); err != nil {
		log.Print(err)
	}
}
```

**Example** (resources):

```go
client, err := daytona.New()
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
ctx := context.Background()
sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{
	Resources: &daytona.Resources{CPU: 2, MemoryMiB: 4096, DiskMiB: 8192},
	LifecyclePolicy: &daytona.LifecyclePolicyOptions{
		Timeout: time.Hour, OnTimeout: daytona.LifecycleActionDelete,
		IdleExpiry: 5 * time.Minute, OnIdleTimeout: daytona.LifecycleActionDelete,
	},
})
if sandbox != nil {
	defer deleteSandbox(ctx, sandbox)
}
if err != nil {
	log.Print(err)
	return
}
log.Printf("sandbox %s: %s", sandbox.ID(), sandbox.State())

func deleteSandbox(ctx context.Context, sandbox *daytona.Sandbox) {
	if err := sandbox.Delete(context.WithoutCancel(ctx), nil); err != nil {
		log.Print(err)
	}
}
```

#### Client.CreateFromBuild

```go
func (c *Client) CreateFromBuild(
	ctx context.Context, builder *ImageBuilder, opts *CreateFromBuildOptions,
) (*Sandbox, error)
```

CreateFromBuild builds an anonymous image, waits until ready, then creates a
Linux sandbox from its ID. All create options and the name-derived idempotency
key are prepared before build options are validated or any billed request is
sent. A nil builder or invalid option returns ErrBadRequest without a request.
Region and CPUArch select both build and sandbox placement.

BuildTimeout has its own readiness budget; it never consumes the sandbox's
Wait budget. For a Dockerfile build, a positive CreateTimeout covers builder
queueing and sandbox capacity waiting, excluding the build's reported run time
(with no LastBuild reported, the whole image wait counts). Its clock starts after build
submission and the initial lookup. While the image is pending, it also bounds
readiness polls (queued counts as pending). Once any other state is observed, including an unknown
state, only BuildTimeout bounds readiness, even if a later report is pending.
At readiness, elapsed time less LastBuild.Duration (zero when absent), clamped to zero,
is deducted from CreateTimeout, rounding the remainder down to whole seconds.
That remaining budget replaces the positive CreateTimeout for sandbox create;
the sandbox's Wait budget is unchanged.
Spending the budget while pending or finding less than one second left at
readiness returns ImageBuildTimeoutError with ImageID and creates no sandbox.
An explicit zero CreateTimeout returns ErrBadRequest before build submission,
for any builder. An omitted
CreateTimeout leaves the server default for the sandbox step only;
WaitForever (-1 on the wire) selects its server maximum for that step only.
For a bare registry import, only BuildTimeout bounds the image wait; the full
create timeout applies to the sandbox step.
A failed build returns ImageBuildFailedError, including its image
ID; an exhausted build budget returns ImageBuildTimeoutError, which names
the still-building image and matches ErrRequestTimeout. Neither creates a
sandbox. A suspended organization (ErrOrgSuspended) or a project at its
monthly budget (ErrProjectBudgetExceeded) refuses a new Dockerfile build; a
bare registry builder is an import, not refused there, and only the sandbox
create can refuse it. Caller context cancellation applies to both stages.

A Dockerfile build may wait for a builder (queued); one the server gives up
on returns ImageBuildTimeoutError with Reason "queue_timed_out", and no
sandbox is created.

After image readiness, errors and returned handles behave exactly as Create
(including queueing and *QueueTimeoutError):
an accepted create returns its last observed handle even when its wait fails.
Keep or delete every non-nil handle, including on caller cancellation; a lost
create response carries the idempotency key in its uncertain-request error.
The image is not deleted automatically; a returned sandbox's Info().Image
identifies it. Delete sandboxes before deleting their images.
Only the sandbox submission retries capacity refusals as on Create, sharing
its Wait with submission and readiness; NoWait disables those retries. The
build has its separate BuildTimeout budget and is not resubmitted.

**Example**:

```go
ctx := context.Background()
client, err := daytona.New()
if err != nil {
	fmt.Println(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		fmt.Println(closeErr)
	}
}()

builder := daytona.NewImageBuilder("python:3.12-slim").PipInstall("six==1.17.0")
sandbox, err := client.CreateFromBuild(ctx, builder, &daytona.CreateFromBuildOptions{
	CreateOptions: daytona.CreateOptions{Wait: time.Minute},
	BuildTimeout:  4 * time.Minute,
	IdleExpiry:    time.Hour, // The anonymous image expires when idle.
})
if sandbox != nil {
	defer func() {
		if deleteErr := sandbox.Delete(context.WithoutCancel(ctx), nil); deleteErr != nil {
			fmt.Println(deleteErr)
		}
	}()
}
if err != nil {
	fmt.Println(err)
	return
}
result, err := sandbox.Exec(ctx, `python3 -c "import six; print(six.__version__)"`, nil)
if err != nil {
	fmt.Println(err)
	return
}
fmt.Print(result.Stdout)
```

#### Client.CreateFromSnapshot

```go
func (c *Client) CreateFromSnapshot(
	ctx context.Context, snapshot string, opts *CreateFromSnapshotOptions,
) (*Sandbox, error)
```

CreateFromSnapshot restores a Linux sandbox from a snapshot name or ID.
Snapshot cannot be blank or invalid UTF-8. Wait and uncertain-request errors behave as on Create;
resource sizing is carried by the snapshot. Queueing, CreateTimeout and
*QueueTimeoutError behave as on Create.
Terminal states and a missing sandbox return *SandboxTerminalStateError and
the accepted handle, as on Create. Other read failures and a spent wait budget
return the handle with a nil error. Caller cancellation and deadline expiry remain errors.
Capacity refusals retry as on Create, with the same body and key;
refused attempts and retry pauses reduce readiness. NoWait disables retries.

#### Client.CreateGPU

```go
func (c *Client) CreateGPU(ctx context.Context, image string, opts *CreateGPUOptions) (*Sandbox, error)
```

CreateGPU creates a GPU sandbox (POST /sandboxes/gpu) from a registered
image name or img_ ID. Image cannot be blank or invalid UTF-8. Only the
GPU type names' encoding is checked locally (valid UTF-8); the API
validates the GPU types and count and returns ErrBadRequest with the valid
values.

GPUTypeGB10 takes a whole NVIDIA DGX Spark. The API currently refuses with
ErrBadRequest a GB10 create whose GPUCount is not 1, whose GPUType lists
GB10 beside another type, whose image was not imported from a registry, or
that sets Env, Secrets, SecretAttachments, User, Ports or Volumes. A Spark
runs one sandbox at a time: when every Spark in the region holds one, the
create returns ErrServiceUnavailable, which is retryable.

The returned handle's Info().Class stays empty until a read of the sandbox
reports it (Refresh, or a read made by the wait): the class can depend on the
type the API picked (a GB10 sandbox is expected to report
SandboxClassLinux). A
waiting Fork reads it first, as it does for any handle whose class is not
known.

Creating GPU sandboxes requires GPU access enabled for the organization;
otherwise the API returns ErrFeatureNotEnabled. While its GPU access is
under review the API returns ErrGPUAccessUnderReview, and without a paid
balance that covers GPU usage ErrInsufficientBalance. The wait, the returned
handle and uncertain-request errors behave as on Create, and so do
queueing, CreateTimeout (default the organization's default queue timeout
when one is set, otherwise one day) and *QueueTimeoutError.
Capacity refusals retry as on Create, with the same body and key;
refused attempts and retry pauses reduce readiness. NoWait disables retries.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
ctx := context.Background()
// A whole DGX Spark, from an image imported from a registry.
sandbox, err := client.CreateGPU(ctx, "img_abc", &daytona.CreateGPUOptions{
	GPUType: []daytona.GPUType{daytona.GPUTypeGB10},
})
if sandbox != nil {
	defer deleteSandbox(ctx, sandbox)
}
if err != nil {
	log.Print(err)
	return
}
result, err := sandbox.Exec(ctx, "nvidia-smi", nil)
if err != nil {
	log.Print(err)
	return
}
log.Print(result.Stdout)
// A read reports the class and the GPU type the sandbox was placed on.
if refreshErr := sandbox.Refresh(ctx); refreshErr != nil {
	log.Print(refreshErr)
	return
}
log.Print(sandbox.Info().Class, " ", sandbox.Info().GPUType)

func deleteSandbox(ctx context.Context, sandbox *daytona.Sandbox) {
	if err := sandbox.Delete(context.WithoutCancel(ctx), nil); err != nil {
		log.Print(err)
	}
}
```

#### Client.CreateMacOS

```go
func (c *Client) CreateMacOS(ctx context.Context, image string, opts *CreateMacOSOptions) (*Sandbox, error)
```

CreateMacOS creates a macOS sandbox from an image name or ID. Image cannot be
blank or invalid UTF-8. Wait and uncertain-request errors behave as on Create. macOS CPU and
sizing minima are checked locally; reservation availability is decided by the API.
Queueing, CreateTimeout (default the organization's default queue timeout
when one is set, otherwise one day) and *QueueTimeoutError behave as on
Create.
Terminal states and a missing sandbox return *SandboxTerminalStateError and
the accepted handle, as on Create. Other read failures and a spent wait budget
return the handle with a nil error. Caller cancellation and deadline expiry remain errors.
Capacity refusals retry as on Create, with the same body and key;
refused attempts and retry pauses reduce readiness. NoWait disables retries.

#### Client.CurrentAPIKey

```go
func (c *Client) CurrentAPIKey(ctx context.Context) (*ProjectAPIKey, error)
```

CurrentAPIKey describes the API key used to authenticate this client.
The token itself is never returned. Malformed responses return ErrBadRequest.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
key, err := client.CurrentAPIKey(context.Background())
if err != nil {
	log.Fatal(err)
}
fmt.Println(key.Name, key.Context.ProjectName)
```

#### Client.Delete

```go
func (c *Client) Delete(ctx context.Context, id string, opts *LifecycleWaitOptions) error
```

Delete deletes the sandbox identified by id. See Sandbox.Delete for completion semantics.

#### Client.FindByName

```go
func (c *Client) FindByName(ctx context.Context, name string, opts *FindByNameOptions) ([]*Sandbox, error)
```

FindByName returns every name-label match across all pages, excluding deleted
and deleting sandboxes. Names are not unique. This is the intentional
all-pages exception to the SDK's one-page list methods. A Region other than
the default is also sent as the search's region filter.

#### Client.Get

```go
func (c *Client) Get(ctx context.Context, id string, opts *GetSandboxOptions) (*Sandbox, error)
```

Get fetches a sandbox by ID. It validates input before making a request and
returns ErrNotFound for a missing sandbox.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
sandbox, err := client.Get(context.Background(), "sandbox-id", nil)
if err != nil {
	log.Print(err)
	return
}
fmt.Println(sandbox.ID(), sandbox.State())
```

#### Client.GoString

```go
func (c *Client) GoString() string
```

GoString returns a credential-free diagnostic name.

#### Client.Images

```go
func (c *Client) Images() *Images
```

Images returns the client's image service.

#### Client.Limits

```go
func (c *Client) Limits(ctx context.Context, opts *GetLimitsOptions) (*OrganizationLimits, error)
```

Limits returns organization limits and usage. API-key and platform-token
credentials need read:limits; JWT authentication needs read:organization.
With nil options or an empty OrganizationID, API-key authentication looks up
and caches the key's organization; JWT authentication returns ErrBadRequest.
A nil UsageLimit.Limit means unlimited, except on the deprecated sandbox
total and storage counts, whose limit is not returned; a create that reaches
one is still refused with ErrLimitExceeded (contact support to raise it). Invalid organization IDs and malformed
responses return ErrBadRequest. Context cancellation remains reachable
through errors.Is, including while waiting for a shared organization lookup.
Cancelling one caller does not cancel that lookup for other callers;
Client.Close and the request timeout bound the shared lookup itself.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
limits, err := client.Limits(context.Background(), nil)
if err != nil {
	log.Fatal(err)
}
fmt.Println("Running sandboxes:", limits.Sandboxes.Concurrent.Usage)
if limits.Sandboxes.Concurrent.Limit == nil {
	fmt.Println("No concurrency limit")
}
```

#### Client.List

```go
func (c *Client) List(ctx context.Context, opts *ListSandboxesOptions) (*Page[*Sandbox], error)
```

List returns exactly one page, preferring search and remembering deployments
that do not serve it. Only a 404 or SEARCH_NOT_CONFIGURED 501 enables fallback.

#### Client.ListAll

```go
func (c *Client) ListAll(ctx context.Context, opts *ListSandboxesOptions) iter.Seq2[*Sandbox, error]
```

ListAll traverses pages until exhaustion, a repeated cursor, an error, or
caller cancellation. Breaking iteration makes no further requests. The
total scales with the organization's running quota plus up to ten times
that in queued sandboxes, plus a day of creates that timed out in the queue.

#### Client.ListAuditActions

```go
func (c *Client) ListAuditActions(ctx context.Context) (*AuditActionList, error)
```

ListAuditActions returns all supported audit actions in one response.
Malformed responses return ErrBadRequest; cancellation remains reachable
through errors.Is.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
actions, err := client.ListAuditActions(context.Background())
if err != nil {
	log.Fatal(err)
}
for _, group := range actions.Targets {
	fmt.Println(group.TargetType, group.Actions)
}
```

#### Client.MacModels

```go
func (c *Client) MacModels() *MacModels
```

MacModels returns the client's Mac model service.

#### Client.Pause

```go
func (c *Client) Pause(ctx context.Context, id string, opts *LifecycleWaitOptions) error
```

Pause pauses the sandbox identified by id, waiting up to 60 seconds by default.

#### Client.ProjectBudget

```go
func (c *Client) ProjectBudget(ctx context.Context) (*ProjectBudget, error)
```

ProjectBudget returns the API key project's monthly budget.
The key needs read:spending. An unset budget has nil MonthlyLimitCents and
zero PeriodStartDate. Malformed responses return ErrBadRequest.
While over budget, creating, starting, resuming, restarting or forking a
sandbox, reserving or renewing a Mac, and starting a Dockerfile image build
can return ErrProjectBudgetExceeded.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
budget, err := client.ProjectBudget(context.Background())
if err != nil {
	log.Fatal(err)
}
if budget.MonthlyLimitCents != nil {
	fmt.Println("Monthly budget in cents:", *budget.MonthlyLimitCents)
}
```

#### Client.Registries

```go
func (c *Client) Registries() *Registries
```

Registries returns the project's registry credential service without performing I/O.

#### Client.Reservations

```go
func (c *Client) Reservations() *Reservations
```

Reservations returns the client's concurrency-safe reservation service.

#### Client.Restart

```go
func (c *Client) Restart(ctx context.Context, id string, opts *LifecycleWaitOptions) error
```

Restart restarts the sandbox identified by id, waiting up to 60 seconds by
default. See Sandbox.Restart.

#### Client.Resume

```go
func (c *Client) Resume(ctx context.Context, id string, opts *LifecycleWaitOptions) error
```

Resume resumes the paused sandbox identified by id, preserving memory and
processes and waiting up to 60 seconds by default. See Sandbox.Resume,
including its wait for capacity (QueueTimeout).
Capacity retries share Timeout with readiness as on Sandbox.Resume;
NoWait disables them, WaitForever is unbounded.

#### Client.Search

```go
func (c *Client) Search(ctx context.Context, opts *SearchSandboxesOptions) (*SearchPage[*Sandbox], error)
```

Search returns one page and its hit count. Unlike List it never falls back
when search is unavailable. ErrSearchNotConfigured and ErrSearchUnavailable
distinguish those deployment conditions. Results come in the order of
opts.Sort and opts.Order (creation time, newest first, by default), never by
relevance; opts.Q matches whole words of the name or image reference, and a
Q shaped like a sandbox ID also matches that sandbox.

#### Client.SearchAll

```go
func (c *Client) SearchAll(ctx context.Context, opts *SearchSandboxesOptions) iter.Seq2[*Sandbox, error]
```

SearchAll traverses Search results lazily. The options are snapshotted at the
call; an error is yielded once and terminates iteration. As with ListAll,
the total scales with the running quota plus up to ten times that in queued
sandboxes, plus a day of creates that timed out in the queue.

#### Client.Secrets

```go
func (c *Client) Secrets() *Secrets
```

Secrets returns the project's secret service without performing I/O.

#### Client.Snapshots

```go
func (c *Client) Snapshots() *Snapshots
```

Snapshots returns the client's snapshot service.

#### Client.Start

```go
func (c *Client) Start(ctx context.Context, id string, opts *LifecycleWaitOptions) error
```

Start requests a cold boot of the sandbox identified by id, discarding saved
memory and processes. It submits start without a preflight read and returns
API refusals unchanged once retries end. Capacity retries share Timeout with
readiness as on Sandbox.Start; NoWait disables them, WaitForever is unbounded.
The start may wait for capacity (QueueTimeout) as on Sandbox.Start.

#### Client.Stop

```go
func (c *Client) Stop(ctx context.Context, id string, opts *LifecycleWaitOptions) error
```

Stop stops the sandbox identified by id, waiting up to 60 seconds by default.
It cancels a pending start; see Sandbox.Stop.

#### Client.String

```go
func (c *Client) String() string
```

String returns a credential-free diagnostic name.

#### Client.Volumes

```go
func (c *Client) Volumes() *Volumes
```

Volumes returns the project's volume service without performing I/O.

## AuditActionGroup

```go
type AuditActionGroup struct {
	// TargetType is the open server-defined audit target type.
	TargetType string
	// Actions contains the open server-defined action names.
	Actions []string
}
```

AuditActionGroup lists the audit actions available for a target type.

## AuditActionList

```go
type AuditActionList struct {
	// Targets groups actions by target type.
	Targets []AuditActionGroup
}
```

AuditActionList describes the audit log's supported target types and actions.

## CreateFromBuildOptions

```go
type CreateFromBuildOptions struct {
	// CreateOptions controls the sandbox; Region and CPUArch also apply to the build.
	CreateOptions
	// IdleExpiry sets anonymous image retention, as in BuildImageOptions:
	// zero omits it, WaitForever selects the server maximum, otherwise use
	// positive whole seconds. The sandbox Name does not name the image.
	IdleExpiry time.Duration
	// BuildTimeout bounds image readiness after build submission and its initial
	// lookup, excluding local archiving and upload. Zero or WaitForever has no
	// SDK deadline. The sandbox receives the full CreateOptions.Wait afterward.
	BuildTimeout time.Duration
}
```

CreateFromBuildOptions configures an anonymous image build followed by a
Linux sandbox create. Invalid options return ErrBadRequest before any request.

## CreateFromSnapshotOptions

```go
type CreateFromSnapshotOptions struct {
	// Name stamps labels["name"] and derives a stable idempotency key.
	Name string
	// Labels attaches metadata; a conflicting "name" label is rejected.
	Labels map[string]string
	// Ports requests port forwarding; nil omits it.
	Ports []PortMapping
	// LifecyclePolicy selects automatic lifetime and idle actions.
	LifecyclePolicy *LifecyclePolicyOptions
	// Region selects this create's region; blank or "local" uses the default.
	Region string
	// Wait defaults to 60 seconds; NoWait skips waiting, WaitForever is unbounded.
	// Positive durations must be whole seconds.
	Wait time.Duration
	// CreateTimeout is the server provisioning budget; nil uses its default,
	// zero is explicit, and WaitForever selects the server maximum.
	// The server default is the organization's default queue timeout when one
	// is set, otherwise one day: a create waits that long for capacity
	// before it fails with *QueueTimeoutError. A short budget fails fast.
	CreateTimeout *time.Duration
	// IdempotencyKey identifies a retry; empty derives a named or random key.
	IdempotencyKey string
}
```

CreateFromSnapshotOptions configures a Linux sandbox restored from a snapshot.
Resource sizing, environment, volumes, secrets and persistence come from the
snapshot; persistence cannot be overridden.

## CreateMacOSOptions

```go
type CreateMacOSOptions struct {
	// Name stamps labels["name"] and derives a stable idempotency key.
	Name string
	// Labels attaches metadata; a conflicting "name" label is rejected.
	Labels map[string]string
	// Ports requests port forwarding; nil omits it.
	Ports []PortMapping
	// LifecyclePolicy selects automatic lifetime and idle actions.
	LifecyclePolicy *LifecyclePolicyOptions
	// Region selects this create's region. Whitespace-only values and
	// case-insensitive "local" with surrounding whitespace use the default.
	Region string
	// Wait defaults to 60 seconds; NoWait skips waiting, WaitForever is unbounded.
	// Positive durations must be whole seconds.
	Wait time.Duration
	// CreateTimeout is the server provisioning budget; nil uses its default,
	// zero is explicit, and WaitForever selects the server maximum.
	// The server default is the organization's default queue timeout when one
	// is set, otherwise one day: a create waits that long for capacity
	// before it fails with *QueueTimeoutError. A short budget fails fast.
	CreateTimeout *time.Duration
	// IdempotencyKey identifies a retry; empty derives a named or random key.
	IdempotencyKey string
	// Volumes attaches disk volumes; the API refuses these with Persistent true.
	Volumes []VolumeMount
	// Env sets environment variables; nil omits it and an empty map sends {}.
	// Any code in the sandbox can read them: pass credentials for HTTPS APIs as
	// Secrets instead, which reach only HTTPS requests to each secret's allowed
	// domains and never enter the sandbox.
	Env map[string]string
	// Secrets attaches project secret names; nil omits it and an empty slice sends [].
	// It cannot accompany SecretAttachments.
	Secrets []string
	// SecretAttachments attaches project secrets with optional environment aliases.
	// Nil omits it and an empty slice sends []. It cannot accompany Secrets.
	SecretAttachments []SandboxSecretAttachment
	// Resources sizes the sandbox; nil uses the defaults described by MacOSResources.
	Resources *MacOSResources
	// Persistent retains disk across stop/start and memory across pause/resume.
	Persistent *bool
	// Reservation selects a reservation ID or "new"; empty uses a fitting reservation.
	Reservation string
	// AutoRenew applies only when Reservation is "new"; nil uses the account default.
	AutoRenew *bool
	// Model is the ID of the Mac model to buy (MacModels().List; case and
	// surrounding spaces are ignored), only when Reservation is "new". Empty
	// omits it, which buys the cheapest available model that fits (Go's zero
	// value; Python and TypeScript refuse a blank model, which the API refuses
	// as not a model ID). A non-empty blank one is ErrBadRequest. The API
	// returns
	// ErrBadRequest when the sandbox cannot fit it and ErrNoMacAvailable when
	// it is unavailable.
	Model string
	// CACertificates lists CA certificates to trust for TLS in the sandbox,
	// each one PEM-encoded X.509 certificate, at most 4. Processes the
	// sandbox's daemon starts trust them through the usual CA bundle
	// environment variables (SSL_CERT_FILE, REQUESTS_CA_BUNDLE,
	// NODE_EXTRA_CA_CERTS and others), and the platform's egress proxy trusts
	// them for this sandbox's upstream connections; apps that use the macOS
	// system trust store do not. Nil omits it and an empty slice sends [].
	// The API validates the certificates.
	CACertificates []string
	// NetworkPolicy configures egress policy; nil leaves the policy unspecified.
	NetworkPolicy *NetworkPolicySpec
	// ClearNetworkPolicy sends explicit null. It cannot accompany NetworkPolicy.
	ClearNetworkPolicy bool
}
```

CreateMacOSOptions configures a macOS sandbox. Nil and zero fields select
defaults. Invalid options return ErrBadRequest before any request.

## CreateOptions

```go
type CreateOptions struct {
	// Name stamps labels["name"] and derives a stable idempotency key; empty omits it.
	Name string
	// Labels attaches metadata; a conflicting "name" label is rejected.
	Labels map[string]string
	// Ports requests port forwarding; nil omits it and an empty slice sends [].
	Ports []PortMapping
	// LifecyclePolicy selects automatic lifetime and idle actions.
	LifecyclePolicy *LifecyclePolicyOptions
	// Region selects this create's region; blank or "local" uses the default.
	Region string
	// Wait defaults to 60 seconds; NoWait returns at acceptance, WaitForever is unbounded.
	// Refused attempts and retry pauses reduce readiness; positive values must be whole seconds.
	Wait time.Duration
	// CreateTimeout is the server provisioning budget; nil uses its default,
	// zero is sent explicitly, and WaitForever selects the server maximum.
	// The server default is the organization's default queue timeout when one
	// is set, otherwise one day: a create waits that long for capacity
	// before it fails with *QueueTimeoutError. A short budget fails fast.
	CreateTimeout *time.Duration
	// IdempotencyKey identifies a retry with identical options. Empty derives
	// a key from Name or generates a random UUID. The key is sent as the
	// Idempotency-Key header; a key over 256 bytes returns ErrBadRequest.
	IdempotencyKey string
	// Volumes attaches volumes. Mount-path restrictions are enforced by the API.
	Volumes []VolumeMount
	// Env sets environment variables; nil omits it and an empty map sends {}.
	// Any code in the sandbox can read them: pass credentials for HTTPS APIs as
	// Secrets instead, which reach only HTTPS requests to each secret's allowed
	// domains and never enter the sandbox.
	Env map[string]string
	// Resources requests CPU cores and MiB capacity; zero axes use defaults.
	Resources *Resources
	// CPUArch selects "amd64" or "arm64"; empty uses the platform default.
	CPUArch CPUArch
	// CPUType is an optional platform CPU selector.
	CPUType string
	// Secrets lists project secret names; nil omits it and an empty slice sends [].
	// It cannot accompany SecretAttachments.
	Secrets []string
	// SecretAttachments attaches project secrets with optional environment aliases.
	// Nil omits it and an empty slice sends []. It cannot accompany Secrets.
	SecretAttachments []SandboxSecretAttachment
	// Spot selects interruptible capacity; nil uses the platform default.
	Spot *bool
	// Persistent preserves disk across Stop/Start and enables Pause/Resume,
	// which also preserve memory and processes. Nil uses the default false.
	// Linux Stop, Start, Pause, Resume and Fork require persistence.
	// Volumes are accepted, but attached volumes prevent Pause and Fork.
	// Persistent Linux defaults to pausing after a 300-second lifetime.
	Persistent *bool
	// KVM creates the sandbox with nested virtualization: it boots with
	// /dev/kvm, so it can run virtual machines of its own (an Android
	// emulator, a nested hypervisor). Nil uses the server default (false).
	// The organization must have kvm sandboxes enabled; otherwise the create
	// returns ErrFeatureNotEnabled (403 FEATURE_NOT_ENABLED). A kvm sandbox
	// cannot be persistent and cannot have volumes, project secrets, a
	// desktop or a network policy; the API refuses such a create with
	// ErrBadRequest. SandboxInfo.KVM reports the setting.
	KVM *bool
	// User selects the default operating-system user.
	User string
	// Desktop provisions a Linux desktop; nil omits it and a zero DesktopConfig
	// asks for the server's default, XFCE at 1280x720. Availability depends
	// on the deployment: see DesktopConfig. Resources.CPUMax / MemoryMaxMiB
	// (or their defaults) must be at least 1 core and 2048 MiB for XFCE, 2 cores
	// and 8192 MiB for GNOME; lower limits return ErrBadRequest.
	Desktop *DesktopConfig
	// NetworkPolicy configures egress policy; nil leaves the policy unspecified.
	NetworkPolicy *NetworkPolicySpec
	// ClearNetworkPolicy sends explicit null. It cannot accompany NetworkPolicy.
	ClearNetworkPolicy bool
}
```

CreateOptions configures a Linux sandbox. Zero fields use platform defaults.
Invalid options return ErrBadRequest before any request.

## GetLimitsOptions

```go
type GetLimitsOptions struct {
	// OrganizationID selects an organization. Empty uses the API key's
	// organization; JWT authentication requires an explicit organization ID.
	OrganizationID string
}
```

GetLimitsOptions selects the organization whose limits are read.

## IfMatchOptions

```go
type IfMatchOptions struct {
	// IfMatch is printable ASCII without leading or trailing whitespace.
	IfMatch string
}
```

IfMatchOptions requires an exact ETag from the last read. Nil options or an
empty IfMatch return ErrBadRequest; no unconditional update is performed.

## ImageBuildLimits

```go
type ImageBuildLimits struct {
	// Concurrent counts concurrent image builds.
	Concurrent UsageLimit
}
```

ImageBuildLimits describes image-build count limits.

## JSONValue

```go
type JSONValue = json.RawMessage
```

JSONValue holds an arbitrary JSON value as encoded JSON, including objects,
arrays, scalars and null. Use encoding/json to construct or decode it.

## LifecycleAction

```go
type LifecycleAction string
```

LifecycleAction is an open server-defined lifecycle action.

```go
const (
	// LifecycleActionStop stops the sandbox.
	LifecycleActionStop LifecycleAction = "stop"
	// LifecycleActionPause pauses the sandbox.
	LifecycleActionPause LifecycleAction = "pause"
	// LifecycleActionDelete deletes the sandbox.
	LifecycleActionDelete LifecycleAction = "delete"
)
```

## LifecyclePolicyOptions

```go
type LifecyclePolicyOptions struct {
	// Timeout is the lifetime budget. Positive values re-anchor the deadline;
	// the lifetime timeout cannot be disabled.
	Timeout time.Duration
	// OnTimeout is the lifetime action. Delete works for every class; Stop
	// requires persistence and is unavailable for GPU sandboxes. Pause requires
	// persistent Linux. Unknown inherited persistence is checked by the API.
	OnTimeout LifecycleAction
	// IdleExpiry is the inactivity budget. NoTimeout clears the idle pair.
	// The server raises positive budgets below one minute to one minute.
	IdleExpiry time.Duration
	// OnIdleTimeout selects the inactivity action, with OnTimeout's restrictions.
	OnIdleTimeout LifecycleAction
	// WakeOnRequest lets authenticated toolbox, SSH and private-preview requests
	// start a stopped or resume a paused persistent Linux sandbox. Nil omits it; false disables it.
	// Snapshot restores inherit persistence, which is checked by the API.
	WakeOnRequest *bool
}
```

LifecyclePolicyOptions changes the supplied expiry settings. Zero fields are
omitted. Durations must be whole seconds, at most 2,147,483,647 seconds.
On creation an armed idle expiry and its action must be supplied together.

## LifecycleWaitOptions

```go
type LifecycleWaitOptions struct {
	// Timeout is the completion budget, not the ordinary HTTP request timeout.
	Timeout time.Duration
	// QueueTimeout is how long the server lets a Start, Resume or Restart
	// wait for capacity before it sends the sandbox back to rest (stopped, or
	// paused for a resume) and the wait returns *QueueTimeoutError. Nil omits
	// it: the server default is one day, capped by the deployment. WaitForever
	// selects the deployment's maximum; otherwise use whole seconds (1 to
	// 86400; 0 is sent and refused by the server). It is sent only when set,
	// is never derived from Timeout, and a short one (for example 10 to 30
	// seconds) is the fail-fast choice for callers that fail over to another
	// region. Stop, Pause and Delete refuse it with ErrBadRequest.
	QueueTimeout *time.Duration
}
```

LifecycleWaitOptions controls completion of a lifecycle operation.
Timeout defaults to 60 seconds; NoWait returns after acceptance, and
WaitForever (or a duration above 2,147,483.647 seconds) removes the SDK deadline.
The context always bounds the operation. Other negative durations are invalid.

## ListSandboxesOptions

```go
type ListSandboxesOptions struct {
	// Cursor is the opaque continuation cursor.
	Cursor string
	// Limit is the maximum page size; zero uses the server default.
	Limit int
}
```

ListSandboxesOptions selects a page. Limit is 1–200; zero uses the server default.
Filters belong to SearchSandboxesOptions, not ListSandboxesOptions.

## MacOSResources

```go
type MacOSResources struct {
	// CPU is physical cores, at least 4 and at most 2147483647 when set.
	CPU int
	// MemoryMiB is memory in MiB, at least 4096 when set.
	MemoryMiB int64
	// DiskMiB is disk capacity in MiB, at least 81920 when set. For a captured
	// image, zero uses its disk size; the API rejects a smaller explicit size.
	DiskMiB int64
	// Deprecated: GiB; use MemoryMiB.
	MemoryGiB float64
	// Deprecated: GiB; use DiskMiB.
	DiskGiB float64
}
```

MacOSResources sizes a macOS sandbox. Zero axes use the Mac model's defaults,
except disk for a captured image, which defaults to the image's disk size.
Memory and disk are integer MiB, at most 2147483647.

## MemberLimits

```go
type MemberLimits struct {
	// UsageLimit contains the membership count and maximum.
	UsageLimit
	// PendingInvitations counts outstanding membership invitations.
	PendingInvitations int64
}
```

MemberLimits describes organization membership usage.

## NetworkPolicy

```go
type NetworkPolicy struct {
	// Version is the policy schema version.
	Version int64
	// BlockAll reports whether unspecified egress is blocked.
	BlockAll bool
	// AllowCIDRs is the permitted CIDR list.
	AllowCIDRs []string
	// AllowDomains is nil when the domain allow-list is absent.
	AllowDomains []string
	// OutboundProxy is nil when egress is not proxied.
	OutboundProxy *OutboundProxy
	// PassthroughDomains are the allowed domains relayed without TLS
	// termination; empty when every allowed domain is terminated.
	PassthroughDomains []string
}
```

NetworkPolicy is a versioned policy reported by the API.

## NetworkPolicyInfo

```go
type NetworkPolicyInfo struct {
	// Desired is nil when the sandbox uses the default policy.
	Desired *NetworkPolicy
	// DesiredRevision is the requested revision.
	DesiredRevision int64
	// ETag is the opaque concurrency token, including its quotes.
	ETag string
	// Applied is nil when no sandbox-specific policy is applied.
	Applied *NetworkPolicy
	// AppliedRevision is nil until an applied revision is reported.
	AppliedRevision *int64
	// AppliedStartID identifies the boot that applied the policy.
	AppliedStartID string
	// Status is the open server apply-state vocabulary, such as pending or applied.
	Status string
	// Error is the server's apply failure explanation.
	Error string
}
```

NetworkPolicyInfo contains desired and applied policy state. Updates apply
asynchronously. ETag is required for the next conditional update or reset.

## NetworkPolicySpec

```go
type NetworkPolicySpec struct {
	// BlockAll blocks all egress except the allow-lists; nil uses server defaults.
	BlockAll *bool
	// AllowCIDRs allows these CIDRs. Nil omits the field; an empty slice sends [].
	// Nonempty CIDRs require BlockAll=true or a non-null domain allow-list.
	AllowCIDRs []string
	// AllowDomains allows these domains. A nil pointer omits the field; a pointer
	// to a nil slice sends null; a pointer to an empty slice sends [].
	// A non-null domain list cannot be combined with BlockAll=false.
	AllowDomains *[]string
	// OutboundProxy sends web egress through an HTTP or HTTPS forward proxy;
	// nil leaves egress unproxied.
	OutboundProxy *OutboundProxySpec
	// PassthroughDomains lists entries of AllowDomains whose TCP 443
	// connections are relayed by SNI without TLS termination: HTTP is not
	// inspected there, and secrets are never substituted on them. Nil or empty
	// omits the field, so every allowed domain is terminated. The API checks
	// that each entry is in AllowDomains and overlaps no attached secret's
	// allowed domains.
	PassthroughDomains []string
}
```

NetworkPolicySpec is a network-policy request, without a read-side version.
A domain allow-list implies blocking all other egress unless BlockAll is set.

## Option

```go
type Option func(*clientConfig) error
```

Option configures a Client. Construct options with the With functions.

#### WithAPIKey

```go
func WithAPIKey(key string) Option
```

WithAPIKey selects API-key authentication, suppressing an ambient JWT.
Surrounding spaces, tabs, CR and LF are trimmed; an empty value, a blank
one, or one that is not printable ASCII returns ErrBadRequest.

#### WithHTTPClient

```go
func WithHTTPClient(client *http.Client) Option
```

WithHTTPClient uses a shallow copy of client, preserving its RoundTripper.
The SDK disables its cookie jar, redirects, and total Timeout, replacing that
timeout with WithRequestTimeout. The caller retains ownership of its transport.

#### WithJWTToken

```go
func WithJWTToken(token string) Option
```

WithJWTToken selects JWT authentication, suppressing an ambient API key.
WithProjectID or DAYTONA_PROJECT_ID must also select a project.

#### WithLogger

```go
func WithLogger(logger *slog.Logger) Option
```

WithLogger selects the logger for SDK diagnostics (default slog.Default).

#### WithMaxResponseBytes

```go
func WithMaxResponseBytes(limit int64) Option
```

WithMaxResponseBytes caps buffered decoded response bodies (default 1 GiB).
Zero keeps the default; NoLimit disables the cap. Streamed bodies are not
buffered or capped as a whole, but individual SSE events use this limit.

#### WithProjectID

```go
func WithProjectID(id string) Option
```

WithProjectID selects the project for JWT token exchange. Empty is invalid.

#### WithRequestTimeout

```go
func WithRequestTimeout(timeout time.Duration) Option
```

WithRequestTimeout sets the total ordinary-request budget (default 60 seconds).
Zero keeps the default; NoTimeout or values above 2,147,483.647 seconds disable
it. Transfers use this duration as an idle timeout instead.

#### WithSandboxEvents

```go
func WithSandboxEvents(events SandboxEventsConfig) Option
```

WithSandboxEvents configures state subscriptions. Configuration is copied.

**Example**:

```go
client, err := daytona.New(daytona.WithSandboxEvents(daytona.SandboxEventsConfig{
	ReconcileInterval: time.Minute,
	IdleClose:         30 * time.Second,
}))
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
// Lifecycle waits share state subscriptions automatically. Unavailable
// events fall back to API reads; Close releases every regional socket.
```

## OrganizationLimits

```go
type OrganizationLimits struct {
	// Sandboxes contains sandbox count limits.
	Sandboxes SandboxLimits
	// SandboxTimeout contains the required sandbox timeout maximums.
	SandboxTimeout SandboxTimeoutLimits
	// ImageBuilds contains image-build count limits.
	ImageBuilds ImageBuildLimits
	// Storage contains storage resource count limits.
	Storage StorageLimits
	// SecretsPerProject contains the per-project secret limit and highest usage.
	SecretsPerProject UsageLimit
	// APIKeysPerProject contains the per-project key limit and highest usage.
	APIKeysPerProject UsageLimit
	// APIKeysPerOrganization contains the organization's live key count limit.
	APIKeysPerOrganization UsageLimit
	// SandboxResources is nil when per-sandbox resource maximums are unreported.
	SandboxResources *SandboxResourceLimits
	// MacReservations counts pending, active and ending reservations; nil is
	// unreported. Renewals do not count again.
	MacReservations *UsageLimit
	// Members is nil for project-scoped callers and when unreported.
	Members *MemberLimits
}
```

OrganizationLimits describes an organization's limits and current usage.

## OutboundProxy

```go
type OutboundProxy struct {
	// URL is normalized: <scheme>://<host>:<port>.
	URL string
	// CredentialsSecret is empty when the proxy is used without credentials.
	CredentialsSecret string
}
```

OutboundProxy is the forward proxy a policy sends egress through, as the API
reports it.

## OutboundProxySpec

```go
type OutboundProxySpec struct {
	// URL is http:// or https://, a host and an optional port.
	URL string
	// CredentialsSecret names a project secret whose value is
	// username:password, sent to the proxy as basic proxy authorization. It
	// needs an https URL, and the secret's allowed domains must include the
	// proxy host (["*"] for an IP address host). Empty uses the proxy without
	// credentials and sends no credentials_secret.
	CredentialsSecret string
}
```

OutboundProxySpec is the forward proxy a network-policy request sends web
egress through.

## Page

```go
type Page[T any] struct {
	// Items contains this page's results.
	Items []T
	// NextCursor is empty at the end.
	NextCursor string
}
```

Page is one server page. An empty NextCursor ends pagination. Items belong to
the caller; mutating the slice does not change any handle's stored metadata.

## PortMapping

```go
type PortMapping struct {
	// Port is in the range 1–65535.
	Port int
	// Protocol is "tcp" (the default) or "udp".
	Protocol string
}
```

PortMapping requests forwarding of one sandbox port.

## ProjectAPIKey

```go
type ProjectAPIKey struct {
	// ID is the key identifier.
	ID string
	// Name is the key's display name.
	Name string
	// ProjectID identifies the project the key acts in.
	ProjectID string
	// ProjectPermissions lists the granted permission names.
	ProjectPermissions []string
	// CreatedAt is the creation timestamp.
	CreatedAt time.Time
	// CreatedBy identifies the creator, if reported.
	CreatedBy string
	// ExpiresAt is zero when no expiration was reported.
	ExpiresAt time.Time
	// LastUsedAt is zero when no use was reported.
	LastUsedAt time.Time
	// RevokedAt is zero when no revocation was reported.
	RevokedAt time.Time
	// KeyPrefix is the masked display prefix, not a credential.
	KeyPrefix string
	// KeySuffix is the masked display suffix, not a credential.
	KeySuffix string
	// ServiceAccountID identifies the owning service account, if any.
	ServiceAccountID string
	// ServiceAccountName is the owning service account's name, if any.
	ServiceAccountName string
	// Context describes the key's organization and project.
	Context ProjectAPIKeyContext
}
```

ProjectAPIKey describes a project API key without exposing its token.

## ProjectAPIKeyContext

```go
type ProjectAPIKeyContext struct {
	// OrgID is the organization identifier.
	OrgID string
	// OrgName is the organization's display name.
	OrgName string
	// ProjectName is the project's display name.
	ProjectName string
}
```

ProjectAPIKeyContext identifies the organization and project of an API key.

## ProjectBudget

```go
type ProjectBudget struct {
	// MonthlyLimitCents is the monthly limit in cents; nil means unset.
	MonthlyLimitCents *int64
	// PeriodStartDate is the period's calendar date at UTC midnight, or zero.
	PeriodStartDate time.Time
	// SpentCents is the observed spend in cents; nil means unreported.
	SpentCents *int64
	// CreatedAt is zero when the budget has no reported creation timestamp.
	CreatedAt time.Time
	// UpdatedAt is zero when the budget has no reported update timestamp.
	UpdatedAt time.Time
	// EvaluatedAt is zero when no evaluation was reported.
	EvaluatedAt time.Time
	// ExceededAt is zero when no budget exceedance was reported.
	ExceededAt time.Time
	// StopAt is zero when no scheduled stop was reported.
	StopAt time.Time
}
```

ProjectBudget describes the project's monthly spend at list price, before
credits. Spend observations can lag usage by several minutes.

## RegistryKind

```go
type RegistryKind string
```

RegistryKind is how a registry credential authenticates.

```go
const (
	// RegistryKindUnknown denotes a kind this release does not know; see Registry.RawKind.
	RegistryKindUnknown RegistryKind = "unknown"
	// RegistryKindBasic is a username and password.
	RegistryKindBasic RegistryKind = "basic"
	// RegistryKindGHCR is a GitHub Container Registry token.
	RegistryKindGHCR RegistryKind = "ghcr"
	// RegistryKindGCR is a Google Container Registry or Artifact Registry key.
	RegistryKindGCR RegistryKind = "gcr"
	// RegistryKindECR is an Amazon ECR access key pair.
	RegistryKindECR RegistryKind = "ecr"
	// RegistryKindECRRole is an IAM role the platform assumes; the username is
	// the role ARN and no password is needed.
	RegistryKindECRRole RegistryKind = "ecr_role"
)
```

## Resources

```go
type Resources struct {
	// CPU is reserved CPU in cores.
	CPU float64
	// CPUMax is the CPU limit in cores.
	CPUMax *float64
	// MemoryMiB is reserved memory in MiB, 1..2147483647 when set.
	MemoryMiB int64
	// MemoryMaxMiB is the memory limit in MiB, 1..2147483647 when set.
	MemoryMaxMiB *int64
	// DiskMiB is writable disk capacity in MiB, 1..2147483647 when set.
	DiskMiB int64
	// DiskMaxMiB is the disk limit in MiB, 1..2147483647 when set.
	DiskMaxMiB *int64
	// Deprecated: GiB; use MemoryMiB.
	MemoryGiB float64
	// Deprecated: GiB; use MemoryMaxMiB.
	MemoryMaxGiB *float64
	// Deprecated: GiB; use DiskMiB.
	DiskGiB float64
	// Deprecated: GiB; use DiskMaxMiB.
	DiskMaxGiB *float64
}
```

Resources describes sandbox capacity. CPU and CPUMax are cores; use the MiB
fields for memory and disk. Zero axes use create defaults; optional maxima
are nil when unset or unreported.

## SandboxEventsConfig

```go
type SandboxEventsConfig struct {
	// Enabled defaults to true when nil.
	Enabled *bool
	// ReconcileInterval is the hub reconciliation interval; zero uses its default.
	ReconcileInterval time.Duration
	// IdleClose is the idle connection lifetime; zero or NoTimeout never
	// idle-closes a connection. Client.Close still closes it.
	IdleClose time.Duration
}
```

SandboxEventsConfig configures sandbox state subscriptions. A nil Enabled
defaults to enabled; DAYTONA_SANDBOX_EVENTS=0 disables subscriptions.
The events hub is independent of ordinary request timeouts.

## SandboxLimits

```go
type SandboxLimits struct {
	// Concurrent counts sandboxes holding a concurrent slot: running ones and
	// admitted ones still starting, including sandboxes whose status is
	// queued or pending (admitted work, unlike the work Queued counts).
	Concurrent UsageLimit
	// Queued counts work waiting for admission without holding a concurrent
	// slot (creates and wakes waiting for capacity); it is never also in
	// Concurrent, so the two are never summed. Limit is nil while queued work
	// has no limit of its own. Nil when the server does not report it.
	Queued *UsageLimit
	// Total counts all sandboxes.
	//
	// Deprecated: the limit is not returned, so Limit is always nil; Usage is
	// still reported. Daytona determines this limit for each organization;
	// contact support to request a higher one.
	Total UsageLimit
}
```

SandboxLimits describes sandbox count limits.

## SandboxResourceLimits

```go
type SandboxResourceLimits struct {
	// MaxCores is the maximum CPU limit in cores.
	MaxCores float64
	// MaxMemoryMiB is the maximum memory limit in MiB.
	MaxMemoryMiB int64
}
```

SandboxResourceLimits describes per-sandbox Linux resource maximums.

## SandboxTimeoutLimits

```go
type SandboxTimeoutLimits struct {
	// Max is the longest timeout a sandbox may currently have.
	Max time.Duration
	// Ceiling is the highest value the organization's own cap may be set to.
	Ceiling time.Duration
}
```

SandboxTimeoutLimits describes the organization's sandbox timeout maximums.

## SearchPage

```go
type SearchPage[T any] struct {
	// Page contains the results and continuation cursor.
	Page[T]
	// Total is the server-reported hit count.
	Total int64
	// TotalRelation describes count precision.
	TotalRelation TotalRelation
	// RawTotalRelation preserves the server's relation verbatim.
	RawTotalRelation string
}
```

SearchPage is a page with a server-reported hit count and its precision.

## StorageLimits

```go
type StorageLimits struct {
	// Volumes counts volumes.
	//
	// Deprecated: the limit is not returned, so Limit is always nil; Usage is
	// still reported. Daytona determines this limit for each organization;
	// contact support to request a higher one.
	Volumes UsageLimit
	// Images counts images.
	//
	// Deprecated: the limit is not returned, so Limit is always nil; Usage is
	// still reported. Daytona determines this limit for each organization;
	// contact support to request a higher one.
	Images UsageLimit
	// Snapshots counts snapshots.
	//
	// Deprecated: the limit is not returned, so Limit is always nil; Usage is
	// still reported. Daytona determines this limit for each organization;
	// contact support to request a higher one.
	Snapshots UsageLimit
}
```

StorageLimits describes storage resource count limits, not byte limits.

## TotalRelation

```go
type TotalRelation string
```

TotalRelation describes whether a search count is exact or a lower bound.

```go
const (
	// TotalRelationEqual means Total is exact.
	TotalRelationEqual TotalRelation = "eq"
	// TotalRelationGreaterOrEqual means Total is a lower bound.
	TotalRelationGreaterOrEqual TotalRelation = "gte"
	// TotalRelationUnknown preserves a future relation in RawTotalRelation.
	TotalRelationUnknown TotalRelation = "unknown"
)
```

## UsageLimit

```go
type UsageLimit struct {
	// Limit is the maximum count; nil means unlimited, except on the
	// deprecated sandbox total and storage counts, whose limit is not returned,
	// and on queued sandboxes, where nil means queued work has no limit of its
	// own yet.
	Limit *int64
	// Usage is the current count.
	Usage int64
}
```

UsageLimit pairs a resource count limit with its current usage.

## VolumeMount

```go
type VolumeMount struct {
	// VolumeID is a non-blank volume identifier.
	VolumeID string
	// MountPath is a non-blank absolute path. The API rejects root, protected
	// system paths, control characters and paths containing a ".." component.
	MountPath string
	// Subpath selects a subtree within the volume; empty omits it.
	Subpath string
	// ReadOnly requests a read-only mount, supported only by bucket volumes.
	ReadOnly bool
}
```

VolumeMount attaches a project volume to a sandbox.

## NoWait, …

```go
const (
	// NoWait returns after the server accepts an operation, without waiting for its outcome.
	NoWait time.Duration = -1
	// WaitForever removes the SDK wait deadline; caller cancellation still applies.
	WaitForever time.Duration = -2
	// NoTimeout disables a request or transfer-idle timeout; caller cancellation still applies.
	NoTimeout time.Duration = -3
	// NoLimit disables a buffered response size cap. Zero selects the default cap.
	NoLimit int64 = -1
)
```

## DefaultAPIURL

```go
const DefaultAPIURL = "https://api.daytona.com"
```

DefaultAPIURL is the Daytona Cloud endpoint. Only DAYTONA_V2_API_URL overrides it.
