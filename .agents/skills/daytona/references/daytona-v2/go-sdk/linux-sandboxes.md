# Linux Sandboxes (Go SDK)

Linux virtual machine sandboxes, their capabilities, use cases, and architecture.

Linux sandboxes are **Linux virtual machines (VMs)**. Each sandbox is a virtual machine, a microVM, that runs its own Linux kernel on shared physical hardware and has its own operating system, files, network connection, and fixed amount of processor, memory, and disk. The hardware enforces the boundary and isolation between sandboxes.

Daytona runs each Linux sandbox as a Firecracker microVM with its own guest kernel, on a host it shares with other sandboxes. Code inside it sees a Linux operating system with a shell, filesystem, and network, and nothing of the host or other sandboxes. Its filesystem and memory live on the host while the sandbox exists. Deleting the sandbox or losing the host discards both.

Use Linux sandboxes to run code from AI agents, coding agents, reinforcement learning environments, and users in isolation from your infrastructure and from each other.

| **Component**  | **Description**                                                                                                |
| -------------- | -------------------------------------------------------------------------------------------------------------- |
| **Sandbox**    | An isolated Linux machine that runs code.                                                                      |
| **Host**       | The physical server that runs many sandboxes at once.                                                          |
| **Guest**      | The operating system that runs inside a sandbox, as opposed to the operating system of the host.               |
| **Kernel**     | The core of an operating system, which manages memory, processes, files, and devices.                          |
| **Hypervisor** | Software on the host that creates virtual machines and keeps them separated from each other and from the host. |
| **Image**      | A packaged filesystem that defines what software a sandbox starts with.                                        |
| **Snapshot**   | A saved copy of the memory and disk of a sandbox at one point in time.                                         |

## Contents

- [Use cases](#use-cases)
- [Connect to the API](#connect-to-the-api)
- [Create a Linux sandbox](#create-a-linux-sandbox)
- [Resources](#resources)
- [Regions](#regions)
- [Lifecycle](#lifecycle)
- [Persistence](#persistence)
- [Snapshots](#snapshots)
- [Images](#images)
- [CPU architectures](#cpu-architectures)
- [CPU types](#cpu-types)
- [Spot](#spot)
- [Volumes](#volumes)
- [Network](#network)
- [Ports](#ports)
- [Secrets](#secrets)
- [Names](#names)
- [Labels](#labels)
- [Idempotency](#idempotency)
- [Logs](#logs)
- [Permissions](#permissions)

## Use cases

Sandboxes are used wherever code must run in a real environment, but you cannot trust the code or you cannot afford for it to affect anything else.

- **Code execution for AI agents.** An agent writes code, runs it in a sandbox, reads the output, and decides what to do next. The sandbox gives the agent a real shell and filesystem while keeping its actions away from your infrastructure. Once the agent is done, a delete discards the sandbox's filesystem and memory.

- **Coding agents.** An agent clones a repository, installs dependencies, edits files, runs the test suite, and opens a pull request, all inside one sandbox. The sandbox keeps its filesystem on its host until it is deleted. A filesystem snapshot saves that filesystem as an image, and new sandboxes boot from it with the captured files.

- **Reinforcement learning (RL).** Training runs create very large numbers of identical environments, run one episode in each, score the result, and discard the environment. Fast creation from a shared snapshot keeps the cost of each environment low. A restored sandbox resumes the captured processes and memory instead of booting.

- **Untrusted user code.** Online coding platforms, grading systems, and plugin hosts run code submitted by users without exposing other users or the service. Each sandbox is a microVM with its own Linux kernel. The hardware enforces the boundary between sandboxes.

- **Development environments.** A developer gets a preconfigured machine from an image, connects over SSH or from an editor, and previews web applications through a URL. Requests through SSH, VNC, and preview URLs count as activity for the idle timeout. A reset of the idle timer keeps the sandbox alive during work that Daytona does not count as activity.

## Connect to the API

Connect to the API to send the requests that create and manage sandboxes. A connection to a service needs its address and a credential, and reading both from the environment keeps them out of the source code that calls the service.

Linux sandboxes live behind the Daytona API, which the SDKs and the CLI connect to by default. It authenticates with a project API key.

Connect before you create a Linux sandbox programmatically. [Create a project API key](./api-keys.md#create-an-api-key) from the dashboard, then set it in the [environment](./authentication.md#environment-variables). Install SDK 2.x and the latest CLI with the commands in the tabs.

| **Service**     | **Address**                   |
| --------------- | ----------------------------- |
| **Dashboard**   | **`https://app.daytona.com`** |
| **Daytona API** | **`https://api.daytona.com`** |

**main.go:**

```go
package main

import (
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	client, err := daytona.New() // reads DAYTONA_API_KEY
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()
}
```

> **Notes:**
>
> - **Prerequisites:** The SDK must be installed with `go get go.daytona.com/sdk/v2@latest`, on Go 1.26 or later. The environment must set DAYTONA_API_KEY to a project API key. DAYTONA_V2_API_URL can stay unset, because the SDK defaults to `https://api.daytona.com`.
> - **Compatibility:** The SDK takes memory and disk in GiB and every timeout as a time.Duration.
> - **Clients:** In Go, close the client with Close when the program no longer uses it, because Close releases its connections.

## Create a Linux sandbox

Create a Linux sandbox to get a microVM: a virtual machine placed on a host that boots a guest kernel with a root filesystem from an image. A microVM provides only the devices a server needs, so many of them fit on one host at the same time.

A Linux sandbox is the default sandbox type: a Firecracker microVM with a fixed amount of processor, memory, and disk reserved for it on its host. It starts from the files and configuration of its [image](./images.md), so every sandbox created from the same image begins in the same state. Packages it installs and files it writes after boot stay in that sandbox only.

Create a Linux sandbox from the dashboard or programmatically. The sections below set its image, CPU, resources, region, timeouts, persistence, and the other options of a create.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Click **Create Sandbox**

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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUArch` | Sets the CPU architecture.<br />**Default:** the region's default architecture, or `amd64` if the region sets none<br />**Value:** `daytona.CPUArchAMD64` or `daytona.CPUArchARM64`<br />**Example:** `daytona.CPUArchARM64` |
| `CPUType` | Sets the CPU type, which also sets the CPU architecture.<br />**Default:** any CPU type of the CPU architecture<br />**Format:** the ID of a [CPU type](#cpu-types)<br />**Example:** `"zen5"` |
| `CreateTimeout` | Sets how long the sandbox has to reach running before it is deleted.<br />**Default:** `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a whole number of seconds<br />**Value:** `daytona.WaitForever` for the maximum |
| `Env` | Sets environment variables inside the sandbox.<br />**Format:** names of letters, digits, and underscores that do not start with a digit, and values of at most 64 KiB<br />**Example:** `map[string]string{"LOG_LEVEL": "debug"}` |
| `IdempotencyKey` | Makes a retried create return the same sandbox.<br />**Default:** a key derived from Name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space<br />**Example:** `"run-42-create"` |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID<br />**Example:** `"daytona-base"` |
| `Labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each<br />**Example:** `map[string]string{"team": "research"}` |
| `LifecyclePolicy` | Sets the timeouts of the sandbox.<br />**Example:** `&daytona.LifecyclePolicyOptions{Timeout: time.Hour, OnTimeout: daytona.LifecycleActionDelete}` |
| `Timeout` | Sets the wall-clock lifetime of the sandbox.<br />**Default:** the project's lifecycle default, otherwise `5*time.Minute`, lowered to the organization's maximum<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a whole number of seconds |
| `OnTimeout` | Sets the action when the timeout elapses.<br />**Default:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionPause` for a persistent sandbox<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` and `daytona.LifecycleActionPause` for a persistent sandbox |
| `IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a whole number of seconds<br />**Rules:** only with OnIdleTimeout |
| `OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Rules:** only with IdleExpiry<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` and `daytona.LifecycleActionPause` for a persistent sandbox |
| `Name` | Sets the display name.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-<br />**Example:** `"my-sandbox"` |
| `NetworkPolicy` | Sets the outbound network policy.<br />**Example:** `&daytona.NetworkPolicySpec{AllowDomains: &[]string{"pypi.org"}}` |
| `BlockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` when AllowDomains is set, otherwise `false`<br />**Format:** a pointer to a bool<br />**Rules:** not `false` with AllowDomains |
| `AllowCIDRs` | Allows egress to IPv4 addresses or CIDR blocks, on any port.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** public IPv4 addresses or CIDR blocks<br />**Rules:** only with BlockAll `true` or AllowDomains<br />**Example:** `[]string{"1.1.1.1/32"}` |
| `AllowDomains` | Allows egress to hostnames or wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** a pointer to a list of hostnames, or wildcard domains, which match their subdomains only<br />**Rules:** not with BlockAll `false`<br />**Example:** `&[]string{"pypi.org", "*.github.com"}` |
| `Persistent` | Keeps the disk across stop and start, and the memory across pause and resume.<br />**Default:** `false`<br />**Format:** a pointer to a bool<br />**Rules:** set at creation and cannot change |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"`<br />**Example:** `[]daytona.PortMapping{{Port: 8080}}` |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `earth`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization<br />**Example:** `"earth"` |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox.<br />**Example:** `&daytona.Resources{CPU: 2, MemoryGiB: 4}` |
| `CPU` | Sets the guaranteed CPU in cores.<br />**Default:** one core per 8 GiB of guaranteed memory, at least `0.5`<br />**Minimum:** `0.125`<br />**Maximum:** the CPU limit |
| `CPUMax` | Sets the CPU limit in cores.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Format:** a multiple of `0.5` |
| `MemoryGiB` | Sets the guaranteed memory in GiB.<br />**Default:** `1`<br />**Minimum:** `0.5`<br />**Maximum:** the memory limit |
| `MemoryMaxGiB` | Sets the memory limit in GiB.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `0.25`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |
| `DiskGiB` | Sets the guaranteed writable disk in GiB.<br />**Default:** `0.5`, or `10` when the CPU or memory guarantee is set<br />**Minimum:** `10`<br />**Maximum:** the disk limit |
| `DiskMaxGiB` | Sets the writable disk limit in GiB.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |
| `Secrets` | Attaches project secrets by name.<br />**Example:** `[]string{"GITHUB_TOKEN"}` |
| `Spot` | Places the sandbox on discounted, reclaimable capacity.<br />**Default:** `false`<br />**Format:** a pointer to a bool |
| `User` | Sets the default OS user inside the sandbox.<br />**Default:** the image's USER, or `root` if the image sets none, sets root, or sets a numeric user ID<br />**Format:** a lowercase letter or underscore, followed by up to 31 lowercase letters, digits, underscores, periods, or hyphens<br />**Example:** `"daytona"` |
| `Volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes<br />**Example:** `[]daytona.VolumeMount{{VolumeID: "my-volume", MountPath: "/data"}}` |
| `VolumeID` | Sets the volume to attach.<br />**Required**<br />**Format:** a volume name or ID<br />**Rules:** unique in the sandbox<br />**Example:** `"my-volume"` |
| `MountPath` | Sets the directory where the volume is mounted.<br />**Required**<br />**Format:** an absolute path with no .. component, other than / and not on or beneath /bin, /boot, /dev, /etc, /lib, /lib32, /lib64, /mnt/scratch, /overlay, /proc, /sbin, /sys, or /usr, with no segment over 255 characters<br />**Rules:** unique in the sandbox, not under another mount path<br />**Example:** `"/data"` |
| `Wait` | Sets how long Create waits for the sandbox to start.<br />**Default:** `time.Minute`<br />**Format:** a whole number of seconds<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit<br />**Example:** `2*time.Minute` |

## Resources

Resources are the processor cores, memory, and disk space that a sandbox reserves to run code.

| **Linux** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **CPU** | 0.5 cores | 0.125 cores | [Limits](./limits.md#sandbox-limits) |
| **Memory** | 1 GiB | 0.5 GiB | [Limits](./limits.md#sandbox-limits) |
| **Disk** | 0.5 GiB<br />10 GiB when CPU or memory is set | 10 GiB | [Limits](./limits.md#sandbox-limits) |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter the **CPU request**
4. Enter the **Memory request**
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

	cpuMax, memoryMax, diskMax := 4.0, 8.0, 40.0
	_, err = client.Create(ctx, "", &daytona.CreateOptions{
		Resources: &daytona.Resources{
			CPU: 2, CPUMax: &cpuMax,
			MemoryGiB: 4, MemoryMaxGiB: &memoryMax,
			DiskGiB: 20, DiskMaxGiB: &diskMax,
		},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox.<br />**Example:** `&daytona.Resources{CPU: 2, MemoryGiB: 4}` |
| `CPU` | Sets the guaranteed CPU in cores.<br />**Default:** one core per 8 GiB of guaranteed memory, at least `0.5`<br />**Minimum:** `0.125`<br />**Maximum:** the CPU limit |
| `CPUMax` | Sets the CPU limit in cores.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Format:** a multiple of `0.5` |
| `MemoryGiB` | Sets the guaranteed memory in GiB.<br />**Default:** `1`<br />**Minimum:** `0.5`<br />**Maximum:** the memory limit |
| `MemoryMaxGiB` | Sets the memory limit in GiB.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `0.25`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |
| `DiskGiB` | Sets the guaranteed writable disk in GiB.<br />**Default:** `0.5`, or `10` when the CPU or memory guarantee is set<br />**Minimum:** `10`<br />**Maximum:** the disk limit |
| `DiskMaxGiB` | Sets the writable disk limit in GiB.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |

## Regions

[Regions](./regions.md) are geographic or logical areas in which sandboxes run. Every sandbox runs in a region. A create request can name one, and Daytona places the sandbox on capacity there.

| **Region** | **ID** | **Multiplier** |
| --- | --- | --- |
| **Earth** | `earth` | 1.0× |
| `└─` **United States** | `us` | 1.15× |
| `   └─` **US East** | `us-east` | 1.75× |
| `      ├─` **Ashburn** | `us-east-ash-1` | 2.0× |
| `      ├─` **Boston** | `us-east-bos-1` | 2.0× |
| `      └─` **N. Virginia** | `us-east-iad-1` | 2.0× |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Region** section
4. Select the region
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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "earth"})
	if err != nil {
		log.Fatal(err)
	}
}
```

## Lifecycle

A sandbox lifecycle is the set of states that a sandbox moves through from creation to deletion. A sandbox changes state when a user acts on it, or on its own when a timeout elapses. The actions it accepts, and what it keeps across them, depend on its type.

| **Lifecycle**              | **Linux** |
| -------------------------- | --------- |
| **Stop and start**         | ✓         |
| **Pause and resume**       | ✓         |
| **Fork**                   | ✓         |
| **Delete**                 | ✓         |
| **Filesystem persistence** | ✓         |
| **Memory persistence**     | ✓         |
| **Spot (Preemption)**      | ✓         |

**Sandbox states:**

| **State**        | **API status**                 | **Description**                                                                 |
| ---------------- | ------------------------------ | ------------------------------------------------------------------------------- |
| **`queued`**     | **`queued`**                   | The create request is recorded and waits for its image before it is published for placement. |
| **`creating`**   | **`pending`**, **`assigned`**  | The sandbox waits for a host, and the host it is placed on prepares its image.  |
| **`starting`**   | **`booting`**                  | The microVM is booting and will be ready to use.                                |
| **`started`**    | **`running`**                  | The sandbox is running and ready to accept requests.                            |
| **`pausing`**    | **`pausing`**                  | The sandbox is saving its memory and processes before it pauses.                |
| **`paused`**     | **`paused`**                   | The memory, processes, and disk of a persistent sandbox are saved, and it accepts no requests. |
| **`stopping`**   | **`stopping`**                 | The microVM is shutting down.                                                   |
| **`stopped`**    | **`stopped`**                  | The microVM of a persistent sandbox is shut down, its disk is kept, and it accepts no requests. |
| **`destroying`** | **`deleting`**                 | The sandbox is being deleted.                                                   |
| **`destroyed`**  | **`deleted`**                  | The sandbox and its storage are removed.                                        |
| **`error`**      | **`failed`**, **`lost`**       | The image build, create, or boot failed, or the host or microVM of the sandbox was lost. |
| **`unknown`**    |                                | The SDK does not recognize the status the API reports.                          |

**State transitions:**

| **Initial state** | **Target state** | **Trigger**                                                                        |
| ----------------- | ---------------- | ---------------------------------------------------------------------------------- |
| **`queued`**      | **`creating`**   | The image is ready and the create request is published for placement.             |
| **`creating`**    | **`starting`**   | The host has prepared the image and boots the microVM.                             |
| **`starting`**    | **`started`**    | The sandbox finishes booting and accepts requests.                                 |
| **`started`**     | **`stopping`**   | A stop or a restart is requested, or a timeout with the stop action elapses.       |
| **`stopping`**    | **`stopped`**    | The microVM has shut down and the disk is kept.                                    |
| **`started`**     | **`pausing`**    | A pause is requested, or a timeout with the pause action elapses.                  |
| **`pausing`**     | **`paused`**     | The memory and processes are saved.                                                |
| **`stopped`**, **`paused`** | **`creating`** | A start or a resume is requested.                                        |
| **`creating`**, **`starting`**, **`started`** | **`destroying`** | A delete is requested, a timeout elapses, or the platform reclaims a spot sandbox. |
| **`queued`**, **`creating`**, **`stopped`**, **`paused`**, **`error`** | **`destroyed`** | A delete is requested for a sandbox with no running microVM, so it skips **`destroying`**. |
| **`started`**     | **`destroyed`**  | The microVM shuts down on its own.                                                 |
| **`destroying`**  | **`destroyed`**  | The sandbox is removed and its resources are released.                             |
| **`queued`**, **`creating`**, **`starting`** | **`error`** | The image build, create, or boot fails.                               |
| **`creating`**, **`starting`**, **`started`**, **`destroying`** | **`error`** | The host of the sandbox is lost.                       |

### Wait for state

Wait for a sandbox to reach a state before a step that needs that state. A wait is a call that blocks until a resource reaches a target state or a time limit passes, without polling.

A wait on a Linux sandbox returns as soon as the sandbox reaches one of the target states. It stops early in a state from which the target is unreachable, such as the error or destroyed state.

Wait for the started state after a create that returns at once. The SDKs use the states in the [sandbox states](#lifecycle) table, so their started state matches the running status the CLI and API report.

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

### Stop / start

Stop a sandbox to shut down its operating system and free its processor and memory, and start it to boot again from the same disk. A stop is a clean shutdown that keeps the disk, unlike a delete.

A stop of a persistent Linux sandbox ends every process and keeps its disk, and a start boots it again from that disk. A restart does both in one request. A stopped sandbox accepts no requests, and a request to it does not start it.

Stop a persistent sandbox between sessions to free its processor and memory, and start it when the work continues. Wait for the stopped state before a start, and for the started state before the next request.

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

	// Stop a sandbox by ID, without fetching it first
	if err = client.Stop(ctx, "SANDBOX_ID", nil); err != nil {
		log.Fatal(err)
	}

	// Start a stopped sandbox by ID
	if err = client.Start(ctx, "SANDBOX_ID", &daytona.LifecycleWaitOptions{Timeout: 120 * time.Second}); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Timeout` | Sets how long the call waits for the sandbox to reach the new state.<br />**Default:** `60*time.Second`<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit<br />**Example:** `120*time.Second` |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be [persistent](#persistence).
> - **Effects:** A start restarts the countdown of the lifetime timeout.

### Pause / resume

Pause a sandbox to freeze its processes and save its memory, and resume it to continue where it stopped. A pause keeps running work without the cost of a new boot.

A pause of a persistent Linux sandbox saves its memory, processes, and disk, and a resume continues them with the same boot. A paused sandbox accepts no requests, and a request to it does not resume it.

Pause a persistent sandbox to keep its processes between sessions without holding its processor and memory. A sandbox with volumes attached cannot pause, so stop it instead.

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

> **Notes:**
>
> - **Prerequisites:** The sandbox must be [persistent](#persistence). The sandbox must be running to pause and paused to resume.
> - **Compatibility:** A sandbox with volumes attached cannot pause.

### Fork

Fork a sandbox to copy its disk into a new, independent sandbox. A fork branches the state of a machine so that two copies continue separately.

A fork of a persistent Linux sandbox copies its disk and, by default, its memory. A fork of a running sandbox starts on its own, continuing the processes of the source, or booting fresh without memory. A fork of a paused or stopped sandbox stays paused with memory, or stopped without, until you resume or start it.

Fork a sandbox to try several changes from one state without touching the source. Fork without memory to leave the source running, because a memory fork pauses it briefly.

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
| `Memory` | Copies the memory and running processes of the source into the fork.<br />**Default:** `true`<br />**Format:** a pointer to a bool |
| `Name` | Sets the display name of the fork.<br />**Default:** the source name followed by -fork<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix such as sbx_ or img_<br />**Example:** `"agent-workspace-2"` |
| `Wait` | Sets how long the call waits for the fork to settle.<br />**Default:** `60*time.Second`<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit<br />**Example:** `120*time.Second` |

> **Notes:**
>
> - **Prerequisites:** The source sandbox must be [persistent](#persistence). The source sandbox must be running, paused, or stopped.
> - **Compatibility:** A sandbox with volumes attached cannot be forked. A fork of a stopped sandbox copies only the disk.
> - **Effects:** The fork is created in the region of the source. It gets the lifecycle and network policies of the source, with its timeouts counted from the fork. It gets the secrets of the source when the caller has the `read:secrets` permission.
> - **Results:** The call returns the fork once it settles. A fork of a paused or stopped sandbox does not start on its own, so [resume](#pause--resume) a paused fork or [start](#stop--start) a stopped one.

### Timeouts

Timeouts are timers that end a sandbox automatically after a set interval. They keep a sandbox that fails to start, outlives its work, or goes unused from holding resources.

A Linux sandbox has three timeouts: the create timeout deletes a sandbox that does not start in time, and the lifetime and idle timeouts act on a running one. When one of these elapses, an ephemeral sandbox is deleted, and a [persistent](#persistence) one is stopped, paused, or deleted, as its action sets.

Set a create timeout to delete a sandbox that does not start in time, and a lifetime timeout to cap how long it runs. Set an idle timeout with its action to act on a sandbox once unused, and [reset the idle timer](#reset-the-idle-timer) during background work. Change the timeouts later with an [update](#update).

| **Timeout**  | **Default**                                                                                     | **Action**                                                                                  |
| ------------ | ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| **Create**   | 3600 seconds                                                                                    | Delete                                                                                      |
| **Lifetime** | The project's [lifecycle default](./projects.md#lifecycle-defaults), otherwise 300 seconds, lowered to the organization's maximum | Delete on an ephemeral sandbox, and stop, pause, or delete on a persistent one, with pause by default |
| **Idle**     | None, unless the project sets one                                                               | Delete on an ephemeral sandbox, and stop, pause, or delete on a persistent one, with no default |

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
| `OnTimeout` | Sets the action when the timeout elapses.<br />**Default:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionPause` for a persistent sandbox<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` and `daytona.LifecycleActionPause` for a persistent sandbox |
| `IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a whole number of seconds<br />**Rules:** only with OnIdleTimeout |
| `OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Rules:** only with IdleExpiry<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` and `daytona.LifecycleActionPause` for a persistent sandbox |

##### Reset the idle timer

Reset the idle timer to count a sandbox as active without sending it a request. An idle timer measures the time since the last activity and fires its action when that time reaches the idle timeout.

A reset of the idle timer of a Linux sandbox counts as activity, so the idle timeout counts again from the reset. The lifetime timeout keeps its deadline. A reset works in every state except deleting and deleted, and a sandbox without an idle timeout returns no idle deadline.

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

### Update

Update a sandbox to change its timeouts after it is created. An update is a partial change to an existing resource: it sets the fields it names and keeps the rest.

An update of a Linux sandbox changes its lifetime and idle timeouts in place, without recreating the sandbox. A new lifetime timeout counts from the update, not from the start of the sandbox.

Update a sandbox to move its lifetime timeout, or to set or clear its idle timeout. An ephemeral sandbox takes only the delete action, a [persistent](#persistence) one also stop and pause, and updating a deleting or deleted sandbox fails.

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
| `OnIdleTimeout` | Sets the idle action.<br />**Rules:** not with IdleExpiry `daytona.NoTimeout`<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` and `daytona.LifecycleActionPause` for a persistent sandbox |
| `OnTimeout` | Sets the timeout action.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` and `daytona.LifecycleActionPause` for a persistent sandbox |
| `Timeout` | Sets the time until the timeout, counted from now.<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a whole number of seconds<br />**Example:** `time.Hour` |

### Delete

Delete a sandbox to remove it and release its resources. Deletion removes a resource permanently, together with the data stored only in it.

Deletion of a Linux sandbox works in any state and discards its filesystem and memory once the teardown finishes. Images and snapshots captured from the sandbox remain.

Delete a sandbox when its work is done. To keep files from it, take a [filesystem snapshot](#filesystem-snapshot) or write the files to a [volume](./volumes.md) or other storage outside the sandbox before you delete it. The sandbox moves from deleting to deleted when the teardown finishes. The API returns once teardown starts, and the SDKs and the CLI wait until the sandbox is deleted.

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

## Persistence

[Persistence](./persistence.md) is how long the state of a sandbox lasts: the files on its disk, and the processes and data in its memory. State that persists outlives the events that would otherwise discard it.

A Linux sandbox is ephemeral unless it is created as persistent. A persistent sandbox keeps its disk across [stop and start](#stop--start) and its memory across [pause and resume](#pause--resume), and its lifetime timeout pauses it by default instead of deleting it. An ephemeral sandbox keeps its state only until it is deleted.

Create a sandbox as persistent when its work spans sessions, such as an agent workspace that continues later. The setting cannot change after the create, so choose it when you create the sandbox.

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

	persistent := true
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Name: "agent-workspace", Persistent: &persistent})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Name` | Sets the display name.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix such as sbx_ or img_<br />**Example:** `"agent-workspace"` |
| `Persistent` | Keeps the disk across stop and start, and the memory across pause and resume.<br />**Default:** `false`<br />**Format:** a pointer to a bool<br />**Rules:** set at creation and cannot change |

> **Notes:**
>
> - **Limits:** The [sandbox limits](./projects.md#sandbox-limits) of the project cap how many persistent sandboxes it holds, stopped and paused ones included.

### Filesystem persistence

Filesystem persistence keeps the contents of a sandbox's disk, such as installed packages and build artifacts. A sandbox that starts from a preserved filesystem has its environment intact, with nothing to reinstall or rebuild.

### Memory persistence

Memory persistence keeps the runtime state of a sandbox: its running processes and everything loaded in memory. A sandbox that starts from preserved memory continues from the point it was saved, with its processes still running, instead of a clean boot.

## Snapshots

[Snapshots](./snapshots.md) are saved copies of a sandbox at one point in time. A new sandbox starts from a snapshot instead of a clean install, so the setup that many sandboxes share runs only once.

### Filesystem snapshot

A [filesystem snapshot](./images.md#capture-images) is a copy of the disk of a sandbox at one point in time, without its processes or memory. A sandbox started from it boots with the captured files.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Create Image**
4. Enter the **Image name**
5. Click **Create image**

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

	_, err = sandbox.Exec(ctx, "pip install requests", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Capture the filesystem; the sandbox keeps running
	image, err := sandbox.CaptureImage(ctx, &daytona.CaptureImageOptions{Name: "my-env"})
	if err != nil {
		log.Fatal(err)
	}

	// Wait until the capture is ready, then boot new sandboxes from it
	image, err = client.Images().Get(ctx, image.ID, &daytona.GetArtifactOptions{Wait: true, Timeout: daytona.WaitForever})
	if err != nil {
		log.Fatal(err)
	}
	if image.Status != daytona.ImageStatusReady {
		log.Fatal("image capture failed: " + image.Error)
	}
	_, err = client.Create(ctx, "my-env", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `IdleExpiry` | Sets how long an anonymous image can go without a sandbox create before deletion.<br />**Default:** the server default<br />**Minimum:** `time.Second`<br />**Maximum:** the server maximum<br />**Format:** a whole number of seconds<br />**Rules:** not with Name<br />**Value:** `daytona.WaitForever` for the maximum |
| `image` | Sets the image that Create boots the new sandbox from, by name or img_ ID.<br />**Example:** `"my-env"` |
| `Name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the names cache or search<br />**Rules:** not with IdleExpiry<br />**Example:** `"my-env"` |
| `Timeout` | Sets how long Get waits for the image to be ready.<br />**Default:** one held request<br />**Rules:** only with Wait<br />**Value:** `daytona.WaitForever` for no limit<br />**Example:** `10*time.Minute` |
| `Wait` | Holds the request until the image is ready.<br />**Default:** `false` |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be a running Linux sandbox.
> - **Effects:** The sandbox keeps running while it is captured.
> - **Lifetime:** A named image stays until it is deleted. An anonymous image is deleted once no sandbox is created from it for its idle window, 7 days by default.

### Memory snapshot

A [memory snapshot](./snapshots.md) is a copy of the memory and disk of a sandbox at one point in time, with its running processes. A sandbox restored from it continues from that point instead of booting.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Snapshot**
4. Enter the **Snapshot name**
5. Click **Create snapshot**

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

	// Capture the memory and disk of the running sandbox
	snapshot, err := sandbox.CreateSnapshot(ctx, "my-snapshot")
	if err != nil {
		log.Fatal(err)
	}

	// Wait until the capture is ready
	snapshot, err = client.Snapshots().Get(ctx, snapshot.ID, &daytona.GetArtifactOptions{Wait: true, Timeout: daytona.WaitForever})
	if err != nil {
		log.Fatal(err)
	}
	if snapshot.Status != daytona.SnapshotStatusReady {
		log.Fatal("snapshot capture failed: " + snapshot.Error)
	}

	// Resume the captured processes and memory in a new sandbox
	_, err = client.CreateFromSnapshot(ctx, "my-snapshot", &daytona.CreateFromSnapshotOptions{
		Labels: map[string]string{"team": "research"},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the snapshot name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the name search<br />**Example:** `"my-snapshot"` |
| `snapshot` | Sets the snapshot that CreateFromSnapshot restores from.<br />**Required**<br />**Format:** a snapshot name or ID<br />**Example:** `"my-snapshot"` |
| `Labels` | Attaches key-value metadata to the restored sandbox.<br />**Example:** `map[string]string{"team": "research"}` |
| `Timeout` | Sets how long Get waits for the snapshot to be ready.<br />**Default:** one held request<br />**Rules:** only with Wait<br />**Value:** `daytona.WaitForever` for no limit<br />**Example:** `10*time.Minute` |
| `Wait` | Holds the request until the snapshot is ready.<br />**Default:** `false` |

> **Notes:**
>
> - **Prerequisites:** The source sandbox must be running. The source sandbox must be persistent, restored from a memory snapshot, or created from an image that was not captured from a sandbox.
> - **Compatibility:** A sandbox that is not persistent and was created from a filesystem snapshot, or a sandbox with volumes attached, cannot be captured. A snapshot restores only on a host with the same CPU model and hypervisor version as the source. It restores in another region only where cross-region restore is enabled and the source sandbox was not persistent.
> - **Behaviour:** A restore runs on the host that captured the snapshot when possible, otherwise on a matching host of the region. The restored sandbox has the CPU, memory, and disk of the source.

## Images

[Images](./images.md) are packaged filesystems, together with the configuration a program needs to start: environment variables, a working directory, and a command. An image is built once and read many times, so every sandbox started from it begins in the same state. An image defines the operating system, tools, and files that a sandbox starts with.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select the image under **Source**
4. Click **Create Sandbox**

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

	sandbox, err := client.Create(ctx, "daytona-base", nil)
	if err != nil {
		log.Fatal(err)
	}
	if image := sandbox.Info().Image; image != nil {
		fmt.Println(image.ID, image.Name)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID<br />**Example:** `"daytona-base"` |

## CPU architectures

CPU architectures are the instruction sets that processors run, and a program compiled for one architecture does not run on another.

The CPU architecture of a Linux sandbox decides which compiled programs can run inside it, and a program built for the other architecture does not run. It is set when the sandbox is created, and a sandbox created without one takes the architecture of its region.

Set the CPU architecture to match the programs the sandbox runs. Without one, a sandbox gets its region's default, or amd64 if it sets none.

| **CPU architecture** | **ID**  |
| -------------------- | ------- |
| **amd64 (x86-64)**   | `amd64` |
| **arm64 (AArch64)**  | `arm64` |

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUArch: daytona.CPUArchARM64})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUArch` | Sets the CPU architecture.<br />**Default:** the region's default architecture, or `amd64` if the region sets none<br />**Value:** `daytona.CPUArchAMD64` or `daytona.CPUArchARM64`<br />**Example:** `daytona.CPUArchARM64` |

## CPU types

CPU types are the processor models that hosts are built with. Models of the same architecture run the same programs but differ in speed and in the instructions they support.

A CPU type is a processor model that a Linux sandbox can request when it is created. Each type belongs to one architecture, so requesting a CPU type also sets the sandbox's architecture. The compute price follows the type the create requests, not the type the sandbox runs on, and a sandbox created without one pays the lowest [price tier](../platform/billing.md#sandbox-billing).

Request a CPU type when a workload must run on the same processor model every time, such as a benchmark, and [list the CPU types](#list-cpu-types) of the region to check that the type is exact there. A request can run on a higher-tier type of the same architecture when no host of the requested type takes it, and never on a lower one. A type that no host in the region serves, exactly or as a fallback, is accepted, and the sandbox waits until its create timeout deletes it.

| **CPU type**           | **ID**       | **CPU architecture** |
| ---------------------- | ------------ | -------------------- |
| **AMD Zen 3**          | `zen3`       | amd64                |
| **AMD Zen 4**          | `zen4`       | amd64                |
| **AMD Zen 5**          | `zen5`       | amd64                |
| **AMD Zen 5c**         | `zen5c`      | amd64                |
| **AWS Graviton3**      | `graviton3`  | arm64                |
| **AWS Graviton4**      | `graviton4`  | arm64                |
| **Graviton**           | `graviton`   | arm64                |
| **Intel Arrow Lake 1** | `arrowlake1` | amd64                |
| **Intel Arrow Lake 2** | `arrowlake2` | amd64                |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Advanced** section
4. Click the **CPU type** field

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUType: "zen5"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUType` | Sets the CPU type, which also sets the CPU architecture.<br />**Default:** any CPU type of the CPU architecture<br />**Format:** the ID of a [CPU type](#cpu-types)<br />**Example:** `"zen5"` |

> **Notes:**
>
> - **Compatibility:** A CPUArch that does not match the architecture of the CPU type is rejected.

##### List CPU types

List CPU types to see which processor models a region can run a sandbox on. A CPU catalog names each processor model with its architecture and the locations whose hosts have it.

The catalog holds every registered CPU type, including types that no host serves yet. Each entry marks whether the type is available, names the regions whose hosts have it as exact, and names the regions where only a higher-tier type of the same architecture serves it as fallback.

List the CPU types of a region before you request one in a create. Filter the list by region, because the full list also holds types that no host in that region serves.

**CLI:**

```bash
# List CPU types
daytona cpu-type list

# Check CPU type availability in a region
daytona cpu-type list --region us-east-ash-1
```

| **Flag** | **Description** |
| --- | --- |
| `--region` | Checks availability in one region.<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, or `us-east-iad-1`<br />**Example:** `us-east-ash-1` |

> **Notes:**
>
> - **Results:** The output is a table in a terminal and JSON elsewhere, unless the output format is set.

**API:**

```bash
# List CPU types
curl 'https://api.daytona.com/cpu-catalog' \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Check CPU type availability in a region
curl 'https://api.daytona.com/cpu-catalog?region_ids=us-east-ash-1' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `region_ids` | Sets the regions to check availability in.<br />**Default:** every region that the answering workload cell hosts<br />**Maximum:** 64 region IDs<br />**Format:** a comma-separated list of region IDs<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, or `us-east-iad-1`<br />**Example:** `us-east-ash-1` |

## Spot

[Spot sandboxes](./preemption.md#spot-sandboxes) are sandboxes on spot capacity, which is sold at a lower price and can be reclaimed from a running sandbox. They are the preemptible tier of compute.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Lifecycle** section
4. Select **Spot**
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

	spot := true
	_, err = client.Create(ctx, "", &daytona.CreateOptions{Spot: &spot})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Spot` | Places the sandbox on discounted, reclaimable capacity.<br />**Default:** `false`<br />**Format:** a pointer to a bool |

## Volumes

[Volumes](./volumes.md) are storage that exists independently of any one sandbox that uses it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Environment** section
4. Click **Attach volume**
5. Select the volume
6. Enter the **Mount path**
7. Click **Create Sandbox**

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

	_, err = client.Volumes().Create(ctx, "my-volume", nil)
	if err != nil {
		log.Fatal(err)
	}

	_, err = client.Create(ctx, "", &daytona.CreateOptions{
		Volumes: []daytona.VolumeMount{{VolumeID: "my-volume", MountPath: "/data"}},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the volume name.<br />**Required**<br />**Example:** `"my-volume"` |
| `Volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes<br />**Example:** `[]daytona.VolumeMount{{VolumeID: "my-volume", MountPath: "/data"}}` |
| `VolumeID` | Sets the volume to attach.<br />**Required**<br />**Format:** a volume name or ID<br />**Rules:** unique in the sandbox<br />**Example:** `"my-volume"` |
| `MountPath` | Sets the directory where the volume is mounted.<br />**Required**<br />**Format:** an absolute path with no .. component, other than / and not on or beneath /bin, /boot, /dev, /etc, /lib, /lib32, /lib64, /mnt/scratch, /overlay, /proc, /sbin, /sys, or /usr, with no segment over 255 characters<br />**Rules:** unique in the sandbox, not under another mount path<br />**Example:** `"/data"` |

## Network

[Network limits](./network-limits.md) are rules that decide which network destinations a sandbox can reach. They are enforced outside the sandbox, so untrusted code inside it cannot lift them.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Network** section
4. Select **Block all other egress**
5. Enter the **Allowed domains**
6. Click **Create Sandbox**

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

	blockAll := true
	_, err = client.Create(ctx, "", &daytona.CreateOptions{
		NetworkPolicy: &daytona.NetworkPolicySpec{
			BlockAll:     &blockAll,
			AllowDomains: &[]string{"pypi.org", "*.github.com"},
		},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `NetworkPolicy` | Sets the outbound network policy.<br />**Example:** `&daytona.NetworkPolicySpec{AllowDomains: &[]string{"pypi.org"}}` |
| `BlockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` when AllowDomains is set, otherwise `false`<br />**Format:** a pointer to a bool<br />**Rules:** not `false` with AllowDomains |
| `AllowCIDRs` | Allows egress to IPv4 addresses or CIDR blocks, on any port.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** public IPv4 addresses or CIDR blocks<br />**Rules:** only with BlockAll `true` or AllowDomains<br />**Example:** `[]string{"1.1.1.1/32"}` |
| `AllowDomains` | Allows egress to hostnames or wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** a pointer to a list of hostnames, or wildcard domains, which match their subdomains only<br />**Rules:** not with BlockAll `false`<br />**Example:** `&[]string{"pypi.org", "*.github.com"}` |

## Ports

Ports are numbered endpoints on a network address that let a program accept connections, one port per service, such as 22 for SSH or 443 for HTTPS. Each port carries a transport protocol: TCP for ordered streams of data, or UDP for individual messages.

Port forwarding on a Linux sandbox forwards inbound connections to ports inside the sandbox. The ports to forward are set when the sandbox is created, and each forwarded port lets a service in the sandbox accept connections from outside it.

Forward a port for each service in the sandbox that must accept inbound connections. A sandbox forwards up to 32 ports, each a number from 1 to 65535 with the TCP or UDP protocol. A port mapping with no protocol set uses TCP by default.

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{
		Ports: []daytona.PortMapping{{Port: 8080}, {Port: 5353, Protocol: "udp"}},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"`<br />**Example:** `[]daytona.PortMapping{{Port: 8080}}` |

## Secrets

[Secrets](./secrets.md) store sensitive values such as API keys, tokens, and passwords for use across your sandboxes. They let sandbox code authenticate to external services without hardcoding credentials into your source, snapshots, or sandbox environment variables.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Environment** section
4. Select the secret under **Secrets**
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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{Secrets: []string{"GITHUB_TOKEN"}})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Secrets` | Attaches project secrets by name.<br />**Example:** `[]string{"GITHUB_TOKEN"}` |

> **Notes:**
>
> - **Prerequisites:** The secrets must exist in the project.

## Names

Names are human-readable identifiers that people and programs use to refer to a resource instead of its generated ID. A name describes what a resource is for, such as the user, task, or run it belongs to, and stays readable in lists, logs, and dashboards.

The name of a Linux sandbox is a display name set when it is created, next to the generated ID of the sandbox. It tells the people who read lists and logs what the sandbox is for, and a sandbox created without a name is given a generated one.

Set a name to find the sandbox by its purpose in lists, logs, and the dashboard. A generated name is sandbox- plus 8 hex digits. A name has 1 to 128 letters, digits, periods, underscores, and hyphens, and does not start with a period or a reserved prefix such as sbx_ or vol_.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter the **Name**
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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{Name: "my-sandbox"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Name` | Sets the display name.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-<br />**Example:** `"my-sandbox"` |

## Labels

Labels are key-value pairs that describe a resource, such as the team, environment, or run it belongs to. Tools filter, group, and search resources by their labels without reading them.

Labels on a Linux sandbox are key-value metadata attached when the sandbox is created, such as the team or run that it belongs to. Tools filter and group sandboxes by them.

Set labels to filter and group the sandboxes of one team, environment, or run. A sandbox holds up to 100 labels, each with a non-empty key and a value of at most 512 bytes.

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{
		Labels: map[string]string{"team": "research", "run": "42"},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each<br />**Example:** `map[string]string{"team": "research"}` |

## Idempotency

Idempotency keys are unique values that a client sends with a request so that a retry of the request takes effect only once. When a response is lost, the client resends the request with the same key and gets the result of the first attempt instead of a duplicate.

An idempotency key on the create of a Linux sandbox makes a retried create return the same sandbox instead of a second one. The client sends the key with the create, and every retry that carries the same key gets the sandbox of the first attempt.

Set an idempotency key on any create a client may retry, up to 256 printable ASCII characters. Without a key, the SDKs and CLI derive one from the sandbox name if set, or a new key per call.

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{IdempotencyKey: "run-42-create"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `IdempotencyKey` | Makes a retried create return the same sandbox.<br />**Default:** a key derived from Name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space<br />**Example:** `"run-42-create"` |

## Logs

Logs are the text output that a program or operating system writes as it runs. They show what happened inside a sandbox after the fact.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Logs** tab
4. Open the **Serial console** tab

**CLI:**

```bash
# Serial console log of the microVM
daytona sandbox logs {sandboxId}
```

| **Flag** | **Description** |
| --- | --- |
| `--entrypoint` | Reads the entrypoint log instead of the serial console log. |
| `--follow` | Polls for new log output until interrupted. |

> **Notes:**
>
> - **Results:** The log is the serial console output of the microVM, so it shows how the sandbox booted or why it failed to. The output of the [entrypoint process](./process-execution.md#entrypoint-process) and of an [image build](./images.md#build-logs) are read on their own pages.
> - **Behaviour:** While the sandbox runs, the log is read live from its host. In any other state, the persisted log is returned.

**API:**

```bash
# Serial console log of the microVM
curl 'https://api.daytona.com/sandboxes/{sandboxId}/console-logs' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

> **Notes:**
>
> - **Results:** The log is the serial console output of the microVM, so it shows how the sandbox booted or why it failed to. The output of the [entrypoint process](./process-execution.md#entrypoint-process) and of an [image build](./images.md#build-logs) are read on their own pages.
> - **Behaviour:** While the sandbox runs, the log is read live from its host. In any other state, the persisted log is returned.

## Permissions

Linux sandboxes use the sandbox permissions of their project, and snapshots use the image and snapshot permissions. You can grant each to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

Updating a timeout whose current or new action is delete, and resetting the idle timer of a sandbox whose idle action is delete, also require the permission to delete sandboxes. Attaching secrets at create requires the permission to read secrets. The [audit logs](./audit-logs.md) record sandbox creates, lifecycle changes, deletes, and snapshots.

| **Permission**         | **Grants**                                                                        |
| ---------------------- | --------------------------------------------------------------------------------- |
| **`read:sandboxes`**   | Get sandboxes and wait for their state                                            |
| **`write:sandboxes`**  | Create and update sandboxes, and reset their idle timers                          |
| **`delete:sandboxes`** | Delete sandboxes, and update timeouts or reset idle timers whose action is delete |
| **`write:images`**     | Capture filesystem snapshots as images, together with `write:sandboxes`           |
| **`write:snapshots`**  | Create memory snapshots, together with `write:sandboxes`                          |
