# Volume (Go SDK reference)

## Contents

- [SandboxVolumes](#sandboxvolumes)
- [Volumes](#volumes)
- [BucketOptions](#bucketoptions)
- [CreateVolumeOptions](#createvolumeoptions)
- [DeleteVolumeOptions](#deletevolumeoptions)
- [GetVolumeOptions](#getvolumeoptions)
- [ListVolumesOptions](#listvolumesoptions)
- [PullVolumeOptions](#pullvolumeoptions)
- [PullVolumeResult](#pullvolumeresult)
- [PullVolumeStatus](#pullvolumestatus)
- [Volume](#volume)
- [VolumeSearchSort](#volumesearchsort)
- [VolumeStatus](#volumestatus)
- [VolumeType](#volumetype)

## SandboxVolumes

```go
type SandboxVolumes struct {
	// contains filtered or unexported fields
}
```

SandboxVolumes pulls attached volumes, distinct from Client.Volumes.

#### SandboxVolumes.Pull

```go
func (v *SandboxVolumes) Pull(
	ctx context.Context, volumeID, requestID string, opts *PullVolumeOptions,
) (*PullVolumeResult, error)
```

Pull submits/checks a pull, preserving requestID. Retain requestID for
later checks or retries.
volumeID and requestID require 1–128 ASCII letters, digits, "_" or "-".
NoWait submits new work or retrieves a known identity without retrying it;
during a positive wait the sandbox itself retries pending, unavailable or
rate-limited work. A wait up to 30 seconds is one request; a longer one is
spent in rounds of at most 30 seconds while the result is pending. The SDK
never retries an error returned to it.

**Example**:

```go
ctx := context.Background()
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
sandbox, err := client.Get(ctx, "sandbox-id", nil)
if err != nil {
	log.Fatal(err)
}
// Persist this caller-owned identity and reuse it to check or retry this pull.
result, err := sandbox.Volumes().Pull(ctx, "vol_attached", "pull_1", &daytona.PullVolumeOptions{Timeout: daytona.NoWait})
if err != nil {
	log.Fatal(err)
}
fmt.Println(result.RequestID, result.Status)
```

## Volumes

```go
type Volumes struct {
	// contains filtered or unexported fields
}
```

Volumes manages project-scoped volumes. Obtain it from Client.Volumes.

#### Volumes.Create

```go
func (v *Volumes) Create(ctx context.Context, name string, opts *CreateVolumeOptions) (*Volume, error)
```

Create creates a named volume. An omitted type uses the server default (disk).
Invalid names, types, sizes or bucket options (RoleARN together with the
secret names, one secret name alone, or neither) return ErrBadRequest
before any request.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()

ctx := context.Background()
volume, err := client.Volumes().Create(ctx, "shared-data", &daytona.CreateVolumeOptions{SizeGiB: 8})
if err != nil {
	log.Fatal(err)
}
log.Print(volume.ID, volume.Status)
if deleteErr := client.Volumes().Delete(ctx, volume.ID, &daytona.DeleteVolumeOptions{IDOnly: true}); deleteErr != nil {
	log.Print(deleteErr)
}
```

**Example** (bucket):

```go
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()

volume, err := client.Volumes().Create(context.Background(), "corp-data", &daytona.CreateVolumeOptions{
	Bucket: &daytona.BucketOptions{
		Name:    "corp-data",
		Region:  "eu-west-1",
		RoleARN: "arn:aws:iam::123456789012:role/daytona-bucket",
	},
})
if err != nil {
	log.Fatal(err)
}
log.Print(volume.ID, volume.Type)
if deleteErr := client.Volumes().Delete(context.Background(), volume.ID, &daytona.DeleteVolumeOptions{IDOnly: true}); deleteErr != nil {
	log.Print(deleteErr)
}
```

#### Volumes.Delete

```go
func (v *Volumes) Delete(ctx context.Context, nameOrID string, opts *DeleteVolumeOptions) error
```

Delete requests deletion by ID or name and returns when accepted, without
waiting for final commits or deletion to finish. ErrNotFound is preserved.

#### Volumes.Get

```go
func (v *Volumes) Get(ctx context.Context, nameOrID string, opts *GetVolumeOptions) (*Volume, error)
```

Get fetches a volume by ID or name. Create requests creation on ErrNotFound;
IDOnly always suppresses creation. When another caller creates that name
first (the create answers 409 CONFLICT), the volume is read again by name, a
few times over about a second, and returned; the conflict is returned if it
never becomes readable. Other server errors are preserved.

#### Volumes.GoString

```go
func (v *Volumes) GoString() string
```

GoString returns a credential-free diagnostic name.

#### Volumes.List

```go
func (v *Volumes) List(ctx context.Context, opts *ListVolumesOptions) (*Page[Volume], error)
```

List returns exactly one volume page, preferring eventually consistent search
and falling back to the list route only on 404, SEARCH_NOT_CONFIGURED or a
non-page answer from an older API. Invalid pagination returns ErrBadRequest.

#### Volumes.ListAll

```go
func (v *Volumes) ListAll(ctx context.Context, opts *ListVolumesOptions) iter.Seq2[Volume, error]
```

ListAll lazily traverses volume pages, stopping on cancellation, error, or a
repeated cursor. Options are copied before iteration starts.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Fatal(err)
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
for volume, err := range client.Volumes().ListAll(context.Background(), nil) {
	if err != nil {
		log.Print(err)
		break
	}
	log.Print(volume.Name)
}
```

#### Volumes.Search

```go
func (v *Volumes) Search(ctx context.Context, opts *SearchVolumesOptions) (*SearchPage[Volume], error)
```

Search returns one page of volumes and its hit count. Results are eventually
consistent. Unlike List it never falls back: ErrSearchNotConfigured and
ErrSearchUnavailable report those deployment conditions.

#### Volumes.String

```go
func (v *Volumes) String() string
```

String returns a credential-free diagnostic name.

## BucketOptions

```go
type BucketOptions struct {
	// Name is the bucket name (required).
	Name string
	// Endpoint is a non-AWS S3 endpoint (http(s)://…); empty means AWS.
	Endpoint string
	// Region is the bucket's S3 region (not a Daytona region); empty uses the
	// default bucket region.
	Region string
	// Prefix is the key prefix the volume is scoped to.
	Prefix string
	// PathStyle selects path-style bucket addressing.
	PathStyle bool
	// AccessKeySecret is the project secret holding the access key.
	AccessKeySecret string
	// SecretKeySecret is the project secret holding the secret key.
	SecretKeySecret string
	// RoleARN is an IAM role the platform assumes instead of the secrets.
	RoleARN string
}
```

BucketOptions names an existing S3-compatible bucket for a bucket volume.
The platform reaches it with two project secret names (AccessKeySecret and
SecretKeySecret, the secrets holding the access key and the secret key) or,
for an AWS bucket, with RoleARN alone: an IAM role the platform assumes with
your organization ID as its external ID. Empty fields are omitted.

## CreateVolumeOptions

```go
type CreateVolumeOptions struct {
	// Type is disk or bucket; empty lets the server choose (currently disk),
	// or bucket when Bucket is set.
	Type VolumeType
	// SizeGiB is disk capacity in GiB, up to 2147483647; zero uses the server default.
	// It does not apply to a bucket volume.
	SizeGiB int64
	// Bucket mounts an existing S3-compatible bucket of yours as a bucket
	// volume; nil gives a bucket volume a platform-managed bucket.
	Bucket *BucketOptions
}
```

CreateVolumeOptions controls volume creation.

## DeleteVolumeOptions

```go
type DeleteVolumeOptions struct {
	// IDOnly disables name lookup.
	IDOnly bool
}
```

DeleteVolumeOptions controls volume deletion.

## GetVolumeOptions

```go
type GetVolumeOptions struct {
	// Create creates a volume on ErrNotFound unless IDOnly is true.
	Create bool
	// IDOnly disables name lookup and creation.
	IDOnly bool
}
```

GetVolumeOptions controls volume lookup.

## ListVolumesOptions

```go
type ListVolumesOptions struct {
	// Cursor is the opaque continuation cursor.
	Cursor string
	// Limit is 1–200; zero uses the server default.
	Limit int
}
```

ListVolumesOptions selects one page of volumes.

## PullVolumeOptions

```go
type PullVolumeOptions struct {
	// Timeout is the wait. Zero selects the server's 30-second default; NoWait
	// sends a zero wait. Up to 30 seconds is one request the sandbox holds for
	// that long; a longer wait is spent in rounds of at most 30 seconds with
	// the same request ID while the result is pending, and WaitForever (or a
	// duration above 2,147,483.647 seconds) has no deadline. Expiry does not
	// cancel work. Other negative values, including NoTimeout, return
	// ErrBadRequest.
	Timeout time.Duration
}
```

PullVolumeOptions configures one volume submission/check.

## PullVolumeResult

```go
type PullVolumeResult struct {
	// ManifestID identifies remote data; nil means unavailable or pending.
	// An unchanged manifest does not imply local files are unchanged.
	ManifestID *string
	// RequestID is the server's echoed caller-owned identity.
	RequestID string
	// Status is the normalized outcome.
	Status PullVolumeStatus
	// RawStatus is the server's outcome verbatim.
	RawStatus string
}
```

PullVolumeResult is the outcome of one submission/check.

## PullVolumeStatus

```go
type PullVolumeStatus string
```

PullVolumeStatus is an attached-volume pull outcome.

```go
const (
	// PullVolumeStatusUnknown preserves a future outcome in RawStatus.
	PullVolumeStatusUnknown PullVolumeStatus = "unknown"
	// PullVolumeStatusPulled means remote data was applied.
	PullVolumeStatusPulled PullVolumeStatus = "pulled"
	// PullVolumeStatusUnchanged means the remote manifest was unchanged.
	PullVolumeStatusUnchanged PullVolumeStatus = "unchanged"
	// PullVolumeStatusPending means accepted work has not completed.
	PullVolumeStatusPending PullVolumeStatus = "pending"
)
```

## Volume

```go
type Volume struct {
	// ID is the stable volume identifier.
	ID string
	// Name is the project-unique name.
	Name string
	// Type is the normalized storage type.
	Type VolumeType
	// RawType is the server storage type verbatim.
	RawType string
	// Status is the normalized server status.
	Status VolumeStatus
	// RawStatus is the server status verbatim.
	RawStatus string
	// SizeGiB is disk capacity in GiB; nil means not reported or not applicable.
	SizeGiB *int64
	// Error is the recorded failure explanation.
	Error string
	// CreatedAt is the creation timestamp.
	CreatedAt time.Time
	// UpdatedAt is the metadata update timestamp.
	UpdatedAt time.Time
	// LastUsedAt is zero before the first attachment or when unreported.
	LastUsedAt time.Time
	// Options contains type-specific JSON options; nil means absent.
	Options map[string]JSONValue
	// UsedBytes is logical file usage in bytes; nil means unreported.
	UsedBytes *int64
	// UsedBytesAt is zero when the usage observation timestamp is absent.
	UsedBytesAt time.Time
}
```

Volume is caller-owned metadata for a persistent project volume.

## VolumeSearchSort

```go
type VolumeSearchSort string
```

VolumeSearchSort selects the volume search ordering field.

```go
const (
	// VolumeSearchSortCreatedAt sorts by creation.
	VolumeSearchSortCreatedAt VolumeSearchSort = "created_at"
	// VolumeSearchSortUpdatedAt sorts by last update.
	VolumeSearchSortUpdatedAt VolumeSearchSort = "updated_at"
	// VolumeSearchSortName sorts by name.
	VolumeSearchSortName VolumeSearchSort = "name"
	// VolumeSearchSortUsedBytes sorts by reported usage.
	VolumeSearchSortUsedBytes VolumeSearchSort = "used_bytes"
	// VolumeSearchSortLastUsedAt sorts by last use.
	VolumeSearchSortLastUsedAt VolumeSearchSort = "last_used_at"
	// VolumeSearchSortSizeGiB sorts by capacity.
	VolumeSearchSortSizeGiB VolumeSearchSort = "size_gib"
)
```

## VolumeStatus

```go
type VolumeStatus string
```

VolumeStatus is a volume's observed status; RawStatus preserves unknown values.

```go
const (
	// VolumeStatusUnknown denotes an unrecognized server status.
	VolumeStatusUnknown VolumeStatus = "unknown"
	// VolumeStatusReady means the volume is usable.
	VolumeStatusReady VolumeStatus = "ready"
	// VolumeStatusDeleting means deletion is in progress.
	VolumeStatusDeleting VolumeStatus = "deleting"
	// VolumeStatusDeleted means deletion has completed.
	VolumeStatusDeleted VolumeStatus = "deleted"
	// VolumeStatusError means the volume failed; see Volume.Error.
	VolumeStatusError VolumeStatus = "error"
)
```

## VolumeType

```go
type VolumeType string
```

VolumeType identifies a volume's storage implementation.

```go
const (
	// VolumeTypeUnknown denotes an unrecognized server type.
	VolumeTypeUnknown VolumeType = "unknown"
	// VolumeTypeDisk is a persistent disk volume.
	VolumeTypeDisk VolumeType = "disk"
	// VolumeTypeBucket is a bucket-backed volume.
	VolumeTypeBucket VolumeType = "bucket"
)
```
