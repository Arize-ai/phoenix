# GPU Memory (Go SDK)

The memory of GPU sandboxes.

Memory is the working storage that a processor reads and writes while programs run, and its contents are lost when the machine stops. A virtual machine sees its share of the memory of its host as its own physical memory, sized in gibibytes.

Daytona gives each GPU sandbox memory of its own, which its programs and their data share while it runs. Code inside the sandbox sees that memory as the physical memory of its machine.

Use GPU memory to hold the datasets and model weights that a job loads before it moves them to its GPUs. For the memory on the cards, see [GPU types](./gpu-types.md). Enough memory lets a job keep its whole working set ready for the GPUs.

| **GPU** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **Memory guarantee** | 192 GiB | 2 GiB per GPU | 192 GiB per GPU |
| **Memory limit** | The memory guarantee | The memory guarantee | The memory guarantee |

## Memory guarantee

A memory guarantee is the memory reserved for a virtual machine, which it always gets whatever other machines on its host use.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **GPU**
4. Select the image in **Source**
5. Enter the **Memory request**
6. Click **Create Sandbox**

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

	_, err = client.CreateGPU(ctx, "{imageId}", &daytona.CreateGPUOptions{ // [!code highlight]
		Resources: &daytona.Resources{MemoryMiB: 65536}, // [!code highlight] [!code word:MemoryMiB:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `Resources.MemoryMiB` | Sets the guaranteed memory in MiB.<br />**Default:** `196608`, or the [Linux default](../linux-sandboxes/memory.md) with gb10<br />**Minimum:** `2048` per GPU, or `512` with gb10<br />**Maximum:** `196608` per GPU, or the [sandbox limit](../limits.md#sandbox-limits) with gb10 |

> **Notes:**
>
> - **Effects:** Except with gb10, the sandbox holds all of its memory from boot, so programs inside see the whole memory guarantee.
