# Mac Reservations (TypeScript SDK)

Reserve, renew, and end the Macs that macOS sandboxes run on.

Mac reservations are the exclusive use of a whole Mac by one organization for a fixed period, as the host of its macOS sandboxes. No other workload competes for the Mac while the reservation holds it, so its sandboxes get all of the hardware of the Mac.

Daytona runs each macOS sandbox on a reserved Mac, which hosts the sandbox and gives it its hardware. The reservation belongs to the organization rather than to one project, so the sandboxes of all its projects share it.

Use Mac reservations to hold Macs for builds and tests that run for hours or days, and renew them to keep their sandboxes running. To run code on a reserved Mac, [create a macOS sandbox](../macos-sandboxes.md#create-a-macos-sandbox).

## Contents

- [Reserve a Mac](#reserve-a-mac)
- [List reservations](#list-reservations)
- [Get a reservation](#get-a-reservation)
- [Renew a reservation](#renew-a-reservation)
- [Automatic renewal](#automatic-renewal)
- [Auto-reserve](#auto-reserve)
- [Reservation end](#reservation-end)

## Reserve a Mac

Reserve a Mac to hold it for an organization before sandboxes are created on it. A reservation is the exclusive use of hardware for a fixed period, so no other workload competes for it.

| **Status**               | **Description**                                                                        |
| ------------------------ | -------------------------------------------------------------------------------------- |
| **`pending_charge`**     | The period is being charged.                                                           |
| **`pending_mac`**        | The period is paid, and the reservation waits up to 5 minutes for an available Mac.    |
| **`active`**             | A Mac holds the reservation until the end of the period in period_end.                 |
| **`ending`**             | The period ended, and the [end of the reservation](#reservation-end) runs.             |
| **`released`**           | The reservation ended for the reason in end_reason, such as `expired`.                 |
| **`failed`**             | The charge failed, or no Mac accepted the reservation and the charge was refunded.     |

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Select the **Reservation duration**
6. Click **Reserve a Mac**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const reservation = await daytona.v2.reservations.create({ // [!code highlight] [!code word:reservations.create:1]
  region: 'us-east-bos-1', // [!code highlight]
  model: 'm4pro-12c-24g', // [!code highlight]
  idempotencyKey: 'build-mac-2026-10-24', // [!code highlight]
}) // [!code highlight]
console.log(reservation.id, reservation.status)
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `autoRenew` | Turns on [automatic renewal](#automatic-renewal).<br />**Default:** the organization's auto-reserve setting |
| `autoRenewWhenEmpty` | Extends automatic renewal to the periods when no sandbox on the Mac is running or paused.<br />**Default:** `false` |
| `idempotencyKey` | Makes a retried purchase return the same reservation.<br />**Default:** a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |
| `model` | Sets the Mac [model](./mac-models.md) to reserve.<br />**Default:** the region's default model<br />**Value:** `m4-10c-16g`, `m4-10c-24g`, `m4pro-12c-24g`, `m4pro-12c-48g`, `m5pro-15c-24g`, `m5pro-15c-48g`, `m5pro-18c-48g-512g`, or `m6-12c-32g` |
| `periods` | Sets how many periods to buy.<br />**Default:** `1`<br />**Minimum:** `1`<br />**Maximum:** the period limit of the region, up to `30` |
| `termDays` | Buys one term instead of periods, of 24 hours or 30 days.<br />**Value:** `1` or `30`, the term lengths that the [catalog](./mac-models.md) prices for the model<br />**Only with:** periods not set |

> **Notes:**
>
> - **Effects:** The request charges every period, or the term, at once, and the reservation serves every project of the organization. A sandbox created while the reservation waits for a Mac starts once a Mac takes it.

### Reserve many Macs

Reserve many Macs to run builds and tests in parallel across a fleet. A bulk purchase buys several units of the same item in one request.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Enter 20 in the **Number of Macs** field
6. Click **Reserve 20 Macs**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const batch = await daytona.v2.reservations.createBulk({ // [!code highlight] [!code word:reservations.createBulk:1]
  region: 'us-east-bos-1', // [!code highlight]
  model: 'm4pro-12c-24g', // [!code highlight]
  count: 20, // [!code highlight]
  minCount: 10, // [!code highlight]
  idempotencyKey: 'ci-fleet-2026-10-24', // [!code highlight]
}) // [!code highlight]
console.log(`reserved ${batch.reserved} of ${batch.requested} Macs`)
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `count` | Sets how many Macs to reserve.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `100` |
| `autoRenewWhenEmpty` | Extends automatic renewal to the periods when no sandbox on the Mac is running or paused.<br />**Default:** `false` |
| `idempotencyKey` | Makes a retried purchase return the same reservations.<br />**Default:** a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |
| `minCount` | Sets the fewest Macs to accept when fewer than the count are available.<br />**Default:** the count<br />**Minimum:** `1`<br />**Maximum:** the count |
| `model` | Sets the Mac [model](./mac-models.md) to reserve.<br />**Default:** the region's default model<br />**Value:** `m4-10c-16g`, `m4-10c-24g`, `m4pro-12c-24g`, `m4pro-12c-48g`, `m5pro-15c-24g`, `m5pro-15c-48g`, `m5pro-18c-48g-512g`, or `m6-12c-32g` |
| `periods` | Sets how many periods to buy for each Mac.<br />**Default:** `1`<br />**Minimum:** `1`<br />**Maximum:** the period limit of the region, up to `30` |
| `termDays` | Buys one term for each Mac instead of periods, of 24 hours or 30 days.<br />**Value:** `1` or `30`, the term lengths that the [catalog](./mac-models.md) prices for the model<br />**Only with:** periods not set |

> **Notes:**
>
> - **Effects:** Each Mac gets its own reservation, charged for every period, or the term, at once. A reservation whose charge failed is still returned with status `failed`, so check the status of each reservation.

## List reservations

List reservations to see which Macs an organization holds and when their periods end. A reservation list is a record of past purchases as well as a view of the current ones.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

let cursor: string | undefined
do {
  const page = await daytona.v2.reservations.list({ limit: 100, cursor }) // [!code highlight] [!code word:reservations.list:1]
  for (const r of page.items) {
    console.log(r.id, r.status, r.model, r.periodEnd, r.autoRenew)
  }
  cursor = page.nextCursor // undefined on the last page
} while (cursor)
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

> **Notes:**
>
> - **Limits:** An ended reservation stays in the list for 30 days after it ends.
> - **Effects:** The list starts with the newest reservation.

### Iterate over all reservations

Iterate over all reservations to read every page without handling cursors. An iterator fetches the next page when the current one runs out.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

for await (const r of daytona.v2.reservations.iter()) { // [!code highlight] [!code word:reservations.iter:1]
  console.log(r.id, r.status, r.model, r.periodEnd, r.autoRenew)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Starts the iteration after a previous page.<br />**Format:** the nextCursor of the previous page |
| `limit` | Sets the page size that the iterator fetches.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

> **Notes:**
>
> - **Limits:** An ended reservation stays in the list for 30 days after it ends.
> - **Effects:** The list starts with the newest reservation.

## Get a reservation

Get a reservation to read its current status and the end of its period. A get reads one resource by its identifier and changes nothing.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click the reservation

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const r = await daytona.v2.reservations.get('RESERVATION_ID') // [!code highlight] [!code word:reservations.get:1]
console.log(r.id, r.status, r.periodEnd, r.autoRenew)
```

> **Notes:**
>
> - **Effects:** periodEnd stays empty until a Mac first takes the reservation, and renewalError holds why the next automatic renewal failed. software holds the version of the software on the Mac and the create options that the Mac supports, and stays empty unless the reservation is `active` and the Mac is online.
> - **Recovery:** If renewalError is set, [renew the reservation](#renew-a-reservation) before periodEnd, or it ends then.

## Renew a reservation

Renew a reservation to buy the next period on the same Mac. A renewal extends a fixed-term purchase by one more term, without a new purchase.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click the reservation
3. Click **Extend**
4. Select 7 days in the **Extend by** field
5. Click **Extend by 7 days**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const reservation = await daytona.v2.reservations.get('RESERVATION_ID')

await daytona.v2.reservations.renew(reservation.id, { idempotencyKey: `renew-${reservation.id}-2` }) // [!code highlight] [!code word:reservations.renew:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `idempotencyKey` | Makes a retried renewal return the reservation without charging another period.<br />**Default:** a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |
| `periods` | Sets how many periods to add.<br />**Default:** `1`<br />**Minimum:** `1`<br />**Maximum:** the period limit of the region, up to `30` |

> **Notes:**
>
> - **Prerequisites:** The reservation must be `active`, and the request must come from the project that bought it, while that project is within its monthly budget.
> - **Effects:** The renewal extends the same reservation on the same Mac, so its model stays the same. It adds 24-hour periods, also to a reservation bought with a term.

## Automatic renewal

Automatic renewal is the purchase of the next period of a fixed-term resource before the current one ends, without a request from its owner. It keeps the resource in use without a gap between periods.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click the reservation
3. Click the **Auto-renew** switch

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const reservation = await daytona.v2.reservations.get('RESERVATION_ID')

await daytona.v2.reservations.update(reservation.id, { autoRenew: false }) // [!code highlight] [!code word:autoRenew:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `autoRenew` | Turns automatic renewal on or off, which renews only while a sandbox on the Mac is running or paused.<br />**Default:** the current setting |

> **Notes:**
>
> - **Prerequisites:** The request must come from the project that bought the reservation. After that project is deleted, another project can only turn the settings off.
> - **Effects:** Automatic renewal buys one period near periodEnd, or one term of the same length for a reservation bought with a term. With it off, the reservation ends at periodEnd, and its paused persistent sandboxes are stopped before then.
> - **Recovery:** If renewalError is set, [renew the reservation](#renew-a-reservation) before periodEnd, or it ends then.

### Renew an empty Mac

Renew an empty Mac to keep its reservation through the periods when no sandbox on it is running or paused.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click the reservation
3. Click the **Auto-renew when the Mac is empty** switch

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const reservation = await daytona.v2.reservations.get('RESERVATION_ID')

await daytona.v2.reservations.update(reservation.id, { autoRenew: true, autoRenewWhenEmpty: true }) // [!code highlight] [!code word:autoRenewWhenEmpty:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `autoRenew` | Turns automatic renewal on or off, which renews only while a sandbox on the Mac is running or paused.<br />**Default:** the current setting |
| `autoRenewWhenEmpty` | Turns automatic renewal on or off for the periods when no sandbox on the Mac is running or paused.<br />**Default:** the current setting<br />**Only with:** autoRenew on |

> **Notes:**
>
> - **Prerequisites:** The request must come from the project that bought the reservation. After that project is deleted, another project can only turn the settings off.

### Replacement Mac

A replacement Mac takes over an auto-renewing reservation whose Mac failed. When no replacement is free by the end of the period, the reservation waits for one instead of ending.

| **Case**                                      | **What happens**                                                                                                      |
| --------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| **The reservation waits**                     | The reservation waits up to 7 days after period_end. It takes no new sandboxes, and no renewal is charged.              |
| **A replacement Mac takes the reservation**   | The reservation renews by the same rule as before. period_end moves later when the replacement takes the reservation shortly before or after period_end. |
| **The renewal would be refused**              | The wait ends early, such as when the balance is too low.                                                             |
| **Automatic renewal is turned off**           | The wait ends.                                                                                                        |
| **Auto-reserve bought the reservation**       | The reservation does not wait, and ends at period_end.                                                               |

## Auto-reserve

Auto-reserve is the automatic reservation of a Mac when a sandbox needs one and none is held. It lets a create succeed without a separate purchase step.

### Get the auto-reserve settings

Get the auto-reserve settings to read how an organization reserves Macs on its own. Settings are stored values that control how a service behaves, and a read returns them without changing them.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Navigate to the **macOS Sandboxes** section

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/macos-settings' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in token, because API keys cannot read or change the macOS settings.

### Set the auto-reserve settings

Set the auto-reserve settings to change how an organization reserves Macs on its own. A partial update changes only the stored values it names.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Navigate to the **macOS Sandboxes** section
3. Click the **Auto-reserve Macs** switch
4. Click **Turn On**
5. Enter the **Auto-reserve limit**
6. Click **Save**

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/macos-settings' \
  --request PATCH \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "macos_auto_reserve": true, "macos_auto_reserve_max_reservations": 4 }'
```

| **Field** | **Description** |
| --- | --- |
| `macos_auto_reserve` | Turns auto-reserve on or off.<br />**Default:** the stored value |
| `macos_auto_reserve_max_reservations` | Sets the most auto-reserved reservations that the organization holds at once.<br />**Default:** the stored value<br />**Minimum:** `1`<br />**Maximum:** `2147483647` |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in token, because API keys cannot read or change the macOS settings.
> - **Compatibility:** The request must set at least one of macos_auto_reserve and macos_auto_reserve_max_reservations.
> - **Effects:** With auto-reserve on, a macOS create or start buys a reservation when the organization has none in the region. The setting is also the default automatic renewal of each new reservation.

## Reservation end

A reservation end is the point at which the last paid period of a fixed-term hardware rental is over without a renewal. It returns the hardware to the provider, which erases it before the next customer.

The end of a Mac reservation is the close of its last paid period, at which the organization gives the Mac back. It shuts down every sandbox on the Mac and decides what becomes of its data. The end belongs to one reservation, so other Macs of the organization keep running.

Watch the end of the period of each reservation, and [renew it](#renew-a-reservation) before then to keep its sandboxes running. After the end, [continue the work](#continue-after-the-end) of a persistent sandbox by starting it on another reserved Mac. A renewal planned ahead keeps long builds and tests running from one period into the next.

| **Step** | **What happens**                                                                                                                       |
| -------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| **1**    | The reservation enters the `ending` status, and no sandbox can start, resume, or be created on it.                                 |
| **2**    | Persistent sandboxes shut down, paused ones after a resume, and each one keeps its disk and enters the `stopped` state.               |
| **3**    | Sandboxes that are not persistent are deleted with their data.                                                                         |
| **4**    | When the disk of every persistent sandbox is saved, the Mac is erased: the sandbox disks, the console logs, and the macOS user and its files. |
| **5**    | The Mac is checked and goes back to the pool for the next customer.                                                                    |
| **6**    | The reservation enters the `released` status, and its persistent sandboxes stay stopped.                                           |

| **Data**                              | **After the end**                                                                                                        |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| **Disk of a persistent sandbox**      | Kept with the sandbox, which stays stopped until you start it or delete it.                                              |
| **Snapshots you made**                | Kept, named ones until you delete them and unnamed ones while a sandbox is created from them at least once every 7 days. |
| **Usage records and bills**           | Kept.                                                                                                                    |
| **Sandboxes that are not persistent** | Lost.                                                                                                                    |
| **Memory of paused sandboxes**        | Lost, while the disk is kept.                                                                                            |
| **Console logs**                      | Lost.                                                                                                                    |
| **The Mac**                           | Erased.                                                                                                                  |

### Continue after the end

Continue after the end to pick up the work of a persistent sandbox on a new reservation. A disk image saved from a stopped machine boots again on other hardware with the same files.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Start**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

await daytona.v2.start('SANDBOX_ID', { timeoutSeconds: 120 }) // [!code highlight] [!code word:start:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `timeoutSeconds` | Sets how many seconds the call waits for the sandbox to reach the new state.<br />**Default:** `60`<br />**Value:** `0` for no limit |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be stopped. The organization must hold a reservation in the region with room for the sandbox, unless the start buys one through [auto-reserve](./reservations.md#auto-reserve).
