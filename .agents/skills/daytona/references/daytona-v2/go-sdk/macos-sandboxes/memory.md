# macOS Memory (Go SDK)

The memory of macOS sandboxes.

Memory is the working storage that a processor reads and writes while programs run, and its contents are lost when the sandbox stops. A sandbox sees its share of the memory of its host as its own physical memory, sized in gibibytes.

Daytona gives each macOS sandbox memory of its own, where macOS and its apps hold their working data while it runs. Code inside the sandbox sees that memory as the physical memory of its Mac.

Use macOS memory to give a large build or a simulator the room it needs, or to fit more sandboxes on one reserved Mac. For the memory that each Mac has to share, see [Mac models](./mac-models.md).

| **Mac model** | **ID** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- | --- |
| **Apple M4** | `m4-10c-16g` | 16 GiB | 4 GiB | 16 GiB |
| **Apple M4** | `m4-10c-24g` | 12 GiB | 4 GiB | 24 GiB |
| **Apple M4 Pro** | `m4pro-12c-24g` | 12 GiB | 4 GiB | 24 GiB |
| **Apple M4 Pro** | `m4pro-12c-48g` | 24 GiB | 4 GiB | 48 GiB |
| **Apple M5 Pro** | `m5pro-15c-24g` | 12 GiB | 4 GiB | 24 GiB |
| **Apple M5 Pro** | `m5pro-15c-48g` | 24 GiB | 4 GiB | 48 GiB |
| **Apple M5 Pro** | `m5pro-18c-48g-512g` | 24 GiB | 4 GiB | 48 GiB |
| **Apple M6** | `m6-12c-32g` | 16 GiB | 4 GiB | 32 GiB |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Enter the **Memory**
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
		Resources: &daytona.MacOSResources{MemoryMiB: 12288}, // [!code highlight] [!code word:MemoryMiB:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the CPU cores, memory, and disk of the sandbox.<br />**Default:** the default resources of the Mac model |
| `Resources.MemoryMiB` | Sets the memory in MiB.<br />**Default:** the default resources of the Mac model<br />**Minimum:** `4096`<br />**Maximum:** the memory of the [Mac model](./mac-models.md) |

> **Notes:**
>
> - **Limits:** The sandboxes on one Mac hold at most the memory of its Mac model together.
> - **Effects:** The memory stays fixed until a [resize](../lifecycle.md#resize) of the stopped sandbox.
