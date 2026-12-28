# macOS CPU Cores (Go SDK)

The CPU cores of macOS sandboxes.

A CPU core is one processing unit of a processor, which runs its own stream of instructions. With simultaneous multithreading, a core runs two threads at once, and a sandbox sees each thread as a virtual CPU, or vCPU. Cloud platforms size and bill sandboxes in cores or in vCPUs.

Daytona gives each macOS sandbox CPU cores of its own, on which the threads of its programs run side by side. Code inside the sandbox sees those cores as the processors of its own Mac.

Use macOS CPU cores to give a build or a test suite the processors it needs, or to fit more sandboxes on one reserved Mac. The cores to share come from the [Mac model](./mac-models.md) of the reservation. Cores sized to the work run its jobs side by side.

| **Mac model** | **ID** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- | --- |
| **Apple M4** | `m4-10c-16g` | 10 cores | 4 cores | 10 cores |
| **Apple M4** | `m4-10c-24g` | 5 cores | 4 cores | 10 cores |
| **Apple M4 Pro** | `m4pro-12c-24g` | 6 cores | 4 cores | 12 cores |
| **Apple M4 Pro** | `m4pro-12c-48g` | 6 cores | 4 cores | 12 cores |
| **Apple M5 Pro** | `m5pro-15c-24g` | 7 cores | 4 cores | 15 cores |
| **Apple M5 Pro** | `m5pro-15c-48g` | 7 cores | 4 cores | 15 cores |
| **Apple M5 Pro** | `m5pro-18c-48g-512g` | 9 cores | 4 cores | 18 cores |
| **Apple M6** | `m6-12c-32g` | 6 cores | 4 cores | 12 cores |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Enter the **Cores**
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

	_, err = client.CreateMacOS(ctx, "base-macos", &daytona.CreateMacOSOptions{ // [!code highlight]
		Region:    "us-east-bos-1", // [!code highlight]
		Resources: &daytona.MacOSResources{CPU: 6}, // [!code highlight] [!code word:CPU:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the CPU cores, memory, and disk of the sandbox.<br />**Default:** the default resources of the Mac model |
| `Resources.CPU` | Sets the number of CPU cores.<br />**Default:** the default resources of the Mac model<br />**Minimum:** `4`<br />**Maximum:** the cores of the [Mac model](./mac-models.md) |

> **Notes:**
>
> - **Limits:** The sandboxes on one Mac hold at most the cores of its Mac model together.
> - **Effects:** A core is one CPU of the Mac, because Apple silicon has no simultaneous multithreading. The cores stay fixed until a [resize](../lifecycle.md#resize) of the stopped sandbox.
