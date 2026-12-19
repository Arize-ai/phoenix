# Regions (Go SDK)

Geographic locations where sandboxes run.

Regions are geographic or logical areas in which sandboxes run. The region of a sandbox sets the physical distance between the sandbox and its users and data, and with it the latency between them. The region also sets where data is stored and processed.

Daytona runs every sandbox in a **region** and places it on available capacity within that region. Regions nest, so a broad region such as Earth covers the narrower regions inside it. A sandbox created in a broad region runs in one of the narrower regions that accept automatic placement, and a region that does not accept it runs only the sandboxes that name it.

Use a region to place sandboxes close to their users and data, and to set the price multiplier that a sandbox is billed at. Choose the region when you create a sandbox, and read the regions an organization can use before you choose.

| **Region** | **ID** | **Multiplier** |
| --- | --- | --- |
| **Earth** | `earth` | 1.0× |
| `├─` **United States** | `us` | 1.15× |
| `│  └─` **US East** | `us-east` | 1.75× |
| `│     ├─` **Ashburn** | `us-east-ash-1` | 2.0× |
| `│     ├─` **Boston** | `us-east-bos-1` | 2.0× |
| `│     ├─` **N. Virginia** | `us-east-iad-1` | 2.0× |
| `│     └─` **N. Virginia 2** | `us-east-iad-2` | 2.0× |
| `└─` **Europe** | `eu` | 1.15× |
| `   └─` **EU Central** | `eu-central` | 1.75× |
| `      └─` **Frankfurt** | `eu-central-fra-1` | 2.0× |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select the region in **Region**
4. Click **Create Sandbox**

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
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "earth"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `earth`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

## Operations

Operations on regions are reads of the locations that a platform offers. A client reads them to choose where a sandbox runs and what it costs there.

### List regions

List regions to see every region that a create request can name. A region list is a catalog of the locations where a sandbox can run, together with the structure that groups them.

**CLI:**

```bash
# Regions available to the organization, as NAME, ID, PRICE MULTIPLIER, and AVAILABLE columns
daytona region list

# Print each region with its parent_region_ids as JSON
daytona region list --output json
```

**API:**

```bash
# Regions available to the organization of the API key
curl 'https://api.daytona.com/regions' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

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

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/region-multipliers' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```
