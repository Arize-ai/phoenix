# Errors (Go SDK reference)

## Contents

- [BuildLogInterruptedError](#buildloginterruptederror)
- [DockerNotReadyError](#dockernotreadyerror)
- [DockerWaitTimeoutError](#dockerwaittimeouterror)
- [Error](#error)
- [ErrorDetails](#errordetails)
- [ImageBuildFailedError](#imagebuildfailederror)
- [ImageBuildTimeoutError](#imagebuildtimeouterror)
- [QueueTimeoutError](#queuetimeouterror)
- [SandboxCreateConnectionError](#sandboxcreateconnectionerror)
- [SandboxCreateRequestTimeoutError](#sandboxcreaterequesttimeouterror)
- [SandboxTerminalStateError](#sandboxterminalstateerror)
- [SourceAPI, …](#sourceapi-)
- [CodeBuildLogInterrupted](#codebuildloginterrupted)
- [ErrBadRequest, …](#errbadrequest-)
- [ErrBuildLogInterrupted](#errbuildloginterrupted)
- [ErrTransferCancelled](#errtransfercancelled)
- [Error codes](#error-codes)

## BuildLogInterruptedError

```go
type BuildLogInterruptedError struct {
	// SDKError is the underlying observation failure.
	SDKError *Error
	// Cursor is the last successfully delivered checkpoint, if any.
	Cursor string
}
```

BuildLogInterruptedError preserves the last successfully delivered checkpoint.
Every instance matches ErrBuildLogInterrupted through errors.Is; the cause's
category and code remain reachable through Unwrap.

#### BuildLogInterruptedError.Error

```go
func (e *BuildLogInterruptedError) Error() string
```

Error describes the interrupted observation.

#### BuildLogInterruptedError.Is

```go
func (e *BuildLogInterruptedError) Is(target error) bool
```

Is matches ErrBuildLogInterrupted independently of the underlying cause.

#### BuildLogInterruptedError.Unwrap

```go
func (e *BuildLogInterruptedError) Unwrap() error
```

Unwrap exposes the underlying SDK error.

## DockerNotReadyError

```go
type DockerNotReadyError struct {
	// SDKError is the underlying conflict.
	SDKError *Error
	// Status is the terminal Docker status.
	Status DockerStatus
}
```

DockerNotReadyError carries a Docker state that cannot become ready this boot.

#### DockerNotReadyError.Error

```go
func (e *DockerNotReadyError) Error() string
```

Error describes the terminal Docker state, even when SDKError is nil.

#### DockerNotReadyError.Unwrap

```go
func (e *DockerNotReadyError) Unwrap() error
```

Unwrap exposes the conflict, or nil when absent.

## DockerWaitTimeoutError

```go
type DockerWaitTimeoutError struct {
	// SDKError is the underlying request timeout.
	SDKError *Error
	// Status is nil if no status was observed before timeout.
	Status *DockerStatus
}
```

DockerWaitTimeoutError carries the last status, if any, before a wait expired.

#### DockerWaitTimeoutError.Error

```go
func (e *DockerWaitTimeoutError) Error() string
```

Error describes the wait timeout, even when SDKError is nil.

#### DockerWaitTimeoutError.Unwrap

```go
func (e *DockerWaitTimeoutError) Unwrap() error
```

Unwrap exposes the request timeout, or nil when absent.

## Error

```go
type Error struct {
	// StatusCode is zero when no HTTP status applies.
	StatusCode int
	// Code is the open, machine-readable error code.
	Code string
	// Source identifies the error-producing component.
	Source string
	// Message is the server or SDK explanation, including a wrapped local cause.
	Message string
	// RequestID identifies the server request, when reported.
	RequestID string
	// TraceID identifies the server trace, when reported: the error body's
	// trace_id, else the x-daytona-trace-id response header (so it is also set
	// for non-JSON gateway errors).
	TraceID string
	// RetryAfter is a retry hint, not an automatic retry policy.
	RetryAfter time.Duration
	// Err is the underlying cause, including context cancellation.
	Err error
	// Details holds optional server error data; absent fields are zero.
	Details ErrorDetails
	// PageCursor is set on an error that ends a ListAll / SearchAll /
	// ListEndpointsAll walk: the cursor of the page whose read failed, or of
	// the next page when the context was cancelled between pages (empty for
	// the walk's first page without a cursor, and after a cancellation while a
	// page's items were being yielded). Pass it as the Cursor option of the
	// same call to resume with that page.
	PageCursor string
	// contains filtered or unexported fields
}
```

Error is a Daytona server or SDK failure. Code and Source are open vocabularies.
StatusCode is zero when no HTTP status exists. Err preserves the underlying
cause, including context cancellation. Match categories or codes with errors.Is.

**Example**:

```go
err := &daytona.Error{StatusCode: 404, Code: daytona.CodeFileNotFound, Source: daytona.SourceDaemon}
fmt.Println(errors.Is(err, daytona.ErrFileNotFound))
fmt.Println(errors.Is(err, daytona.ErrNotFound))
var detail *daytona.Error
if errors.As(err, &detail) {
	fmt.Println(detail.Code)
}
// Output:
// true
// true
// FILE_NOT_FOUND
```

Output:

```text
true
true
FILE_NOT_FOUND
```

#### Error.Error

```go
func (e *Error) Error() string
```

Error returns the message with its code and HTTP status, omitting absent or
duplicate parts. Message holds the explanation alone.

#### Error.Is

```go
func (e *Error) Is(target error) bool
```

Is matches code sentinels and the category selected by source/code, then status.

#### Error.Unwrap

```go
func (e *Error) Unwrap() error
```

Unwrap exposes the original cause.

## ErrorDetails

```go
type ErrorDetails struct {
	// Feature is the feature the organization lacks (CodeFeatureNotEnabled).
	Feature string
	// Entitlement is the entitlement the organization lacks
	// (CodeEntitlementRequired).
	Entitlement string
	// Replacement names what replaces a removed resource or route (CodeGone).
	Replacement string
	// FirstAvailableCursor is the oldest cursor still available
	// (CodeCursorExpired).
	FirstAvailableCursor string
	// StatedRegion is the region the request stated (CodeRegionMismatch).
	StatedRegion string
	// ActualRegion is the region actually in effect (CodeRegionMismatch).
	ActualRegion string
	// UnknownRegion is the region the server did not recognize
	// (CodeUnknownRegion).
	UnknownRegion string
	// LimitName is the machine name of the exhausted organization limit
	// (CodeLimitExceeded); "max_queued_vms" means the queued backlog of
	// sandboxes waiting for capacity is full.
	LimitName string
	// LimitCurrent is the organization's current count for LimitName
	// (CodeLimitExceeded); nil when not reported.
	LimitCurrent *int64
	// LimitMax is the maximum allowed (CodeLimitExceeded,
	// CodeIdleOutOfRange, CodeCreateTTLOutOfRange); nil when not reported.
	LimitMax *int64
	// MaxBytes is the size limit in bytes (CodeImageTooLarge,
	// CodeSnapshotTooLarge); nil when not reported.
	MaxBytes *int64
	// Bytes is the artifact's size in bytes (CodeImageTooLarge,
	// CodeSnapshotTooLarge); nil when not reported.
	Bytes *int64
	// RetryAfterSeconds is the body's retry_after_seconds hint, typically set by
	// CodeSandboxTransitionInProgress; nil when absent, negative or mistyped.
	// Unlike RetryAfter, it excludes HTTP and millisecond hints.
	RetryAfterSeconds *int64
}
```

ErrorDetails is optional server error data, typically set by the codes named
in each field's comment. Absent or mistyped fields are zero.

## ImageBuildFailedError

```go
type ImageBuildFailedError struct {
	// SDKError is the underlying build failure.
	SDKError *Error
	// ImageID identifies the failed image, when known.
	ImageID string
	// BuildError is the build's recorded failure detail.
	BuildError string
}
```

ImageBuildFailedError names a failed image and its recorded build error.

#### ImageBuildFailedError.Error

```go
func (e *ImageBuildFailedError) Error() string
```

Error describes the build failure, even when SDKError is nil.

#### ImageBuildFailedError.Unwrap

```go
func (e *ImageBuildFailedError) Unwrap() error
```

Unwrap exposes the IMAGE_BUILD_FAILED error, or nil when absent.

## ImageBuildTimeoutError

```go
type ImageBuildTimeoutError struct {
	// SDKError is the underlying REQUEST_TIMEOUT error.
	SDKError *Error
	// ImageID identifies the image: still building when the caller's budget
	// ran out, or failed when Reason is set.
	ImageID string
	// Reason is "queue_timed_out" when the server failed the build because no
	// builder took it in time; empty when the caller's own budget ran out.
	Reason string
}
```

ImageBuildTimeoutError reports a build the server accepted that did not
finish within the caller's build budget (BuildAndWait's Timeout,
CreateFromBuild's BuildTimeout). The build keeps running on the server;
ImageID lets the caller follow it (Images().FollowBuildLogs), wait on it
(Images().Get with Wait) or delete it. It unwraps to the REQUEST_TIMEOUT
error, so errors.Is(err, ErrRequestTimeout) still holds.

It also reports a build the server gave up on because no builder took it
before the image's CreateTimeout: the image is failed with the error
queue_timed_out, Reason is "queue_timed_out", and nothing keeps running.

#### ImageBuildTimeoutError.Error

```go
func (e *ImageBuildTimeoutError) Error() string
```

Error describes the timed-out build, even when SDKError is nil.

#### ImageBuildTimeoutError.Unwrap

```go
func (e *ImageBuildTimeoutError) Unwrap() error
```

Unwrap exposes the REQUEST_TIMEOUT error, or nil when absent.

## QueueTimeoutError

```go
type QueueTimeoutError struct {
	*SandboxTerminalStateError
	// TimeoutAt is the deadline that passed: the create's create_timeout_at,
	// or the wake's start_timeout_at from the accepted request. Zero when
	// the server did not report it.
	TimeoutAt time.Time
}
```

QueueTimeoutError reports work the platform accepted but could not place
on capacity before its deadline. It is the narrower catch inside
*SandboxTerminalStateError for "retry, or fail over to another region":
errors.As matches both *QueueTimeoutError and *SandboxTerminalStateError,
errors.Is matches ErrConflict (409, CONFLICT, source SDK) and also
ErrTimeout.

A create (Create, CreateFromSnapshot, CreateFromBuild's sandbox step,
CreateGPU and CreateMacOS) returns it when the sandbox was never placed
before its CreateTimeout: Operation is "create", State is error, RawState
failed and Reason queue_timed_out. The sandbox stays readable as failed for
a day; a retry with the same idempotency key within one hour of the timeout
returns that same failed sandbox (and this error again), so retry elsewhere
with a new key, or delete it first. A create that was placed but did not
boot in time returns *SandboxTerminalStateError with Reason boot_timed_out
instead.

Start, Resume and Restart return it when no capacity took the wake before
its QueueTimeout: Operation names the call, State is the resting state the
sandbox is back in (stopped, or paused for a resume) with its data intact,
and Reason is the server's explanation (QUEUE_TIMEOUT when it gave none).

#### QueueTimeoutError.Error

```go
func (e *QueueTimeoutError) Error() string
```

Error describes the queue timeout, even when SandboxTerminalStateError is nil.

#### QueueTimeoutError.Is

```go
func (e *QueueTimeoutError) Is(target error) bool
```

Is reports ErrTimeout: a queue timeout is also a timeout. Every other
category and code is matched through the wrapped conflict error.

#### QueueTimeoutError.Unwrap

```go
func (e *QueueTimeoutError) Unwrap() error
```

Unwrap exposes the *SandboxTerminalStateError, or nil when absent.

## SandboxCreateConnectionError

```go
type SandboxCreateConnectionError struct {
	// SDKError is the underlying connection error.
	SDKError *Error
	// IdempotencyKey must be reused with identical options to reconcile.
	IdempotencyKey string
}
```

SandboxCreateConnectionError preserves the key needed to reconcile a create
whose response was lost, including caller cancellation or client closure
during the request. It can also report a failure before the POST was sent,
such as bearer exchange failure or client closure. Retrying with identical
options and this key is safe in either case.

#### SandboxCreateConnectionError.Error

```go
func (e *SandboxCreateConnectionError) Error() string
```

Error describes the uncertain create outcome, even when SDKError is nil.

#### SandboxCreateConnectionError.Unwrap

```go
func (e *SandboxCreateConnectionError) Unwrap() error
```

Unwrap exposes the connection failure, or nil when absent.

## SandboxCreateRequestTimeoutError

```go
type SandboxCreateRequestTimeoutError struct {
	// SDKError is the underlying timeout error.
	SDKError *Error
	// IdempotencyKey must be reused with identical options to reconcile.
	IdempotencyKey string
}
```

SandboxCreateRequestTimeoutError preserves the key needed to reconcile a
create whose response timed out, including a caller context deadline.
Retry with identical options and this key.

#### SandboxCreateRequestTimeoutError.Error

```go
func (e *SandboxCreateRequestTimeoutError) Error() string
```

Error describes the uncertain create outcome, even when SDKError is nil.

#### SandboxCreateRequestTimeoutError.Unwrap

```go
func (e *SandboxCreateRequestTimeoutError) Unwrap() error
```

Unwrap exposes the client timeout, or nil when absent.

## SandboxTerminalStateError

```go
type SandboxTerminalStateError struct {
	// SDKError is the underlying conflict error.
	SDKError *Error
	// SandboxID identifies the sandbox, including after an accepted create failed.
	SandboxID string
	// State is the terminal state observed.
	State SandboxState
	// RawState is the server status verbatim, or empty when unknown.
	RawState string
	// Reason is the server's explanation, when reported.
	Reason string
	// Operation names the call that observed the terminal state: start, stop,
	// pause, resume, restart, delete, wait or create.
	Operation string
}
```

SandboxTerminalStateError reports a terminal state reached before a wait target
or returned by a create response, even when no wait was requested.
State can be one the operation fell back to rather than its target: a Pause
that fails reports started, and a Resume that cannot finish reports stopped.
Either way, the operation did not complete, and the message reads
"pause did not complete: sandbox \<id> is started".

#### SandboxTerminalStateError.Error

```go
func (e *SandboxTerminalStateError) Error() string
```

Error describes the call that observed the terminal state, even when SDKError is nil.

#### SandboxTerminalStateError.Unwrap

```go
func (e *SandboxTerminalStateError) Unwrap() error
```

Unwrap exposes the conflict error, or nil when absent.

## SourceAPI, …

```go
const (
	// SourceAPI identifies the control plane's error catalog.
	SourceAPI = "DAYTONA_API"
	// SourceDaemon identifies the in-sandbox daemon's error catalog.
	SourceDaemon = "DAYTONA_DAEMON"
	// SourceProxy identifies the toolbox proxy's error catalog.
	SourceProxy = "DAYTONA_PROXY"
	// SourceRouter identifies the API router's error catalog.
	SourceRouter = "DAYTONA_ROUTER"
	// SourceSDK identifies locally produced failures.
	SourceSDK = "SDK"
)
```

## CodeBuildLogInterrupted

```go
const CodeBuildLogInterrupted = "BUILD_LOG_INTERRUPTED"
```

CodeBuildLogInterrupted indicates a locally interrupted build-log observation.

## ErrBadRequest, …

```go
var (
	// ErrBadRequest matches invalid input and HTTP 400.
	ErrBadRequest errorCategory = "bad request"
	// ErrAuthentication matches authentication failures (401).
	ErrAuthentication errorCategory = "authentication"
	// ErrForbidden matches permission failures (403).
	ErrForbidden errorCategory = "forbidden"
	// ErrNotFound matches missing resources (404).
	ErrNotFound errorCategory = "not found"
	// ErrTimeout matches server request timeouts and SDK client timeouts (408).
	ErrTimeout errorCategory = "timeout"
	// ErrClientTimeout matches SDK request/idle deadlines, not an HTTP 408 from the server.
	ErrClientTimeout errorCategory = "client timeout"
	// ErrConflict matches state conflicts (409).
	ErrConflict errorCategory = "conflict"
	// ErrGone matches removed resources (410).
	ErrGone errorCategory = "gone"
	// ErrUnprocessableEntity matches semantically invalid requests (422).
	ErrUnprocessableEntity errorCategory = "unprocessable entity"
	// ErrRateLimit matches throttling (429).
	ErrRateLimit errorCategory = "rate limit"
	// ErrInternalServer matches server failures, including unsupported operations (501).
	ErrInternalServer errorCategory = "internal server"
	// ErrServiceUnavailable matches temporary unavailability (503).
	ErrServiceUnavailable errorCategory = "service unavailable"
	// ErrConnection matches network failures without an HTTP response.
	ErrConnection errorCategory = "connection"
	// ErrPreconditionFailed matches revision conflicts (412): a stale If-Match
	// ETag on a conditional write, or a create-only secret write that finds the
	// secret (which also matches ErrSecretAlreadyExists). An empty, non-ASCII
	// or padded ETag is refused locally with ErrBadRequest, and the API answers
	// 400 (ErrBadRequest), not 412, for some other values it cannot parse.
	ErrPreconditionFailed errorCategory = "precondition failed"
	// ErrMethodNotAllowed matches unavailable HTTP methods (405).
	ErrMethodNotAllowed errorCategory = "method not allowed"
	// ErrPayloadTooLarge matches server or SDK body size limits (413).
	ErrPayloadTooLarge errorCategory = "payload too large"
	// ErrUnsupportedMediaType matches unsupported request media types (415).
	ErrUnsupportedMediaType errorCategory = "unsupported media type"
	// ErrPreconditionRequired matches missing conditional request headers (428).
	ErrPreconditionRequired errorCategory = "precondition required"
	// ErrNotSupported matches unimplemented features (501).
	ErrNotSupported errorCategory = "not supported"
)
```

Category sentinels match errors.Is without depending on server message text.

## ErrBuildLogInterrupted

```go
var ErrBuildLogInterrupted = codeSentinel{ /* contains filtered or unexported fields */ }
```

ErrBuildLogInterrupted matches a build-log observation interrupted before completion.

## ErrTransferCancelled

```go
var ErrTransferCancelled = codeSentinel{ /* contains filtered or unexported fields */ }
```

ErrTransferCancelled is an alias of ErrRequestCancelled and matches every
REQUEST_CANCELLED error, not only cancelled file transfers.

## Error codes

Every error code in the generated catalog (`codes_catalog_N.go`), with the constant that holds its value and the sentinel that `errors.Is` matches regardless of the error's source. The status is the HTTP status the code is sent with.

| Code | Constant | Sentinel | Status |
| --- | --- | --- | --- |
| `ADDON_UNAVAILABLE` | `CodeAddonUnavailable` | `ErrAddonUnavailable` | 503 |
| `ATOMIC_UPLOAD_UNSUPPORTED` | `CodeAtomicUploadUnsupported` | `ErrAtomicUploadUnsupported` | 409 |
| `AUTO_RESERVE_LIMIT_REACHED` | `CodeAutoReserveLimitReached` | `ErrAutoReserveLimitReached` | 409 |
| `AUTOMATIC_TOP_UP_NOT_AVAILABLE` | `CodeAutomaticTopUpNotAvailable` | `ErrAutomaticTopUpNotAvailable` | 409 |
| `BAD_GATEWAY` | `CodeBadGateway` | `ErrBadGateway` | 502 |
| `BAD_RANGE` | `CodeBadRange` | `ErrBadRange` | 400 |
| `BAD_REQUEST` | `CodeBadRequest` |  |  |
| `BAD_RESOLUTION` | `CodeBadResolution` | `ErrBadResolution` | 400 |
| `BILLING_ACCOUNT_CONFLICT` | `CodeBillingAccountConflict` | `ErrBillingAccountConflict` | 409 |
| `BILLING_DISABLED` | `CodeBillingDisabled` | `ErrBillingDisabled` | 501 |
| `BILLING_ERROR` | `CodeBillingError` | `ErrBillingError` | 502 |
| `BILLING_FORBIDDEN` | `CodeBillingForbidden` | `ErrBillingForbidden` | 502 |
| `BILLING_NOT_PROVISIONED` | `CodeBillingNotProvisioned` | `ErrBillingNotProvisioned` | 409 |
| `BILLING_UNAVAILABLE` | `CodeBillingUnavailable` | `ErrBillingUnavailable` | 503 |
| `BILLING_UNREACHABLE` | `CodeBillingUnreachable` | `ErrBillingUnreachable` | 502 |
| `BUCKET_CREATE_FAILED` | `CodeBucketCreateFailed` | `ErrBucketCreateFailed` | 502 |
| `BUCKET_DELETE_FAILED` | `CodeBucketDeleteFailed` | `ErrBucketDeleteFailed` | 502 |
| `BUCKET_NOT_EMPTY` | `CodeBucketNotEmpty` | `ErrBucketNotEmpty` | 409 |
| `BUCKET_ROLE_INVALID` | `CodeBucketRoleInvalid` | `ErrBucketRoleInvalid` | 400 |
| `BUCKET_ROLE_UNVERIFIABLE` | `CodeBucketRoleUnverifiable` | `ErrBucketRoleUnverifiable` | 502 |
| `CHARGE_FAILED` | `CodeChargeFailed` | `ErrChargeFailed` | 402 |
| `CHARGE_NOT_FOUND` | `CodeChargeNotFound` | `ErrChargeNotFound` | 404 |
| `CHARGE_NOT_SUCCEEDED` | `CodeChargeNotSucceeded` | `ErrChargeNotSucceeded` | 409 |
| `CLIENT_CLOSED` | `CodeClientClosed` | `ErrClientClosed` |  |
| `CONFLICT` | `CodeConflict` |  |  |
| `COUPON_ALREADY_REDEEMED` | `CodeCouponAlreadyRedeemed` | `ErrCouponAlreadyRedeemed` | 409 |
| `COUPON_EXPIRED` | `CodeCouponExpired` | `ErrCouponExpired` | 409 |
| `COUPON_LIMIT_REACHED` | `CodeCouponLimitReached` | `ErrCouponLimitReached` | 409 |
| `COUPON_NOT_FOUND` | `CodeCouponNotFound` | `ErrCouponNotFound` | 404 |
| `CREATE_BODY_TOO_LARGE` | `CodeCreateBodyTooLarge` | `ErrCreateBodyTooLarge` | 413 |
| `CREATE_TTL_OUT_OF_RANGE` | `CodeCreateTTLOutOfRange` | `ErrCreateTTLOutOfRange` | 400 |
| `CURSOR_EXPIRED` | `CodeCursorExpired` | `ErrCursorExpired` | 409 |
| `DEFAULT_IMAGE_NOT_CONFIGURED` | `CodeDefaultImageNotConfigured` | `ErrDefaultImageNotConfigured` | 400 |
| `DELETE_LOCK_TIMEOUT` | `CodeDeleteLockTimeout` | `ErrDeleteLockTimeout` | 429 |
| `DESKTOP_NOT_READY` | `CodeDesktopNotReady` | `ErrDesktopNotReady` | 409 |
| `DISK_NOT_READY` | `CodeDiskNotReady` | `ErrDiskNotReady` | 409 |
| `ECR_ACCOUNT_MISMATCH` | `CodeECRAccountMismatch` | `ErrECRAccountMismatch` | 400 |
| `ECR_CREDENTIALS_INVALID` | `CodeECRCredentialsInvalid` | `ErrECRCredentialsInvalid` | 400 |
| `ECR_OWNERSHIP_UNVERIFIABLE` | `CodeECROwnershipUnverifiable` | `ErrECROwnershipUnverifiable` | 502 |
| `EMAIL_ACCESS_DENIED` | `CodeEmailAccessDenied` | `ErrEmailAccessDenied` | 403 |
| `ENTITLEMENT_REQUIRED` | `CodeEntitlementRequired` | `ErrEntitlementRequired` | 403 |
| `FEATURE_NOT_ENABLED` | `CodeFeatureNotEnabled` | `ErrFeatureNotEnabled` | 403 |
| `FILE_ACCESS_DENIED` | `CodeFileAccessDenied` | `ErrFileAccessDenied` | 403 |
| `FILE_NOT_FOUND` | `CodeFileNotFound` | `ErrFileNotFound` | 404 |
| `FILE_READ_FAILED` | `CodeFileReadFailed` | `ErrFileReadFailed` | 500 |
| `FORBIDDEN` | `CodeForbidden` |  |  |
| `GATEWAY_TIMEOUT` | `CodeGatewayTimeout` | `ErrGatewayTimeout` | 504 |
| `GIT_AUTH_FAILED` | `CodeGitAuthFailed` | `ErrGitAuthFailed` | 401 |
| `GIT_BRANCH_EXISTS` | `CodeGitBranchExists` | `ErrGitBranchExists` | 409 |
| `GIT_BRANCH_NOT_FOUND` | `CodeGitBranchNotFound` | `ErrGitBranchNotFound` | 404 |
| `GIT_REPO_NOT_FOUND` | `CodeGitRepoNotFound` | `ErrGitRepoNotFound` | 404 |
| `GONE` | `CodeGone` |  |  |
| `GPU_ACCESS_UNDER_REVIEW` | `CodeGPUAccessUnderReview` | `ErrGPUAccessUnderReview` | 403 |
| `IDEMPOTENCY_KEY_REQUIRED` | `CodeIdempotencyKeyRequired` | `ErrIdempotencyKeyRequired` | 400 |
| `IDEMPOTENCY_KEY_REUSED` | `CodeIdempotencyKeyReused` | `ErrIdempotencyKeyReused` | 409 |
| `IDLE_OUT_OF_RANGE` | `CodeIdleOutOfRange` | `ErrIdleOutOfRange` | 400 |
| `IF_MATCH_REQUIRED` | `CodeIfMatchRequired` | `ErrIfMatchRequired` | 428 |
| `IMAGE_BUILD_FAILED` | `CodeImageBuildFailed` | `ErrImageBuildFailed` | 409 |
| `IMAGE_CLASS_MISMATCH` | `CodeImageClassMismatch` | `ErrImageClassMismatch` | 409 |
| `IMAGE_FORMAT_OUTDATED` | `CodeImageFormatOutdated` | `ErrImageFormatOutdated` | 409 |
| `IMAGE_NAME_RESERVED` | `CodeImageNameReserved` | `ErrImageNameReserved` | 400 |
| `IMAGE_NAME_TAKEN` | `CodeImageNameTaken` | `ErrImageNameTaken` | 409 |
| `IMAGE_NOT_FOUND` | `CodeImageNotFound` | `ErrImageNotFound` | 404 |
| `IMAGE_NOT_READY` | `CodeImageNotReady` | `ErrImageNotReady` | 409 |
| `IMAGE_TOO_LARGE` | `CodeImageTooLarge` | `ErrImageTooLarge` | 409 |
| `IMPORTED_KEY_ALWAYS_SYNCED` | `CodeImportedKeyAlwaysSynced` | `ErrImportedKeyAlwaysSynced` | 409 |
| `INSUFFICIENT_BALANCE` | `CodeInsufficientBalance` | `ErrInsufficientBalance` | 402 |
| `INTERNAL_SERVER_ERROR` | `CodeInternalServerError` | `ErrInternalServerError` | 500 |
| `INVALID_CURSOR` | `CodeInvalidCursor` | `ErrInvalidCursor` | 400 |
| `INVALID_FILE_PATH` | `CodeInvalidFilePath` | `ErrInvalidFilePath` | 400 |
| `INVALID_FOR_SOURCE` | `CodeInvalidForSource` | `ErrInvalidForSource` | 400 |
| `INVALID_PARENT_REGION` | `CodeInvalidParentRegion` | `ErrInvalidParentRegion` | 400 |
| `INVALID_PREVIEW_DOMAIN` | `CodeInvalidPreviewDomain` | `ErrInvalidPreviewDomain` | 400 |
| `INVALID_SANDBOX_CIDR` | `CodeInvalidSandboxCIDR` | `ErrInvalidSandboxCIDR` | 400 |
| `INVALID_TOOLBOX_PROXY_URL` | `CodeInvalidToolboxProxyURL` | `ErrInvalidToolboxProxyURL` | 400 |
| `INVOICE_NOT_FINALIZED` | `CodeInvoiceNotFinalized` | `ErrInvoiceNotFinalized` | 409 |
| `INVOICE_NOT_FOUND` | `CodeInvoiceNotFound` | `ErrInvoiceNotFound` | 404 |
| `INVOICE_NOT_PAYABLE` | `CodeInvoiceNotPayable` | `ErrInvoiceNotPayable` | 409 |
| `KERNEL_UNAVAILABLE` | `CodeKernelUnavailable` | `ErrKernelUnavailable` | 503 |
| `KEY_SYNC_NOT_APPLICABLE` | `CodeKeySyncNotApplicable` | `ErrKeySyncNotApplicable` | 409 |
| `LIMIT_EXCEEDED` | `CodeLimitExceeded` | `ErrLimitExceeded` | 429 |
| `MAC_DISK_FULL` | `CodeMacDiskFull` | `ErrMacDiskFull` | 409 |
| `MACOS_OUTBOUND_PROXY_REMOVAL_REQUIRES_STOP` | `CodeMacosOutboundProxyRemovalRequiresStop` | `ErrMacosOutboundProxyRemovalRequiresStop` | 409 |
| `MANAGEMENT_PLANE_ELSEWHERE` | `CodeManagementPlaneElsewhere` | `ErrManagementPlaneElsewhere` | 501 |
| `MEMBERSHIP_EDITS_FROZEN` | `CodeMembershipEditsFrozen` | `ErrMembershipEditsFrozen` | 409 |
| `METHOD_NOT_ALLOWED` | `CodeMethodNotAllowed` |  |  |
| `NAME_CONFLICT` | `CodeNameConflict` | `ErrNameConflict` | 409 |
| `NETWORK_POLICY_DOMAINS_REQUIRE_BLOCK_ALL` | `CodeNetworkPolicyDomainsRequireBlockAll` | `ErrNetworkPolicyDomainsRequireBlockAll` | 400 |
| `NETWORK_POLICY_TRANSITION_IN_PROGRESS` | `CodeNetworkPolicyTransitionInProgress` | `ErrNetworkPolicyTransitionInProgress` | 409 |
| `NO_ACTIVE_RESERVATION` | `CodeNoActiveReservation` | `ErrNoActiveReservation` | 409 |
| `NO_FREE_SLOT` | `CodeNoFreeSlot` | `ErrNoFreeSlot` | 409 |
| `NO_MAC_AVAILABLE` | `CodeNoMacAvailable` | `ErrNoMacAvailable` | 409 |
| `NOT_FOUND` | `CodeNotFound` |  |  |
| `NOT_IMPLEMENTED` | `CodeNotImplemented` | `ErrNotImplemented` | 501 |
| `NOT_SUPPORTED_FOR_CLASS` | `CodeNotSupportedForClass` | `ErrNotSupportedForClass` | 409 |
| `ORG_SUSPENDED` | `CodeOrgSuspended` | `ErrOrgSuspended` | 402 |
| `ORIGIN_IMPORT_ONLY` | `CodeOriginImportOnly` | `ErrOriginImportOnly` | 400 |
| `OVERLOADED` | `CodeOverloaded` | `ErrOverloaded` | 429 |
| `PAYLOAD_TOO_LARGE` | `CodePayloadTooLarge` |  |  |
| `PAYMENT_METHOD_REQUIRED` | `CodePaymentMethodRequired` | `ErrPaymentMethodRequired` | 409 |
| `PAYMENT_REQUIRED` | `CodePaymentRequired` | `ErrPaymentRequired` | 402 |
| `PLACEMENT_UNAVAILABLE` | `CodePlacementUnavailable` | `ErrPlacementUnavailable` | 503 |
| `PLAN_CHANGE_PENDING` | `CodePlanChangePending` | `ErrPlanChangePending` | 409 |
| `PLAN_MANAGED_BY_OPERATOR` | `CodePlanManagedByOperator` | `ErrPlanManagedByOperator` | 409 |
| `PLAN_REQUIRES_SALES` | `CodePlanRequiresSales` | `ErrPlanRequiresSales` | 400 |
| `PLAN_UNCHANGED` | `CodePlanUnchanged` | `ErrPlanUnchanged` | 409 |
| `PROCESS_EXECUTION_TIMEOUT` | `CodeProcessExecutionTimeout` | `ErrProcessExecutionTimeout` | 408 |
| `PROCESS_KILL_INCOMPLETE` | `CodeProcessKillIncomplete` | `ErrProcessKillIncomplete` | 408 |
| `PROCESS_NOT_FOUND` | `CodeProcessNotFound` | `ErrProcessNotFound` | 404 |
| `PROCESS_START_FAILED` | `CodeProcessStartFailed` | `ErrProcessStartFailed` | 400 |
| `PROCESS_TERMINAL` | `CodeProcessTerminal` | `ErrProcessTerminal` | 409 |
| `PROJECT_BUDGET_EXCEEDED` | `CodeProjectBudgetExceeded` | `ErrProjectBudgetExceeded` | 402 |
| `PROTECTED_PROCESS` | `CodeProtectedProcess` | `ErrProtectedProcess` | 403 |
| `RATE_LIMITED` | `CodeRateLimited` | `ErrRateLimited` | 429 |
| `READ_ONLY_UNSUPPORTED` | `CodeReadOnlyUnsupported` | `ErrReadOnlyUnsupported` | 400 |
| `REGION_LIMIT_REACHED` | `CodeRegionLimitReached` | `ErrRegionLimitReached` | 409 |
| `REGION_MISMATCH` | `CodeRegionMismatch` | `ErrRegionMismatch` | 400 |
| `REGION_NOT_EMPTY` | `CodeRegionNotEmpty` | `ErrRegionNotEmpty` | 409 |
| `REGION_NOT_FOUND` | `CodeRegionNotFound` | `ErrRegionNotFound` | 404 |
| `REGION_REQUIRED` | `CodeRegionRequired` | `ErrRegionRequired` | 400 |
| `REGION_SUBNETS_EXHAUSTED` | `CodeRegionSubnetsExhausted` | `ErrRegionSubnetsExhausted` | 409 |
| `REGION_UNAVAILABLE` | `CodeRegionUnavailable` | `ErrRegionUnavailable` | 409 |
| `REQUEST_CANCELLED` | `CodeRequestCancelled` | `ErrRequestCancelled` | 499 |
| `REQUEST_TIMEOUT` | `CodeRequestTimeout` | `ErrRequestTimeout` | 408 |
| `RESERVATION_NOT_FOUND` | `CodeReservationNotFound` | `ErrReservationNotFound` | 404 |
| `RESERVATION_UNAVAILABLE` | `CodeReservationUnavailable` | `ErrReservationUnavailable` | 409 |
| `ROLE_IN_USE` | `CodeRoleInUse` | `ErrRoleInUse` | 409 |
| `RUNNER_HAS_SANDBOXES` | `CodeRunnerHasSandboxes` | `ErrRunnerHasSandboxes` | 409 |
| `SANDBOX_ABUSE_HOLD` | `CodeSandboxAbuseHold` | `ErrSandboxAbuseHold` | 403 |
| `SANDBOX_NOT_RUNNING` | `CodeSandboxNotRunning` | `ErrSandboxNotRunning` | 409 |
| `SANDBOX_START_FAILED` | `CodeSandboxStartFailed` | `ErrSandboxStartFailed` | 409 |
| `SANDBOX_TRANSITION_IN_PROGRESS` | `CodeSandboxTransitionInProgress` | `ErrSandboxTransitionInProgress` | 409 |
| `SANDBOX_WAKING` | `CodeSandboxWaking` | `ErrSandboxWaking` | 503 |
| `SEARCH_NOT_CONFIGURED` | `CodeSearchNotConfigured` | `ErrSearchNotConfigured` | 501 |
| `SEARCH_UNAVAILABLE` | `CodeSearchUnavailable` | `ErrSearchUnavailable` | 503 |
| `SECRET_ALREADY_EXISTS` | `CodeSecretAlreadyExists` | `ErrSecretAlreadyExists` | 412 |
| `SECRETS_TRANSITION_IN_PROGRESS` | `CodeSecretsTransitionInProgress` | `ErrSecretsTransitionInProgress` | 409 |
| `SERVICE_UNAVAILABLE` | `CodeServiceUnavailable` |  |  |
| `SESSION_ENDED` | `CodeSessionEnded` | `ErrSessionEnded` | 410 |
| `SESSION_NOT_FOUND` | `CodeSessionNotFound` | `ErrSessionNotFound` | 404 |
| `SIGNUP_NOT_INVITED` | `CodeSignupNotInvited` | `ErrSignupNotInvited` | 403 |
| `SNAPSHOT_CLASS_MISMATCH` | `CodeSnapshotClassMismatch` | `ErrSnapshotClassMismatch` | 409 |
| `SNAPSHOT_IN_PROGRESS` | `CodeSnapshotInProgress` | `ErrSnapshotInProgress` | 409 |
| `SNAPSHOT_NOT_FOUND` | `CodeSnapshotNotFound` | `ErrSnapshotNotFound` | 404 |
| `SNAPSHOT_NOT_READY` | `CodeSnapshotNotReady` | `ErrSnapshotNotReady` | 409 |
| `SNAPSHOT_TOO_LARGE` | `CodeSnapshotTooLarge` | `ErrSnapshotTooLarge` | 409 |
| `SOURCE_AMBIGUOUS` | `CodeSourceAmbiguous` | `ErrSourceAmbiguous` | 409 |
| `STALE_NETWORK_POLICY_REVISION` | `CodeStaleNetworkPolicyRevision` | `ErrStaleNetworkPolicyRevision` | 412 |
| `STALE_PROCESS_EXIT_ACTION` | `CodeStaleProcessExitAction` | `ErrStaleProcessExitAction` | 412 |
| `STALE_SECRETS_REVISION` | `CodeStaleSecretsRevision` | `ErrStaleSecretsRevision` | 412 |
| `STDIN_CLOSED` | `CodeStdinClosed` | `ErrStdinClosed` | 409 |
| `STDIN_UNAVAILABLE` | `CodeStdinUnavailable` | `ErrStdinUnavailable` | 409 |
| `TOO_MANY_REQUESTS` | `CodeTooManyRequests` | `ErrTooManyRequests` | 429 |
| `UNAUTHORIZED` | `CodeUnauthorized` | `ErrUnauthorized` | 401 |
| `UNKNOWN_PLAN` | `CodeUnknownPlan` | `ErrUnknownPlan` | 400 |
| `UNKNOWN_REGION` | `CodeUnknownRegion` | `ErrUnknownRegion` | 400 |
| `UNPROCESSABLE_ENTITY` | `CodeUnprocessableEntity` |  |  |
| `UNSUPPORTED_MEDIA_TYPE` | `CodeUnsupportedMediaType` |  |  |
| `UNSUPPORTED_OPERATION` | `CodeUnsupportedOperation` | `ErrUnsupportedOperation` | 400 |
| `UNSUPPORTED_VOLUME_TYPE` | `CodeUnsupportedVolumeType` | `ErrUnsupportedVolumeType` | 400 |
| `USAGE_UNAVAILABLE` | `CodeUsageUnavailable` | `ErrUsageUnavailable` | 503 |
| `USER_SUSPENDED` | `CodeUserSuspended` | `ErrUserSuspended` | 403 |
| `V0_BACKUP_REGISTRY_UNCONFIGURED` | `CodeV0BackupRegistryUnconfigured` | `ErrV0BackupRegistryUnconfigured` | 503 |
| `V0_BRIDGE_UNAVAILABLE` | `CodeV0BridgeUnavailable` | `ErrV0BridgeUnavailable` | 503 |
| `V0_MIGRATION_DEFAULT_PROJECT_ONLY` | `CodeV0MigrationDefaultProjectOnly` | `ErrV0MigrationDefaultProjectOnly` | 403 |
| `V0_SANDBOX_NOT_FOUND` | `CodeV0SandboxNotFound` | `ErrV0SandboxNotFound` | 404 |
| `V0_SANDBOX_NOT_IMPORTABLE` | `CodeV0SandboxNotImportable` | `ErrV0SandboxNotImportable` | 409 |
| `VOLUME_NOT_FOUND` | `CodeVolumeNotFound` | `ErrVolumeNotFound` | 404 |
| `WEBHOOKS_NOT_CONFIGURED` | `CodeWebhooksNotConfigured` | `ErrWebhooksNotConfigured` | 501 |
| `WEBHOOKS_NOT_INITIALIZED` | `CodeWebhooksNotInitialized` | `ErrWebhooksNotInitialized` | 409 |
| `WEBHOOKS_PROVIDER_UNAVAILABLE` | `CodeWebhooksProviderUnavailable` | `ErrWebhooksProviderUnavailable` | 502 |
| `WORKLOAD_PLANE_ELSEWHERE` | `CodeWorkloadPlaneElsewhere` | `ErrWorkloadPlaneElsewhere` | 501 |
