# GPU Types (Go SDK)

The GPU models that GPU sandboxes run on.

GPU types are the models of GPU that the hosts of sandboxes are built with. A type decides how fast a sandbox runs GPU work, such as training and inference, and how large a model fits in the memory of its GPUs.

Daytona gives each GPU sandbox a GPU type, which names the model of every card that its code runs on. Code inside the sandbox sees those cards as the GPUs of its own machine.

Use GPU types to choose the GPU that a model fits on, by its memory and its speed. For the CPU side of the host, see [GPU CPU cores](./cpu-cores.md). A type matched to the model holds its weights in GPU memory and runs it at the speed that the work needs.

| **Vendor** | **GPU type**    |
| ---------- | --------------- |
| **NVIDIA** | H100            |
| **NVIDIA** | GB10            |
| **NVIDIA** | H200            |
| **NVIDIA** | B200            |
| **NVIDIA** | B300            |
| **NVIDIA** | RTX PRO 6000    |
| **NVIDIA** | RTX 5090        |
| **NVIDIA** | RTX 4090        |
| **NVIDIA** | L40S            |
| **AMD**    | Instinct MI355X |

## Contents

- [NVIDIA H100](#nvidia-h100)
- [NVIDIA GB10](#nvidia-gb10)
- [NVIDIA H200](#nvidia-h200)
- [NVIDIA B200](#nvidia-b200)
- [NVIDIA B300](#nvidia-b300)
- [NVIDIA RTX PRO 6000](#nvidia-rtx-pro-6000)
- [NVIDIA RTX 5090](#nvidia-rtx-5090)
- [NVIDIA RTX 4090](#nvidia-rtx-4090)
- [NVIDIA L40S](#nvidia-l40s)
- [AMD Instinct MI355X](#amd-instinct-mi355x)

## NVIDIA H100

The NVIDIA H100 is a GPU type that a GPU sandbox can be created on.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	sandbox, err := client.CreateGPU(ctx, "{imageId}", &daytona.CreateGPUOptions{ // [!code highlight]
		GPUType:  []daytona.GPUType{daytona.GPUTypeH100}, // [!code highlight] [!code word:GPUTypeH100:1]
		GPUCount: 2, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `GPUCount` | Sets the number of GPUs, each a whole card that no other sandbox uses.<br />**Default:** `1`<br />**Minimum:** `1`<br />**Maximum:** `8`, or `1` with gb10 |
| `GPUType` | Sets the GPU types in order of preference.<br />**Default:** the platform's default type<br />**Format:** a list of type names, with gb10 never beside another type<br />**Value:** `daytona.GPUTypeH100` |

> **Notes:**
>
> - **Compatibility:** An image [captured](../images.md#capture-images) from an arm64 sandbox cannot boot on an H100.

## NVIDIA GB10

The NVIDIA GB10 is the GPU type of the NVIDIA DGX Spark, which a GPU sandbox can be created on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **GPU**
4. Select the image in **Source**
5. Select **DGX Spark (gb10)** in the **GPU type** field
6. Click **Create Sandbox**

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	sandbox, err := client.CreateGPU(ctx, "{imageId}", &daytona.CreateGPUOptions{ // [!code highlight]
		GPUType: []daytona.GPUType{daytona.GPUTypeGB10}, // [!code highlight] [!code word:GPUTypeGB10:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `GPUType` | Sets the GPU types in order of preference.<br />**Default:** the platform's default type<br />**Format:** a list of type names, with gb10 never beside another type<br />**Value:** `daytona.GPUTypeGB10` |

> **Notes:**
>
> - **Prerequisites:** The image must be [pulled](../images.md#pull-images) from a registry.
> - **Compatibility:** A gb10 sandbox cannot take environment variables, secrets, a default user, forwarded ports, or volumes. It runs on arm64, so the image must hold an arm64 build.

## NVIDIA H200

The NVIDIA H200 is a GPU type that a GPU sandbox can be created on.

## NVIDIA B200

The NVIDIA B200 is a GPU type that a GPU sandbox can be created on.

## NVIDIA B300

The NVIDIA B300 is a GPU type that a GPU sandbox can be created on.

## NVIDIA RTX PRO 6000

The NVIDIA RTX PRO 6000 is a GPU type that a GPU sandbox can be created on.

## NVIDIA RTX 5090

The NVIDIA RTX 5090 is a GPU type that a GPU sandbox can be created on.

## NVIDIA RTX 4090

The NVIDIA RTX 4090 is a GPU type that a GPU sandbox can be created on.

## NVIDIA L40S

The NVIDIA L40S is a GPU type that a GPU sandbox can be created on.

## AMD Instinct MI355X

The AMD Instinct MI355X is a GPU type that a GPU sandbox can be created on.
