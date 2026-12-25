# Linux CPU Types (Go SDK)

The processor models that Linux sandboxes run on.

CPU types are the processor models that the hosts of sandboxes are built with. Models of the same architecture run the same base instructions but differ in speed and in optional instructions, which some programs need.

Daytona runs each Linux sandbox on a host built with one CPU type, whose processors run all the code in the sandbox. The CPU type decides which instructions that code can use and how fast it runs them.

Use Linux CPU types when a program needs instructions or speed that only some processor models have. To choose by instruction set alone, see [Linux CPU architectures](./cpu-architectures.md). A matching type runs a program with the instructions it was built for.

| **CPU type**                                                       | **ID**          | **CPU architecture** |
| ------------------------------------------------------------------ | --------------- | -------------------- |
| [**AMD Zen 3**](#amd-zen-3)                                        | `zen3`          | amd64                |
| [**AMD Zen 4**](#amd-zen-4)                                        | `zen4`          | amd64                |
| [**AMD Zen 5**](#amd-zen-5)                                        | `zen5`          | amd64                |
| [**AMD Zen 5c**](#amd-zen-5c)                                      | `zen5c`         | amd64                |
| [**AWS Graviton3**](#aws-graviton3)                                | `graviton3`     | arm64                |
| [**AWS Graviton4**](#aws-graviton4)                                | `graviton4`     | arm64                |
| [**Graviton**](#graviton)                                          | `graviton`      | arm64                |
| [**Intel Granite Rapids**](#intel-granite-rapids)                  | `graniterapids` | amd64                |
| [**Intel Ice Lake**](#intel-ice-lake)                              | `icelake`       | amd64                |
| [**Intel Sapphire/Emerald Rapids**](#intel-sapphireemerald-rapids) | `rapids`        | amd64                |

## Contents

- [List CPU types](#list-cpu-types)
- [AMD Zen 3](#amd-zen-3)
- [AMD Zen 4](#amd-zen-4)
- [AMD Zen 5](#amd-zen-5)
- [AMD Zen 5c](#amd-zen-5c)
- [Graviton](#graviton)
- [AWS Graviton3](#aws-graviton3)
- [AWS Graviton4](#aws-graviton4)
- [Intel Ice Lake](#intel-ice-lake)
- [Intel Sapphire/Emerald Rapids](#intel-sapphireemerald-rapids)
- [Intel Granite Rapids](#intel-granite-rapids)

## List CPU types

List CPU types to see which processor models a region can run a sandbox on. A CPU catalog names each processor model with its architecture and the locations whose hosts have it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Open the **CPU type** list

**CLI:**

```bash
# List CPU types
daytona cpu-type list

# Check CPU type availability in a region
daytona cpu-type list --region us-east-ash-1
```

| **Flag** | **Description** |
| --- | --- |
| `--region` | Checks availability in one region.<br />**Value:** `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu-central-fra-1`, or the ID of a [BYOC region](../bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** With --region, the AVAILABLE column shows `exact` or `fallback` for a CPU type that a sandbox in the region can request, and `-` otherwise. Under the table, the list shows the default CPU architecture and CPU type of each region.

**API:**

```bash
# List CPU types
curl 'https://api.daytona.com/cpu-catalog' \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Check CPU type availability in a region
curl 'https://api.daytona.com/cpu-catalog?region_ids=us-east-ash-1' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `region_ids` | Sets the regions to check availability in.<br />**Default:** every region that the endpoint serves<br />**Maximum:** 64 region IDs<br />**Format:** a comma-separated list of region IDs<br />**Value:** `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu-central-fra-1`, or the ID of a [BYOC region](../bring-your-own-compute.md) of the organization |

> **Notes:**
>
> - **Effects:** The response lists, for each CPU type, the regions where a sandbox can request it. The response also holds the default CPU architecture and CPU type of each region.

## AMD Zen 3

AMD Zen 3 is a CPU type that a Linux sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Select the CPU type in **CPU type**
5. Click **Create Sandbox**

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

	// [!code word:zen3:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "zen3"}) // [!code highlight] [!code word:CPUType:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Value:** `zen3`<br />**Only with:** CPUArch unset or set to the CPU architecture of the CPU type |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture. A create with a CPU type works only in a region where the CPU type is available, and any other region refuses the create.

## AMD Zen 4

AMD Zen 4 is a CPU type that a Linux sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Select the CPU type in **CPU type**
5. Click **Create Sandbox**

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

	// [!code word:zen4:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "zen4"}) // [!code highlight] [!code word:CPUType:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Value:** `zen4`<br />**Only with:** CPUArch unset or set to the CPU architecture of the CPU type |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture. A create with a CPU type works only in a region where the CPU type is available, and any other region refuses the create.

## AMD Zen 5

AMD Zen 5 is a CPU type that a Linux sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Select the CPU type in **CPU type**
5. Click **Create Sandbox**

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

	// [!code word:zen5:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "zen5"}) // [!code highlight] [!code word:CPUType:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Value:** `zen5`<br />**Only with:** CPUArch unset or set to the CPU architecture of the CPU type |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture. A create with a CPU type works only in a region where the CPU type is available, and any other region refuses the create.

## AMD Zen 5c

AMD Zen 5c is a CPU type that a Linux sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Select the CPU type in **CPU type**
5. Click **Create Sandbox**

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

	// [!code word:zen5c:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "zen5c"}) // [!code highlight] [!code word:CPUType:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Value:** `zen5c`<br />**Only with:** CPUArch unset or set to the CPU architecture of the CPU type |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture. A create with a CPU type works only in a region where the CPU type is available, and any other region refuses the create.

## Graviton

Graviton is a CPU type that a Linux sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Select the CPU type in **CPU type**
5. Click **Create Sandbox**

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

	// [!code word:graviton:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "graviton"}) // [!code highlight] [!code word:CPUType:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Value:** `graviton`<br />**Only with:** CPUArch unset or set to the CPU architecture of the CPU type |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture. A create with a CPU type works only in a region where the CPU type is available, and any other region refuses the create.

## AWS Graviton3

AWS Graviton3 is a CPU type that a Linux sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Select the CPU type in **CPU type**
5. Click **Create Sandbox**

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

	// [!code word:graviton3:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "graviton3"}) // [!code highlight] [!code word:CPUType:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Value:** `graviton3`<br />**Only with:** CPUArch unset or set to the CPU architecture of the CPU type |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture. A create with a CPU type works only in a region where the CPU type is available, and any other region refuses the create.

## AWS Graviton4

AWS Graviton4 is a CPU type that a Linux sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Select the CPU type in **CPU type**
5. Click **Create Sandbox**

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

	// [!code word:graviton4:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "graviton4"}) // [!code highlight] [!code word:CPUType:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Value:** `graviton4`<br />**Only with:** CPUArch unset or set to the CPU architecture of the CPU type |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture. A create with a CPU type works only in a region where the CPU type is available, and any other region refuses the create.

## Intel Ice Lake

Intel Ice Lake is a CPU type that a Linux sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Select the CPU type in **CPU type**
5. Click **Create Sandbox**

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

	// [!code word:icelake:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "icelake"}) // [!code highlight] [!code word:CPUType:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Value:** `icelake`<br />**Only with:** CPUArch unset or set to the CPU architecture of the CPU type |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture. A create with a CPU type works only in a region where the CPU type is available, and any other region refuses the create.

## Intel Sapphire/Emerald Rapids

Intel Sapphire/Emerald Rapids is a CPU type that a Linux sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Select the CPU type in **CPU type**
5. Click **Create Sandbox**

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

	// [!code word:rapids:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "rapids"}) // [!code highlight] [!code word:CPUType:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Value:** `rapids`<br />**Only with:** CPUArch unset or set to the CPU architecture of the CPU type |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture. A create with a CPU type works only in a region where the CPU type is available, and any other region refuses the create.

## Intel Granite Rapids

Intel Granite Rapids is a CPU type that a Linux sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Select the CPU type in **CPU type**
5. Click **Create Sandbox**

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

	// [!code word:graniterapids:1]
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "graniterapids"}) // [!code highlight] [!code word:CPUType:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Value:** `graniterapids`<br />**Only with:** CPUArch unset or set to the CPU architecture of the CPU type |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture. A create with a CPU type works only in a region where the CPU type is available, and any other region refuses the create.
