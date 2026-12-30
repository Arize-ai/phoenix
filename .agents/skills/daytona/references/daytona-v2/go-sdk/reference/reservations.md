# Reservations (Go SDK reference)

## Contents

- [Reservations](#reservations)
- [CreateReservationOptions](#createreservationoptions)
- [CreateReservationsBulkOptions](#createreservationsbulkoptions)
- [ListReservationsOptions](#listreservationsoptions)
- [MacReservation](#macreservation)
- [MacReservationBatch](#macreservationbatch)
- [MacReservationEndReason](#macreservationendreason)
- [MacReservationFeature](#macreservationfeature)
- [MacReservationOrigin](#macreservationorigin)
- [MacReservationSoftware](#macreservationsoftware)
- [MacReservationStatus](#macreservationstatus)
- [RenewReservationOptions](#renewreservationoptions)
- [UpdateReservationOptions](#updatereservationoptions)

## Reservations

```go
type Reservations struct {
	// contains filtered or unexported fields
}
```

Reservations manages dedicated Macs billed in 24-hour periods.
Obtain it from Client.Reservations. Purchases, renewals and enabling auto-renew
need macOS access (ErrFeatureNotEnabled); reads and disabling auto-renew do not.

#### Reservations.Create

```go
func (s *Reservations) Create(
	ctx context.Context, region string, opts *CreateReservationOptions,
) (*MacReservation, error)
```

Create purchases one Mac in region. Blank region is sent unchanged.
Nil options select the region's default model and organization's renewal policy.
Reuse an explicit idempotency key after a lost response to avoid buying twice.
ErrNoMacAvailable means no matching Mac is free; ErrLimitExceeded reports the
organization's reservation limit. This call does not wait for activation.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
autoRenew := false
// This purchases a billed reservation. Reuse the same key and options if
// retrying after a lost response; do not generate a new key for that retry.
reservation, err := client.Reservations().Create(context.Background(), "region-id", &daytona.CreateReservationOptions{
	IdempotencyKey: "my-purchase-request", AutoRenew: &autoRenew,
})
if err != nil {
	log.Print(err)
	return
}
fmt.Println(reservation.ID, reservation.Status, reservation.Period)
```

#### Reservations.CreateBulk

```go
func (s *Reservations) CreateBulk(
	ctx context.Context, region string, count int, opts *CreateReservationsBulkOptions,
) (*MacReservationBatch, error)
```

CreateBulk purchases count Macs of one model in region. Count must be 1–100.
MinCount defaults to count (all or nothing). A partial purchase is allowed
only when at least MinCount Macs fit both availability and organization limits.
ErrLimitExceeded is checked by the server before ErrNoMacAvailable.
Reuse an explicit idempotency key after a lost response to avoid buying twice.
Invalid counts or header values return ErrBadRequest before any request.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
// Purchase up to three Macs, accepting no fewer than two.
batch, err := client.Reservations().CreateBulk(
	context.Background(), "region-id", 3, &daytona.CreateReservationsBulkOptions{
		MinCount: 2, IdempotencyKey: "my-bulk-purchase",
	},
)
if err != nil {
	log.Print(err)
	return
}
fmt.Println(batch.Requested, batch.Reserved)
```

#### Reservations.Get

```go
func (s *Reservations) Get(ctx context.Context, id string) (*MacReservation, error)
```

Get reads one reservation. A missing reservation returns ErrReservationNotFound.
Invalid path identifiers return ErrBadRequest before any request.

#### Reservations.List

```go
func (s *Reservations) List(ctx context.Context, opts *ListReservationsOptions) (*Page[MacReservation], error)
```

List returns exactly one page of the organization's reservations.
Invalid cursor encoding or a limit outside 1–200 returns ErrBadRequest;
zero Limit selects the server default.

#### Reservations.ListAll

```go
func (s *Reservations) ListAll(ctx context.Context, opts *ListReservationsOptions) iter.Seq2[MacReservation, error]
```

ListAll lazily traverses reservations, stopping on cancellation, an error,
exhaustion or a repeated cursor. Options are copied now; breaking iteration
makes no further requests. An error is yielded once.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
for reservation, err := range client.Reservations().ListAll(context.Background(), nil) {
	if err != nil {
		log.Print(err)
		return
	}
	fmt.Println(reservation.ID, reservation.RawStatus)
}
```

#### Reservations.Renew

```go
func (s *Reservations) Renew(ctx context.Context, id string, opts *RenewReservationOptions) (*MacReservation, error)
```

Renew adds paid periods up to the region's limit in the Mac catalog. Reuse an explicit idempotency
key with identical input after a lost response to avoid paying twice.
ErrLimitExceeded reports the organization's reservation limit.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
// This pays for another period. Keep the key stable if retrying this renewal.
reservation, err := client.Reservations().Renew(
	context.Background(), "reservation-id", &daytona.RenewReservationOptions{
		IdempotencyKey: "my-next-period",
	},
)
if err != nil {
	log.Print(err)
	return
}
fmt.Println(reservation.PeriodN, reservation.PeriodEnd)
```

#### Reservations.Update

```go
func (s *Reservations) Update(ctx context.Context, id string, autoRenew bool) (*MacReservation, error)
```

Update enables or disables automatic renewal. Disabling it does not require
macOS access. A reservation that is no longer live returns ErrConflict.

**Example**:

```go
client, err := daytona.New()
if err != nil {
	log.Print(err)
	return
}
defer func() {
	if closeErr := client.Close(); closeErr != nil {
		log.Print(closeErr)
	}
}()
// Stop future automatic renewals; this does not refund the current period.
reservation, err := client.Reservations().Update(context.Background(), "reservation-id", false)
if err != nil {
	log.Print(err)
	return
}
fmt.Println(reservation.AutoRenew, reservation.PeriodEnd)
```

#### Reservations.UpdateWithOptions

```go
func (s *Reservations) UpdateWithOptions(
	ctx context.Context, id string, opts UpdateReservationOptions,
) (*MacReservation, error)
```

UpdateWithOptions changes one or both renewal settings. At least one
setting must be supplied. A reservation that is no longer live returns ErrConflict.

## CreateReservationOptions

```go
type CreateReservationOptions struct {
	// Model is a registered model slug; empty selects the region's default.
	// An unavailable model is never upgraded.
	Model string
	// AutoRenew overrides the organization's setting; nil uses that setting.
	AutoRenew *bool
	// AutoRenewWhenEmpty renews an empty Mac when AutoRenew is on. Nil uses the server default (false).
	AutoRenewWhenEmpty *bool
	// Periods is the number of periods to buy, up to the region's MaxReservationPeriods. Zero buys one.
	Periods int
	// TermDays buys one term instead of periods: 1 (24 hours) or 30 (30 days),
	// the terms the catalog prices (MacPrice.TermPrices). Automatic renewal then
	// adds one term of the same length. Zero omits it; any other value is
	// ErrBadRequest before the request. Leave Periods zero with TermDays; the
	// API refuses both, and decides which terms a model sells.
	TermDays int
	// IdempotencyKey is reused on retries to avoid buying a second Mac.
	// Empty generates a fresh key for this call.
	IdempotencyKey string
}
```

CreateReservationOptions controls an optional model, renewal policy and retry key.

## CreateReservationsBulkOptions

```go
type CreateReservationsBulkOptions struct {
	// Model is a registered model slug; empty selects the region's default.
	Model string
	// AutoRenew overrides the organization's setting; nil uses that setting.
	AutoRenew *bool
	// AutoRenewWhenEmpty renews each empty Mac when AutoRenew is on. Nil uses the server default (false).
	AutoRenewWhenEmpty *bool
	// Periods is the number of periods per Mac, up to the region's MaxReservationPeriods. Zero buys one.
	Periods int
	// TermDays buys one term per Mac instead of periods, as in
	// CreateReservationOptions.TermDays. Zero omits it.
	TermDays int
	// IdempotencyKey avoids another purchase on retry; empty generates a key.
	IdempotencyKey string
	// MinCount is the fewest Macs to accept, from 1 to count; zero requires count.
	MinCount int
}
```

CreateReservationsBulkOptions controls a bulk reservation purchase.

## ListReservationsOptions

```go
type ListReservationsOptions struct {
	// Cursor is the opaque continuation cursor.
	Cursor string
	// Limit is 1–200; zero uses the server default.
	Limit int
}
```

ListReservationsOptions selects one page of reservations.

## MacReservation

```go
type MacReservation struct {
	// ID identifies the reservation.
	ID string
	// OrgID identifies the owning organization.
	OrgID string
	// ProjectID identifies the owning project.
	ProjectID string
	// Region is the reservation's region.
	Region string
	// AutoRenew reports whether the reservation renews automatically.
	AutoRenew bool
	// AutoRenewWhenEmpty reports whether auto-renew also applies when no sandbox
	// uses the Mac. Nil means the API did not report the setting.
	AutoRenewWhenEmpty *bool
	// SlotsUsed counts occupied sandbox slots.
	SlotsUsed int64
	// Model is the model slug, or empty when unreported.
	Model string
	// Capacity is nil when physical capacity is unreported.
	Capacity *MacResources
	// ResourcesUsed is the current resource usage.
	ResourcesUsed MacResources
	// PeriodN counts confirmed charges, starting at one for the purchase.
	PeriodN int64
	// Period is the billing-period duration.
	Period time.Duration
	// CreatedAt is the creation timestamp.
	CreatedAt time.Time
	// ActivatedAt is the activation timestamp.
	ActivatedAt time.Time
	// PendingMacStartedAt is when Mac assignment began.
	PendingMacStartedAt time.Time
	// PeriodStartedAt is when the first paid period began.
	PeriodStartedAt time.Time
	// PeriodEnd is when all purchased time ends unless renewed.
	PeriodEnd time.Time
	// ReissuedAt is the latest reissue timestamp.
	ReissuedAt time.Time
	// EndedAt is when the reservation ended.
	EndedAt time.Time
	// RenewalPending reports a pending renewal.
	RenewalPending bool
	// RenewalError is the server's renewal error, if any.
	RenewalError string
	// Status is the normalized reservation state.
	Status MacReservationStatus
	// RawStatus preserves the server state verbatim.
	RawStatus string
	// EndReason is empty when absent, otherwise normalized.
	EndReason MacReservationEndReason
	// RawEndReason preserves the server end reason verbatim.
	RawEndReason string
	// Origin is the normalized purchase origin.
	Origin MacReservationOrigin
	// RawOrigin preserves the server origin verbatim.
	RawOrigin string
	// TermDays is the term length in days (1 or 30) the reservation was
	// bought with; automatic renewal adds one term of this length. Zero for a
	// reservation bought with periods.
	TermDays int64
	// Software is the software on the reservation's Mac and the create options it
	// supports, which can differ between the Macs of one organization. Nil when
	// the reservation is not active, when its Mac is offline, and when the API
	// does not report it. A Mac that has just stopped reporting can still show its
	// last report.
	Software *MacReservationSoftware
}
```

MacReservation is a caller-owned observation of a dedicated-Mac reservation.
Optional timestamps are zero when absent. Reservations are billed per period.

## MacReservationBatch

```go
type MacReservationBatch struct {
	// Requested is the number requested.
	Requested int64
	// Reserved is the number purchased.
	Reserved int64
	// Reservations contains the purchased reservations.
	Reservations []MacReservation
}
```

MacReservationBatch contains the results of a single bulk purchase.

## MacReservationEndReason

```go
type MacReservationEndReason string
```

MacReservationEndReason describes why a reservation ended; empty means absent.

```go
const (
	// MacReservationEndReasonUnknown indicates an unrecognized RawEndReason.
	MacReservationEndReasonUnknown MacReservationEndReason = "unknown"
	// MacReservationEndReasonExpired means the period expired.
	MacReservationEndReasonExpired MacReservationEndReason = "expired"
	// MacReservationEndReasonReleased means the reservation was released.
	MacReservationEndReasonReleased MacReservationEndReason = "released"
	// MacReservationEndReasonChargeFailed means payment failed.
	MacReservationEndReasonChargeFailed MacReservationEndReason = "charge_failed"
	// MacReservationEndReasonNotAccepted means the reservation was not accepted.
	MacReservationEndReasonNotAccepted MacReservationEndReason = "not_accepted"
	// MacReservationEndReasonReissued means the reservation was reissued.
	MacReservationEndReasonReissued MacReservationEndReason = "reissued"
	// MacReservationEndReasonOperator means an operator ended the reservation.
	MacReservationEndReasonOperator MacReservationEndReason = "operator"
)
```

## MacReservationFeature

```go
type MacReservationFeature string
```

MacReservationFeature is a create option that needs support from the reservation's Mac.

```go
const (
	// MacReservationFeatureUnknown indicates an unrecognized entry of RawFeatures.
	MacReservationFeatureUnknown MacReservationFeature = "unknown"
	// MacReservationFeatureNetworkPolicy limits a sandbox's outbound network access with a network policy.
	MacReservationFeatureNetworkPolicy MacReservationFeature = "network_policy"
	// MacReservationFeatureOutboundProxy sends a sandbox's outbound traffic through your proxy.
	MacReservationFeatureOutboundProxy MacReservationFeature = "outbound_proxy"
	// MacReservationFeatureOutboundProxyCredentials signs in to that proxy with the credentials in a secret.
	MacReservationFeatureOutboundProxyCredentials MacReservationFeature = "outbound_proxy_credentials"
	// MacReservationFeatureOutboundProxyIdentity sends the sandbox's identity token to that proxy.
	MacReservationFeatureOutboundProxyIdentity MacReservationFeature = "outbound_proxy_identity"
	// MacReservationFeaturePassthroughDomains relays TLS connections to passthrough domains without decrypting them.
	MacReservationFeaturePassthroughDomains MacReservationFeature = "passthrough_domains"
	// MacReservationFeatureIdentityTokens adds identity tokens to a sandbox's requests.
	MacReservationFeatureIdentityTokens MacReservationFeature = "identity_tokens"
	// MacReservationFeatureIdentityFetch lets a sandbox fetch its own identity tokens.
	MacReservationFeatureIdentityFetch MacReservationFeature = "identity_fetch"
	// MacReservationFeatureCACertificates trusts your own certificate authorities in a sandbox.
	MacReservationFeatureCACertificates MacReservationFeature = "ca_certificates"
)
```

## MacReservationOrigin

```go
type MacReservationOrigin string
```

MacReservationOrigin describes how a reservation was purchased.

```go
const (
	// MacReservationOriginUnknown indicates an unrecognized RawOrigin.
	MacReservationOriginUnknown MacReservationOrigin = "unknown"
	// MacReservationOriginExplicit means the reservation was explicitly purchased.
	MacReservationOriginExplicit MacReservationOrigin = "explicit"
	// MacReservationOriginAuto means auto-reserve purchased the reservation.
	MacReservationOriginAuto MacReservationOrigin = "auto"
)
```

## MacReservationSoftware

```go
type MacReservationSoftware struct {
	// Version is the Daytona release the software belongs to, or empty when
	// unreported. Builds between two releases report the same version; BuildSHA
	// tells them apart.
	Version string
	// BuildSHA is the build identifier, or empty when unreported.
	BuildSHA string
	// BuiltAt is when the software was built, or zero when unknown.
	BuiltAt time.Time
	// Features lists the create options this Mac supports. A create that names
	// the reservation and uses one that is not listed is refused. A listed option
	// does not mean that the Mac can take another sandbox now.
	Features []MacReservationFeature
	// RawFeatures preserves the server's options verbatim, in the same order.
	RawFeatures []string
}
```

MacReservationSoftware is the software on a reservation's Mac, as the Mac last
reported it.

## MacReservationStatus

```go
type MacReservationStatus string
```

MacReservationStatus is an observed reservation state.

```go
const (
	// MacReservationStatusUnknown indicates an unrecognized RawStatus.
	MacReservationStatusUnknown MacReservationStatus = "unknown"
	// MacReservationStatusPendingCharge means payment is pending.
	MacReservationStatusPendingCharge MacReservationStatus = "pending_charge"
	// MacReservationStatusPendingMac means a Mac is being assigned.
	MacReservationStatusPendingMac MacReservationStatus = "pending_mac"
	// MacReservationStatusActive means the reservation is active.
	MacReservationStatusActive MacReservationStatus = "active"
	// MacReservationStatusEnding means the reservation is ending.
	MacReservationStatusEnding MacReservationStatus = "ending"
	// MacReservationStatusReleased means the Mac has been released.
	MacReservationStatusReleased MacReservationStatus = "released"
	// MacReservationStatusFailed means the reservation failed.
	MacReservationStatusFailed MacReservationStatus = "failed"
)
```

## RenewReservationOptions

```go
type RenewReservationOptions struct {
	// IdempotencyKey and Periods must match on retries to avoid paying twice.
	// Empty generates a fresh key for this call.
	IdempotencyKey string
	// Periods is the number of periods to add, up to the region's MaxReservationPeriods. Zero adds one.
	Periods int
}
```

RenewReservationOptions controls the number of periods and safe retries of a billed renewal.

## UpdateReservationOptions

```go
type UpdateReservationOptions struct {
	// AutoRenew controls automatic renewal. Nil leaves it unchanged.
	AutoRenew *bool
	// AutoRenewWhenEmpty controls whether auto-renew applies when no sandbox
	// uses the Mac. Nil leaves it unchanged.
	AutoRenewWhenEmpty *bool
}
```

UpdateReservationOptions changes one or both renewal settings.
