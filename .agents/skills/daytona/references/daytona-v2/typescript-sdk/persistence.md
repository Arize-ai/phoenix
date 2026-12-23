# Persistence (TypeScript SDK)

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ persistent: false }) // [!code highlight] [!code word:persistent:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `persistent` | Keeps the disk across stop and start, and the memory across pause and resume on the sandbox types that pause.<br />**Default:** `false` |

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ persistent: true }) // [!code highlight] [!code word:persistent:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `persistent` | Keeps the disk across stop and start, and the memory across pause and resume on the sandbox types that pause.<br />**Default:** `false` |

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Prepare the environment to capture
await sandbox.process.run('pip install requests')

// An image capture keeps the filesystem beyond the sandbox
let image = await sandbox.captureImage({ name: 'my-env' }) // [!code highlight] [!code word:captureImage:1]

// Capture runs asynchronously; wait until the image is ready
while (image.status !== 'ready' && image.status !== 'failed') {
  image = await daytona.v2.images.get(image.id, { wait: 'ready' })
}
if (image.status === 'failed') throw new Error(image.error ?? 'image capture failed')

// Delete discards the sandbox; the image remains
await sandbox.delete()

// Any number of new sandboxes can start from the same image
const clone = await daytona.v2.create('my-env') // [!code highlight] [!code word:create:1]
const response = await clone.process.run('pip show requests')
console.log(response.stdout) // requests is already installed
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the image that create() boots the new sandbox from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, not the names cache or search, and unique among the image and snapshot names of the project |
| `wait` | Holds the request until the image is ready.<br />**Value:** `ready` |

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// A sandbox created from the default image can be captured
const sandbox = await daytona.v2.create()

// Start a server that runs in the background
await sandbox.process.start('python3 -m http.server 8000')

// A snapshot keeps memory and running processes beyond the sandbox
let snapshot = await sandbox.createSnapshot('my-snapshot') // [!code highlight] [!code word:createSnapshot:1]

// Capture runs asynchronously; wait until the snapshot is ready
while (snapshot.status !== 'ready' && snapshot.status !== 'failed') {
  snapshot = await daytona.v2.snapshots.get(snapshot.id, { wait: 'ready' })
}
if (snapshot.status === 'failed') throw new Error(snapshot.error ?? 'snapshot capture failed')

// Delete discards the sandbox; the snapshot remains
await sandbox.delete()

// The restored sandbox resumes the server without starting it again
const restored = await daytona.v2.createFromSnapshot('my-snapshot') // [!code highlight] [!code word:createFromSnapshot:1]
const response = await restored.process.run({
  argv: [
    'python3', '-c',
    "import urllib.request; print(urllib.request.urlopen('http://localhost:8000').status)",
  ],
})
console.log(response.stdout) // 200
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the snapshot name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, not the name search, and unique among the image and snapshot names of the project |
| `snapshot` | Sets the snapshot that createFromSnapshot() restores from.<br />**Required**<br />**Format:** a snapshot name or ID |
| `wait` | Holds the request until the snapshot is ready.<br />**Value:** `ready` |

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Create, use, delete
const sandbox = await daytona.v2.create()

// Run the workload and read the results before deleting
const response = await sandbox.process.run("python3 -c 'print(1 + 1)'")
console.log(response.stdout)

// Delete discards the sandbox and all of its state
await sandbox.delete() // [!code highlight] [!code word:delete:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `command` | Sets the shell command to run.<br />**Required** |

> **Notes:**
>
> - **Effects:** Deleting the sandbox discards its disk and memory, while the images and snapshots captured from it and the volumes it wrote to stay in the project.
