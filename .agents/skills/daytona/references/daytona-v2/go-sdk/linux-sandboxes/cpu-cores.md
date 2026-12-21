# Linux CPU Cores (Go SDK)

The CPU guarantee and limit of Linux sandboxes.

A CPU core is one processing unit of a processor, which runs its own stream of instructions. With simultaneous multithreading, a core runs two threads at once, and a virtual machine sees each thread as a virtual CPU, or vCPU. Cloud platforms size and bill virtual machines in cores or in vCPUs.

Daytona gives each Linux sandbox processor cores of its own, which its programs share to run their instructions while it runs. Code inside the sandbox sees those cores as the processors of its machine, and every process in it runs on them.

Use Linux CPU cores to give a sandbox the compute that its work needs, such as a parallel build or a model that runs on the CPU. Size its memory together with its cores on [Linux memory](./memory.md). Cores sized to the work let its processes run side by side instead of waiting for each other.

| **Linux** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **CPU guarantee** | 0.5 cores | 0.125 cores | The CPU limit |
| **CPU limit** | 16 cores | 0.5 cores | [Limits](../limits.md#sandbox-limits) |

## Contents

- [CPU guarantee](#cpu-guarantee)
- [CPU limit](#cpu-limit)
- [Fixed CPU](#fixed-cpu)

## CPU guarantee

A CPU guarantee is the share of processor cores reserved for a virtual machine, which it always gets whatever other machines on its host use.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter the **CPU request**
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
		Resources: &daytona.Resources{CPU: 2}, // [!code highlight] [!code word:CPU:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `Resources.CPU` | Sets the guaranteed CPU in cores.<br />**Default:** one core per 8 GiB of guaranteed memory, at least `0.5`<br />**Minimum:** `0.125`, or one core per 8 GiB of guaranteed memory when that is larger<br />**Maximum:** the CPU limit |

## CPU limit

A CPU limit is the most processor cores that a virtual machine can use, even when its host has cores to spare.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Enter the **Max cores**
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

	cpuMax := 4.0
	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		Resources: &daytona.Resources{CPUMax: &cpuMax}, // [!code highlight] [!code word:CPUMax:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `Resources.CPUMax` | Sets the CPU limit in cores.<br />**Default:** `16`, or the CPU guarantee rounded up to a multiple of `0.5` when that is larger<br />**Minimum:** `0.5`, or one core per 8 GiB of guaranteed memory when that is larger<br />**Maximum:** the [sandbox limit](../limits.md#sandbox-limits)<br />**Format:** a multiple of `0.5` |

> **Notes:**
>
> - **Effects:** The sandbox boots with two vCPUs per core of the CPU limit, so `nproc` reports two times the cores of the CPU limit, not of the guarantee.

## Fixed CPU

Fixed CPU is a size whose guarantee and limit are equal, so a virtual machine always runs on the same number of cores.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter 2 in the **CPU request** field
4. Open the **Advanced** section
5. Enter 2 in the **Max cores** field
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

	cpuMax := 2.0
	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		// [!code word:CPU\::1]
		Resources: &daytona.Resources{CPU: 2, CPUMax: &cpuMax}, // [!code highlight] [!code word:CPUMax:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `Resources.CPU` | Sets the guaranteed CPU in cores.<br />**Default:** one core per 8 GiB of guaranteed memory, at least `0.5`<br />**Minimum:** `0.125`, or one core per 8 GiB of guaranteed memory when that is larger<br />**Maximum:** the CPU limit |
| `Resources.CPUMax` | Sets the CPU limit in cores.<br />**Default:** `16`, or the CPU guarantee rounded up to a multiple of `0.5` when that is larger<br />**Minimum:** `0.5`, or one core per 8 GiB of guaranteed memory when that is larger<br />**Maximum:** the [sandbox limit](../limits.md#sandbox-limits)<br />**Format:** a multiple of `0.5` |

> **Notes:**
>
> - **Effects:** The sandbox boots with two vCPUs per core of the CPU limit, so `nproc` reports two times the cores of the CPU limit, not of the guarantee.
