# Operations (Go SDK)

Work with sandboxes after they are created, without changing their state.

Operations are the reads and changes made on sandboxes that already exist, after they are created. They let a program keep track of the sandboxes it runs, including the ones that another program created.

Daytona runs operations on existing sandboxes without changing their state, so a stopped sandbox stays stopped. Each operation acts on the sandboxes of one project, and a change that it makes, such as a new label, lasts until the next change.

Use operations to find a sandbox and read its current state, or to label it for later lookup. To create a sandbox, see [Sandboxes](../platform/sandboxes.md#create-sandboxes), and to change its state, see [Lifecycle](./lifecycle.md).

## Contents

- [List sandboxes](#list-sandboxes)
- [Search sandboxes](#search-sandboxes)
- [Get a sandbox](#get-a-sandbox)
- [Find sandboxes by name](#find-sandboxes-by-name)
- [Create an access token](#create-an-access-token)
- [Label sandboxes](#label-sandboxes)
- [Logs](#logs)
- [Metrics](#metrics)

## List sandboxes

List sandboxes to see the sandboxes of a project with their names and states. A paginated list returns a large collection in pages, and each page continues where the last one ended.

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

	page, err := client.List(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	for _, sandbox := range page.Items {
		fmt.Println(sandbox.ID(), sandbox.Name(), sandbox.State())
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cursor` | Continues from a previous page.<br />**Format:** the NextCursor of a previous page |
| `Limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Iterate over all sandboxes

Iterate over all sandboxes to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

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

	for sandbox, err := range client.ListAll(ctx, nil) {
		if err != nil {
			log.Fatal(err)
		}
		fmt.Println(sandbox.ID(), sandbox.Name(), sandbox.State())
	}
}
```

## Search sandboxes

Search sandboxes to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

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

	// Free text over name and image, or an exact sandbox id
	page, err := client.Search(ctx, &daytona.SearchSandboxesOptions{Q: "my-sandbox"})
	if err != nil {
		log.Fatal(err)
	}
	for _, sandbox := range page.Items {
		fmt.Println(sandbox.ID(), sandbox.Name(), sandbox.State())
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cursor` | Continues from a previous page.<br />**Format:** the NextCursor of a previous page with the same filters and sort |
| `Limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `Order` | Sets the sort order.<br />**Default:** `daytona.SortOrderDescending`<br />**Value:** `daytona.SortOrderAscending` or `daytona.SortOrderDescending` |
| `Persistent` | Filters by persistence.<br />**Format:** a pointer to a bool<br />**Value:** `true` for persistent sandboxes, `false` for ephemeral ones |
| `Q` | Matches free text against the name and image, or one sandbox ID exactly. |
| `Sort` | Sets the sort field.<br />**Default:** `daytona.SearchSortCreatedAt`<br />**Value:** `daytona.SearchSortCreatedAt`, `daytona.SearchSortUpdatedAt`, `daytona.SearchSortLastActivityAt`, `daytona.SearchSortName`, `daytona.SearchSortCores`, `daytona.SearchSortMemoryMiB`, or `daytona.SearchSortDiskMiB` |
| `States` | Filters by state.<br />**Format:** a non-empty list of states<br />**Value:** `daytona.SandboxStateQueued`, `daytona.SandboxStateCreating`, `daytona.SandboxStateStarting`, `daytona.SandboxStateStarted`, `daytona.SandboxStatePausing`, `daytona.SandboxStatePaused`, `daytona.SandboxStateStopping`, `daytona.SandboxStateStopped`, `daytona.SandboxStateDestroying`, `daytona.SandboxStateDestroyed`, or `daytona.SandboxStateError` |

### Iterate over search results

Iterate over search results to read every page of the results in one pass. Iteration over a paginated search reads one page after another until no page remains.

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

	// Follow every page of the search
	for sandbox, err := range client.SearchAll(ctx, &daytona.SearchSandboxesOptions{Q: "my-sandbox"}) {
		if err != nil {
			log.Fatal(err)
		}
		fmt.Println(sandbox.ID(), sandbox.Name(), sandbox.State())
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Q` | Matches free text against the name and image, or one sandbox ID exactly. |

## Get a sandbox

Get a sandbox by its ID to read its current state and settings. A get reads one resource by its identifier and changes nothing on the server.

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

	// Fetch the sandbox from the control plane
	sandbox, err := client.Get(ctx, "{sandboxId}", nil)
	if err != nil {
		log.Fatal(err)
	}
	info := sandbox.Info()
	fmt.Println(info.State, info.Resources.CPU, info.Resources.MemoryGiB, info.Resources.DiskGiB)

	// Store the sandbox data as JSON; it carries no URL or credential
	saved := sandbox.ToJSON() // {SandboxID: "...", Name: "...", State: "...", ...}

	// Later, get the sandbox again by its ID
	sandbox, err = client.Get(ctx, saved.SandboxID, nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the sandbox to get.<br />**Required**<br />**Format:** a sandbox ID |
| `ToolboxURL` | Sets the URL that the sandbox sends its toolbox requests and its credential to, in place of the [sandbox toolbox URL](../platform/sandboxes.md#toolbox). Pass only a URL you control.<br />**Default:** the sandbox toolbox URL<br />**Format:** an HTTP or HTTPS URL without a query or fragment that already holds the sandbox ID, or that holds `{sandboxId}` or `{sandbox_id}` in its path, which the SDK replaces with the sandbox ID |

### Refresh a sandbox

Refresh a sandbox to update a local object with the current data of the sandbox. A refresh replaces the fields that a client holds with the values the server holds now.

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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Re-read the sandbox from the control plane
	if err := sandbox.Refresh(ctx); err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.State(), sandbox.Info().Labels)
}
```

## Find sandboxes by name

Find sandboxes by name to look them up without their IDs. A name lookup returns every resource whose name matches exactly, because a name, unlike an ID, need not be unique.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the search match mode
3. Select **Name starts with**
4. Enter the sandbox name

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

	// Reuse a named sandbox, or create it when none exists
	found, err := client.FindByName(ctx, "my-sandbox", nil)
	if err != nil {
		log.Fatal(err)
	}
	var sandbox *daytona.Sandbox
	if len(found) > 0 {
		sandbox = found[0]
	} else {
		sandbox, err = client.Create(ctx, "", &daytona.CreateOptions{Name: "my-sandbox"})
		if err != nil {
			log.Fatal(err)
		}
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Matches the sandbox name exactly.<br />**Required** |
| `Region` | Limits the lookup to the sandboxes in this region or a region inside it.<br />**Default:** every region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization, or `"local"` for every region |

## Create an access token

Create an access token to give a person or program limited access to one sandbox. An access token is a short-lived credential that grants a fixed set of operations on one resource.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"time"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Grant file system and SSH access for 15 minutes
	token, err := sandbox.CreateAccessToken(ctx, &daytona.CreateAccessTokenOptions{
		Operations: []string{"toolbox:fs", "ssh"},
		TTL:        15 * time.Minute,
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(token.AccessToken, token.ExpiresAt)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Operations` | Sets the operations that the token grants.<br />**Default:** every operation that the API key can grant<br />**Value:** any of `toolbox`, `toolbox:exec`, `toolbox:fs`, `toolbox:git`, `desktop`, `ssh`, `sandbox:stop`, `sandbox:pause`, and `sandbox:delete`, or `[]string{}` for preview ports only |
| `Ports` | Sets the private preview ports that the token can reach.<br />**Default:** all ports<br />**Maximum:** 128 ports<br />**Format:** ports from `1` to `65535`, except the sandbox daemon ports 2280, 2281, and 22220<br />**Value:** `[]int{}` for no ports |
| `TTL` | Sets the token lifetime.<br />**Default:** `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a time.Duration in whole seconds |

## Label sandboxes

Label sandboxes to group them and find them again. Labels are key-value pairs that describe a resource, such as the team or run it belongs to.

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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Replace the full label set
	labels, err := sandbox.SetLabels(ctx, map[string]string{"team": "research"})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(labels)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `labels` | Replaces the labels of the sandbox, except the name label when the new set omits it.<br />**Required**<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each<br />**Value:** `nil` for no labels other than the name label |

## Logs

Logs are the text output that a program or operating system writes as it runs. They show what happened inside a sandbox after the fact.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Logs** tab
4. Open the **Serial console** tab

**CLI:**

```bash
# Serial console log of the sandbox
daytona sandbox logs {sandboxId}

# Keep printing new output until interrupted
daytona sandbox logs {sandboxId} --follow
```

| **Flag** | **Description** |
| --- | --- |
| `--entrypoint` | Reads the entrypoint log instead of the serial console log. |
| `--follow` | Polls for new log output until interrupted. |

**API:**

```bash
# Serial console log of the sandbox
curl 'https://api.daytona.com/sandboxes/{sandboxId}/console-logs' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## Metrics

Metrics are measurements of the resources in use at one moment, such as CPU and memory. They show whether a sandbox has spare capacity or is close to its limits.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Metrics** tab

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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	metrics, err := sandbox.Metrics(ctx)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(metrics.CPUUtilization, metrics.MemoryUsageBytes, metrics.DiskUsageBytes)
}
```
