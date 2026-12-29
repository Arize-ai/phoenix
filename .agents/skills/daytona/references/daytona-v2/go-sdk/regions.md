# Regions (Go SDK)

Geographic locations where sandboxes run.

Regions are geographic or logical areas in which sandboxes run. The region of a sandbox sets the physical distance between the sandbox and its users and data, and with it the latency between them.

Daytona runs every sandbox in a **region**. Regions nest, so a broad region covers narrower ones. A sandbox created in a broad region runs in one of the narrower regions inside it.

Use a region to place sandboxes close to their users and data. To run sandboxes on your own hosts, use [bring your own compute](./bring-your-own-compute.md).

| **Region**                                                                   | **ID**             | **Multiplier** |
| ---------------------------------------------------------------------------- | ------------------ | -------------- |
| **Earth**                                                                    | `earth`            | 1.0×           |
| `├─` **United States**       | `us`               | 1.15×          |
| `│  ├─` **US East**          | `us-east`          | 1.75×          |
| `│  │  ├─` **Ashburn**       | `us-east-ash-1`    | 2.0×           |
| `│  │  ├─` **Birmingham**    | `us-east-bhm-1`    | 2.0×           |
| `│  │  ├─` **Boston**        | `us-east-bos-1`    | 2.0×           |
| `│  │  ├─` **N. Virginia**   | `us-east-iad-1`    | 2.0×           |
| `│  │  ├─` **N. Virginia 2** | `us-east-iad-2`    | 2.0×           |
| `│  │  ├─` **Richmond**      | `us-east-ric-1`    | 2.0×           |
| `│  │  └─` **Wharton**       | `us-east-wha-1`    | 2.0×           |
| `│  └─` **US West**          | `us-west`          |                |
| `│     ├─` **Fremont 2**     | `us-west-fre-2`    | 2.0×           |
| `│     └─` **Santa Clara**   | `us-west-scl-2`    | 2.0×           |
| `└─` **Europe**              | `eu`               | 1.15×          |
| `   └─` **EU Central**       | `eu-central`       | 1.75×          |
| `      ├─` **Frankfurt**     | `eu-central-fra-1` | 2.0×           |
| `      ├─` **Prague**        | `eu-central-prg-1` | 2.0×           |
| `      └─` **Dublin**        | `eu-west-dub-1`    | 2.0×           |

## Contents

- [Earth](#earth)
- [Operations](#operations)
- [Permissions](#permissions)

## Earth

Earth is the broadest region, with every other region inside it.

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
	// [!code word:earth:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "earth"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The sandbox runs in one narrower region inside Earth, and its region ID names that region, not `earth`.

### United States

The United States is a country region inside Earth, with US East and US West inside it.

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
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The sandbox runs in one narrower region inside the United States, and its region ID names that region, not `us`.

#### US East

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
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The sandbox runs in one narrower region inside US East, and its region ID names that region, not `us-east`.

##### Ashburn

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
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

##### Birmingham

Birmingham is a city region in Alabama, inside US East.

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

	// Create a sandbox in Birmingham
	// [!code word:us-east-bhm-1:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us-east-bhm-1"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

##### Boston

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
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

##### N. Virginia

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
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

##### N. Virginia 2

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
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

##### Richmond

Richmond is a city region in Virginia, inside US East.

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

	// Create a sandbox in Richmond
	// [!code word:us-east-ric-1:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us-east-ric-1"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

##### Wharton

Wharton is a city region inside US East.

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

	// Create a sandbox in Wharton
	// [!code word:us-east-wha-1:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us-east-wha-1"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

#### US West

US West is the region of the western United States, with its city regions inside it.

##### Fremont 2

Fremont 2 is a city region in California, inside US West.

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

	// Create a sandbox in Fremont 2
	// [!code word:us-west-fre-2:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us-west-fre-2"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

##### Santa Clara

Santa Clara is a city region in California, inside US West.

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

	// Create a sandbox in Santa Clara
	// [!code word:us-west-scl-2:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "us-west-scl-2"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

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
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The sandbox runs in one narrower region inside Europe, and its region ID names that region, not `eu`.

#### EU Central

EU Central is the region of central Europe, with its city regions inside it.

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
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The sandbox runs in one narrower region inside EU Central, and its region ID names that region, not `eu-central`.

##### Frankfurt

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
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

##### Prague

Prague is a city region in the Czech Republic, inside EU Central, with Macs for macOS sandboxes.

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

	// Create a macOS sandbox in Prague
	// [!code word:eu-central-prg-1:1]
	_, err = client.CreateMacOS(ctx, "base-macos", &daytona.CreateMacOSOptions{Region: "eu-central-prg-1"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the macOS image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `Region` | Sets the region.<br />**Default:** the region of the named reservation, otherwise the only region with Macs, otherwise the project's or organization's default region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |

> **Notes:**
>
> - **Compatibility:** A create lands in Prague only when it names `eu-central-prg-1`, never through a broader region such as `eu` or `eu-central`.
> - **Effects:** A [reservation](./macos-sandboxes/reservations.md#reserve-a-mac) in Prague that names no model reserves an `m6-12c-32g` Mac.

##### Dublin

Dublin is a city region in Ireland, inside EU Central.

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

	// Create a sandbox in Dublin
	// [!code word:eu-west-dub-1:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "eu-west-dub-1"}) // [!code highlight] [!code word:Region:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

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
