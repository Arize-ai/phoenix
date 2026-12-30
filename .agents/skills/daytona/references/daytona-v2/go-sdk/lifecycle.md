# Lifecycle (Go SDK)

The states of a sandbox and the actions that move it between them.

A sandbox lifecycle is the set of states that a sandbox moves through from creation to deletion. A sandbox changes state when a user acts on it, or on its own when a timeout elapses.

The lifecycle of a sandbox is the record of its states that the platform keeps for that sandbox alone, so an action on one sandbox never changes the state of another. Each state decides whether the sandbox holds a processor, memory, and disk.

Use lifecycle actions to free the processor and memory of a sandbox between tasks and to continue its work later. To start new sandboxes from a sandbox that is already set up, capture an [image](./images.md#capture-images) of it instead.

| **Lifecycle**              | **Linux** | **Windows** | **macOS** | **GPU** |
| -------------------------- | --------- | ----------- | --------- | ------- |
| [**Stop and start**](#stop--start) | ✓         | ✓           | ✓         | ✗       |
| [**Restart**](#restart) | ✓         | ✓           | ✗         | ✓       |
| [**Pause and resume**](#pause--resume) | ✓         | ✓           | ✓         | ✗       |
| [**Fork**](#fork) | ✓         | ✓           | ✓         | ✗       |
| [**Resize**](#resize) | ✗         | ✗           | ✓         | ✗       |
| [**Delete**](#delete) | ✓         | ✓           | ✓         | ✓       |
| [**Spot (Preemption)**](./preemption.md) | ✓ | ✓ | ✗ | ✗ |

## Contents

- [States](#states)
- [Wait for state](#wait-for-state)
- [Stream state changes](#stream-state-changes)
- [Stop / start](#stop--start)
- [Restart](#restart)
- [Pause / resume](#pause--resume)
- [Fork](#fork)
- [Timeouts](#timeouts)
- [Update](#update)
- [Resize](#resize)
- [Delete](#delete)

## States

A state is the condition of a sandbox at one point in its lifecycle, such as running or stopped. The state decides which requests the sandbox accepts and which actions can move it to another state.

The state of a sandbox is the single condition that the platform records for it at each moment. Each move to another state has one trigger, either a request on the sandbox or the platform itself. A sandbox in a resting state never runs again on its own, and a final state ends its lifecycle.

Read the state of a sandbox before you act on it, and [wait for a state](#wait-for-state) when the next step needs one. Each step of a workflow then acts on a sandbox that is ready for it.

| **State**        | **API status**                 | **Kind**    | **Description**                                                                 |
| ---------------- | ------------------------------ | ----------- | ------------------------------------------------------------------------------- |
| **`queued`**     | **`queued`**                   | In progress | The create request is recorded and waits for its image or for free capacity before it is published for placement. |
| **`creating`**   | **`pending`**, **`assigned`**  | In progress | The sandbox waits for a host, and the host it is placed on prepares its image.  |
| **`starting`**   | **`booting`**                  | In progress | The virtual machine is booting and will be ready to use.                        |
| **`started`**    | **`running`**                  | Active      | The sandbox is running and ready to accept requests.                            |
| **`pausing`**    | **`pausing`**                  | In progress | The sandbox is saving its memory and processes before it pauses.                |
| **`paused`**     | **`paused`**                   | Resting     | The memory, processes, and disk of a persistent sandbox are saved, and it accepts no requests. It runs again only after a resume, a start, or a request that wakes it. |
| **`stopping`**   | **`stopping`**                 | In progress | The virtual machine is shutting down.                                           |
| **`stopped`**    | **`stopped`**                  | Resting     | The virtual machine of a persistent sandbox is shut down, its disk is kept, and it accepts no requests. It runs again only after a start or a request that wakes it. |
| **`destroying`** | **`deleting`**                 | In progress | The sandbox is being deleted.                                                   |
| **`destroyed`**  | **`deleted`**                  | Final       | The sandbox and its storage are removed.                                        |
| **`error`**      | **`failed`**, **`lost`**       | Final       | The image build, create, or boot failed, or the host or virtual machine of the sandbox was lost. The sandbox refuses a start and a resume, and accepts only a delete. |
| **`unknown`**    |                                |             | The SDK does not recognize the status the API reports, because the API can add statuses. |

| **Initial state** | **Target state** | **Trigger**                                                                        |
| ----------------- | ---------------- | ---------------------------------------------------------------------------------- |
| **`queued`**      | **`creating`**   | The image is ready and the create request is published for placement.             |
| **`creating`**    | **`starting`**   | The host has prepared the image and boots the virtual machine.                             |
| **`starting`**    | **`started`**    | The sandbox finishes booting and accepts requests.                                 |
| **`started`**     | **`stopping`**   | A stop is requested, a Linux or Windows sandbox restarts, a timeout with the stop action elapses, or the platform [reclaims](./preemption.md#reclaim-outcomes) a persistent spot sandbox that has a volume attached. |
| **`stopping`**    | **`stopped`**    | The virtual machine has shut down and the disk is kept.                                    |
| **`started`**     | **`pausing`**    | A pause is requested, a timeout with the pause action elapses, or the platform reclaims a persistent spot sandbox with no volume attached. |
| **`pausing`**     | **`paused`**     | The memory and processes are saved.                                                |
| **`paused`**      | **`stopping`**   | A stop is requested for a paused sandbox, which discards its saved memory and keeps its disk. |
| **`stopped`**, **`paused`** | **`creating`** | A start or a resume is requested, and free capacity is found for it. |
| **`creating`**, **`starting`**, **`started`** | **`destroying`** | A delete is requested, a timeout elapses, or the platform reclaims an ephemeral spot sandbox. |
| **`queued`**, **`creating`**, **`stopped`**, **`paused`**, **`error`** | **`destroyed`** | A delete is requested for a sandbox with no running virtual machine, so it skips **`destroying`**. |
| **`started`**     | **`destroyed`**  | The virtual machine shuts down on its own.                                                 |
| **`destroying`**  | **`destroyed`**  | The sandbox is removed and its resources are released.                             |
| **`queued`**, **`creating`**, **`starting`** | **`error`** | The image build, create, or boot fails, or the [create timeout](#create-timeout) passes. |
| **`creating`**, **`starting`**, **`started`**, **`destroying`** | **`error`** | The host of the sandbox is lost.                       |

### Capacity queue

The capacity queue holds a create, start, resume, or restart that the platform accepts while no host has room for it. The request waits until a host has room or its deadline passes, and the sandbox reports the pending request while it waits.

| **API field**              | **Description**                                                                                                  |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| **`create_timeout_at`**    | The deadline of the create, absent after the sandbox reaches its target status. A create that timed out keeps the deadline that passed. |
| **`error`**                | The failure detail: `queue_timed_out` when the sandbox was not placed before `create_timeout_at`, `boot_timed_out` when it was placed but did not reach `running` before then, or `image_build_timed_out` when the image build that it waited for timed out before it started. |
| **`start_pending`**        | Whether a start, resume, or restart that the sandbox accepted has not reached `running` yet. A stop cancels it.   |
| **`start_timeout_at`**     | The deadline of the pending start, resume, or restart, absent when none is pending.                              |
| **`last_error`**           | Why the last start, resume, or restart ended without running the sandbox, `QUEUE_TIMEOUT` when it was not placed before `start_timeout_at`, or `null`. The next accepted start, resume, or restart clears it. |
| **`version`**              | A counter that increases with every change to the sandbox. A read with a lower version than the response to a start, resume, or restart is from before that request. |

## Wait for state

Wait for a sandbox to reach a state before a step that needs that state. A wait is a call that blocks until a resource reaches a target state or a time limit passes.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Reaches every state, and reaches `stopped` and `paused` only when it is persistent. |
| **Windows** | ✓ | Reaches every state, and reaches `stopped` and `paused` only when it is persistent. |
| **macOS** | ✓ | Reaches every state, and reaches `stopped` and `paused` only when it is persistent. |
| **GPU** | ✓ | Never reaches `stopping`, `stopped`, `pausing`, or `paused`. |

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

	// Return from Create without waiting for the sandbox to start
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Wait: daytona.NoWait})
	if err != nil {
		log.Fatal(err)
	}

	// Block until the sandbox is started
	err = sandbox.Wait(ctx, &daytona.WaitOptions{ // [!code highlight] [!code word:sandbox.Wait:1]
		Until:   []daytona.SandboxState{daytona.SandboxStateStarted}, // [!code highlight]
		Timeout: time.Minute, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// Block until the sandbox is in one of the listed states
	err = sandbox.Wait(ctx, &daytona.WaitOptions{ // [!code highlight] [!code word:sandbox.Wait:1]
		Until:   []daytona.SandboxState{daytona.SandboxStateStarting, daytona.SandboxStateStarted}, // [!code highlight]
		Timeout: time.Minute, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Timeout` | Sets the wait limit.<br />**Default:** `time.Minute`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` to skip the wait, `daytona.WaitForever` for no limit |
| `Until` | Sets the states, and Wait returns on any of them.<br />**Default:** `[]daytona.SandboxState{daytona.SandboxStateStarted}`<br />**Format:** a non-empty list<br />**Value:** `daytona.SandboxStateQueued`, `daytona.SandboxStateStarting`, `daytona.SandboxStateStarted`, `daytona.SandboxStatePausing`, `daytona.SandboxStatePaused`, `daytona.SandboxStateStopping`, `daytona.SandboxStateStopped`, `daytona.SandboxStateDestroying`, or `daytona.SandboxStateDestroyed` |

> **Notes:**
>
> - **Effects:** The call fails when the timeout passes or the sandbox reaches `error`. It also fails when the sandbox starts to be deleted, unless Until holds `daytona.SandboxStateDestroyed`.

## Stream state changes

Stream state changes to follow many sandboxes over one connection instead of one request per sandbox. A state stream is an open connection on which a server sends the current state of a resource and then each update to it.

**API:**

```bash
# Create a single-use ticket for the stream of a region
curl 'https://api.daytona.com/events/{region}/ticket' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

**Response:**

```json
{
  "ticket": "{ticket}",
  "expires_in_ms": 30000,
  "subprotocol": "daytona.events.v1"
}
```

| **Response field** | **Description** |
| --- | --- |
| `ticket` | The single-use credential that opens the stream. |
| `expires_in_ms` | The time until an unused ticket expires, in milliseconds. |
| `subprotocol` | The WebSocket subprotocol of the stream. |

```bash
# WebSocket endpoint: send the ticket in the handshake header
# Sec-WebSocket-Protocol: daytona.events.v1, daytona.ticket.{ticket}
wss://api.daytona.com/events/{region}

# Text frame that starts the updates of a sandbox
{"type": "subscribe", "ids": [{"id": "{sandboxId}"}]}

# Text frame that ends them
{"type": "unsubscribe", "ids": ["{sandboxId}"]}

# Text frame that answers each {"type": "ping"} of the server
{"type": "pong"}
```

| **Field** | **Description** |
| --- | --- |
| `type` | Sets the kind of the frame.<br />**Required**<br />**Value:** `subscribe`, `unsubscribe`, `ping`, or `pong` |
| `ids` | Sets the sandboxes that the frame applies to.<br />**Required** for `subscribe` and `unsubscribe`<br />**Maximum:** 1,000 sandboxes<br />**Format:** objects with an id for `subscribe`, sandbox IDs for `unsubscribe` |

**Response:**

```json
{"type": "snapshot", "id": "{sandboxId}", "status": "pending", "version": 3, "error": null}
{"type": "event", "id": "{sandboxId}", "status": "running", "version": 5, "error": null}
```

| **Response field** | **Description** |
| --- | --- |
| `type` | The kind of the frame.<br />**Value:** `snapshot` for the current state, `event` for a change, `error` for a refused ID or frame, or `ping` or `pong` |
| `id` | The identifier of the sandbox. |
| `status` | The status of the sandbox.<br />**Value:** an API status in the [sandbox states](#states) |
| `version` | The version of the state, where a frame with a lower version than the last one is out of date. |
| `error` | The error message of the sandbox, or `null`. |

> **Notes:**
>
> - **Prerequisites:** The API key must be a project API key with the `read:sandboxes` permission. When the [list of regions](./regions.md#list-regions) gives an api_base_url for the region, both requests must use it in place of `https://api.daytona.com`.
> - **Effects:** The stream sends the latest state, so it can skip a state that the sandbox passes through quickly. The server closes a connection that leaves a ping unanswered for 10 seconds.
> - **Recovery:** On a closed connection, create a new ticket, connect again, and subscribe to every sandbox again.

## Stop / start

Stop a sandbox to shut down its operating system and free its processor and memory, and start it to boot again from the same disk. A stop is a clean shutdown that keeps the disk, unlike a delete.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | A start boots a stopped or paused sandbox from the kept disk, and discards the saved memory and processes of a paused sandbox. |
| **Windows** | ✓ | A start boots a stopped or paused sandbox from the kept disk. |
| **macOS** | ✓ | A start boots a stopped or paused sandbox from the kept disk on any Mac of the organization that has room, and discards the saved memory and processes of a paused sandbox. |
| **GPU** | ✗ | A GPU sandbox is always ephemeral, so it runs until it is deleted. |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Stop**
4. Click **Start**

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

	persistent := true
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Persistent: &persistent})
	if err != nil {
		log.Fatal(err)
	}

	if err = sandbox.Stop(ctx, nil); err != nil { // [!code highlight] [!code word:Stop:1]
		log.Fatal(err)
	}
	queueTimeout := 10 * time.Minute
	if err = sandbox.Start(ctx, &daytona.LifecycleWaitOptions{Timeout: 120 * time.Second, QueueTimeout: &queueTimeout}); err != nil { // [!code highlight] [!code word:Start:1]
		log.Fatal(err)
	}

	// Stop a sandbox by ID, without fetching it first
	if err = client.Stop(ctx, "SANDBOX_ID", nil); err != nil { // [!code highlight] [!code word:Stop:1]
		log.Fatal(err)
	}

	// Start a stopped sandbox by ID
	if err = client.Start(ctx, "SANDBOX_ID", &daytona.LifecycleWaitOptions{Timeout: 120 * time.Second}); err != nil { // [!code highlight] [!code word:Start:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `QueueTimeout` | Sets how long the start waits for free capacity before the sandbox returns to `stopped`.<br />**Default:** `24*time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a time.Duration in whole seconds<br />**Value:** `daytona.WaitForever` for the maximum |
| `Timeout` | Sets how long the call waits for the sandbox to reach the new state.<br />**Default:** `60*time.Second`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be persistent, which is set when it is created. The sandbox must be `stopped` or `paused`, and a start in any other state fails, so wait for a stop or a pause to finish first.
> - **Effects:** A start that finds no free capacity waits in the [capacity queue](#capacity-queue), and a stop cancels the waiting start. After a macOS sandbox starts on a different Mac, iCloud asks the user to sign in again.
> - **Recovery:** On a queue timeout, the sandbox is `stopped` with its disk, so start it again later or with a longer queue timeout.

## Restart

Restart a sandbox to boot its operating system again in one request. A restart ends every process and clears the memory, and the disk stays as it is.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Stops a running persistent sandbox, and starts it again from the kept disk. |
| **Windows** | ✓ | Stops a running persistent sandbox, and starts it again from the kept disk. |
| **macOS** | ✗ | A stop followed by a start takes the place of a restart. |
| **GPU** | ✓ | Reboots the sandbox in place with the same GPUs, address, and disk, with no wait for free capacity, except on a DGX Spark, which cannot restart. |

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

	persistent := true
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Persistent: &persistent})
	if err != nil {
		log.Fatal(err)
	}

	queueTimeout := 10 * time.Minute
	if err = sandbox.Restart(ctx, &daytona.LifecycleWaitOptions{Timeout: 120 * time.Second, QueueTimeout: &queueTimeout}); err != nil { // [!code highlight] [!code word:Restart:1]
		log.Fatal(err)
	}

	// Restart a sandbox by ID, without fetching it first
	if err = client.Restart(ctx, "SANDBOX_ID", &daytona.LifecycleWaitOptions{Timeout: 120 * time.Second}); err != nil { // [!code highlight] [!code word:Restart:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `QueueTimeout` | Sets how long the start after the stop waits for free capacity before the sandbox stays `stopped`.<br />**Default:** `24*time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a time.Duration in whole seconds<br />**Value:** `daytona.WaitForever` for the maximum |
| `Timeout` | Sets how long the call waits for the sandbox to run again.<br />**Default:** `60*time.Second`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be running, and a Linux or Windows sandbox must be persistent, which is set when it is created.
> - **Effects:** A restart ends the running processes and clears the memory of the sandbox, and keeps its disk. For a GPU sandbox, the call returns once the toolbox of the sandbox answers again.
> - **Recovery:** On a queue timeout, the sandbox is `stopped` with its disk, so start it again later or with a longer queue timeout.

## Pause / resume

Pause a sandbox to freeze its processes and save its memory, and resume it to continue where it stopped. A pause keeps running work without the cost of a new boot.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | A resume continues the processes with the same boot, and a sandbox with volumes attached cannot pause. |
| **Windows** | ✓ | A resume continues the processes with the same boot, with no wait for free capacity. |
| **macOS** | ✓ | A resume continues from the saved memory, or boots from the disk when the memory cannot be restored, and then reports mac_boot_mode `cold_after_restore_failure`, with no wait for free capacity. |
| **GPU** | ✗ | A GPU sandbox is always ephemeral, so its memory is never saved. |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Pause**
4. Click **Resume**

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

	persistent := true
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Persistent: &persistent})
	if err != nil {
		log.Fatal(err)
	}

	if err = sandbox.Pause(ctx, nil); err != nil { // [!code highlight] [!code word:Pause:1]
		log.Fatal(err)
	}
	queueTimeout := 10 * time.Minute
	if err = sandbox.Resume(ctx, &daytona.LifecycleWaitOptions{QueueTimeout: &queueTimeout}); err != nil { // [!code highlight] [!code word:Resume:1]
		log.Fatal(err)
	}

	// Pause a sandbox by ID, without fetching it first
	if err = client.Pause(ctx, "SANDBOX_ID", nil); err != nil { // [!code highlight] [!code word:Pause:1]
		log.Fatal(err)
	}

	// Resume a paused sandbox by ID
	if err = client.Resume(ctx, "SANDBOX_ID", nil); err != nil { // [!code highlight] [!code word:Resume:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `QueueTimeout` | Sets how long the resume waits for free capacity before the sandbox returns to `paused`.<br />**Default:** `24*time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a time.Duration in whole seconds<br />**Value:** `daytona.WaitForever` for the maximum |
| `Timeout` | Sets how long the call waits for the sandbox to reach the new state.<br />**Default:** `60*time.Second`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be persistent, which is set when it is created. A pause must finish before a resume, so wait for the paused state first.
> - **Effects:** A resume that finds no free capacity waits in the [capacity queue](#capacity-queue), and a stop cancels the waiting resume and leaves the sandbox paused.
> - **Recovery:** On a queue timeout, the sandbox is `paused` with its memory, so resume it again later or with a longer queue timeout.

## Fork

Fork a sandbox to copy its disk into a new, independent sandbox. A fork branches the state of a machine so that two copies continue separately.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Copies the memory by default, so the fork of a running source continues its processes, and the fork of a paused or stopped source stays paused or stopped. |
| **Windows** | ✓ | Always copies the memory, forks a running or paused source, and keeps the fork of a paused source paused until you resume it. |
| **macOS** | ✓ | Never copies the memory, so the fork boots from a copy of the disk with a new machine identity. |
| **GPU** | ✗ | A GPU sandbox is always ephemeral, and only a persistent sandbox forks. |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Fork**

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

	persistent := true
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Persistent: &persistent})
	if err != nil {
		log.Fatal(err)
	}

	_, err = sandbox.Fork(ctx, &daytona.ForkOptions{Name: "agent-workspace-2"}) // [!code highlight] [!code word:sandbox.Fork:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `IdempotencyKey` | Makes a retried fork of the same source with the same options return the same fork until the fork is deleted.<br />**Default:** a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |
| `Memory` | Copies the memory and running processes of the source into the fork.<br />**Default:** `true`<br />**Format:** a pointer to a bool |
| `Name` | Sets the display name of the fork.<br />**Default:** the source name followed by -fork, or a generated name when that is not a valid name<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb- |
| `Wait` | Sets how long the call waits for the fork to settle.<br />**Default:** `60*time.Second`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The source must be persistent, which is set when it is created.
> - **Compatibility:** A sandbox with volumes attached cannot be forked.
> - **Effects:** The fork copies the timeouts and the wake on request setting of the source, and its lifetime timeout counts from its own creation. The call returns the fork when the wait ends, even before the fork settles, so check its state.

## Timeouts

Timeouts are timers that act on a sandbox automatically after a set interval. They keep a sandbox that outlives its work or goes unused from holding resources. Platforms use them so that forgotten machines stop consuming compute without anyone having to notice them.

The timeouts of a sandbox are timers that count from an event such as its create request or its last activity. Each timer belongs to one sandbox, and a fired timer acts on that sandbox alone.

Set a lifetime timeout for work of a known length, and an idle timeout for a sandbox that waits for users or agents. To change the timers of a sandbox after it is created, [update it](#update). Each sandbox then holds resources only while its work needs them.

### Create timeout

A create timeout is a deadline for a new sandbox to be placed on a host and finish starting, counted from its create request. A create that finds no free capacity waits for it until the deadline, and a create that misses the deadline fails instead of holding resources.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Fails a sandbox that is not running when the timeout passes. |
| **Windows** | ✓ | Fails a sandbox that is not running when the timeout passes. |
| **macOS** | ✓ | Fails a sandbox that is not running when the timeout passes, and keeps a reservation that the create bought. |
| **GPU** | ✓ | Fails a sandbox that is not running when the timeout passes. |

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

	createTimeout := 10 * time.Minute
	_, err = client.Create(ctx, "", &daytona.CreateOptions{CreateTimeout: &createTimeout}) // [!code highlight] [!code word:CreateTimeout:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CreateTimeout` | Sets how long the sandbox has to be placed and reach running before the create fails.<br />**Default:** `24*time.Hour` on a deployment that keeps timed-out creates or for a macOS sandbox from an image that the Mac converts first, otherwise `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a time.Duration in whole seconds<br />**Value:** `daytona.WaitForever` for the maximum |

> **Notes:**
>
> - **Effects:** A create that times out leaves the sandbox in the `error` state for a day, or until it is deleted, with the cause in its [error](#capacity-queue). A delete cancels a create that still waits.
> - **Recovery:** On a create timeout, create the sandbox again with a new idempotency key, or delete the failed sandbox first, because a retry with the same key within one hour returns the failed sandbox.

### Lifetime timeout

A lifetime timeout is a limit on how long a sandbox runs, measured in wall-clock time whatever the sandbox does. It ends a sandbox that outlives its work, even one that stays busy.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Deletes an ephemeral sandbox, and pauses, stops, or deletes a persistent one, with pause as the default. |
| **Windows** | ✓ | Deletes an ephemeral sandbox, and stops, pauses, or deletes a persistent one, with stop as the default. |
| **macOS** | ✓ | Deletes an ephemeral sandbox, and stops or deletes a persistent one, with stop as the default. |
| **GPU** | ✓ | Deletes the sandbox, because a GPU sandbox is always ephemeral. |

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		LifecyclePolicy: &daytona.LifecyclePolicyOptions{Timeout: 24 * time.Hour, OnTimeout: daytona.LifecycleActionDelete}, // [!code highlight] [!code word:OnTimeout:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `LifecyclePolicy` | Sets the timeouts of the sandbox. |
| `LifecyclePolicy.Timeout` | Sets the wall-clock lifetime of the sandbox.<br />**Default:** the project's lifecycle default, otherwise `5*time.Minute`, lowered to the organization's maximum<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a time.Duration in whole seconds |
| `LifecyclePolicy.OnTimeout` | Sets the action when the timeout elapses.<br />**Default:** the project's lifecycle default when Timeout is not set, otherwise `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionPause` or `daytona.LifecycleActionStop` for a persistent sandbox<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` or `daytona.LifecycleActionPause` for a persistent sandbox |

> **Notes:**
>
> - **Compatibility:** The lifetime timeout cannot be turned off, only set to another length.

### Idle timeout

An idle timeout is a limit on how long a sandbox can go without activity before its action fires. Each new activity restarts the countdown, so the timer runs out only after a full interval with no activity.

| **Activity** | **Effect on the idle timeout** |
| --- | --- |
| **Request or connection** | Restarts the countdown while it is open |
| **Command** | Restarts the countdown while it runs |
| **Preview WebSocket** | Restarts the countdown only while its client sends data |
| **Background command** | No effect once the command that started it exits |
| **Idle timer reset** | Restarts the countdown |

#### Delete when idle

Delete a sandbox when it is idle to free its resources and its storage once nothing uses it.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Deletes an ephemeral or a persistent sandbox when the idle timeout elapses. |
| **Windows** | ✓ | Deletes an ephemeral or a persistent sandbox when the idle timeout elapses. |
| **macOS** | ✓ | Deletes an ephemeral or a persistent sandbox when the idle timeout elapses. |
| **GPU** | ✓ | Deletes the sandbox, which is the only idle action of a GPU sandbox. |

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		// [!code word:LifecycleActionDelete:1]
		LifecyclePolicy: &daytona.LifecyclePolicyOptions{IdleExpiry: time.Hour, OnIdleTimeout: daytona.LifecycleActionDelete}, // [!code highlight] [!code word:OnIdleTimeout:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `LifecyclePolicy` | Sets the timeouts of the sandbox. |
| `LifecyclePolicy.IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoTimeout` for no idle timeout<br />**Only with:** LifecyclePolicy.OnIdleTimeout |
| `LifecyclePolicy.OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` or `daytona.LifecycleActionPause` for a persistent sandbox<br />**Only with:** LifecyclePolicy.IdleExpiry |
#### Stop when idle

Stop a sandbox when it is idle to keep its disk for the next start while it holds no processor or memory.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Stops a persistent sandbox, and an ephemeral sandbox cannot take the action. |
| **Windows** | ✓ | Stops a persistent sandbox, and an ephemeral sandbox cannot take the action. |
| **macOS** | ✓ | Stops a persistent sandbox, and an ephemeral sandbox cannot take the action. |
| **GPU** | ✗ | A GPU sandbox is always ephemeral, so its only idle action is delete. |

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		Persistent:      new(true), // [!code highlight]
		// [!code word:LifecycleActionStop:1]
		LifecyclePolicy: &daytona.LifecyclePolicyOptions{IdleExpiry: time.Hour, OnIdleTimeout: daytona.LifecycleActionStop}, // [!code highlight] [!code word:OnIdleTimeout:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Persistent` | Keeps the disk across stop and start, and the memory across pause and resume.<br />**Default:** `false`<br />**Format:** a pointer to a bool |
| `LifecyclePolicy` | Sets the timeouts of the sandbox. |
| `LifecyclePolicy.IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoTimeout` for no idle timeout<br />**Only with:** LifecyclePolicy.OnIdleTimeout |
| `LifecyclePolicy.OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` or `daytona.LifecycleActionPause` for a persistent sandbox<br />**Only with:** LifecyclePolicy.IdleExpiry |

#### Pause when idle

Pause a sandbox when it is idle to keep its memory and running processes for the next resume.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Pauses a persistent sandbox, and an ephemeral sandbox cannot take the action. |
| **Windows** | ✓ | Pauses a persistent sandbox, and an ephemeral sandbox cannot take the action. |
| **macOS** | ✗ | A macOS sandbox pauses only on request, so its idle actions are stop and delete. |
| **GPU** | ✗ | A GPU sandbox is always ephemeral, so its only idle action is delete. |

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		Persistent:      new(true), // [!code highlight]
		// [!code word:LifecycleActionPause:1]
		LifecyclePolicy: &daytona.LifecyclePolicyOptions{IdleExpiry: time.Hour, OnIdleTimeout: daytona.LifecycleActionPause}, // [!code highlight] [!code word:OnIdleTimeout:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Persistent` | Keeps the disk across stop and start, and the memory across pause and resume.<br />**Default:** `false`<br />**Format:** a pointer to a bool |
| `LifecyclePolicy` | Sets the timeouts of the sandbox. |
| `LifecyclePolicy.IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoTimeout` for no idle timeout<br />**Only with:** LifecyclePolicy.OnIdleTimeout |
| `LifecyclePolicy.OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` or `daytona.LifecycleActionPause` for a persistent sandbox<br />**Only with:** LifecyclePolicy.IdleExpiry |

#### Reset the idle timer

Reset the idle timer to count a sandbox as active without sending it a request. An idle timer measures the time since the last activity and fires its action when that time reaches the idle timeout.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Restarts the idle countdown of the sandbox. |
| **Windows** | ✓ | Restarts the idle countdown of the sandbox. |
| **macOS** | ✓ | Restarts the idle countdown of the sandbox. |
| **GPU** | ✓ | Restarts the idle countdown of the sandbox. |

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{
		LifecyclePolicy: &daytona.LifecyclePolicyOptions{IdleExpiry: time.Hour, OnIdleTimeout: daytona.LifecycleActionDelete},
	})
	if err != nil {
		log.Fatal(err)
	}

	lifecycle, err := sandbox.ResetIdleTimer(ctx) // [!code highlight] [!code word:ResetIdleTimer:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(lifecycle.LastActivityAt, lifecycle.IdleTimeoutAt)
}
```

> **Notes:**
>
> - **Prerequisites:** The API key must have the `delete:sandboxes` permission when the idle action of the sandbox is delete.
> - **Compatibility:** The reset works in every state except `destroying` and `destroyed`, and on a sandbox with no idle timeout.
> - **Effects:** The reset does not start a stopped or paused sandbox.

### Wake on request

Wake on request is a setting that starts a stopped or paused sandbox when a request for it arrives. It lets a sandbox rest while nothing uses it and come back without a separate start.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Wakes a stopped or paused persistent sandbox when a request for it arrives. |
| **Windows** | ✗ | A stopped or paused sandbox runs again only after a start or a resume. |
| **macOS** | ✗ | A stopped or paused sandbox runs again only after a start or a resume. |
| **GPU** | ✗ | A GPU sandbox never stops or pauses, so it has nothing to wake. |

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

	persistent := true
	wake := true
	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		Persistent: &persistent, // [!code highlight]
		LifecyclePolicy: &daytona.LifecyclePolicyOptions{ // [!code highlight]
			IdleExpiry:    time.Hour, // [!code highlight]
			OnIdleTimeout: daytona.LifecycleActionPause, // [!code highlight]
			WakeOnRequest: &wake, // [!code highlight] [!code word:WakeOnRequest:1]
		}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `LifecyclePolicy` | Sets the timeouts of the sandbox. |
| `LifecyclePolicy.IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoTimeout` for no idle timeout |
| `LifecyclePolicy.OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` or `daytona.LifecycleActionPause` for a persistent sandbox |
| `LifecyclePolicy.WakeOnRequest` | Starts or resumes the sandbox when an authenticated toolbox, SSH, or private-preview request arrives.<br />**Default:** the project's lifecycle default for a persistent sandbox, otherwise `false`<br />**Format:** a pointer to a bool<br />**Value:** `false`, or `true` for a persistent sandbox |
| `Persistent` | Keeps the disk across stop and start, and the memory across pause and resume.<br />**Default:** `false`<br />**Format:** a pointer to a bool |

> **Notes:**
>
> - **Compatibility:** A request does not wake a sandbox that is still stopping or pausing, but the next request after it settles does.
> - **Effects:** A waking request waits until the sandbox runs, and a preview request also waits until the app accepts connections on its port.
> - **Recovery:** If a waking request fails before the app is ready, send it again, because the wake continues without it.

## Update

Update a sandbox to change its timeouts after it is created. An update is a partial change to an existing resource: it sets the fields it names and keeps the rest.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Changes the timeouts and their action, and sets stop, pause, and wake on request only on a persistent sandbox. |
| **Windows** | ✓ | Changes the timeouts and their action, and sets stop and pause only on a persistent sandbox. |
| **macOS** | ✓ | Changes the timeouts and their action, and sets stop only on a persistent sandbox. |
| **GPU** | ✓ | Changes the timeouts, and their action is always delete. |

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Delete the sandbox after 30 minutes without activity; omitted fields keep their current value
	lifecycle, err := sandbox.UpdateLifecyclePolicy(ctx, &daytona.LifecyclePolicyOptions{ // [!code highlight] [!code word:UpdateLifecyclePolicy:1]
		IdleExpiry:    30 * time.Minute, // [!code highlight]
		OnIdleTimeout: daytona.LifecycleActionDelete, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	if lifecycle.IdleExpiry != nil {
		fmt.Println(*lifecycle.IdleExpiry, lifecycle.OnIdleTimeout)
	}

	// Re-anchor the timeout to 1 hour from now
	lifecycle, err = sandbox.UpdateLifecyclePolicy(ctx, &daytona.LifecyclePolicyOptions{Timeout: time.Hour}) // [!code highlight] [!code word:UpdateLifecyclePolicy:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(lifecycle.TimeoutAt)

	// Clear the idle timeout
	_, err = sandbox.UpdateLifecyclePolicy(ctx, &daytona.LifecyclePolicyOptions{IdleExpiry: daytona.NoTimeout}) // [!code highlight] [!code word:UpdateLifecyclePolicy:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `IdleExpiry` | Sets the time without activity before the idle action.<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoTimeout` for no idle timeout<br />**Only with:** OnIdleTimeout on a sandbox with no idle timeout |
| `OnIdleTimeout` | Sets the idle action.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` or `daytona.LifecycleActionPause` for a persistent sandbox<br />**Only with:** IdleExpiry other than `daytona.NoTimeout`, or no IdleExpiry on a sandbox with an idle timeout |
| `OnTimeout` | Sets the timeout action.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` or `daytona.LifecycleActionPause` for a persistent sandbox |
| `Timeout` | Sets the time until the timeout, counted from now.<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a time.Duration in whole seconds |
| `WakeOnRequest` | Starts or resumes the sandbox when an authenticated toolbox, SSH, or private-preview request arrives.<br />**Format:** a pointer to a bool<br />**Value:** `false`, or `true` for a persistent sandbox |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `delete:sandboxes` permission to set a delete action, or to change a timeout whose current action is delete.
> - **Effects:** The update does not reset the idle timer. A change to OnTimeout alone keeps the current deadline.

## Resize

Resize a sandbox to change its CPU cores and memory after it is created. A resize gives a sandbox a new share of the processor and memory of its host, and keeps its disk.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✗ | The CPU cores and memory are set when the sandbox is created. |
| **Windows** | ✗ | The CPU cores and memory are set when the sandbox is created. |
| **macOS** | ✓ | Changes the CPU cores and memory of a stopped sandbox, which boots at the new size on its next start. |
| **GPU** | ✗ | The CPU cores and memory are set when the sandbox is created. |

**API:**

```bash
curl 'https://api.daytona.com/sandboxes/{sandboxId}/resize' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --data '{ "cores": 8, "memory_mib": 16384 }'
```

| **Field** | **Description** |
| --- | --- |
| `cores` | Sets the number of CPU cores.<br />**Default:** the current cores of the sandbox<br />**Minimum:** `4`<br />**Maximum:** the most cores of any [Mac model](./macos-sandboxes/mac-models.md) |
| `memory_mib` | Sets the memory in MiB.<br />**Default:** the current memory of the sandbox<br />**Minimum:** `4096`<br />**Maximum:** the most memory of any [Mac model](./macos-sandboxes/mac-models.md) |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be persistent and `stopped`. The request must set cores, memory_mib, or both.
> - **Limits:** One Mac model must have room for the cores, memory, and disk of the sandbox together.
> - **Effects:** The sandbox keeps its ID and its disk. Its next start needs a Mac of the organization with room for the new size.

## Delete

Delete a sandbox to remove it and release its resources. Deletion removes a resource permanently, together with the data stored only in it.

| **Sandbox** | **Supported** | **Description** |
| --- | --- | --- |
| **Linux** | ✓ | Removes the sandbox and its storage. |
| **Windows** | ✓ | Removes the sandbox and its storage. |
| **macOS** | ✓ | Removes the sandbox and its storage. |
| **GPU** | ✓ | Removes the sandbox and its storage, and frees its GPUs. |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Delete**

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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Delete(ctx, nil) // [!code highlight] [!code word:Delete:1]
	if err != nil {
		log.Fatal(err)
	}

	// Delete by sandbox ID, without fetching the sandbox first
	err = client.Delete(ctx, "{sandboxId}", nil) // [!code highlight] [!code word:Delete:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the sandbox that client.Delete deletes.<br />**Required**<br />**Format:** a sandbox ID |
| `Timeout` | Sets how long the call waits for the sandbox to be deleted.<br />**Default:** `time.Minute`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` to return once the delete is accepted, `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `delete:sandboxes` permission.
> - **Effects:** A delete cancels a create that waits for free capacity or boots. It deletes the sandbox and its data even while a start or a resume waits, so stop the sandbox instead to cancel only the start.
