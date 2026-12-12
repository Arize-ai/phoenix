# Linux Sandboxes (TypeScript SDK)

Isolated Linux virtual machines for autonomous agents.

Linux sandboxes are **Linux virtual machines (VMs)** that each run their own Linux kernel, with their own files and a fixed share of the hardware of their host. They let an agent or a program run untrusted Linux code isolated from the host and from other sandboxes.

Daytona runs each Linux sandbox as a Firecracker microVM on a host that it shares with other sandboxes. Code inside it sees a Linux operating system and nothing of the host or other sandboxes. Its filesystem and memory last until the sandbox is deleted or its host is lost.

Use Linux sandboxes to run code from agents and users in isolation from your infrastructure and from each other, or as development environments. For software that needs macOS or Xcode, use [macOS sandboxes](./macos-sandboxes.md) instead.

## Contents

- [Use cases](#use-cases)
- [Create a Linux sandbox](#create-a-linux-sandbox)
- [Hardware](#hardware)
- [Resources](#resources)
- [Snapshots](#snapshots)
- [Volumes](#volumes)
- [Images](#images)
- [Ports](#ports)
- [Names](#names)
- [Labels](#labels)
- [Idempotency](#idempotency)
- [Permissions](#permissions)

## Use cases

Sandboxes are used wherever code must run in a real environment, but you cannot trust the code or you cannot afford for it to affect anything else.

- **Code execution for AI agents.** An agent writes code, runs it in a sandbox, reads the output, and decides what to do next. The sandbox gives the agent a real shell and filesystem while keeping its actions away from your infrastructure.

- **Coding agents.** An agent clones a repository, installs dependencies, edits files, runs the test suite, and opens a pull request, all inside one sandbox. A filesystem snapshot saves that filesystem as an image, and new sandboxes boot from it with the captured files.

- **Reinforcement learning (RL).** Training runs create very large numbers of identical environments, run one episode in each, score the result, and discard the environment. Fast creation from a shared snapshot keeps the cost of each environment low. A restored sandbox resumes the captured processes and memory instead of booting.

- **Untrusted user code.** Online coding platforms, grading systems, and plugin hosts run code submitted by users without exposing other users or the service. The hardware enforces the boundary between sandboxes.

- **Development environments.** A developer gets a preconfigured machine from an image, connects over SSH or from an editor, and previews web applications through a URL. Requests through SSH, VNC, and preview URLs count as activity for the idle timeout. A reset of the idle timer keeps the sandbox alive during work that Daytona does not count as activity.

## Create a Linux sandbox

Create a Linux sandbox to get a microVM: a virtual machine placed on a host that boots a guest kernel with a root filesystem from an image. A microVM provides only the devices a server needs, so many of them fit on one host at the same time.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
```

| **Parameter** | **Description** |
| --- | --- |
| `cpuArch` | Sets the CPU architecture.<br />**Default:** the region's default architecture, or `amd64` if the region sets none<br />**Value:** `amd64` or `arm64` |
| `cpuType` | Sets the preferred CPU type and the CPU architecture, and the sandbox sees the processor features of that type on any host that runs it.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Format:** the ID of a [CPU type](#cpu-types) |
| `createTimeoutSeconds` | Sets how many seconds the sandbox has to reach running before it is deleted.<br />**Default:** `3600`<br />**Minimum:** `1`<br />**Maximum:** `86400`<br />**Value:** `-1` for the maximum |
| `env` | Sets environment variables inside the sandbox.<br />**Format:** names of 1 to 256 letters, digits, and underscores that do not start with a digit, RLP_, or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START, and values of at most 64 KiB |
| `idempotencyKey` | Makes a retried create return the same sandbox.<br />**Default:** a key derived from name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each |
| `lifecyclePolicy` | Sets the timeouts of the sandbox. |
| `lifecyclePolicy.wakeOnRequest` | Starts or resumes the sandbox when an authenticated toolbox, SSH, or private-preview request arrives.<br />**Default:** the project's lifecycle default for a persistent sandbox, otherwise `false` |
| `lifecyclePolicy.timeoutSeconds` | Sets the wall-clock lifetime of the sandbox in seconds.<br />**Default:** the project's lifecycle default, otherwise `300`, lowered to the organization's maximum<br />**Minimum:** `1`<br />**Maximum:** `86400`, unless the organization or its plan sets a different maximum |
| `lifecyclePolicy.onTimeout` | Sets the action when the timeout elapses.<br />**Default:** the project's lifecycle default when timeoutSeconds is not set, otherwise `'delete'`, or `'pause'` for a persistent sandbox<br />**Value:** `'delete'`, or `'stop'` and `'pause'` for a persistent sandbox |
| `lifecyclePolicy.idleExpirySeconds` | Sets the seconds without activity before the idle action fires.<br />**Default:** none, unless the project sets one<br />**Minimum:** `60`<br />**Maximum:** `2147483647`<br />**Value:** `DISABLED` for no idle timeout |
| `lifecyclePolicy.onIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Value:** `'delete'`, or `'stop'` and `'pause'` for a persistent sandbox |
| `name` | Sets the display name.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb- |
| `networkPolicy` | Sets the outbound network policy. |
| `networkPolicy.blockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` when allowDomains is set, otherwise `false` |
| `networkPolicy.allowDomains` | Allows egress to hostnames or wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** hostnames, or wildcard domains, which match their subdomains only |
| `networkPolicy.allowCidrs` | Allows egress to IPv4 addresses or CIDR blocks, on any port.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** public IPv4 addresses or CIDR blocks |
| `persistent` | Keeps the disk across stop and start, and the memory across pause and resume.<br />**Default:** `false` |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp` |
| `region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `earth`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |
| `resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `resources.cpu` | Sets the guaranteed CPU in cores.<br />**Default:** one core per 8 GiB of guaranteed memory, at least `0.5`<br />**Minimum:** `0.125`<br />**Maximum:** the CPU limit |
| `resources.memory` | Sets the guaranteed memory in GiB.<br />**Default:** `1`<br />**Minimum:** `0.5`<br />**Maximum:** the memory limit |
| `resources.disk` | Sets the guaranteed writable disk in GiB.<br />**Default:** `0.5`, or `10` when the CPU or memory guarantee is set<br />**Minimum:** `10`<br />**Maximum:** the disk limit |
| `resources.cpuMax` | Sets the CPU limit in cores.<br />**Default:** `16`, or the CPU guarantee rounded up to a multiple of `0.5` when that is larger<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Format:** a multiple of `0.5` |
| `resources.memoryMax` | Sets the memory limit in GiB.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `0.25`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |
| `resources.diskMax` | Sets the writable disk limit in GiB.<br />**Default:** `256`, or the disk guarantee when that is larger<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |
| `secrets` | Attaches project secrets by name. |
| `spot` | Places the sandbox on discounted, reclaimable capacity.<br />**Default:** `false` |
| `user` | Sets the default OS user inside the sandbox.<br />**Default:** the image's USER, or `root` if the image sets none, sets root, or sets a numeric user ID<br />**Format:** a lowercase letter or underscore, followed by up to 31 lowercase letters, digits, underscores, periods, or hyphens |
| `volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes |
| `volumes[].volumeId` | Sets the volume to attach.<br />**Required**<br />**Format:** a volume name or ID |
| `volumes[].mountPath` | Sets the directory where the volume is mounted.<br />**Required**<br />**Format:** an absolute path with no .. component, other than / and not on or beneath /bin, /boot, /dev, /etc, /lib, /lib32, /lib64, /mnt/scratch, /overlay, /proc, /sbin, /sys, or /usr, with no segment over 255 characters |
| `waitSeconds` | Sets how many seconds create waits for the sandbox to start.<br />**Default:** `60`<br />**Value:** `0` for no wait |

## Hardware

Hardware is the physical servers, processors, and accelerators that run sandboxes. Each sandbox gets a share of one host, and the processor of that host decides which compiled programs run natively in the sandbox.

### CPU architectures

CPU architectures are the instruction sets that processors run, and a program compiled for one architecture does not run natively in a sandbox of another, only through slower emulation. A sandbox has the architecture of the processor of its host.

| **CPU architecture** | **ID**  |
| -------------------- | ------- |
| **amd64 (x86-64)**   | `amd64` |
| **arm64 (AArch64)**  | `arm64` |

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ cpuArch: 'arm64' })
```

| **Parameter** | **Description** |
| --- | --- |
| `cpuArch` | Sets the CPU architecture.<br />**Default:** the region's default architecture, or `amd64` if the region sets none<br />**Value:** `amd64` or `arm64` |

### CPU types

CPU types are the processor models that the hosts of sandboxes are built with. Models of the same architecture run the same base instructions but differ in speed and in optional instructions, which some programs need.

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ cpuType: 'zen5' })
```

| **Parameter** | **Description** |
| --- | --- |
| `cpuType` | Sets the preferred CPU type and the CPU architecture, and the sandbox sees the processor features of that type on any host that runs it.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Format:** the ID of a [CPU type](#cpu-types) |

##### List CPU types

List CPU types to see which processor models a region can run a sandbox on. A CPU catalog names each processor model with its architecture and the locations whose hosts have it.

**CLI:**

```bash
# List CPU types
daytona cpu-type list

# Check CPU type availability in a region
daytona cpu-type list --region us-east-ash-1
```

| **Flag** | **Description** |
| --- | --- |
| `--region` | Checks availability in one region.<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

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
| `region_ids` | Sets the regions to check availability in.<br />**Default:** every region that the answering workload cell hosts<br />**Maximum:** 64 region IDs<br />**Format:** a comma-separated list of region IDs<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |

## Resources

Resources are the processor cores, memory, and disk space that a sandbox reserves to run code. A host sets these resources aside for each sandbox, so that the sandboxes on one host do not take them from each other.

### CPU cores

A CPU core is one processing unit of a processor, which runs its own stream of instructions. With simultaneous multithreading, a core runs two threads at once, and a virtual machine sees each thread as a virtual CPU, or vCPU. Cloud platforms size and bill virtual machines in cores or in vCPUs.

| **Linux** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **CPU guarantee** | 1 core per 8 GiB of guaranteed memory, at least 0.5 cores | 0.125 cores | The CPU limit |
| **CPU limit** | 16 cores, or the CPU guarantee rounded up to a multiple of 0.5 cores when that is larger | 0.5 cores | [Limits](./limits.md#sandbox-limits) |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter the **CPU request**
4. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({
  resources: { cpu: 2, cpuMax: 4 },
})
```

| **Parameter** | **Description** |
| --- | --- |
| `resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `resources.cpu` | Sets the guaranteed CPU in cores.<br />**Default:** one core per 8 GiB of guaranteed memory, at least `0.5`<br />**Minimum:** `0.125`<br />**Maximum:** the CPU limit |
| `resources.cpuMax` | Sets the CPU limit in cores.<br />**Default:** `16`, or the CPU guarantee rounded up to a multiple of `0.5` when that is larger<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Format:** a multiple of `0.5` |

### Memory

Memory is the working storage that a processor reads and writes while programs run, and its contents are lost when the machine stops. A virtual machine gets a share of the memory of its host, which its guest sees as its own physical memory. Cloud platforms size and bill virtual machines in gibibytes of memory.

| **Linux** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **Memory guarantee** | 1 GiB | 0.5 GiB | The memory limit |
| **Memory limit** | [Limits](./limits.md#sandbox-limits) | 0.25 GiB | [Limits](./limits.md#sandbox-limits) |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter the **Memory request**
4. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({
  resources: { memory: 4, memoryMax: 8 },
})
```

| **Parameter** | **Description** |
| --- | --- |
| `resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `resources.memory` | Sets the guaranteed memory in GiB.<br />**Default:** `1`<br />**Minimum:** `0.5`<br />**Maximum:** the memory limit |
| `resources.memoryMax` | Sets the memory limit in GiB.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `0.25`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |

### Storage

Storage is the disk space that a virtual machine reads and writes, on a disk of its host or on storage that outlives the virtual machine. A disk on the host belongs to one virtual machine, while network storage can keep files beyond any one virtual machine and be shared between them.

| **Linux** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **Disk guarantee** | 0.5 GiB<br />10 GiB when CPU or memory is set | 10 GiB | The disk limit |
| **Disk limit** | 256 GiB, or the disk guarantee when that is larger | 0.5 GiB | [Limits](./limits.md#sandbox-limits) |

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({
  resources: { disk: 20, diskMax: 40 },
})
```

| **Parameter** | **Description** |
| --- | --- |
| `resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `resources.disk` | Sets the guaranteed writable disk in GiB.<br />**Default:** `0.5`, or `10` when the CPU or memory guarantee is set<br />**Minimum:** `10`<br />**Maximum:** the disk limit |
| `resources.diskMax` | Sets the writable disk limit in GiB.<br />**Default:** `256`, or the disk guarantee when that is larger<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |

## Snapshots

[Snapshots](./snapshots.md) are saved copies of a sandbox at one point in time. A new sandbox starts from a snapshot instead of a clean install, so the setup that many sandboxes share runs only once.

## Volumes

[Volumes](./volumes.md) are storage that exists independently of any one sandbox that uses it. A volume is mounted into a sandbox as a directory, and its data outlives the sandbox. A volume carries files between successive sandboxes and lets several sandboxes share it.

## Images

[Images](./images.md) are packaged filesystems that hold the operating system and files a sandbox starts with, together with the configuration that its first program needs. An image is built once and read many times, so every sandbox started from it begins in the same state.

## Ports

Ports are numbered endpoints on a network address that let a program accept connections, one port per service, such as 22 for SSH or 443 for HTTPS. Each port carries a transport protocol: TCP for ordered streams of data, or UDP for individual messages.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({
  ports: [{ port: 8080 }, { port: 5353, proto: 'udp' }],
})
```

| **Parameter** | **Description** |
| --- | --- |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp` |

## Names

Names are human-readable identifiers that people and programs use to refer to a resource instead of its generated ID. A name describes what a resource is for, such as the user or task it belongs to, and stays readable in lists and logs.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter the **Name**
4. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ name: 'my-sandbox' })
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the display name.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb- |

## Labels

Labels are key-value pairs that describe a resource, such as the team or run it belongs to. Tools filter, group, and search resources by their labels without reading them.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ labels: { team: 'research', run: '42' } })
```

| **Parameter** | **Description** |
| --- | --- |
| `labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each |

## Idempotency

Idempotency is the property of a request that takes effect only once, however many times a client sends it. A client marks the request with a unique key, and when a response is lost, a retry with the same key gets the result of the first attempt.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ idempotencyKey: 'run-42-create' })
```

| **Parameter** | **Description** |
| --- | --- |
| `idempotencyKey` | Makes a retried create return the same sandbox.<br />**Default:** a key derived from name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |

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
