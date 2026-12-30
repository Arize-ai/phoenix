# Mac Models (TypeScript SDK)

The Mac models that macOS sandboxes run on.

Mac models are the types of Mac, defined by their chip, memory, and disk. A model decides how much hardware a Mac offers to the sandboxes that run on it.

Daytona runs each macOS sandbox on a Mac of one model, whose chip runs all code inside the sandbox. The model belongs to the Mac rather than to the sandbox, so a sandbox always has the model of the Mac it runs on.

Use Mac models to match a reservation to the size of your builds and tests, since a larger model fits bigger sandboxes or more of them. Choose the model when you [reserve a Mac](./reservations.md#reserve-a-mac).

| **Model**                                                  | **CPU cores** | **Memory** | **Disk** | **Sandboxes per Mac** |
| ---------------------------------------------------------- | ------------- | ---------- | -------- | --------------------- |
| [**Apple M4**](#apple-m4-with-16-gib)                      | 10            | 16 GiB     | 80 GiB   | 1                     |
| [**Apple M4**](#apple-m4-with-24-gib)                      | 10            | 24 GiB     | 335 GiB  | Up to 2               |
| [**Apple M4 Pro**](#apple-m4-pro-with-24-gib)              | 12            | 24 GiB     | 276 GiB  | Up to 2               |
| [**Apple M4 Pro**](#apple-m4-pro-with-48-gib)              | 12            | 48 GiB     | 236 GiB  | Up to 2               |
| [**Apple M5 Pro**](#apple-m5-pro-with-24-gib)              | 15            | 24 GiB     | 287 GiB  | Up to 2               |
| [**Apple M5 Pro**](#apple-m5-pro-with-15-cores-and-48-gib) | 15            | 48 GiB     | 236 GiB  | Up to 2               |
| [**Apple M5 Pro**](#apple-m5-pro-with-18-cores-and-48-gib) | 18            | 48 GiB     | 236 GiB  | Up to 2               |
| [**Apple M6**](#apple-m6-with-32-gib)                      | 12            | 32 GiB     | 252 GiB  | Up to 2               |

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Click the **Mac model** field

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const catalog = await daytona.v2.macModels.catalog({ region: 'us-east-bos-1' }) // [!code highlight] [!code word:macModels.catalog:1]
for (const region of catalog.regions) {
  console.log(region.id, 'max periods per request:', region.maxReservationPeriods)
  for (const entry of region.models) {
    const perPeriod = entry.price ? `$${(entry.price.periodCents / 100).toFixed(2)}` : 'no price'
    console.log(entry.model.id, 'available:', entry.available, 'per period:', perPeriod)
  }
}

// Model specs only; the catalog adds prices and available Macs per region
for (const model of await daytona.v2.macModels.list()) { // [!code highlight] [!code word:macModels.list:1]
  console.log(model.id, model.cores, model.memoryMib, model.maxSandboxes)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Limits the catalog to one region.<br />**Default:** every region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |

## Contents

- [Apple M4 with 16 GiB](#apple-m4-with-16-gib)
- [Apple M4 with 24 GiB](#apple-m4-with-24-gib)
- [Apple M4 Pro with 24 GiB](#apple-m4-pro-with-24-gib)
- [Apple M4 Pro with 48 GiB](#apple-m4-pro-with-48-gib)
- [Apple M5 Pro with 24 GiB](#apple-m5-pro-with-24-gib)
- [Apple M5 Pro with 15 cores and 48 GiB](#apple-m5-pro-with-15-cores-and-48-gib)
- [Apple M5 Pro with 18 cores and 48 GiB](#apple-m5-pro-with-18-cores-and-48-gib)
- [Apple M6 with 32 GiB](#apple-m6-with-32-gib)

## Apple M4 with 16 GiB

The Apple M4 is a Mac model that a macOS sandbox can be created on.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Select the **Reservation duration**
6. Click **Reserve a Mac**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:m4-10c-16g:1]
const reservation = await daytona.v2.reservations.create({ region: 'us-east-bos-1', model: 'm4-10c-16g' }) // [!code highlight] [!code word:model:1]
const sandbox = await daytona.v2.createMacos('base-macos', { reservation: reservation.id })
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `model` | Sets the Mac [model](./mac-models.md) to reserve.<br />**Default:** the region's default model<br />**Value:** `m4-10c-16g` |
| `reservation` | Sets the [reservation](./reservations.md#reserve-a-mac) that the sandbox runs on. A reservation that the create buys stays bought, even when the sandbox fails to start in time.<br />**Default:** any reservation of the organization in the region with room, or one that auto-reserve buys<br />**Format:** a reservation ID<br />**Value:** `new` for a new reservation of the cheapest model that fits |

> **Notes:**
>
> - **Effects:** The reservation serves every project of the organization. A sandbox created while the reservation waits for a Mac starts once a Mac takes it.

## Apple M4 with 24 GiB

The Apple M4 is a Mac model that a macOS sandbox can be created on.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Select the **Reservation duration**
6. Click **Reserve a Mac**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:m4-10c-24g:1]
const reservation = await daytona.v2.reservations.create({ region: 'us-east-bos-1', model: 'm4-10c-24g' }) // [!code highlight] [!code word:model:1]
const sandbox = await daytona.v2.createMacos('base-macos', { reservation: reservation.id })
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `model` | Sets the Mac [model](./mac-models.md) to reserve.<br />**Default:** the region's default model<br />**Value:** `m4-10c-24g` |
| `reservation` | Sets the [reservation](./reservations.md#reserve-a-mac) that the sandbox runs on. A reservation that the create buys stays bought, even when the sandbox fails to start in time.<br />**Default:** any reservation of the organization in the region with room, or one that auto-reserve buys<br />**Format:** a reservation ID<br />**Value:** `new` for a new reservation of the cheapest model that fits |

> **Notes:**
>
> - **Effects:** The reservation serves every project of the organization. A sandbox created while the reservation waits for a Mac starts once a Mac takes it.

## Apple M4 Pro with 24 GiB

The Apple M4 Pro is a Mac model that a macOS sandbox can be created on.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Select the **Reservation duration**
6. Click **Reserve a Mac**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:m4pro-12c-24g:1]
const reservation = await daytona.v2.reservations.create({ region: 'us-east-bos-1', model: 'm4pro-12c-24g' }) // [!code highlight] [!code word:model:1]
const sandbox = await daytona.v2.createMacos('base-macos', { reservation: reservation.id })
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `model` | Sets the Mac [model](./mac-models.md) to reserve.<br />**Default:** the region's default model<br />**Value:** `m4pro-12c-24g` |
| `reservation` | Sets the [reservation](./reservations.md#reserve-a-mac) that the sandbox runs on. A reservation that the create buys stays bought, even when the sandbox fails to start in time.<br />**Default:** any reservation of the organization in the region with room, or one that auto-reserve buys<br />**Format:** a reservation ID<br />**Value:** `new` for a new reservation of the cheapest model that fits |

> **Notes:**
>
> - **Effects:** The reservation serves every project of the organization. A sandbox created while the reservation waits for a Mac starts once a Mac takes it.

## Apple M4 Pro with 48 GiB

The Apple M4 Pro is a Mac model that a macOS sandbox can be created on.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Select the **Reservation duration**
6. Click **Reserve a Mac**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:m4pro-12c-48g:1]
const reservation = await daytona.v2.reservations.create({ region: 'us-east-bos-1', model: 'm4pro-12c-48g' }) // [!code highlight] [!code word:model:1]
const sandbox = await daytona.v2.createMacos('base-macos', { reservation: reservation.id })
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `model` | Sets the Mac [model](./mac-models.md) to reserve.<br />**Default:** the region's default model<br />**Value:** `m4pro-12c-48g` |
| `reservation` | Sets the [reservation](./reservations.md#reserve-a-mac) that the sandbox runs on. A reservation that the create buys stays bought, even when the sandbox fails to start in time.<br />**Default:** any reservation of the organization in the region with room, or one that auto-reserve buys<br />**Format:** a reservation ID<br />**Value:** `new` for a new reservation of the cheapest model that fits |

> **Notes:**
>
> - **Effects:** The reservation serves every project of the organization. A sandbox created while the reservation waits for a Mac starts once a Mac takes it.

## Apple M5 Pro with 24 GiB

The Apple M5 Pro is a Mac model that a macOS sandbox can be created on.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Select the **Reservation duration**
6. Click **Reserve a Mac**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:m5pro-15c-24g:1]
const reservation = await daytona.v2.reservations.create({ region: 'us-east-bos-1', model: 'm5pro-15c-24g' }) // [!code highlight] [!code word:model:1]
const sandbox = await daytona.v2.createMacos('base-macos', { reservation: reservation.id })
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `model` | Sets the Mac [model](./mac-models.md) to reserve.<br />**Default:** the region's default model<br />**Value:** `m5pro-15c-24g` |
| `reservation` | Sets the [reservation](./reservations.md#reserve-a-mac) that the sandbox runs on. A reservation that the create buys stays bought, even when the sandbox fails to start in time.<br />**Default:** any reservation of the organization in the region with room, or one that auto-reserve buys<br />**Format:** a reservation ID<br />**Value:** `new` for a new reservation of the cheapest model that fits |

> **Notes:**
>
> - **Effects:** The reservation serves every project of the organization. A sandbox created while the reservation waits for a Mac starts once a Mac takes it.

## Apple M5 Pro with 15 cores and 48 GiB

The Apple M5 Pro is a Mac model that a macOS sandbox can be created on.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Select the **Reservation duration**
6. Click **Reserve a Mac**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:m5pro-15c-48g:1]
const reservation = await daytona.v2.reservations.create({ region: 'us-east-bos-1', model: 'm5pro-15c-48g' }) // [!code highlight] [!code word:model:1]
const sandbox = await daytona.v2.createMacos('base-macos', { reservation: reservation.id })
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `model` | Sets the Mac [model](./mac-models.md) to reserve.<br />**Default:** the region's default model<br />**Value:** `m5pro-15c-48g` |
| `reservation` | Sets the [reservation](./reservations.md#reserve-a-mac) that the sandbox runs on. A reservation that the create buys stays bought, even when the sandbox fails to start in time.<br />**Default:** any reservation of the organization in the region with room, or one that auto-reserve buys<br />**Format:** a reservation ID<br />**Value:** `new` for a new reservation of the cheapest model that fits |

> **Notes:**
>
> - **Effects:** The reservation serves every project of the organization. A sandbox created while the reservation waits for a Mac starts once a Mac takes it.

## Apple M5 Pro with 18 cores and 48 GiB

The Apple M5 Pro is a Mac model that a macOS sandbox can be created on.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Select the **Reservation duration**
6. Click **Reserve a Mac**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:m5pro-18c-48g-512g:1]
const reservation = await daytona.v2.reservations.create({ region: 'us-west-scl-2', model: 'm5pro-18c-48g-512g' }) // [!code highlight] [!code word:model:1]
const sandbox = await daytona.v2.createMacos('base-macos', { reservation: reservation.id })
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `model` | Sets the Mac [model](./mac-models.md) to reserve.<br />**Default:** the region's default model<br />**Value:** `m5pro-18c-48g-512g` |
| `reservation` | Sets the [reservation](./reservations.md#reserve-a-mac) that the sandbox runs on. A reservation that the create buys stays bought, even when the sandbox fails to start in time.<br />**Default:** any reservation of the organization in the region with room, or one that auto-reserve buys<br />**Format:** a reservation ID<br />**Value:** `new` for a new reservation of the cheapest model that fits |

> **Notes:**
>
> - **Effects:** The reservation serves every project of the organization. A sandbox created while the reservation waits for a Mac starts once a Mac takes it.

## Apple M6 with 32 GiB

The Apple M6 is a Mac model that a macOS sandbox can be created on.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Select the **Reservation duration**
6. Click **Reserve a Mac**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:m6-12c-32g:1]
const reservation = await daytona.v2.reservations.create({ region: 'us-east-bhm-1', model: 'm6-12c-32g' }) // [!code highlight] [!code word:model:1]
const sandbox = await daytona.v2.createMacos('base-macos', { reservation: reservation.id })
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `model` | Sets the Mac [model](./mac-models.md) to reserve.<br />**Default:** the region's default model<br />**Value:** `m6-12c-32g` |
| `reservation` | Sets the [reservation](./reservations.md#reserve-a-mac) that the sandbox runs on. A reservation that the create buys stays bought, even when the sandbox fails to start in time.<br />**Default:** any reservation of the organization in the region with room, or one that auto-reserve buys<br />**Format:** a reservation ID<br />**Value:** `new` for a new reservation of the cheapest model that fits |

> **Notes:**
>
> - **Effects:** The reservation serves every project of the organization. A sandbox created while the reservation waits for a Mac starts once a Mac takes it.
