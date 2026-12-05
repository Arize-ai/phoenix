# Lifecycle (Go SDK)

The states of a sandbox and the actions that move it between them.

A sandbox lifecycle is the set of states that a sandbox moves through from creation to deletion. A sandbox changes state when a user acts on it, or on its own when a timeout elapses. The actions it accepts, and what it keeps across them, depend on its type.

A persistent sandbox can leave the running state and return to it with its disk, and on some sandbox types with its memory. An ephemeral sandbox cannot be stopped or paused to be used later. Timeouts act on a sandbox without a request, so a sandbox that is no longer used does not hold resources.

Act on a sandbox from the dashboard or in code, and set its timeouts when you create it. Wait for a state before a step that needs it, and check the table of each action for what each sandbox type supports.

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

A state is the condition of a sandbox at one point in its lifecycle, such as starting, running, or stopped. The state decides which requests the sandbox accepts and which actions can move it to another state.

A state is reported for every sandbox, and some interfaces use a status name instead of the state name. A sandbox moves to another state when an action, a timeout, or the platform changes it, and each move has one trigger.

Read the state of a sandbox before you act on it, and [wait for a state](#wait-for-state) when the next step needs one. The states table pairs each state with its status name, and the transitions table lists each move with its trigger.

**Sandbox states:**

| **State**        | **API status**                 | **Description**                                                                 |
| ---------------- | ------------------------------ | ------------------------------------------------------------------------------- |
| **`queued`**     | **`queued`**                   | The create request is recorded and waits for its image before it is published for placement. |
| **`creating`**   | **`pending`**, **`assigned`**  | The sandbox waits for a host, and the host it is placed on prepares its image.  |
| **`starting`**   | **`booting`**                  | The virtual machine is booting and will be ready to use.                                |
| **`started`**    | **`running`**                  | The sandbox is running and ready to accept requests.                            |
| **`pausing`**    | **`pausing`**                  | The sandbox is saving its memory and processes before it pauses.                |
| **`paused`**     | **`paused`**                   | The memory, processes, and disk of a persistent sandbox are saved, and it accepts no requests. |
| **`stopping`**   | **`stopping`**                 | The virtual machine is shutting down.                                                   |
| **`stopped`**    | **`stopped`**                  | The virtual machine of a persistent sandbox is shut down, its disk is kept, and it accepts no requests. |
| **`destroying`** | **`deleting`**                 | The sandbox is being deleted.                                                   |
| **`destroyed`**  | **`deleted`**                  | The sandbox and its storage are removed.                                        |
| **`error`**      | **`failed`**, **`lost`**       | The image build, create, or boot failed, or the host or virtual machine of the sandbox was lost. |
| **`unknown`**    |                                | The SDK does not recognize the status the API reports.                          |

**State transitions:**

| **Initial state** | **Target state** | **Trigger**                                                                        |
| ----------------- | ---------------- | ---------------------------------------------------------------------------------- |
| **`queued`**      | **`creating`**   | The image is ready and the create request is published for placement.             |
| **`creating`**    | **`starting`**   | The host has prepared the image and boots the virtual machine.                             |
| **`starting`**    | **`started`**    | The sandbox finishes booting and accepts requests.                                 |
| **`started`**     | **`stopping`**   | A stop or a restart is requested, or a timeout with the stop action elapses.       |
| **`stopping`**    | **`stopped`**    | The virtual machine has shut down and the disk is kept.                                    |
| **`started`**     | **`pausing`**    | A pause is requested, or a timeout with the pause action elapses.                  |
| **`pausing`**     | **`paused`**     | The memory and processes are saved.                                                |
| **`stopped`**, **`paused`** | **`creating`** | A start or a resume is requested.                                        |
| **`creating`**, **`starting`**, **`started`** | **`destroying`** | A delete is requested, a timeout elapses, or the platform reclaims a spot sandbox. |
| **`queued`**, **`creating`**, **`stopped`**, **`paused`**, **`error`** | **`destroyed`** | A delete is requested for a sandbox with no running virtual machine, so it skips **`destroying`**. |
| **`started`**     | **`destroyed`**  | The virtual machine shuts down on its own.                                                 |
| **`destroying`**  | **`destroyed`**  | The sandbox is removed and its resources are released.                             |
| **`queued`**, **`creating`**, **`starting`** | **`error`** | The image build, create, or boot fails.                               |
| **`creating`**, **`starting`**, **`started`**, **`destroying`** | **`error`** | The host of the sandbox is lost.                       |

## Wait for state

Wait for a sandbox to reach a state before a step that needs that state. A wait is a call that blocks until a resource reaches a target state or a time limit passes, without polling.

A wait on a sandbox returns as soon as the sandbox reaches one of the target states. It stops early in a state from which the target is unreachable, such as the error or destroyed state.

Wait for the sandbox to start after a create that returns at once, so that the next step finds it running. The [sandbox states](#states) table pairs each state with the status name that some interfaces use instead.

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
| `Timeout` | Sets the wait limit.<br />**Default:** `time.Minute`<br />**Value:** `daytona.NoWait` to skip the wait, `daytona.WaitForever` for no limit<br />**Example:** `2*time.Minute` |
| `Until` | Sets the states, and Wait returns on any of them.<br />**Default:** `[]daytona.SandboxState{daytona.SandboxStateStarted}`<br />**Format:** a non-empty list<br />**Value:** `daytona.SandboxStateQueued`, `daytona.SandboxStateStarting`, `daytona.SandboxStateStarted`, `daytona.SandboxStatePausing`, `daytona.SandboxStatePaused`, `daytona.SandboxStateStopping`, `daytona.SandboxStateStopped`, `daytona.SandboxStateDestroying`, or `daytona.SandboxStateDestroyed`<br />**Example:** `[]daytona.SandboxState{daytona.SandboxStateStopped}` |

## Stop / start

Stop a sandbox to shut down its operating system and free its processor and memory, and start it to boot again from the same disk. A stop is a clean shutdown that keeps the disk, unlike a delete.

A stop of a persistent sandbox ends its processes and keeps its disk, and a start boots it again from that disk. A stopped sandbox accepts no requests, and a request to it does not start it.

Stop a persistent sandbox between sessions to free its processor and memory, and start it when the work continues. Each call returns once the sandbox reaches the new state.

| **Sandbox type** | **Restart** | **Disk**             | **Start**                                                                                                                     | **Reservation**                                                                                                |
| ---------------- | ----------- | -------------------- | ----------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| **Linux**        | ✓           | Kept                 | Boots from the kept disk                                                                                                      | None                                                                                                           |
| **Windows**      | ✓           | Kept                 | Boots from the kept disk                                                                                                      | None                                                                                                           |
| **macOS** | ✗ | Kept on the same Mac, which keeps its disk room, while its cores, memory, and slot become available to other sandboxes | Boots on any Mac of the organization that has room, and iCloud asks the user to sign in again after a move to a different Mac | A start with no reservation in the region buys one if [auto-reserve](./macos-sandboxes.md#auto-reserve) is on. A stopped sandbox does not keep [automatic renewal](./macos-sandboxes.md#automatic-renewal) going |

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
| `Timeout` | Sets how long the call waits for the sandbox to reach the new state.<br />**Default:** `60*time.Second`<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit<br />**Example:** `120*time.Second` |

## Pause / resume

Pause a sandbox to freeze its processes and save its memory, and resume it to continue where it stopped. A pause keeps running work without the cost of a new boot.

A pause of a persistent sandbox saves its memory, processes, and disk, and a resume continues them without a new boot. A paused sandbox accepts no requests, and a request to it does not resume it.

Pause a persistent sandbox to keep its processes between sessions without holding its processor and memory. A sandbox that cannot pause can still stop, which keeps its disk.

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
| `Timeout` | Sets how long the call waits for the sandbox to reach the new state.<br />**Default:** `60*time.Second`<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit<br />**Example:** `120*time.Second` |

## Fork

Fork a sandbox to copy its disk into a new, independent sandbox. A fork branches the state of a machine so that two copies continue separately.

A fork of a persistent sandbox is a new sandbox with its own ID, made from a copy of the disk of the source. The source keeps its state, and the fork continues separately from it.

Fork a sandbox to try several changes from one state without touching the source. Give each fork its own name to tell the copies apart.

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
| `Memory` | Copies the memory and running processes of the source into the fork.<br />**Default:** `true` on a Linux sandbox<br />**Format:** a pointer to a bool<br />**Rules:** not `true` on a macOS sandbox, which forks its disk only |
| `Name` | Sets the display name of the fork.<br />**Default:** the source name followed by -fork, or a generated name when that is not a valid name<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-<br />**Example:** `"agent-workspace-2"` |
| `Wait` | Sets how long the call waits for the fork to settle.<br />**Default:** `60*time.Second`<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit<br />**Example:** `120*time.Second` |

## Timeouts

Timeouts are timers that end a sandbox automatically after a set interval. They keep a sandbox that fails to start, outlives its work, or goes unused from holding resources.

A sandbox has three timeouts: the create timeout deletes a sandbox that does not start in time, and the lifetime and idle timeouts act on a running one. When one of these elapses, an ephemeral sandbox is deleted, and a [persistent](./persistence.md) one takes the action that the timeout sets.

Set a create timeout to delete a sandbox that does not start in time, and a lifetime timeout to cap how long it runs. Set an idle timeout with its action to act on a sandbox once unused, and [reset the idle timer](#reset-the-idle-timer) during background work. Change the timeouts later with an [update](#update).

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
| `CreateTimeout` | Sets how long the sandbox has to reach running before it is deleted.<br />**Default:** `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a whole number of seconds<br />**Value:** `daytona.WaitForever` for the maximum |
| `LifecyclePolicy` | Sets the timeouts of the sandbox.<br />**Example:** `&daytona.LifecyclePolicyOptions{Timeout: time.Hour, OnTimeout: daytona.LifecycleActionDelete}` |
| `Timeout` | Sets the wall-clock lifetime of the sandbox.<br />**Default:** the project's lifecycle default, otherwise `5*time.Minute`, lowered to the organization's maximum<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a whole number of seconds |
| `OnTimeout` | Sets the action when the timeout elapses.<br />**Default:** the project's lifecycle default when Timeout is not set, otherwise `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionPause` for a persistent Linux sandbox and `daytona.LifecycleActionStop` for a persistent Windows or macOS sandbox<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox, and `daytona.LifecycleActionPause` for a persistent Linux sandbox |
| `IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a whole number of seconds<br />**Rules:** only with OnIdleTimeout<br />**Value:** `daytona.NoTimeout` for no idle timeout |
| `OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Rules:** only with IdleExpiry<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox, and `daytona.LifecycleActionPause` for a persistent Linux sandbox |

### Reset the idle timer

Reset the idle timer to count a sandbox as active without sending it a request. An idle timer measures the time since the last activity and fires its action when that time reaches the idle timeout.

A reset of the idle timer of a sandbox counts as activity, so the idle timeout counts again from the reset. The lifetime timeout keeps its deadline. A reset works in every state except deleting and deleted, and a sandbox without an idle timeout returns no idle deadline.

Reset the idle timer during work that does not count as activity, such as a background command or a job outside the sandbox. To change the length of the idle timeout instead, [update](#update) the sandbox. A reset needs a project API key, so code inside the sandbox cannot keep its own sandbox running with a sandbox token.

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

An update of a sandbox changes its lifetime and idle timeouts in place, without recreating the sandbox. A new lifetime timeout counts from the update, not from the start of the sandbox.

Update a sandbox to move its lifetime timeout, or to set or clear its idle timeout. An ephemeral sandbox takes only the delete action, and updating a deleting or deleted sandbox fails.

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
| `IdleExpiry` | Sets the time without activity before the idle action.<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a whole number of seconds<br />**Rules:** `daytona.NoTimeout` not with OnIdleTimeout<br />**Value:** `daytona.NoTimeout` for no idle timeout<br />**Example:** `30*time.Minute` |
| `OnIdleTimeout` | Sets the idle action.<br />**Rules:** not with IdleExpiry `daytona.NoTimeout`<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox, and `daytona.LifecycleActionPause` for a persistent Linux sandbox |
| `OnTimeout` | Sets the timeout action.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox, and `daytona.LifecycleActionPause` for a persistent Linux sandbox |
| `Timeout` | Sets the time until the timeout, counted from now.<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a whole number of seconds<br />**Example:** `time.Hour` |
| `WakeOnRequest` | Starts or resumes the sandbox when an authenticated toolbox, SSH, or private-preview request arrives.<br />**Format:** a pointer to a bool<br />**Rules:** `true` only for a persistent Linux sandbox |

## Delete

Delete a sandbox to remove it and release its resources. Deletion removes a resource permanently, together with the data stored only in it.

A deletion of a sandbox works in any state and discards its disk and memory once the teardown finishes, and cannot be undone. Images and snapshots captured from the sandbox remain after it is deleted.

Delete a sandbox when its work is done. To keep files from it, take a [snapshot](./snapshots.md) or write the files to a [volume](./volumes.md) or other storage outside the sandbox first. The sandbox moves from deleting to deleted when the teardown finishes.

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
| `id` | Sets the sandbox that client.Delete deletes.<br />**Required**<br />**Format:** a sandbox ID<br />**Example:** `sandbox.ID()` |
| `Timeout` | Sets how long the call waits for the sandbox to be deleted.<br />**Default:** `time.Minute`<br />**Value:** `daytona.NoWait` to return once the delete is accepted, `daytona.WaitForever` for no limit<br />**Example:** `2*time.Minute` |
