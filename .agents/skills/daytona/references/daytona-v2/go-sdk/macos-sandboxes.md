# macOS Sandboxes (Go SDK)

macOS virtual machine sandboxes, their capabilities, use cases, and architecture.

macOS sandboxes are **macOS virtual machines (VMs)** that run on dedicated Apple silicon. They let an agent or a person use macOS and Apple developer tools without owning or managing a Mac.

Daytona runs each macOS sandbox on a Mac that only one organization reserves, and code inside it sees a full macOS with a desktop and a shell. The sandbox lives only while the reservation holds that Mac.

Use macOS sandboxes to build and test software that needs macOS or Apple developer tools. Hold a Mac reservation for your organization before you create one, or let the create buy one for you.

| **Component**   | **Description**                                                                                        |
| --------------- | ------------------------------------------------------------------------------------------------------ |
| **Sandbox**     | An isolated macOS machine that runs code.                                                              |
| **Host**        | The physical Mac that runs one or more sandboxes.                                                      |
| **Guest**       | The macOS operating system that runs inside a sandbox, as opposed to the operating system of the host. |
| **Reservation** | The exclusive use of one Mac by one organization for a fixed period.                                   |
| **Model**       | The type of Mac, defined by its chip, memory, and disk.                                                |
| **Resources**   | The cores, memory, and disk of one sandbox.                                                            |
| **Image**       | A macOS disk that a sandbox starts from.                                                               |
| **Desktop**     | The graphical interface of an operating system, operated with a mouse and keyboard.                    |

## Contents

- [Use cases](#use-cases)
- [Create a macOS sandbox](#create-a-macos-sandbox)
- [Reserve a Mac](#reserve-a-mac)
- [Hardware](#hardware)
- [Resources](#resources)
- [User and password](#user-and-password)
- [Permissions](#permissions)

## Use cases

Sandboxes are used wherever code must run in a real environment, but you cannot trust the code or you cannot afford for it to affect anything else. Use macOS sandboxes when the software, build, or task requires macOS or Apple tooling.

- **Build and test Apple apps.** An agent or a CI job builds and tests iOS and macOS apps with Xcode and the iPhone simulator on a clean Mac. The base image ships with Xcode, its iPhone simulator, Homebrew, and Python. The image runs macOS 26.6.2, and its Homebrew includes CocoaPods, fastlane, and Node.js 24.

- **Computer-use agents on macOS.** An agent operates macOS applications through screenshots and mouse and keyboard input. Computer use also reads the accessibility tree, acts on controls, and records the screen. The desktop is 1280 by 800, and your own VNC client can connect to it over a WebSocket.

- **Long-lived build machines.** A persistent sandbox keeps its disk across stop and start, so installed tools and build caches stay between sessions. To keep the disk after the reservation ends, take a filesystem snapshot. Automatic renewal stops when every sandbox on the Mac is stopped, and the reservation then ends with its period.

- **Remote access over SSH.** A developer or a script connects to the Mac over SSH to run commands and inspect builds. The CLI opens the connection itself, and other SSH clients sign in with a short-lived sandbox token in the user name. The token is limited to one sandbox and to SSH, so no project API key goes into the SSH command.

- **Fleets of Macs.** One request reserves up to 100 Macs for parallel builds and tests. Each Mac is a separate reservation with its own ID, period, charge, and renewal. A minimum count accepts fewer Macs when not enough are available.

## Create a macOS sandbox

Create a macOS sandbox to get a macOS virtual machine on a reserved Mac. Creation boots a virtual machine from an image and gives it a fixed share of the hardware of its host.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Click **Create Sandbox**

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

	_, err = client.CreateMacOS(ctx, "base-macos", &daytona.CreateMacOSOptions{Region: "us-east-bos-1"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the macOS image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `AutoRenew` | Turns on [automatic renewal](#automatic-renewal) of the reservation that the create buys.<br />**Default:** the organization's auto-reserve setting |
| `CreateTimeout` | Sets how long the sandbox has to reach running before it is deleted.<br />**Default:** `time.Hour`, or `24*time.Hour` for an image captured on an earlier version of macOS sandboxes<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a duration of whole seconds<br />**Value:** `daytona.WaitForever` for the maximum |
| `Name` | Sets the display name.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix such as sbx_ or img_ |
| `Persistent` | Keeps the disk across stop and start.<br />**Default:** `false` |
| `Region` | Sets the region.<br />**Default:** the region of the named reservation, otherwise the only region with Macs, otherwise the project's or organization's default region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, or `us-east-iad-1` |
| `Reservation` | Sets the [reservation](#reserve-a-mac) that the sandbox runs on. A reservation that the create buys stays bought, even when the sandbox fails to start in time.<br />**Default:** any reservation of the organization in the region with room, or one that auto-reserve buys<br />**Format:** a reservation ID<br />**Value:** `"new"` for a new reservation of the cheapest model that fits |
| `Resources` | Sets the [resources](#resources) of the sandbox.<br />**Default:** the default resources of the Mac model |
| `Resources.CPU` | Sets the number of CPU cores.<br />**Default:** the default resources of the Mac model<br />**Minimum:** `4`<br />**Maximum:** the cores of the [Mac model](./macos-sandboxes.md#mac-models) |
| `Resources.MemoryGiB` | Sets the memory in GiB.<br />**Default:** the default resources of the Mac model<br />**Minimum:** `4`<br />**Maximum:** the memory of the [Mac model](./macos-sandboxes.md#mac-models)<br />**Format:** a value that converts to a whole number of MiB |
| `Resources.DiskGiB` | Sets the whole guest disk in GiB, macOS included.<br />**Default:** the default resources of the Mac model, or the disk size of a captured image<br />**Minimum:** `80`<br />**Maximum:** the sandbox disk space of the [Mac model](./macos-sandboxes.md#mac-models)<br />**Format:** a value that converts to a whole number of MiB |
| `Wait` | Sets how long create waits for the sandbox to start.<br />**Default:** `60*time.Second`<br />**Format:** whole seconds<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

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
5. Click **Reserve a Mac**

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

	reservation, err := client.Reservations().Create(ctx, "us-east-bos-1", &daytona.CreateReservationOptions{
		Model:          "m4pro-12c-24g",
		IdempotencyKey: "build-mac-2026-10-24",
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(reservation.ID, reservation.Status)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, or `us-east-iad-1` |
| `AutoRenew` | Turns on [automatic renewal](#automatic-renewal).<br />**Default:** the organization's auto-reserve setting |
| `IdempotencyKey` | Makes a retried purchase return the same reservation.<br />**Default:** a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII without leading or trailing spaces |
| `Model` | Sets the Mac [model](#mac-models) to reserve.<br />**Default:** the region's default model<br />**Value:** `m4-10c-16g`, `m4pro-12c-24g`, `m4pro-12c-48g`, or `m5pro-15c-24g` |

##### Reserve many Macs

Reserve many Macs to run builds and tests in parallel across a fleet. A bulk purchase buys several units of the same item in one request.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Select the **Mac model**
5. Enter 20 in the **Number of Macs** field
6. Click **Reserve 20 Macs**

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

	batch, err := client.Reservations().CreateBulk(ctx, "us-east-bos-1", 20, &daytona.CreateReservationsBulkOptions{
		Model:          "m4pro-12c-24g",
		MinCount:       10,
		IdempotencyKey: "ci-fleet-2026-10-24",
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("reserved %d of %d Macs\n", batch.Reserved, batch.Requested)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `region` | Sets the region whose Macs to reserve.<br />**Required**<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, or `us-east-iad-1` |
| `count` | Sets how many Macs to reserve.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `100` |
| `IdempotencyKey` | Makes a retried purchase return the same reservations.<br />**Default:** a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII without leading or trailing spaces |
| `MinCount` | Sets the fewest Macs to accept when fewer than the count are available.<br />**Default:** the count<br />**Minimum:** `1`<br />**Maximum:** the count |
| `Model` | Sets the Mac [model](#mac-models) to reserve.<br />**Default:** the region's default model<br />**Value:** `m4-10c-16g`, `m4pro-12c-24g`, `m4pro-12c-48g`, or `m5pro-15c-24g` |

### List reservations

List reservations to see which Macs an organization holds and when their periods end. A reservation list is a record of past purchases as well as a view of the current ones.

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
		page, err := client.Reservations().List(ctx, &daytona.ListReservationsOptions{Limit: 100, Cursor: cursor})
		if err != nil {
			log.Fatal(err)
		}
		for _, r := range page.Items {
			fmt.Println(r.ID, r.Status, r.Model, r.PeriodEnd, r.AutoRenew)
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
| `Cursor` | Continues from a previous page.<br />**Format:** the NextCursor of the previous page |
| `Limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

##### Iterate over all reservations

Iterate over all reservations to read every page without handling cursors. An iterator fetches the next page when the current one runs out.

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

	for r, err := range client.Reservations().ListAll(ctx, nil) {
		if err != nil {
			log.Fatal(err)
		}
		fmt.Println(r.ID, r.Status, r.Model, r.PeriodEnd, r.AutoRenew)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cursor` | Starts the iteration after a previous page.<br />**Format:** the NextCursor of the previous page |
| `Limit` | Sets the page size that the iterator fetches.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Get a reservation

Get a reservation to read its current status and the end of its period. A get reads one resource by its identifier and changes nothing.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click the reservation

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

	r, err := client.Reservations().Get(ctx, "RESERVATION_ID")
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(r.ID, r.Status, r.PeriodEnd, r.AutoRenew)
}
```

### Renew a reservation

Renew a reservation to buy the next period on the same Mac. A renewal extends a fixed-term purchase by one more term, without a new purchase.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click the reservation
3. Click **Renew**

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

	reservation, err := client.Reservations().Get(ctx, "RESERVATION_ID")
	if err != nil {
		log.Fatal(err)
	}

	_, err = client.Reservations().Renew(ctx, reservation.ID, &daytona.RenewReservationOptions{
		IdempotencyKey: "renew-" + reservation.ID + "-2",
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `IdempotencyKey` | Makes a retried renewal return the reservation without charging another period.<br />**Default:** a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII without leading or trailing spaces |

### Automatic renewal

Automatic renewal is the purchase of the next period of a fixed-term resource before the current one ends, without a request from its owner. It keeps the resource in use without a gap between periods.

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click the reservation
3. Click the **Auto-renew** switch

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

	reservation, err := client.Reservations().Get(ctx, "RESERVATION_ID")
	if err != nil {
		log.Fatal(err)
	}

	_, err = client.Reservations().Update(ctx, reservation.ID, false)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `autoRenew` | Turns automatic renewal on or off.<br />**Required** |

### Auto-reserve

Auto-reserve is the automatic reservation of a Mac when a sandbox needs one and none is held. It lets a create succeed without a separate purchase step.

##### Get the auto-reserve settings

Get the auto-reserve settings to read whether auto-reserve is on and how many reservations it may hold. Settings are stored values that control how a service behaves, and a read returns them without changing them.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Navigate to the **macOS Sandboxes** section

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/macos-settings' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

##### Set the auto-reserve settings

Set the auto-reserve settings to turn auto-reserve on or off, or to change how many reservations it may hold. A partial update changes only the stored values it names.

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

### Reservation end

A reservation end is the point at which the last paid period of a fixed-term hardware rental is over without a renewal. It returns the hardware to the provider, which erases it before the next customer.

The end of a Mac reservation comes with no grace period and no notice. Only the disks of persistent sandboxes survive it, each as an unnamed image, and everything else on the Mac is erased.

Watch the end of the period of each reservation, and [renew it](#renew-a-reservation) before then to keep its sandboxes running. After the end, [continue the work](#continue-after-the-end) of a persistent sandbox from its image. A failed export holds the erase for up to 24 hours, and the disk of that sandbox is then lost.

| **Step** | **What happens**                                                                                                                       |
| -------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| **1**    | The reservation enters the `ending` status, and no sandbox can start, resume, or be created on it.                                 |
| **2**    | Persistent sandboxes shut down, paused ones after a resume, and each one that ran is exported as an unnamed image that records its ID. |
| **3**    | Sandboxes that are not persistent are deleted with their data.                                                                         |
| **4**    | When every export is saved or has failed, the Mac is erased: the sandbox disks, the console logs, and the macOS user and its files.    |
| **5**    | The Mac is checked and goes back to the pool for the next customer.                                                                    |
| **6**    | The reservation enters the `released` status, and every sandbox on it is deleted.                                                  |

| **Data**                              | **After the end**                                                                                                        |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| **Disk of a persistent sandbox**      | Kept as an unnamed image unless its export fails, and deleted after 30 days without a create from it unless you name it. |
| **Snapshots you made**                | Kept, named ones until you delete them and unnamed ones while a sandbox is created from them at least once every 7 days. |
| **Usage records and bills**           | Kept.                                                                                                                    |
| **Sandboxes that are not persistent** | Lost.                                                                                                                    |
| **Memory of paused sandboxes**        | Lost, while the disk is exported.                                                                                        |
| **Console logs**                      | Lost.                                                                                                                    |
| **The Mac**                           | Erased.                                                                                                                  |

##### Continue after the end

Continue after the end to pick up the work of a persistent sandbox on a new reservation. A disk image saved from a stopped machine boots again on other hardware with the same files.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Select the image under **macOS image**
5. Click **Create Sandbox**

**main.go:**

```go
package main

import (
	"context"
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

	anonymous, persistent := true, true
	exports, err := client.Images().List(ctx, &daytona.ListImagesOptions{
		Anonymous: &anonymous,
		SandboxID: "OLD_SANDBOX_ID",
	})
	if err != nil {
		log.Fatal(err)
	}
	image := exports.Items[0]
	// Optional: keep it
	_, err = client.Images().Promote(ctx, image.ID, "ios-builder-day-2")
	if err != nil {
		log.Fatal(err)
	}
	_, err = client.CreateMacOS(ctx, image.ID, &daytona.CreateMacOSOptions{
		Region:     "us-east-bos-1",
		Persistent: &persistent,
		Wait:       120 * time.Second,
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the name that Promote gives the image.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix such as img_ or sbx_ |
| `Anonymous` | Lists only the images without a name.<br />**Default:** `false` |
| `SandboxID` | Lists only the images captured from one sandbox.<br />**Format:** a sandbox ID |

## Hardware

Hardware is the physical servers, processors, and accelerators that run sandboxes. Each sandbox gets a share of one host, and the processor of that host decides which compiled programs run natively in the sandbox.

### Mac models

Mac models are the types of Mac, defined by their chip, memory, and disk. A model decides how much hardware a Mac offers to the sandboxes that run on it.

| **Model**        | **ID**          | **CPU cores** | **Memory** | **Disk**   | **Sandboxes per Mac**   |
| ---------------- | --------------- | --------- | ---------- | ---------- | ----------------------- |
| **Apple M4**     | `m4-10c-16g`    | 10        | 16 GiB     | 80 GiB     | 1                       |
| **Apple M4 Pro** | `m4pro-12c-24g` | 12        | 24 GiB     | 276 GiB    | Up to 2                 |
| **Apple M4 Pro** | `m4pro-12c-48g` | 12        | 48 GiB     | 236 GiB    | Up to 2                 |
| **Apple M5 Pro** | `m5pro-15c-24g` | 15        | 24 GiB     | 287 GiB    | Up to 2                 |

1. Go to [Daytona Reservations ↗](https://app.daytona.com/dashboard/reservations)
2. Click **Reserve a Mac**
3. Select the **Region**
4. Click the **Mac model** field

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

	catalog, err := client.MacModels().Catalog(ctx, &daytona.MacCatalogOptions{Region: "us-east-bos-1"})
	if err != nil {
		log.Fatal(err)
	}
	for _, region := range catalog.Regions {
		for _, entry := range region.Models {
			perPeriod := "no price"
			if entry.Price != nil {
				perPeriod = fmt.Sprintf("$%.2f", float64(entry.Price.PeriodCents)/100)
			}
			fmt.Println(entry.Model.ID, "available:", entry.Available, "per period:", perPeriod)
		}
	}

	// Model specs only; the catalog adds prices and available Macs per region
	models, err := client.MacModels().List(ctx)
	if err != nil {
		log.Fatal(err)
	}
	for _, model := range models {
		fmt.Println(model.ID, model.Cores, model.MemoryMiB, model.MaxSandboxes)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Limits the catalog to one region.<br />**Default:** every region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, or `us-east-iad-1` |

## Resources

Resources are the processor cores, memory, and disk space that a sandbox reserves to run code. A host sets these resources aside for each sandbox, so that the sandboxes on one host do not take them from each other.

| **macOS** | **ID** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- | --- |
| **Apple M4** | `m4-10c-16g` | 10 cores<br />16 GiB memory<br />80 GiB disk | 4 cores<br />4 GiB memory<br />80 GiB disk | 10 cores<br />16 GiB memory<br />80 GiB disk |
| **Apple M4 Pro** | `m4pro-12c-24g` | 6 cores<br />12 GiB memory<br />122 GiB disk | 4 cores<br />4 GiB memory<br />80 GiB disk | 12 cores<br />24 GiB memory<br />276 GiB disk |
| **Apple M4 Pro** | `m4pro-12c-48g` | 6 cores<br />24 GiB memory<br />102 GiB disk | 4 cores<br />4 GiB memory<br />80 GiB disk | 12 cores<br />48 GiB memory<br />236 GiB disk |
| **Apple M5 Pro** | `m5pro-15c-24g` | 7 cores<br />12 GiB memory<br />127 GiB disk | 4 cores<br />4 GiB memory<br />80 GiB disk | 15 cores<br />24 GiB memory<br />287 GiB disk |

### CPU cores

A CPU core is one processing unit of a processor, which runs its own stream of instructions. With simultaneous multithreading, a core runs two threads at once, and a virtual machine sees each thread as a virtual CPU, or vCPU. Cloud platforms size and bill virtual machines in cores or in vCPUs.

| **macOS** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **CPU cores** | The default of the [Mac model](#mac-models) | 4 cores | The cores of the [Mac model](#mac-models) |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Enter the **Cores**
5. Click **Create Sandbox**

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

	_, err = client.CreateMacOS(ctx, "base-macos", &daytona.CreateMacOSOptions{
		Region:    "us-east-bos-1",
		Resources: &daytona.MacOSResources{CPU: 6},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the [resources](#resources) of the sandbox.<br />**Default:** the default resources of the Mac model |
| `Resources.CPU` | Sets the number of CPU cores.<br />**Default:** the default resources of the Mac model<br />**Minimum:** `4`<br />**Maximum:** the cores of the [Mac model](./macos-sandboxes.md#mac-models) |

### Memory

Memory is the working storage that a processor reads and writes while programs run, and its contents are lost when the machine stops. A virtual machine gets a share of the memory of its host, which its guest sees as its own physical memory. Cloud platforms size and bill virtual machines in gibibytes of memory.

| **macOS** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **Memory** | The default of the [Mac model](#mac-models) | 4 GiB | The memory of the [Mac model](#mac-models) |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Enter the **Memory**
5. Click **Create Sandbox**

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

	_, err = client.CreateMacOS(ctx, "base-macos", &daytona.CreateMacOSOptions{
		Region:    "us-east-bos-1",
		Resources: &daytona.MacOSResources{MemoryGiB: 12},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the [resources](#resources) of the sandbox.<br />**Default:** the default resources of the Mac model |
| `Resources.MemoryGiB` | Sets the memory in GiB.<br />**Default:** the default resources of the Mac model<br />**Minimum:** `4`<br />**Maximum:** the memory of the [Mac model](./macos-sandboxes.md#mac-models)<br />**Format:** a value that converts to a whole number of MiB |

### Storage

Storage is the disk space that a virtual machine reads and writes, on a disk of its host or on storage that outlives the virtual machine. A disk on the host belongs to one virtual machine, while network storage can keep files beyond any one virtual machine and be shared between them.

| **macOS** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **Disk** | The default of the [Mac model](#mac-models), or the disk size of a captured image | 80 GiB | The sandbox disk space of the [Mac model](#mac-models) |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Enter the **Disk**
5. Click **Create Sandbox**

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

	_, err = client.CreateMacOS(ctx, "base-macos", &daytona.CreateMacOSOptions{
		Region:    "us-east-bos-1",
		Resources: &daytona.MacOSResources{DiskGiB: 100},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the [resources](#resources) of the sandbox.<br />**Default:** the default resources of the Mac model |
| `Resources.DiskGiB` | Sets the whole guest disk in GiB, macOS included.<br />**Default:** the default resources of the Mac model, or the disk size of a captured image<br />**Minimum:** `80`<br />**Maximum:** the sandbox disk space of the [Mac model](./macos-sandboxes.md#mac-models)<br />**Format:** a value that converts to a whole number of MiB |

## User and password

An operating system user is the account that a desktop session and all of its processes run as. Its password protects system settings and the locked screen.

The user of a macOS sandbox is an administrator account that signs in at start, so the desktop opens without a login screen. A sandbox from a filesystem snapshot keeps its source's user settings, including a changed password.

Enter the password when macOS asks for it, such as when you allow an app under Privacy & Security or unlock the screen. SSH and the desktop view check your sandbox token instead of this password.

| **Property**         | **Value**                                                                                       |
| -------------------- | ----------------------------------------------------------------------------------------------- |
| **User**             | `lume`                                                                                          |
| **Password**         | `lume`                                                                                          |
| **Administrator**    | Yes                                                                                             |
| **`sudo`**           | Does not ask for a password                                                                     |
| **Sign-in at start** | Automatic                                                                                       |
| **Screen lock**      | Only when you lock the screen or the display sleeps, and the sandbox does not sleep on its own. |

## Permissions

macOS sandboxes and Mac reservations use the sandbox permissions of their project, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md). The macOS settings of the organization use organization permissions instead of sandbox permissions.

Attaching secrets to a new sandbox also requires the permission to read secrets, and listing the images to continue from after a reservation ends requires the permission to read images. The [audit logs](./audit-logs.md) record sandbox creates and deletes, and Mac reservations and renewals.

| **Permission**           | **Grants**                                                                                                                       |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| **`read:sandboxes`**     | Get sandboxes, and list and get Mac reservations                                                                                 |
| **`write:sandboxes`**    | Create, stop, start, pause, resume, and fork sandboxes, use the toolbox and SSH, and reserve, renew, and update Mac reservations |
| **`delete:sandboxes`**   | Delete sandboxes                                                                                                                 |
| **`write:images`**       | Capture filesystem snapshots as images                                                                                           |
| **`read:organization`**  | Get the macOS settings                                                                                                           |
| **`write:organization`** | Change the macOS settings                                                                                                        |
