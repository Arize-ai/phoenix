# Preemption (TypeScript SDK)

Sandbox spot capacity, reclaim detection, and recovery.

Preemption is the reclaiming of the resources of a running sandbox so that another sandbox can use them. A preemptible sandbox runs on capacity that can be reclaimed, known as spot capacity, and gives up continuous running for a lower price.

Daytona places every sandbox on a capacity tier when the sandbox is created. An on-demand sandbox keeps its resources until it is deleted, while a spot sandbox is reclaimed at any time to free capacity for on-demand sandboxes.

Use spot sandboxes for batch jobs and other work that tolerates an interruption in exchange for a lower price. For work that must run without interruption, create on-demand sandboxes instead.

| **Concept**    | **Description**                                                                             |
| -------------- | ------------------------------------------------------------------------------------------- |
| **Preemption** | The reclaiming of the resources of a running sandbox so that another workload can use them. |
| **Spot**       | A sandbox on discounted spare capacity that the platform can reclaim at any time.           |
| **On-demand**  | A sandbox on reserved capacity that keeps its resources until it is deleted.                |
| **Reclaim**    | The taking back of the capacity of a running spot sandbox.                                  |
| **Ephemeral**  | A sandbox whose filesystem is discarded when the sandbox is deleted.                        |
| **Persistent** | A sandbox that keeps its disk across stop and start.                                        |

## Contents

- [Use cases](#use-cases)
- [Spot sandboxes](#spot-sandboxes)
- [Reclaim policy](#reclaim-policy)
- [Reclaim outcomes](#reclaim-outcomes)
- [Reclaim detection](#reclaim-detection)
- [Reclaim recovery](#reclaim-recovery)
- [Opt in to preemption](#opt-in-to-preemption)

## Use cases

Spot sandboxes are used for work that tolerates an interruption in exchange for a lower price.

- **Batch jobs.** Data processing, builds, CI runs, and test runs start again from the beginning when a sandbox is reclaimed.

- **Evaluation and reinforcement learning (RL).** Many short test cases or episodes run on spot sandboxes. A reclaimed test case or episode runs again in a new sandbox.

- **Stateless workers.** Workers that keep no state in the sandbox lose nothing on a reclaim. A new spot sandbox replaces the reclaimed one.

- **Results outside the sandbox.** A spot sandbox writes its output to storage outside the sandbox, such as your own object storage, so a reclaim loses only the work in progress. A replacement sandbox continues from the last checkpoint in that storage.

- **Development and experiments.** Sandboxes whose loss costs only a restart run at the spot price.

## Spot sandboxes

Spot sandboxes are sandboxes on spot capacity, which is sold at a lower price and can be reclaimed from a running sandbox. They are the preemptible tier of compute.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Lifecycle** section
4. Select **Spot**
5. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const sandbox = await daytona.v2.create({ spot: true }) // [!code highlight] [!code word:spot:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `spot` | Places the sandbox on discounted, reclaimable capacity.<br />**Default:** `false` |

> **Notes:**
>
> - **Compatibility:** The tier cannot change after the sandbox is created, and a fork of a spot sandbox is a spot sandbox too.
> - **Effects:** A reclaim deletes an ephemeral sandbox with its filesystem, and pauses or stops a persistent sandbox with its disk kept, so create the sandbox as persistent to keep its files.

## Reclaim policy

A reclaim policy is the rule that decides when a platform takes capacity back from preemptible sandboxes, and which sandboxes it takes it from first. A preemptible sandbox runs on spare capacity, which the platform takes back when work with a higher priority needs it. A reclaim needs no request from the owner of the sandbox.

The reclaim policy of a spot sandbox is the rule that gives its capacity to on-demand sandboxes when they need it. It acts on spot sandboxes alone, so an on-demand sandbox keeps its resources until it is deleted.

Plan for a reclaim at any time, and keep spot sandboxes for work that loses little when one happens. To tell a reclaim from a delete, see [reclaim detection](#reclaim-detection). Work planned this way gets the lower price, while a reclaim costs it only a restart.

## Reclaim outcomes

A reclaim outcome is the state that a preemptible sandbox is left in after its capacity is taken back. It decides which data of the sandbox survives, and whether the sandbox can continue or must be replaced. A sandbox that keeps its disk continues from its files, while a deleted one leaves only data stored outside it.

The reclaim outcome of a spot sandbox is a property of the sandbox, set by how the sandbox is created rather than by the reclaim itself. It applies to that one sandbox, whichever other sandboxes on its host are reclaimed with it.

Keep the data that must survive a reclaim in storage outside the sandbox, such as a [volume](./volumes.md) or your own object storage. To continue the work after a reclaim, see [reclaim recovery](#reclaim-recovery). Data kept outside the sandbox outlasts every outcome, so the work always has a point to continue from.

## Reclaim detection

Reclaim detection is the check that tells a reclaim apart from a delete that the owner of a sandbox requested. Both end the sandbox, and only a record of the reclaim shows which of the two happened.

```typescript
import { Daytona, DaytonaNotFoundError } from '@daytona/sdk'

const daytona = new Daytona()

try {
  const sandbox = await daytona.v2.get('{sandboxId}') // [!code highlight] [!code word:get:1]

  // undefined unless the platform reclaimed this spot sandbox
  if (sandbox.spotEvictedAt) { // [!code highlight] [!code word:spotEvictedAt:1]
    console.log(`reclaimed at ${sandbox.spotEvictedAt}, state: ${sandbox.state}`)
  }
} catch (error) {
  if (!(error instanceof DaytonaNotFoundError)) throw error

  // The ID is unknown, or Daytona purged the record of the deleted sandbox
  console.log('sandbox not found')
}

// Find spot sandboxes; deleted sandboxes are not returned
// [!code word:spot:1]
const page = await daytona.v2.search({ spot: true }) // [!code highlight] [!code word:search:1]
for (const item of page.items) {
  console.log(item.id, item.state, item.spotEvictedAt)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `spot` | Filters by capacity type.<br />**Default:** both types<br />**Value:** `true` for spot sandboxes only, or `false` for on-demand sandboxes only |

> **Notes:**
>
> - **Effects:** Starting or resuming a reclaimed sandbox clears its reclaim time, so read the reclaim time before you bring the sandbox back.

## Reclaim recovery

Reclaim recovery is the continuation of the work of a reclaimed sandbox in a new one. The new sandbox starts from the data that the reclaimed one stored outside itself, such as its last checkpoint.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const previous = await daytona.v2.get('{sandboxId}')

// A reclaimed sandbox is deleted; only data outside it remains
if (previous.spotEvictedAt) { // [!code highlight] [!code word:spotEvictedAt:1]
  // [!code word:spot:1]
  const sandbox = await daytona.v2.create({ spot: true }) // [!code highlight] [!code word:create:1]

  // Continue from the last checkpoint the previous sandbox wrote to your own storage
  const result = await sandbox.process.run('python3 train.py --resume-from s3://my-bucket/checkpoint') // [!code highlight] [!code word:process.run:1]

  // A command that fails does not throw; check its exit code
  console.log(result.exitCode, result.output)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `spot` | Places the new sandbox on discounted, reclaimable capacity.<br />**Default:** `false` |

> **Notes:**
>
> - **Prerequisites:** The reclaimed sandbox must have written its checkpoint to storage outside itself, such as a volume or your own object storage.
> - **Compatibility:** A new sandbox is needed only for a reclaimed ephemeral sandbox, because a reclaimed persistent sandbox keeps its disk and continues after a start or resume.

## Opt in to preemption

Opt in to preemption to trade continuous running for a lower price. The result is a sandbox that can be interrupted at any time, which suits work that can restart or continue from a checkpoint. The saving grows with the share of work on preemptible capacity, and each interruption costs the work done since the last checkpoint.

An opt-in to preemption places one sandbox on spot capacity when the sandbox is created, and the sandbox keeps that tier for its whole life. Other sandboxes in the same project keep their own tier.

Opt in for batch and test work that can restart, and keep sandboxes that serve live traffic or hold the only copy of their state on on-demand capacity. Split this way, the work that can restart runs at the lower price, and the work that cannot keeps running.
