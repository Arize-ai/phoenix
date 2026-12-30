# GPU Types (Go SDK)

The GPU models that GPU sandboxes run on.

GPU types are the models of GPU that the hosts of sandboxes are built with. A type decides how fast a sandbox runs GPU work, such as training and inference, and how large a model fits in the memory of its GPUs.

Daytona gives each GPU sandbox a GPU type, which names the model of every card that its code runs on. Code inside the sandbox sees those cards as the GPUs of its own machine.

Use GPU types to choose the GPU that a model fits on, by its memory and its speed. For the CPU side of the host, see [GPU CPU cores](./cpu-cores.md). A type matched to the model holds its weights in GPU memory and runs it at the speed that the work needs.

| **Model**                                | **Vendor** |
| ---------------------------------------- | ---------- |
| [**GB10 (DGX Spark)**](#nvidia-gb10)     | NVIDIA     |
| [**RTX 4090**](#nvidia-rtx-4090)         | NVIDIA     |
| [**RTX 5090**](#nvidia-rtx-5090)         | NVIDIA     |
| [**L40S**](#nvidia-l40s)                 | NVIDIA     |
| [**RTX PRO 6000**](#nvidia-rtx-pro-6000) | NVIDIA     |
| [**H100**](#nvidia-h100)                 | NVIDIA     |
| [**H200**](#nvidia-h200)                 | NVIDIA     |
| [**B200**](#nvidia-b200)                 | NVIDIA     |
| [**B300**](#nvidia-b300)                 | NVIDIA     |
| [**MI355X**](#amd-mi355x)                | AMD        |

## Contents

- [List GPU types](#list-gpu-types)
- [NVIDIA GB10](#nvidia-gb10)
- [NVIDIA RTX 4090](#nvidia-rtx-4090)
- [NVIDIA RTX 5090](#nvidia-rtx-5090)
- [NVIDIA L40S](#nvidia-l40s)
- [NVIDIA RTX PRO 6000](#nvidia-rtx-pro-6000)
- [NVIDIA H100](#nvidia-h100)
- [NVIDIA H200](#nvidia-h200)
- [AMD MI355X](#amd-mi355x)
- [NVIDIA B200](#nvidia-b200)
- [NVIDIA B300](#nvidia-b300)

## List GPU types

List GPU types to see which GPU models a region has and how many GPUs of each a sandbox can use. A GPU catalog names each model with its memory and the locations whose hosts have it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **GPU**
4. Open the **GPU type** list

**API:**

```bash
curl 'https://api.daytona.com/gpu-catalog?region_ids={regionId}' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `region_ids` | Limits the catalog to a list of regions.<br />**Default:** every region<br />**Maximum:** 64 regions<br />**Format:** region IDs separated by commas<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](../bring-your-own-compute.md) of the organization |

**Response:**

```json
{
  "regions": [
    {
      "id": "{regionId}",
      "parent_region_ids": ["{parentRegionId}"],
      "automatic_placement": true,
      "gpu_status": "reported",
      "observed_at": "2026-09-01T00:00:00Z",
      "gpu_types": [
        {
          "id": "h100",
          "name": "NVIDIA H100",
          "vram_mib": 81559,
          "max_accepted": 8,
          "accepted_counts": [1, 2, 4, 8],
          "max_free": 2,
          "free_counts": [1, 2]
        }
      ]
    }
  ]
}
```

| **Response field** | **Description** |
| --- | --- |
| `regions[].id` | The ID of the region. |
| `regions[].parent_region_ids` | The IDs of the regions that contain the region, outermost first. |
| `regions[].automatic_placement` | Flag that is `true` when a sandbox can start in the region without naming it. |
| `regions[].gpu_status` | The age of the GPU figures of the region.<br />**Value:** `reported` for recent figures, `stale` for old figures, or `unreported` for none |
| `regions[].observed_at` | The time of the figures.<br />**Optional**<br />**Format:** an RFC 3339 timestamp |
| `regions[].gpu_types[].id` | The GPU type, as a create request names it. |
| `regions[].gpu_types[].name` | The display name of the GPU type. |
| `regions[].gpu_types[].vram_mib` | The memory of one GPU in MiB.<br />**Optional** |
| `regions[].gpu_types[].max_accepted` | The largest number of GPUs that a sandbox can request. |
| `regions[].gpu_types[].accepted_counts` | Every number of GPUs that a sandbox can request.<br />**Format:** a list |
| `regions[].gpu_types[].max_free` | The largest number of GPUs that a sandbox with default resources could recently start with.<br />**Optional** |
| `regions[].gpu_types[].free_counts` | Every number of GPUs that a sandbox with default resources could recently start with.<br />**Optional**<br />**Format:** a list |

> **Notes:**
>
> - **Effects:** The free counts are a recent observation and reserve no GPU. They are `null` unless gpu_status is `reported`.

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
> - **Prerequisites:** The image must be [pulled](../images.md#pull-images) from a registry, without a CPU architecture set.
> - **Compatibility:** A gb10 sandbox cannot take environment variables, secrets, a default user, forwarded ports, or volumes. It runs on arm64, so the image must hold an arm64 build.

## NVIDIA RTX 4090

The NVIDIA RTX 4090 is a GPU type that a GPU sandbox can be created on.

## NVIDIA RTX 5090

The NVIDIA RTX 5090 is a GPU type that a GPU sandbox can be created on.

## NVIDIA L40S

The NVIDIA L40S is a GPU type that a GPU sandbox can be created on.

## NVIDIA RTX PRO 6000

The NVIDIA RTX PRO 6000 is a GPU type that a GPU sandbox can be created on.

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

## NVIDIA H200

The NVIDIA H200 is a GPU type that a GPU sandbox can be created on.

## AMD MI355X

The AMD MI355X is a GPU type that a GPU sandbox can be created on.

## NVIDIA B200

The NVIDIA B200 is a GPU type that a GPU sandbox can be created on.

## NVIDIA B300

The NVIDIA B300 is a GPU type that a GPU sandbox can be created on.
