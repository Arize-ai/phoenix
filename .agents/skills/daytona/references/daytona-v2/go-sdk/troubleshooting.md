# Troubleshooting (Go SDK)

Error responses of sandboxes and the platform, their codes, and how to handle them.

Errors are the responses that refuse a request to create, reach, or manage a sandbox, in place of its result. Each one carries a code that a program can branch on, and a message that a person can read.

Daytona returns every error in one shape, whichever part of the platform refused the request, and names that part as the source of the error. The code of an error is stable and always comes with the same HTTP status.

Use errors to tell a request that can succeed later from one that needs a change. Rate limits and organization limits have errors of their own, described in [limits](./limits.md#rate-limit-errors). A program then retries only what can succeed, and stops early on the rest.

| **Concept**      | **Description**                                                                    |
| ---------------- | ---------------------------------------------------------------------------------- |
| **Error code**   | A stable, machine-readable name for the cause of an error.                         |
| **Error source** | The component of a platform that refused a request.                                |
| **Error class**  | A type in a programming language that stands for one kind of failure.             |
| **Trace ID**     | An identifier of a request that support uses to find it in the logs of a platform. |

## Contents

- [Use cases](#use-cases)
- [Error responses](#error-responses)
- [Error classes](#error-classes)
- [Handle errors](#handle-errors)
- [Error codes](#error-codes)

## Use cases

Errors are read when a program must decide what to do after a request fails.

- **Retry transient failures.** A program that creates many sandboxes meets a sandbox that is still starting, or a region that is briefly busy. The code marks the failure as temporary, and the retry hint says how many seconds to wait. The same request then succeeds without a change.

- **Recover missing resources.** An agent reuses a sandbox by its ID, and the sandbox was deleted in the meantime. The not-found class catches that case apart from every other failure. The agent creates a new sandbox and goes on.

- **Report to support.** An operator sees a failure that the code does not explain. The trace ID of the error identifies the request in the logs of the platform. Support finds the request from that ID alone.

## Error responses

An error response is the body that a server sends in place of a result when it refuses a request. It states the cause of the failure in a form that a program can read, next to an HTTP status of 400 or above.

The error response of a request is one JSON object, with the same fields from every part of the platform. A code that needs more context adds fields of its own, such as the limit that was reached and its maximum.

Read the code and the source to decide what to do next, and quote the trace ID when you contact support. Support then finds the exact request from its trace ID.

| **Property**              | **Description**                                                                                                 |
| ------------------------- | --------------------------------------------------------------------------------------------------------------- |
| **`code`**                | The stable, machine-readable error code.                                                                        |
| **`message`**             | The human-readable explanation of the error.                                                                    |
| **`source`**              | The component that produced the error, from the [error sources](#error-sources).                                |
| **`trace_id`**            | The trace ID to quote when you contact support, absent when none is available. Every response also carries it in the `x-daytona-trace-id` header, the only place it appears when a gateway answers without a JSON body. |
| **`retry_after_seconds`** | The number of seconds to wait before a retry, on codes that can succeed later.                                  |
| **`limit`**               | The name of the organization limit that was reached.                                                            |
| **`current`**             | The current usage measured for the limit.                                                                       |
| **`max`**                 | The maximum allowed value or usage cap.                                                                         |
| **`max_bytes`**           | The maximum allowed size of an image or snapshot, in bytes.                                                     |
| **`bytes`**               | The measured size of the image or snapshot, in bytes.                                                           |
| **`feature`**             | The product capability that the organization does not have.                                                     |
| **`entitlement`**         | The capability of a plan that the operation requires.                                                           |
| **`replacement`**         | The route that replaces a removed one.                                                                          |
| **`stated`**              | The region that the request stated, on a region mismatch.                                                       |
| **`actual`**              | The other region that the request named, on a region mismatch.                                                  |
| **`region`**              | The region that the request named and the platform does not know.                                               |
| **`firstAvailableCursor`** | The oldest cursor of a log or output stream that is still available, on an expired cursor.                     |

**Response:**

```json
{
  "code": "NOT_FOUND",
  "message": "not found",
  "source": "DAYTONA_API",
  "trace_id": "0af7651916cd43dd8448eb211c80319c"
}
```

### Error sources

An error source is the component of a platform that refused a request. A request can pass through several components on its way to a sandbox, and any one of them can refuse it.

The source of an error is a fixed name in the error response, next to its code. Each source has its own set of codes, and a code from one source can share its name with a code from another.

Read the source when the same code can come from more than one component, such as a request that never reached the sandbox. The source then points to the part of the platform to look at first.

| **Source**            | **Description**                                                                                        |
| --------------------- | ------------------------------------------------------------------------------------------------------ |
| **`DAYTONA_API`**     | The API that manages the sandboxes and the other resources of an organization.                         |
| **`DAYTONA_ROUTER`**  | The router in front of the API that sends each request to the region that serves it.                   |
| **`DAYTONA_PROXY`**   | The proxy that carries toolbox and preview requests to a sandbox.                                      |
| **`DAYTONA_DAEMON`**  | The [toolbox](../platform/sandboxes.md#toolbox) inside the sandbox that runs processes and file and Git operations. |
| **`SDK`**             | The SDK itself, for an error raised without a response from the platform.                              |
| **`CLI`**             | The CLI itself, for an error raised without a response, such as a usage error or a local wait deadline. |
| **`PROCESS`**         | A sandbox process that a CLI command ran and that ended unsuccessfully, whose exit status the CLI passes on. |
| **`SSH`**             | The SSH client that a CLI command ran, whose exit status the CLI passes on.                            |

## Error classes

An error class is a type in a programming language that stands for one kind of failure, so code can catch that kind and let the others pass. Classes form a hierarchy, and catching a parent class also catches each of its children.

The error class of an error follows its code first and its HTTP status second, under one base class for every error of the platform. A code with a class of its own, such as the code of a sandbox that is not running, has the class of its status as its parent.

Catch the class of a status to handle a whole group of failures, and the class of a code to handle one cause. Code that catches by class then keeps working when new codes appear under a known status.

**Error classes by HTTP status:**

| **Status**               | **Python and TypeScript**                       | **Go**                                         |
| ------------------------ | ----------------------------------------------- | ---------------------------------------------- |
| **Any**                  | `DaytonaError`                                  | `*daytona.Error`                               |
| **400**                  | `BadRequestError`                               | `daytona.ErrBadRequest`                        |
| **401**                  | `AuthenticationError`                           | `daytona.ErrAuthentication`                    |
| **402**                  | `DaytonaError`                                  | The sentinel of the code                       |
| **403**                  | `ForbiddenError`                                | `daytona.ErrForbidden`                         |
| **404**                  | `NotFoundError`                                 | `daytona.ErrNotFound`                          |
| **405**                  | `MethodNotAllowedError`                         | `daytona.ErrMethodNotAllowed`                  |
| **408**                  | `RequestTimeoutError`                           | `daytona.ErrTimeout`                           |
| **409**                  | `ConflictError`                                 | `daytona.ErrConflict`                          |
| **410**                  | `GoneError`                                     | `daytona.ErrGone`                              |
| **412**                  | `PreconditionFailedError`                       | `daytona.ErrPreconditionFailed`                |
| **413**                  | `PayloadTooLargeError`                          | `daytona.ErrPayloadTooLarge`                   |
| **415**                  | `UnsupportedMediaTypeError`                     | `daytona.ErrUnsupportedMediaType`              |
| **422**                  | `UnprocessableEntityError`                      | `daytona.ErrUnprocessableEntity`               |
| **428**                  | `PreconditionRequiredError`                     | `daytona.ErrPreconditionRequired`              |
| **429**                  | `RateLimitError`                                | `daytona.ErrRateLimit`                         |
| **500 and other 5xx**    | `InternalServerError`                           | `daytona.ErrInternalServer`                    |
| **501**                  | `NotSupportedError`, a child of `InternalServerError` | `daytona.ErrNotSupported`, which also matches `daytona.ErrInternalServer` |
| **503**                  | `ServiceUnavailableError`                       | `daytona.ErrServiceUnavailable`                |
| **Connection failure**   | `ConnectionError`                               | `daytona.ErrConnection`                        |
| **Client timeout**       | `ClientTimeoutError`                            | `daytona.ErrClientTimeout`, which also matches `daytona.ErrTimeout` |
| **Closed client**        | `ClientClosedError`                             | `daytona.ErrClientClosed`                      |
| **Terminal state before a create or a lifecycle call finishes** | `SandboxTerminalStateError`, a child of `ConflictError` | `*daytona.SandboxTerminalStateError`, which also matches `daytona.ErrConflict` |
| **Queue timeout before a create, start, resume, or restart is placed** | `QueueTimeoutError`, a child of `SandboxTerminalStateError` and of `DaytonaTimeoutError` | `*daytona.QueueTimeoutError`, which also matches `*daytona.SandboxTerminalStateError`, `daytona.ErrConflict`, and `daytona.ErrTimeout` |

## Handle errors

Handle errors to recover from the failures that a program expects and to report the rest. Handling an error means catching it by its class or its code, then choosing the next step, such as a retry or a new request.

**main.go:**

```go
package main

import (
	"context"
	"errors"
	"fmt"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	_, err = client.Get(ctx, "{sandboxId}", nil)
	var apiErr *daytona.Error
	switch {
	case errors.Is(err, daytona.ErrNotFound): // [!code highlight] [!code word:ErrNotFound:1]
		fmt.Println("no such sandbox:", err)
	case errors.As(err, &apiErr): // [!code highlight] [!code word:errors.As:1]
		// Quote the trace ID when you contact support
		fmt.Println(apiErr.StatusCode, apiErr.Code, apiErr.Source, apiErr.TraceID, apiErr.Message)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the sandbox to get.<br />**Required**<br />**Format:** a sandbox ID |

> **Notes:**
>
> - **Compatibility:** An error code that the client release does not know keeps its value and takes the error class of its HTTP status.
> - **Recovery:** If the error carries a retry hint, wait that many seconds, then send the same request again. The SDK retries a create, start, or resume that is refused for capacity or for rate on its own, within the wait time of the call.

## Error codes

An error code is a stable, machine-readable name for the cause of an error. A program compares the code instead of the message to decide what to do, because the message is written for people.

The error code of a response belongs to its source and always comes with the same HTTP status. New codes can appear over time, and a published code keeps its name.

Look up a code here to learn its cause before you match it from code. The codes of rate limits and organization limits are described with [limits](./limits.md#rate-limit-errors). Each check in code then names the exact cause that it handles.

### Sandboxes

| **Code**                               | **Status** | **Description**                                                                                                  |
| -------------------------------------- | ---------- | ---------------------------------------------------------------------------------------------------------------- |
| **`SANDBOX_NOT_RUNNING`**              | 409        | A toolbox or preview request reached a sandbox that is not running, such as a stopped one.                       |
| **`SANDBOX_WAKING`**                   | 503        | The sandbox did not finish waking in time, and the same request can be sent again after the delay in `Retry-After`. |
| **`SANDBOX_START_FAILED`**             | 409        | Waking the sandbox for the request failed.                                                                       |
| **`SANDBOX_TRANSITION_IN_PROGRESS`**   | 409        | The sandbox is still starting or stopping, and the request can be retried after the delay in `retry_after_seconds`. |
| **`SANDBOX_ABUSE_HOLD`**               | 403        | The sandbox is on hold, and it cannot start, resume, fork, or be snapshotted until support releases it.          |
| **`NOT_SUPPORTED_FOR_CLASS`**          | 409        | The type of the sandbox does not support the operation, such as a pause or a snapshot.                           |
| **`DELETE_LOCK_TIMEOUT`**              | 429        | The sandbox is busy and the delete did not start, and the delete can be retried after the delay in `retry_after_seconds`. |
| **`STALE_PROCESS_EXIT_ACTION`**        | 412        | The `If-Match` header names a process exit action other than the armed one, which stays armed.                   |
| **`CREATE_TTL_OUT_OF_RANGE`**          | 400        | The create timeout of a sandbox or an image build is out of range, and `max` states the highest value.           |
| **`DEFAULT_IMAGE_NOT_CONFIGURED`**     | 400        | The create names no image, and no default image is set.                                                          |
| **`CREATE_BODY_TOO_LARGE`**            | 413        | The body of the create request exceeds its size limit.                                                           |
| **`PLACEMENT_UNAVAILABLE`**            | 503        | Sandbox creation is temporarily unavailable, and the identical request with the same idempotency key can be retried. |
| **`IDEMPOTENCY_KEY_REQUIRED`**         | 400        | The create carries no idempotency key, which creates in its region require.                                      |
| **`REGION_REQUIRED`**                  | 400        | The create names no region.                                                                                      |
| **`REGION_MISMATCH`**                  | 400        | The request names more than one region, and `stated` and `actual` hold two of them.                              |
| **`UNKNOWN_REGION`**                   | 400        | The region that the request names is unknown, and `region` holds it.                                             |
| **`REGION_UNAVAILABLE`**               | 409        | The region that the request names is unavailable.                                                                |
| **`SOURCE_AMBIGUOUS`**                 | 409        | The source of the request names different artifacts in different regions, so the request must name one region.  |
| **`WORKLOAD_PLANE_ELSEWHERE`**         | 501        | The API base URL of the request does not serve sandbox operations.                                               |
| **`MANAGEMENT_PLANE_ELSEWHERE`**       | 501        | The API base URL of the request does not serve organization operations.                                          |

### Toolbox

| **Code**                          | **Status** | **Description**                                                                                     |
| --------------------------------- | ---------- | --------------------------------------------------------------------------------------------------- |
| **`PROCESS_NOT_FOUND`**           | 404        | No process or alias with the ID exists.                                                             |
| **`PROCESS_START_FAILED`**        | 400        | The process failed to start.                                                                        |
| **`PROCESS_TERMINAL`**            | 409        | The process has already exited.                                                                     |
| **`PROCESS_EXECUTION_TIMEOUT`**   | 408        | The process did not finish within its timeout.                                                      |
| **`PROCESS_KILL_INCOMPLETE`**     | 408        | Some killed processes were still running when the timeout expired, and the kill can be sent again.  |
| **`NAME_CONFLICT`**               | 409        | The process or session name is already in use.                                                      |
| **`INVALID_CURSOR`**              | 400        | The resume cursor is not valid.                                                                     |
| **`CURSOR_EXPIRED`**              | 409        | Retention removed the cursor, and `firstAvailableCursor` names the point to resume from.            |
| **`STDIN_CLOSED`**                | 409        | The standard input of the process is closed.                                                        |
| **`STDIN_UNAVAILABLE`**           | 409        | The standard input of the process can no longer accept bytes.                                      |
| **`PROTECTED_PROCESS`**           | 403        | The process is a protected system process, which accepts no signals or input.                       |
| **`UNSUPPORTED_OPERATION`**       | 400        | The operation is not supported for this kind of process, such as a resize of a process without a PTY. |
| **`SESSION_NOT_FOUND`**           | 404        | No session with the ID exists.                                                                      |
| **`SESSION_ENDED`**               | 410        | The session existed but has ended.                                                                  |
| **`KERNEL_UNAVAILABLE`**          | 503        | The kernel of a supported language failed to install or start.                                     |
| **`ADDON_UNAVAILABLE`**           | 503        | Desktop automation is unavailable in the sandbox.                                                   |
| **`DESKTOP_NOT_READY`**           | 409        | The desktop is not ready for actions, or it is starting or has failed.                              |
| **`FILE_NOT_FOUND`**              | 404        | The file or path does not exist.                                                                    |
| **`INVALID_FILE_PATH`**           | 400        | The path is not absolute, or it does not name a regular file.                                       |
| **`FILE_ACCESS_DENIED`**          | 403        | The toolbox cannot open, read, or remove the path.                                                  |
| **`FILE_READ_FAILED`**            | 500        | Reading the file failed.                                                                            |
| **`ATOMIC_UPLOAD_UNSUPPORTED`**   | 409        | The filesystem of the path, such as a volume mount, does not support atomic uploads.                |
| **`GIT_AUTH_FAILED`**             | 401        | The Git remote refused the credentials, or it requires credentials.                                 |
| **`GIT_REPO_NOT_FOUND`**          | 404        | The Git repository was not found.                                                                   |
| **`GIT_BRANCH_NOT_FOUND`**        | 404        | The Git branch was not found.                                                                       |
| **`GIT_BRANCH_EXISTS`**           | 409        | The Git branch already exists.                                                                      |

### Images and snapshots

| **Code**                        | **Status** | **Description**                                                                                 |
| ------------------------------- | ---------- | ----------------------------------------------------------------------------------------------- |
| **`IMAGE_NOT_FOUND`**           | 404        | The image does not exist.                                                                       |
| **`IMAGE_NOT_READY`**           | 409        | The image is not ready yet.                                                                     |
| **`IMAGE_BUILD_FAILED`**        | 409        | The build of the image failed.                                                                  |
| **`IMAGE_FORMAT_OUTDATED`**     | 409        | The image is stored in an older format and must be converted before a sandbox boots from it.    |
| **`IMAGE_CLASS_MISMATCH`**      | 409        | The image is for another type of sandbox than the request.                                      |
| **`IMAGE_NAME_TAKEN`**          | 409        | The image name already exists.                                                                  |
| **`IMAGE_NAME_RESERVED`**       | 400        | The image name starts with a resource ID prefix, which is reserved.                             |
| **`IDLE_OUT_OF_RANGE`**         | 400        | The idle window of an anonymous image is out of range, and `max` states the highest value.     |
| **`IMAGE_TOO_LARGE`**           | 409        | The image exceeds the image size limit of the organization, and `max_bytes` and `bytes` state both sizes. |
| **`SNAPSHOT_NOT_FOUND`**        | 404        | The snapshot does not exist.                                                                    |
| **`SNAPSHOT_NOT_READY`**        | 409        | The snapshot is not ready yet.                                                                  |
| **`SNAPSHOT_CLASS_MISMATCH`**   | 409        | The snapshot is for another type of sandbox than the request.                                   |
| **`SNAPSHOT_TOO_LARGE`**        | 409        | The snapshot exceeds its size limit, and `max_bytes` and `bytes` state both sizes.              |

### Volumes

| **Code**                        | **Status** | **Description**                                                        |
| ------------------------------- | ---------- | ---------------------------------------------------------------------- |
| **`VOLUME_NOT_FOUND`**          | 404        | The volume does not exist.                                             |
| **`UNSUPPORTED_VOLUME_TYPE`**   | 400        | The volume type is not one of the supported types.                     |
| **`READ_ONLY_UNSUPPORTED`**     | 400        | The volume is a disk volume, which mounts read-write.                  |
| **`ORIGIN_IMPORT_ONLY`**        | 400        | The bucket origin in the request is set only by an import.             |
| **`BUCKET_CREATE_FAILED`**      | 502        | The bucket of the volume could not be created.                         |
| **`BUCKET_DELETE_FAILED`**      | 502        | The bucket of the volume could not be deleted.                         |
| **`BUCKET_NOT_EMPTY`**          | 409        | The bucket of the volume is not empty.                                 |

### Secrets and network policy

| **Code**                                        | **Status** | **Description**                                                                       |
| ----------------------------------------------- | ---------- | ------------------------------------------------------------------------------------- |
| **`IF_MATCH_REQUIRED`**                         | 428        | The request has no `If-Match` header, which the update requires.                      |
| **`STALE_SECRETS_REVISION`**                    | 412        | The secrets revision in the request is stale.                                         |
| **`SECRETS_TRANSITION_IN_PROGRESS`**            | 409        | The secrets of the sandbox changed during the operation, and the operation can be retried. |
| **`SECRET_ALREADY_EXISTS`**                     | 412        | The secret already exists.                                                            |
| **`STALE_NETWORK_POLICY_REVISION`**             | 412        | The network policy revision in the request is stale.                                  |
| **`NETWORK_POLICY_DOMAINS_REQUIRE_BLOCK_ALL`**  | 400        | The domain rules of the policy turn off the default deny, which domain rules require. |
| **`NETWORK_POLICY_TRANSITION_IN_PROGRESS`**     | 409        | A transition of the sandbox is in progress.                                           |
| **`MACOS_OUTBOUND_PROXY_REMOVAL_REQUIRES_STOP`** | 409       | The macOS sandbox must be stopped before its outbound proxy is removed.               |

### macOS reservations

| **Code**                           | **Status** | **Description**                                                                              |
| ---------------------------------- | ---------- | -------------------------------------------------------------------------------------------- |
| **`NO_ACTIVE_RESERVATION`**        | 409        | The organization has no Mac reservation in the region, and auto-reserve is off.              |
| **`NO_FREE_SLOT`**                 | 409        | The Macs of the organization have no space for the requested size, or the reservation still waits for a replacement Mac. |
| **`MAC_DISK_FULL`**                | 409        | The Mac with space for the sandbox is low on free disk space.                                |
| **`NO_MAC_AVAILABLE`**             | 409        | Auto-reserve found no Mac to reserve.                                                        |
| **`AUTO_RESERVE_LIMIT_REACHED`**   | 409        | Auto-reserve reached the limit of auto-reserved Macs of the organization.                    |
| **`RESERVATION_NOT_FOUND`**        | 404        | The reservation does not exist.                                                              |
| **`RESERVATION_UNAVAILABLE`**      | 409        | The Mac of the named reservation is not starting sandboxes at the moment. Create without a reservation to use another Mac of the organization, or name another reservation. |
| **`DISK_NOT_READY`**               | 409        | The disk of the sandbox is not ready yet, and the request can be retried later.              |
| **`IDEMPOTENCY_KEY_REUSED`**       | 409        | The idempotency key was already used for a request with other settings, such as another size. |

### Organizations and access

| **Code**                        | **Status** | **Description**                                                                                   |
| ------------------------------- | ---------- | ------------------------------------------------------------------------------------------------- |
| **`ORG_SUSPENDED`**             | 402        | The organization is suspended.                                                                    |
| **`FEATURE_NOT_ENABLED`**       | 403        | The organization does not have the product capability that `feature` names.                       |
| **`ENTITLEMENT_REQUIRED`**      | 403        | The plan of the organization does not include the capability that `entitlement` names.            |
| **`GPU_ACCESS_UNDER_REVIEW`**   | 403        | GPU access for the organization is under review.                                                  |
| **`ROLE_IN_USE`**               | 409        | A member, a service account, or a pending invitation holds the role.                              |
| **`MEMBERSHIP_EDITS_FROZEN`**   | 409        | Membership changes in the organization are paused.                                                |
| **`EMAIL_ACCESS_DENIED`**       | 403        | The email address of the dashboard sign-in has no access.                                         |
| **`SIGNUP_NOT_INVITED`**        | 403        | The email address of a first dashboard sign-in has no invitation.                                 |
| **`USER_SUSPENDED`**            | 403        | The account of the signed-in user is suspended.                                                   |

### Billing

| **Code**                                | **Status** | **Description**                                                                     |
| --------------------------------------- | ---------- | ----------------------------------------------------------------------------------- |
| **`PROJECT_BUDGET_EXCEEDED`**           | 402        | The project reached its monthly budget.                                             |
| **`INSUFFICIENT_BALANCE`**              | 402        | The balance of the organization is too low for the request.                         |
| **`CHARGE_FAILED`**                     | 402        | The charge for the request did not succeed.                                         |
| **`BILLING_DISABLED`**                  | 501        | Billing is disabled.                                                                |
| **`BILLING_UNREACHABLE`**               | 502        | The billing service could not complete the request.                                 |
| **`BILLING_UNAVAILABLE`**               | 503        | Billing is temporarily unavailable.                                                 |
| **`BILLING_NOT_PROVISIONED`**           | 409        | Billing of the organization is still being set up.                                  |
| **`BILLING_ACCOUNT_CONFLICT`**          | 409        | The billing account of the organization does not allow the plan.                    |
| **`PAYMENT_METHOD_REQUIRED`**           | 409        | The requested plan needs a payment method on file.                                  |
| **`PLAN_UNCHANGED`**                    | 409        | The organization is already on the requested plan.                                  |
| **`PLAN_CHANGE_PENDING`**               | 409        | An earlier plan change is still in progress.                                        |
| **`PLAN_MANAGED_BY_OPERATOR`**          | 409        | Daytona manages the plan of the organization, so it cannot change here.             |
| **`UNKNOWN_PLAN`**                      | 400        | The named plan does not exist.                                                      |
| **`PLAN_REQUIRES_SALES`**               | 400        | The named plan is arranged through the Daytona sales team.                          |
| **`AUTOMATIC_TOP_UP_NOT_AVAILABLE`**    | 409        | Automatic top-up is not available for the billing arrangement of the organization.  |
| **`CHARGE_NOT_FOUND`**                  | 404        | The charge does not exist.                                                          |
| **`CHARGE_NOT_SUCCEEDED`**              | 409        | The charge did not succeed, so it has no receipt.                                   |
| **`INVOICE_NOT_FOUND`**                 | 404        | The invoice does not exist.                                                         |
| **`INVOICE_NOT_FINALIZED`**             | 409        | The invoice is not finalized yet.                                                   |
| **`INVOICE_NOT_PAYABLE`**               | 409        | The invoice cannot be paid online.                                                  |
| **`COUPON_NOT_FOUND`**                  | 404        | The coupon does not exist.                                                          |
| **`COUPON_EXPIRED`**                    | 409        | The coupon has expired.                                                             |
| **`COUPON_LIMIT_REACHED`**              | 409        | The coupon has reached its redemption limit.                                        |
| **`COUPON_ALREADY_REDEEMED`**           | 409        | The organization has already redeemed the coupon.                                   |

### Registries

| **Code**                           | **Status** | **Description**                                                     |
| ---------------------------------- | ---------- | ------------------------------------------------------------------- |
| **`ECR_CREDENTIALS_INVALID`**      | 400        | The Amazon ECR host or credentials are invalid.                     |
| **`ECR_ACCOUNT_MISMATCH`**         | 400        | The AWS account of the credentials does not match the host.         |
| **`ECR_OWNERSHIP_UNVERIFIABLE`**   | 502        | The ownership of the AWS account could not be verified.             |

### Bring your own compute

| **Code**                          | **Status** | **Description**                                                         |
| --------------------------------- | ---------- | ----------------------------------------------------------------------- |
| **`REGION_NOT_FOUND`**            | 404        | The region does not exist.                                              |
| **`REGION_LIMIT_REACHED`**        | 409        | The organization has reached its region limit.                          |
| **`REGION_NOT_EMPTY`**            | 409        | Runners or sandboxes remain in the region.                              |
| **`REGION_SUBNETS_EXHAUSTED`**    | 409        | The region has no free runner subnets.                                  |
| **`INVALID_PARENT_REGION`**       | 400        | The parent region does not accept organization regions.                 |
| **`INVALID_SANDBOX_CIDR`**        | 400        | The sandbox range or the subnet prefix length is invalid.               |
| **`INVALID_PREVIEW_DOMAIN`**      | 400        | The preview domain is malformed or overlaps another domain.             |
| **`INVALID_TOOLBOX_PROXY_URL`**   | 400        | The proxy URL is not an HTTPS URL.                                      |
| **`RUNNER_HAS_SANDBOXES`**        | 409        | The runner still has sandboxes.                                         |

### Webhooks and search

| **Code**                              | **Status** | **Description**                                           |
| ------------------------------------- | ---------- | --------------------------------------------------------- |
| **`WEBHOOKS_NOT_CONFIGURED`**         | 501        | Webhooks are not configured on this deployment.           |
| **`WEBHOOKS_NOT_INITIALIZED`**        | 409        | Webhooks are not initialized for the organization.        |
| **`WEBHOOKS_PROVIDER_UNAVAILABLE`**   | 502        | The webhook provider failed or timed out.                 |
| **`SEARCH_NOT_CONFIGURED`**           | 501        | Search is not enabled.                                    |
| **`SEARCH_UNAVAILABLE`**              | 503        | Search is temporarily unavailable.                        |

### Migration from Daytona v0

| **Code**                                  | **Status** | **Description**                                                                 |
| ----------------------------------------- | ---------- | ------------------------------------------------------------------------------- |
| **`V0_BRIDGE_UNAVAILABLE`**               | 503        | Importing from Daytona v0 is temporarily unavailable.                           |
| **`V0_SANDBOX_NOT_FOUND`**                | 404        | The Daytona v0 sandbox does not exist.                                          |
| **`V0_SANDBOX_NOT_IMPORTABLE`**           | 409        | The Daytona v0 sandbox cannot be imported.                                      |
| **`V0_BACKUP_REGISTRY_UNCONFIGURED`**     | 503        | The backup image cannot be accessed.                                            |
| **`V0_MIGRATION_DEFAULT_PROJECT_ONLY`**   | 403        | The request is not scoped to the default project of the organization.           |
| **`IMPORTED_KEY_ALWAYS_SYNCED`**          | 409        | The API key was imported from Daytona v0 and is always synced to it.            |
| **`KEY_SYNC_NOT_APPLICABLE`**             | 409        | The API key is not eligible for sync to Daytona v0.                             |

### Generic

| **Code**                       | **Status** | **Description**                                                                   |
| ------------------------------ | ---------- | --------------------------------------------------------------------------------- |
| **`BAD_REQUEST`**              | 400        | The request is malformed or invalid.                                              |
| **`UNAUTHORIZED`**             | 401        | The request carries no valid credential.                                          |
| **`PAYMENT_REQUIRED`**         | 402        | The request needs a payment.                                                      |
| **`FORBIDDEN`**                | 403        | The credential lacks the permission that the operation requires.                  |
| **`NOT_FOUND`**                | 404        | The resource does not exist.                                                      |
| **`METHOD_NOT_ALLOWED`**       | 405        | The route does not accept the HTTP method.                                        |
| **`REQUEST_TIMEOUT`**          | 408        | The request did not finish before its deadline.                                   |
| **`CONFLICT`**                 | 409        | The request conflicts with the current state of the resource.                     |
| **`GONE`**                     | 410        | The resource or route is gone, and `replacement` names the route that replaces it. |
| **`PAYLOAD_TOO_LARGE`**        | 413        | The request body exceeds its size limit.                                          |
| **`UNSUPPORTED_MEDIA_TYPE`**   | 415        | The body has a content type that the route does not accept.                       |
| **`UNPROCESSABLE_ENTITY`**     | 422        | The JSON body has missing, unknown, or mistyped fields.                           |
| **`INTERNAL_SERVER_ERROR`**    | 500        | The server failed to complete the request.                                        |
| **`NOT_IMPLEMENTED`**          | 501        | The deployment does not implement the operation.                                  |
| **`BAD_GATEWAY`**              | 502        | A service behind the server failed or could not be reached.                       |
| **`SERVICE_UNAVAILABLE`**      | 503        | The service cannot take the request now.                                          |
| **`GATEWAY_TIMEOUT`**          | 504        | A service behind the server did not answer in time.                               |
| **`CLIENT_CLOSED`**            | None       | The request started on a client that was already closed.                          |
| **`REQUEST_CANCELLED`**        | 499        | The program cancelled a request or a file transfer before it finished.            |
