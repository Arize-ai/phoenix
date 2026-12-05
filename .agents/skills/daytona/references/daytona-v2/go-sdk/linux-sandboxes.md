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
- [Create a Linux sandbox](#create-a-linux-sandbox)
- [Hardware](#hardware)
- [Resources](#resources)
- [Ports](#ports)
- [Names](#names)
- [Labels](#labels)
- [Idempotency](#idempotency)
- [Permissions](#permissions)

## Use cases

Sandboxes are used wherever code must run in a real environment, but you cannot trust the code or you cannot afford for it to affect anything else.

- **Code execution for AI agents.** An agent writes code, runs it in a sandbox, reads the output, and decides what to do next. The sandbox gives the agent a real shell and filesystem while keeping its actions away from your infrastructure. Once the agent is done, a delete discards the sandbox's filesystem and memory.

- **Coding agents.** An agent clones a repository, installs dependencies, edits files, runs the test suite, and opens a pull request, all inside one sandbox. The sandbox keeps its filesystem on its host until it is deleted. A filesystem snapshot saves that filesystem as an image, and new sandboxes boot from it with the captured files.

- **Reinforcement learning (RL).** Training runs create very large numbers of identical environments, run one episode in each, score the result, and discard the environment. Fast creation from a shared snapshot keeps the cost of each environment low. A restored sandbox resumes the captured processes and memory instead of booting.

- **Untrusted user code.** Online coding platforms, grading systems, and plugin hosts run code submitted by users without exposing other users or the service. Each sandbox is a microVM with its own Linux kernel. The hardware enforces the boundary between sandboxes.

- **Development environments.** A developer gets a preconfigured machine from an image, connects over SSH or from an editor, and previews web applications through a URL. Requests through SSH, VNC, and preview URLs count as activity for the idle timeout. A reset of the idle timer keeps the sandbox alive during work that Daytona does not count as activity.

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
| `Env` | Sets environment variables inside the sandbox.<br />**Format:** names of 1 to 256 letters, digits, and underscores that do not start with a digit, RLP_, or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START, and values of at most 64 KiB<br />**Example:** `map[string]string{"LOG_LEVEL": "debug"}` |
| `IdempotencyKey` | Makes a retried create return the same sandbox.<br />**Default:** a key derived from Name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space<br />**Example:** `"run-42-create"` |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID<br />**Example:** `"daytona-base"` |
| `Labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each<br />**Example:** `map[string]string{"team": "research"}` |
| `LifecyclePolicy` | Sets the timeouts of the sandbox.<br />**Example:** `&daytona.LifecyclePolicyOptions{Timeout: time.Hour, OnTimeout: daytona.LifecycleActionDelete}` |
| `Timeout` | Sets the wall-clock lifetime of the sandbox.<br />**Default:** the project's lifecycle default, otherwise `5*time.Minute`, lowered to the organization's maximum<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a whole number of seconds |
| `OnTimeout` | Sets the action when the timeout elapses.<br />**Default:** the project's lifecycle default when Timeout is not set, otherwise `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionPause` for a persistent sandbox<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` and `daytona.LifecycleActionPause` for a persistent sandbox |
| `IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a whole number of seconds<br />**Rules:** only with OnIdleTimeout<br />**Value:** `daytona.NoTimeout` for no idle timeout |
| `OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Rules:** only with IdleExpiry<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` and `daytona.LifecycleActionPause` for a persistent sandbox |
| `WakeOnRequest` | Starts or resumes the sandbox when an authenticated toolbox, SSH, or private-preview request arrives.<br />**Default:** the project's lifecycle default for a persistent sandbox, otherwise `false`<br />**Format:** a pointer to a bool<br />**Rules:** `true` only for a persistent sandbox |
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
| `CPUMax` | Sets the CPU limit in cores.<br />**Default:** `16`, or the CPU guarantee rounded up to a multiple of `0.5` when that is larger<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Format:** a multiple of `0.5` |
| `MemoryGiB` | Sets the guaranteed memory in GiB.<br />**Default:** `1`<br />**Minimum:** `0.5`<br />**Maximum:** the memory limit |
| `MemoryMaxGiB` | Sets the memory limit in GiB.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `0.25`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |
| `DiskGiB` | Sets the guaranteed writable disk in GiB.<br />**Default:** `0.5`, or `10` when the CPU or memory guarantee is set<br />**Minimum:** `10`<br />**Maximum:** the disk limit |
| `DiskMaxGiB` | Sets the writable disk limit in GiB.<br />**Default:** `256`, or the disk guarantee when that is larger<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |
| `Secrets` | Attaches project secrets by name.<br />**Example:** `[]string{"GITHUB_TOKEN"}` |
| `Spot` | Places the sandbox on discounted, reclaimable capacity.<br />**Default:** `false`<br />**Format:** a pointer to a bool |
| `User` | Sets the default OS user inside the sandbox.<br />**Default:** the image's USER, or `root` if the image sets none, sets root, or sets a numeric user ID<br />**Format:** a lowercase letter or underscore, followed by up to 31 lowercase letters, digits, underscores, periods, or hyphens<br />**Example:** `"daytona"` |
| `Volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes<br />**Example:** `[]daytona.VolumeMount{{VolumeID: "my-volume", MountPath: "/data"}}` |
| `VolumeID` | Sets the volume to attach.<br />**Required**<br />**Format:** a volume name or ID<br />**Rules:** unique in the sandbox<br />**Example:** `"my-volume"` |
| `MountPath` | Sets the directory where the volume is mounted.<br />**Required**<br />**Format:** an absolute path with no .. component, other than / and not on or beneath /bin, /boot, /dev, /etc, /lib, /lib32, /lib64, /mnt/scratch, /overlay, /proc, /sbin, /sys, or /usr, with no segment over 255 characters<br />**Rules:** unique in the sandbox, not under another mount path<br />**Example:** `"/data"` |
| `Wait` | Sets how long Create waits for the sandbox to start.<br />**Default:** `time.Minute`<br />**Format:** a whole number of seconds<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit<br />**Example:** `2*time.Minute` |

## Hardware

Hardware is the physical servers, processors, and accelerators that run sandboxes. Each sandbox gets a share of one host, and the processor of that host decides which compiled programs run natively in the sandbox.

### CPU architectures

CPU architectures are the instruction sets that processors run, and a program compiled for one architecture does not run natively in a sandbox of another, only through slower emulation. A sandbox has the architecture of the processor of its host.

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

### CPU types

CPU types are the processor models that the hosts of sandboxes are built with. Models of the same architecture run the same base instructions but differ in speed and in optional instructions, which some programs need.

A CPU type is a processor model that a Linux sandbox can request when it is created. Each type belongs to one architecture, so requesting a CPU type also sets the sandbox's architecture. The compute price follows the type the create requests, not the type the sandbox runs on, and a sandbox created without one pays the lowest [price tier](../platform/billing.md#sandbox-billing).

Request a CPU type when a workload must run on the same processor model every time, such as a benchmark, and [list the CPU types](#list-cpu-types) of the region to check that the type is exact there. A request can run on a higher-tier type of the same architecture when no host of the requested type takes it, and never on a lower one. A type that no host in the region serves, exactly or as a fallback, is accepted, and the sandbox waits until its create timeout deletes it.

| **CPU type**              | **ID**           | **CPU architecture** |
| ------------------------- | ---------------- | -------------------- |
| **AMD Zen 3**             | `zen3`           | amd64                |
| **AMD Zen 4**             | `zen4`           | amd64                |
| **AMD Zen 5**             | `zen5`           | amd64                |
| **AMD Zen 5c**            | `zen5c`          | amd64                |
| **AWS Graviton3**         | `graviton3`      | arm64                |
| **AWS Graviton4**         | `graviton4`      | arm64                |
| **Graviton**              | `graviton`       | arm64                |
| **Intel Emerald Rapids**  | `emeraldrapids`  | amd64                |
| **Intel Granite Rapids**  | `graniterapids`  | amd64                |
| **Intel Ice Lake**        | `icelake`        | amd64                |
| **Intel Sapphire Rapids** | `sapphirerapids` | amd64                |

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

## Resources

Resources are the processor cores, memory, and disk space that a sandbox reserves to run code. A host sets these resources aside for each sandbox, so that the sandboxes on one host do not take them from each other.

### CPU cores

A CPU core is one processing unit of a processor, which runs its own stream of instructions. With simultaneous multithreading, a core runs two threads at once, and a virtual machine sees each thread as a virtual CPU, or vCPU. Cloud platforms size and bill virtual machines in cores or in vCPUs.

A Linux sandbox reserves its CPU guarantee in cores and can burst up to its CPU limit. Its guest boots with 2 vCPUs for each core of the limit, so the CPU count it reports is the limit, not the guarantee.

Set the guarantee for the average load and the limit for the peaks, from the dashboard or programmatically. Give tools that start one worker for each CPU, such as parallel test runners, an explicit worker count.

| **Linux** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **CPU guarantee** | 1 core per 8 GiB of guaranteed memory, at least 0.5 cores | 0.125 cores | The CPU limit |
| **CPU limit** | 16 cores, or the CPU guarantee rounded up to a multiple of 0.5 cores when that is larger | 0.5 cores | [Limits](./limits.md#sandbox-limits) |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter the **CPU request**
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

	cpuMax := 4.0
	_, err = client.Create(ctx, "", &daytona.CreateOptions{
		Resources: &daytona.Resources{CPU: 2, CPUMax: &cpuMax},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox.<br />**Example:** `&daytona.Resources{CPU: 2}` |
| `CPU` | Sets the guaranteed CPU in cores.<br />**Default:** one core per 8 GiB of guaranteed memory, at least `0.5`<br />**Minimum:** `0.125`<br />**Maximum:** the CPU limit |
| `CPUMax` | Sets the CPU limit in cores.<br />**Default:** `16`, or the CPU guarantee rounded up to a multiple of `0.5` when that is larger<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Format:** a multiple of `0.5` |

### Memory

Memory is the working storage that a processor reads and writes while programs run, and its contents are lost when the machine stops. A virtual machine gets a share of the memory of its host, which its guest sees as its own physical memory. Cloud platforms size and bill virtual machines in gibibytes of memory.

A Linux sandbox reserves its memory guarantee in GiB and can grow up to its memory limit on demand. Its guest reports the memory present at the moment, about the guarantee plus some headroom at first, not the limit.

Set the guarantee for the memory that programs need at once and the limit for the peaks, from the dashboard or programmatically. Size programs that read total memory at startup, such as a Java virtual machine, explicitly.

| **Linux** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **Memory guarantee** | 1 GiB | 0.5 GiB | The memory limit |
| **Memory limit** | [Limits](./limits.md#sandbox-limits) | 0.25 GiB | [Limits](./limits.md#sandbox-limits) |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter the **Memory request**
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

	memoryMax := 8.0
	_, err = client.Create(ctx, "", &daytona.CreateOptions{
		Resources: &daytona.Resources{MemoryGiB: 4, MemoryMaxGiB: &memoryMax},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox.<br />**Example:** `&daytona.Resources{MemoryGiB: 4}` |
| `MemoryGiB` | Sets the guaranteed memory in GiB.<br />**Default:** `1`<br />**Minimum:** `0.5`<br />**Maximum:** the memory limit |
| `MemoryMaxGiB` | Sets the memory limit in GiB.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `0.25`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |

### Storage

Storage is the disk space that a virtual machine reads and writes, on a disk of its host or on storage that outlives the virtual machine. Every sandbox writes to a disk of its own that is discarded when the sandbox is deleted, and persistent sandboxes keep that disk across stop and start. [Volumes](./volumes.md) keep files beyond any one sandbox.

A Linux sandbox reserves its disk guarantee in GiB and can grow up to its disk limit, like its CPU and memory. The disk holds the files the sandbox writes while it runs, on top of the image it boots from.

Set the disk programmatically for the packages, build output, and data that a sandbox writes while it runs, and raise the limit when a job can write more than planned. Keep files that must outlive the sandbox in a [volume](./volumes.md) instead.

| **Linux** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **Disk guarantee** | 0.5 GiB<br />10 GiB when CPU or memory is set | 10 GiB | The disk limit |
| **Disk limit** | 256 GiB, or the disk guarantee when that is larger | 0.5 GiB | [Limits](./limits.md#sandbox-limits) |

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

	diskMax := 40.0
	_, err = client.Create(ctx, "", &daytona.CreateOptions{
		Resources: &daytona.Resources{DiskGiB: 20, DiskMaxGiB: &diskMax},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox.<br />**Example:** `&daytona.Resources{DiskGiB: 20}` |
| `DiskGiB` | Sets the guaranteed writable disk in GiB.<br />**Default:** `0.5`, or `10` when the CPU or memory guarantee is set<br />**Minimum:** `10`<br />**Maximum:** the disk limit |
| `DiskMaxGiB` | Sets the writable disk limit in GiB.<br />**Default:** `256`, or the disk guarantee when that is larger<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |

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

Set an idempotency key on any create that your code may retry after a lost response. Without a key of your own, a retry can create a second sandbox instead of returning the first.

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

## Permissions

Linux sandboxes use the sandbox permissions of their project, and snapshots use the image and snapshot permissions. You can grant each to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

Updating a timeout whose current or new action is delete, and resetting the idle timer of a sandbox whose idle action is delete, also require the permission to delete sandboxes. The [audit logs](./audit-logs.md) record sandbox creates, lifecycle changes, deletes, and snapshots.

| **Permission**         | **Grants**                                                                        |
| ---------------------- | --------------------------------------------------------------------------------- |
| **`read:sandboxes`**   | Get sandboxes and wait for their state                                            |
| **`write:sandboxes`**  | Create and update sandboxes, and reset their idle timers                          |
| **`delete:sandboxes`** | Delete sandboxes, and update timeouts or reset idle timers whose action is delete |
| **`write:images`**     | Capture filesystem snapshots as images, together with `write:sandboxes`           |
| **`write:snapshots`**  | Create memory snapshots, together with `write:sandboxes`                          |
| **`read:secrets`**     | Attach secrets when creating sandboxes, together with `write:sandboxes`           |
