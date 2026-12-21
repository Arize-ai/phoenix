# Volumes (TypeScript SDK)

Persistent storage that exists independently of any sandbox.

Volumes are storage that exists independently of any one sandbox that uses it. A volume is mounted into a sandbox as a directory, and its data outlives the sandbox. A volume carries files between successive sandboxes and lets several sandboxes share it.

Daytona keeps each volume as storage of a project rather than of any sandbox, and a sandbox that attaches it sees it as a directory. The volume and its files last until the volume is deleted, whatever happens to the sandboxes that attach it.

Use volumes to keep files across sandboxes and to share data between sandboxes that run at the same time. To carry the memory of a running sandbox as well as its files, [create a snapshot](./snapshots.md) instead.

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

- **Results that outlive the sandbox.** A sandbox writes its output to a volume, and the data stays after the sandbox is deleted. A sandbox created later attaches the same volume and reads the results.

- **Shared datasets and model weights.** A dataset or a set of weights is written to a volume once, and every sandbox that needs it attaches the volume instead of downloading it again. Several sandboxes can attach the same volume at once.

- **Caches across runs.** Package, build, and model caches on a volume carry over to the next sandbox, so it skips the downloads and builds the previous one already did. Each sandbox reads and writes its cache at local disk speed.

- **Data in your own bucket.** An external bucket volume mounts a bucket you already use. Sandbox code reads and writes it as files, and the access keys never enter the sandbox.

- **Read-only inputs.** A bucket volume mounted read-only gives untrusted code access to input data that it cannot change or delete.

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
const volume = await daytona.v2.volumes.create({ name: 'training-data', sizeGib: 200 }) // [!code highlight] [!code word:volumes.create:1]
console.log(volume.id, volume.status)
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the volume name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search |
| `sizeGib` | Sets the capacity of a disk volume in GiB.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `1000`<br />**Only with:** type `disk` |
| `type` | Sets the volume type.<br />**Default:** `'disk'`<br />**Value:** `disk` or `bucket` |

> **Notes:**
>
> - **Effects:** The response holds the volume in the `ready` status, so a sandbox can attach it at once.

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
const volume = await daytona.v2.volumes.create({ name: 'shared-outputs', type: 'bucket' }) // [!code highlight] [!code word:type:1]
console.log(volume.id, volume.status)
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the volume name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search |
| `type` | Sets the volume type.<br />**Default:** `'disk'`<br />**Value:** `disk` or `bucket` |

> **Notes:**
>
> - **Effects:** The response holds the volume in the `ready` status, so a sandbox can attach it at once.

### External bucket volumes

External bucket volumes are mounts of a bucket that its user owns on an object storage service. The volume points at the bucket and does not own it.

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
7. Select **IAM role** in **Access**, to use an IAM role with AWS S3
8. Enter the bucket name in **Bucket name**
9. Enter the endpoint URL in **Endpoint**, for any provider other than AWS S3
10. Enter the access key secret name in **Access key — secret name**, for access keys
11. Enter the secret key secret name in **Secret key — secret name**, for access keys
12. Enter the role ARN in **IAM Role ARN**, for an IAM role
13. Click **Create**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const volume = await daytona.v2.volumes.create({ // [!code highlight]
  name: 'corp-data', // [!code highlight]
  bucket: { // [!code highlight] [!code word:bucket:1]
    name: 'corp-data', // [!code highlight]
    region: 'us-east-1', // [!code highlight]
    prefix: 'datasets/', // [!code highlight]
    accessKeySecret: 'AWS_KEY', // [!code highlight]
    secretKeySecret: 'AWS_SECRET', // [!code highlight]
  }, // [!code highlight]
}) // [!code highlight]
console.log(volume.id, volume.status)
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the volume name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search |
| `bucket` | Sets your bucket.<br />**Required** |
| `bucket.name` | Sets the name of your bucket.<br />**Required**<br />**Format:** 3 to 63 lowercase letters, digits, periods, and hyphens, starting and ending with a letter or digit |
| `bucket.accessKeySecret` | Sets the project secret that holds the access key.<br />**Required** without bucket.roleArn<br />**Format:** a project secret name<br />**Only with:** no bucket.roleArn |
| `bucket.secretKeySecret` | Sets the project secret that holds the secret key.<br />**Required** without bucket.roleArn<br />**Format:** a project secret name<br />**Only with:** no bucket.roleArn |
| `bucket.roleArn` | Sets the IAM role that Daytona assumes to reach the bucket, with your organization ID as the external ID.<br />**Required** without bucket.accessKeySecret and bucket.secretKeySecret<br />**Maximum:** 2048 characters<br />**Format:** an IAM role ARN, such as arn:aws:iam::123456789012:role/daytona-bucket<br />**Only with:** no bucket.endpoint, bucket.accessKeySecret, or bucket.secretKeySecret |
| `bucket.region` | Sets the S3 region of the bucket.<br />**Default:** the default bucket region of the deployment<br />**Format:** 1 to 64 lowercase letters, digits, and hyphens |
| `bucket.endpoint` | Sets the endpoint of an S3-compatible service.<br />**Default:** AWS S3<br />**Format:** an http or https URL with a public host |
| `bucket.pathStyle` | Sends requests with path-style addressing instead of virtual-hosted addressing.<br />**Default:** `false` |
| `bucket.prefix` | Limits the volume to keys under a prefix.<br />**Maximum:** 511 characters<br />**Format:** a relative path with no empty, current-directory, or parent-directory segments |
| `type` | Sets the volume type.<br />**Default:** `'bucket'` when bucket is set<br />**Value:** `bucket` |

> **Notes:**
>
> - **Prerequisites:** The access key and secret key secrets must be project secrets whose allowed domains hold the bucket host from the table in [external bucket volumes](#external-bucket-volumes). An IAM role must accept your organization ID as the external ID in its trust policy, and must allow s3:ListBucket, s3:GetBucketLocation, and s3:GetObject, and to write also s3:PutObject, s3:DeleteObject, s3:AbortMultipartUpload, and s3:ListMultipartUploadParts.

## Attach volumes

Attach a volume to make its data appear as a directory at a path inside a sandbox. Programs in the sandbox read and write the volume as ordinary files.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Environment** section
4. Click **Attach volume**
5. Select the volume
6. Enter the **Mount path**
7. Click **Create Sandbox**

### Volume

Attach one volume to make all its data appear at one path in the sandbox.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ // [!code highlight]
  // [!code word:volumeId:1]
  volumes: [{ volumeId: 'training-data', mountPath: '/mnt/data' }], // [!code highlight] [!code word:volumes:1]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes |
| `volumes[].volumeId` | Sets the volume to mount.<br />**Required**<br />**Format:** a volume name or ID, at most once per sandbox |
| `volumes[].mountPath` | Sets the path of the mount inside the sandbox.<br />**Required**<br />**Format:** an absolute path without control characters or .., and not / or a path at or under /bin, /boot, /dev, /etc, /lib, /lib32, /lib64, /mnt/scratch, /overlay, /proc, /sbin, /sys, or /usr, at most once per sandbox and not under another mount path |

> **Notes:**
>
> - **Compatibility:** A sandbox attaches volumes only when it is created.
> - **Limits:** A file in a bucket volume is written from start to end and replaced as a whole, never changed in place. A writer that exits early stores the bytes written so far, so write a marker file last.
> - **Effects:** A disk volume appears as its latest published commit, so [pull the volume](#pull-volume-changes) to see changes that other sandboxes commit later.

### Subpath

Attach one directory of a volume instead of the whole volume, so the sandbox sees only that part of its data.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ // [!code highlight]
  volumes: [{ volumeId: 'checkpoints', mountPath: '/mnt/checkpoints', subpath: 'run-1' }], // [!code highlight] [!code word:subpath:1]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes |
| `volumes[].volumeId` | Sets the volume to mount.<br />**Required**<br />**Format:** a volume name or ID, at most once per sandbox |
| `volumes[].mountPath` | Sets the path of the mount inside the sandbox.<br />**Required**<br />**Format:** an absolute path without control characters or .., and not / or a path at or under /bin, /boot, /dev, /etc, /lib, /lib32, /lib64, /mnt/scratch, /overlay, /proc, /sbin, /sys, or /usr, at most once per sandbox and not under another mount path |
| `volumes[].subpath` | Sets the part of the volume that appears at the mount path: a directory of a disk volume, or a key prefix under the prefix of a bucket volume.<br />**Maximum:** 511 bytes, together with the prefix of a bucket volume<br />**Format:** a relative path with no empty, current-directory, or parent-directory segments |

> **Notes:**
>
> - **Compatibility:** A sandbox attaches volumes only when it is created.
> - **Effects:** A subpath that does not exist in a disk volume is created as an empty directory.

### Read-only volume

Attach a bucket volume without write access, so the sandbox reads its files but cannot change them.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Environment** section
4. Click **Attach volume**
5. Select the bucket volume
6. Enter the **Mount path**
7. Select **Mount read-only**
8. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ // [!code highlight]
  volumes: [{ volumeId: 'corp-data', mountPath: '/mnt/corp', readOnly: true }], // [!code highlight] [!code word:readOnly:1]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes |
| `volumes[].volumeId` | Sets the volume to mount.<br />**Required**<br />**Format:** a volume name or ID, at most once per sandbox |
| `volumes[].mountPath` | Sets the path of the mount inside the sandbox.<br />**Required**<br />**Format:** an absolute path without control characters or .., and not / or a path at or under /bin, /boot, /dev, /etc, /lib, /lib32, /lib64, /mnt/scratch, /overlay, /proc, /sbin, /sys, or /usr, at most once per sandbox and not under another mount path |
| `volumes[].readOnly` | Mounts the volume without write access.<br />**Default:** `false`<br />**Only with:** a bucket volume |

> **Notes:**
>
> - **Effects:** Daytona enforces the read-only mount outside the sandbox, so even a process running as root cannot write to it.

### Several volumes

Attach several volumes at once, each at a path of its own.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Environment** section
4. Click **Attach volume**
5. Select the first volume
6. Enter the **Mount path** of the first volume
7. Click **Attach volume**
8. Select the second volume
9. Enter the **Mount path** of the second volume
10. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ // [!code highlight]
  volumes: [ // [!code highlight] [!code word:volumes:1]
    { volumeId: 'training-data', mountPath: '/mnt/data' }, // [!code highlight] [!code word:volumeId:1]
    { volumeId: 'checkpoints', mountPath: '/mnt/checkpoints' }, // [!code highlight] [!code word:volumeId:1]
  ], // [!code highlight]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes |
| `volumes[].volumeId` | Sets the volume to mount.<br />**Required**<br />**Format:** a volume name or ID, at most once per sandbox |
| `volumes[].mountPath` | Sets the path of the mount inside the sandbox.<br />**Required**<br />**Format:** an absolute path without control characters or .., and not / or a path at or under /bin, /boot, /dev, /etc, /lib, /lib32, /lib64, /mnt/scratch, /overlay, /proc, /sbin, /sys, or /usr, at most once per sandbox and not under another mount path |

> **Notes:**
>
> - **Compatibility:** A sandbox attaches volumes only when it is created.

## Disk volume data

Disk-cached remote storage is remote storage that a client reads and writes through a copy on its local disk. The first read of a file fetches it, and later reads and writes use the local copy. Changes reach the storage only when they are written back, so other clients see them later.

The data of a disk volume is a shared set of files, which each sandbox reads and writes as a local filesystem in a copy of its own. The changes of each sandbox join the shared files, and other sandboxes see them later.

Use a disk volume for files that each sandbox reads and writes on its own. To see the changes that other sandboxes make while a sandbox runs, [pull the volume](#pull-volume-changes). Each sandbox then works on its files at local disk speed.

| **Data**                                                              | **Commit**                                                                                                  |
| --------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| File contents, directories, symbolic links, and hard links            | Stored.                                                                                                     |
| Permission modes and modification times                               | Stored.                                                                                                     |
| File owners                                                           | Not stored by default, so files come back owned by root, and stored from a sandbox when a deployment setting enables them or the volume already stores them. |
| Named pipes                                                           | Stored only when the volume stores file owners.             |
| Sockets, device nodes, and extended attributes                        | Not stored.                                                                                                 |
| Holes in sparse files                                                 | Stored as zeros, so a sparse file takes its full size in each sandbox's copy and in the volume's reported size. |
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

Pull a volume to bring changes that others committed into a local copy, without restarting the sandbox that holds it. A pull fetches the changes made elsewhere and applies them to the local copy.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ volumes: [{ volumeId: 'training-data', mountPath: '/mnt/data' }] })
const volume = await daytona.v2.volumes.get('training-data')

// Use a new request ID for each pull, and the same ID to read its result
let result = await sandbox.volumes.pull(volume.id, { requestId: 'refresh-42', timeoutSeconds: 10 }) // [!code highlight] [!code word:volumes.pull:1]
while (result.status === 'pending') {
  result = await sandbox.volumes.pull(volume.id, { requestId: 'refresh-42', timeoutSeconds: 10 }) // [!code highlight] [!code word:volumes.pull:1]
}
console.log(result.status, result.manifestId)
```

| **Parameter** | **Description** |
| --- | --- |
| `volumeId` | Sets the attached volume to pull.<br />**Required**<br />**Format:** a volume ID |
| `requestId` | Sets the identity of the pull.<br />**Required**<br />**Format:** 1 to 128 ASCII letters, digits, underscores, and hyphens |
| `timeoutSeconds` | Sets how many seconds to wait for the pull.<br />**Default:** `30`<br />**Minimum:** `0`<br />**Value:** `0` for no wait, above `2147483.647` for no deadline |

> **Notes:**
>
> - **Compatibility:** A pull works only for a disk volume attached to a sandbox.
> - **Recovery:** If the wait ends while the pull is `pending`, send the same request ID again to read its result, because the end of a wait does not cancel the pull.

## Bucket volume data

Object storage is storage that keeps data as whole objects in a bucket, read and written over the network instead of as blocks on a disk. A filesystem mounted on a bucket shows each object as a file and turns each read or write into a request to the bucket.

The data of a bucket volume is the bucket itself, and the sandbox reads and writes its objects directly, with no local copy. Each file of the volume is an object in the bucket, and every client of the bucket sees the same files.

Use a bucket volume when other sandboxes and clients must see each change at once. For many small files, use a [disk volume](#disk-volume-data) instead. Every reader then works from the same files as the writer.

## Operations

Operations on volumes are the reads and deletes made on storage that already exists. They show what storage is held and remove storage that is no longer needed.

### List volumes

List volumes to see the volumes of a project and their state. A list returns the stored records of one kind of resource, one page at a time.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
let cursor: string | undefined
do {
  const page = await daytona.v2.volumes.list({ limit: 50, cursor }) // [!code highlight] [!code word:volumes.list:1]
  for (const v of page.items) {
    console.log(v.id, v.name, v.type, v.status)
  }
  cursor = page.nextCursor // undefined on the last page
} while (cursor)
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

##### Iterate over all volumes

Iterate over all volumes to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
for await (const v of daytona.v2.volumes.iter()) { // [!code highlight] [!code word:volumes.iter:1]
  console.log(v.id, v.name, v.type, v.status)
}
```

### Search volumes

Search volumes to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

1. Go to [Daytona Volumes ↗](https://app.daytona.com/dashboard/volumes)
2. Enter the query in the search field

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const page = await daytona.v2.volumes.search({ types: 'disk', sort: 'used_bytes' }) // [!code highlight] [!code word:volumes.search:1]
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
| `order` | Sets the sort order.<br />**Default:** `'desc'`<br />**Value:** `asc` or `desc` |
| `q` | Matches free text against any part of the name, ignoring letter case, or one volume ID exactly. |
| `sort` | Sets the sort field.<br />**Default:** `'created_at'`<br />**Value:** `created_at`, `updated_at`, `name`, `used_bytes`, `last_used_at`, or `size_gib` |
| `statuses` | Filters by status.<br />**Format:** one status or a list of statuses<br />**Value:** `ready`, `deleting`, or `error` |
| `types` | Filters by volume type.<br />**Format:** one type or a list of types<br />**Value:** `disk` or `bucket` |
| `updatedEndAt` | Filters by last-modified time, exclusive upper bound.<br />**Format:** a Date or an RFC 3339 string |
| `updatedStartAt` | Filters by last-modified time, inclusive lower bound.<br />**Format:** a Date or an RFC 3339 string |

### Get a volume

Get a volume to read its details. A get returns the stored record of a single resource, as the service holds it.

1. Go to [Daytona Volumes ↗](https://app.daytona.com/dashboard/volumes)
2. Enter the name in the search field

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const volume = await daytona.v2.volumes.get('training-data') // [!code highlight] [!code word:volumes.get:1]
console.log(volume.type, volume.status, volume.sizeGib, volume.usedBytes, volume.usedBytesAt)

// Create the disk volume if it does not exist
const cache = await daytona.v2.volumes.get('scratch-cache', { create: true }) // [!code highlight] [!code word:volumes.get:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `nameOrId` | Sets the volume to get.<br />**Required**<br />**Format:** a volume name or ID |
| `create` | Creates a disk volume with this name and the default size when none exists.<br />**Default:** `false`<br />**Only with:** idOnly `false` |
| `idOnly` | Resolves the value only as an ID, without a name fallback.<br />**Default:** `false` |

### Delete volumes

Delete a volume to remove it from the project once no sandbox needs its data. A delete releases storage that is no longer needed.

1. Go to [Daytona Volumes ↗](https://app.daytona.com/dashboard/volumes)
2. Open the actions menu of the volume
3. Click **Delete**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
await daytona.v2.volumes.delete('training-data') // [!code highlight] [!code word:volumes.delete:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `nameOrId` | Sets the volume to delete.<br />**Required**<br />**Format:** a volume name or ID |
| `idOnly` | Resolves the value only as an ID, without a name fallback.<br />**Default:** `false` |

> **Notes:**
>
> - **Prerequisites:** Every sandbox that attaches the volume, stopped ones included, must be deleted and its teardown finished.
> - **Effects:** The volume stays in the `deleting` status until its storage is removed. Deleting a managed bucket volume deletes its bucket, and deleting an external bucket volume leaves the bucket and its objects in place.

## Permissions

Volumes are scoped to a project. A volume cannot be attached to a sandbox in another project. Three permissions govern access. You can grant them to an [organization role](./organizations.md) or an [API key](./api-keys.md).

A create of an external bucket volume that names project secrets also requires permission to read secrets. A volume pull runs through the toolbox of the sandbox and requires the sandbox write permission. The [audit logs](./audit-logs.md) record volume creates and deletes.

| **Permission**       | **Grants**                                        |
| -------------------- | ------------------------------------------------- |
| **`read:volumes`**   | List, search, and get volumes                     |
| **`write:volumes`**  | Create volumes, and get volumes with create set   |
| **`delete:volumes`** | Delete volumes                                    |
