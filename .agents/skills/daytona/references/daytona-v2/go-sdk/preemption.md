# Preemption (Go SDK)

Discounted spot sandboxes that Daytona can reclaim when it needs capacity.

Preemption is the reclaiming of the resources of a running sandbox so that another sandbox can use them. Capacity that can be reclaimed, known as spot capacity, sells at a lower price than capacity that cannot. A preemptible sandbox trades a guarantee of continuous running for a lower price, which suits work that can stop and start again.

Sandboxes run on on-demand capacity by default, and a placed sandbox keeps its resources until it is deleted. A spot sandbox is billed at a discount, and the platform can reclaim it at any time to free capacity for on-demand sandboxes. The tier of a sandbox is set when it is created and never changes.

Use spot sandboxes for work that tolerates an interruption in exchange for a lower price. Keep results in storage outside the sandbox, such as your own object storage. A reclaimed ephemeral sandbox is deleted with its filesystem, while a reclaimed persistent sandbox keeps its disk.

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

- **Batch jobs.** Data processing, builds, CI runs, and test runs start again from the beginning when a sandbox is reclaimed. Each job opts in to spot when its sandbox is created, and the tier cannot change afterwards.

- **Evaluation and reinforcement learning (RL).** Many short test cases or episodes run on spot sandboxes. A reclaimed test case or episode runs again in a new sandbox. Newer spot sandboxes are reclaimed before older ones, so a reclaim interrupts the least accumulated work first.

- **Stateless workers.** Workers that keep no state in the sandbox lose nothing on a reclaim. A new spot sandbox replaces the reclaimed one. Daytona does not create the replacement on its own, so the application creates it.

- **Results outside the sandbox.** A spot sandbox writes its output to storage outside the sandbox, such as your own object storage, so a reclaim loses only the work in progress. A replacement sandbox continues from the last checkpoint in that storage. The reclaim time on the old sandbox tells a reclaim apart from a delete you requested.

- **Development and experiments.** Sandboxes whose loss costs only a restart run at the spot price. A reclaim comes with no warning, and an ephemeral sandbox loses its filesystem.

## Spot sandboxes

Spot sandboxes are sandboxes on spot capacity, which is sold at a lower price and can be reclaimed from a running sandbox. They are the preemptible tier of compute.

A spot sandbox is a Linux or Windows sandbox that differs from an on-demand sandbox of its type only in price and reclaim. A sandbox restored from a [snapshot](./snapshots.md) is always on-demand, even when the snapshot was taken from a spot sandbox.

Create a spot sandbox to run work at a discount when the work can be reclaimed. See [pricing](https://www.daytona.com/pricing) for the spot discount. GPU and macOS sandboxes cannot be spot.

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{Spot: new(true)})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Spot` | Places the sandbox on discounted, reclaimable capacity.<br />**Default:** `false` |

## Reclaim policy

A reclaim policy is the rule that decides when a platform takes capacity back from preemptible sandboxes, and which sandboxes it takes it from first. A preemptible sandbox runs on spare capacity, which the platform takes back when work with a higher priority needs it.

The reclaim policy of a spot sandbox is a threshold on the CPU, memory, and disk that sandboxes on its host reserve or are about to reserve. When any of the three crosses it, running spot sandboxes on the host are reclaimed, newest first, until the projected reservation drops below it. On-demand sandboxes are never reclaimed.

Plan for a reclaim at any time, and create a replacement sandbox when one happens. A reclaimed sandbox is [billed](../platform/billing.md) like a sandbox that you delete, pause, or stop. A reclaim is immediate, with no advance notice and no grace period.

## Reclaim outcomes

A reclaim outcome is the state that a preemptible sandbox is left in after its capacity is taken back. It decides which data of the sandbox survives, and whether the sandbox can continue or must be replaced.

The reclaim outcome of a spot sandbox depends on whether the sandbox is persistent. An ephemeral sandbox is deleted like on a user request, and only data outside it remains. A persistent Linux sandbox is paused, or stopped when a volume is attached, and a persistent Windows sandbox is stopped.

Keep the data that must survive a reclaim in storage outside the sandbox. Resume a paused sandbox or start a stopped one to continue from its preserved disk. See the [sandbox states](./lifecycle.md#states) for every state and transition.

## Reclaim detection

Reclaim detection tells a reclaim apart from a delete that the owner of a sandbox requested. Both end the sandbox, and only a record of the reclaim shows which of the two happened.

The reclaim time of a sandbox is recorded before the sandbox is torn down, and it stays on the sandbox until the sandbox is started or resumed. A sandbox that was never reclaimed has none.

Keep the ID of each spot sandbox you create, and read the sandbox as soon as you notice an interruption. A deleted sandbox is left out of [list](./operations.md#list-sandboxes) and [search](./operations.md#search-sandboxes) results, so read its reclaim time by ID. The record stays readable by ID until it is purged.

**main.go:**

```go
package main

import (
	"context"
	"errors"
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

	sandbox, err := client.Get(ctx, "{sandboxId}", nil)
	switch {
	case errors.Is(err, daytona.ErrNotFound):
		// The ID is unknown, or Daytona purged the record of the deleted sandbox
		fmt.Println("sandbox not found")
	case err != nil:
		log.Fatal(err)
	default:
		// Zero unless the platform reclaimed this spot sandbox
		if info := sandbox.Info(); !info.SpotEvictedAt.IsZero() {
			fmt.Printf("reclaimed at %s, state: %s\n", info.SpotEvictedAt, info.State)
		}
	}

	// Find spot sandboxes; deleted sandboxes are not returned
	page, err := client.Search(ctx, &daytona.SearchSandboxesOptions{Spot: new(true)})
	if err != nil {
		log.Fatal(err)
	}
	for _, item := range page.Items {
		info := item.Info()
		fmt.Println(item.ID(), info.State, info.SpotEvictedAt)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Spot` | Filters by capacity type.<br />**Default:** both types<br />**Value:** `true` for spot sandboxes only, or `false` for on-demand sandboxes only |

## Reclaim recovery

Reclaim recovery is the continuation of the work of a reclaimed sandbox in a new one. The new sandbox starts from the data that the reclaimed one stored outside itself, such as its last checkpoint.

A recovery of a reclaimed ephemeral sandbox is the creation of a new sandbox, because the reclaimed one is deleted with its filesystem. The new sandbox has a new ID and starts from the data stored outside the reclaimed sandbox.

Read the previous sandbox by the ID you kept, as in [reclaim detection](#reclaim-detection). If it was reclaimed, create a replacement sandbox and continue from the last checkpoint in your own storage. A reclaim cannot be requested, so to test recovery, replace the reclaim check with a condition you control.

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

	previous, err := client.Get(ctx, "{sandboxId}", nil)
	if err != nil {
		log.Fatal(err)
	}

	// A reclaimed sandbox is deleted; only data outside it remains
	if !previous.Info().SpotEvictedAt.IsZero() {
		sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Spot: new(true)})
		if err != nil {
			log.Fatal(err)
		}

		// Continue from the last checkpoint the previous sandbox wrote to your own storage
		result, err := sandbox.Process().Run(ctx, "python3 train.py --resume-from s3://my-bucket/checkpoint", nil)
		if err != nil {
			log.Fatal(err)
		}

		// A command that fails does not return an error; check its exit code
		if result.ExitCode != nil {
			fmt.Println(*result.ExitCode, result.Output)
		}
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Spot` | Places the new sandbox on discounted, reclaimable capacity.<br />**Default:** `false` |

## Opt in to preemption

Opting in to preemption trades continuous running for a lower price. It suits work that tolerates an interruption and can be restarted, or continued from a checkpoint, in another sandbox.

A choice of preemption for a sandbox is made once, when the sandbox is created, and it covers that sandbox alone. Other sandboxes in the same project keep their own tier.

Opt in for work that can restart, and keep sandboxes that serve live traffic or hold the only copy of their state on on-demand capacity. When a sandbox stops responding, read its [reclaim time](#reclaim-detection) to tell a reclaim apart from a failure.
