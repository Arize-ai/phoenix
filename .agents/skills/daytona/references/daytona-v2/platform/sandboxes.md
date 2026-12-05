# Sandboxes

Isolated virtual machines for autonomous agents, code execution, and model training.

A sandbox is a hardware-isolated virtual machine with its own kernel, filesystem, network stack, and allocated CPU cores, RAM, and disk, with isolation enforced by the hypervisor.

Sandboxes run as [Linux](#linux-sandboxes), [Windows](#windows-sandboxes), [macOS](#macos-sandboxes), or [GPU](#gpu-sandboxes)-accelerated virtual machines. Every sandbox moves through a lifecycle of several states and transitions. A running sandbox exposes a toolbox for code, command, and process execution, sessions, file system, git operations, computer use, and log streaming.

Use sandboxes to run code written by an agent, or to spin up thousands of identical sandboxes for evaluation and reinforcement learning workflows.

| **Concept**     | **Description**                                                      |
| --------------- | -------------------------------------------------------------------- |
| **Sandbox**     | An isolated, dedicated virtual machine.                              |
| **Image**       | The packaged filesystem that a sandbox boots from.                   |
| **Resources**   | The CPU, memory, and disk allocated to a sandbox.                    |
| **Lifecycle**   | The states a sandbox can be in and the transitions between them.     |
| **Ephemeral**   | A sandbox whose filesystem is discarded when the sandbox is deleted. |
| **Persistence** | Keeping the disk of a sandbox across stop and start.                 |
| **Toolbox**     | The set of operations that run inside a sandbox.                     |

## Contents

- [Create sandboxes](#create-sandboxes)
- [Hardware](#hardware)
- [Software](#software)
- [Resources](#resources)
- [Regions](#regions)
- [Network](#network)
- [Toolbox](#toolbox)
- [Lifecycle](#lifecycle)
- [Persistence](#persistence)

## Create sandboxes

Daytona provides methods to create sandboxes from the dashboard or programmatically. The page of each sandbox type below shows its create code.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **[Linux sandbox](#linux-sandboxes)**, **[Windows sandbox](./windows-sandboxes.md)**, **[GPU sandbox](./gpu-sandboxes.md)**, or **[macOS sandbox](../python-sdk/macos-sandboxes.md)**
4. Click **Create**

### Linux sandboxes

[Linux sandboxes](../python-sdk/linux-sandboxes.md) are virtual machines that run their own Linux kernel, kept apart from the host and from each other by a hypervisor. A Linux sandbox boots from an image or from a snapshot of another Linux sandbox.

### Windows sandboxes

[Windows sandboxes](./windows-sandboxes.md) are virtual machines running Windows Server 2022. A Windows sandbox starts from a prepared base image, or from an image captured from another Windows sandbox. Commands run in PowerShell, and the desktop uses the remote desktop protocol.

### macOS sandboxes

[macOS sandboxes](../python-sdk/macos-sandboxes.md) are virtual machines running macOS on Apple silicon Mac computers. A create request can set the sandbox's cores, memory, and disk, up to the whole Mac. On a model that runs two sandboxes, a sandbox gets half of the Mac's cores and memory by default, so two sandboxes share one Mac.

### GPU sandboxes

[GPU sandboxes](./gpu-sandboxes.md) have one or more dedicated NVIDIA or AMD GPUs attached for GPU acceleration, model inference, training, fine-tuning, and reinforcement learning. A GPU sandbox is ephemeral, and a checkpoint saves its processes, memory, and GPU memory. The checkpoint resumes in a new GPU sandbox.

## Hardware

Hardware is the physical servers, processors, and accelerators that run sandboxes. Each sandbox gets a share of one host, and the processor of that host decides which compiled programs run natively in the sandbox.

### Virtualization

Server processors include instructions for running sandboxes as virtual machines directly on the hardware. A virtual machine monitor uses these instructions to create each sandbox as a guest with its own virtual processors, memory, and devices. The monitor maps the memory of each guest and the processor enforces that map, so a sandbox cannot reach host memory or another sandbox.

| **Sandbox**                               | **Host**               | **Runtime**                              |
| ----------------------------------------- | ---------------------- | ---------------------------------------- |
| [**Linux**](../python-sdk/linux-sandboxes.md)     | Linux with KVM         | Firecracker virtual machine              |
| [**Windows**](./windows-sandboxes.md) | Linux with KVM         | QEMU virtual machine                     |
| [**macOS**](../python-sdk/macos-sandboxes.md)     | Mac with Apple silicon | Virtualization framework virtual machine |
| [**GPU**](./gpu-sandboxes.md)         | Linux with KVM         | QEMU virtual machine                     |

**Linux** exposes the processor's virtualization through the Kernel-based Virtual Machine (KVM). Linux sandboxes run on Firecracker, a virtual machine monitor built to run many small, short-lived virtual machines on one host. Firecracker provides only the devices a server needs: virtual disks, a network card, and a serial console. Each Linux sandbox runs as one Firecracker process on a host, in its own network namespace, with its own virtual processors and memory.

**Windows** sandboxes also use KVM, but Firecracker does not support Windows guests. Windows sandboxes run on QEMU, a virtual machine monitor with a full device model that can start an operating system from firmware. Each Windows sandbox runs as one QEMU process in its own network namespace, with its own virtual processors and memory.

**macOS** sandboxes run on Macs, because Apple's license allows macOS virtual machines only on Apple hardware. Apple silicon includes hardware support for virtual machines, which macOS exposes through Apple's Virtualization framework. Each macOS sandbox runs as its own virtual machine on its Mac, with its own virtual processors, memory, disk, and network card.

**GPU** sandboxes also run on QEMU under KVM, because their GPUs attach to the virtual machine as devices of the host. The GPUs of a running GPU sandbox are its own, and no other sandbox uses them at the same time.

### CPU architectures

CPU architectures are the instruction sets that processors run, and a program compiled for one architecture does not run natively in a sandbox of another, only through slower emulation. A sandbox has the architecture of the processor of its host.

| **CPU architecture** | **Instruction set** |
| -------------------- | ------------------- |
| **amd64**            | x86-64              |
| **arm64**            | AArch64             |

### CPU types

[CPU types](../python-sdk/linux-sandboxes.md#cpu-types) are the processor models that the hosts of sandboxes are built with. Models of the same architecture run the same base instructions but differ in speed and in optional instructions, which some programs need.

| **CPU type**              | **CPU architecture** |
| ------------------------- | -------------------- |
| **AMD Zen 3**             | amd64                |
| **AMD Zen 4**             | amd64                |
| **AMD Zen 5**             | amd64                |
| **AMD Zen 5c**            | amd64                |
| **AWS Graviton3**         | arm64                |
| **AWS Graviton4**         | arm64                |
| **Graviton**              | arm64                |
| **Intel Emerald Rapids**  | amd64                |
| **Intel Granite Rapids**  | amd64                |
| **Intel Ice Lake**        | amd64                |
| **Intel Sapphire Rapids** | amd64                |

### Capacity

Capacity is the hardware that is kept ready to run sandboxes, sold in tiers that differ in price and in whether a sandbox keeps its hardware until it is deleted.

| **Capacity**                                         | [**Linux**](../python-sdk/preemption.md#spot-sandboxes) | [**Windows**](./windows-sandboxes.md) | [**macOS**](../python-sdk/macos-sandboxes.md#reserve-a-mac) | [**GPU**](./gpu-sandboxes.md) |
| ---------------------------------------------------- | --------- | ----------- | --------- | ------- |
| **On-demand**                                        | ✓         | ✓           | ✗         | ✓       |
| [**Preemptible**](../python-sdk/preemption.md#spot-sandboxes)   | ✓         | ✓           | ✗         | ✗       |
| [**Reservation**](../python-sdk/macos-sandboxes.md#reserve-a-mac) | ✗       | ✗           | ✓         | ✗       |

### GPU models

[GPU models](./gpu-sandboxes.md) are the types of GPU, defined by their chip and memory. A model decides how fast a sandbox runs GPU work, such as training and inference, and how large a model fits in its memory.

| **Vendor**  | **GPU models**                                                                                     |
| ----------- | -------------------------------------------------------------------------------------------------- |
| **NVIDIA**  | H100, H200, B200, B300, RTX Pro 6000, RTX 4090, RTX 5090, L40S                                     |
| **AMD**     | Instinct MI355X                                                                                    |

### Mac models

[Mac models](../python-sdk/macos-sandboxes.md#mac-models) are the types of Mac, defined by their chip, memory, and disk. A model decides how much hardware a Mac offers to the sandboxes that run on it.

| **Model**        | **CPU cores** | **Memory** | **Disk**   |
| ---------------- | --------- | ---------- | ---------- |
| **Apple M4**     | 10        | 16 GiB     | 80 GiB     |
| **Apple M4 Pro** | 12        | 24 GiB     | 276 GiB    |
| **Apple M4 Pro** | 12        | 48 GiB     | 236 GiB    |
| **Apple M5 Pro** | 15        | 24 GiB     | 287 GiB    |

## Software

Software is the programs that run in a sandbox, from the operating system that manages it to the tools and applications on top. A sandbox has its own software, apart from the software of its host.

### Operating systems

Operating systems are the software that manages the processor, memory, files, and devices of a sandbox, and provides the services that programs run on. A sandbox has its own operating system, called the guest, apart from the operating system of its host.

| **Sandbox**                            | **Operating system** |
| -------------------------------------- | -------------------- |
| [**Linux**](../python-sdk/linux-sandboxes.md)     | Linux                |
| [**Windows**](./windows-sandboxes.md) | Windows Server 2022  |
| [**macOS**](../python-sdk/macos-sandboxes.md)     | macOS                |
| [**GPU**](./gpu-sandboxes.md)         | Linux                |

### Base images

[Base images](../python-sdk/images.md#linux-base-image) are general-purpose images that combine an operating system with the language runtimes and command-line tools that programs call most often. One shared base gives every sandbox started from it the same tools.

| **Base image**                             | **Contents**                                                                  |
| ------------------------------------------ | ----------------------------------------------------------------------------- |
| [**Linux**](../python-sdk/images.md#linux-base-image) | Debian 13, Python 3.12, curl, jq, ripgrep, tmux, and other command-line tools |
| [**Windows**](../python-sdk/images.md#windows-images) | Windows Server 2022                                                           |
| [**macOS**](../python-sdk/images.md#macos-images)     | macOS 26.6.2, Xcode 26.6, Homebrew, and Python 3.14                           |

### Desktop

A desktop is the graphical interface of an operating system, operated with a mouse and keyboard. Remote desktop protocols, such as VNC, show the desktop of a sandbox on another screen and pass input back to it.

| **Sandbox**                            | **Desktop**             |
| -------------------------------------- | ----------------------- |
| [**Linux**](../python-sdk/linux-sandboxes.md)     | [VNC](../python-sdk/vnc-access.md) |
| [**Windows**](./windows-sandboxes.md) | Remote desktop (RDP)    |
| [**macOS**](../python-sdk/macos-sandboxes.md)     | VNC                     |
| [**GPU**](./gpu-sandboxes.md)         |                         |

## Resources

Resources are the processor cores, memory, and disk space that a sandbox reserves to run code. A host sets these resources aside for each sandbox, so that the sandboxes on one host do not take them from each other.

### CPU cores

A CPU core is one processing unit of a processor, which runs its own stream of instructions. With simultaneous multithreading, a core runs two threads at once, and a virtual machine sees each thread as a virtual CPU, or vCPU. Cloud platforms size and bill virtual machines in cores or in vCPUs.

| **Sandbox**                                   | **vCPUs per core**                                    |
| --------------------------------------------- | ----------------------------------------------------- |
| [**Linux**](../python-sdk/linux-sandboxes.md#cpu-cores)  | 2 where SMT is available and enabled, and 1 otherwise |
| [**macOS**](../python-sdk/macos-sandboxes.md#cpu-cores)  | 1, a CPU core of the Mac                              |

### Memory

Memory is the working storage that a processor reads and writes while programs run, and its contents are lost when the machine stops. A virtual machine gets a share of the memory of its host, which its guest sees as its own physical memory. Cloud platforms size and bill virtual machines in gibibytes of memory.

| **Sandbox**                                   | **Memory**                                                        |
| --------------------------------------------- | ----------------------------------------------------------------- |
| [**Linux**](../python-sdk/linux-sandboxes.md#memory)     | A guarantee that is reserved, with a limit it can grow to on demand |
| [**macOS**](../python-sdk/macos-sandboxes.md#memory)     | A fixed share of the memory of its Mac, set when it is created    |

### Storage

Storage is the disk space that a virtual machine reads and writes, on a disk of its host or on storage that outlives the virtual machine. Every sandbox writes to a disk of its own that is discarded when the sandbox is deleted, and persistent sandboxes keep that disk across stop and start. [Volumes](../python-sdk/volumes.md) keep files beyond any one sandbox.

| **Storage**                                                   | [**Linux**](../python-sdk/linux-sandboxes.md#storage) | [**Windows**](./windows-sandboxes.md) | [**macOS**](../python-sdk/macos-sandboxes.md#storage) | [**GPU**](./gpu-sandboxes.md) |
| ------------------------------------------------------------- | --------- | ----------- | --------- | ------- |
| **Ephemeral disk**                                            | ✓         | ✓           | ✓         | ✓       |
| [**Persistent disk**](../python-sdk/persistence.md#filesystem-persistence) | ✓       | ✓           | ✓         | ✗       |
| [**Disk volumes**](../python-sdk/volumes.md)                             | ✓         | ✗           | ✓         | ✗       |
| [**Bucket volumes**](../python-sdk/volumes.md)                           | ✓         | ✗           | ✗         | ✗       |

## Regions

[Regions](../python-sdk/regions.md) are geographic or logical areas in which sandboxes run. Every sandbox runs in a region. A create request can name one, and Daytona places the sandbox on capacity there.

| **Region** | **Multiplier** |
| --- | --- |
| **Earth** | 1.0× |
| `└─` **United States** | 1.15× |
| `   └─` **US East** | 1.75× |
| `      ├─` **Ashburn** | 2.0× |
| `      ├─` **Boston** | 2.0× |
| `      └─` **N. Virginia** | 2.0× |

## Network

[Network limits](../python-sdk/network-limits.md) are rules that decide which network destinations a sandbox can reach. They are enforced outside the sandbox, so untrusted code inside it cannot lift them.

## Toolbox

A toolbox is the set of services inside a running sandbox that a program outside the sandbox calls to run code and work with files. Each toolbox request goes to the toolbox URL of the sandbox, where a proxy checks the credential and forwards the request to a daemon inside the sandbox.

| **Service**                                              | **Description**                                                                   |
| -------------------------------------------------------- | --------------------------------------------------------------------------------- |
| [**Code execution**](../python-sdk/code-execution.md)               | Runs Python, TypeScript, and JavaScript code through language kernels.            |
| [**Process execution**](../python-sdk/process-execution.md)         | Runs shell commands and manages long-running processes.                           |
| [**Computer use**](../python-sdk/computer-use.md)                   | Controls the desktop of the sandbox with the mouse, keyboard, and screenshots.   |
| [**File system**](../python-sdk/file-system-operations.md)          | Reads, writes, and manages files and directories.                                 |
| [**Git**](../python-sdk/git-operations.md)                          | Clones repositories and runs Git operations on them.                              |
| [**Pseudo terminal**](../python-sdk/pty.md)                         | Opens interactive pseudo terminal sessions.                                       |
| [**Log streaming**](../python-sdk/log-streaming.md)                 | Streams the output of a process while the process runs.                           |

| **URL** | **Description** |
| --- | --- |
| **Toolbox URL** | The toolbox_proxy_url field of the sandbox, which each region sets and which does not follow from the region ID.<br />**Format:** `https://{proxyHost}/toolbox`<br />**Example:** `https://proxy.ash-1.us-east.daytona.app/toolbox` |
| **Sandbox toolbox URL** | The toolbox URL with the sandbox ID appended, which the SDKs and the CLI send every toolbox request to.<br />**Format:** `{toolboxProxyUrl}/{sandboxId}`<br />**Example:** `https://proxy.ash-1.us-east.daytona.app/toolbox/{sandboxId}` |
| **Request URL** | The address of one [Toolbox API](../api/README.md#toolbox-api) endpoint, called with an API key or a [sandbox access token](../python-sdk/operations.md#create-an-access-token).<br />**Format:** `{toolboxProxyUrl}/{sandboxId}/{path}`<br />**Example:** `https://proxy.ash-1.us-east.daytona.app/toolbox/{sandboxId}/processes` |
| **WebSocket URL** | The request URL with `wss://` in place of `https://`, for streams such as PTY.<br />**Format:** `wss://{proxyHost}/toolbox/{sandboxId}/{path}`<br />**Example:** `wss://proxy.ash-1.us-east.daytona.app/toolbox/{sandboxId}/{path}` |

## Lifecycle

A [sandbox lifecycle](../python-sdk/lifecycle.md) is the set of states that a sandbox moves through from creation to deletion. A sandbox changes state when a user acts on it, or on its own when a timeout elapses. The actions it accepts, and what it keeps across them, depend on its type.

| **Lifecycle**              | [**Linux**](../python-sdk/linux-sandboxes.md) | [**Windows**](./windows-sandboxes.md) | [**macOS**](../python-sdk/macos-sandboxes.md) | [**GPU**](./gpu-sandboxes.md) |
| -------------------------- | --------- | ----------- | --------- | ------- |
| [**Stop and start**](../python-sdk/lifecycle.md#stop--start) | ✓         | ✓           | ✓         | ✗       |
| [**Pause and resume**](../python-sdk/lifecycle.md#pause--resume) | ✓         | ✗           | ✓         | ✗       |
| [**Fork**](../python-sdk/lifecycle.md#fork) | ✓         | ✗           | ✓         | ✗       |
| [**Delete**](../python-sdk/lifecycle.md#delete) | ✓         | ✓           | ✓         | ✓       |
| [**Spot (Preemption)**](../python-sdk/preemption.md) | ✓ | ✓ | ✗ | ✗ |

## Persistence

[Persistence](../python-sdk/persistence.md) is how long the state of a sandbox lasts: the files on its disk, and the processes and data in its memory. State that persists outlives the events that would otherwise discard it.

| **Persistence** | [**Linux**](../python-sdk/linux-sandboxes.md) | [**Windows**](./windows-sandboxes.md) | [**macOS**](../python-sdk/macos-sandboxes.md) | [**GPU**](./gpu-sandboxes.md) |
| --- | --- | --- | --- | --- |
| [**Ephemeral**](../python-sdk/persistence.md#ephemeral-sandboxes) | ✓ | ✓ | ✓ | ✓ |
| [**Persistent**](../python-sdk/persistence.md#persistent-sandboxes) | ✓ | ✓ | ✓ | ✗ |
| **Filesystem persistence** | ✓ | ✓ | ✓ | ✗ |
| **Memory persistence** | ✓ | ✗ | ✓ | ✗ |
