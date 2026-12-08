# Volumes (Go SDK)

Persistent storage that sandboxes attach at creation and that outlives any single sandbox.

Volumes are storage that exists independently of any one sandbox that uses it. A volume is mounted into a sandbox as a directory, and its data outlives the sandbox. A volume carries files between successive sandboxes and lets several sandboxes share it.

Daytona keeps each volume as storage of a project rather than of any sandbox, and a sandbox that attaches it sees it as a directory. The volume and its files last until the volume is deleted, whatever happens to the sandboxes that attach it.

Use volumes to keep files across sandboxes and to share data between sandboxes that run at the same time. To carry the memory of a running sandbox as well as its files, [create a snapshot](./snapshots.md) instead. A sandbox attaches volumes only when it is created: Linux sandboxes attach disk and bucket volumes, and macOS sandboxes attach disk volumes.

## Contents

- [Use cases](#use-cases)
- [Create volumes](#create-volumes)
- [Attach volumes](#attach-volumes)
- [Disk volume data](#disk-volume-data)
- [Pull volume changes](#pull-volume-changes)
- [Bucket volume data](#bucket-volume-data)
- [Operations](#operations)
- [Permissions](#permissions)

## Use cases

Volumes are used when data must outlive a sandbox or be shared between sandboxes.

- **Results that outlive the sandbox.** A sandbox writes its output to a volume, and the data stays after the sandbox is deleted. Deleting the sandbox runs a final commit of its disk volume changes. A sandbox created later attaches the same volume and reads the results once that commit is published, which can be seconds to minutes after the first sandbox reports deleted. Check that the results are present before the next sandbox depends on them.

- **Shared datasets and model weights.** A dataset or a set of weights is written to a volume once, and every sandbox that needs it attaches the volume instead of downloading it again. Several sandboxes can attach the same volume at once. On a bucket volume, every sandbox that has the bucket mounted sees new changes. On a disk volume, give each writing sandbox its own files: a file that several sandboxes write keeps one sandbox's version.

- **Caches across runs.** Package, build, and model caches on a volume carry over to the next sandbox, so it skips the downloads and builds the previous one already did. A new sandbox starts from the latest published commit of a disk volume. A Linux sandbox reads and writes its cache in a private copy of the volume: the first read of a file fetches it from storage, and later reads and all writes run at local disk speed.

- **Data in your own bucket.** An external bucket volume mounts a bucket you already use. Sandbox code reads and writes it as files, and the access keys never enter the sandbox. Deleting the volume leaves the bucket and its objects in place.

- **Read-only inputs.** A bucket volume mounted read-only gives untrusted code access to input data that it cannot change or delete. Daytona enforces the read-only mount outside the sandbox, so even a process running as root cannot write to it. Only bucket volumes support read-only mounts.

## Create volumes

Create a volume to set up named storage before any sandbox uses it. The volume exists on its own, apart from any sandbox, and sandboxes attach it later.

1. Go to [Daytona Volumes ↗](https://app.daytona.com/dashboard/volumes)
2. Click **Create**
3. Select **Disk volume**
4. Enter the name in **Name**
5. Enter the size in **Size (GiB)**
6. Click **Create**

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

	volume, err := client.Volumes().Create(ctx, "training-data", &daytona.CreateVolumeOptions{SizeGiB: 200})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(volume.ID, volume.Status)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the volume name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search |
| `SizeGiB` | Sets the capacity of a disk volume in GiB.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `1000` |
| `Type` | Sets the volume type.<br />**Default:** `daytona.VolumeTypeDisk`<br />**Value:** `daytona.VolumeTypeDisk` or `daytona.VolumeTypeBucket` |

### Managed bucket volumes

Managed bucket volumes are object storage whose bucket the platform provisions for one volume only. The bucket is created together with the volume and is deleted together with it.

1. Go to [Daytona Volumes ↗](https://app.daytona.com/dashboard/volumes)
2. Click **Create**
3. Select **Bucket volume**
4. Enter the name in **Name**
5. Click **Create**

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

	volume, err := client.Volumes().Create(ctx, "shared-outputs", &daytona.CreateVolumeOptions{Type: daytona.VolumeTypeBucket})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(volume.ID, volume.Status)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the volume name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search |
| `Type` | Sets the volume type.<br />**Default:** `daytona.VolumeTypeDisk`<br />**Value:** `daytona.VolumeTypeDisk` or `daytona.VolumeTypeBucket` |

### External bucket volumes

External bucket volumes are mounts of a bucket that its user owns, on AWS S3 or an S3-compatible service. The volume points at the bucket and does not own it.

| **Endpoint** | **Path style** | **Host in each secret's allowed domains** |
| ------------ | -------------- | ----------------------------------------- |
| Omitted      | `false`        | `<bucket>.s3.<region>.amazonaws.com`      |
| Omitted      | `true`         | `s3.<region>.amazonaws.com`               |
| Set          | `false`        | `<bucket>.<endpoint host>`                |
| Set          | `true`         | `<endpoint host>`                         |

1. Go to [Daytona Volumes ↗](https://app.daytona.com/dashboard/volumes)
2. Click **Create**
3. Select **Bucket volume**
4. Enter the name in **Name**
5. Select **Bring my own bucket**
6. Select the provider in **Provider**
7. Enter the bucket name in **Bucket name**
8. Enter the endpoint URL in **Endpoint**, for any provider other than AWS S3
9. Enter the access key secret name in **Access key — secret name**
10. Enter the secret key secret name in **Secret key — secret name**
11. Click **Create**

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

	volume, err := client.Volumes().Create(ctx, "corp-data", &daytona.CreateVolumeOptions{
		Bucket: &daytona.BucketOptions{
			Name:            "corp-data",
			Region:          "us-east-1",
			Prefix:          "datasets/",
			AccessKeySecret: "AWS_KEY",
			SecretKeySecret: "AWS_SECRET",
		},
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(volume.ID, volume.Status)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the volume name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search |
| `Bucket` | Sets your bucket.<br />**Required** |
| `Bucket.Name` | Sets the name of your bucket.<br />**Required**<br />**Format:** 3 to 63 lowercase letters, digits, periods, and hyphens, starting and ending with a letter or digit |
| `Bucket.AccessKeySecret` | Sets the project secret that holds the access key.<br />**Required**<br />**Format:** a project secret name |
| `Bucket.SecretKeySecret` | Sets the project secret that holds the secret key.<br />**Required**<br />**Format:** a project secret name |
| `Bucket.Region` | Sets the S3 region of the bucket.<br />**Default:** the default bucket region of the deployment<br />**Format:** 1 to 64 lowercase letters, digits, and hyphens |
| `Bucket.Endpoint` | Sets the endpoint of an S3-compatible service.<br />**Default:** AWS S3<br />**Format:** an http or https URL with a public host |
| `Bucket.PathStyle` | Sends requests with path-style addressing instead of virtual-hosted addressing.<br />**Default:** `false` |
| `Bucket.Prefix` | Limits the volume to keys under a prefix.<br />**Maximum:** 511 characters<br />**Format:** a relative path with no empty, current-directory, or parent-directory segments |
| `Type` | Sets the volume type.<br />**Default:** `daytona.VolumeTypeBucket` when Bucket is set<br />**Value:** `daytona.VolumeTypeBucket` |

## Attach volumes

Attach a volume to make its data appear as a directory at a path inside a sandbox. Programs in the sandbox read and write the volume as ordinary files.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Environment** section
4. Click **Attach volume**
5. Select the volume
6. Enter the **Mount path**
7. Click **Create Sandbox**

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

	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{
		Volumes: []daytona.VolumeMount{
			{VolumeID: "training-data", MountPath: "/mnt/data"},
			{VolumeID: "checkpoints", MountPath: "/mnt/checkpoints", Subpath: "run-1"},
			{VolumeID: "corp-data", MountPath: "/mnt/corp", ReadOnly: true},
		},
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes |
| `Volumes[].VolumeID` | Sets the volume to mount.<br />**Required**<br />**Format:** a non-blank volume identifier |
| `Volumes[].MountPath` | Sets the path of the mount inside the sandbox.<br />**Required**<br />**Format:** an absolute path without control characters or .., other than / and protected system paths |
| `Volumes[].Subpath` | Sets the part of the volume that appears at the mount path: a directory of a disk volume, or a key prefix under the prefix of a bucket volume.<br />**Maximum:** 511 bytes, together with the prefix of a bucket volume<br />**Format:** a relative path with no empty, current-directory, or parent-directory segments |
| `Volumes[].ReadOnly` | Mounts the volume without write access.<br />**Default:** `false` |

## Disk volume data

Disk-cached remote storage is remote storage that a client reads and writes through a copy on its local disk. The first read of a file fetches it, and later reads and writes use the local copy. Changes reach the storage only when they are written back, so other clients see them later.

The data of a disk volume is its latest published commit, which each Linux sandbox reads and writes as a local ext4 filesystem in a private copy. Reads and writes in that copy run at local disk speed, and the sandbox's changes are merged back into the latest contents of the volume.

Give each writing sandbox its own files, and write related files that must stay consistent from one sandbox only. To see the changes that other sandboxes commit while a sandbox runs, [pull the volume](#pull-volume-changes). A final commit can publish minutes after a sandbox stops, so check the files before a new sandbox depends on them.

| **Data**                                                              | **Commit**                                                                                                  |
| --------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| File contents, directories, symbolic links, and hard links            | Stored.                                                                                                     |
| Permission modes and modification times                               | Stored.                                                                                                     |
| File owners                                                           | Not stored by default, so files come back owned by root, and stored from a Linux sandbox when a deployment setting enables them or the volume already stores them. |
| Named pipes                                                           | Stored from a macOS sandbox, and from a Linux sandbox only when the volume stores file owners.             |
| Sockets, device nodes, and extended attributes                        | Not stored.                                                                                                 |
| Holes in sparse files                                                 | Stored as zeros, so a sparse file takes its full size in each Linux sandbox's copy and in the volume's reported size. |
| Writes since the last commit                                          | Not durable until the next commit, and can be lost if the host fails before it.                             |
| Writes that pause for about 1 second                                  | Committed at most every 5 seconds.                                                                          |
| Writes that never pause for 1 second                                  | Committed only when the sandbox is stopped or deleted.                                                      |
| Final commit at stop or delete                                        | Published a few seconds to several minutes after the sandbox reports stopped or deleted. Until then, a sandbox that attaches the volume sees the previous commit. |

| **Concurrent change**                                           | **Merge result**                                                                                                   |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| A path changed by only one sandbox                              | That sandbox's version is kept.                                                                                    |
| A path changed by two sandboxes                                 | The version with the newer modification time set by the sandboxes is kept, and the other is discarded and cannot be recovered. |
| A path written by a tool that preserves old modification times, such as an archive extraction | The path can lose to an older edit made in another sandbox.                          |
| A path modified by one sandbox, deleted by another              | The modified version is kept.                                                                                      |
| A path that is a file in one sandbox and a directory in another | The directory is kept, and the file is discarded and cannot be recovered.                                          |
| Files that must stay consistent with each other, such as a database and its write-ahead log or a Git object store | Each path is merged on its own, so the files can end up combined from different sandboxes. |

## Pull volume changes

Pull a volume to bring changes that others committed into a local copy, without restarting the sandbox that holds it. The incoming changes are merged with the local ones.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"time"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{
		Volumes: []daytona.VolumeMount{{VolumeID: "training-data", MountPath: "/mnt/data"}},
	})
	if err != nil {
		log.Fatal(err)
	}
	volume, err := client.Volumes().Get(ctx, "training-data", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Use a new request ID for each pull, and the same ID to read its result
	options := &daytona.PullVolumeOptions{Timeout: 10 * time.Second}
	result, err := sandbox.Volumes().Pull(ctx, volume.ID, "refresh-42", options)
	for err == nil && result.Status == daytona.PullVolumeStatusPending {
		result, err = sandbox.Volumes().Pull(ctx, volume.ID, "refresh-42", options)
	}
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(result.Status)
	if result.ManifestID != nil {
		fmt.Println(*result.ManifestID)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `volumeID` | Sets the attached volume to pull.<br />**Required**<br />**Format:** a volume ID of 1 to 128 ASCII letters, digits, underscores, and hyphens |
| `requestID` | Sets the identity of the pull.<br />**Required**<br />**Format:** 1 to 128 ASCII letters, digits, underscores, and hyphens |
| `Timeout` | Sets how long to wait for the pull.<br />**Default:** `30*time.Second`<br />**Minimum:** `0`<br />**Format:** a time.Duration<br />**Value:** `0` for the default, `daytona.NoWait` for no wait, `daytona.WaitForever` for no deadline |

## Bucket volume data

Object storage is storage that keeps data as whole objects in a bucket, read and written over the network instead of as blocks on a disk. Every client of the bucket sees the same objects. A filesystem mounted on a bucket shows each object as a file and turns each read or write into a request to the bucket.

The data of a bucket volume is the bucket itself, and the sandbox reads and writes its objects directly, with no local copy. Each file is an object in the bucket, written from start to end and replaced as a whole, never changed in place.

Use a bucket volume when other sandboxes and clients must see each change at once, and a disk volume for many small files. A writer that exits early stores the bytes written so far, so write a marker file last.

## Operations

Operations on volumes are the reads and deletes made on storage that already exists. They show what storage is held and remove storage that is no longer needed.

### List volumes

List volumes to see the volumes of a project and their state. A list returns the stored resources of one kind, one page at a time.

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

	cursor := ""
	for {
		page, err := client.Volumes().List(ctx, &daytona.ListVolumesOptions{Limit: 50, Cursor: cursor})
		if err != nil {
			log.Fatal(err)
		}
		for _, v := range page.Items {
			fmt.Println(v.ID, v.Name, v.Type, v.Status)
		}
		cursor = page.NextCursor // empty on the last page
		if cursor == "" {
			break
		}
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cursor` | Continues from a previous page. |
| `Limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

##### Iterate over all volumes

Iterate over all volumes to read every volume of the project without handling page cursors. Iteration over a paginated list reads one page after another until no page remains.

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

	for v, err := range client.Volumes().ListAll(ctx, nil) {
		if err != nil {
			log.Fatal(err)
		}
		fmt.Println(v.ID, v.Name, v.Type, v.Status)
	}
}
```

### Search volumes

Search volumes to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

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

	page, err := client.Volumes().Search(ctx, &daytona.SearchVolumesOptions{
		Types: []daytona.VolumeType{daytona.VolumeTypeDisk},
		Sort:  daytona.VolumeSearchSortUsedBytes,
	})
	if err != nil {
		log.Fatal(err)
	}
	for _, volume := range page.Items {
		fmt.Println(volume.ID, volume.Name, volume.Status)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CreatedEndAt` | Filters by creation time, exclusive upper bound.<br />**Format:** a time.Time |
| `CreatedStartAt` | Filters by creation time, inclusive lower bound.<br />**Format:** a time.Time |
| `Cursor` | Continues from a previous page.<br />**Format:** the NextCursor of a previous page with the same filters and sort |
| `Imported` | Returns volumes imported by the [migration from Daytona v0](../platform/migrate-from-v0.md) when `true`, and native volumes when `false`.<br />**Default:** `nil` for both |
| `LastUsedEndAt` | Filters by last-use time, exclusive upper bound.<br />**Format:** a time.Time |
| `LastUsedStartAt` | Filters by last-use time, inclusive lower bound.<br />**Format:** a time.Time |
| `Limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `Name` | Matches one volume name exactly. |
| `NamePrefix` | Matches the names that start with this prefix, with letter case. |
| `Order` | Sets the sort order.<br />**Default:** `daytona.SortOrderDescending`<br />**Value:** `daytona.SortOrderAscending` or `daytona.SortOrderDescending` |
| `Q` | Matches free text against any part of the name, ignoring letter case, or one volume ID exactly. |
| `Sort` | Sets the sort field.<br />**Default:** `daytona.VolumeSearchSortCreatedAt`<br />**Value:** `daytona.VolumeSearchSortCreatedAt`, `daytona.VolumeSearchSortUpdatedAt`, `daytona.VolumeSearchSortName`, `daytona.VolumeSearchSortUsedBytes`, `daytona.VolumeSearchSortLastUsedAt`, or `daytona.VolumeSearchSortSizeGiB` |
| `Statuses` | Filters by status.<br />**Format:** a non-empty list of statuses<br />**Value:** `daytona.VolumeStatusReady`, `daytona.VolumeStatusDeleting`, or `daytona.VolumeStatusError` |
| `Types` | Filters by volume type.<br />**Format:** a non-empty list of types<br />**Value:** `daytona.VolumeTypeDisk` or `daytona.VolumeTypeBucket` |
| `UpdatedEndAt` | Filters by last-modified time, exclusive upper bound.<br />**Format:** a time.Time |
| `UpdatedStartAt` | Filters by last-modified time, inclusive lower bound.<br />**Format:** a time.Time |

### Get a volume

Get a volume to read its details. A get returns the stored record of a single resource, as the service holds it.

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

	volume, err := client.Volumes().Get(ctx, "training-data", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(volume.Type, volume.Status, volume.UsedBytesAt)
	if volume.SizeGiB != nil && volume.UsedBytes != nil {
		fmt.Println(*volume.SizeGiB, *volume.UsedBytes)
	}

	// Create the disk volume if it does not exist
	cache, err := client.Volumes().Get(ctx, "scratch-cache", &daytona.GetVolumeOptions{Create: true})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(cache.ID)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `nameOrID` | Sets the volume to get.<br />**Required**<br />**Format:** a volume name or ID |
| `Create` | Creates a disk volume with this name and the default size when none exists.<br />**Default:** `false` |
| `IDOnly` | Resolves the value only as an ID, without a name fallback.<br />**Default:** `false` |

### Delete volumes

Delete a volume to remove it from the project once no sandbox needs its data. A delete releases storage that is no longer needed.

1. Go to [Daytona Volumes ↗](https://app.daytona.com/dashboard/volumes)
2. Open the actions menu of the volume
3. Click **Delete**
4. Click **Delete** in the confirmation dialog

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

	if err := client.Volumes().Delete(ctx, "training-data", nil); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `nameOrID` | Sets the volume to delete.<br />**Required**<br />**Format:** a volume name or ID |
| `IDOnly` | Resolves the value only as an ID, without a name fallback.<br />**Default:** `false` |

## Permissions

Volumes are scoped to a project. A volume cannot be attached to a sandbox in another project. Three permissions govern access. You can grant them to an [organization role](./organizations.md) or an [API key](./api-keys.md).

A create of an external bucket volume also requires permission to read secrets, because the volume references project secrets. A volume pull runs through the toolbox of the sandbox and requires the sandbox write permission. The [audit logs](./audit-logs.md) record volume creates and deletes.

| **Permission**       | **Grants**                                        |
| -------------------- | ------------------------------------------------- |
| **`read:volumes`**   | List, search, and get volumes                     |
| **`write:volumes`**  | Create volumes, and get volumes with create set   |
| **`delete:volumes`** | Delete volumes                                    |
