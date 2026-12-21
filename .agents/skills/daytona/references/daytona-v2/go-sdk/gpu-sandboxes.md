# GPU Sandboxes (Go SDK)

Isolated virtual machines with GPUs for autonomous agents.

> **Note:**
>
> Full support for GPU sandboxes in Daytona v2 is coming soon.

GPU sandboxes are **Linux sandboxes with one or more dedicated GPUs**, each with its own files and a share of the hardware of its host. They let an agent or a program train and run models on GPUs without owning or managing a GPU server.

Daytona runs each GPU sandbox as a machine of its own, with dedicated GPUs of its host reserved for that one sandbox while it runs. Code inside it sees those GPUs and nothing of the host or other sandboxes.

Use GPU sandboxes to train and fine-tune models, or to run inference on them. For code that needs no GPU, use [Linux sandboxes](./linux-sandboxes.md) instead. Save a [checkpoint](./snapshots.md#checkpoint) of a long job to resume it in a new GPU sandbox.

## Use cases

Sandboxes are used wherever code must run in a real environment, but you cannot trust the code or you cannot afford for it to affect anything else. Use GPU sandboxes when the model, job, or task requires a GPU.

- **Self-improvement loops.** An agent trains a model, scores it, and trains it again. The sandbox gets one or more dedicated GPUs, reserved for that one sandbox while it runs. A checkpoint saves a long run together with its GPU memory, and a new GPU sandbox resumes it from that point.

- **Inference and fine-tuning.** A sandbox serves an open model, or fine-tunes one on fresh data. The GPU model decides how fast the sandbox runs and how large a model fits in its memory.

- **3D rendering.** Scenes from tools such as Blender render in parallel, one sandbox per shot. Each job creates its sandbox, renders, saves the output, and deletes it.

- **World simulation.** Physics and world models run next to the agent that uses them. The simulation runs isolated from the host and from other sandboxes, on GPUs that no other sandbox shares.

## Create a GPU sandbox

Create a GPU sandbox to run GPU work in a virtual machine with dedicated GPUs. A dedicated GPU belongs to one virtual machine while it runs, so no other machine shares its memory or its compute.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **GPU**
4. Select the image in **Source**
5. Click **Create Sandbox**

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

	sandbox, err := client.CreateGPU(ctx, "{imageId}", &daytona.CreateGPUOptions{ // [!code highlight] [!code word:client.CreateGPU:1]
		GPUType:  []daytona.GPUType{daytona.GPUTypeH100}, // [!code highlight]
		GPUCount: 1, // [!code highlight]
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
| `GPUType` | Sets the GPU types in order of preference.<br />**Default:** the platform's default type<br />**Format:** a list of type names, with gb10 never beside another type<br />**Value:** `daytona.GPUTypeGB10` for a whole NVIDIA DGX Spark, `daytona.GPUTypeH100` for an NVIDIA H100, or another type name that the platform offers |

> **Notes:**
>
> - **Prerequisites:** The organization must hold paid credits or have post-paid billing, since free credits do not cover GPU usage.
> - **Compatibility:** A GPU sandbox cannot be stopped or paused, so a lifecycle policy takes only the `delete` action.
> - **Effects:** The call returns when the sandbox runs or its wait of 60 seconds ends, so [check the sandbox state](./lifecycle.md#wait-for-state) before you use it.
