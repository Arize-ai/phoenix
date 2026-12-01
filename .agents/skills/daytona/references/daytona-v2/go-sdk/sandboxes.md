# Sandboxes (Go SDK)

Isolated virtual machines for autonomous agents, code execution, and model training.

A sandbox is a hardware-isolated virtual machine with its own kernel, filesystem, network stack, and allocated vCPU, RAM, and disk, with isolation enforced by the hypervisor.

Sandboxes run as [Linux](#linux-sandboxes) (default), [Windows](#windows-sandboxes), [macOS](#macos-sandboxes), or [GPU](#gpu-sandboxes)-accelerated virtual machines. Every sandbox moves through a lifecycle of several states. While a sandbox runs, it exposes a [toolbox](#toolbox) for code, command, and process execution, sessions, filesystem and git operations, computer use, and log streaming.

Use sandboxes to run code written by an agent, or to spin up thousands of identical sandboxes for evaluation and reinforcement learning workflows.

| **Concept**    | **Description**                                                                              |
| -------------- | -------------------------------------------------------------------------------------------- |
| **Sandbox**    | An isolated, dedicated virtual machine.                                                      |
| **Image**      | The packaged filesystem that a sandbox boots from.                                           |
| **Resources**  | The CPU, memory, and disk allocated to a sandbox.                                            |
| **Lifecycle**  | The states a sandbox can be in and the transitions between them.                             |
| **Ephemeral**  | A sandbox whose filesystem is discarded when the sandbox is deleted.                         |
| **Persistent** | A sandbox that keeps its disk across stop and start.                                         |
| **Toolbox**    | The set of operations that run inside a sandbox, such as commands, file operations, and Git. |

## Contents

- [Create sandboxes](#create-sandboxes)
- [Hardware](#hardware)
- [Lifecycle](#lifecycle)
- [Regions](#regions)
- [Toolbox](#toolbox)
- [Operations](#operations)
- [Permissions](#permissions)

## Create sandboxes

Daytona provides methods to create sandboxes from the dashboard or programmatically.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **[Linux sandbox](#linux-sandboxes)**, **[Windows sandbox](../platform/windows-sandboxes.md)**, **[GPU sandbox](../platform/gpu-sandboxes.md)**, or **[macOS sandbox](./macos-sandboxes.md)**
4. Click **Create**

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

### Linux sandboxes

[Linux sandboxes](./linux-sandboxes.md) are Firecracker microVMs that run their own Linux kernel, and they are the default sandbox type. A Linux sandbox boots from an image or from a snapshot of another Linux sandbox.

### Windows sandboxes

[Windows sandboxes](../platform/windows-sandboxes.md) are virtual machines running Windows Server 2022. A Windows sandbox starts from a prepared base image, or from an image captured from another Windows sandbox. Commands run in PowerShell, and the desktop uses the remote desktop protocol.

### macOS sandboxes

[macOS sandboxes](./macos-sandboxes.md) are virtual machines running macOS on Apple silicon Mac computers. A create request can set the sandbox's cores, memory, and disk, up to the whole Mac. On a model that runs two sandboxes, a sandbox gets half of the Mac's cores and memory by default, so two sandboxes share one Mac.

### GPU sandboxes

[GPU sandboxes](../platform/gpu-sandboxes.md) have one or more dedicated NVIDIA or AMD GPUs attached for GPU acceleration, model inference, training, fine-tuning, and reinforcement learning. A GPU sandbox is ephemeral, and a checkpoint saves its processes, memory, and GPU memory. The checkpoint resumes in a new GPU sandbox.

## Hardware

Hardware is the physical servers, processors, and accelerators that run virtual machines. Each virtual machine gets a share of one host, and the processor of that host decides which compiled programs the virtual machine can run.

### Virtualization

Server processors include instructions for running virtual machines directly on the hardware. A virtual machine monitor uses these instructions to create a guest with its own virtual processors, memory, and devices. The processor rejects any access from a guest to host memory or to another guest's memory.

| **Sandbox**                               | **Host**               | **Runtime**                              |
| ----------------------------------------- | ---------------------- | ---------------------------------------- |
| [**Linux**](./linux-sandboxes.md)     | Linux with KVM         | Firecracker virtual machine              |
| [**Windows**](../platform/windows-sandboxes.md) | Linux with KVM         | Cloud Hypervisor virtual machine         |
| [**macOS**](./macos-sandboxes.md)     | Mac with Apple silicon | Virtualization framework virtual machine |
| [**GPU**](../platform/gpu-sandboxes.md)         | Linux with KVM         | Cloud Hypervisor virtual machine         |

**Linux** exposes the processor's virtualization through the Kernel-based Virtual Machine (KVM). Linux sandboxes run on Firecracker, a virtual machine monitor built to run many small, short-lived virtual machines on one host. Firecracker provides only the devices a server needs: virtual disks, a network card, and a serial console. Each Linux sandbox runs as one Firecracker process on a host, in its own network namespace, with its own virtual processors and memory.

**Windows** sandboxes also use KVM, but Firecracker does not support Windows guests. Windows sandboxes run on Cloud Hypervisor, a virtual machine monitor with a small device model that can start an operating system from firmware. Each Windows sandbox runs as one Cloud Hypervisor process in its own network namespace, with its own virtual processors and memory.

**macOS** sandboxes run on Macs, because Apple's license allows macOS virtual machines only on Apple hardware. Apple silicon includes hardware support for virtual machines, which macOS exposes through Apple's Virtualization framework. Each macOS sandbox runs as its own virtual machine on its Mac, with its own virtual processors, memory, disk, and network card.

**GPU** sandboxes also run on Cloud Hypervisor under KVM, because their GPUs attach to the virtual machine as devices of the host. The GPUs of a running GPU sandbox are its own, and no other sandbox uses them at the same time.

### CPU architectures

CPU architectures are the instruction sets that processors run, and a program compiled for one architecture does not run on another.

| **CPU architecture**  | **Sandbox**                                                                                       |
| --------------------- | ------------------------------------------------------------------------------------------------- |
| **amd64 (x86-64)**    | [Linux](./linux-sandboxes.md#cpu-architectures)                                                  |
| **arm64 (AArch64)**   | [Linux](./linux-sandboxes.md#cpu-architectures), [macOS](./macos-sandboxes.md) on Apple silicon |

### CPU types

[CPU types](./linux-sandboxes.md#cpu-types) are the processor models that hosts are built with. Models of the same architecture run the same programs but differ in speed and in the instructions they support.

| **CPU type**           | **CPU architecture** |
| ---------------------- | -------------------- |
| **AMD Zen 3**          | amd64                |
| **AMD Zen 4**          | amd64                |
| **AMD Zen 5**          | amd64                |
| **AMD Zen 5c**         | amd64                |
| **AWS Graviton3**      | arm64                |
| **AWS Graviton4**      | arm64                |
| **Graviton**           | arm64                |
| **Intel Arrow Lake 1** | amd64                |
| **Intel Arrow Lake 2** | amd64                |

### GPU models

[GPU sandboxes](../platform/gpu-sandboxes.md) have one or more dedicated NVIDIA or AMD GPUs attached for GPU acceleration, model inference, training, fine-tuning, and reinforcement learning.

| **Vendor**  | **GPU models**                                                                                     |
| ----------- | -------------------------------------------------------------------------------------------------- |
| **NVIDIA**  | H100, H200, B200, B300, RTX Pro 6000, RTX 4090, RTX 5090, L40S                                     |
| **AMD**     | Instinct MI355X                                                                                    |

### Mac models

[Mac models](./macos-sandboxes.md#mac-models) are the types of Mac, defined by their chip, memory, and disk. A model decides how much hardware one reservation holds and what it costs.

| **Model**        | **Cores** | **Memory** | **Disk**   | **Sandboxes per Mac**   |
| ---------------- | --------- | ---------- | ---------- | ----------------------- |
| **Apple M4**     | 10        | 16 GiB     | 80 GiB     | 1                       |
| **Apple M4 Pro** | 12        | 24 GiB     | 276 GiB    | Up to 2                 |
| **Apple M4 Pro** | 12        | 48 GiB     | 236 GiB    | Up to 2                 |
| **Apple M5 Pro** | 15        | 24 GiB     | 287 GiB    | Up to 2                 |

### Storage

Storage is the disk space that a virtual machine reads and writes, on a disk of its host or on storage that outlives the virtual machine. Every sandbox writes to a disk of its own that is discarded when the sandbox is deleted, and persistent sandboxes keep that disk across stop and start. [Volumes](./volumes.md) keep files beyond any one sandbox.

| **Storage**                                                   | [**Linux**](./linux-sandboxes.md#volumes) | [**Windows**](../platform/windows-sandboxes.md) | [**macOS**](./macos-sandboxes.md#persistence) | [**GPU**](../platform/gpu-sandboxes.md) |
| ------------------------------------------------------------- | --------- | ----------- | --------- | ------- |
| **Ephemeral disk**                                            | ✓         | ✓           | ✓         | ✓       |
| [**Persistent disk**](./persistence.md#filesystem-persistence) | ✓       | ✓           | ✓         | ✗       |
| [**Disk volumes**](./volumes.md)                             | ✓         | ✗           | ✓         | ✗       |
| [**Bucket volumes**](./volumes.md)                           | ✓         | ✗           | ✗         | ✗       |

### Capacity

Capacity is the hardware that is kept ready to run virtual machines, sold in tiers that differ in price and in whether a virtual machine keeps its hardware until it is deleted. Linux, Windows, and GPU sandboxes run on on-demand capacity unless they are created as preemptible, and macOS sandboxes run on a Mac that one organization reserves for 24 hours.

| **Capacity**                                         | [**Linux**](./linux-sandboxes.md#spot) | [**Windows**](../platform/windows-sandboxes.md) | [**macOS**](./macos-sandboxes.md#reserve-a-mac) | [**GPU**](../platform/gpu-sandboxes.md) |
| ---------------------------------------------------- | --------- | ----------- | --------- | ------- |
| **On-demand**                                        | ✓         | ✓           | ✗         | ✓       |
| [**Preemptible**](./preemption.md#spot-sandboxes)   | ✓         | ✓           | ✗         | ✓       |
| [**Reservation**](./macos-sandboxes.md#reserve-a-mac) | ✗       | ✗           | ✓         | ✗       |

## Lifecycle

A sandbox lifecycle is the set of states that a sandbox moves through from creation to deletion. A sandbox changes state when a user acts on it, or on its own when a timeout elapses. The actions it accepts, and what it keeps across them, depend on its type.

| **Lifecycle**              | [**Linux**](./linux-sandboxes.md#lifecycle) | [**Windows**](../platform/windows-sandboxes.md) | [**macOS**](./macos-sandboxes.md#lifecycle) | [**GPU**](../platform/gpu-sandboxes.md) |
| -------------------------- | --------- | ----------- | --------- | ------- |
| **Stop and start**         | ✓         | ✓           | ✓         | ✗       |
| **Pause and resume**       | ✓         | ✗           | ✓         | ✗       |
| **Fork**                   | ✓         | ✗           | ✓         | ✗       |
| **Delete**                 | ✓         | ✓           | ✓         | ✓       |
| **Filesystem persistence** | ✓         | ✓           | ✓         | ✗       |
| **Memory persistence**     | ✓         | ✗           | ✓         | ✗       |

## Regions

[Regions](./regions.md) are geographic or logical areas in which sandboxes run. Every sandbox runs in a region. A create request can name one, and Daytona places the sandbox on capacity there.

| **Region** | **Multiplier** |
| --- | --- |
| **Earth** | 1.0× |
| `└─` **United States** | 1.15× |
| `   └─` **US East** | 1.75× |
| `      ├─` **Ashburn** | 2.0× |
| `      ├─` **Boston** | 2.0× |
| `      └─` **N. Virginia** | 2.0× |

## Toolbox

A toolbox is the set of services inside a running sandbox that a program outside the sandbox calls to run code and work with files. Each toolbox request goes to the toolbox URL of the sandbox, where a proxy checks the credential and forwards the request to a daemon inside the sandbox.

| **Service**                                              | **Description**                                                                   |
| -------------------------------------------------------- | --------------------------------------------------------------------------------- |
| [**Process execution**](./process-execution.md)         | Runs shell commands and manages long-running processes.                           |
| [**Code execution**](./code-execution.md)               | Runs Python, TypeScript, and JavaScript code through language kernels.            |
| [**File system**](./file-system-operations.md)          | Reads, writes, and manages files and directories.                                 |
| [**Git**](./git-operations.md)                          | Clones repositories and runs Git operations on them.                              |
| [**Pseudo terminal**](./pty.md)                         | Opens interactive pseudo terminal sessions.                                       |
| [**Log streaming**](./log-streaming.md)                 | Streams the output of a process while the process runs.                           |
| [**Computer use**](./computer-use.md)                   | Controls the desktop of the sandbox with the mouse, keyboard, and screenshots.   |

| **URL** | **Description** |
| --- | --- |
| **Toolbox URL** | The toolbox_proxy_url field of the sandbox, which each region sets and which does not follow from the region ID.<br />**Format:** `https://{proxyHost}/toolbox`<br />**Example:** `https://proxy.ash-1.us-east.daytona.app/toolbox` |
| **Sandbox toolbox URL** | The toolbox URL with the sandbox ID appended, which the SDKs and the CLI send every toolbox request to.<br />**Format:** `{toolboxProxyUrl}/{sandboxId}`<br />**Example:** `https://proxy.ash-1.us-east.daytona.app/toolbox/{sandboxId}` |
| **Request URL** | The address of one [Toolbox API](../api/README.md#toolbox-api) endpoint, called with an API key or a [sandbox access token](#create-an-access-token).<br />**Format:** `{toolboxProxyUrl}/{sandboxId}/{path}`<br />**Example:** `https://proxy.ash-1.us-east.daytona.app/toolbox/{sandboxId}/processes` |
| **WebSocket URL** | The request URL with `wss://` in place of `https://`, for streams such as PTY.<br />**Format:** `wss://{proxyHost}/toolbox/{sandboxId}/{path}`<br />**Example:** `wss://proxy.ash-1.us-east.daytona.app/toolbox/{sandboxId}/{path}` |

## Operations

Operations are the reads and updates made on resources that already exist. A list reads a scope page by page, and a get reads one resource by its identifier.

An operation on sandboxes acts on the sandboxes of a single project. It does not change the state of a sandbox or touch anything running inside it.

Use the operations below to find a sandbox and read or update it. To stop, pause, fork, or delete a sandbox, see [lifecycle](#lifecycle). To run commands or work with files in a sandbox, use the [toolbox](#toolbox).

### List sandboxes

List sandboxes to see the sandboxes of a project with their IDs, names, and states. A paginated list returns a large collection in pages, and each page continues where the last one ended.

A list of sandboxes covers one project and returns its sandboxes one page at a time.

Use a list to find a sandbox whose ID you do not know, and [search](#search-sandboxes) to filter by name, state, class, labels, or resources. A list takes a page size and a cursor, and the CLI also takes a region. Where the deployment serves search, the SDKs and the CLI read its index, which covers every region but can miss a sandbox created a moment ago. To read your own writes, use [get](#get-a-sandbox).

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

	page, err := client.List(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	for _, sandbox := range page.Items {
		fmt.Println(sandbox.ID(), sandbox.Name(), sandbox.State())
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cursor` | Continues from a previous page.<br />**Format:** the NextCursor of a previous page |
| `Limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

##### Iterate over all sandboxes

Iterate over all sandboxes to read every sandbox of the project without handling page cursors. Iteration over a paginated list reads one page after another until no page remains.

Iteration over the sandboxes of a project yields the sandboxes of every page in turn, and it ends after the last page, when the server returns no cursor.

Use iteration when a script needs every sandbox of the project rather than one page. The SDK iterators fetch each page as the last one ends, and the CLI `--all` flag follows every page.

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

	for sandbox, err := range client.ListAll(ctx, nil) {
		if err != nil {
			log.Fatal(err)
		}
		fmt.Println(sandbox.ID(), sandbox.Name(), sandbox.State())
	}
}
```

### Search sandboxes

Search sandboxes to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

A search of sandboxes covers the project in every region and reads an eventually consistent central index, not the sandboxes themselves. Deleted sandboxes are left out of the results.

Use a search to find sandboxes by text, or by their state, class, labels, or persistence. Filters combine with AND. A create, update, or delete becomes searchable about 2 to 3 seconds after it is committed, so a sandbox created a moment ago may be missing. To read your own writes, use [get](#get-a-sandbox).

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

	// Free text over name and image, or an exact sandbox id
	page, err := client.Search(ctx, &daytona.SearchSandboxesOptions{Q: "my-sandbox"})
	if err != nil {
		log.Fatal(err)
	}
	for _, sandbox := range page.Items {
		fmt.Println(sandbox.ID(), sandbox.Name(), sandbox.State())
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cursor` | Continues from a previous page.<br />**Format:** the NextCursor of a previous page with the same filters and sort |
| `Limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `Order` | Sets the sort order.<br />**Default:** `daytona.SortOrderDescending`<br />**Value:** `daytona.SortOrderAscending` or `daytona.SortOrderDescending`<br />**Example:** `daytona.SortOrderAscending` |
| `Persistent` | Filters by persistence.<br />**Format:** a pointer to a bool<br />**Value:** `true` for persistent sandboxes, `false` for ephemeral ones |
| `Q` | Matches free text against the name and image, or one sandbox ID exactly.<br />**Example:** `"my-sandbox"` |
| `Sort` | Sets the sort field.<br />**Default:** `daytona.SearchSortCreatedAt`<br />**Value:** `daytona.SearchSortCreatedAt`, `daytona.SearchSortUpdatedAt`, `daytona.SearchSortLastActivityAt`, `daytona.SearchSortName`, `daytona.SearchSortCores`, `daytona.SearchSortMemoryMiB`, or `daytona.SearchSortDiskMiB`<br />**Example:** `daytona.SearchSortName` |
| `States` | Filters by state.<br />**Format:** a non-empty list of states<br />**Value:** `daytona.SandboxStateQueued`, `daytona.SandboxStateCreating`, `daytona.SandboxStateStarting`, `daytona.SandboxStateStarted`, `daytona.SandboxStatePausing`, `daytona.SandboxStatePaused`, `daytona.SandboxStateStopping`, `daytona.SandboxStateStopped`, `daytona.SandboxStateDestroying`, `daytona.SandboxStateDestroyed`, or `daytona.SandboxStateError`<br />**Example:** `[]daytona.SandboxState{daytona.SandboxStateStarted}` |

### Get a sandbox

Get a sandbox by its ID to read its current state, resources, labels, and lifecycle settings. A get reads one resource by its identifier and changes nothing on the server.

A get of a sandbox reads it from the control plane directly, not from the search index, so the result reflects a change as soon as the change is made.

Use a get to read a sandbox right after a change, which [search](#search-sandboxes) can miss for a few seconds. Store the sandbox ID, or the sandbox data as JSON, to get the sandbox again later.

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

	// Fetch the sandbox from the control plane
	sandbox, err := client.Get(ctx, "{sandboxId}", nil)
	if err != nil {
		log.Fatal(err)
	}
	info := sandbox.Info()
	fmt.Println(info.State, info.Resources.CPU, info.Resources.MemoryGiB, info.Resources.DiskGiB)

	// Store the sandbox data as JSON; it carries no URL or credential
	saved := sandbox.ToJSON() // {SandboxID: "...", Name: "...", State: "...", ...}

	// Later, get the sandbox again by its ID
	sandbox, err = client.Get(ctx, saved.SandboxID, nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the sandbox to get.<br />**Required**<br />**Format:** a sandbox ID |
| `ToolboxURL` | Sets the URL that the sandbox sends its toolbox requests and its credential to, in place of the [sandbox toolbox URL](#toolbox). Pass only a URL you control.<br />**Default:** the sandbox toolbox URL<br />**Format:** an HTTP or HTTPS URL without a query or fragment that already holds the sandbox ID, or that holds `{sandboxId}` or `{sandbox_id}` in its path, which the SDK replaces with the sandbox ID<br />**Example:** `"https://proxy.example.com/toolbox/{sandboxId}"` |

> **Notes:**
>
> - **Results:** A macOS sandbox also holds the ID of the Mac reservation it runs on, so the result shows which reservation it uses.

##### Refresh a sandbox

Refresh a sandbox to update a local object with the current data of the sandbox. A refresh replaces the fields that a client holds with the values the server holds now.

A refresh of a sandbox reads it from the control plane and updates the object in place. Until then, the object keeps the fields from the request that returned it, so its state, resources, and labels can be out of date after a change made by another client.

Refresh a sandbox before you act on its state or labels when another client may have changed them. Lifecycle operations such as start and stop refresh the object when they finish.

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

	// Re-read the sandbox from the control plane
	if err := sandbox.Refresh(ctx); err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.State(), sandbox.Info().Labels)
}
```

### Find sandboxes by name

Find sandboxes by name to look them up without their IDs. A name lookup returns every resource whose name matches exactly, because a name, unlike an ID, need not be unique.

The name of a sandbox is the name label it was created with. A sandbox whose labels no longer include the name label drops out of name lookups and of searches that filter on that label. The dashboard matches the start of a name, so it also lists sandboxes with longer names.

Find a sandbox by name to reuse it instead of creating a new one. The result is a list, newest first, and is empty when no sandbox matches. The lookup reads the [search](#search-sandboxes) index, so a sandbox created a moment ago can be missing. The SDKs and the CLI keep the name label when they replace labels, and an API label update without it removes it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the search match mode
3. Select **Name starts with**
4. Enter the sandbox name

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

	// Reuse a named sandbox, or create it when none exists
	found, err := client.FindByName(ctx, "my-sandbox", nil)
	if err != nil {
		log.Fatal(err)
	}
	var sandbox *daytona.Sandbox
	if len(found) > 0 {
		sandbox = found[0]
	} else {
		sandbox, err = client.Create(ctx, "", &daytona.CreateOptions{Name: "my-sandbox"})
		if err != nil {
			log.Fatal(err)
		}
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Matches the sandbox name exactly.<br />**Required**<br />**Example:** `"my-sandbox"` |
| `Region` | Sets the region whose API endpoint the lookup goes through.<br />**Default:** the default region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization, or `"local"` for the default region |

### Create an access token

Create an access token to give a person or program limited access to one sandbox. An access token is a short-lived credential that grants a fixed set of operations on one resource.

An access token of a sandbox works only for that sandbox, and only for the operations and private preview ports it grants. It lasts until it expires and cannot be refreshed or revoked. A client that holds it cannot use it to create other credentials.

Create an access token for a collaborator, CI job, or browser instead of a project API key. The token lasts one hour by default and at most 24 hours. Create a new one when it expires.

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

	// Grant file system and SSH access for 15 minutes
	token, err := sandbox.CreateAccessToken(ctx, &daytona.CreateAccessTokenOptions{
		Operations: []string{"toolbox:fs", "ssh"},
		TTL:        15 * time.Minute,
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(token.AccessToken, token.ExpiresAt)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Operations` | Sets the operations that the token grants.<br />**Default:** every operation that the API key can grant<br />**Value:** any of `toolbox`, `toolbox:exec`, `toolbox:fs`, `toolbox:git`, `desktop`, `ssh`, `sandbox:stop`, `sandbox:pause`, and `sandbox:delete`, or `[]string{}` for preview ports only<br />**Example:** `[]string{"toolbox:fs", "ssh"}` |
| `Ports` | Sets the private preview ports that the token can reach.<br />**Default:** all ports<br />**Maximum:** 128 ports<br />**Format:** ports from `1` to `65535`, except the sandbox daemon ports 2280, 2281, and 22220<br />**Value:** `[]int{}` for no ports<br />**Example:** `[]int{3000}` |
| `TTL` | Sets the token lifetime.<br />**Default:** `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a whole number of seconds |

### Label sandboxes

Label sandboxes to group them and find them again. Labels are key-value pairs that describe a resource, such as the team, environment, or run it belongs to.

The labels of a sandbox are stored with it as one set. A label update replaces the whole set, and it removes any label that is left out of the new label set.

Label sandboxes to filter them by key and value when you [search](#search-sandboxes). A sandbox holds at most 100 labels, and each key and each value holds at most 512 bytes.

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

	// Replace the full label set
	labels, err := sandbox.SetLabels(ctx, map[string]string{"team": "research"})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(labels)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `labels` | Replaces the labels of the sandbox, except the name label when the new set omits it.<br />**Required**<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each<br />**Value:** `nil` for no labels other than the name label<br />**Example:** `map[string]string{"team": "research"}` |

### Metrics

Metrics are measurements of how much CPU, memory, and disk is in use at one moment. They show whether a sandbox has spare capacity or is close to its limits.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Metrics** tab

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

	metrics, err := sandbox.Metrics(ctx)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(metrics.CPUUtilization, metrics.MemoryUsageBytes, metrics.DiskUsageBytes)
}
```

## Permissions

Sandboxes are scoped to a project. An API key reaches only its own project's sandboxes. Three sandbox permissions govern access, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

| **Permission**         | **Grants**                                                                                                                              |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| **`read:sandboxes`**   | List, search, and get sandboxes, and read their logs, usage, and exposed ports                                                          |
| **`write:sandboxes`**  | Create, start, stop, pause, resume, fork, and label sandboxes, change their lifecycle policy, create access tokens, and use the toolbox |
| **`delete:sandboxes`** | Delete sandboxes                                                                                                                        |
