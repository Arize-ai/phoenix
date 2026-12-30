# Persistence (Go SDK)

Keeping sandbox state beyond the life of a sandbox.

Persistence is how long the state of a sandbox lasts: the files on its disk, and the processes and data in its memory. State that persists outlives the events that would otherwise discard it.

Daytona keeps the state of a sandbox for as long as the sandbox exists, and deleting the sandbox discards it. Persistence carries the files and running state of a sandbox past its deletion, over to the sandboxes that come after it.

Keep state beyond a sandbox by capturing it as an [image](./images.md#capture-images) or a [snapshot](./snapshots.md#create-snapshots), or by writing it to external storage, such as a [volume](./volumes.md). To keep the state of a sandbox while the sandbox exists, create it as a persistent sandbox.

| **Layer**            | **What is preserved**                          | **Methods**                                                                     |
| -------------------- | ---------------------------------------------- | ------------------------------------------------------------------------------- |
| **Filesystem**       | Files, packages, repositories, build artifacts | [**Image capture**](./images.md#capture-images)                          |
| **Memory**           | Processes, states, in-sandbox connections      | [**Snapshots**](./snapshots.md#create-snapshots)                         |
| **External storage** | Data that outlives any single sandbox          | [**Volumes**](./volumes.md)                                              |

| **Persistence** | **Linux** | **Windows** | **macOS** | **GPU** |
| --- | --- | --- | --- | --- |
| [**Ephemeral**](#ephemeral-sandboxes) | ✓ | ✓ | ✓ | ✓ |
| [**Persistent**](#persistent-sandboxes) | ✓ | ✓ | ✓ | ✗ |
| **Filesystem persistence** | ✓ | ✓ | ✓ | ✗ |
| **Memory persistence** | ✓ | ✓ | ✓ | ✗ |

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

- **Prepared environments.** An image capture keeps installed packages, repositories, and configuration. New sandboxes start from the image with nothing to reinstall or rebuild.

- **Runs from a known state.** A snapshot copies a configured sandbox, so several runs or every agent in a fleet start from the same state. A restored sandbox continues with its processes still running.

- **Servers that resume without a restart.** A snapshot taken after a server starts keeps the server in memory. A restored sandbox continues with the server already running, instead of starting it again after a clean boot.

- **Work that survives timeouts and reclaims.** A timeout or a spot reclaim can delete a sandbox without a request from you, and a host failure loses an ephemeral sandbox, along with its state. Results on a volume or in a captured image stay when that happens.

## Ephemeral sandboxes

An ephemeral sandbox is a sandbox whose state lasts only as long as the sandbox itself. Deleting it discards all of its state, and nothing of it remains unless it was saved elsewhere first.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Click **Create Sandbox**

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
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Persistent: &persistent}) // [!code highlight] [!code word:Persistent:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Persistent` | Keeps the disk across stop and start, and the memory across pause and resume on the sandbox types that pause.<br />**Default:** `false`<br />**Format:** a pointer to a bool |

> **Notes:**
>
> - **Compatibility:** A sandbox cannot become persistent or ephemeral after creation.
> - **Effects:** An ephemeral sandbox cannot stop, start, pause, resume, or fork, so a timeout or an idle timeout deletes it.

## Persistent sandboxes

A persistent sandbox is a sandbox that keeps its state when it stops or pauses, instead of losing it. Persistence is a property of the sandbox itself, as opposed to a copy of its state saved elsewhere.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Lifecycle** section
4. Select **Persistent**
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

	persistent := true
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Persistent: &persistent}) // [!code highlight] [!code word:Persistent:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Persistent` | Keeps the disk across stop and start, and the memory across pause and resume on the sandbox types that pause.<br />**Default:** `false`<br />**Format:** a pointer to a bool |

> **Notes:**
>
> - **Compatibility:** A sandbox cannot become persistent or ephemeral after creation.
> - **Effects:** The sandbox can stop, start, pause, resume, and fork, which an ephemeral sandbox cannot.

## Filesystem persistence

Filesystem persistence is the keeping of the contents of a sandbox's disk, such as installed packages and build artifacts. A sandbox that starts from a preserved filesystem has its environment intact, with nothing to reinstall or rebuild.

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
	image, err := sandbox.CaptureImage(ctx, &daytona.CaptureImageOptions{Name: "my-env"}) // [!code highlight] [!code word:sandbox.CaptureImage:1]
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
	clone, err := client.Create(ctx, "my-env", nil) // [!code highlight] [!code word:Create:1]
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
| `image` | Sets the image that Create() boots the new sandbox from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `Name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, not the names cache or search, and unique among the image and snapshot names of the project |
| `Timeout` | Sets how long the SDK waits for the image to be ready.<br />**Default:** one wait of at most 30 seconds<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |
| `Wait` | Holds the request until the image is ready.<br />**Default:** `false` |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be running.
> - **Effects:** The sandbox keeps running during the capture. The image holds the filesystem, without processes or memory.

## Memory persistence

Memory persistence is the keeping of the runtime state of a sandbox: its running processes and everything loaded in memory. A sandbox that starts from preserved memory continues from the point it was saved, with its processes still running, instead of a clean boot.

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
	snapshot, err := sandbox.CreateSnapshot(ctx, "my-snapshot") // [!code highlight] [!code word:CreateSnapshot:1]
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
	restored, err := client.CreateFromSnapshot(ctx, "my-snapshot", nil) // [!code highlight] [!code word:CreateFromSnapshot:1]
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
| `name` | Sets the snapshot name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, not the name search, and unique among the image and snapshot names of the project |
| `snapshot` | Sets the snapshot that CreateFromSnapshot() restores from.<br />**Required**<br />**Format:** a snapshot name or ID |
| `Timeout` | Sets how long the SDK waits for the snapshot to be ready.<br />**Default:** one wait of at most 30 seconds<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |
| `Wait` | Holds the request until the snapshot is ready.<br />**Default:** `false` |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be running. It must be persistent, restored from a memory snapshot, or created from an image that was not captured from a sandbox.
> - **Compatibility:** A memory snapshot cannot capture a sandbox with an attached volume.

## Persistence beyond a sandbox

Persistence beyond a sandbox is the keeping of state after the sandbox that held it is deleted. The state survives as a saved copy or as data in storage outside the sandbox. A saved copy can start any number of new sandboxes, while external storage is shared by the sandboxes that connect to it.

Persistence beyond a sandbox is state that belongs to the project rather than to one sandbox. A captured copy is frozen at the moment of capture, while a volume changes with every sandbox that writes to it. Both stay in the project after the sandbox that wrote them is deleted.

Capture an [image](./images.md) or a [snapshot](./snapshots.md) to start new sandboxes from the state of a sandbox. Write data to a [volume](./volumes.md) to keep it for later sandboxes, which attach the same volume and read it.

## Retention and lifecycle

Retention is how long a system keeps a resource before it removes the resource, and a lifecycle is the set of states and rules that decide when that happens. A rule such as a timeout can act on a resource without a request from the owner of the resource.

| **Event**                                                   | **Effect**                                                                                                                                                                                                  |
| ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Host failure**                                            | An ephemeral sandbox on the failed host is lost.                                                                                                                                                            |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Delete**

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
	if err := sandbox.Delete(ctx, nil); err != nil { // [!code highlight] [!code word:Delete:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `command` | Sets the shell command to run.<br />**Required** |

> **Notes:**
>
> - **Effects:** Deleting the sandbox discards its disk and memory, while the images and snapshots captured from it and the volumes it wrote to stay in the project.
