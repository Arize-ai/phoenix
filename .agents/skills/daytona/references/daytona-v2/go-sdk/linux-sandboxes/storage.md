# Linux Storage (Go SDK)

The disk guarantee and limit of Linux sandboxes.

Storage is the disk space that a virtual machine reads and writes, on a disk of its host or on storage that outlives the virtual machine. A disk on the host belongs to one virtual machine, while network storage can keep files beyond any one virtual machine and be shared between them.

Daytona gives each Linux sandbox a disk of its own, which holds its system and the files that its programs write. Code inside the sandbox sees that disk as the root file system of its machine.

Use Linux storage to give a sandbox room for its packages and data. To keep files beyond one sandbox or share them between sandboxes, attach [volumes](../volumes.md) instead. A disk sized to the work holds the packages and outputs of a task in the sandbox where its code runs.

| **Linux** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **Disk guarantee** | 0.5 GiB<br />10 GiB when CPU or memory is set | 10 GiB | The disk limit |
| **Disk limit** | 256 GiB | 0.5 GiB | [Limits](../limits.md#sandbox-limits) |

## Contents

- [Disk guarantee](#disk-guarantee)
- [Disk limit](#disk-limit)
- [Fixed disk](#fixed-disk)
- [FUSE mounts](#fuse-mounts)

## Disk guarantee

A disk guarantee is the disk space reserved for a virtual machine, which it always gets whatever other machines on its host use.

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
		Resources: &daytona.Resources{DiskMiB: 20480}, // [!code highlight] [!code word:DiskMiB:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `Resources.DiskMiB` | Sets the guaranteed writable disk in MiB.<br />**Default:** `512`, or `10240` when the CPU or memory guarantee is set<br />**Minimum:** `10240`<br />**Maximum:** the disk limit |

> **Notes:**
>
> - **Effects:** A disk guarantee below the minimum is raised to the minimum, so set only the disk limit to keep the disk smaller.

## Disk limit

A disk limit is the most disk space that a virtual machine can use, even when its host has space to spare.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Enter the **Max disk**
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

	diskMax := int64(40960)
	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		Resources: &daytona.Resources{DiskMaxMiB: &diskMax}, // [!code highlight] [!code word:DiskMaxMiB:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `Resources.DiskMaxMiB` | Sets the writable disk limit in MiB.<br />**Default:** `262144`, or the disk guarantee when that is larger<br />**Minimum:** `512`, or `10240` with Resources.DiskMiB<br />**Maximum:** the [sandbox limit](../limits.md#sandbox-limits) |

> **Notes:**
>
> - **Effects:** The root file system reports the disk limit as its size, so `df` shows the limit, not the guarantee.

## Fixed disk

A fixed disk is a disk whose guarantee and limit are equal, so a virtual machine always has a disk of the same size.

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

	diskMax := int64(20480)
	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		// [!code word:DiskMaxMiB:1]
		Resources: &daytona.Resources{DiskMiB: 20480, DiskMaxMiB: &diskMax}, // [!code highlight] [!code word:DiskMiB:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `Resources.DiskMiB` | Sets the guaranteed writable disk in MiB.<br />**Default:** `512`, or `10240` when the CPU or memory guarantee is set<br />**Minimum:** `10240`<br />**Maximum:** the disk limit |
| `Resources.DiskMaxMiB` | Sets the writable disk limit in MiB.<br />**Default:** `262144`, or the disk guarantee when that is larger<br />**Minimum:** `512`, or `10240` with Resources.DiskMiB<br />**Maximum:** the [sandbox limit](../limits.md#sandbox-limits) |

> **Notes:**
>
> - **Effects:** A disk guarantee below the minimum is raised to the minimum, so a fixed disk below the minimum is refused.

## FUSE mounts

A FUSE filesystem is a filesystem that a program in user space serves, in place of a driver in the kernel. The kernel passes each file operation on the mount to that program, so a client of a remote store can show the store as a directory.

The FUSE support of a Linux sandbox is part of its kernel, and every Linux sandbox has the FUSE device. A client that the image installs mounts its filesystem at a path in the sandbox, with root rights.

Run a FUSE client in a sandbox to mount storage that Daytona does not manage. For a bucket whose access keys must stay out of the sandbox, use an [external bucket volume](../volumes.md#external-bucket-volumes) instead. The code then reads and writes the remote store as files.

| **FUSE** | **Value** |
| --- | --- |
| **Device** | `/dev/fuse` |
| **User** | `root` |
| **Client** | Installed in the image, such as `mount-s3`, or `rclone` with the `fuse3` package |
