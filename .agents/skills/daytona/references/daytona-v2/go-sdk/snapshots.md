# Snapshots (Go SDK)

Captures of the memory and disk of a running sandbox that new sandboxes resume from.

Snapshots are saved copies of a sandbox at one point in time. A new sandbox starts from a snapshot instead of a clean install, so the setup that many sandboxes share runs only once.

Daytona saves a snapshot as a running sandbox frozen at one moment, apart from the sandbox it came from. A sandbox restored from it is a new sandbox whose processes and memory resume where they stopped. The snapshot belongs to the project and outlives its source sandbox.

Use snapshots to start sandboxes with a slow-loading program already running, or to branch several sandboxes from one state. To save only the filesystem of a sandbox, [capture an image](./images.md#capture-images) instead. A snapshot is taken only from a running sandbox.

| **Snapshots** | [**Linux**](./linux-sandboxes.md) | [**Windows**](../platform/windows-sandboxes.md) | [**macOS**](./macos-sandboxes.md) | [**GPU**](../platform/gpu-sandboxes.md) |
| --- | --- | --- | --- | --- |
| [**Image capture**](./images.md#capture-images) | ✓ | ✓ | ✓ | ✗ |
| [**Full snapshot**](#full-snapshot) | ✓ | ✗ | ✗ | ✗ |
| [**Checkpoint**](#checkpoint) | ✗ | ✗ | ✗ | ✓ |

## Contents

- [Use cases](#use-cases)
- [Create snapshots](#create-snapshots)
- [Create sandboxes from snapshots](#create-sandboxes-from-snapshots)
- [Operations](#operations)
- [Permissions](#permissions)

## Use cases

Snapshots let a new sandbox resume a running state without booting and repeating its setup.

- **Checkpoints of running work.** A full snapshot saves the memory and disk of a running sandbox. A restore resumes the captured processes instead of starting them again. The capture runs in the background, and the source sandbox keeps running if the capture fails.

- **Fast starts for slow-booting programs.** A full snapshot taken after a server, a kernel, or a model has loaded restores with that program already running. New sandboxes skip the load time. The program must run in a Linux sandbox that is persistent, restored from a memory snapshot, or created from an image that was not captured from a sandbox.

- **Evaluation and reinforcement learning (RL).** Each test case or episode resumes from the same snapshot. Results do not depend on another run. Every restored sandbox keeps the CPU, memory, and disk of the source, so each run gets the same resources.

- **Long GPU jobs.** A checkpoint saves a GPU job together with its GPU memory. A new GPU sandbox resumes the job from the point it was saved. The checkpoint restores on any GPU host in the region that meets the restore requirements.

- **Parallel attempts from one state.** Several sandboxes restore from the same snapshot, and each continues on its own. An agent tries several approaches from one point without repeating the setup. The snapshot cannot be deleted while a sandbox restored from it exists.

## Create snapshots

Create a snapshot to copy the memory and disk of a running sandbox at one point in time. The copy holds the processes and files the sandbox needs to continue from there.

### Full snapshot

A full snapshot is a saved copy of both the memory and the disk of a running sandbox. A restore from it resumes the captured processes instead of starting them again, so a program that has loaded stays loaded.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Snapshot**
4. Enter the name in **Snapshot name**
5. Click **Create snapshot**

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

	// A sandbox created from the default image can be captured
	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	snapshot, err := sandbox.CreateSnapshot(ctx, "my-snapshot")
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(snapshot.ID, snapshot.Kind, snapshot.Status)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the snapshot name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search |

### Checkpoint

A checkpoint is a saved copy of a running GPU workload together with its GPU memory. It freezes the processes on the CPU and the GPU at one moment, so a long job continues from that moment instead of from the start. A failure or a stop then costs only the work done since the last checkpoint.

A checkpoint of a GPU sandbox is a capture that records the resources of its source, and a restore gets exactly those resources, never a resized set. The checkpoint belongs to the region of its source and restores only in a new GPU sandbox there, on a host whose GPUs and driver match it.

Create a checkpoint during a long GPU job, then resume the job in a new [GPU sandbox](../platform/gpu-sandboxes.md) from that point, since deleting a GPU sandbox discards its filesystem. The request is the same as for a [full snapshot](#full-snapshot), sent for a GPU sandbox. A GPU sandbox with volumes attached cannot be checkpointed.

## Create sandboxes from snapshots

Create sandboxes from a snapshot to load the captured memory and disk into new sandboxes, which continue from the captured point. One snapshot can create many sandboxes, and each starts from an identical copy of the captured state.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select the snapshot in **Source**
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

	_, err = client.CreateFromSnapshot(ctx, "my-snapshot", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `snapshot` | Sets the snapshot to restore from.<br />**Required**<br />**Format:** a snapshot name or ID |
| `CreateTimeout` | Sets how long the sandbox has to reach running before it is deleted.<br />**Default:** 1 hour<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a time.Duration in whole seconds<br />**Value:** `daytona.WaitForever` for the maximum |
| `IdempotencyKey` | Makes a retried create return the same sandbox.<br />**Default:** a key derived from Name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII |
| `Labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each |
| `LifecyclePolicy` | Sets the timeouts of the sandbox.<br />**Format:** Timeout and OnTimeout, IdleExpiry and OnIdleTimeout, and WakeOnRequest |
| `Name` | Sets the display name of the sandbox.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix such as sbx_ or img_ |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"` |
| `Region` | Sets the region of the sandbox.<br />**Default:** the snapshot's home region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |
| `Wait` | Sets how long the call waits for the sandbox to start.<br />**Default:** `time.Minute`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

## Operations

Operations on snapshots are the reads and deletes made on captures that already exist. They act on each capture apart from the sandbox it came from.

### List snapshots

List snapshots to see the snapshots in a project and the status of each. A paginated list returns a large collection in pages, and each page continues where the previous one ended.

**Snapshot fields:**

| **Field**          | **Description**                                                                                                                            |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `id`           | Snapshot ID.                                                                                                                               |
| `name`         | Unique name within the project. Used for restore.                                                                                          |
| `class`        | `linux`. The SDKs name it `sandbox_class` in Python and `sandboxClass` in TypeScript.                                         |
| `kind`         | `full` for Linux, or `checkpoint` for GPU.                                                                                             |
| `status`       | `pending`, `building`, `ready`, or `failed`.                                                                                               |
| `sandbox_id`   | The ID of the source sandbox. It stays after the source sandbox is deleted, and becomes `null` once Daytona purges the record of the deleted sandbox. |
| `region_id`    | Home region. The SDKs name it `region`.                                                                                                    |
| `region_ids`   | The home region, followed by every other region that holds a copy of the snapshot. The SDKs name it `available_in` in Python and `availableIn` in TypeScript. |
| `bytes`        | Always `null`, because the size of the captured disk is not returned.                                                                      |
| `memory_bytes` | Size of the captured memory in bytes, set when a `full` snapshot is `ready` and `null` for a `checkpoint` snapshot. The SDKs name it `memoryBytes` in TypeScript. |
| `error`        | Failure reason when `status` is `failed`.                                                                                                  |
| `created_at`   | Time the snapshot was created.                                                                                                             |
| `updated_at`   | Time of the last change to the snapshot.                                                                                                   |
| `cursor`       | Resumes the list after this snapshot when passed as `cursor`. The API and the CLI return it only in a list.                                 |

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

	page, err := client.Snapshots().List(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	for _, snapshot := range page.Items {
		fmt.Println(snapshot.Name, snapshot.Kind, snapshot.Status)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cursor` | Continues from a previous page.<br />**Format:** the NextCursor of the previous page |
| `Limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `Name` | Filters by exact snapshot name. |
| `SandboxID` | Filters by the sandbox the snapshots were captured from.<br />**Format:** a sandbox ID |

##### Iterate over all snapshots

Iterate over all snapshots to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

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

	for snapshot, err := range client.Snapshots().ListAll(ctx, nil) {
		if err != nil {
			log.Fatal(err)
		}
		fmt.Println(snapshot.Name, snapshot.Kind, snapshot.Status)
	}
}
```

### Get a snapshot

Get a snapshot to read the current state of one snapshot. A get reads one resource by its identifier and changes nothing on the server.

1. Go to [Daytona Snapshots ↗](https://app.daytona.com/dashboard/snapshots)
2. Click the snapshot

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

	snapshot, err := client.Snapshots().Get(ctx, "{snapshotId}", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(snapshot.Kind, snapshot.Status)
	if snapshot.MemoryBytes != nil {
		fmt.Println(*snapshot.MemoryBytes)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the snapshot to get.<br />**Required**<br />**Format:** a snapshot ID, or a snapshot name other than search |
| `Wait` | Holds the Get() request until the snapshot is ready or failed.<br />**Default:** `false` |

### Delete snapshots

Delete a snapshot to remove a captured state that is no longer restored. Deletion removes a resource permanently, together with the data stored only in it.

1. Go to [Daytona Snapshots ↗](https://app.daytona.com/dashboard/snapshots)
2. Open the actions menu of the snapshot
3. Click **Delete**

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

	err = client.Snapshots().Delete(ctx, "{snapshotId}")
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the snapshot to delete.<br />**Required**<br />**Format:** a snapshot name or ID |

## Permissions

Snapshots are scoped to a project. Three permissions govern access to them, and you can grant each one to an [organization role](./organizations.md#roles) or to an [API key](./api-keys.md).

Creating a sandbox from a snapshot requires the permission to create sandboxes, and creating a snapshot of a sandbox requires the permission to write sandboxes as well as snapshots. The [audit logs](./audit-logs.md) record snapshot creates and deletes.

| **Permission**         | **Grants**             |
| ---------------------- | ---------------------- |
| **`read:snapshots`**   | List and get snapshots |
| **`write:snapshots`**  | Create snapshots       |
| **`delete:snapshots`** | Delete snapshots       |
