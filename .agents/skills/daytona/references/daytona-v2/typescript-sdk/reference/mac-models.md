# MacModels (TypeScript SDK reference)

## Contents

- [MacModelsService](#macmodelsservice)
- [MacCatalogOptions](#maccatalogoptions)
- [MacCatalog](#maccatalog)
- [MacModel](#macmodel)
- [MacResources](#macresources)
- [MacPrice](#macprice)
- [MacTermPrice](#mactermprice)
- [MacCatalogModel](#maccatalogmodel)
- [MacCatalogRegion](#maccatalogregion)
- [MacReservation](#macreservation)
- [MacReservationBatch](#macreservationbatch)
- [MacReservationEndReason](#macreservationendreason)
- [MacReservationOrigin](#macreservationorigin)
- [MacReservationStatus](#macreservationstatus)

## MacModelsService

The Mac model registry (`GET /mac-models`): the models `reservations.create({ model })`
accepts, with each model's CPU cores, physical memory, physical SSD capacity and
sandbox disk room in MiB, maximum sandbox count, and default sandbox size. `catalog()` adds free Macs and prices.

### Constructors

#### Constructor

```ts
new MacModelsService(token: Internal, init: never): MacModelsService;
```

Built by the SDK: get it from the client or a sandbox.

**Parameters**:

- `token` _Internal_
- `init` _never_

**Returns**:

- `MacModelsService`

### Methods

#### catalog()

```ts
catalog(options: MacCatalogOptions = {}): Promise<MacCatalog>;
```

Free Macs and prices per model. Availability is advisory; price is absent when unavailable.

**Parameters**:

- `options` _MacCatalogOptions = \{\}_

**Returns**:

- `Promise<MacCatalog>`

#### list()

```ts
list(): Promise<readonly MacModel[]>;
```

Every registered Mac model, ordered by `id`.

**Returns**:

- `Promise<readonly MacModel[]>`

***

## MacCatalogOptions

**Properties**:

- `region?` _string_

***

## MacCatalog

**Properties**:

- `regions` _readonly MacCatalogRegion\[\]_

***

## MacModel

A registered Mac model and the default sandbox size it provides.

**Properties**:

- `id` _string_
- `name` _string_
- `cores` _number_
- `memoryMib` _number_
- `diskMib` _number_
- `sandboxDiskMib` _number_
- `maxSandboxes` _number_
- `defaultSize?` _MacResources_

***

## MacResources

Physical CPU cores, memory, and sandbox disk capacity or usage.

**Properties**:

- `cores` _number_
- `memoryMib` _number_
- `diskMib` _number_

***

## MacPrice

The price of reserving one Mac for a period.

**Properties**:

- `centsPerHour` _number_
- `periodCents` _number_
- `periodSeconds` _number_
- `currency` _string_
- `termPrices?` _readonly MacTermPrice\[\]_ - The price of each term on sale for the model (`termDays` on a reservation create); absent when no term is on sale.

***

## MacTermPrice

The price of one reservation term of a Mac model, in its price's currency:
`days` is the term length (1 or 30), `termCents` the price of one term for
one Mac rounded up to a whole cent, and `centsPerHour` the term's hourly
rate (a term bills 24 hours per day).

**Properties**:

- `days` _number_
- `centsPerHour` _number_
- `termCents` _number_

***

## MacCatalogModel

**Properties**:

- `model` _MacModel_
- `available` _number_ - Available Macs are advisory; another purchase can consume the capacity.
- `price?` _MacPrice_ - Absent when pricing is unavailable.

***

## MacCatalogRegion

**Properties**:

- `id` _string_
- `defaultModel` _string_
- `models` _readonly MacCatalogModel\[\]_
- `maxReservationPeriods?` _number_ - Most periods one request can buy or add. Absent if the API does not report it.

***

## MacReservation

A dedicated-Mac reservation. Timestamps are RFC 3339 strings.

**Properties**:

- `id` _string_
- `orgId` _string_
- `projectId` _string_
- `region` _string_
- `autoRenew` _boolean_
- `autoRenewWhenEmpty?` _boolean_ - Whether automatic renewal also applies when no sandbox uses the Mac.
- `slotsUsed` _number_
- `model?` _string_
- `capacity?` _MacResources_
- `resourcesUsed` _MacResources_
- `periodN` _number_
- `periodSeconds` _number_
- `createdAt` _string_
- `activatedAt?` _string_
- `pendingMacStartedAt?` _string_
- `periodStartedAt?` _string_
- `periodEnd?` _string_
- `reissuedAt?` _string_
- `endedAt?` _string_
- `renewalPending` _boolean_
- `renewalError?` _string_
- `status` _MacReservationStatus_
- `rawStatus` _string_
- `endReason?` _MacReservationEndReason_
- `rawEndReason?` _string_
- `origin` _MacReservationOrigin_
- `rawOrigin` _string_
- `termDays?` _number_ - The term length in days (1 or 30) the reservation was bought with;
  automatic renewal adds one term of this length. Absent for a reservation
  bought with periods.

***

## MacReservationBatch

Reservations created by one bulk purchase.

**Properties**:

- `requested` _number_
- `reserved` _number_
- `reservations` _readonly MacReservation\[\]_

***

## MacReservationEndReason

```ts
type MacReservationEndReason = (typeof END_REASONS)[number] | 'unknown'
```

***

## MacReservationOrigin

```ts
type MacReservationOrigin = (typeof ORIGINS)[number] | 'unknown'
```

How the reservation was bought: explicitly or by auto-reserve.

***

## MacReservationStatus

```ts
type MacReservationStatus = (typeof STATUSES)[number] | 'unknown'
```
