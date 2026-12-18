# GPU CPU Cores (Go SDK)

The CPU guarantee and limit of GPU sandboxes.

A CPU core is one processing unit of a processor, which runs its own stream of instructions. With simultaneous multithreading, a core runs two threads at once, and a virtual machine sees each thread as a virtual CPU, or vCPU. Cloud platforms size and bill virtual machines in cores or in vCPUs.

Daytona gives each GPU sandbox CPU cores of its own, which run every program in the sandbox and keep its GPUs fed with work. Code inside the sandbox sees those cores as the processors of its machine.

Use GPU CPU cores to give the CPU work around a GPU job, such as loading and preparing data, the cores it needs. Size its memory together with its cores on [GPU memory](./memory.md). Cores sized to the job let its data loading keep pace with its GPUs.

| **GPU** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **CPU guarantee** | 8 cores | 0.125 cores | The CPU limit |
| **CPU limit** | 8 cores per GPU | 0.5 cores | 8 cores per GPU |

## Contents

- [CPU guarantee](#cpu-guarantee)
- [CPU limit](#cpu-limit)
- [Fixed CPU](#fixed-cpu)

## CPU guarantee

A CPU guarantee is the share of processor cores reserved for a virtual machine, which it always gets whatever other machines on its host use.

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
		Resources: &daytona.Resources{CPU: 4}, // [!code highlight] [!code word:CPU:1]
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
| `Resources.CPU` | Sets the guaranteed CPU in cores.<br />**Default:** `8`, or the memory-dependent [Linux default](../linux-sandboxes/cpu-cores.md) with gb10<br />**Minimum:** `0.125`, or the memory-dependent [Linux minimum](../linux-sandboxes/cpu-cores.md) with gb10<br />**Maximum:** the CPU limit |

> **Notes:**
>
> - **Effects:** Except with gb10, the sandbox boots with two vCPUs per core of its CPU limit, so tools that count CPUs see the limit, not the guarantee.

## CPU limit

A CPU limit is the most processor cores that a virtual machine can use, even when its host has cores to spare.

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

	cpuMax := 4.0
	_, err = client.CreateGPU(ctx, "{imageId}", &daytona.CreateGPUOptions{ // [!code highlight]
		Resources: &daytona.Resources{CPUMax: &cpuMax}, // [!code highlight] [!code word:CPUMax:1]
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
| `Resources.CPUMax` | Sets the CPU limit in cores.<br />**Default:** `8` per GPU, or the memory-dependent [Linux default](../linux-sandboxes/cpu-cores.md) with gb10<br />**Minimum:** `0.5`, or the memory-dependent [Linux minimum](../linux-sandboxes/cpu-cores.md) with gb10<br />**Maximum:** `8` per GPU, or the [sandbox limit](../limits.md#sandbox-limits) with gb10<br />**Format:** a multiple of `0.5` |

> **Notes:**
>
> - **Effects:** Except with gb10, the sandbox boots with two vCPUs per core of its CPU limit, so tools that count CPUs see the limit, not the guarantee.

## Fixed CPU

Fixed CPU is a size whose guarantee and limit are equal, so a virtual machine always runs on the same number of cores.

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

	cpuMax := 4.0
	_, err = client.CreateGPU(ctx, "{imageId}", &daytona.CreateGPUOptions{ // [!code highlight]
		// [!code word:CPU\::1]
		Resources: &daytona.Resources{CPU: 4, CPUMax: &cpuMax}, // [!code highlight] [!code word:CPUMax:1]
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
| `Resources.CPU` | Sets the guaranteed CPU in cores.<br />**Default:** `8`, or the memory-dependent [Linux default](../linux-sandboxes/cpu-cores.md) with gb10<br />**Minimum:** `0.125`, or the memory-dependent [Linux minimum](../linux-sandboxes/cpu-cores.md) with gb10<br />**Maximum:** the CPU limit |
| `Resources.CPUMax` | Sets the CPU limit in cores.<br />**Default:** `8` per GPU, or the memory-dependent [Linux default](../linux-sandboxes/cpu-cores.md) with gb10<br />**Minimum:** `0.5`, or the memory-dependent [Linux minimum](../linux-sandboxes/cpu-cores.md) with gb10<br />**Maximum:** `8` per GPU, or the [sandbox limit](../limits.md#sandbox-limits) with gb10<br />**Format:** a multiple of `0.5` |
