# Volumes (TypeScript SDK)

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const volume = await daytona.v2.volumes.create({ name: 'training-data', sizeGib: 200 })
console.log(volume.id, volume.status)
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the volume name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search |
| `sizeGib` | Sets the capacity of a disk volume in GiB.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `1000` |
| `type` | Sets the volume type.<br />**Default:** `'disk'`<br />**Value:** `disk` or `bucket` |

### Managed bucket volumes

Managed bucket volumes are object storage whose bucket the platform provisions for one volume only. The bucket is created together with the volume and is deleted together with it.

1. Go to [Daytona Volumes ↗](https://app.daytona.com/dashboard/volumes)
2. Click **Create**
3. Select **Bucket volume**
4. Enter the name in **Name**
5. Click **Create**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const volume = await daytona.v2.volumes.create({ name: 'shared-outputs', type: 'bucket' })
console.log(volume.id, volume.status)
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the volume name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search |
| `type` | Sets the volume type.<br />**Default:** `'disk'`<br />**Value:** `disk` or `bucket` |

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const volume = await daytona.v2.volumes.create({
  name: 'corp-data',
  bucket: {
    name: 'corp-data',
    region: 'us-east-1',
    prefix: 'datasets/',
    accessKeySecret: 'AWS_KEY',
    secretKeySecret: 'AWS_SECRET',
  },
})
console.log(volume.id, volume.status)
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the volume name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search |
| `bucket` | Sets your bucket.<br />**Required** |
| `bucket.name` | Sets the name of your bucket.<br />**Required**<br />**Format:** 3 to 63 lowercase letters, digits, periods, and hyphens, starting and ending with a letter or digit |
| `bucket.accessKeySecret` | Sets the project secret that holds the access key.<br />**Required**<br />**Format:** a project secret name |
| `bucket.secretKeySecret` | Sets the project secret that holds the secret key.<br />**Required**<br />**Format:** a project secret name |
| `bucket.region` | Sets the S3 region of the bucket.<br />**Default:** the default bucket region of the deployment<br />**Format:** 1 to 64 lowercase letters, digits, and hyphens |
| `bucket.endpoint` | Sets the endpoint of an S3-compatible service.<br />**Default:** AWS S3<br />**Format:** an http or https URL with a public host |
| `bucket.pathStyle` | Sends requests with path-style addressing instead of virtual-hosted addressing.<br />**Default:** `false` |
| `bucket.prefix` | Limits the volume to keys under a prefix.<br />**Maximum:** 511 characters<br />**Format:** a relative path with no empty, current-directory, or parent-directory segments |
| `type` | Sets the volume type.<br />**Default:** `'bucket'` when bucket is set<br />**Value:** `bucket` |

## Attach volumes

Attach a volume to make its data appear as a directory at a path inside a sandbox. Programs in the sandbox read and write the volume as ordinary files.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Environment** section
4. Click **Attach volume**
5. Select the volume
6. Enter the **Mount path**
7. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({
  volumes: [
    { volumeId: 'training-data', mountPath: '/mnt/data' },
    { volumeId: 'checkpoints', mountPath: '/mnt/checkpoints', subpath: 'run-1' },
    { volumeId: 'corp-data', mountPath: '/mnt/corp', readOnly: true },
  ],
})
```

| **Parameter** | **Description** |
| --- | --- |
| `volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes |
| `volumes[].volumeId` | Sets the volume to mount.<br />**Required**<br />**Format:** a volume name or ID |
| `volumes[].mountPath` | Sets the path of the mount inside the sandbox.<br />**Required**<br />**Format:** an absolute path without control characters or .., other than / and paths at or under /bin, /boot, /dev, /etc, /lib, /lib32, /lib64, /mnt/scratch, /overlay, /proc, /sbin, /sys, and /usr |
| `volumes[].subpath` | Sets the part of the volume that appears at the mount path: a directory of a disk volume, or a key prefix under the prefix of a bucket volume.<br />**Maximum:** 511 bytes, together with the prefix of a bucket volume<br />**Format:** a relative path with no empty, current-directory, or parent-directory segments |
| `volumes[].readOnly` | Mounts the volume without write access.<br />**Default:** `false` |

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ volumes: [{ volumeId: 'training-data', mountPath: '/mnt/data' }] })
const volume = await daytona.v2.volumes.get('training-data')

// Use a new request ID for each pull, and the same ID to read its result
let result = await sandbox.volumes.pull(volume.id, { requestId: 'refresh-42', timeoutSeconds: 10 })
while (result.status === 'pending') {
  result = await sandbox.volumes.pull(volume.id, { requestId: 'refresh-42', timeoutSeconds: 10 })
}
console.log(result.status, result.manifestId)
```

| **Parameter** | **Description** |
| --- | --- |
| `volumeId` | Sets the attached volume to pull.<br />**Required**<br />**Format:** a volume ID |
| `requestId` | Sets the identity of the pull.<br />**Required**<br />**Format:** 1 to 128 ASCII letters, digits, underscores, and hyphens |
| `timeoutSeconds` | Sets how many seconds to wait for the pull.<br />**Default:** `30`<br />**Minimum:** `0`<br />**Value:** `0` for no wait, above `2147483.647` for no deadline |

## Bucket volume data

Object storage is storage that keeps data as whole objects in a bucket, read and written over the network instead of as blocks on a disk. Every client of the bucket sees the same objects. A filesystem mounted on a bucket shows each object as a file and turns each read or write into a request to the bucket.

The data of a bucket volume is the bucket itself, and the sandbox reads and writes its objects directly, with no local copy. Each file is an object in the bucket, written from start to end and replaced as a whole, never changed in place.

Use a bucket volume when other sandboxes and clients must see each change at once, and a disk volume for many small files. A writer that exits early stores the bytes written so far, so write a marker file last.

## Operations

Operations on volumes are the reads and deletes made on storage that already exists. They show what storage is held and remove storage that is no longer needed.

### List volumes

List volumes to see the volumes of a project and their state. A list returns the stored resources of one kind, one page at a time.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
let cursor: string | undefined
do {
  const page = await daytona.v2.volumes.list({ limit: 50, cursor })
  for (const v of page.items) {
    console.log(v.id, v.name, v.type, v.status)
  }
  cursor = page.nextCursor // undefined on the last page
} while (cursor)
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

##### Iterate over all volumes

Iterate over all volumes to read every volume of the project without handling page cursors. Iteration over a paginated list reads one page after another until no page remains.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
for await (const v of daytona.v2.volumes.iter()) {
  console.log(v.id, v.name, v.type, v.status)
}
```

### Search volumes

Search volumes to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const page = await daytona.v2.volumes.search({ types: 'disk', sort: 'used_bytes' })
for (const volume of page.items) {
  console.log(volume.id, volume.name, volume.status)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `createdEndAt` | Filters by creation time, exclusive upper bound.<br />**Format:** a Date or an RFC 3339 string |
| `createdStartAt` | Filters by creation time, inclusive lower bound.<br />**Format:** a Date or an RFC 3339 string |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of a previous page with the same filters and sort |
| `imported` | Returns volumes imported by the [migration from Daytona v0](../platform/migrate-from-v0.md) when `true`, and native volumes when `false`.<br />**Default:** both |
| `lastUsedEndAt` | Filters by last-use time, exclusive upper bound.<br />**Format:** a Date or an RFC 3339 string |
| `lastUsedStartAt` | Filters by last-use time, inclusive lower bound.<br />**Format:** a Date or an RFC 3339 string |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `name` | Matches one volume name exactly. |
| `namePrefix` | Matches the names that start with this prefix, with letter case. |
| `order` | Sets the sort order.<br />**Default:** `desc`<br />**Value:** `asc` or `desc` |
| `q` | Matches free text against any part of the name, ignoring letter case, or one volume ID exactly. |
| `sort` | Sets the sort field.<br />**Default:** `created_at`<br />**Value:** `created_at`, `updated_at`, `name`, `used_bytes`, `last_used_at`, or `size_gib` |
| `statuses` | Filters by status.<br />**Format:** one status or a list of statuses<br />**Value:** `ready`, `deleting`, or `error` |
| `types` | Filters by volume type.<br />**Format:** one type or a list of types<br />**Value:** `disk` or `bucket` |
| `updatedEndAt` | Filters by last-modified time, exclusive upper bound.<br />**Format:** a Date or an RFC 3339 string |
| `updatedStartAt` | Filters by last-modified time, inclusive lower bound.<br />**Format:** a Date or an RFC 3339 string |

### Get a volume

Get a volume to read its details. A get returns the stored record of a single resource, as the service holds it.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const volume = await daytona.v2.volumes.get('training-data')
console.log(volume.type, volume.status, volume.sizeGib, volume.usedBytes, volume.usedBytesAt)

// Create the disk volume if it does not exist
const cache = await daytona.v2.volumes.get('scratch-cache', { create: true })
```

| **Parameter** | **Description** |
| --- | --- |
| `nameOrId` | Sets the volume to get.<br />**Required**<br />**Format:** a volume name or ID |
| `create` | Creates a disk volume with this name and the default size when none exists.<br />**Default:** `false` |
| `idOnly` | Resolves the value only as an ID, without a name fallback.<br />**Default:** `false` |

### Delete volumes

Delete a volume to remove it from the project once no sandbox needs its data. A delete releases storage that is no longer needed.

1. Go to [Daytona Volumes ↗](https://app.daytona.com/dashboard/volumes)
2. Open the actions menu of the volume
3. Click **Delete**
4. Click **Delete** in the confirmation dialog

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
await daytona.v2.volumes.delete('training-data')
```

| **Parameter** | **Description** |
| --- | --- |
| `nameOrId` | Sets the volume to delete.<br />**Required**<br />**Format:** a volume name or ID |
| `idOnly` | Resolves the value only as an ID, without a name fallback.<br />**Default:** `false` |

## Permissions

Volumes are scoped to a project. A volume cannot be attached to a sandbox in another project. Three permissions govern access. You can grant them to an [organization role](./organizations.md) or an [API key](./api-keys.md).

A create of an external bucket volume also requires permission to read secrets, because the volume references project secrets. A volume pull runs through the toolbox of the sandbox and requires the sandbox write permission. The [audit logs](./audit-logs.md) record volume creates and deletes.

| **Permission**       | **Grants**                                        |
| -------------------- | ------------------------------------------------- |
| **`read:volumes`**   | List, search, and get volumes                     |
| **`write:volumes`**  | Create volumes, and get volumes with create set   |
| **`delete:volumes`** | Delete volumes                                    |
