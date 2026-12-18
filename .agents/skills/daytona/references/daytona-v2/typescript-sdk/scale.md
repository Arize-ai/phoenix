# Scale (TypeScript SDK)

Sandbox scalability and concurrency.

Scale is the amount of work that sandboxes can take on: how many run at the same time, and how much each one can use. A sandbox scales up with more resources, and a fleet scales out with more sandboxes.

Daytona gives each sandbox resources of its own, which the processes inside it share while it runs. Each sandbox keeps those resources as the fleet around it grows. Each sandbox in the fleet belongs to one project of its organization.

Use scale to give one sandbox more resources or to run many sandboxes in parallel. Run several processes in one sandbox when the tasks do not need a sandbox each.

| **Dimension**          | **What scales**                              | **Methods**                                                                                                                                                                                           |
| ---------------------- | -------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Sandbox** <br /> (vertical)     | Cores, RAM, and disk of a single sandbox     | [**Custom resources**](./linux-sandboxes/cpu-cores.md) <br /> [**Resource limits**](./limits.md#sandbox-limits)                                                                          |
| **Fleet** <br /> (horizontal)     | Number of sandboxes running simultaneously | [**Snapshot fan-out**](./snapshots.md)                                                                                                             |
| **Workload** <br /> (concurrency) | Concurrent processes in a sandbox | [**Sessions**](./process-execution.md#session-operations) <br /> [**Background commands**](./process-execution.md#start-a-background-process) <br /> [**PTY sessions**](./pty.md) |

## Contents

- [Sandbox scaling](#sandbox-scaling)
- [Fleet scaling](#fleet-scaling)
- [Workload concurrency](#workload-concurrency)
- [Capacity and throughput](#capacity-and-throughput)

## Sandbox scaling

Sandbox scaling, or vertical scaling, is the sizing of a single sandbox by the resources it can use. A sandbox scales up when it gets more of these resources.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Resources** section
4. Enter the **CPU request**
5. Enter the **Memory request**
6. Click **Create Sandbox**

**Custom resources:**

Guarantee CPU, memory, and disk when creating a sandbox.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Guarantee 2 cores, 4 GiB of RAM, and 16 GiB of disk for the sandbox
const sandbox = await daytona.v2.create({ // [!code highlight]
  resources: { cpu: 2, memoryMib: 4096, diskMib: 16384 }, // [!code highlight] [!code word:resources:1]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `resources.cpu` | Sets the guaranteed CPU in cores.<br />**Default:** one core per 8 GiB of guaranteed memory, at least `0.5`<br />**Minimum:** `0.125`, or one core per 8 GiB of guaranteed memory when that is larger<br />**Maximum:** the CPU limit |
| `resources.memoryMib` | Sets the guaranteed memory in MiB.<br />**Default:** `1024`<br />**Minimum:** `512`<br />**Maximum:** the memory limit, or 8 GiB per core of the CPU limit when that is smaller |
| `resources.diskMib` | Sets the guaranteed writable disk in MiB.<br />**Default:** `512`, or `10240` when the CPU or memory guarantee is set<br />**Minimum:** `10240`<br />**Maximum:** the disk limit |

> **Notes:**
>
> - **Effects:** A disk guarantee below the minimum is raised to the minimum, so set only the disk limit to keep the disk smaller.

**Burst ceilings:**

A sandbox bursts beyond its guarantee up to its own CPU and memory limits, which stay within the [sandbox limits](./limits.md#sandbox-limits) of your plan; a limit above them is rejected. CPU guarantees can be fractional, as small as 0.125 cores. Usage above the guarantee is billed as measured; see [billing](../platform/billing.md).

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Guarantee half a core and 2 GiB, and burst up to 2 cores (4 vCPUs) and 8 GiB
const sandbox = await daytona.v2.create({ // [!code highlight]
  // [!code word:memoryMaxMib:1]
  resources: { cpu: 0.5, cpuMax: 2, memoryMib: 2048, memoryMaxMib: 8192 }, // [!code highlight] [!code word:cpuMax:1]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `resources.cpu` | Sets the guaranteed CPU in cores.<br />**Default:** one core per 8 GiB of guaranteed memory, at least `0.5`<br />**Minimum:** `0.125`, or one core per 8 GiB of guaranteed memory when that is larger<br />**Maximum:** the CPU limit |
| `resources.cpuMax` | Sets the CPU limit in cores.<br />**Default:** `16`, or the CPU guarantee rounded up to a multiple of `0.5` when that is larger<br />**Minimum:** `0.5`, or one core per 8 GiB of guaranteed memory when that is larger<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Format:** a multiple of `0.5` |
| `resources.memoryMib` | Sets the guaranteed memory in MiB.<br />**Default:** `1024`<br />**Minimum:** `512`<br />**Maximum:** the memory limit, or 8 GiB per core of the CPU limit when that is smaller |
| `resources.memoryMaxMib` | Sets the memory limit in MiB.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `256`, or `512` with resources.memoryMib<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |

> **Notes:**
>
> - **Effects:** The sandbox boots with its CPU limit, so `nproc` reports twice the CPU limit in vCPUs, not the guarantee. Memory starts near the guarantee and grows on demand up to the limit, so `free` shows less than the limit.

## Fleet scaling

Fleet scaling, or horizontal scaling, is the change in how many sandboxes run at once. Instead of packing unrelated work into one sandbox, each task or agent gets its own, and the fleet grows and shrinks with the work.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

async function runTask(shard: number): Promise<string> {
  // Each task gets its own isolated sandbox from the same snapshot
  const sandbox = await daytona.v2.createFromSnapshot('my-snapshot') // [!code highlight] [!code word:createFromSnapshot:1]
  const response = await sandbox.process.run(`python3 run.py --shard ${shard}`) // [!code highlight] [!code word:process.run:1]

  // Delete the sandbox when the task is done
  await sandbox.delete() // [!code highlight] [!code word:delete:1]
  return response.stdout
}

// Create and run 20 sandboxes concurrently from the same snapshot
const results = await Promise.all(
  Array.from({ length: 20 }, (_, i) => runTask(i))
)
console.log(results)
```

| **Parameter** | **Description** |
| --- | --- |
| `snapshot` | Sets the snapshot that createFromSnapshot() restores from.<br />**Required**<br />**Format:** a snapshot name or ID |

> **Notes:**
>
> - **Compatibility:** The request cannot set resources, because the sandbox takes its size and environment from the snapshot.
> - **Effects:** The call returns the sandbox even when its wait ends before the sandbox is running, so check the sandbox state before you run commands.

## Workload concurrency

Workload concurrency is the running of several processes at the same time in one sandbox. The operating system shares the CPU cores between the processes, so their work overlaps in time even when there are more processes than cores.

**Concurrent processes:**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Start the server as a background process; the handle returns immediately
await sandbox.process.start('python3 -m http.server 8000') // [!code highlight] [!code word:process.start:1]

// Other commands run concurrently in the same sandbox
const response = await sandbox.process.run({ // [!code highlight] [!code word:process.run:1]
  argv: ['python3', '-c', "import time, urllib.request as u; time.sleep(1); print(u.urlopen('http://localhost:8000').status)"], // [!code highlight]
}) // [!code highlight]
console.log(response.stdout)
```

| **Parameter** | **Description** |
| --- | --- |
| `argv` | Sets the argument vector that run() executes without a shell.<br />**Format:** a non-empty list of strings |

> **Notes:**
>
> - **Effects:** The process keeps running after the start call returns, so poll its port or stream its logs to confirm that the server is ready.

**Background commands:**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// start returns a handle immediately while the command runs in the background
const handle = await sandbox.process.start('pip install numpy') // [!code highlight] [!code word:process.start:1]

// Wait for completion and read the exit code later
const result = await handle.wait() // [!code highlight] [!code word:handle.wait:1]
console.log(result.exitCode)
```

## Capacity and throughput

Capacity is the amount of compute a system can hand out, and throughput is the rate at which it takes on new work. Both set an upper bound on how far a system scales.

| **Control**                                   | **What it limits**                                                            | **Scope**    |
| --------------------------------------------- | ----------------------------------------------------------------------------- | ------------ |
| [**Resources**](./linux-sandboxes/cpu-cores.md) | Maximum cores, memory, and disk of a single sandbox                           | Sandbox      |
| [**Concurrent sandboxes**](./limits.md#organization-limits) | Sandboxes in every [state](./lifecycle.md) except `stopped`, `paused`, `destroyed`, and `error` | Organization |
| [**Credits**](../platform/billing.md)               | Spending across sandboxes; creates are rejected when the balance is exhausted | Organization |

### Reclaim capacity

Reclaim capacity to make compute and storage available to new work. A sandbox that has finished its work but still holds its resources keeps them from every other sandbox.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Delete**

### Operate at scale

Operate at scale to keep an application efficient at high creation rates. At those rates, every retried create and every repeated status check is another request.

**API:**

```bash
# Wait for one sandbox to reach running without tight polling
curl 'https://api.daytona.com/sandboxes/{sandboxId}?wait=running' \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Wait on a batch over one connection (up to 200 IDs). Each request blocks for up to
# timeout_ms and returns when the first sandbox reaches running or stops starting,
# so repeat it with the IDs that are still starting, at most 10 times.
ids='{sandboxId1},{sandboxId2},{sandboxId3}'
for attempt in $(seq 10); do
  batch=$(curl --silent --show-error --fail-with-body \
    "https://api.daytona.com/sandboxes/batch-wait?ids=$ids&wait=running&timeout_ms=60000" \
    --header 'Authorization: Bearer YOUR_API_KEY') || { echo "$batch" >&2; exit 1; }
  # A sandbox that is neither starting nor running, such as failed or lost, will not start
  stopped=$(echo "$batch" | jq -r '.sandboxes[] | select(.status | IN("queued", "pending", "assigned", "booting", "running") | not) | "\(.id) \(.status)"')
  [ -z "$stopped" ] || { echo "$stopped" >&2; exit 1; }
  ids=$(echo "$batch" | jq -r '[.sandboxes[] | select(.status | IN("queued", "pending", "assigned", "booting")) | .id] | join(",")')
  [ -n "$ids" ] || break
done
[ -z "$ids" ] || { echo "Still starting: $ids" >&2; exit 1; }
```

| **Field** | **Description** |
| --- | --- |
| `ids` | Sets the sandboxes that the batch wait waits on. The response lists each of them that belongs to the project with its current status, and leaves out other IDs.<br />**Required**<br />**Format:** a comma-separated list of up to 200 sandbox IDs |
| `timeout_ms` | Sets the time in milliseconds that one batch wait request blocks.<br />**Default:** `30000`<br />**Minimum:** `0`<br />**Maximum:** `60000` |
| `wait` | Sets the state to wait for.<br />**Value:** an API status in the [sandbox states](./lifecycle.md#states), such as `running` |

> **Notes:**
>
> - **Effects:** A wait also ends when the sandbox reaches a terminal status, so read the returned status before you use the sandbox.
