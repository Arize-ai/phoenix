# Linux Memory (Go SDK)

The memory guarantee and limit of Linux sandboxes.

Memory is the working storage that a processor reads and writes while programs run, and its contents are lost when the machine stops. A virtual machine sees its share of the memory of its host as its own physical memory, sized in gibibytes.

Daytona gives each Linux sandbox memory of its own, which its programs and their data share while it runs. Code inside the sandbox sees that memory as the physical memory of its machine.

Use Linux memory to fit a sandbox to the programs and data that its work holds at once. Size its cores together with its memory on [Linux CPU cores](./cpu-cores.md). A sandbox with enough memory runs its work without running out of room for its data.

| **Linux** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **Memory guarantee** | 1 GiB | 0.5 GiB | The memory limit |
| **Memory limit** | [Limits](../limits.md#sandbox-limits) | 0.25 GiB | [Limits](../limits.md#sandbox-limits) |

## Contents

- [Memory guarantee](#memory-guarantee)
- [Memory limit](#memory-limit)
- [Fixed memory](#fixed-memory)

## Memory guarantee

A memory guarantee is the memory reserved for a virtual machine, which it always gets whatever other machines on its host use.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter the **Memory request**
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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		Resources: &daytona.Resources{MemoryMiB: 4096}, // [!code highlight] [!code word:MemoryMiB:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `Resources.MemoryMiB` | Sets the guaranteed memory in MiB.<br />**Default:** `1024`<br />**Minimum:** `512`<br />**Maximum:** the memory limit, or 8 GiB per core of the CPU limit when that is smaller |

> **Notes:**
>
> - **Effects:** The CPU guarantee is raised to at least one core per 8 GiB of guaranteed memory.

## Memory limit

A memory limit is the most memory that a virtual machine can use, even when its host has memory to spare.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Enter the **Max memory**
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

	memoryMax := int64(8192)
	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		Resources: &daytona.Resources{MemoryMaxMiB: &memoryMax}, // [!code highlight] [!code word:MemoryMaxMiB:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `Resources.MemoryMaxMiB` | Sets the memory limit in MiB.<br />**Default:** the [sandbox limit](../limits.md#sandbox-limits)<br />**Minimum:** `256`, or `512` with Resources.MemoryMiB<br />**Maximum:** the [sandbox limit](../limits.md#sandbox-limits) |

> **Notes:**
>
> - **Effects:** Memory starts near the guarantee and grows on demand up to the limit, so `free` shows the memory present now, not the limit.

## Fixed memory

Fixed memory is a size whose guarantee and limit are equal, so a virtual machine always has the same amount of memory.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter 4096 in the **Memory request** field
4. Open the **Advanced** section
5. Enter 4096 in the **Max memory** field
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

	memoryMax := int64(4096)
	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		// [!code word:MemoryMaxMiB:1]
		Resources: &daytona.Resources{MemoryMiB: 4096, MemoryMaxMiB: &memoryMax}, // [!code highlight] [!code word:MemoryMiB:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `Resources.MemoryMiB` | Sets the guaranteed memory in MiB.<br />**Default:** `1024`<br />**Minimum:** `512`<br />**Maximum:** the memory limit, or 8 GiB per core of the CPU limit when that is smaller |
| `Resources.MemoryMaxMiB` | Sets the memory limit in MiB.<br />**Default:** the [sandbox limit](../limits.md#sandbox-limits)<br />**Minimum:** `256`, or `512` with Resources.MemoryMiB<br />**Maximum:** the [sandbox limit](../limits.md#sandbox-limits) |
