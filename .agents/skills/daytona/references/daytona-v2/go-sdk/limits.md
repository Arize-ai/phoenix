# Limits (Go SDK)

Overview of sandbox resource limits, organization limits, and API rate limits.

Limits come in three kinds. [Sandbox limits](#sandbox-limits) cap the size of a single sandbox and how long it can run, and [organization limits](#organization-limits) cap what an organization has at once. [Rate limits](#rate-limits) cap how many API requests a project can make within a time window.

## Contents

- [Sandbox limits](#sandbox-limits)
- [Organization limits](#organization-limits)
- [Rate limits](#rate-limits)
- [Permissions](#permissions)

## Sandbox limits

Sandbox limits cap the size of a single sandbox and how long it can run. They depend on the [plan](../platform/billing.md#get-the-plan): a sandbox without set limits can use up to the limits of its plan, and a request above them is rejected. The default and minimum size of a sandbox are listed under [resources](./linux-sandboxes.md#resources).

|  | **Starter** | **Team** | **Enterprise** |
| --- | --- | --- | --- |
| **CPU cores** | 64 | 64 | Custom |
| **Memory** | 128 GiB | 128 GiB | Custom |
| **Ephemeral disk** | 512 GiB | 1 TiB | 3 TiB |
| **Persistent disk** | 512 GiB | 1 TiB | 3 TiB |
| **GPU cards** | 1 | 8 | 8 |
| **Session length** | 24 hours | 48 hours | Custom |

## Organization limits

Organization limits cap how many members an organization has and how many sandboxes, GPUs, Windows core licenses, and Mac reservations it uses at once. They depend on the [plan](../platform/billing.md#get-the-plan), and a request above a limit is rejected. Daytona also sets limits for each organization that it does not return, such as total sandboxes, volumes, images, and snapshots.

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

Daytona provides methods to get the effective limits of an organization and the current usage counted against each one. The cap is null when no limit applies or when Daytona does not return the limit. An API key reads the limits of its own organization, and its response leaves out the member counts.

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

Rate limits control how many API requests you can make within a fixed 60 second window. Requests authenticated with an [API key](./api-keys.md) are counted per project: every API key in a project draws on the same budget, so adding keys does not raise the limit.

Other credentials have budgets of their own. Requests with an [organization API key](./api-keys.md#organization-api-keys) are counted per organization, shared by every key in it, and requests with a sandbox-scoped token per sandbox. Dashboard requests that manage organizations, projects, members, and keys are counted per signed-in user, and dashboard requests on project resources per project.

Daytona also blocks a client IP address for a window after repeated requests with invalid credentials. Requests that carry a valid API key are not affected by this block.

### Rate limit headers

When Daytona enforces the request rate limit, every authenticated response includes rate limit headers. A response without these headers was not counted against the request rate limit. The header names carry an authenticated suffix, which identifies the rate limit bucket:

| **Header**                             | **Description**                                                              |
| -------------------------------------- | ---------------------------------------------------------------------------- |
| `X-RateLimit-Limit-authenticated`      | Maximum number of requests allowed in the time window                        |
| `X-RateLimit-Remaining-authenticated`  | Number of requests remaining in the current window                           |
| `X-RateLimit-Reset-authenticated`      | Time in seconds until the rate limit window resets                           |
| `Retry-After`                          | Time in seconds to wait before retrying. Sent on `429` responses except `LIMIT_EXCEEDED`, and on some `503` responses |

### Rate limit errors

Daytona returns HTTP 429 Too Many Requests for the following conditions, identified by the code field in the response body. Use it, not the presence of headers, to decide how to react.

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
