# Regions (Go SDK)

Geographic locations where sandboxes run.

Regions are geographic or logical areas in which sandboxes run. The region of a sandbox sets the physical distance between the sandbox and its users and data, and with it the latency between them. The region also sets where data is stored and processed.

Daytona runs every sandbox in a **region**. Regions nest, so a broad region covers narrower ones. A sandbox created in a broad region runs in one of the narrower regions inside it.

Use a region to place sandboxes close to their users and data, or to keep data in one jurisdiction. To run sandboxes on your own hosts, use a [bring-your-own-compute](./bring-your-own-compute.md) region instead.

| **Region**                                                                   | **ID**             | **Multiplier** |
| ---------------------------------------------------------------------------- | ------------------ | -------------- |
| **Earth**                                                                    | `earth`            | 1.0×           |
| `├─` **United States**       | `us`               | 1.15×          |
| `│  ├─` **US East**          | `us-east`          | 1.75×          |
| `│  │  ├─` **Ashburn**       | `us-east-ash-1`    | 2.0×           |
| `│  │  ├─` **Boston**        | `us-east-bos-1`    | 2.0×           |
| `│  │  ├─` **N. Virginia**   | `us-east-iad-1`    | 2.0×           |
| `│  │  ├─` **N. Virginia 2** | `us-east-iad-2`    | 2.0×           |
| `│  │  └─` **Wharton**       | `us-east-wha-1`    | 2.0×           |
| `│  └─` **US West**          | `us-west`          |                |
| `│     └─` **Fremont 2**     | `us-west-fre-2`    | 2.0×           |
| `└─` **Europe**              | `eu`               | 1.15×          |
| `   └─` **EU Central**       | `eu-central`       | 1.75×          |
| `      └─` **Frankfurt**     | `eu-central-fra-1` | 2.0×           |

## Contents

- [Use cases](#use-cases)
- [Create sandboxes in a region](#create-sandboxes-in-a-region)
- [Operations](#operations)
- [Permissions](#permissions)

## Use cases

Regions are chosen when the place where a sandbox runs matters for its users, its data, or its price.

- **Low latency for users.** A sandbox that serves users or agents in one area runs in a region close to them. The region sets the physical distance between the sandbox and its users, and with it the latency.

- **Data residency.** Data that must stay in one jurisdiction is processed in a sandbox in a region there. The region sets where the data of the sandbox is stored and processed.

- **Location-independent work.** Work that does not depend on where it runs goes to the broadest region. A broad region leaves the choice of location to the platform.

- **Your own hosts.** An organization runs sandboxes on its own hosts in a bring-your-own-compute (BYOC) region.

## Create sandboxes in a region

Create sandboxes in a region to run them in a chosen geographic area. Placement is the choice of the host that a new sandbox starts and runs on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select the region in **Region**
4. Click **Create Sandbox**

### Earth

Earth is the broadest region, with every other region inside it.

**main.go:**

```go
package main

import (
	"context"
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

	// Create a sandbox anywhere in Earth
	// [!code word:earth:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "earth"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-wha-1`, `us-west-fre-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The sandbox runs in one narrower region inside Earth, and its region ID names that region, not `earth`.

### United States

The United States is a country region inside Earth, with US East inside it.

**main.go:**

```go
package main

import (
	"context"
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

	// Create a sandbox anywhere in the United States
	// [!code word:us:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-wha-1`, `us-west-fre-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The sandbox runs in one narrower region inside the United States, and its region ID names that region, not `us`.

### US East

US East is the region of the eastern United States, with its city regions inside it.

**main.go:**

```go
package main

import (
	"context"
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

	// Create a sandbox anywhere in US East
	// [!code word:us-east:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us-east"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-wha-1`, `us-west-fre-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The sandbox runs in one narrower region inside US East, and its region ID names that region, not `us-east`.

### Ashburn

Ashburn is a city region in Virginia, inside US East.

**main.go:**

```go
package main

import (
	"context"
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

	// Create a sandbox in Ashburn
	// [!code word:us-east-ash-1:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us-east-ash-1"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-wha-1`, `us-west-fre-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

### Boston

Boston is a city region in Massachusetts, inside US East.

**main.go:**

```go
package main

import (
	"context"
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

	// Create a sandbox in Boston
	// [!code word:us-east-bos-1:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us-east-bos-1"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-wha-1`, `us-west-fre-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

### N. Virginia

N. Virginia is a city region in northern Virginia, inside US East.

**main.go:**

```go
package main

import (
	"context"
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

	// Create a sandbox in N. Virginia
	// [!code word:us-east-iad-1:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us-east-iad-1"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-wha-1`, `us-west-fre-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

### N. Virginia 2

N. Virginia 2 is a second city region in northern Virginia, inside US East.

**main.go:**

```go
package main

import (
	"context"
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

	// Create a sandbox in N. Virginia 2
	// [!code word:us-east-iad-2:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us-east-iad-2"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-wha-1`, `us-west-fre-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

### Europe

Europe is a continent region inside Earth, with EU Central inside it.

**main.go:**

```go
package main

import (
	"context"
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

	// Create a sandbox anywhere in Europe
	// [!code word:eu:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "eu"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-wha-1`, `us-west-fre-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The sandbox runs in one narrower region inside Europe, and its region ID names that region, not `eu`.

### EU Central

EU Central is the region of central Europe, with Frankfurt inside it.

**main.go:**

```go
package main

import (
	"context"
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

	// Create a sandbox anywhere in EU Central
	// [!code word:eu-central:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "eu-central"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-wha-1`, `us-west-fre-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The sandbox runs in one narrower region inside EU Central, and its region ID names that region, not `eu-central`.

### Frankfurt

Frankfurt is a city region in Germany, inside EU Central.

**main.go:**

```go
package main

import (
	"context"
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

	// Create a sandbox in Frankfurt
	// [!code word:eu-central-fra-1:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "eu-central-fra-1"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-wha-1`, `us-west-fre-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

## Operations

Operations on regions are reads of the locations that a platform offers. A client reads them to choose where a sandbox runs and what it costs there.

### List regions

List regions to see every region that a create request can name. A region list is a catalog of the locations where a sandbox can run, together with the structure that groups them.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Region** list

**CLI:**

```bash
# Regions available to the organization, as NAME, ID, PRICE MULTIPLIER, and AVAILABLE columns
daytona region list

# Print each region with its parent_region_ids as JSON
daytona region list --output json
```

> **Notes:**
>
> - **Effects:** The AVAILABLE column is `false` for a region that a create request cannot name. The `(default)` mark shows the region that a create naming no region goes to, when the project or organization sets one.

**API:**

```bash
# Regions available to the organization of the API key
curl 'https://api.daytona.com/regions' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

> **Notes:**
>
> - **Effects:** The response sets available to `false` on a region that a create request cannot name. Its default_region_id and default_region_pinned show the default region and whether a create that names no region goes there.

### List region price multipliers

List region price multipliers to see what a sandbox costs in each region. A price multiplier is a factor that a base price is multiplied by to give the price in one location.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Region** list

**CLI:**

```bash
# The PRICE MULTIPLIER column of the region list
daytona region list
```

> **Notes:**
>
> - **Prerequisites:** The CLI must be signed in through the browser or a device code with `daytona login`. With an API key, the PRICE MULTIPLIER column shows `-`.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/region-multipliers' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Prerequisites:** The credential must be a user token or an organization API key, since a project API key cannot read price multipliers.

## Permissions

Listing regions needs no permission, and any API key of the organization can list them. The organization permissions to read, write, and delete regions govern only the organization's [BYOC regions](./bring-your-own-compute.md#permissions). Reading price multipliers uses an organization permission, which you can grant through an [organization role](./organizations.md#roles) or an [organization API key](./api-keys.md#organization-api-keys).

Creating a sandbox in a region requires the permission to write sandboxes in its project.

| **Permission**        | **Grants**                       |
| --------------------- | -------------------------------- |
| **`read:billing`**    | List region price multipliers    |
| **`write:sandboxes`** | Create sandboxes in a region     |
