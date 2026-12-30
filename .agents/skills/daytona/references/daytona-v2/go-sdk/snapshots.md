# Snapshots (Go SDK)

Captures of the sandbox's memory and disk that new sandboxes resume from.

Snapshots are saved copies of a sandbox at one point in time. A new sandbox starts from a snapshot instead of a clean install, so the setup that many sandboxes share runs only once.

Daytona saves a snapshot as a running sandbox frozen at one moment, apart from the sandbox it came from. A sandbox restored from it is a new sandbox whose processes and memory resume where they stopped. The snapshot belongs to the project rather than to its source sandbox.

Use snapshots to start sandboxes with a slow-loading program already running, or to branch several sandboxes from one state. To save only the filesystem of a sandbox, [capture an image](./images.md#capture-images) instead. Each sandbox started this way picks up the work at the moment of the capture.

| **Snapshots** | **Linux** | **Windows** | **macOS** | **GPU** |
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

- **Checkpoints of running work.** A full snapshot saves running work, and a restore continues it.

- **Fast starts for slow-booting programs.** A full snapshot taken after a server, a kernel, or a model has loaded restores with that program already running. New sandboxes skip the load time.

- **Evaluation and reinforcement learning (RL).** Each test case or episode resumes from the same snapshot. Results do not depend on another run.

- **Long GPU jobs.** A checkpoint saves a GPU job together with its GPU memory. A new GPU sandbox resumes the job from the point it was saved.

- **Parallel attempts from one state.** Several sandboxes restore from the same snapshot, and each continues on its own. An agent tries several approaches from one point without repeating the setup.

## Create snapshots

Create a snapshot to copy the memory and disk of a running sandbox at one point in time. Raw credentials in files or memory can enter that capture. Prefer [project secrets](./secrets.md#use-a-secret-in-a-sandbox) for supported outbound HTTPS credentials. Restores reattach captured secrets subject to that page's permissions and capture status.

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

	snapshot, err := sandbox.CreateSnapshot(ctx, "my-snapshot") // [!code highlight] [!code word:CreateSnapshot:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(snapshot.ID, snapshot.Kind, snapshot.Status)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the snapshot name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, not the name search, and unique among the image and snapshot names of the project |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be running.
> - **Compatibility:** A full snapshot works only for a sandbox that is persistent, restored from a memory snapshot, or created from an image that was not captured from a sandbox. A sandbox with a volume attached cannot be snapshotted.
> - **Limits:** The snapshot lasts until it is deleted, also after its source sandbox is deleted, and does not expire when unused.

### Checkpoint

A checkpoint is a saved copy of a running GPU workload together with its GPU memory. It freezes the processes on the CPU and the GPU at one moment, so a long job continues from that moment instead of from the start. A failure then costs only the work done since the last checkpoint.

A checkpoint of a sandbox is a capture of the whole running workload, the memory of its GPUs included. A sandbox restored from it is a new sandbox whose job resumes at the captured moment. The checkpoint belongs to the project and to the region of its source sandbox.

Create a checkpoint during a long GPU job, then resume the job in a new sandbox from that point. Take it with the same request as a [full snapshot](#full-snapshot). The GPU time that the job has already used is then never spent twice.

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

	_, err = client.CreateFromSnapshot(ctx, "my-snapshot", nil) // [!code highlight] [!code word:CreateFromSnapshot:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `snapshot` | Sets the snapshot to restore from.<br />**Required**<br />**Format:** a snapshot name or ID |
| `CreateTimeout` | Sets how long the sandbox has to be placed and reach running before the create fails.<br />**Default:** `24*time.Hour` on a deployment that keeps timed-out creates, otherwise `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a time.Duration in whole seconds<br />**Value:** `daytona.WaitForever` for the maximum |
| `IdempotencyKey` | Makes a retried create return the same sandbox until the sandbox is deleted.<br />**Default:** a key derived from Name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |
| `Labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each |
| `LifecyclePolicy` | Sets the timeouts of the sandbox. |
| `LifecyclePolicy.Timeout` | Sets the wall-clock lifetime of the sandbox.<br />**Default:** the project's lifecycle default, otherwise `5*time.Minute`, lowered to the organization's maximum<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a time.Duration in whole seconds |
| `LifecyclePolicy.OnTimeout` | Sets the action when the timeout elapses.<br />**Default:** the project's lifecycle default when Timeout is not set, otherwise `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionPause` when the source sandbox of the snapshot was persistent<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` or `daytona.LifecycleActionPause` when the source sandbox of the snapshot was persistent |
| `LifecyclePolicy.IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoTimeout` for no idle timeout<br />**Only with:** LifecyclePolicy.OnIdleTimeout |
| `LifecyclePolicy.OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` or `daytona.LifecycleActionPause` when the source sandbox of the snapshot was persistent<br />**Only with:** LifecyclePolicy.IdleExpiry, or a project idle timeout |
| `LifecyclePolicy.WakeOnRequest` | Starts or resumes the sandbox when an authenticated toolbox, SSH, or private-preview request arrives.<br />**Default:** the project's lifecycle default when the source sandbox of the snapshot was persistent, otherwise `false`<br />**Format:** a pointer to a bool<br />**Only with:** a snapshot of a persistent sandbox |
| `Name` | Sets the display name of the sandbox.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb- |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"` |
| `Region` | Sets the region of the sandbox.<br />**Default:** the snapshot's home region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |
| `Wait` | Sets how long the call waits for the sandbox to start.<br />**Default:** `time.Minute`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The snapshot must be ready.
> - **Compatibility:** A checkpoint restores only in a new sandbox in its region, on a host with the same GPU model, GPU count, and driver version.
> - **Effects:** The sandbox gets the CPU, memory, and disk of the source sandbox, and is persistent only when the source sandbox was.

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
| `kind`         | `full` or `checkpoint`.                                                                                             |
| `status`       | `pending`, `building`, `ready`, or `failed`.                                                                                               |
| `sandbox_id`   | The ID of the source sandbox. It stays after the source sandbox is deleted, and becomes `null` once Daytona purges the record of the deleted sandbox. |
| `region_id`    | Home region. The SDKs name it `region`.                                                                                                    |
| `region_ids`   | The home region, followed by every other region that holds a copy of the snapshot. The SDKs name it `available_in` in Python and `availableIn` in TypeScript. |
| `bytes`        | Always `null`. The size of the captured disk is in `disk_bytes`.                                                                      |
| `memory_bytes` | Size of the captured memory in bytes, set when a `full` snapshot is `ready` and `null` for a `checkpoint` snapshot. The SDKs name it `memoryBytes` in TypeScript. |
| `disk_bytes`   | Size of the captured disk data in bytes, set when a `full` snapshot is `ready`, and `null` for a `checkpoint` snapshot or when no disk data was measured. |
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

	page, err := client.Snapshots().List(ctx, nil) // [!code highlight] [!code word:Snapshots().List:1]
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

	for snapshot, err := range client.Snapshots().ListAll(ctx, nil) { // [!code highlight] [!code word:Snapshots().ListAll:1]
		if err != nil {
			log.Fatal(err)
		}
		fmt.Println(snapshot.Name, snapshot.Kind, snapshot.Status)
	}
}
```

### Search snapshots

Search snapshots to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

1. Go to [Daytona Snapshots ↗](https://app.daytona.com/dashboard/snapshots)
2. Enter the query in the search field

**API:**

```bash
# Free text over the snapshot name, or an exact snapshot ID
curl 'https://api.daytona.com/snapshots/search?q=my-snapshot' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `class` | Filters by the sandbox class of the snapshot.<br />**Format:** a comma-separated list<br />**Value:** `linux`, `windows`, or `gpu` |
| `created_end_at` | Filters by creation time, exclusive upper bound.<br />**Format:** an RFC 3339 time |
| `created_start_at` | Filters by creation time, inclusive lower bound.<br />**Format:** an RFC 3339 time |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of a previous page with the same filters and sort |
| `kind` | Filters by snapshot kind.<br />**Format:** a comma-separated list<br />**Value:** `full` |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `name` | Filters by an exact snapshot name. |
| `name_prefix` | Filters by the start of the snapshot name, case-sensitive. |
| `order` | Sets the sort order.<br />**Default:** `"desc"`<br />**Value:** `asc` or `desc` |
| `q` | Matches free text against any part of the name, ignoring letter case, or one snapshot ID exactly. |
| `region_ids` | Filters by home region, and a broader region such as `earth` matches every region inside it.<br />**Default:** every region<br />**Format:** a comma-separated list of region IDs<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |
| `sandbox_id` | Filters by the sandbox that the snapshot was captured from.<br />**Format:** a sandbox ID |
| `sort` | Sets the sort field.<br />**Default:** `"created_at"`<br />**Value:** `created_at`, `updated_at`, `name`, or `bytes` |
| `status` | Filters by capture status.<br />**Format:** a comma-separated list<br />**Value:** `pending`, `building`, `ready`, or `failed` |
| `updated_end_at` | Filters by last-modified time, exclusive upper bound.<br />**Format:** an RFC 3339 time |
| `updated_start_at` | Filters by last-modified time, inclusive lower bound.<br />**Format:** an RFC 3339 time |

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

	snapshot, err := client.Snapshots().Get(ctx, "{snapshotId}", nil) // [!code highlight] [!code word:Snapshots().Get:1]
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

	err = client.Snapshots().Delete(ctx, "{snapshotId}") // [!code highlight] [!code word:Snapshots().Delete:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the snapshot to delete.<br />**Required**<br />**Format:** a snapshot name or ID |

> **Notes:**
>
> - **Prerequisites:** Every sandbox created from the snapshot must be deleted first.

## Permissions

Snapshots are scoped to a project. Three permissions govern access to them, and you can grant each one to an [organization role](./organizations.md#roles) or to an [API key](./api-keys.md).

Creating a sandbox from a snapshot requires the permission to create sandboxes, and creating a snapshot of a sandbox requires the permission to write sandboxes as well as snapshots. The [audit logs](./audit-logs.md) record snapshot creates and deletes.

| **Permission**         | **Grants**             |
| ---------------------- | ---------------------- |
| **`read:snapshots`**   | List and get snapshots |
| **`write:snapshots`**  | Create snapshots       |
| **`delete:snapshots`** | Delete snapshots       |
