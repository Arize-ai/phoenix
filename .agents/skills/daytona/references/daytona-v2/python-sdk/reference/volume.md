# Volume (Python SDK reference)

## Contents

- [SandboxVolumesService](#sandboxvolumesservice)
- [AsyncSandboxVolumesService](#asyncsandboxvolumesservice)
- [VolumesService](#volumesservice)
- [AsyncVolumesService](#asyncvolumesservice)
- [PullVolumeResult](#pullvolumeresult)
- [VolumeMount](#volumemount)
- [Volume](#volume)
- [BucketOptions](#bucketoptions)
- [PullVolumeStatus](#pullvolumestatus)
- [VolumeState](#volumestate)
- [VolumeType](#volumetype)
- [VolumeSearchSort](#volumesearchsort)
- [VolumeSearchStatus](#volumesearchstatus)

## SandboxVolumesService

```python
class SandboxVolumesService()
```

Pull attached volumes, separate from the root platform volume service.

#### SandboxVolumesService.\_\_init\_\_

```python
def __init__() -> None
```

#### SandboxVolumesService.pull

```python
def pull(volume_id: str,
         /,
         *,
         request_id: str,
         timeout: Optional[float] = None) -> PullVolumeResult
```

Submit/check a pull; `timeout` is the wait in seconds (default 30).

`volume_id` is the attached volume's `vol_` ID or its UUID. Zero
does not wait: it submits a new request_id, or returns a known one's
last outcome without retrying it; during a timeout above zero the
sandbox itself retries pending, unavailable or rate-limited work. Up to
30 seconds is one request that the sandbox holds for that long. A
longer timeout is waited out in rounds of at most 30 seconds with the
same `request_id` while the result is `pending` (a value above
2,147,483.647, about 24.8 days, means no deadline), so no request stays
open for the whole wait.
Expiry does not cancel work. The SDK never retries an error returned to
it, and never generates an identity.

## AsyncSandboxVolumesService

```python
class AsyncSandboxVolumesService()
```

Pull attached volumes, separate from the root platform volume service.

#### AsyncSandboxVolumesService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncSandboxVolumesService.pull

```python
async def pull(volume_id: str,
               /,
               *,
               request_id: str,
               timeout: Optional[float] = None) -> PullVolumeResult
```

Submit/check a pull; `timeout` is the wait in seconds (default 30).

`volume_id` is the attached volume's `vol_` ID or its UUID. Zero
does not wait: it submits a new request_id, or returns a known one's
last outcome without retrying it; during a timeout above zero the
sandbox itself retries pending, unavailable or rate-limited work. Up to
30 seconds is one request that the sandbox holds for that long. A
longer timeout is waited out in rounds of at most 30 seconds with the
same `request_id` while the result is `pending` (a value above
2,147,483.647, about 24.8 days, means no deadline), so no request stays
open for the whole wait.
Expiry does not cancel work. The SDK never retries an error returned to
it, and never generates an identity.

## VolumesService

```python
class VolumesService()
```

Volume management namespace.

#### VolumesService.\_\_init\_\_

```python
def __init__() -> None
```

#### VolumesService.create

```python
def create(*,
           name: str,
           size_gib: Optional[int] = None,
           type: Optional[Literal['disk', 'bucket']] = None,
           bucket: Optional[BucketOptions] = None) -> Volume
```

Create a volume.

`type` omitted lets the server choose the volume's type; `size_gib`
(disk volumes only) omitted uses the server default.

`bucket` mounts an existing S3-compatible bucket of yours as a
bucket volume (`type` omitted becomes `"bucket"`); without it, a
bucket volume uses a platform-managed bucket. Its credentials are two
project secret names or an IAM role ARN, never both; `size_gib` does
not apply to a bucket volume. Each is checked before any request.

#### VolumesService.delete

```python
def delete(name_or_id: str, /, *, id_only: bool = False) -> None
```

Request deletion by id or name and return once the API accepts it; `id_only` disables name lookup.

#### VolumesService.get

```python
def get(name_or_id: str, /, *, create: bool = False, id_only: bool = False) -> Volume
```

Fetch by id or name; `id_only` disables name fallback.

`create=True` creates the volume named `name_or_id` when none is
found. When another caller creates that name first (the create answers
409 `CONFLICT`), the volume is read again by name, a few times over
about a second, and returned; the conflict is raised if it never
becomes readable. Any other error is raised as it is.

#### VolumesService.iter

```python
def iter(*,
         cursor: Optional[str] = None,
         limit: Optional[int] = None) -> Iterator[Volume]
```

#### VolumesService.list

```python
def list(*,
         cursor: Optional[str] = None,
         limit: Optional[int] = None) -> ListResult[Volume]
```

List volumes through search, falling back where search is not served.

#### VolumesService.search

```python
def search(*,
           q: Optional[str] = None,
           name: Optional[str] = None,
           name_prefix: Optional[str] = None,
           types: Optional[Union[Literal['disk', 'bucket'], Sequence[Literal['disk', 'bucket']]]] = None,
           statuses: Optional[Union[VolumeSearchStatus, Sequence[VolumeSearchStatus]]] = None,
           imported: Optional[bool] = None,
           created_start_at: Optional[SearchTimestamp] = None,
           created_end_at: Optional[SearchTimestamp] = None,
           updated_start_at: Optional[SearchTimestamp] = None,
           updated_end_at: Optional[SearchTimestamp] = None,
           last_used_start_at: Optional[SearchTimestamp] = None,
           last_used_end_at: Optional[SearchTimestamp] = None,
           sort: Optional[VolumeSearchSort] = None,
           order: Optional[SearchOrder] = None,
           cursor: Optional[str] = None,
           limit: Optional[int] = None) -> SearchResult[Volume]
```

Search volumes with server-side filters and cursor pagination.

## AsyncVolumesService

```python
class AsyncVolumesService()
```

Volume management namespace.

#### AsyncVolumesService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncVolumesService.list

```python
async def list(*,
               cursor: Optional[str] = None,
               limit: Optional[int] = None) -> ListResult[Volume]
```

List volumes through search, falling back where search is not served.

#### AsyncVolumesService.search

```python
async def search(*,
                 q: Optional[str] = None,
                 name: Optional[str] = None,
                 name_prefix: Optional[str] = None,
                 types: Optional[Union[Literal['disk', 'bucket'], Sequence[Literal['disk', 'bucket']]]] = None,
                 statuses: Optional[Union[VolumeSearchStatus, Sequence[VolumeSearchStatus]]] = None,
                 imported: Optional[bool] = None,
                 created_start_at: Optional[SearchTimestamp] = None,
                 created_end_at: Optional[SearchTimestamp] = None,
                 updated_start_at: Optional[SearchTimestamp] = None,
                 updated_end_at: Optional[SearchTimestamp] = None,
                 last_used_start_at: Optional[SearchTimestamp] = None,
                 last_used_end_at: Optional[SearchTimestamp] = None,
                 sort: Optional[VolumeSearchSort] = None,
                 order: Optional[SearchOrder] = None,
                 cursor: Optional[str] = None,
                 limit: Optional[int] = None) -> SearchResult[Volume]
```

Search volumes with server-side filters and cursor pagination.

#### AsyncVolumesService.iter

```python
async def iter(*,
               cursor: Optional[str] = None,
               limit: Optional[int] = None) -> AsyncIterator[Volume]
```

#### AsyncVolumesService.get

```python
async def get(name_or_id: str,
              /,
              *,
              create: bool = False,
              id_only: bool = False) -> Volume
```

Fetch by id or name; `id_only` disables name fallback.

`create=True` creates the volume named `name_or_id` when none is
found. When another caller creates that name first (the create answers
409 `CONFLICT`), the volume is read again by name, a few times over
about a second, and returned; the conflict is raised if it never
becomes readable. Any other error is raised as it is.

#### AsyncVolumesService.create

```python
async def create(*,
                 name: str,
                 size_gib: Optional[int] = None,
                 type: Optional[Literal['disk', 'bucket']] = None,
                 bucket: Optional[BucketOptions] = None) -> Volume
```

Create a volume.

`type` omitted lets the server choose the volume's type; `size_gib`
(disk volumes only) omitted uses the server default.

`bucket` mounts an existing S3-compatible bucket of yours as a
bucket volume (`type` omitted becomes `"bucket"`); without it, a
bucket volume uses a platform-managed bucket. Its credentials are two
project secret names or an IAM role ARN, never both; `size_gib` does
not apply to a bucket volume. Each is checked before any request.

#### AsyncVolumesService.delete

```python
async def delete(name_or_id: str, /, *, id_only: bool = False) -> None
```

Request deletion by id or name and return once the API accepts it; `id_only` disables name lookup.

## PullVolumeResult

```python
@dataclass(frozen=True, kw_only=True)
class PullVolumeResult()
```

**Attributes**:

- `request_id` _str_
- `status` _PullVolumeStatus_
- `raw_status` _str_
- `manifest_id` _Optional\[str\] = None_

## VolumeMount

```python
@dataclass(frozen=True, kw_only=True)
class VolumeMount()
```

Attach a volume to a sandbox.

`volume_id` is the volume's `vol_` id or its name. `mount_path` is an absolute path with no `..` component. The API
normalizes it (repeated slashes, `.` components and a trailing slash are
removed) and refuses `/` and any path on or beneath `/bin`, `/boot`,
`/dev`, `/etc`, `/lib`, `/lib32`, `/lib64`, `/mnt/scratch`,
`/overlay`, `/proc`, `/sbin`, `/sys` or `/usr`, or one with a
control character: the create raises
`daytona.v2.errors.BadRequestError` (400).

**Attributes**:

- `volume_id` _str_
- `mount_path` _str_
- `subpath` _Optional\[str\] = None_
- `read_only` _Optional\[bool\] = None_

## Volume

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class Volume()
```

**Attributes**:

- `id` _str_
- `name` _str_
- `type` _VolumeType_
- `raw_type` _str_
- `status` _VolumeState_
- `raw_status` _str_
- `created_at` _datetime_
- `updated_at` _datetime_
- `size_gib` _Optional\[int\] = None_
- `error` _Optional\[str\] = None_
- `last_used_at` _Optional\[datetime\] = None_
- `options` _Optional\[Mapping\[str, JsonValue\]\] = None_
- `used_bytes` _Optional\[int\] = None_
- `used_bytes_at` _Optional\[datetime\] = None_

## BucketOptions

```python
@dataclass(frozen=True, kw_only=True)
class BucketOptions()
```

An existing S3-compatible bucket for `volumes.create(bucket=...)`.

The platform reaches the bucket either with two project secret names,
`access_key_secret` and `secret_key_secret` (the secrets holding the
access key and the secret key), or, for an AWS bucket, with `role_arn`
alone: an IAM role the platform assumes with your organization ID as its
external ID. `endpoint` omitted means AWS; `region` is the bucket's S3
region (not a Daytona region), the default bucket region when omitted;
`prefix` scopes the volume to a key prefix; `path_style` selects
path-style addressing (`False` when omitted).

**Attributes**:

- `name` _str_
- `endpoint` _Optional\[str\] = None_
- `region` _Optional\[str\] = None_
- `prefix` _Optional\[str\] = None_
- `path_style` _Optional\[bool\] = None_
- `access_key_secret` _Optional\[str\] = None_
- `secret_key_secret` _Optional\[str\] = None_
- `role_arn` _Optional\[str\] = None_

## PullVolumeStatus

```python
PullVolumeStatus = Literal['pulled', 'unchanged', 'pending', 'unknown']
```

## VolumeState

```python
VolumeState = Literal['ready', 'deleting', 'deleted', 'error', 'unknown']
```

## VolumeType

```python
VolumeType = Literal['disk', 'bucket', 'unknown']
```

## VolumeSearchSort

```python
VolumeSearchSort = Literal['created_at', 'updated_at', 'name', 'used_bytes', 'last_used_at', 'size_gib']
```

## VolumeSearchStatus

```python
VolumeSearchStatus = Literal['ready', 'deleting', 'error']
```
