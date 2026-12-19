# Limits (Go SDK)

Overview of sandbox resource limits, organization limits, and API rate limits.

Limits are the caps that a platform sets on the size and number of sandboxes and on the rate of requests it accepts. They keep one workload from taking the capacity that other users share, and keep use within what a plan covers.

Daytona sets most of its limits by plan, and an Enterprise plan gets custom values for many of them. A request that would go above a limit is rejected. Rate limits count the API key requests of a project in fixed windows, so every key of one project draws on the same budget, and other credentials have budgets of their own.

Use the limits to size sandboxes and to plan how many of them run at once. To raise a limit, [change the plan](../platform/billing.md#change-the-plan) of the organization. Some organization limits are never returned by a read, so a rejection can name a limit that a read shows as unset.

## Contents

- [Sandbox limits](#sandbox-limits)
- [Organization limits](#organization-limits)
- [Rate limits](#rate-limits)
- [Permissions](#permissions)

## Sandbox limits

Sandbox limits are caps on the resources that one sandbox can hold and on how long it can run. They stop a single workload from taking more of a host than its account allows, whatever it asks for.

The limits of a sandbox are those of the plan of its organization, and each one applies to a single sandbox on its own. A sandbox without set limits can use up to the limits of its plan.

Size each sandbox within these limits, starting from the default and minimum [resources](./linux-sandboxes.md#resources). To run a larger or longer sandbox, [change the plan](../platform/billing.md#change-the-plan) of the organization. A create that asks for more than a limit is rejected.

|  | **Starter** | **Team** | **Enterprise** |
| --- | --- | --- | --- |
| **CPU cores** | 64 | 64 | Custom |
| **Memory** | 128 GiB | 128 GiB | Custom |
| **Ephemeral disk** | 512 GiB | 1 TiB | 3 TiB |
| **Persistent disk** | 512 GiB | 1 TiB | 3 TiB |
| **GPU cards** | 1 | 8 | 8 |
| **Session length** | 24 hours | 48 hours | Custom |

## Organization limits

Organization limits are caps on how much one organization uses at once, such as how many members it has and how many sandboxes it runs. They keep the total use of one account within what its plan covers, however many projects it splits that use across.

The limits of an organization are set by its plan and count what all of its projects use at once. The organization also has limits that no read returns, such as on its total sandboxes and stored images.

Check the limits of an organization before a workload that runs many sandboxes at once. Free capacity under a reached limit by stopping or deleting sandboxes, or raise it by changing the plan. A request above a limit is rejected with an error that names the limit.

|  | **Starter** | **Team** | **Enterprise** |
| --- | --- | --- | --- |
| **Members** | Up to 3 | Unlimited | Unlimited |
| **Concurrent sandboxes** | 100 | 5,000 | Custom |
| **CPU cores** | Unlimited | Unlimited | Unlimited |
| **GPU cards** | 7 | 50 | Custom |
| **Windows core licenses** | 10 | 50 | Custom |
| **Mac reservations** | 10 | 50 | Custom |
| **Secrets** | Unlimited | Unlimited | Unlimited |

### Get organization limits

Get organization limits to compare what an organization uses with what it may use. A read returns each reported cap together with the current count that is checked against it, and a read with an API key leaves out the member counts.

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

	limits, err := client.Limits(ctx, nil)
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
| `OrganizationID` | Sets the organization to read.<br />**Default:** the organization of the API key, or none with JWT authentication<br />**Format:** an organization ID |

## Rate limits

Rate limits are caps on how many requests a client can send within a time window. A server counts the requests of each client and rejects the ones over the cap until the window resets.

### Rate limit headers

Rate limit headers are response headers that report how much of a rate limit a client has left. A client reads them to slow down before the server starts to reject its requests.

The rate limit headers of a response report the request rate limit of its project, and appear on every authenticated response while that limit is enforced. A response without them was not counted against the limit, and each header name carries a suffix that names its bucket.

Pace requests by what the headers report, and slow down before the remaining budget runs out. To react to a rejected request, read its [error](#rate-limit-errors) instead, because not every rejection comes from the request rate limit.

| **Header**                             | **Description**                                                              |
| -------------------------------------- | ---------------------------------------------------------------------------- |
| `X-RateLimit-Limit-authenticated`      | Maximum number of requests allowed in the 60-second time window              |
| `X-RateLimit-Remaining-authenticated`  | Number of requests remaining in the current window                           |
| `X-RateLimit-Reset-authenticated`      | Time in seconds until the rate limit window resets                           |
| `Retry-After`                          | Time in seconds to wait before retrying. Sent on `429` responses except `LIMIT_EXCEEDED`, and on some `503` responses |

### Rate limit errors

Rate limit errors are responses that refuse a request because a client sent too many requests or a capacity limit was reached. Each one tells the client whether to retry, and often how long to wait first.

| **`code`**       | **Cause**                                                                                                                                          | **Retry**                                                                                     |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| `RATE_LIMITED`   | The request rate limit for the project, organization, user, or sandbox was exceeded                                                                | Wait for the seconds in `Retry-After`, then retry                                             |
| `RATE_LIMITED`   | Too many requests with invalid credentials from the same IP address; the message is `too many failed authentication attempts`                  | Fix the credentials; the block lifts after the seconds in `Retry-After`                       |
| `OVERLOADED`     | The sandbox creation queue or the organization's admission queue is at capacity (returned by sandbox create, fork, start, resume, and image build) | Wait for the seconds in `Retry-After`, then retry                                             |
| `LIMIT_EXCEEDED` | An [organization limit](#organization-limits) is reached                                                                                           | Free capacity under the named limit, for example stop or delete sandboxes, wait for builds to finish, or delete volumes, images, or snapshots; the response carries no `Retry-After` |
| `TOO_MANY_REQUESTS` | A generic `429` with no more specific code                                                                                                  | Wait for the seconds in `Retry-After` when present, then retry                                |

The error response is a JSON object with the following properties:

| **Property**           | **Description**                                                                                                               |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| **`code`**             | The error code.                                                                                                               |
| **`message`**          | The error message.                                                                                                            |
| **`source`**           | The component that produced the error, `DAYTONA_API`.                                                                         |
| **`retry_after_seconds`** | Seconds to wait before retrying, also sent as the `Retry-After` header. Present on `RATE_LIMITED` and `OVERLOADED` responses. |
| **`limit`**            | On `LIMIT_EXCEEDED` responses, the limit hit, such as `max_concurrent_vms`.                                                   |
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
		case errors.Is(err, daytona.ErrLimitExceeded) && details.LimitCurrent != nil && details.LimitMax != nil:
			fmt.Println(details.LimitName, *details.LimitCurrent, *details.LimitMax)
		case errors.Is(err, daytona.ErrRateLimit):
			fmt.Println(apiErr.StatusCode, apiErr.Code, apiErr.Message)
		}
	}
}
```

## Permissions

Organization limits can be read with a project API key or by a signed-in member.

Every role includes the organization read permission. The rate limit example creates sandboxes, so it also requires the permission to write sandboxes.

| **Permission**          | **Grants**                                     |
| ----------------------- | ---------------------------------------------- |
| **`read:limits`**       | Get organization limits with a project API key |
| **`read:organization`** | Get organization limits when signed in         |
