# Volume (TypeScript SDK reference)

## Contents

- [VolumesService](#volumesservice)
- [SandboxVolumesService](#sandboxvolumesservice)
- [PullVolumeOptions](#pullvolumeoptions)
- [PullVolumeResult](#pullvolumeresult)
- [ListVolumesOptions](#listvolumesoptions)
- [SearchVolumesOptions](#searchvolumesoptions)
- [Volume](#volume)
- [GetVolumeOptions](#getvolumeoptions)
- [CreateVolumeOptions](#createvolumeoptions)
- [BucketOptions](#bucketoptions)
- [DeleteVolumeOptions](#deletevolumeoptions)
- [VolumeMount](#volumemount)
- [VolumeState](#volumestate)
- [VolumeType](#volumetype)
- [PullVolumeStatus](#pullvolumestatus)

## VolumesService

Manage named volumes and attach them with `create({ volumes })`.

### Constructors

#### Constructor

```ts
new VolumesService(token: Internal, init: never): VolumesService;
```

Built by the SDK: get it from the client or a sandbox.

**Parameters**:

- `token` _Internal_
- `init` _never_

**Returns**:

- `VolumesService`

### Methods

#### create()

```ts
create(options: CreateVolumeOptions): Promise<Volume>;
```

Creates a volume; without `type` the server chooses its type.

**Parameters**:

- `options` _CreateVolumeOptions_

**Returns**:

- `Promise<Volume>`

#### delete()

```ts
delete(nameOrId: string, options: DeleteVolumeOptions = {}): Promise<void>;
```

Requests deletion and returns once the API accepts it.

**Parameters**:

- `nameOrId` _string_
- `options` _DeleteVolumeOptions = \{\}_

**Returns**:

- `Promise<void>`

#### get()

```ts
get(nameOrId: string, options: GetVolumeOptions = {}): Promise<Volume>;
```

Get a volume by id or name; optionally create it when absent.

`create: true` creates the volume named `nameOrId` when none is found.
When another caller creates that name first (the create answers 409
`CONFLICT`), the volume is read again by name, a few times over about a
second, and returned; the conflict is thrown if it never becomes
readable. Any other error is thrown as it is.

**Parameters**:

- `nameOrId` _string_
- `options` _GetVolumeOptions = \{\}_

**Returns**:

- `Promise<Volume>`

#### iter()

```ts
iter(options: ListVolumesOptions = {}): AsyncIterable<Volume>;
```

**Parameters**:

- `options` _ListVolumesOptions = \{\}_

**Returns**:

- `AsyncIterable<Volume>`

#### list()

```ts
list(options: ListVolumesOptions = {}): Promise<ListResult<Volume>>;
```

**Parameters**:

- `options` _ListVolumesOptions = \{\}_

**Returns**:

- `Promise<ListResult<Volume>>`

#### search()

```ts
search(options: SearchVolumesOptions = {}): Promise<SearchResult<Volume>>;
```

**Parameters**:

- `options` _SearchVolumesOptions = \{\}_

**Returns**:

- `Promise<SearchResult<Volume>>`

***

## SandboxVolumesService

Pull attached volumes in this sandbox; distinct from the platform volume service.

### Constructors

#### Constructor

```ts
new SandboxVolumesService(token: Internal, init: never): SandboxVolumesService;
```

Built by the SDK: get it from the client or a sandbox.

**Parameters**:

- `token` _Internal_
- `init` _never_

**Returns**:

- `SandboxVolumesService`

### Methods

#### pull()

```ts
pull(volumeId: string, options: PullVolumeOptions): Promise<PullVolumeResult>;
```

Submit/check a pull. A wait up to 30 seconds is one request; a longer one
is spent in rounds of at most 30 seconds while the result is `pending`.
The SDK never retries an error returned to it, and never generates an identity.
`volumeId` is the attached volume's `vol_` ID or its UUID.

**Parameters**:

- `volumeId` _string_
- `options` _PullVolumeOptions_

**Returns**:

- `Promise<PullVolumeResult>`

***

## PullVolumeOptions

**Properties**:

- `requestId` _string_ - Caller-owned identity. Retain it when checking pending work or retrying.
- `timeoutSeconds?` _number_ - Wait in seconds; omitted means 30. Does not cancel work. Zero submits a
  new requestId, or returns a known one's last outcome without retrying it;
  during a wait above zero the sandbox itself retries pending, unavailable or
  rate-limited work. Up to 30 seconds is one request the sandbox holds for that long. A longer wait
  is spent in rounds of at most 30 seconds with the same requestId while the
  result is `pending` (a value above 2,147,483.647, about 24.8 days, is no
  deadline), so no request stays open for the whole wait.

***

## PullVolumeResult

**Properties**:

- `manifestId?` _string_
- `requestId` _string_
- `status` _PullVolumeStatus_
- `rawStatus` _string_

***

## ListVolumesOptions

**Properties**:

- `cursor?` _string_
- `limit?` _number_

***

## SearchVolumesOptions

**Properties**:

- `q?` _string \| null_
- `name?` _string \| null_
- `namePrefix?` _string \| null_
- `createdStartAt?` _SearchTimestamp \| null_
- `createdEndAt?` _SearchTimestamp \| null_
- `updatedStartAt?` _SearchTimestamp \| null_
- `updatedEndAt?` _SearchTimestamp \| null_
- `sort?` _'created_at' \| 'updated_at' \| 'name' \| 'used_bytes' \| 'last_used_at' \| 'size_gib' \| null_
- `order?` _SearchOrder \| null_
- `cursor?` _string \| null_
- `limit?` _number \| null_
- `types?` _Exclude\<VolumeType, 'unknown'\> \| readonly Exclude\<VolumeType, 'unknown'\>\[\] \| null_
- `statuses?` _'ready' \| 'deleting' \| 'error' \| readonly ('ready' \| 'deleting' \| 'error')\[\] \| null_
- `imported?` _boolean \| null_
- `lastUsedStartAt?` _SearchTimestamp \| null_
- `lastUsedEndAt?` _SearchTimestamp \| null_

***

## Volume

A volume that preserves files between sandboxes.

**Properties**:

- `id` _string_
- `name` _string_
- `type` _VolumeType_
- `rawType` _string_
- `sizeGib?` _number_
- `status` _VolumeState_
- `rawStatus` _string_
- `error?` _string_
- `createdAt` _string_
- `updatedAt` _string_
- `lastUsedAt?` _string_
- `options?` _Readonly\<Record\<string, JsonValue\>\>_
- `usedBytes?` _number_
- `usedBytesAt?` _string_

***

## GetVolumeOptions

**Properties**:

- `create?` _boolean_
- `idOnly?` _boolean_

***

## CreateVolumeOptions

**Properties**:

- `name` _string_
- `sizeGib?` _number_ - Disk volumes only; omitted uses the server default.
- `type?` _Exclude\<VolumeType, 'unknown'\>_ - Omitted lets the server choose the volume's type (`bucket` when `bucket` is given).
- `bucket?` _BucketOptions_ - An existing S3-compatible bucket of yours to mount as a bucket volume;
  without it, a bucket volume uses a platform-managed bucket.

***

## BucketOptions

An existing S3-compatible bucket for `volumes.create({ bucket })`.

The platform reaches the bucket either with two project secret names,
`accessKeySecret` and `secretKeySecret` (the secrets holding the access key
and the secret key), or, for an AWS bucket, with `roleArn` alone: an IAM
role the platform assumes with your organization ID as its external ID.

**Properties**:

- `name` _string_
- `endpoint?` _string_ - A non-AWS S3 endpoint (`http(s)://…`); omitted means AWS.
- `region?` _string_ - The bucket's S3 region (not a Daytona region); omitted uses the default bucket region.
- `prefix?` _string_ - The key prefix the volume is scoped to.
- `pathStyle?` _boolean_ - Path-style bucket addressing; `false` when omitted.
- `accessKeySecret?` _string_
- `secretKeySecret?` _string_
- `roleArn?` _string_

***

## DeleteVolumeOptions

**Properties**:

- `idOnly?` _boolean_

***

## VolumeMount

**Properties**:

- `volumeId` _string_ - The volume's `vol_` ID or its name.
- `mountPath` _string_ - An absolute path with no `..` component. The API normalizes it (repeated
  slashes, `.` components and a trailing slash are removed) and refuses `/`
  and any path on or beneath `/bin`, `/boot`, `/dev`, `/etc`, `/lib`,
  `/lib32`, `/lib64`, `/mnt/scratch`, `/overlay`, `/proc`, `/sbin`, `/sys`
  or `/usr`, or one with a control character: the create throws
  `BadRequestError` (400).
- `subpath?` _string_
- `readOnly?` _boolean_ - Mount without write access. Only bucket volumes support `true`.

***

## VolumeState

```ts
type VolumeState = (typeof API_VOLUME_STATUSES)[number] | 'unknown'
```

***

## VolumeType

```ts
type VolumeType = (typeof API_VOLUME_TYPES)[number] | 'unknown'
```

***

## PullVolumeStatus

```ts
type PullVolumeStatus = 'pulled' | 'unchanged' | 'pending' | 'unknown'
```
