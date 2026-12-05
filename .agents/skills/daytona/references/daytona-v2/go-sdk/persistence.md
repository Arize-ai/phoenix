# Persistence (Go SDK)

Keeping sandbox state beyond the life of a sandbox.

Persistence is how long the state of a sandbox lasts: the files on its disk, and the processes and data in its memory. State that persists outlives the events that would otherwise discard it.

Sandboxes are ephemeral by default. The writable filesystem of a sandbox exists only while the sandbox does, and deleting a sandbox discards its filesystem, memory, and processes. Persistence carries the files, installed tools, and running state of a sandbox over to the next one.

Keep state beyond a sandbox by capturing it as an [image](./images.md#capture-images) or a [snapshot](./snapshots.md#create-snapshots), or by writing it to external storage, such as a [volume](./volumes.md). Snapshots here save memory and disk, and macOS sandboxes have none. A [persistent sandbox](#persistent-sandboxes) also keeps its disk across stop and start.

| **Layer**            | **What is preserved**                          | **Methods**                                                                     |
| -------------------- | ---------------------------------------------- | ------------------------------------------------------------------------------- |
| **Filesystem**       | Files, packages, repositories, build artifacts | [**Image capture**](./images.md#capture-images)                          |
| **Memory**           | Processes, states, in-sandbox connections      | [**Snapshots**](./snapshots.md#create-snapshots)                         |
| **External storage** | Data that outlives any single sandbox          | [**Volumes**](./volumes.md)                                              |

| **Persistence** | [**Linux**](./linux-sandboxes.md) | [**Windows**](../platform/windows-sandboxes.md) | [**macOS**](./macos-sandboxes.md) | [**GPU**](../platform/gpu-sandboxes.md) |
| --- | --- | --- | --- | --- |
| [**Ephemeral**](#ephemeral-sandboxes) | ✓ | ✓ | ✓ | ✓ |
| [**Persistent**](#persistent-sandboxes) | ✓ | ✓ | ✓ | ✗ |
| **Filesystem persistence** | ✓ | ✓ | ✓ | ✗ |
| **Memory persistence** | ✓ | ✗ | ✓ | ✗ |

## Contents

- [Use cases](#use-cases)
- [Ephemeral sandboxes](#ephemeral-sandboxes)
- [Persistent sandboxes](#persistent-sandboxes)
- [Filesystem persistence](#filesystem-persistence)
- [Memory persistence](#memory-persistence)
- [Persistence beyond a sandbox](#persistence-beyond-a-sandbox)
- [Retention and lifecycle](#retention-and-lifecycle)

## Use cases

Persistence is used when the state of a sandbox must survive past the sandbox itself.

- **Prepared environments.** An image capture keeps installed packages, repositories, and configuration. New sandboxes start from the image with nothing to reinstall or rebuild. Capture works on a stopped persistent macOS sandbox and on a running Linux or Windows sandbox, which keeps running during the capture.

- **Runs from a known state.** A snapshot copies a configured sandbox, so several runs or every agent in a fleet start from the same state. A restored sandbox continues with its processes still running. A snapshot restores in its home region, or, where Daytona has enabled cross-region restore, in another region if the source sandbox was not persistent.

- **Servers that resume without a restart.** A snapshot taken after a server starts keeps the server in memory. A restored sandbox continues with the server already running, instead of starting it again after a clean boot. The restored sandbox gets a fresh IP and port mappings, and connections to hosts outside the sandbox do not continue.

- **Results that outlive the sandbox.** A sandbox writes its output to storage outside the sandbox, such as your own object storage, and the data stays after the sandbox is deleted. Data on a volume also stays, and a later sandbox can attach the same volume and read it. A disk volume mounts as a local filesystem, while a bucket volume writes straight to an S3 bucket.

- **Work that survives timeouts and reclaims.** A timeout or a spot reclaim can delete a sandbox without a request from you, and a host failure loses an ephemeral sandbox, along with its state. Results on a volume or in a captured image stay when that happens. On a timeout, a persistent Linux sandbox is paused by default and a persistent Windows or macOS sandbox is stopped, so each keeps its disk.

## Ephemeral sandboxes

An ephemeral sandbox is a sandbox whose state lasts only as long as the sandbox itself. Deleting it discards its disk, memory, and processes, and nothing of it remains unless it was saved elsewhere first.

An ephemeral sandbox is the default: every sandbox is ephemeral unless it is created as persistent, and a GPU sandbox is always ephemeral. It cannot stop or pause, so a [timeout](./lifecycle.md#timeouts), a [spot reclaim](./preemption.md), or a host failure deletes it together with its state.

Create an ephemeral sandbox for work that ends with the sandbox, such as one task, test run, or agent step, by leaving persistence off. Keep any result that must outlive it in a [volume](./volumes.md), a [captured image](./images.md#capture-images), or storage outside the sandbox.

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

	persistent := false
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Persistent: &persistent})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Persistent` | Keeps the disk across stop and start, and the memory across pause and resume on the sandbox types that pause.<br />**Default:** `false`<br />**Format:** a pointer to a bool<br />**Rules:** set at creation and cannot change; stop, start, pause, resume, and fork need a persistent sandbox |

## Persistent sandboxes

A persistent sandbox is a sandbox that keeps its state when it stops or pauses, instead of losing it. Persistence is set when the sandbox is created and stays for the life of the sandbox.

A persistent sandbox keeps its disk across [stop and start](./lifecycle.md#stop--start), and its memory across [pause and resume](./lifecycle.md#pause--resume). Its lifetime timeout takes the action it is set to, which can stop or pause it instead of deleting it. A sandbox is ephemeral unless it is created as persistent, and an ephemeral sandbox keeps its state only until it is deleted.

Create a sandbox as persistent when its work spans sessions, such as an agent workspace that continues later. The setting cannot change after the create, so choose it when you create the sandbox.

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

	persistent := true
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Persistent: &persistent})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Persistent` | Keeps the disk across stop and start, and the memory across pause and resume on the sandbox types that pause.<br />**Default:** `false`<br />**Format:** a pointer to a bool<br />**Rules:** set at creation and cannot change; stop, start, pause, resume, and fork need a persistent sandbox |

## Filesystem persistence

Filesystem persistence keeps the contents of a sandbox's disk, such as installed packages and build artifacts. A sandbox that starts from a preserved filesystem has its environment intact, with nothing to reinstall or rebuild.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Create Image**
4. Enter the **Image name**
5. Click **Create image**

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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Prepare the environment to capture
	_, err = sandbox.Process().Run(ctx, "pip install requests", nil)
	if err != nil {
		log.Fatal(err)
	}

	// An image capture keeps the filesystem beyond the sandbox
	image, err := sandbox.CaptureImage(ctx, &daytona.CaptureImageOptions{Name: "my-env"})
	if err != nil {
		log.Fatal(err)
	}

	// Capture runs asynchronously; wait until the image is ready
	image, err = client.Images().Get(ctx, image.ID, &daytona.GetArtifactOptions{Wait: true, Timeout: daytona.WaitForever})
	if err != nil {
		log.Fatal(err)
	}
	if image.Status != daytona.ImageStatusReady {
		log.Fatalf("image capture failed: %s", image.Error)
	}

	// Delete discards the sandbox; the image remains
	if err := sandbox.Delete(ctx, nil); err != nil {
		log.Fatal(err)
	}

	// Any number of new sandboxes can start from the same image
	clone, err := client.Create(ctx, "my-env", nil)
	if err != nil {
		log.Fatal(err)
	}
	response, err := clone.Process().Run(ctx, "pip show requests", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(response.Stdout) // requests is already installed
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the image that Create() boots the new sandbox from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID<br />**Example:** `"my-env"` |
| `Name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, not the names cache or search, and unique among the image and snapshot names of the project<br />**Example:** `"my-env"` |
| `Timeout` | Sets how long the SDK waits for the image to be ready.<br />**Default:** one hold of the server default length<br />**Value:** `daytona.WaitForever` for no limit<br />**Example:** `10*time.Minute` |
| `Wait` | Holds the request until the image is ready.<br />**Default:** `false` |

## Memory persistence

Memory persistence keeps the runtime state of a sandbox: its running processes and everything loaded in memory. A sandbox that starts from preserved memory continues from the point it was saved, with its processes still running, instead of a clean boot.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Snapshot**
4. Enter the **Snapshot name**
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

	// Start a server that runs in the background
	_, err = sandbox.Process().Start(ctx, "python3 -m http.server 8000", nil)
	if err != nil {
		log.Fatal(err)
	}

	// A snapshot keeps memory and running processes beyond the sandbox
	snapshot, err := sandbox.CreateSnapshot(ctx, "my-snapshot")
	if err != nil {
		log.Fatal(err)
	}

	// Capture runs asynchronously; wait until the snapshot is ready
	snapshot, err = client.Snapshots().Get(ctx, snapshot.ID, &daytona.GetArtifactOptions{Wait: true, Timeout: daytona.WaitForever})
	if err != nil {
		log.Fatal(err)
	}
	if snapshot.Status != daytona.SnapshotStatusReady {
		log.Fatalf("snapshot capture failed: %s", snapshot.Error)
	}

	// Delete discards the sandbox; the snapshot remains
	if err := sandbox.Delete(ctx, nil); err != nil {
		log.Fatal(err)
	}

	// The restored sandbox resumes the server without starting it again
	restored, err := client.CreateFromSnapshot(ctx, "my-snapshot", nil)
	if err != nil {
		log.Fatal(err)
	}
	response, err := restored.Process().RunArgs(ctx, []string{
		"python3", "-c",
		"import urllib.request; print(urllib.request.urlopen('http://localhost:8000').status)",
	}, nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(response.Stdout) // 200
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the snapshot name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, not the name search, and unique among the image and snapshot names of the project<br />**Example:** `"my-snapshot"` |
| `snapshot` | Sets the snapshot that CreateFromSnapshot() restores from.<br />**Required**<br />**Format:** a snapshot name or ID<br />**Example:** `"my-snapshot"` |
| `Timeout` | Sets how long the SDK waits for the snapshot to be ready.<br />**Default:** one hold of the server default length<br />**Value:** `daytona.WaitForever` for no limit<br />**Example:** `10*time.Minute` |
| `Wait` | Holds the request until the snapshot is ready.<br />**Default:** `false` |

## Persistence beyond a sandbox

Persistence beyond a sandbox is the keeping of state after the sandbox that held it is deleted. The state survives as a saved copy or as data in storage outside the sandbox.

The state of a sandbox ends with the sandbox. Deleting a sandbox deletes its state, and only a captured copy or data in storage outside the sandbox remains.

Capture an [image](./images.md) or a [snapshot](./snapshots.md) to start new sandboxes from the state of a sandbox. Write data to a [volume](./volumes.md) to keep it for later sandboxes.

## Retention and lifecycle

Retention is how long a system keeps a resource before it removes the resource, and a lifecycle is the set of states and rules that decide when that happens. A rule such as a timeout can act on a resource without a request from the owner of the resource.

A sandbox is retained until it is deleted, either on a request or when its lifecycle acts on it. A timeout or a platform event, such as a spot reclaim or a host failure, can end a sandbox without a request from the user.

Read the results of a sandbox before it is deleted, or keep them on a volume or in a captured image. When a [timeout](./lifecycle.md#timeouts) elapses, an ephemeral sandbox is deleted and a persistent one is paused or stopped. Without a lifecycle policy or a project default, the timeout is 300 seconds.

| **Event**                                                   | **Effect**                                                                                                                                                                                                  |
| ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **[Preemption](./preemption.md#spot-sandboxes)**           | An ephemeral sandbox is deleted, a persistent Linux sandbox is paused, or stopped when a volume is attached, and a persistent Windows sandbox is stopped. Each records the time of the reclaim. |
| **Host failure**                                            | An ephemeral sandbox on the failed host is lost.                                                                                                                                                            |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Delete**
4. Click **Delete** in the dialog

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

	// Create, use, delete
	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Run the workload and read the results before deleting
	response, err := sandbox.Process().Run(ctx, "python3 -c 'print(1 + 1)'", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(response.Stdout)

	// Delete discards the sandbox and all of its state
	if err := sandbox.Delete(ctx, nil); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `command` | Sets the shell command to run.<br />**Required**<br />**Example:** `"python3 -c 'print(1 + 1)'"` |
