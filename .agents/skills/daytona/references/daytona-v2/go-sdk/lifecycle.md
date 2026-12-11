# Lifecycle (Go SDK)

The states of a sandbox and the actions that move it between them.

A sandbox lifecycle is the set of states that a sandbox moves through from creation to deletion. A sandbox changes state when a user acts on it, or on its own when a timeout elapses. The actions it accepts, and what it keeps across them, depend on its type.

An ephemeral sandbox cannot be stopped or paused to be used later. Timeouts act on a sandbox without a request, and the action of each timeout decides whether the sandbox keeps its disk and memory.

Use lifecycle actions to free the processor and memory of a sandbox between tasks and to continue its work later. To start new sandboxes from a sandbox that is already set up, capture an [image](./images.md#capture-images) of it instead.

| **Lifecycle**              | [**Linux**](./linux-sandboxes.md) | [**Windows**](../platform/windows-sandboxes.md) | [**macOS**](./macos-sandboxes.md) | [**GPU**](../platform/gpu-sandboxes.md) |
| -------------------------- | --------- | ----------- | --------- | ------- |
| [**Stop and start**](#stop--start) | ✓         | ✓           | ✓         | ✗       |
| [**Pause and resume**](#pause--resume) | ✓         | ✗           | ✓         | ✗       |
| [**Fork**](#fork) | ✓         | ✗           | ✓         | ✗       |
| [**Delete**](#delete) | ✓         | ✓           | ✓         | ✓       |
| [**Spot (Preemption)**](./preemption.md) | ✓ | ✓ | ✗ | ✗ |

## Contents

- [States](#states)
- [Wait for state](#wait-for-state)
- [Stop / start](#stop--start)
- [Pause / resume](#pause--resume)
- [Fork](#fork)
- [Timeouts](#timeouts)
- [Update](#update)
- [Delete](#delete)

## States

A state is the condition of a sandbox at one point in its lifecycle, such as running or stopped. The state decides which requests the sandbox accepts and which actions can move it to another state.

The state of a sandbox is the single condition that the platform records for it at each moment, from its creation to its deletion. Each move to another state has one trigger, either a request on the sandbox or the platform itself, as when a timeout elapses. A sandbox in a resting state never runs again on its own, and a final state ends its lifecycle.

Read the state of a sandbox before you act on it, and [wait for a state](#wait-for-state) when the next step needs one. A state read earlier can be out of date by the time the next request arrives.

**Sandbox states:**

| **State**        | **API status**                 | **Kind**    | **Description**                                                                 |
| ---------------- | ------------------------------ | ----------- | ------------------------------------------------------------------------------- |
| **`queued`**     | **`queued`**                   | In progress | The create request is recorded and waits for its image before it is published for placement. |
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

**State transitions:**

| **Initial state** | **Target state** | **Trigger**                                                                        |
| ----------------- | ---------------- | ---------------------------------------------------------------------------------- |
| **`queued`**      | **`creating`**   | The image is ready and the create request is published for placement.             |
| **`creating`**    | **`starting`**   | The host has prepared the image and boots the virtual machine.                             |
| **`starting`**    | **`started`**    | The sandbox finishes booting and accepts requests.                                 |
| **`started`**     | **`stopping`**   | A stop or a restart is requested, a timeout with the stop action elapses, or the platform [reclaims](./preemption.md#reclaim-outcomes) a persistent spot sandbox that runs Windows or has a volume attached. |
| **`stopping`**    | **`stopped`**    | The virtual machine has shut down and the disk is kept.                                    |
| **`started`**     | **`pausing`**    | A pause is requested, a timeout with the pause action elapses, or the platform reclaims a persistent spot sandbox that runs Linux with no volume attached. |
| **`pausing`**     | **`paused`**     | The memory and processes are saved.                                                |
| **`paused`**      | **`stopping`**   | A stop is requested for a paused macOS sandbox, which discards its saved memory and keeps its disk. |
| **`stopped`**, **`paused`** | **`creating`** | A start or a resume is requested.                                        |
| **`creating`**, **`starting`**, **`started`** | **`destroying`** | A delete is requested, a timeout elapses, or the platform reclaims an ephemeral spot sandbox. |
| **`queued`**, **`creating`**, **`stopped`**, **`paused`**, **`error`** | **`destroyed`** | A delete is requested for a sandbox with no running virtual machine, so it skips **`destroying`**. |
| **`started`**     | **`destroyed`**  | The virtual machine shuts down on its own.                                                 |
| **`destroying`**  | **`destroyed`**  | The sandbox is removed and its resources are released.                             |
| **`queued`**, **`creating`**, **`starting`** | **`error`** | The image build, create, or boot fails.                               |
| **`creating`**, **`starting`**, **`started`**, **`destroying`** | **`error`** | The host of the sandbox is lost.                       |

## Wait for state

Wait for a sandbox to reach a state before a step that needs that state. A wait is a call that blocks until a resource reaches a target state or a time limit passes.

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
	err = sandbox.Wait(ctx, &daytona.WaitOptions{
		Until:   []daytona.SandboxState{daytona.SandboxStateStarted},
		Timeout: time.Minute,
	})
	if err != nil {
		log.Fatal(err)
	}

	// Block until the sandbox is in one of the listed states
	err = sandbox.Wait(ctx, &daytona.WaitOptions{
		Until:   []daytona.SandboxState{daytona.SandboxStateStarting, daytona.SandboxStateStarted},
		Timeout: time.Minute,
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Timeout` | Sets the wait limit.<br />**Default:** `time.Minute`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` to skip the wait, `daytona.WaitForever` for no limit |
| `Until` | Sets the states, and Wait returns on any of them.<br />**Default:** `[]daytona.SandboxState{daytona.SandboxStateStarted}`<br />**Format:** a non-empty list<br />**Value:** `daytona.SandboxStateQueued`, `daytona.SandboxStateStarting`, `daytona.SandboxStateStarted`, `daytona.SandboxStatePausing`, `daytona.SandboxStatePaused`, `daytona.SandboxStateStopping`, `daytona.SandboxStateStopped`, `daytona.SandboxStateDestroying`, or `daytona.SandboxStateDestroyed` |

## Stop / start

Stop a sandbox to shut down its operating system and free its processor and memory, and start it to boot again from the same disk. A stop is a clean shutdown that keeps the disk, unlike a delete.

| **Sandbox type** | **Restart** | **Start**                                                                                                                     | **Reservation**                                                                                                |
| ---------------- | ----------- | ----------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| **Linux**        | ✓           | Boots from the kept disk, and discards the saved memory and processes of a paused sandbox                                     | None                                                                                                           |
| **Windows**      | ✓           | Boots from the kept disk                                                                                                      | None                                                                                                           |
| **macOS** | ✗ | Boots on any Mac of the organization that has room, and iCloud asks the user to sign in again after a move to a different Mac. A paused sandbox refuses a start, so resume it, or stop it first to discard its saved memory and keep its disk | A start with no reservation in the region buys one if [auto-reserve](./macos-sandboxes.md#auto-reserve) is on. A stopped sandbox does not keep [automatic renewal](./macos-sandboxes.md#automatic-renewal) going |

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

	if err = sandbox.Stop(ctx, nil); err != nil {
		log.Fatal(err)
	}
	if err = sandbox.Start(ctx, &daytona.LifecycleWaitOptions{Timeout: 120 * time.Second}); err != nil {
		log.Fatal(err)
	}

	// Restart a running Linux or Windows sandbox in one call
	if err = sandbox.Restart(ctx, &daytona.LifecycleWaitOptions{Timeout: 120 * time.Second}); err != nil {
		log.Fatal(err)
	}

	// Stop a sandbox by ID, without fetching it first
	if err = client.Stop(ctx, "SANDBOX_ID", nil); err != nil {
		log.Fatal(err)
	}

	// Start a stopped sandbox by ID
	if err = client.Start(ctx, "SANDBOX_ID", &daytona.LifecycleWaitOptions{Timeout: 120 * time.Second}); err != nil {
		log.Fatal(err)
	}

	// Restart a running Linux or Windows sandbox by ID
	if err = client.Restart(ctx, "SANDBOX_ID", &daytona.LifecycleWaitOptions{Timeout: 120 * time.Second}); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Timeout` | Sets how long the call waits for the sandbox to reach the new state.<br />**Default:** `60*time.Second`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

## Pause / resume

Pause a sandbox to freeze its processes and save its memory, and resume it to continue where it stopped. A pause keeps running work without the cost of a new boot.

| **Sandbox type** | **Volumes**                                  | **Resume**                                                                                 | **Reservation**                                                      |
| ---------------- | -------------------------------------------- | ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------- |
| **Linux**        | A sandbox with volumes attached cannot pause | Continues the processes with the same boot                                                 | None                                                                 |
| **macOS** | Not supported | Continues from the saved memory, or boots from the disk when the memory cannot be restored, and then reports mac_boot_mode `cold_after_restore_failure` | A paused sandbox keeps its place on the reservation and counts as active, so its reservation keeps renewing |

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

	if err = sandbox.Pause(ctx, nil); err != nil {
		log.Fatal(err)
	}
	if err = sandbox.Resume(ctx, nil); err != nil {
		log.Fatal(err)
	}

	// Pause a sandbox by ID, without fetching it first
	if err = client.Pause(ctx, "SANDBOX_ID", nil); err != nil {
		log.Fatal(err)
	}

	// Resume a paused sandbox by ID
	if err = client.Resume(ctx, "SANDBOX_ID", nil); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Timeout` | Sets how long the call waits for the sandbox to reach the new state.<br />**Default:** `60*time.Second`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

## Fork

Fork a sandbox to copy its disk into a new, independent sandbox. A fork branches the state of a machine so that two copies continue separately.

| **Sandbox type** | **Memory**                                         | **Running source**                                                                                  | **Paused or stopped source**                                                          |
| ---------------- | -------------------------------------------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| **Linux**        | Copied by default, which pauses the source briefly | The fork starts on its own and continues the processes of the source, or boots fresh without memory | The fork stays paused with memory, or stopped without, until it is resumed or started |
| **macOS**        | Never copied, and a request for memory fails       | The fork boots with a new machine identity                                                          | The fork starts with a copy of the disk                                               |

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

	_, err = sandbox.Fork(ctx, &daytona.ForkOptions{Name: "agent-workspace-2"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Memory` | Copies the memory and running processes of the source into the fork.<br />**Default:** `true` on a Linux sandbox<br />**Format:** a pointer to a bool |
| `Name` | Sets the display name of the fork.<br />**Default:** the source name followed by -fork, or a generated name when that is not a valid name<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb- |
| `Wait` | Sets how long the call waits for the fork to settle.<br />**Default:** `60*time.Second`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

## Timeouts

Timeouts are timers that act on a sandbox automatically after a set interval, with an action that the sandbox type sets. They keep a sandbox that outlives its work or goes unused from holding resources.

| **Timeout**  | **Default**                                                                                     | **Action**                                                                                  |
| ------------ | ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| **Create**   | 3600 seconds                                                                                    | Delete                                                                                      |
| **Lifetime** | The project's [lifecycle default](./projects.md#lifecycle-defaults), otherwise 300 seconds, lowered to the organization's maximum | Delete on an ephemeral sandbox, and an action of its type on a persistent one, with the default of its type |
| **Idle**     | None, unless the project sets one                                                               | Delete on an ephemeral sandbox, and an action of its type on a persistent one, with no default |

| **Sandbox type** | **Delete** | **Stop**   | **Pause**  | **Default for a persistent sandbox**            |
| ---------------- | ---------- | ---------- | ---------- | ----------------------------------------------- |
| **Linux**        | ✓          | Persistent | Persistent | Pause                                           |
| **Windows**      | ✓          | Persistent | ✗          | Stop                                            |
| **macOS**        | ✓          | Persistent | ✗          | Stop                                            |
| **GPU**          | ✓          | ✗          | ✗          | None, because a GPU sandbox is always ephemeral |

| **Activity**               | **Idle timeout**                                                     | **Lifetime timeout** |
| -------------------------- | -------------------------------------------------------------------- | -------------------- |
| **Request or connection**  | Restarts the countdown while it is open                              | No effect            |
| **Command**                | Restarts the countdown while a request for it, such as a wait, is open | No effect          |
| **Background command**     | No effect once the request that started it returns                   | No effect            |
| **Idle timer reset**       | Restarts the countdown                                               | No effect            |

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
	_, err = client.Create(ctx, "", &daytona.CreateOptions{
		CreateTimeout: &createTimeout,
		LifecyclePolicy: &daytona.LifecyclePolicyOptions{
			Timeout:       24 * time.Hour,
			OnTimeout:     daytona.LifecycleActionDelete,
			IdleExpiry:    time.Hour,
			OnIdleTimeout: daytona.LifecycleActionDelete,
		},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CreateTimeout` | Sets how long the sandbox has to reach running before it is deleted.<br />**Default:** `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a time.Duration in whole seconds<br />**Value:** `daytona.WaitForever` for the maximum |
| `LifecyclePolicy` | Sets the timeouts of the sandbox. |
| `LifecyclePolicy.Timeout` | Sets the wall-clock lifetime of the sandbox.<br />**Default:** the project's lifecycle default, otherwise `5*time.Minute`, lowered to the organization's maximum<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a time.Duration in whole seconds |
| `LifecyclePolicy.OnTimeout` | Sets the action when the timeout elapses.<br />**Default:** the project's lifecycle default when Timeout is not set, otherwise `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionPause` for a persistent Linux sandbox and `daytona.LifecycleActionStop` for a persistent Windows or macOS sandbox<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox, and `daytona.LifecycleActionPause` for a persistent Linux sandbox |
| `LifecyclePolicy.IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoTimeout` for no idle timeout |
| `LifecyclePolicy.OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox, and `daytona.LifecycleActionPause` for a persistent Linux sandbox |

### Reset the idle timer

Reset the idle timer to count a sandbox as active without sending it a request. An idle timer measures the time since the last activity and fires its action when that time reaches the idle timeout.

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

	lifecycle, err := sandbox.ResetIdleTimer(ctx)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(lifecycle.LastActivityAt, lifecycle.IdleTimeoutAt)
}
```

## Update

Update a sandbox to change its timeouts after it is created. An update is a partial change to an existing resource: it sets the fields it names and keeps the rest.

| **Sandbox type** | **Actions**                                        | **Wake on request** |
| ---------------- | -------------------------------------------------- | ------------------- |
| **Linux**        | Delete, and stop and pause on a persistent sandbox | Persistent          |
| **Windows**      | Delete, and stop on a persistent sandbox           | ✗                   |
| **macOS**        | Delete, and stop on a persistent sandbox           | ✗                   |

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
	lifecycle, err := sandbox.UpdateLifecyclePolicy(ctx, &daytona.LifecyclePolicyOptions{
		IdleExpiry:    30 * time.Minute,
		OnIdleTimeout: daytona.LifecycleActionDelete,
	})
	if err != nil {
		log.Fatal(err)
	}
	if lifecycle.IdleExpiry != nil {
		fmt.Println(*lifecycle.IdleExpiry, lifecycle.OnIdleTimeout)
	}

	// Re-anchor the timeout to 1 hour from now
	lifecycle, err = sandbox.UpdateLifecyclePolicy(ctx, &daytona.LifecyclePolicyOptions{Timeout: time.Hour})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(lifecycle.TimeoutAt)

	// Clear the idle timeout
	_, err = sandbox.UpdateLifecyclePolicy(ctx, &daytona.LifecyclePolicyOptions{IdleExpiry: daytona.NoTimeout})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `IdleExpiry` | Sets the time without activity before the idle action.<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoTimeout` for no idle timeout |
| `OnIdleTimeout` | Sets the idle action.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox, and `daytona.LifecycleActionPause` for a persistent Linux sandbox |
| `OnTimeout` | Sets the timeout action.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox, and `daytona.LifecycleActionPause` for a persistent Linux sandbox |
| `Timeout` | Sets the time until the timeout, counted from now.<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a time.Duration in whole seconds |
| `WakeOnRequest` | Starts or resumes the sandbox when an authenticated toolbox, SSH, or private-preview request arrives.<br />**Format:** a pointer to a bool |

## Delete

Delete a sandbox to remove it and release its resources. Deletion removes a resource permanently, together with the data stored only in it.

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

	err = sandbox.Delete(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}

	// Delete by sandbox ID, without fetching the sandbox first
	err = client.Delete(ctx, "{sandboxId}", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the sandbox that client.Delete deletes.<br />**Required**<br />**Format:** a sandbox ID |
| `Timeout` | Sets how long the call waits for the sandbox to be deleted.<br />**Default:** `time.Minute`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoWait` to return once the delete is accepted, `daytona.WaitForever` for no limit |
