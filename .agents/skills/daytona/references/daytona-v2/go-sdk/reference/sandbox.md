# Sandbox (Go SDK reference)

## Contents

- [Sandbox](#sandbox)
- [CreateAccessTokenOptions](#createaccesstokenoptions)
- [CreateProcessExitActionOptions](#createprocessexitactionoptions)
- [FindByNameOptions](#findbynameoptions)
- [ForkOptions](#forkoptions)
- [GetSandboxOptions](#getsandboxoptions)
- [ImageRef](#imageref)
- [LifecyclePolicy](#lifecyclepolicy)
- [MCPEndpoint](#mcpendpoint)
- [MCPEndpointOptions](#mcpendpointoptions)
- [MacBootMode](#macbootmode)
- [PortAssignment](#portassignment)
- [ProcessExitAction](#processexitaction)
- [ProcessExitActionKind](#processexitactionkind)
- [ProcessExitActionStatus](#processexitactionstatus)
- [SandboxAccessToken](#sandboxaccesstoken)
- [SandboxArtifactJSON](#sandboxartifactjson)
- [SandboxClass](#sandboxclass)
- [SandboxDesktopJSON](#sandboxdesktopjson)
- [SandboxDesktopResolutionJSON](#sandboxdesktopresolutionjson)
- [SandboxHandleJSON](#sandboxhandlejson)
- [SandboxInfo](#sandboxinfo)
- [SandboxLifecycleJSON](#sandboxlifecyclejson)
- [SandboxState](#sandboxstate)
- [SearchSandboxesOptions](#searchsandboxesoptions)
- [SearchSort](#searchsort)
- [SnapshotRef](#snapshotref)
- [SortOrder](#sortorder)
- [SystemMetrics](#systemmetrics)
- [UpdateEnvOptions](#updateenvoptions)
- [WaitOptions](#waitoptions)
- [MaxProcessExitActionDelay](#maxprocessexitactiondelay)

## Sandbox

```go
type Sandbox struct {
	// contains filtered or unexported fields
}
```

Sandbox is a concurrency-safe live handle. Obtain one from Client.Get, List,
Search or FindByName. Metadata getters do not perform I/O.

#### Sandbox.AccessToken

```go
func (s *Sandbox) AccessToken() (token string, expiresAt time.Time)
```

AccessToken returns the sandbox access token the handle currently holds and
when it expires (zero when unknown). The token is a credential for this
sandbox's toolbox: never log or print it. It is empty until the API issued
one or GetSandboxOptions supplied one; the SDK mints and refreshes it as
needed when the handle calls the toolbox.

#### Sandbox.BuildLogs

```go
func (s *Sandbox) BuildLogs(ctx context.Context) (*BuildLogsSnapshot, error)
```

BuildLogs returns a one-shot text snapshot, bounded to 2 MiB. ErrNotFound
means no image build was found. The client's request timeout bounds the
entire read, including discovery; NoTimeout leaves only the context bound.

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
sandbox, err := client.Get(ctx, "sandbox-id", nil)
if err != nil {
	log.Print(err)
	return
}
snapshot, err := sandbox.BuildLogs(ctx)
if err != nil {
	log.Print(err)
	return
}
fmt.Print(snapshot.Text)
```

#### Sandbox.CancelProcessExitAction

```go
func (s *Sandbox) CancelProcessExitAction(ctx context.Context, opts *IfMatchOptions) error
```

CancelProcessExitAction cancels the sandbox's process exit action before it
fires.

With nil options or an empty IfMatch, the armed action is read first and
cancelled; none armed returns ErrNotFound. The read needs read:sandboxes too. With IfMatch set to the action's
ID, only that action is cancelled: another one armed since returns
ErrStaleProcessExitAction and stays armed, which can also happen without
IfMatch when another action is armed between the read and the cancel. An
IfMatch that is not printable ASCII, or has leading or trailing spaces,
returns ErrBadRequest before any request; the API answers any other value
that is not an action ID with ErrBadRequest.

None armed returns ErrNotFound; one that has already fired returns
ErrConflict. Cancelling a delete action, or one with a zero CreatedAt, also
needs the permission to delete the sandbox.

#### Sandbox.CaptureImage

```go
func (s *Sandbox) CaptureImage(ctx context.Context, opts *CaptureImageOptions) (*Image, error)
```

CaptureImage captures the sandbox filesystem as an image without waiting
for readiness. Linux sandboxes keep running. macOS requires a stopped,
persistent sandbox; ErrDiskNotReady means the disk is not ready yet.
Combining Name and IdleExpiry returns ErrBadRequest before any request.
A sandbox still starting (Linux, Windows) or stopping (macOS) is retried for
up to 30 seconds on a transition-in-progress refusal; other failures are
returned immediately.
Caller context and client closure apply.

#### Sandbox.ComputerUse

```go
func (s *Sandbox) ComputerUse() *ComputerUse
```

ComputerUse returns a concurrency-safe desktop automation namespace.

**Example**:

```go
ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
defer cancel()
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
sandbox, err := client.Get(ctx, "sandbox-id", nil)
if err != nil {
	log.Fatal(err)
}
desktop := sandbox.ComputerUse()
if _, startErr := desktop.Start(ctx, nil); startErr != nil {
	log.Fatal(startErr)
}
if _, clickErr := desktop.Mouse().Click(ctx, daytona.ComputerUsePoint{X: 100, Y: 200}, nil); clickErr != nil {
	log.Fatal(clickErr)
}
if typeErr := desktop.Keyboard().Type(ctx, "Hello desktop", nil); typeErr != nil {
	log.Fatal(typeErr)
}
image, err := desktop.Screen().Screenshot(ctx, nil)
if err != nil {
	log.Fatal(err)
}
fmt.Printf("Captured %d bytes\n", len(image.Data))
```

#### Sandbox.CreateAccessToken

```go
func (s *Sandbox) CreateAccessToken(ctx context.Context, opts *CreateAccessTokenOptions) (*SandboxAccessToken, error)
```

CreateAccessToken mints a delegated credential without changing this handle's
own authentication. Nil options use server defaults. Invalid port numbers or
a fractional or negative TTL return ErrBadRequest before I/O.

#### Sandbox.CreateProcessExitAction

```go
func (s *Sandbox) CreateProcessExitAction(
	ctx context.Context, opts *CreateProcessExitActionOptions,
) (*ProcessExitAction, error)
```

CreateProcessExitAction deletes, stops or pauses the sandbox when one of its
processes exits. The action is armed with the client's credential, from
outside the sandbox: nothing is placed inside it. A delete action also needs
the permission to delete the sandbox. Stop and pause need a persistent sandbox
(pause: Linux, without volumes); on a sandbox with zero data retention they
return ErrFeatureNotEnabled.

A sandbox holds one process exit action at a time: arming another returns
ErrConflict (cancel the current one first). The sandbox must be running; one
that is not, or that does not support process exit actions yet, returns
ErrConflict too. A sandbox class without them (macOS), or pause outside
Linux, returns ErrNotSupportedForClass, and a PID that is not a running
process returns ErrBadRequest. The process is tracked by its identity, not its number: a
later process that reuses the PID does not keep the action from firing.
After ErrServiceUnavailable the action may have been armed anyway: read it
with GetProcessExitAction before arming again.

#### Sandbox.CreateSnapshot

```go
func (s *Sandbox) CreateSnapshot(ctx context.Context, name string) (*Snapshot, error)
```

CreateSnapshot captures memory and disk without waiting for readiness.
Name must be non-blank, valid UTF-8; otherwise it returns ErrBadRequest
before any request. Both sandbox-write and snapshot-write permissions are
required; use Snapshots.Get with Wait to observe completion.
A sandbox still starting is retried for up to 30 seconds on a
transition-in-progress refusal; other conflicts are not retried.
Caller context and client closure apply.

#### Sandbox.Delete

```go
func (s *Sandbox) Delete(ctx context.Context, opts *LifecycleWaitOptions) error
```

Delete requests deletion and waits for destroyed or a subsequent 404.
Timeout defaults to 60 seconds; NoWait returns after acceptance. A failed
completion returns ErrRequestTimeout or *SandboxTerminalStateError; refused
credentials (ErrAuthentication, ErrForbidden), a closed client
(ErrClientClosed), a response that breaks the API contract (ErrBadRequest)
and the caller's cancellation return their own error.

The sandbox counts as gone when a plain read of it answers 404, when a
complete batched read's successful answer omits it, or on the events
socket's not-found, which counts only when the socket knew the sandbox
(was_known) or this client has already seen a snapshot or event of it, as
Wait describes. A batched read request that
fails is never a missing sandbox and never completes the delete: a
transient failure is retried within the budget, and any other ends the wait
with its error (the request's own 404 as ErrNotImplemented, 501).

The platform releases the sandbox's image and volumes a few seconds after it
is destroyed: deleting them right away can return ErrConflict for a short
while, so retry such a delete after a moment.

#### Sandbox.Docker

```go
func (s *Sandbox) Docker() *Docker
```

Docker returns the sandbox's read-only Docker Engine service.

#### Sandbox.EntrypointLogs

```go
func (s *Sandbox) EntrypointLogs(ctx context.Context) (string, error)
```

EntrypointLogs returns the sandbox entrypoint's retained plain-text log.
The client's request timeout and buffered response limit apply.

#### Sandbox.Exec

```go
func (s *Sandbox) Exec(ctx context.Context, command string, opts *ExecOptions) (*ProcessResult, error)
```

Exec runs a shell command and collects Stdout, Stderr, interleaved Output and Logs.
A non-zero ExitCode is NOT an error: inspect res.ExitCode (nil means unreported).
err means invalid input, cancellation, a local writer failure, a transport/protocol failure or a server
error; use errors.Is with ErrProcessNotFound, ErrSessionEnded, etc.
Timeout limits observation without killing; ExecutionTimeout stops the tree.
Any failure after creation returns a partial result with ProcessID and unknown Reason.
For untrusted arguments use ExecArgs; for persistent shell state use CreateSession.

**Example**:

```go
ctx := context.Background()
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
sb, err := client.Get(ctx, "sandbox-id", nil)
if err != nil {
	log.Fatal(err)
}
res, err := sb.Exec(ctx, "python3 -c 'print(1)'", nil)
if err != nil {
	log.Fatal(err)
} // API, transport or cancellation failure.
fmt.Print(res.Stdout)
if res.ExitCode != nil && *res.ExitCode != 0 {
	fmt.Fprintf(os.Stderr, "command exited %d: %s", *res.ExitCode, res.Stderr)
}
```

#### Sandbox.ExecArgs

```go
func (s *Sandbox) ExecArgs(ctx context.Context, argv []string, opts *ExecOptions) (*ProcessResult, error)
```

ExecArgs runs an argument vector without shell interpolation.
argv must contain a non-empty executable. Results and timeout semantics match Exec.

**Example**:

```go
ctx := context.Background()
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
sb, err := client.Get(ctx, "sandbox-id", nil)
if err != nil {
	log.Fatal(err)
}
// An argument containing shell syntax remains literal.
result, err := sb.ExecArgs(ctx, []string{"printf", "%s", "$(not-a-command)"}, &daytona.ExecOptions{Stdout: os.Stdout})
if err != nil {
	log.Fatal(err)
}
fmt.Println(result.ProcessID)
```

#### Sandbox.FS

```go
func (s *Sandbox) FS() *FileSystem
```

FS returns the sandbox filesystem service without making a request.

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
ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
defer cancel()
sb, err := client.Get(ctx, "your-sandbox-id", nil)
if err != nil {
	log.Fatal(err)
}
if writeErr := sb.FS().WriteFile(ctx, "/tmp/hello.txt", []byte("hello"), nil); writeErr != nil {
	log.Fatal(writeErr)
}
data, err := sb.FS().ReadFile(ctx, "/tmp/hello.txt", nil)
if err != nil {
	log.Fatal(err)
}
fmt.Println(string(data))
```

#### Sandbox.FollowBuildLogs

```go
func (s *Sandbox) FollowBuildLogs(ctx context.Context, opts *FollowBuildLogsOptions) iter.Seq2[BuildLogEvent, error]
```

FollowBuildLogs observes this sandbox's build lazily. Unknown events are
skipped. A discovery HTTP error is returned unchanged; subsequent failures
yield BuildLogInterruptedError with the last delivered cursor. Broken streams
reconnect up to five times without progress. Breaking iteration closes the
response immediately. Context cancellation and Client.Close stop observation.

#### Sandbox.Fork

```go
func (s *Sandbox) Fork(ctx context.Context, opts *ForkOptions) (*Sandbox, error)
```

Fork copies this sandbox and returns the fork's last observed handle. Fork
requires a persistent sandbox (CreateOptions.Persistent); others return
ErrConflict. A running source waits for Started; a paused Linux memory fork waits for Paused; all
other forks wait for Stopped. Waiting forks refresh the source before POST.
A waiting fork reads its source just before the POST. A source read while
it moves (queued, creating or starting toward started, pausing toward
paused, stopping toward stopped) counts as the state it moves to, since the
API forks it from there; a source read as unknown, error, destroying or
destroyed waits for the first of Started, Paused and Stopped.
NoWait skips every GET, including the source refresh. Accepted forks return
their handle with a nil error when the wait times out, fails a read, or ends
in a terminal state; check State() or Info(). If the server accepted the request,
the returned *Sandbox is non-nil even when err is non-nil: delete it or keep it.
Caller cancellation or deadline expiry remains reachable through errors.Is.
If the POST itself is interrupted, reuse a caller-supplied IdempotencyKey
with the same source and options to get the original fork. Reusing a key
for a different fork returns ErrConflict. A fork that is no longer
available returns ErrGone. Deleting the fork releases its key.
The fork never inherits the source's toolbox override or access token.
Sources with attached volumes currently return ErrConflict.
A sandbox still starting, stopping or pausing is retried for up to 30 seconds on a
transition-in-progress refusal, separately from Wait. Other conflicts and
uncertain transport failures are not retried.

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
source, err := client.Get(ctx, "source-sandbox-id", nil)
if err != nil {
	log.Print(err)
	return
}
fork, err := source.Fork(ctx, nil)
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if deleteErr := fork.Delete(context.WithoutCancel(ctx), nil); deleteErr != nil {
		log.Print(deleteErr)
	}
}()
// Running sources produce started forks; paused memory forks remain paused.
log.Printf("fork %s: %s", fork.ID(), fork.State())
```

#### Sandbox.GetNetworkPolicy

```go
func (s *Sandbox) GetNetworkPolicy(ctx context.Context) (*NetworkPolicyInfo, error)
```

GetNetworkPolicy reads desired and applied policy state, including its ETag.

#### Sandbox.GetProcessExitAction

```go
func (s *Sandbox) GetProcessExitAction(ctx context.Context) (*ProcessExitAction, error)
```

GetProcessExitAction reads the sandbox's process exit action; its Status is
ProcessExitActionStatusUnset when none is armed.

#### Sandbox.GetSecrets

```go
func (s *Sandbox) GetSecrets(ctx context.Context) (*SandboxSecretsInfo, error)
```

GetSecrets reads attached secret names, revision ETag and apply state.

#### Sandbox.Git

```go
func (s *Sandbox) Git() *Git
```

Git returns this sandbox's concurrency-safe Git service.

#### Sandbox.GoString

```go
func (s *Sandbox) GoString() string
```

GoString returns a credential-free description.

#### Sandbox.ID

```go
func (s *Sandbox) ID() string
```

ID returns the sandbox's stable ID.

#### Sandbox.Info

```go
func (s *Sandbox) Info() SandboxInfo
```

Info returns an independent copy, including maps, slices and optional values.
It never contains a credential; see AccessToken.

#### Sandbox.Interpreter

```go
func (s *Sandbox) Interpreter() *Interpreter
```

Interpreter returns the sandbox's shared interpreter service.

#### Sandbox.MCPEndpoint

```go
func (s *Sandbox) MCPEndpoint(ctx context.Context, opts *MCPEndpointOptions) (*MCPEndpoint, error)
```

MCPEndpoint mints a credential for the Sandbox MCP's eight process and file
tools, granting only toolbox:exec and toolbox:fs, with no preview ports.
Token operations decide which tools the agent sees: toolbox:exec grants the
four process tools, and toolbox:fs grants the four file tools.
It leaves this handle's authentication unchanged. Nil options or a zero
TTL use the deployment default; other TTLs must be whole seconds in
(0, 3600]. Invalid TTLs return ErrBadRequest before I/O.

The sandbox's region must serve the Sandbox MCP at its toolbox URL plus
/mcp; a region without it answers 403 or 404. This method
mints a token, not a connection, and does not probe availability. Tokens
cannot renew themselves or resume a paused sandbox. Call MCPEndpoint again
before ExpiresAt for longer runs, and resume with your own credential first.

Configure the MCP client with RecommendedTimeout (660 seconds) and an
explicit approval policy for sandbox_exec, sandbox_process_kill,
sandbox_write_file and sandbox_edit_file; annotations do not enforce approval.

#### Sandbox.Metrics

```go
func (s *Sandbox) Metrics(ctx context.Context) (*SystemMetrics, error)
```

Metrics reads current resource usage from the sandbox. A malformed sample,
including negative byte counts or utilization outside 0..1, returns ErrBadRequest.

#### Sandbox.Name

```go
func (s *Sandbox) Name() string
```

Name returns the last observed name, or empty before it was reported.

#### Sandbox.PTY

```go
func (s *Sandbox) PTY() *PTY
```

PTY returns the sandbox's interactive terminal namespace.

#### Sandbox.Pause

```go
func (s *Sandbox) Pause(ctx context.Context, opts *LifecycleWaitOptions) error
```

Pause saves sandbox memory and waits for paused (default 60 seconds).
Returning to started is a *SandboxTerminalStateError once that state is
confirmed (see the README's "How waits work"; without the events stream, up
to one 30-second held read later). NoWait skips waiting.
Pause requires a persistent sandbox; the server checks support.
Pause/Resume preserves disk, memory and processes.
Attached volumes currently prevent pausing (ErrConflict).

#### Sandbox.Ports

```go
func (s *Sandbox) Ports() *Ports
```

Ports returns the sandbox's port inspection and preview service.

#### Sandbox.Process

```go
func (s *Sandbox) Process() *Processes
```

Process returns the sandbox's process namespace.

#### Sandbox.Refresh

```go
func (s *Sandbox) Refresh(ctx context.Context) error
```

Refresh reloads metadata. It returns ErrNotFound if the sandbox no longer
exists, or ErrClientClosed after the owning client closes.

#### Sandbox.ReplaceSecretAttachments

```go
func (s *Sandbox) ReplaceSecretAttachments(
	ctx context.Context, attachments []SandboxSecretAttachment, opts *IfMatchOptions,
) (*SandboxSecretsInfo, error)
```

ReplaceSecretAttachments replaces all attached project secrets and their aliases.
Nil or empty attachments remove them all. IfMatch is required; a stale ETag
returns ErrStaleSecretsRevision without retrying. Empty Env preserves an existing
alias, or uses Name for a new attachment. The change applies asynchronously;
only subsequently started processes receive the updated environment.

#### Sandbox.ReplaceSecrets

```go
func (s *Sandbox) ReplaceSecrets(
	ctx context.Context, secrets []string, opts *IfMatchOptions,
) (*SandboxSecretsInfo, error)
```

ReplaceSecrets replaces all attached project secret names; nil removes them
all. IfMatch is required. ErrStaleSecretsRevision identifies a stale ETag;
the SDK does not retry it. The change applies asynchronously, and only
subsequently started processes receive the updated environment.

#### Sandbox.ResetIdleTimer

```go
func (s *Sandbox) ResetIdleTimer(ctx context.Context) (*LifecyclePolicy, error)
```

ResetIdleTimer records activity without changing the wall-clock timeout and
returns the server's full policy. Older concurrent echoes never move the
cached activity clock backwards. Deleting or deleted sandboxes return ErrConflict.

#### Sandbox.ResetNetworkPolicy

```go
func (s *Sandbox) ResetNetworkPolicy(ctx context.Context, opts *IfMatchOptions) (*NetworkPolicyInfo, error)
```

ResetNetworkPolicy removes the sandbox-specific policy using the last read's
ETag. It sends a null body to reset the sandbox to open network access. A stale ETag returns
ErrStaleNetworkPolicyRevision, without retrying.

#### Sandbox.Restart

```go
func (s *Sandbox) Restart(ctx context.Context, opts *LifecycleWaitOptions) error
```

Restart restarts a running sandbox and waits until it is up again.

A persistent Linux or Windows sandbox stops, keeping its disk, then starts
again, and the wait ends when it is started again. A GPU sandbox that runs in
a virtual machine reboots in place instead, keeping its GPUs, address and
disk: it stays started throughout, and the wait ends once its toolbox answers
again (the sandbox's own setup, such as its user and environment, may still
be finishing for a moment). Either way running processes and memory are
not kept. The wait budget, counted from the restart's acceptance, is 60
seconds when Timeout is zero; NoWait returns once the restart is accepted, and
WaitForever waits with no deadline (the context still applies).

The API's answer says which restart it is: running for a reboot in place,
stopping (or any other status) for a stop and a start. For a reboot in place
the wait asks the sandbox's toolbox for its version, at most every half
second; an answer that fails transiently (no response, a client timeout, HTTP
429 other than LIMIT_EXCEEDED, a 5xx other than 501: the rebooting guest) is
asked again with backoff within the budget, and the timeout
(ErrRequestTimeout) then wraps the last failure. A toolbox that answers that
the sandbox is not running (ErrSandboxNotRunning) or that it failed to start
(ErrSandboxStartFailed, the answer after a reboot that failed) ends the wait
with one read of the sandbox: a state other than started (error after a
failed reboot) returns *SandboxTerminalStateError with the sandbox's reason,
else the toolbox's error is returned. Any other failure returns at once. A handle with no toolbox URL (one
built from an id) reads the sandbox once first. An answer without a status
string returns ErrBadRequest (source SDK) with nothing waited for; with
NoWait the answer is not read.

For a stop and a start, the wait counts started only after it has seen the
sandbox leave it (stopping, stopped or a start state), so the started before
the restart never ends it. Each step waits as the README's "How waits work" describes; a state
the events stream already held when a step began (possibly from before the
restart) counts only once a fresh snapshot shows it if it is the target,
while a held terminal state gets the shared confirming read, as for any
wait. Refused credentials, a closed client, a missing sandbox and a response
that breaks the API contract return their own error as for Wait
(ErrAuthentication or ErrForbidden, ErrClientClosed, ErrNotFound,
ErrBadRequest), except that a missing sandbox after a reported destroyed
confirms it (*SandboxTerminalStateError).

Reaching error, destroying or destroyed returns *SandboxTerminalStateError; so does a
return to stopped or paused once the wait has seen the start begin. The wait
runs out (ErrRequestTimeout) when the start after the stop is refused, or
fails before the wait sees it begin, and the sandbox stays stopped (the
reason is in Info().Error), and when the sandbox stops and starts again
between two of the wait's observations (reads or events). Reads are not
always in order: a read that shows a start state before the stop can let the
started before the restart end the wait.

Whether the sandbox can restart is the API's decision; a refusal surfaces as
its typed error: a sandbox class that cannot restart (macOS, or a GPU sandbox
that does not run in a virtual machine) returns ErrNotSupportedForClass, a
sandbox that is not persistent, not running or already restarting
ErrConflict with CodeConflict, a suspended organization ErrOrgSuspended, and
a project at its monthly budget ErrProjectBudgetExceeded.
ErrServiceUnavailable (503) means the platform could not start the restart
or, for a GPU sandbox, that a restart is still under way: check the sandbox
(its toolbox answers again once the reboot is done) before retrying, since a
retry reboots it again.

#### Sandbox.Resume

```go
func (s *Sandbox) Resume(ctx context.Context, opts *LifecycleWaitOptions) error
```

Resume resumes a paused sandbox, preserving disk, memory and processes,
and waits for started (default 60 seconds). Unlike Start, it does not cold-boot.
Returning to stopped is a *SandboxTerminalStateError. NoWait skips waiting.
A macOS sandbox is read once more after the events stream reports started,
while budget remains, for its boot mode and reservation; a failed read keeps
the observed success. Client.Resume by ID knows the class only when a read
during the wait reported it, and otherwise makes no such read. Other fields,
StartedAt, SpotEvictedAt and the lifecycle-policy deadlines included, are as
of the last read.

Whether the sandbox can resume is the API's decision; a refusal returns its
typed error. A sandbox that is not paused, or whose saved state is
unavailable, returns ErrConflict with CodeConflict, and a sandbox class that
cannot resume returns ErrNotSupportedForClass. A paused macOS sandbox whose Mac
reservation is ending returns ErrNoActiveReservation (409): its memory is on
that Mac, so another reservation cannot take it over. The sandbox is stopped
with its disk when the reservation ends, and Start can then start it under
another reservation. A suspended organization returns ErrOrgSuspended, a
project at its monthly budget ErrProjectBudgetExceeded, and a resume the
platform cannot take now ErrServiceUnavailable.
HTTP 503 (any code) and 429 (except LIMIT_EXCEEDED) refusals retry as on
Start; only refused attempts and retry pauses reduce readiness.
NoWait disables retries; WaitForever removes the SDK deadline.

#### Sandbox.RotateSigningKey

```go
func (s *Sandbox) RotateSigningKey(ctx context.Context) error
```

RotateSigningKey invalidates previously signed file URLs within approximately
30 seconds. The key is never returned. ErrUnsupportedOperation identifies a
caller-supplied direct toolbox URL that is not scoped to this sandbox.
A closed owning client returns ErrClientClosed before scope validation.

#### Sandbox.RunCode

```go
func (s *Sandbox) RunCode(ctx context.Context, code string, opts *RunCodeOptions) (*RunCodeResult, error)
```

RunCode executes code through Interpreter.Run. Context-free runs share state
per language. Explicit context loss returns ErrSessionNotFound without retry,
and an explicit context whose kernel exited returns ErrSessionEnded (410)
until it is deleted and created again.

The first run of a language starts its kernel and installs it when the image
does not ship it: Python installs ipykernel from PyPI (pypi.org,
files.pythonhosted.org) unless the image's Python has it and its venv module;
TypeScript and JavaScript download Deno from dl.deno.land unless deno is on
the image's PATH.
That run takes a few seconds longer, and a network policy blocking those hosts
prevents the install: allow them or use an image that ships the kernel. When
the sandbox ends the run before the code reaches a kernel (most often a kernel
that could not be installed or started), RunCode returns ErrKernelUnavailable
(source SDK) carrying the sandbox's setup diagnostic, alongside the partial
result with ProcessReasonFailed. A run that waited behind another run in an
explicit context that ended meanwhile (its kernel exited, or the context was
deleted) returns ErrSessionEnded (410, source SDK) carrying the sandbox's
diagnostic instead, with the same partial result. A kernel lost mid-run
returns its partial output with ProcessReasonLost and a nil error; its state
is gone. Context-free runs start a new kernel on the next run; an explicit
context has ended, and every later run in it returns ErrSessionEnded until it
is deleted and created again.

**Example**:

```go
ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
defer cancel()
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
sandbox, err := client.Get(ctx, "sandbox-id", nil)
if err != nil {
	log.Print(err)
	return
}
result, err := sandbox.RunCode(ctx, "print(40 + 2)", &daytona.RunCodeOptions{
	Stdout: os.Stdout, Timeout: 30 * time.Second,
})
if err != nil {
	log.Print(err)
	return
}
if result.Error != nil {
	fmt.Println(result.Error.Name, result.Error.Value)
}
```

#### Sandbox.SetLabels

```go
func (s *Sandbox) SetLabels(ctx context.Context, labels map[string]string) (map[string]string, error)
```

SetLabels replaces labels and returns the applied map. Nil clears all but the
reserved name label. Unless name is supplied, a detail read preserves its
current value; this read and write are not atomic. Empty keys return
ErrBadRequest before I/O, as do keys or values that are not valid UTF-8.
ErrConflict identifies deleting or deleted sandboxes.

#### Sandbox.Start

```go
func (s *Sandbox) Start(ctx context.Context, opts *LifecycleWaitOptions) error
```

Start requests a cold boot from disk, then waits for started (default 60
seconds, counted from acceptance). Saved memory and processes are discarded;
use Resume on a paused sandbox to preserve them.
It always submits start without reading or handling the current state locally.
The API decides whether it can start; refusals return the API's typed error
unchanged, including ErrConflict for running or transitioning sandboxes.
NoWait returns once accepted, without any reads.
HTTP 503 (any code) and 429 (except LIMIT_EXCEEDED) refusals retry within
that same budget. Only refused attempts and retry pauses reduce readiness,
not the accepted request's duration. Server hints, including zero, set the pause; without one,
it is 1 second doubling to 10 seconds. NoWait disables retries; WaitForever
removes the SDK deadline. An unadmittable retry returns the last refusal.
Admitted requests keep their ordinary request timeout and caller context;
transport failures and other statuses are never retried.
The wait after acceptance is the wait every call makes (the README's "How
waits work"), with one difference: a started state the events stream already
held before the request may predate it, so it ends the wait only once the
snapshot of a fresh subscribe (or a live event) shows it; a fresh target
event completes the wait without a read, except on macOS as below.
A macOS sandbox is read once more after the events stream reports started,
while budget remains, for its boot mode and reservation; a failed read keeps
the observed success. Client.Start by ID knows the class only when a read
during the wait reported it. Other fields,
StartedAt, SpotEvictedAt and the lifecycle-policy deadlines included, are as
of the last read.
An accepted cold start with a finite wait budget that stays stopped or paused
runs out that budget, returning ErrRequestTimeout; terminal failures return
*SandboxTerminalStateError; the wait's other errors are as for Wait.

#### Sandbox.State

```go
func (s *Sandbox) State() SandboxState
```

State returns the last observed state, or SandboxStateUnknown before a read.

#### Sandbox.Stop

```go
func (s *Sandbox) Stop(ctx context.Context, opts *LifecycleWaitOptions) error
```

Stop stops the sandbox and waits for stopped. The default wait is 60 seconds;
NoWait returns after acceptance. Toolbox calls require Start before reuse.
Persistence is required, including on macOS; Stop is unavailable on GPU.
Disk survives Stop/Start, memory and processes do not.
A failed completion returns ErrRequestTimeout or *SandboxTerminalStateError;
its other errors are as for Wait.

#### Sandbox.String

```go
func (s *Sandbox) String() string
```

String returns a credential-free description.

#### Sandbox.ToJSON

```go
func (s *Sandbox) ToJSON() SandboxHandleJSON
```

ToJSON returns an independent credential- and URL-free camelCase snapshot.
Marshal it with encoding/json. This is a snapshot, not a way back: resume a
stored sandbox with client.Get(ctx, json.SandboxID, nil).

**Example**:

```go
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
ctx := context.Background()
sandbox, err := client.Get(ctx, "sbx", nil)
if err != nil {
	fmt.Println(err)
	return
}
snapshot := sandbox.ToJSON()
encoded, err := json.Marshal(snapshot)
if err != nil {
	fmt.Println(err)
	return
}
fmt.Println(string(encoded))
// Resume later with client.Get(ctx, snapshot.SandboxID, nil).
```

#### Sandbox.UpdateEnv

```go
func (s *Sandbox) UpdateEnv(ctx context.Context, env map[string]string, opts *UpdateEnvOptions) error
```

UpdateEnv updates the extra environment inherited by subsequently started
processes, PTYs and sessions. Nil env sets nothing; nil options unsets nothing.
Empty names, names containing '=', NUL, CR or LF, and values containing NUL
return ErrBadRequest before I/O. Platform-reserved names are checked server-side.
The processes, PTYs and sessions started afterwards can read these variables:
pass credentials for HTTPS APIs as project secrets attached to the sandbox
instead.

#### Sandbox.UpdateLifecyclePolicy

```go
func (s *Sandbox) UpdateLifecyclePolicy(ctx context.Context, opts *LifecyclePolicyOptions) (*LifecyclePolicy, error)
```

UpdateLifecyclePolicy changes supplied policy settings and caches the echoed
policy. Nil or empty options return ErrBadRequest. Deleted sandboxes return
ErrConflict. Actions involving
deletion additionally require delete:sandboxes permission.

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
ctx := context.Background()
sandbox, err := client.Get(ctx, "sandbox-id", nil)
if err != nil {
	log.Fatal(err)
}
_, err = sandbox.UpdateLifecyclePolicy(ctx, &daytona.LifecyclePolicyOptions{
	Timeout: time.Hour, IdleExpiry: 10 * time.Minute, OnIdleTimeout: daytona.LifecycleActionDelete,
})
if err != nil {
	log.Fatal(err)
}
```

#### Sandbox.UpdateNetworkPolicy

```go
func (s *Sandbox) UpdateNetworkPolicy(
	ctx context.Context, spec NetworkPolicySpec, opts *IfMatchOptions,
) (*NetworkPolicyInfo, error)
```

UpdateNetworkPolicy replaces the whole desired policy using the last read's
ETag. Fields left unset are not kept from the current policy: a spec with
only OutboundProxy drops BlockAll and the allow lists (open egress through
the proxy), and one with a nil OutboundProxy removes the proxy.
Invalid policy combinations return ErrBadRequest before I/O. A stale ETag
returns ErrStaleNetworkPolicyRevision, without retrying the update.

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
ctx := context.Background()
sandbox, err := client.Get(ctx, "sandbox-id", nil)
if err != nil {
	log.Fatal(err)
}
current, err := sandbox.GetNetworkPolicy(ctx)
if err != nil {
	log.Fatal(err)
}
domains := []string{"api.example.com"}
_, err = sandbox.UpdateNetworkPolicy(ctx, daytona.NetworkPolicySpec{
	AllowDomains: &domains,
}, &daytona.IfMatchOptions{IfMatch: current.ETag})
if err != nil {
	log.Fatal(err)
}
```

#### Sandbox.Volumes

```go
func (s *Sandbox) Volumes() *SandboxVolumes
```

Volumes returns the sandbox's attached-volume pull service.

#### Sandbox.Wait

```go
func (s *Sandbox) Wait(ctx context.Context, opts *WaitOptions) error
```

Wait observes the server until any requested state is reached (default started).
A spent budget returns ErrRequestTimeout with source SDK (a terminal
report still being confirmed then raises instead, see below); an incompatible
terminal state returns *SandboxTerminalStateError, including its raw status
and any reason read from the server. Unknown server states keep waiting.
A terminal event without a reason borrows only a matching full read's
reason, never an earlier event's explanation.
An events socket's not-found returns ErrNotFound with source SDK only when
the socket knew the sandbox (was_known) or this client has already seen a
snapshot or event of it; a not-found for an id the socket has not seen yet
leaves the wait to the batched reads, and one from a socket chosen from an
earlier API response (a learned endpoint) is no answer: the sandbox is
subscribed again on its region's socket first. A plain read answering 404,
or a complete batched read that omits the sandbox, returns ErrNotFound too.
An id no request can carry, or an id of another kind, returns
ErrBadRequest before any request.
How the wait observes the sandbox (the events socket, the one read that
confirms a terminal report, the final check, the batched reads with no
socket, the macOS read after started) is described in the README's "How
waits work". A target state the socket reports ends the wait with no read;
a terminal report that is not the wait's target is confirmed only while
budget remains: with
the budget spent, or when the confirming read fails (other than refused
credentials, returned as ErrAuthentication or ErrForbidden, a closed
client, returned as ErrClientClosed, a response that breaks the API
contract, returned as ErrBadRequest, or a missing sandbox, returned as
ErrNotFound except after a reported destroyed, which it confirms), the wait returns
*SandboxTerminalStateError for the reported state. The handle takes a
stream report's state and error message, keeping its other fields as of the
last read (Refresh reloads them); a batched read also replaces every field
it carries. Caller cancellation is never hidden. The events socket's own
credential refusals (three closes in a row refusing the credential, or a
stream ticket refused with 401 or 403) move its waits to the batched reads,
where the API's own refusal (ErrAuthentication, ErrForbidden) ends them.
A transient failure of a polling or batched read (no response, a client
read timeout, HTTP 429 other than LIMIT_EXCEEDED, or a 5xx other than 501)
is retried after a backoff of 200 ms doubling to 5 s, or RetryAfter when
longer, within the budget; the last read failure is retained as the
timeout's cause. Other failures, including any other 4xx, 501, and
LIMIT_EXCEEDED, return at once, except that a batched read
(GET /sandboxes/batch-wait) retries every 429, LIMIT_EXCEEDED included. Two reads are never retried: the final
check's one read, and the read that confirms a terminal report (whose
failure returns the reported state, as above).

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
sandbox, err := client.Get(ctx, "sandbox-id", nil)
if err != nil {
	fmt.Println(err)
	return
}
err = sandbox.Wait(ctx, &daytona.WaitOptions{
	Until:   []daytona.SandboxState{daytona.SandboxStateStarted},
	Timeout: 30 * time.Second,
})
switch {
case errors.Is(err, daytona.ErrRequestTimeout):
	fmt.Println("Still waiting:", sandbox.State())
case err != nil:
	fmt.Println(err)
default:
	fmt.Println("Ready:", sandbox.ID())
}
```

## CreateAccessTokenOptions

```go
type CreateAccessTokenOptions struct {
	// Operations is nil for the server default; an empty slice grants none.
	// Unknown operations are rejected by the API, never silently narrowed.
	Operations []string
	// Ports is nil for the server default; an empty slice grants no ports.
	// Each port must be in 1..65535 and not reserved for the sandbox daemon.
	Ports []int
	// TTL is a positive whole-second lifetime. Zero uses the server default.
	// The API enforces its maximum lifetime.
	TTL time.Duration
}
```

CreateAccessTokenOptions selects the scope and lifetime of a delegated token.

## CreateProcessExitActionOptions

```go
type CreateProcessExitActionOptions struct {
	// PID is the id of a process running in the sandbox (ProcessInfo.PID of a
	// started process), from 1 to 2147483647.
	PID int
	// Action is ProcessExitActionDelete, ProcessExitActionStop or
	// ProcessExitActionPause.
	Action ProcessExitActionKind
	// Delay waits this long after the process exits before the action runs: a
	// whole number of seconds from 0 to MaxProcessExitActionDelay.
	Delay time.Duration
}
```

CreateProcessExitActionOptions names a process running in the sandbox and
what to do with the sandbox when it exits.

## FindByNameOptions

```go
type FindByNameOptions struct {
	// Region selects and filters by a region; empty or "local" uses the
	// default region and applies no region filter.
	Region string
}
```

FindByNameOptions selects a region. Empty, whitespace or "local" (ignoring
case) uses the default region and searches every region; any other value is
sent unchanged and returns only sandboxes in that region.

## ForkOptions

```go
type ForkOptions struct {
	// Name is an optional non-blank name; empty uses the server's generated name.
	Name string
	// Memory selects whether to copy memory. Nil uses the platform default:
	// Linux copies memory unless stopped; macOS copies disk only.
	// Explicit true on macOS is refused by the API.
	Memory *bool
	// Wait defaults to 60 seconds. NoWait performs only the POST; WaitForever
	// has no SDK deadline. Positive fractional durations are supported.
	Wait time.Duration
	// IdempotencyKey replays the same fork when the source and options match.
	// Empty generates a fresh key per call, even for named forks.
	IdempotencyKey string
}
```

ForkOptions selects the fork's name, memory copying, observation budget and retry key.

## GetSandboxOptions

```go
type GetSandboxOptions struct {
	// ToolboxURL overrides the sandbox's tools destination with a trusted HTTP
	// or HTTPS URL, without a query or fragment.
	ToolboxURL string
	// AccessToken is an optional caller-managed sandbox token.
	AccessToken string
}
```

GetSandboxOptions configures a sandbox connection. ToolboxURL is an explicitly
trusted direct URL; \{sandboxId\} and \{sandbox_id\} path placeholders are expanded.
AccessToken is caller-owned and is never automatically replaced.

#### GetSandboxOptions.GoString

```go
func (o GetSandboxOptions) GoString() string
```

GoString prints get options with the same redaction as String.

#### GetSandboxOptions.String

```go
func (o GetSandboxOptions) String() string
```

String prints all get options with a non-empty AccessToken redacted.

## ImageRef

```go
type ImageRef struct {
	// ID identifies the image.
	ID string
	// Name is the optional image name.
	Name string
	// contains filtered or unexported fields
}
```

ImageRef identifies the image a sandbox booted.

## LifecyclePolicy

```go
type LifecyclePolicy struct {
	// WakeOnRequest reports whether authenticated toolbox, SSH and private-preview
	// requests start or resume the sandbox.
	WakeOnRequest bool
	// Timeout is the lifetime budget; nil is absent and zero disables expiry.
	Timeout *time.Duration
	// OnTimeout is the action taken at the lifetime deadline.
	OnTimeout LifecycleAction
	// TimeoutAt is the effective lifetime deadline: the earliest time
	// OnTimeout runs, not an exact time (the platform acts shortly after it).
	TimeoutAt time.Time

	// IdleExpiry is the idle budget; nil is absent and zero disables expiry.
	IdleExpiry *time.Duration
	// OnIdleTimeout is the action taken at the idle deadline.
	OnIdleTimeout LifecycleAction
	// IdleTimeoutAt is the effective idle deadline: the earliest time
	// OnIdleTimeout runs, not an exact time.
	IdleTimeoutAt time.Time

	// LastActivityAt is the activity observation timestamp.
	LastActivityAt time.Time

	// LastActivitySource is the open server activity source.
	LastActivitySource string
	// contains filtered or unexported fields
}
```

LifecyclePolicy is the observed timeout/idle policy. Nil durations mean not
reported; a reported zero disables that expiry. Actions are open strings.

## MCPEndpoint

```go
type MCPEndpoint struct {
	// URL is the sandbox-scoped Streamable HTTP endpoint.
	URL string
	// Headers contains the sensitive Authorization bearer header.
	Headers http.Header
	// ExpiresAt is the delegated credential's expiration timestamp.
	ExpiresAt time.Time
	// RecommendedTimeout is the MCP client's recommended per-call ceiling.
	RecommendedTimeout time.Duration
}
```

MCPEndpoint contains the connection details for one sandbox's MCP server.
String and GoString omit credentials; Headers must not be logged or shared.

#### MCPEndpoint.GoString

```go
func (e MCPEndpoint) GoString() string
```

GoString returns a credential-free endpoint description.

#### MCPEndpoint.String

```go
func (e MCPEndpoint) String() string
```

String returns a credential-free endpoint description.

## MCPEndpointOptions

```go
type MCPEndpointOptions struct {
	// TTL is a whole-second lifetime of at most one hour. Zero uses the
	// deployment's default (one hour in production); negative, fractional
	// and longer lifetimes return ErrBadRequest. Ask for a new endpoint
	// before expiry for longer runs.
	TTL time.Duration
}
```

MCPEndpointOptions selects the lifetime of a Sandbox MCP credential.

## MacBootMode

```go
type MacBootMode string
```

MacBootMode is an open server-defined macOS boot mode.

## PortAssignment

```go
type PortAssignment struct {
	// HostPort is the host-side port.
	HostPort int
	// VMPort is the sandbox-side port.
	VMPort int
	// Protocol is the open server protocol name.
	Protocol string
}
```

PortAssignment is an observed sandbox port assignment.

## ProcessExitAction

```go
type ProcessExitAction struct {
	Status    ProcessExitActionStatus
	RawStatus string
	// ID is the value CancelProcessExitAction takes as IfMatch.
	ID        string
	PID       int
	Action    ProcessExitActionKind
	RawAction string
	Delay     time.Duration
	// CreatedAt is zero for an action armed in another sandbox whose memory
	// this one was restored from.
	CreatedAt time.Time
}
```

ProcessExitAction is a sandbox's process exit action. Every field but Status
and RawStatus is zero when Status is ProcessExitActionStatusUnset.

## ProcessExitActionKind

```go
type ProcessExitActionKind string
```

ProcessExitActionKind is what a process exit action does to the sandbox once
the process exits.

```go
const (
	// ProcessExitActionDelete deletes the sandbox.
	ProcessExitActionDelete ProcessExitActionKind = "delete"
	// ProcessExitActionStop stops the sandbox.
	ProcessExitActionStop ProcessExitActionKind = "stop"
	// ProcessExitActionPause pauses the sandbox.
	ProcessExitActionPause ProcessExitActionKind = "pause"
	// ProcessExitActionKindUnknown is an action this release does not know;
	// ProcessExitAction.RawAction holds the wire value.
	ProcessExitActionKindUnknown ProcessExitActionKind = "unknown"
)
```

## ProcessExitActionStatus

```go
type ProcessExitActionStatus string
```

ProcessExitActionStatus is how far a process exit action has come.

```go
const (
	// ProcessExitActionStatusUnset means no process exit action is armed.
	ProcessExitActionStatusUnset ProcessExitActionStatus = "unset"
	// ProcessExitActionStatusArmed means the process runs, or it has exited and
	// the delay has not elapsed yet.
	ProcessExitActionStatusArmed ProcessExitActionStatus = "armed"
	// ProcessExitActionStatusFired means the process exited and the delay
	// elapsed; the action is being run.
	ProcessExitActionStatusFired ProcessExitActionStatus = "fired"
	// ProcessExitActionStatusUnknown is a status this release does not know;
	// ProcessExitAction.RawStatus holds the wire value.
	ProcessExitActionStatusUnknown ProcessExitActionStatus = "unknown"
)
```

## SandboxAccessToken

```go
type SandboxAccessToken struct {
	// AccessToken is sensitive bearer material; do not log or share it publicly.
	AccessToken string
	// TokenType is the server token type, usually Bearer.
	TokenType string
	// ExpiresAt is the credential's expiration timestamp.
	ExpiresAt time.Time
	// Operations contains the granted operations, including future server values.
	Operations []string
	// Ports contains the granted ports; nil means unrestricted ports.
	Ports []int
}
```

SandboxAccessToken is a scoped credential for one sandbox. It cannot refresh
itself or mint further credentials. String and GoString omit its secret.

#### SandboxAccessToken.GoString

```go
func (t SandboxAccessToken) GoString() string
```

GoString returns a credential-free token description.

#### SandboxAccessToken.String

```go
func (t SandboxAccessToken) String() string
```

String returns a credential-free token description.

## SandboxArtifactJSON

```go
type SandboxArtifactJSON struct {
	// ID is the artifact identity.
	ID string `json:"id"`
	// Name is omitted unless reported.
	Name *string `json:"name,omitempty"`
}
```

SandboxArtifactJSON identifies an image or snapshot in SandboxHandleJSON.

## SandboxClass

```go
type SandboxClass string
```

SandboxClass identifies the sandbox operating-system class.

```go
const (
	// SandboxClassUnknown is an unrecognized server class; see RawClass.
	SandboxClassUnknown SandboxClass = "unknown"
	// SandboxClassLinux identifies Linux sandboxes.
	SandboxClassLinux SandboxClass = "linux"
	// SandboxClassMacOS identifies macOS sandboxes.
	SandboxClassMacOS SandboxClass = "macos"
	// SandboxClassGPU identifies GPU sandboxes.
	SandboxClassGPU SandboxClass = "gpu"
)
```

## SandboxDesktopJSON

```go
type SandboxDesktopJSON struct {
	// Environment is the normalized environment.
	Environment DesktopEnvironment `json:"environment"`
	// RawEnvironment is the server's environment verbatim.
	RawEnvironment string `json:"rawEnvironment"`
	// Resolution is the desktop size in pixels.
	Resolution SandboxDesktopResolutionJSON `json:"resolution"`
}
```

SandboxDesktopJSON is DesktopSettings in SandboxHandleJSON.

## SandboxDesktopResolutionJSON

```go
type SandboxDesktopResolutionJSON struct {
	// Width is the width in pixels.
	Width int `json:"width"`
	// Height is the height in pixels.
	Height int `json:"height"`
}
```

SandboxDesktopResolutionJSON is a desktop size in SandboxHandleJSON.

## SandboxHandleJSON

```go
type SandboxHandleJSON struct {
	// SandboxID is the stable sandbox identity.
	SandboxID string `json:"sandboxId"`
	// Name is the last reported name, including a reported empty name.
	Name *string `json:"name,omitempty"`
	// State is the normalized state, omitted until known.
	State SandboxState `json:"state,omitempty"`
	// RawState is the server's status verbatim.
	RawState string `json:"rawState,omitempty"`
	// Image identifies the boot image.
	Image *SandboxArtifactJSON `json:"image,omitempty"`
	// Snapshot identifies the resumed snapshot.
	Snapshot *SandboxArtifactJSON `json:"snapshot,omitempty"`
	// Region is the explicit or inferred region.
	Region string `json:"region,omitempty"`
	// Labels is omitted until observed; a reported empty map writes {}.
	Labels *map[string]string `json:"labels,omitempty"`
	// CPU is reserved CPU in cores.
	CPU *float64 `json:"cpu,omitempty"`
	// CPUMax is the CPU limit in cores.
	CPUMax *float64 `json:"cpuMax,omitempty"`
	// MemoryMiB is reserved memory in MiB.
	MemoryMiB *int64 `json:"memoryMib,omitempty"`
	// MemoryMaxMiB is the memory limit in MiB.
	MemoryMaxMiB *int64 `json:"memoryMaxMib,omitempty"`
	// DiskMiB is writable capacity in MiB.
	DiskMiB *int64 `json:"diskMib,omitempty"`
	// DiskMaxMiB is the disk limit in MiB.
	DiskMaxMiB *int64 `json:"diskMaxMib,omitempty"`
	// Deprecated: GiB; use MemoryMiB.
	Memory *float64 `json:"memory,omitempty"`
	// Deprecated: GiB; use MemoryMaxMiB.
	MemoryMax *float64 `json:"memoryMax,omitempty"`
	// Deprecated: GiB; use DiskMiB.
	Disk *float64 `json:"disk,omitempty"`
	// Deprecated: GiB; use DiskMaxMiB.
	DiskMax *float64 `json:"diskMax,omitempty"`
	// SandboxClass is the normalized operating-system class.
	SandboxClass SandboxClass `json:"sandboxClass,omitempty"`
	// RawSandboxClass is the server's class verbatim.
	RawSandboxClass string `json:"rawSandboxClass,omitempty"`
	// Persistent reports disk persistence.
	Persistent *bool `json:"persistent,omitempty"`
	// KVM reports nested virtualization (/dev/kvm).
	KVM *bool `json:"kvm,omitempty"`
	// Desktop is the stored desktop settings (DesktopSettings), when a read
	// reported them: those of the create, or for a sandbox restored from a
	// snapshot or forked, those captured from its source. Not live display state.
	Desktop *SandboxDesktopJSON `json:"desktop,omitempty"`
	// Spot reports interruptible capacity.
	Spot *bool `json:"spot,omitempty"`
	// SpotEvictedAt is the server's RFC 3339 timestamp verbatim.
	SpotEvictedAt string `json:"spotEvictedAt,omitempty"`
	// GPUCount is the number of GPUs the API reported; nil when none was
	// reported, while 0 is a reported count.
	GPUCount *int `json:"gpuCount,omitempty"`
	// GPUType is the GPU type the API reported; empty when none was reported.
	GPUType GPUType `json:"gpuType,omitempty"`
	// LifecyclePolicy is the observed automatic expiry policy.
	LifecyclePolicy *SandboxLifecycleJSON `json:"lifecyclePolicy,omitempty"`
	// ForkedFrom identifies the source sandbox.
	ForkedFrom *string `json:"forkedFrom,omitempty"`
	// ReservationID identifies the associated Mac reservation.
	ReservationID *string `json:"reservationId,omitempty"`
	// User is the reported operating-system user.
	User *string `json:"user,omitempty"`
	// Error is the reported failure explanation.
	Error *string `json:"error,omitempty"`
	// ImageBuildID identifies the associated image build.
	ImageBuildID *string `json:"imageBuildId,omitempty"`
	// CreatedAt is the server's RFC 3339 creation timestamp verbatim.
	CreatedAt string `json:"createdAt,omitempty"`
	// UpdatedAt is the server's RFC 3339 update timestamp verbatim.
	UpdatedAt string `json:"updatedAt,omitempty"`
	// StartedAt is the server's RFC 3339 last start timestamp verbatim.
	StartedAt string `json:"startedAt,omitempty"`
	// StoppedAt is the server's RFC 3339 last stop timestamp verbatim.
	StoppedAt string `json:"stoppedAt,omitempty"`
}
```

SandboxHandleJSON is a credential- and URL-free camelCase metadata snapshot,
shared with the other SDKs. Nil optional fields are omitted, including unknown
capacity on a create handle. Use MiB capacity fields; CPU is cores.
This is not reconnectable data: resume with client.Get(ctx, json.SandboxID, nil).

## SandboxInfo

```go
type SandboxInfo struct {
	// ID is the stable sandbox ID.
	ID string
	// Name is the last observed name.
	Name string
	// State is the normalized lifecycle state.
	State SandboxState
	// RawState is the server's lifecycle status verbatim.
	RawState string
	// Class is the normalized operating-system class.
	Class SandboxClass
	// RawClass is the server's class verbatim.
	RawClass string
	// Error is the server's failure explanation.
	Error string
	// Image identifies the boot image, if reported.
	Image *ImageRef
	// Snapshot identifies the resumed memory snapshot, if reported.
	Snapshot *SnapshotRef
	// Labels is an independent map; nil means not yet observed.
	Labels map[string]string
	// Resources contains reserved capacity and reported maxima.
	Resources Resources
	// User is the default operating-system user.
	User string
	// Region is the explicit region, or the tag inferred from ID.
	Region string
	// MacBootMode is an open server-defined macOS boot mode.
	MacBootMode MacBootMode
	// Persistent reports disk persistence; nil means not reported.
	Persistent *bool
	// KVM reports whether the sandbox was created with nested
	// virtualization, so it has /dev/kvm; nil means not reported. A Create
	// or CreateFromBuild handle holds the requested value (nil when the
	// create left it to the server default) until a read reports it. A read
	// that omits it keeps the value the handle already knows.
	KVM *bool
	// Desktop is the desktop the sandbox was created with, or for a forked
	// or snapshot-restored sandbox the one captured from its source (see
	// DesktopSettings), read from every response that carries it: Get,
	// Refresh, and List and Search items. Nil for a sandbox without a desktop,
	// and on a Create or Fork handle until a read (Refresh), since those
	// responses have no such field. A wait's batched read, whose items omit
	// it, keeps the value the handle has. A List or Search item also keeps
	// its own value when the detail read for its toolbox omits the field,
	// while Refresh takes the detail as it is: one that omits the field
	// clears the value.
	Desktop *DesktopSettings
	// Spot reports interruptible capacity; nil means not reported.
	Spot *bool
	// SpotEvictedAt is zero until an eviction is reported.
	SpotEvictedAt time.Time

	// GPUCount is the number of GPUs the API reports for the sandbox. Nil when
	// no read has reported it (a create response does not carry it); 0 is a
	// reported count, as a Linux or macOS sandbox may report it.
	GPUCount *int
	// GPUType is the GPU type the API reports for the sandbox, such as
	// GPUTypeH100, or GPUTypeGB10 for a DGX Spark; a type this SDK does not
	// list is kept as reported. Empty when no read has reported it (a create
	// response does not carry it), for a sandbox without GPUs, and while the
	// platform does not know a GPU sandbox's type yet (before it is placed on
	// a machine).
	GPUType GPUType
	// LifecyclePolicy is the observed automatic expiry policy.
	LifecyclePolicy *LifecyclePolicy
	// ForkedFrom identifies the source sandbox of a fork.
	ForkedFrom string
	// ReservationID identifies the associated Mac reservation.
	ReservationID string
	// ImageBuildID identifies the associated image build.
	ImageBuildID string
	// SSHGatewayHost is the SSH gateway host for the sandbox's region as of
	// the last read, or empty when not reported. Get and Refresh report it;
	// list and search items may omit it. A handle from Create or Fork has no
	// gateway until a read fills it, so call Refresh first. Connect as the user
	// "<sandbox id>#<token>" with a token from CreateAccessToken granting
	// "ssh". It is not part of ToJSON.
	SSHGatewayHost string
	// SSHGatewayPort is the SSH gateway port as of the last read, or zero when
	// not reported (a reported 0 is no port either).
	SSHGatewayPort int
	// CreatedAt is the creation timestamp, or zero when absent (a create or
	// fork handle no read has filled).
	CreatedAt time.Time

	// UpdatedAt is the update timestamp as of the last read, or zero when absent.
	UpdatedAt time.Time

	// StartedAt is the last start timestamp as of the last read, or zero when
	// absent. A wait an events frame decides does not refresh it.
	StartedAt time.Time

	// StoppedAt is the last stop timestamp as of the last read, or zero when
	// absent. A wait an events frame decides does not refresh it.
	StoppedAt time.Time

	// LastActivityAt is the last activity timestamp, or zero when absent.
	LastActivityAt time.Time
	// CreateTimeoutAt is the create deadline, or zero when absent.
	CreateTimeoutAt time.Time
	// PortMap contains observed port assignments.
	PortMap []PortAssignment
	// contains filtered or unexported fields
}
```

SandboxInfo is a caller-owned snapshot of a handle's last observation.
Nil optional fields mean not reported. Labels are nil before a detail read.

## SandboxLifecycleJSON

```go
type SandboxLifecycleJSON struct {
	// WakeOnRequest allows authenticated requests to start or resume the sandbox.
	WakeOnRequest bool `json:"wakeOnRequest"`
	// TimeoutSeconds is the lifetime budget; zero disables expiry.
	TimeoutSeconds *int64 `json:"timeoutSeconds,omitempty"`
	// OnTimeout is the open server-defined lifetime action.
	OnTimeout *string `json:"onTimeout,omitempty"`
	// TimeoutAt is the effective lifetime deadline, in RFC 3339.
	TimeoutAt string `json:"timeoutAt,omitempty"`
	// IdleExpirySeconds is the idle budget; zero disables expiry.
	IdleExpirySeconds *int64 `json:"idleExpirySeconds,omitempty"`
	// OnIdleTimeout is the open server-defined idle action.
	OnIdleTimeout *string `json:"onIdleTimeout,omitempty"`
	// IdleTimeoutAt is the effective idle deadline, in RFC 3339.
	IdleTimeoutAt string `json:"idleTimeoutAt,omitempty"`
	// LastActivityAt is the activity observation timestamp, in RFC 3339.
	LastActivityAt string `json:"lastActivityAt,omitempty"`
	// LastActivitySource is the open server-defined activity source.
	LastActivitySource *string `json:"lastActivitySource,omitempty"`
}
```

SandboxLifecycleJSON is the shared camelCase lifecycle snapshot. Durations
are seconds, not nanoseconds. Timestamp strings preserve server formatting.

## SandboxState

```go
type SandboxState string
```

SandboxState is the normalized lifecycle state; RawState keeps the wire value.

```go
const (
	// SandboxStateUnknown is an unrecognized or not yet observed state.
	SandboxStateUnknown SandboxState = "unknown"
	// SandboxStateQueued means the sandbox is waiting for placement.
	SandboxStateQueued SandboxState = "queued"
	// SandboxStateCreating means provisioning is in progress.
	SandboxStateCreating SandboxState = "creating"
	// SandboxStateStarting means the sandbox is booting.
	SandboxStateStarting SandboxState = "starting"
	// SandboxStateStarted means the sandbox is running.
	SandboxStateStarted SandboxState = "started"
	// SandboxStatePausing means pause is in progress.
	SandboxStatePausing SandboxState = "pausing"
	// SandboxStatePaused means the sandbox is paused.
	SandboxStatePaused SandboxState = "paused"
	// SandboxStateStopping means stop is in progress.
	SandboxStateStopping SandboxState = "stopping"
	// SandboxStateStopped means the sandbox is stopped.
	SandboxStateStopped SandboxState = "stopped"
	// SandboxStateDestroying means deletion is in progress.
	SandboxStateDestroying SandboxState = "destroying"
	// SandboxStateDestroyed means the sandbox was deleted.
	SandboxStateDestroyed SandboxState = "destroyed"
	// SandboxStateError means the sandbox failed or was lost.
	SandboxStateError SandboxState = "error"
)
```

## SearchSandboxesOptions

```go
type SearchSandboxesOptions struct {
	// Q is free text, matched word by word: a sandbox matches when any word of
	// Q is a word of its name or image reference (whole words, no prefix
	// matching: use NamePrefix or ImageRefPrefix). A Q shaped like a sandbox
	// ID also matches that sandbox. Results follow Sort and Order (newest
	// first by default), not relevance.
	Q string
	// NamePrefix filters by name prefix.
	NamePrefix string
	// IDPrefix filters by ID prefix.
	IDPrefix string
	// States accepts known SDK states and expands them to server statuses.
	States []SandboxState
	// Classes selects known operating-system classes.
	Classes []SandboxClass
	// Regions selects region IDs without comma characters.
	Regions []string
	// ImageRef selects an exact image reference.
	ImageRef string
	// ImageRefPrefix selects an image-reference prefix.
	ImageRefPrefix string
	// Labels matches containment of all supplied pairs.
	Labels map[string]string
	// Persistent filters by persistence; nil omits the filter.
	Persistent *bool
	// Spot selects interruptible capacity; nil omits the filter.
	Spot *bool
	// ForkedFrom selects forks of a sandbox.
	ForkedFrom string
	// MinCores is the inclusive minimum CPU limit in cores.
	MinCores *float64
	// MaxCores is the inclusive maximum CPU limit in cores.
	MaxCores *float64
	// MinMemoryMiB is an inclusive memory bound in MiB.
	MinMemoryMiB *int64
	// MaxMemoryMiB is an inclusive memory bound in MiB.
	MaxMemoryMiB *int64
	// MinDiskMiB is an inclusive disk bound in MiB.
	MinDiskMiB *int64
	// MaxDiskMiB is an inclusive disk bound in MiB.
	MaxDiskMiB *int64
	// CreatedStartAt is an inclusive creation bound.
	CreatedStartAt time.Time
	// CreatedEndAt is an exclusive creation bound.
	CreatedEndAt time.Time
	// UpdatedStartAt is an inclusive update bound.
	UpdatedStartAt time.Time
	// UpdatedEndAt is an exclusive update bound.
	UpdatedEndAt time.Time
	// LastActivityStartAt is an inclusive activity bound.
	LastActivityStartAt time.Time
	// LastActivityEndAt is an exclusive activity bound.
	LastActivityEndAt time.Time
	// Sort defaults to creation time.
	Sort SearchSort
	// Order defaults to descending.
	Order SortOrder
	// Limit is 1–200; zero uses the server default.
	Limit int
	// Cursor is the opaque continuation cursor.
	Cursor string
}
```

SearchSandboxesOptions filters sandboxes. Filters combine with AND; values within
States, Classes and Regions combine with OR. Nil slices/maps omit filters;
explicit empty ones are invalid. Memory/disk bounds are MiB, CPU bounds cores.
Zero timestamps omit bounds; starts are inclusive and ends exclusive.

## SearchSort

```go
type SearchSort string
```

SearchSort selects the search ordering field. Zero uses created_at.

```go
const (
	// SearchSortCreatedAt sorts by creation.
	SearchSortCreatedAt SearchSort = "created_at"
	// SearchSortUpdatedAt sorts by last update.
	SearchSortUpdatedAt SearchSort = "updated_at"
	// SearchSortLastActivityAt sorts by last activity.
	SearchSortLastActivityAt SearchSort = "last_activity_at"
	// SearchSortName sorts by name.
	SearchSortName SearchSort = "name"
	// SearchSortCores sorts by CPU limit in cores.
	SearchSortCores SearchSort = "cores"
	// SearchSortMemoryMiB sorts by memory in MiB.
	SearchSortMemoryMiB SearchSort = "memory_mib"
	// SearchSortDiskMiB sorts by disk in MiB.
	SearchSortDiskMiB SearchSort = "disk_mib"
)
```

## SnapshotRef

```go
type SnapshotRef struct {
	// ID identifies the snapshot.
	ID string
	// Name is the optional snapshot name.
	Name string
	// contains filtered or unexported fields
}
```

SnapshotRef identifies the memory snapshot a sandbox resumed.

## SortOrder

```go
type SortOrder string
```

SortOrder selects ascending or descending results. Zero uses descending.

```go
const (
	// SortOrderAscending requests smallest/oldest first.
	SortOrderAscending SortOrder = "asc"
	// SortOrderDescending requests largest/newest first.
	SortOrderDescending SortOrder = "desc"
)
```

## SystemMetrics

```go
type SystemMetrics struct {
	// Timestamp is when the sandbox sampled these metrics.
	Timestamp time.Time
	// CPUCount is the nonnegative number of CPUs, at most 2^31-1.
	CPUCount int64
	// CPUUtilization is the fraction of CPU capacity in use, from zero to one.
	CPUUtilization float64
	// MemoryUsageBytes is used memory in bytes.
	MemoryUsageBytes int64
	// MemoryTotalBytes is total memory in bytes.
	MemoryTotalBytes int64
	// DiskUsageBytes is used disk capacity in bytes.
	DiskUsageBytes int64
	// DiskTotalBytes is total disk capacity in bytes.
	DiskTotalBytes int64
}
```

SystemMetrics is one sandbox CPU, memory and disk usage observation.

## UpdateEnvOptions

```go
type UpdateEnvOptions struct {
	// Unset removes these SDK-managed entries; image environment is unchanged.
	Unset []string
}
```

UpdateEnvOptions selects SDK-managed environment variables to remove.

## WaitOptions

```go
type WaitOptions struct {
	// Until defaults to started when nil. An empty slice is invalid.
	// Valid targets are queued, starting, started, pausing, paused, stopping,
	// stopped, destroying and destroyed. Any one target completes the wait.
	Until []SandboxState
	// Timeout defaults to 60 seconds. NoWait skips observation; WaitForever
	// removes the SDK deadline. The context deadline still applies.
	Timeout time.Duration
}
```

WaitOptions selects the state and budget for Sandbox.Wait.

## MaxProcessExitActionDelay

```go
const MaxProcessExitActionDelay = 24 * time.Hour
```

MaxProcessExitActionDelay is the longest Delay a process exit action takes.
