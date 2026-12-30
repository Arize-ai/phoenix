# Limits (Go SDK)

Overview of sandbox resource limits, organization and project limits, and API rate limits.

Limits are the caps that a platform sets on the size and number of sandboxes and on the rate of requests it accepts. They keep one workload from taking the capacity that other users share, and keep use within what a plan covers.

Daytona holds every organization and everything in it to limits, and rejects a request that would go above one. Each limit belongs to the one thing that it caps, such as a project or a sandbox.

Use the limits to size sandboxes and to plan how many of them run at once. To raise a limit, [change the plan](../platform/billing.md#change-the-plan) of the organization. Work planned within the limits never has a request refused for going above one.

## Contents

- [Sandbox limits](#sandbox-limits)
- [Organization limits](#organization-limits)
- [Project limits](#project-limits)
- [Rate limits](#rate-limits)
- [Permissions](#permissions)

## Sandbox limits

|  | **Starter** | **Team** | **Enterprise** |
| --- | --- | --- | --- |
| **CPU cores** | 64 | 64 | Custom |
| **Memory** | 128 GiB | 128 GiB | Custom |
| **Ephemeral disk** | 512 GiB | 1 TiB | 3 TiB |
| **Persistent disk** | 512 GiB | 1 TiB | 3 TiB |
| **GPU cards** | 7 | 8 | 8 |
| **Session length** | 24 hours | 48 hours | Custom |

## Organization limits

|  | **Starter** | **Team** | **Enterprise** |
| --- | --- | --- | --- |
| **Members** | Up to 3 | Unlimited | Unlimited |
| **Concurrent sandboxes** | 100 | 5,000 | Custom |
| **CPU cores** | Unlimited | Unlimited | Unlimited |
| **GPU cards** | 7 | 50 | Custom |
| **Windows core licenses** | 10 | 50 | Custom |
| **Mac reservations** | 10 | 50 | Custom |

### Get organization limits

Get organization limits to compare what an organization uses with what it may use. A limits read returns each cap that it reports next to the current use that counts against it.

**main.go:**

```go
package main

import (
	"context"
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

	limits, err := client.Limits(ctx, nil) // [!code highlight] [!code word:Limits:1]
	if err != nil {
		log.Fatal(err)
	}
	concurrent := limits.Sandboxes.Concurrent
	if concurrent.Limit == nil {
		fmt.Println(concurrent.Usage, "unlimited")
	} else {
		fmt.Println(concurrent.Usage, *concurrent.Limit)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `OrganizationID` | Sets the organization to read.<br />**Default:** the organization of the API key, with API key authentication only<br />**Format:** an organization ID |

> **Notes:**
>
> - **Compatibility:** A read with an API key cannot return the member counts.
> - **Effects:** The concurrent sandbox usage counts every sandbox that is not in a resting or final [state](./lifecycle.md#states), except macOS sandboxes, which a [Mac reservation](./macos-sandboxes/reservations.md) covers, and sandboxes in a [BYOC region](./bring-your-own-compute.md). A create, start, resume, or restart that waits in the [capacity queue](./lifecycle.md#capacity-queue) counts in the queued sandbox usage instead.

## Project limits

[Project limits](./projects.md#project-limits) cap the number of sandboxes that a group of users can run, the number of images it can build, and the number of Macs it can reserve, at one time. Each limit is a ceiling, not a reservation: reaching it refuses new work, but nothing is set aside.

## Rate limits

Rate limits are caps on how many requests a client can send within a time window. A server counts the requests of each client and rejects the ones over the cap until the window resets.

### Rate limit headers

Rate limit headers are response headers that report how much of a rate limit a client has left. A client reads them to slow down before the server starts to reject its requests.

The rate limit headers of a response report the request rate limit of the project that sent it, and the total that its organization shares across every project. They show how much of each limit is left when the response is sent.

Pace requests by what the headers report, and slow down before the remaining budget runs out. To react to a rejected request, read its [error](#rate-limit-errors) instead. Paced requests keep a busy application within its limit instead of waiting on rejections.

| **Header**                             | **Description**                                                              |
| -------------------------------------- | ---------------------------------------------------------------------------- |
| `X-RateLimit-Limit-authenticated`      | Maximum number of requests allowed in the 60-second time window              |
| `X-RateLimit-Remaining-authenticated`  | Number of requests remaining in the current window                           |
| `X-RateLimit-Reset-authenticated`      | Time in seconds until the rate limit window resets                           |
| `X-RateLimit-Limit-organization`       | Maximum number of requests allowed across every project of the organization in the time window, 10 times the project limit |
| `X-RateLimit-Remaining-organization`   | Number of requests remaining for the organization in the current window      |
| `X-RateLimit-Reset-organization`       | Time in seconds until the organization's rate limit window resets            |
| `Retry-After`                          | Time in seconds to wait before retrying. Sent on `429` responses except `LIMIT_EXCEEDED`, and on some `503` responses |

### Rate limit errors

Rate limit errors are responses that refuse a request because a client sent too many requests or a capacity limit was reached. Each one tells the client whether to retry, and often how long to wait first.

| **`code`**       | **Cause**                                                                                                                                          | **Retry**                                                                                     |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| `RATE_LIMITED`   | The request rate limit for the project, organization, user, or sandbox was exceeded                                                                | Wait for the seconds in `Retry-After`, then retry                                             |
| `RATE_LIMITED`   | Too many requests with invalid credentials from the same IP address; the message is `too many failed authentication attempts`                  | Fix the credentials; the block lifts after the seconds in `Retry-After`                       |
| `OVERLOADED`     | The sandbox creation queue or the organization's admission queue is at capacity (returned by sandbox create, fork, start, resume, restart, and image build) | Wait for the seconds in `Retry-After`, then retry                                             |
| `LIMIT_EXCEEDED` | An [organization limit](#organization-limits) is reached. A create above the concurrent sandbox limit waits in the [capacity queue](./lifecycle.md#capacity-queue) instead, and is refused only when the queued sandbox limit, `max_queued_vms`, is reached too | Free capacity under the named limit, for example stop or delete sandboxes, wait for builds to finish, or delete volumes, images, or snapshots; the response carries no `Retry-After` |
| `TOO_MANY_REQUESTS` | A generic `429` with no more specific code                                                                                                  | Wait for the seconds in `Retry-After` when present, then retry                                |

The error response is a JSON object with the following properties:

| **Property**           | **Description**                                                                                                               |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| **`code`**             | The error code.                                                                                                               |
| **`message`**          | The error message.                                                                                                            |
| **`source`**           | The component that produced the error, `DAYTONA_API`.                                                                         |
| **`retry_after_seconds`** | Seconds to wait before retrying, also sent as the `Retry-After` header. Present on `RATE_LIMITED` and `OVERLOADED` responses. |
| **`limit`**            | On `LIMIT_EXCEEDED` responses, the configured organization limit that was reached, such as `max_concurrent_vms`, or `max_queued_vms` for the configured cap on sandboxes waiting for capacity. A service queue that cannot take more work right now returns `OVERLOADED` instead. |
| **`current`**          | The organization's current count for `limit`. Present on `LIMIT_EXCEEDED` responses, except for a limit that Daytona does not return. |
| **`max`**              | The organization's value for `limit`. Present on `LIMIT_EXCEEDED` responses, except for a limit that Daytona does not return.  |
| **`trace_id`**         | The request trace ID.                                                                                                         |

**Response:**

```json
{
  "code": "RATE_LIMITED",
  "message": "request rate limit exceeded; retry after the indicated delay",
  "source": "DAYTONA_API",
  "retry_after_seconds": 42,
  "trace_id": "0af7651916cd43dd8448eb211c80319c"
}
```

Handle rate limits in code through the rate limit error, which every 429 response produces, including the overloaded condition. An exceeded limit produces a more specific limit error that also exposes the limit, and the current usage and maximum when the response carries them. Every error exposes the HTTP status code, the error code, and the message:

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

	_, err = client.Create(ctx, "", nil)
	var apiErr *daytona.Error
	if errors.As(err, &apiErr) {
		details := apiErr.Details
		switch {
		case errors.Is(err, daytona.ErrLimitExceeded) && details.LimitCurrent != nil && details.LimitMax != nil: // [!code highlight] [!code word:ErrLimitExceeded:1]
			fmt.Println(details.LimitName, *details.LimitCurrent, *details.LimitMax)
		case errors.Is(err, daytona.ErrRateLimit): // [!code highlight] [!code word:ErrRateLimit:1]
			fmt.Println(apiErr.StatusCode, apiErr.Code, apiErr.Message)
		}
	}
}
```

> **Notes:**
>
> - **Limits:** Every API key of a project counts against the same request rate limit, and other credentials count against limits of their own. Every request of a project also counts against the total of its organization, and a request is refused when either limit is reached.
> - **Recovery:** On a rate limit error that [allows a retry](#rate-limit-errors), wait for the seconds that it carries, then send the request again. The SDK retries a refused create, start, or resume on its own within the wait time of the call, so the error reaches your code only after that time.

## Permissions

Organization limits can be read with a project API key or by a signed-in member.

Every role includes the organization read permission. The rate limit example creates sandboxes, so it also requires the permission to write sandboxes.

| **Permission**          | **Grants**                                     |
| ----------------------- | ---------------------------------------------- |
| **`read:limits`**       | Get organization limits with a project API key |
| **`read:organization`** | Get organization limits when signed in         |
