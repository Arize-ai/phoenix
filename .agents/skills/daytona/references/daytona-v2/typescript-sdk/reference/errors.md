# Errors (TypeScript SDK reference)

## Contents

- [DaytonaError](#daytonaerror)
- [FeatureNotEnabledError](#featurenotenablederror)
- [ImageTooLargeError](#imagetoolargeerror)
- [BadRequestError](#badrequesterror)
- [BillingDisabledError](#billingdisablederror)
- [BillingUnreachableError](#billingunreachableerror)
- [BillingUnavailableError](#billingunavailableerror)
- [BillingNotProvisionedError](#billingnotprovisionederror)
- [BillingAccountConflictError](#billingaccountconflicterror)
- [ChargeNotFoundError](#chargenotfounderror)
- [ChargeNotSucceededError](#chargenotsucceedederror)
- [CouponAlreadyRedeemedError](#couponalreadyredeemederror)
- [CouponExpiredError](#couponexpirederror)
- [CouponLimitReachedError](#couponlimitreachederror)
- [CouponNotFoundError](#couponnotfounderror)
- [InvoiceNotFinalizedError](#invoicenotfinalizederror)
- [InvoiceNotFoundError](#invoicenotfounderror)
- [InvoiceNotPayableError](#invoicenotpayableerror)
- [AutomaticTopUpNotAvailableError](#automatictopupnotavailableerror)
- [PaymentMethodRequiredError](#paymentmethodrequirederror)
- [PlanChangePendingError](#planchangependingerror)
- [PlanManagedByOperatorError](#planmanagedbyoperatorerror)
- [PlanRequiresSalesError](#planrequiressaleserror)
- [PlanUnchangedError](#planunchangederror)
- [UnknownPlanError](#unknownplanerror)
- [BucketCreateFailedError](#bucketcreatefailederror)
- [BucketDeleteFailedError](#bucketdeletefailederror)
- [BucketNotEmptyError](#bucketnotemptyerror)
- [OriginImportOnlyError](#originimportonlyerror)
- [ReadOnlyUnsupportedError](#readonlyunsupportederror)
- [UnsupportedVolumeTypeError](#unsupportedvolumetypeerror)
- [AuthenticationError](#authenticationerror)
- [ForbiddenError](#forbiddenerror)
- [NotFoundError](#notfounderror)
- [RequestTimeoutError](#requesttimeouterror)
- [SandboxCreateConnectionError](#sandboxcreateconnectionerror)
- [SandboxCreateRequestTimeoutError](#sandboxcreaterequesttimeouterror)
- [SandboxTerminalStateError](#sandboxterminalstateerror)
- [QueueTimeoutError](#queuetimeouterror)
- [DockerNotReadyError](#dockernotreadyerror)
- [DockerWaitTimeoutError](#dockerwaittimeouterror)
- [ConflictError](#conflicterror)
- [PreconditionFailedError](#preconditionfailederror)
- [GoneError](#goneerror)
- [PayloadTooLargeError](#payloadtoolargeerror)
- [UnsupportedMediaTypeError](#unsupportedmediatypeerror)
- [UnprocessableEntityError](#unprocessableentityerror)
- [MethodNotAllowedError](#methodnotallowederror)
- [ServiceUnavailableError](#serviceunavailableerror)
- [InternalServerError](#internalservererror)
- [RateLimitError](#ratelimiterror)
- [LimitExceededError](#limitexceedederror)
- [PreconditionRequiredError](#preconditionrequirederror)
- [ConnectionError](#connectionerror)
- [ClientClosedError](#clientclosederror)
- [ClientTimeoutError](#clienttimeouterror)
- [NotSupportedError](#notsupportederror)
- [ProcessNotFoundError](#processnotfounderror)
- [ProcessStartFailedError](#processstartfailederror)
- [ProcessTerminalError](#processterminalerror)
- [ProcessExecutionTimeoutError](#processexecutiontimeouterror)
- [ProcessKillIncompleteError](#processkillincompleteerror)
- [NameConflictError](#nameconflicterror)
- [NotSupportedForClassError](#notsupportedforclasserror)
- [OrgSuspendedError](#orgsuspendederror)
- [ProjectBudgetExceededError](#projectbudgetexceedederror)
- [OverloadedError](#overloadederror)
- [InvalidCursorError](#invalidcursorerror)
- [CursorExpiredError](#cursorexpirederror)
- [StdinClosedError](#stdinclosederror)
- [StdinUnavailableError](#stdinunavailableerror)
- [ProtectedProcessError](#protectedprocesserror)
- [UnsupportedOperationError](#unsupportedoperationerror)
- [SessionNotFoundError](#sessionnotfounderror)
- [SessionEndedError](#sessionendederror)
- [SearchNotConfiguredError](#searchnotconfigurederror)
- [SearchUnavailableError](#searchunavailableerror)
- [SecretAlreadyExistsError](#secretalreadyexistserror)
- [SnapshotTooLargeError](#snapshottoolargeerror)
- [SandboxNotRunningError](#sandboxnotrunningerror)
- [SandboxWakingError](#sandboxwakingerror)
- [SandboxStartFailedError](#sandboxstartfailederror)
- [KernelUnavailableError](#kernelunavailableerror)
- [AddonUnavailableError](#addonunavailableerror)
- [FileNotFoundError](#filenotfounderror)
- [InvalidFilePathError](#invalidfilepatherror)
- [FileAccessDeniedError](#fileaccessdeniederror)
- [FileReadFailedError](#filereadfailederror)
- [AtomicUploadUnsupportedError](#atomicuploadunsupportederror)
- [GitAuthFailedError](#gitauthfailederror)
- [GitRepoNotFoundError](#gitreponotfounderror)
- [GitBranchNotFoundError](#gitbranchnotfounderror)
- [GitBranchExistsError](#gitbranchexistserror)
- [DesktopNotReadyError](#desktopnotreadyerror)
- [ImageNotFoundError](#imagenotfounderror)
- [ImageNotReadyError](#imagenotreadyerror)
- [ImageFormatOutdatedError](#imageformatoutdatederror)
- [ImageBuildFailedError](#imagebuildfailederror)
- [ImageBuildTimeoutError](#imagebuildtimeouterror)
- [ImageClassMismatchError](#imageclassmismatcherror)
- [ImageNameTakenError](#imagenametakenerror)
- [ImageNameReservedError](#imagenamereservederror)
- [IdleOutOfRangeError](#idleoutofrangeerror)
- [CreateTtlOutOfRangeError](#createttloutofrangeerror)
- [SnapshotNotFoundError](#snapshotnotfounderror)
- [SnapshotNotReadyError](#snapshotnotreadyerror)
- [SnapshotClassMismatchError](#snapshotclassmismatcherror)
- [TransferCancelledError](#transfercancellederror)
- [BuildLogInterruptedError](#buildloginterruptederror)
- [ErrorOptions](#erroroptions)
- [ImageBuildFailedErrorOptions](#imagebuildfailederroroptions)
- [ImageBuildTimeoutErrorOptions](#imagebuildtimeouterroroptions)
- [QueueTimeoutErrorOptions](#queuetimeouterroroptions)
- [SandboxTerminalStateErrorOptions](#sandboxterminalstateerroroptions)

## DaytonaError

Base class of every v2 error.

`code` and `source` are open vocabularies: the server may send a code or
source this SDK release does not know yet. An unknown code keeps its exact
value on `code` and the error falls back to the class for its HTTP status
(`NotFoundError` for a 404, ...). `codes` (from `@daytona/sdk/v2`) lists the
codes this release knows.

**Properties**:

- `statusCode?` _number_
- `code?` _ErrorCode \| (string & \{\})_
- `source?` _string_
- `traceId?` _string_
- `retryAfterSeconds?` _number_
- `feature?` _string_
- `entitlement?` _string_
- `replacement?` _string_
- `firstAvailableCursor?` _string_
- `stated?` _string_
- `actual?` _string_
- `region?` _string_
- `limit?` _string_
- `current?` _number_
- `max?` _number_
- `maxBytes?` _number_
- `bytes?` _number_
- `requestId?` _string_
- `retryAfterMs?` _number_
- `cause?` _unknown_
- `pageCursor?` _string_ - Set on an error that ends an `iter()` walk: the cursor of the page whose
  read failed (`undefined` for the walk's first page without a cursor, and
  on every other error). Pass it as `cursor` to the same `iter()` to resume
  with that page.

### Constructors

#### Constructor

```ts
new DaytonaError(message: string, options?: ErrorOptions): DaytonaError;
```

**Parameters**:

- `message` _string_
- `options?` _ErrorOptions_

**Returns**:

- `DaytonaError`

### Methods

#### \[Symbol.hasInstance\]()

```ts
[Symbol.hasInstance](value: unknown): boolean;
```

Native prototype check, or a match against the same class of another
loaded copy of this module (ESM and CJS builds of `@daytona/sdk/v2` in one
process): see `registerV2ErrorClass`. User subclasses have no key and
keep the native check only.

**Parameters**:

- `value` _unknown_

**Returns**:

- `boolean`

***

## FeatureNotEnabledError

***

## ImageTooLargeError

`IMAGE_TOO_LARGE` (409): `maxBytes` is the limit and `bytes` the image's size.
Each is `undefined` when the refusal omits it or carries a malformed value.

***

## BadRequestError

***

## BillingDisabledError

***

## BillingUnreachableError

***

## BillingUnavailableError

***

## BillingNotProvisionedError

***

## BillingAccountConflictError

***

## ChargeNotFoundError

***

## ChargeNotSucceededError

***

## CouponAlreadyRedeemedError

***

## CouponExpiredError

***

## CouponLimitReachedError

***

## CouponNotFoundError

***

## InvoiceNotFinalizedError

***

## InvoiceNotFoundError

***

## InvoiceNotPayableError

***

## AutomaticTopUpNotAvailableError

***

## PaymentMethodRequiredError

***

## PlanChangePendingError

***

## PlanManagedByOperatorError

***

## PlanRequiresSalesError

***

## PlanUnchangedError

***

## UnknownPlanError

***

## BucketCreateFailedError

***

## BucketDeleteFailedError

***

## BucketNotEmptyError

***

## OriginImportOnlyError

***

## ReadOnlyUnsupportedError

***

## UnsupportedVolumeTypeError

***

## AuthenticationError

***

## ForbiddenError

***

## NotFoundError

***

## RequestTimeoutError

***

## SandboxCreateConnectionError

The connection failed while the `create()` request was in flight. Same
outcome as `SandboxCreateRequestTimeoutError`: the sandbox may or may
not exist; retry `create()` with the same `idempotencyKey` and create options,
in the same project and API endpoint.

**Properties**:

- `idempotencyKey` _string_

### Constructors

#### Constructor

```ts
new SandboxCreateConnectionError(
   idempotencyKey: string,
   detail: string,
   options?: { readonly cause?: unknown }): SandboxCreateConnectionError;
```

`options.cause`: the error the request failed with.

**Parameters**:

- `idempotencyKey` _string_
- `detail` _string_
- `options?` _\{ readonly cause?: unknown \}_

**Returns**:

- `SandboxCreateConnectionError`

***

## SandboxCreateRequestTimeoutError

The `create()` request itself timed out before the server answered. The
server may still have created the sandbox. `idempotencyKey` is the key the
request was sent with. Retry with that key and identical create options, in
the same project and API endpoint, to recover the sandbox (or create
it if the first request never landed). Always reuse the original create options.

**Properties**:

- `idempotencyKey` _string_

### Constructors

#### Constructor

```ts
new SandboxCreateRequestTimeoutError(
   idempotencyKey: string,
   options?: { readonly cause?: unknown }): SandboxCreateRequestTimeoutError;
```

`options.cause`: the error the request failed with.

**Parameters**:

- `idempotencyKey` _string_
- `options?` _\{ readonly cause?: unknown \}_

**Returns**:

- `SandboxCreateRequestTimeoutError`

***

## SandboxTerminalStateError

A create or lifecycle wait (`wait()`, `start()`, `stop()`, ...) saw the sandbox reach a terminal state first.
`state` is the observed public sandbox state (e.g. `'destroyed'`). It can be
a state the operation fell back to rather than its target: a `pause()` that
fails reports `started`, and a `resume()` that cannot finish reports
`stopped`. Either way, the operation did not complete.

**Properties**:

- `sandboxId` _string_ - The sandbox id, usable to retrieve or delete the sandbox after a failed create.
- `state` _SandboxState_
- `rawState?` _string_ - The wire status verbatim, or `undefined` when unknown (for example after disappearance).
- `reason?` _string_ - The server's explanation of `state`, when it gave one (for example why a
  deletion did not finish); the message ends with it.
- `operation?` _string_ - The call that observed the terminal state: `'create'`, `'start'`, `'stop'`, `'pause'`, `'resume'`,
  `'restart'`, `'delete'` or `'wait'`, and the message reads
  `pause did not complete: sandbox <id> is started`. `undefined` on an
  error built without one, whose message reads
  `sandbox <id> reached terminal state <state>`.

### Constructors

#### Constructor

```ts
new SandboxTerminalStateError(
   sandboxId: string,
   state: SandboxState,
   options?: SandboxTerminalStateErrorOptions): SandboxTerminalStateError;
```

**Parameters**:

- `sandboxId` _string_
- `state` _SandboxState_
- `options?` _SandboxTerminalStateErrorOptions_

**Returns**:

- `SandboxTerminalStateError`

***

## QueueTimeoutError

The sandbox waited for capacity until its queue deadline and was not
placed. A `SandboxTerminalStateError` (409, `CONFLICT`, source `SDK`),
so a `catch` of that class keeps catching it; `instanceof DaytonaTimeoutError`
(the root client's timeout class) is also true. Catch it to retry later or
in another region.

- A create (`operation: 'create'`) that was never placed before its
  `createTimeoutSeconds`: the sandbox stays readable as `error` (wire
  `failed`, `reason: 'queue_timed_out'`) until it is deleted or expires.
  Retrying with the same idempotency key within an hour returns the same
  timed-out sandbox and throws again: retry with a new key, or delete it
  first.
- A start, resume or restart (`operation` names it) that no runner took
  before its `queueTimeoutSeconds`: the sandbox is back at rest (`stopped`,
  or `paused` after a resume) with its data intact, and a new call starts it
  again.

`timeoutAt` is the deadline that passed, when the SDK knows it.

**Properties**:

- `timeoutAt?` _string_

### Constructors

#### Constructor

```ts
new QueueTimeoutError(
   sandboxId: string,
   state: SandboxState,
   options?: QueueTimeoutErrorOptions): QueueTimeoutError;
```

**Parameters**:

- `sandboxId` _string_
- `state` _SandboxState_
- `options?` _QueueTimeoutErrorOptions_

**Returns**:

- `QueueTimeoutError`

***

## DockerNotReadyError

`sandbox.docker.waitUntilReady()` saw Docker Engine settle in a state that
will not become `ready` in this boot (`failed`, `not_present`, `disabled`,
`unmanaged`, `unsupported`). `status` is the observed Docker status; its
`reason` says why, and `processId` (when set) names the process whose logs
hold Docker's output. The sandbox itself stays usable.

**Properties**:

- `status` _DockerStatus_

### Constructors

#### Constructor

```ts
new DockerNotReadyError(status: DockerStatus): DockerNotReadyError;
```

**Parameters**:

- `status` _DockerStatus_

**Returns**:

- `DockerNotReadyError`

***

## DockerWaitTimeoutError

`sandbox.docker.waitUntilReady()` ran out of caller budget before Docker
Engine became `ready`. `status` is the last observed Docker status
(`starting`, or `deferred` while the boot has not started Docker yet), or
undefined when no status answer arrived before the deadline (for example a
stalled first request).

**Properties**:

- `status?` _DockerStatus_

### Constructors

#### Constructor

```ts
new DockerWaitTimeoutError(
   status?: DockerStatus,
   options?: { readonly cause?: unknown }): DockerWaitTimeoutError;
```

`options.cause`: the read that ran out of time, when one did.

**Parameters**:

- `status?` _DockerStatus_
- `options?` _\{ readonly cause?: unknown \}_

**Returns**:

- `DockerWaitTimeoutError`

***

## ConflictError

***

## PreconditionFailedError

HTTP 412: the `ifMatch` revision no longer matches. Thrown by the
conditional writes (network policy, sandbox secrets) when the ETag passed as
`ifMatch` is stale: read the resource again and retry with its new `etag`.
Pass the ETag exactly as returned (an opaque, quoted string). The SDK
refuses an empty one, or one that is not printable ASCII or has leading or
trailing spaces, with `BadRequestError` (400) before sending; any other
value is sent as given, and the API answers 400, not 412, for some values it
cannot parse. A create-only
`secrets.set(name, value, { allowedDomains, ifNotExists: true })` that
finds the secret throws the subclass `SecretAlreadyExistsError`.

***

## GoneError

***

## PayloadTooLargeError

***

## UnsupportedMediaTypeError

***

## UnprocessableEntityError

***

## MethodNotAllowedError

***

## ServiceUnavailableError

***

## InternalServerError

***

## RateLimitError

HTTP 429. `RATE_LIMITED` and `TOO_MANY_REQUESTS` throw this class itself
(read `code` to tell them apart); `LIMIT_EXCEEDED`, `OVERLOADED` and
`DELETE_LOCK_TIMEOUT` throw its subclasses.

***

## LimitExceededError

`LIMIT_EXCEEDED` (429): an organization limit is exhausted.
Subclasses `RateLimitError`, so `catch`/`instanceof RateLimitError` keeps
matching; `limit` is the limit's stable machine name (e.g. `max_concurrent_sandboxes`)
and `current`/`max` are the counts the refusal was computed from.
Fields are `undefined` when a body omits or malforms them.

On a create, today `limit` names the running quota. Once queueing of
above-quota work is enabled, a create beyond the running quota waits in
the queue instead, and the refusal comes only when the queued backlog is
full too (`limit === 'max_queued_vms'`): do not build on it firing at the
running quota. It is never retried by the SDK.

### Constructors

#### Constructor

```ts
new LimitExceededError(message: string, options?: ErrorOptions): LimitExceededError;
```

`code` defaults to `LIMIT_EXCEEDED`.

**Parameters**:

- `message` _string_
- `options?` _ErrorOptions_

**Returns**:

- `LimitExceededError`

***

## PreconditionRequiredError

***

## ConnectionError

The API or the sandbox could not be reached (no HTTP response). `source`
defaults to `SDK`; there is no status or code.

### Constructors

#### Constructor

```ts
new ConnectionError(message: string, options?: ErrorOptions): ConnectionError;
```

**Parameters**:

- `message` _string_
- `options?` _ErrorOptions_

**Returns**:

- `ConnectionError`

***

## ClientClosedError

A new request on a closed client; no HTTP status applies.

### Constructors

#### Constructor

```ts
new ClientClosedError(
   message = 'Daytona client is closed',
   options?: ErrorOptions): ClientClosedError;
```

**Parameters**:

- `message` _string = 'Daytona client is closed'_
- `options?` _ErrorOptions_

**Returns**:

- `ClientClosedError`

***

## ClientTimeoutError

The client gave up waiting for a response: its request timeout or a call's
own deadline expired. Not the server's HTTP 408 (`RequestTimeoutError`).
Defaults: message `'operation timed out'`, `statusCode` 408, `code`
`REQUEST_TIMEOUT`, `source` `SDK` (the same in the Python SDK).

### Constructors

#### Constructor

```ts
new ClientTimeoutError(
   message = 'operation timed out',
   options?: ErrorOptions): ClientTimeoutError;
```

**Parameters**:

- `message` _string = 'operation timed out'_
- `options?` _ErrorOptions_

**Returns**:

- `ClientTimeoutError`

***

## NotSupportedError

***

## ProcessNotFoundError

***

## ProcessStartFailedError

***

## ProcessTerminalError

***

## ProcessExecutionTimeoutError

***

## ProcessKillIncompleteError

***

## NameConflictError

***

## NotSupportedForClassError

***

## OrgSuspendedError

***

## ProjectBudgetExceededError

PROJECT_BUDGET_EXCEEDED (402): the project reached its monthly budget. New
sandboxes cannot start in it until the budget is raised or removed, or the
next calendar month (UTC) begins.

***

## OverloadedError

***

## InvalidCursorError

***

## CursorExpiredError

***

## StdinClosedError

***

## StdinUnavailableError

***

## ProtectedProcessError

***

## UnsupportedOperationError

***

## SessionNotFoundError

***

## SessionEndedError

***

## SearchNotConfiguredError

***

## SearchUnavailableError

***

## SecretAlreadyExistsError

***

## SnapshotTooLargeError

`SNAPSHOT_TOO_LARGE` (409): `maxBytes` is the limit and `bytes` the snapshot's
size. Each is `undefined` when the refusal omits it or carries a malformed value.

***

## SandboxNotRunningError

`SANDBOX_NOT_RUNNING` (409, source `DAYTONA_PROXY`): a toolbox call (process,
files, git, …) or a preview URL request reached a sandbox that is not
running, such as a stopped one. Start the sandbox and retry. Not a
`NotFoundError`: the sandbox exists.

***

## SandboxWakingError

Waking is still in progress (503). Ordinary toolbox calls are not retried automatically.

***

## SandboxStartFailedError

The requested sandbox start failed (409).

***

## KernelUnavailableError

***

## AddonUnavailableError

***

## FileNotFoundError

***

## InvalidFilePathError

***

## FileAccessDeniedError

***

## FileReadFailedError

***

## AtomicUploadUnsupportedError

***

## GitAuthFailedError

***

## GitRepoNotFoundError

***

## GitBranchNotFoundError

***

## GitBranchExistsError

***

## DesktopNotReadyError

***

## ImageNotFoundError

***

## ImageNotReadyError

***

## ImageFormatOutdatedError

`IMAGE_FORMAT_OUTDATED` (409): the image is stored in an older format than
the current one (`Image.formatOutdated`) and requires conversion.
Convert it with `POST /images/{id}/convert`, or create a Linux sandbox from
it, which converts it first.

***

## ImageBuildFailedError

`IMAGE_BUILD_FAILED` (409), or the SDK's own refusal when
`createFromBuild()`'s image build ends `failed`. `imageId` names the failed
image (so its build log can be fetched) when the SDK knows it; `buildError`
is the build's recorded error, when the image has one. It is separate from
`message`, which is always set.

**Properties**:

- `imageId?` _string_
- `buildError?` _string_

### Constructors

#### Constructor

```ts
new ImageBuildFailedError(
   message: string,
   options?: ImageBuildFailedErrorOptions): ImageBuildFailedError;
```

**Parameters**:

- `message` _string_
- `options?` _ImageBuildFailedErrorOptions_

**Returns**:

- `ImageBuildFailedError`

***

## ImageBuildTimeoutError

A build the server accepted did not finish within the caller's build budget
(`createFromBuild()`'s `buildTimeoutSeconds`): 408, `REQUEST_TIMEOUT`, source
`SDK`. The build keeps running on the server; `imageId` names the image, so
it can be followed (`images.followBuildLogs`), waited on
(`images.get(id, { wait: 'ready' })`) or deleted.

With `reason: 'queue_timed_out'` the server itself gave up: no builder took
the build before its `createTimeoutSeconds`, and the image is `failed`.
Retry later, or in another region.

**Properties**:

- `imageId?` _string_
- `reason?` _string_ - Why the build timed out on the server (`'queue_timed_out'`); undefined for the caller's own budget running out.

### Constructors

#### Constructor

```ts
new ImageBuildTimeoutError(
   message: string,
   options?: ImageBuildTimeoutErrorOptions): ImageBuildTimeoutError;
```

**Parameters**:

- `message` _string_
- `options?` _ImageBuildTimeoutErrorOptions_

**Returns**:

- `ImageBuildTimeoutError`

***

## ImageClassMismatchError

***

## ImageNameTakenError

***

## ImageNameReservedError

***

## IdleOutOfRangeError

`IDLE_OUT_OF_RANGE` (400): `max` is the server's ceiling.

***

## CreateTtlOutOfRangeError

`CREATE_TTL_OUT_OF_RANGE` (400): `max` is the server's ceiling.

***

## SnapshotNotFoundError

***

## SnapshotNotReadyError

***

## SnapshotClassMismatchError

***

## TransferCancelledError

A local file transfer was cancelled before completion. Defaults: message
`'file transfer cancelled'`, `statusCode` 499, `code` `REQUEST_CANCELLED`,
`source` `SDK`.

### Constructors

#### Constructor

```ts
new TransferCancelledError(
   message = 'file transfer cancelled',
   options?: ErrorOptions): TransferCancelledError;
```

**Parameters**:

- `message` _string = 'file transfer cancelled'_
- `options?` _ErrorOptions_

**Returns**:

- `TransferCancelledError`

***

## BuildLogInterruptedError

Observation failed; `cursor` is the last successfully delivered checkpoint.
`code` defaults to `BUILD_LOG_INTERRUPTED` and `source` to `SDK`.

**Properties**:

- `cursor?` _string_

### Constructors

#### Constructor

```ts
new BuildLogInterruptedError(
   message: string,
   options?: BuildLogInterruptedErrorOptions): BuildLogInterruptedError;
```

**Parameters**:

- `message` _string_
- `options?` _BuildLogInterruptedErrorOptions_

**Returns**:

- `BuildLogInterruptedError`

***

## ErrorOptions

What every error constructor accepts besides its message. Every field is
optional; an error built by the caller carries only what it is given.
`code` and `source` are open vocabularies (see `DaytonaError`).

**Properties**:

- `statusCode?` _number_
- `code?` _ErrorCode \| (string & \{\})_
- `source?` _string_
- `traceId?` _string_
- `retryAfterSeconds?` _number_ - `OVERLOADED` / `DELETE_LOCK_TIMEOUT` / `RATE_LIMITED`: how long to wait before retrying.
- `feature?` _string_ - `FEATURE_NOT_ENABLED`: the feature the organization lacks.
- `entitlement?` _string_ - `ENTITLEMENT_REQUIRED`: the entitlement the organization lacks.
- `replacement?` _string_ - `GONE`: what replaces the removed resource or route.
- `firstAvailableCursor?` _string_ - `CURSOR_EXPIRED`: the oldest cursor still available.
- `stated?` _string_ - `REGION_MISMATCH`: the region the request stated.
- `actual?` _string_ - `REGION_MISMATCH`: the region actually in effect.
- `region?` _string_ - `UNKNOWN_REGION`: the unrecognized region.
- `limit?` _string_ - `LIMIT_EXCEEDED`: machine name of the exhausted organization limit.
- `current?` _number_ - `LIMIT_EXCEEDED`: the organization's current count for that limit.
- `max?` _number_ - `LIMIT_EXCEEDED`, `IDLE_OUT_OF_RANGE`, `CREATE_TTL_OUT_OF_RANGE`: the maximum.
- `maxBytes?` _number_ - `IMAGE_TOO_LARGE` / `SNAPSHOT_TOO_LARGE`: the size limit in bytes.
- `bytes?` _number_ - `IMAGE_TOO_LARGE` / `SNAPSHOT_TOO_LARGE`: the artifact's size in bytes.
- `requestId?` _string_
- `retryAfterMs?` _number_
- `cause?` _unknown_ - The underlying failure, when there is one.

***

## ImageBuildFailedErrorOptions

`ImageBuildFailedError`'s options: the common ones plus the failed image.

**Properties**:

- `statusCode?` _number_
- `code?` _ErrorCode \| (string & \{\})_
- `source?` _string_
- `traceId?` _string_
- `retryAfterSeconds?` _number_ - `OVERLOADED` / `DELETE_LOCK_TIMEOUT` / `RATE_LIMITED`: how long to wait before retrying.
- `feature?` _string_ - `FEATURE_NOT_ENABLED`: the feature the organization lacks.
- `entitlement?` _string_ - `ENTITLEMENT_REQUIRED`: the entitlement the organization lacks.
- `replacement?` _string_ - `GONE`: what replaces the removed resource or route.
- `firstAvailableCursor?` _string_ - `CURSOR_EXPIRED`: the oldest cursor still available.
- `stated?` _string_ - `REGION_MISMATCH`: the region the request stated.
- `actual?` _string_ - `REGION_MISMATCH`: the region actually in effect.
- `region?` _string_ - `UNKNOWN_REGION`: the unrecognized region.
- `limit?` _string_ - `LIMIT_EXCEEDED`: machine name of the exhausted organization limit.
- `current?` _number_ - `LIMIT_EXCEEDED`: the organization's current count for that limit.
- `max?` _number_ - `LIMIT_EXCEEDED`, `IDLE_OUT_OF_RANGE`, `CREATE_TTL_OUT_OF_RANGE`: the maximum.
- `maxBytes?` _number_ - `IMAGE_TOO_LARGE` / `SNAPSHOT_TOO_LARGE`: the size limit in bytes.
- `bytes?` _number_ - `IMAGE_TOO_LARGE` / `SNAPSHOT_TOO_LARGE`: the artifact's size in bytes.
- `requestId?` _string_
- `retryAfterMs?` _number_
- `cause?` _unknown_ - The underlying failure, when there is one.
- `imageId?` _string_
- `buildError?` _string_

***

## ImageBuildTimeoutErrorOptions

`ImageBuildTimeoutError`'s options: the common ones plus the still-building image.

**Properties**:

- `statusCode?` _number_
- `code?` _ErrorCode \| (string & \{\})_
- `source?` _string_
- `traceId?` _string_
- `retryAfterSeconds?` _number_ - `OVERLOADED` / `DELETE_LOCK_TIMEOUT` / `RATE_LIMITED`: how long to wait before retrying.
- `feature?` _string_ - `FEATURE_NOT_ENABLED`: the feature the organization lacks.
- `entitlement?` _string_ - `ENTITLEMENT_REQUIRED`: the entitlement the organization lacks.
- `replacement?` _string_ - `GONE`: what replaces the removed resource or route.
- `firstAvailableCursor?` _string_ - `CURSOR_EXPIRED`: the oldest cursor still available.
- `stated?` _string_ - `REGION_MISMATCH`: the region the request stated.
- `actual?` _string_ - `REGION_MISMATCH`: the region actually in effect.
- `region?` _string_ - `UNKNOWN_REGION`: the unrecognized region.
- `limit?` _string_ - `LIMIT_EXCEEDED`: machine name of the exhausted organization limit.
- `current?` _number_ - `LIMIT_EXCEEDED`: the organization's current count for that limit.
- `max?` _number_ - `LIMIT_EXCEEDED`, `IDLE_OUT_OF_RANGE`, `CREATE_TTL_OUT_OF_RANGE`: the maximum.
- `maxBytes?` _number_ - `IMAGE_TOO_LARGE` / `SNAPSHOT_TOO_LARGE`: the size limit in bytes.
- `bytes?` _number_ - `IMAGE_TOO_LARGE` / `SNAPSHOT_TOO_LARGE`: the artifact's size in bytes.
- `requestId?` _string_
- `retryAfterMs?` _number_
- `cause?` _unknown_ - The underlying failure, when there is one.
- `imageId?` _string_
- `reason?` _string_ - `'queue_timed_out'` when the server failed the build because no builder took it in time.

***

## QueueTimeoutErrorOptions

Options of `QueueTimeoutError`: those of `SandboxTerminalStateError` plus the deadline that passed.

**Properties**:

- `rawState?` _string_ - The wire status verbatim, or `undefined` when unknown (for example after disappearance).
- `reason?` _string_ - The server's explanation of the state (for example why a deletion did not finish).
- `operation?` _string_ - The call that observed the terminal state (`'create'`, `'start'`, `'stop'`, `'pause'`, `'resume'`, `'restart'`, `'delete'` or `'wait'`).
- `timeoutAt?` _string_ - The queue deadline that passed (RFC 3339, as the server sent it), when the SDK knows it.

***

## SandboxTerminalStateErrorOptions

Options of `SandboxTerminalStateError` beyond its sandbox id and state.

**Properties**:

- `rawState?` _string_ - The wire status verbatim, or `undefined` when unknown (for example after disappearance).
- `reason?` _string_ - The server's explanation of the state (for example why a deletion did not finish).
- `operation?` _string_ - The call that observed the terminal state (`'create'`, `'start'`, `'stop'`, `'pause'`, `'resume'`, `'restart'`, `'delete'` or `'wait'`).
