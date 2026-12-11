# Sandboxes

Compute for autonomous agents in isolated virtual machines.

A sandbox is a hardware-isolated virtual machine with its own kernel, filesystem, network stack, and allocated CPU cores, RAM, and disk, with isolation enforced by the hypervisor.

Sandboxes run as [Linux](#linux-sandboxes), [Windows](#windows-sandboxes), [macOS](#macos-sandboxes), or [GPU](#gpu-sandboxes)-accelerated virtual machines. Every sandbox moves through a lifecycle of several states and transitions. A running sandbox exposes a toolbox for code, command, and process execution, sessions, file system, git operations, computer use, and log streaming.

Use sandboxes to run code written by an agent, or to spin up thousands of identical sandboxes for evaluation and reinforcement learning. Choose the sandbox type by the operating system and hardware that the code needs.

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

Create sandboxes to get isolated virtual machines that run code. A create reserves resources on a host for a new sandbox and boots it from an image.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **[Linux sandbox](#linux-sandboxes)**, **[Windows sandbox](./windows-sandboxes.md)**, **[GPU sandbox](./gpu-sandboxes.md)**, or **[macOS sandbox](../python-sdk/macos-sandboxes.md)**
4. Click **Create**

### Linux sandboxes

[Linux sandboxes](../python-sdk/linux-sandboxes.md) are Linux virtual machines (VMs) that each run their own Linux kernel, with their own files and a fixed share of the hardware of their host. A Linux sandbox boots from an image or from a snapshot of another Linux sandbox.

### Windows sandboxes

[Windows sandboxes](./windows-sandboxes.md) are Windows virtual machines (VMs) that each run their own Windows operating system, with their own files and a fixed share of the hardware of their host. Each one runs Windows Server 2022 and boots from a read-only Windows base image or from an image captured from another Windows sandbox.

### macOS sandboxes

[macOS sandboxes](../python-sdk/macos-sandboxes.md) are macOS virtual machines (VMs) that run on dedicated Apple silicon. A create request can set the sandbox's cores, memory, and disk, up to the whole Mac. On a model that runs two sandboxes, a sandbox gets half of the Mac's cores and memory by default, so two sandboxes share one Mac.

### GPU sandboxes

[GPU sandboxes](./gpu-sandboxes.md) are Linux sandboxes with one or more dedicated GPUs attached for GPU acceleration. They let an agent or a program train and run models without owning or managing a GPU server.

## Hardware

Hardware is the physical servers, processors, and accelerators that run sandboxes. Each sandbox gets a share of one host, and the processor of that host decides which compiled programs run natively in the sandbox.

### Virtualization

Virtualization is the running of virtual machines directly on server processors, which include instructions for it. A virtual machine monitor uses these instructions to give each guest its own virtual processors, memory, and devices.

| **Sandbox**                               | **Host**               | **Runtime**                              |
| ----------------------------------------- | ---------------------- | ---------------------------------------- |
| [**Linux**](../python-sdk/linux-sandboxes.md)     | Linux with KVM         | Firecracker virtual machine              |
| [**Windows**](./windows-sandboxes.md) | Linux with KVM         | QEMU virtual machine                     |
| [**macOS**](../python-sdk/macos-sandboxes.md)     | Mac with Apple silicon | Virtualization framework virtual machine |
| [**GPU**](./gpu-sandboxes.md)         | Linux with KVM         | QEMU virtual machine                     |

**Linux** sandboxes run on Firecracker, a virtual machine monitor built to run many small, short-lived virtual machines on one host. Linux exposes the processor's virtualization through the Kernel-based Virtual Machine (KVM). Firecracker provides only the devices a server needs: virtual disks, a network card, and a serial console. Each Linux sandbox runs as a Firecracker microVM on a host that it shares with other sandboxes, in its own network namespace, with its own virtual processors and memory.

**Windows** sandboxes run on QEMU, a virtual machine monitor with a full device model that can start an operating system from firmware. They also use KVM, but Firecracker does not support Windows guests. Each Windows sandbox runs as one QEMU process in its own network namespace, with its own virtual processors and memory.

**macOS** sandboxes run on Apple's Virtualization framework, on Macs with Apple silicon. Apple silicon includes hardware support for virtual machines, which macOS exposes through the framework. Each macOS sandbox runs as its own virtual machine on its Mac, with its own virtual processors, memory, disk, and network card.

**GPU** sandboxes run on QEMU under KVM, because their GPUs attach to the virtual machine as devices of the host. The GPUs of a GPU sandbox are dedicated devices of its host, reserved for that one sandbox while it runs.

### CPU architectures

[CPU architectures](../python-sdk/linux-sandboxes.md#cpu-architectures) are the instruction sets that processors run, and a program compiled for one architecture does not run natively in a sandbox of another, only through slower emulation. A sandbox has the architecture of the processor of its host.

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

Capacity is the hardware that is kept ready to run sandboxes, sold in tiers that differ in price and in whether a sandbox keeps its hardware until it is deleted. It is measured in the resources that the hardware can give to sandboxes.

| **Capacity**                                         | [**Linux**](../python-sdk/preemption.md#spot-sandboxes) | [**Windows**](./windows-sandboxes.md) | [**macOS**](../python-sdk/macos-sandboxes.md#reserve-a-mac) | [**GPU**](./gpu-sandboxes.md) |
| ---------------------------------------------------- | --------- | ----------- | --------- | ------- |
| **On-demand**                                        | ✓         | ✓           | ✗         | ✓       |
| [**Preemptible**](../python-sdk/preemption.md#spot-sandboxes)   | ✓         | ✓           | ✗         | ✗       |
| [**Reservation**](../python-sdk/macos-sandboxes.md#reserve-a-mac) | ✗       | ✗           | ✓         | ✗       |

**On-demand** capacity is hardware held for the sandboxes placed on it, so an on-demand sandbox keeps its resources until it is deleted. It is the capacity of every Linux, Windows, and GPU sandbox that does not ask for another, and it is billed per second while the sandbox runs. A create lands on it whenever a host in the region has room.

**Preemptible** capacity, known as spot capacity, is spare hardware sold at a lower price that the platform takes back from a running sandbox when on-demand sandboxes need it. A spot sandbox is reclaimed without warning, and newer spot sandboxes go before older ones. The capacity is chosen when the sandbox is created and never changes.

**Reservation** capacity is the exclusive use of a whole Mac by one organization for a fixed period, so no other workload competes for it. A reservation is paid per 24-hour period when each period starts, whether sandboxes run on the Mac or not, and it can renew on its own. macOS sandboxes run only on reserved Macs, and a create can buy the reservation it needs.

### GPU models

GPU models are the types of GPU, defined by their chip and memory. A model decides how fast a sandbox runs GPU work, such as training and inference, and how large a model fits in its memory.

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

Operating systems are the software that manages the processor, memory, files, and devices of a sandbox, and provides the services that programs run on. The guest is the operating system that runs inside a sandbox, as opposed to the operating system of the host.

| **Sandbox**                            | **Operating system** |
| -------------------------------------- | -------------------- |
| [**Linux**](../python-sdk/linux-sandboxes.md)     | Linux                |
| [**Windows**](./windows-sandboxes.md) | Windows Server 2022  |
| [**macOS**](../python-sdk/macos-sandboxes.md)     | macOS                |
| [**GPU**](./gpu-sandboxes.md)         | Linux                |

### Kernel

A kernel is the core of an operating system, which manages the processor, memory, and devices, and which every program calls for files, processes, and network access. A program that needs a kernel feature runs only on a kernel that was built with that feature.

| **Sandbox**                            | **Kernel**                   |
| -------------------------------------- | ---------------------------- |
| [**Linux**](../python-sdk/linux-sandboxes.md)     | Linux 6.18                   |
| [**Windows**](./windows-sandboxes.md) | Windows NT, build 20348      |
| [**macOS**](../python-sdk/macos-sandboxes.md)     | XNU, Darwin 25               |

**Linux** sandboxes run a Linux kernel of the 6.18 long-term series that belongs to each sandbox alone, and every Linux sandbox has the same one, whichever image it starts from. It runs containers and firewalls inside a sandbox without a virtual machine of their own. Nested virtual machines do not run, because the kernel gets no hardware virtualization from the host.

**Windows** sandboxes run the Windows NT kernel of Windows Server 2022, the same kernel that Windows Server runs on a physical server. Programs built for Windows Server 2022 run on it unchanged. Every Windows sandbox starts with the kernel of the Windows base image, and an image captured from a Windows sandbox keeps the kernel it had.

**macOS** sandboxes run XNU, the kernel of macOS, which macOS 26 ships as Darwin 25. It runs as a guest of Apple's Virtualization framework on Apple silicon, so programs built for macOS on Apple silicon run on it unchanged. Every macOS sandbox starts with the kernel of the macOS base image.

### Desktop

A desktop is the graphical interface of an operating system, operated with a mouse and keyboard. Remote desktop protocols, such as VNC, show the desktop of a sandbox on another screen and pass input back to it.

| **Sandbox**                            | **Desktop**             |
| -------------------------------------- | ----------------------- |
| [**Linux**](../python-sdk/linux-sandboxes.md)     | [VNC](../python-sdk/vnc-access.md) |
| [**Windows**](./windows-sandboxes.md) | Remote desktop (RDP)    |
| [**macOS**](../python-sdk/macos-sandboxes.md)     | VNC                     |
| [**GPU**](./gpu-sandboxes.md)         |                         |

### Base images

Base images are general-purpose images that combine an operating system with the language runtimes and command-line tools that programs call most often. One shared base gives every sandbox started from it the same tools.

| **Base image**                             | **Contents**                                                                  |
| ------------------------------------------ | ----------------------------------------------------------------------------- |
| [**Linux**](../python-sdk/images.md#linux-base-image) | Debian 13, Python 3.12, curl, jq, ripgrep, tmux, and other command-line tools |
| [**Windows**](../python-sdk/images.md#windows-images) | Windows Server 2022                                                           |
| [**macOS**](../python-sdk/images.md#macos-images)     | macOS 26.6.2, Xcode 26.6, Homebrew, and Python 3.14                           |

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

Storage is the disk space that a virtual machine reads and writes, on a disk of its host or on storage that outlives the virtual machine. A disk on the host belongs to one virtual machine, while network storage can keep files beyond any one virtual machine and be shared between them.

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
| `├─` **United States** | 1.15× |
| `│  └─` **US East** | 1.75× |
| `│     ├─` **Ashburn** | 2.0× |
| `│     ├─` **Boston** | 2.0× |
| `│     ├─` **N. Virginia** | 2.0× |
| `│     └─` **N. Virginia 2** | 2.0× |
| `└─` **Europe** | 1.15× |
| `   └─` **EU Central** | 1.75× |
| `      └─` **Frankfurt** | 2.0× |

## Network

[Network limits](../python-sdk/network-limits.md) are rules that decide which network destinations a sandbox can reach. They are enforced outside the sandbox, so untrusted code inside it cannot lift them.

| **Network** | [**Linux**](../python-sdk/linux-sandboxes.md) | [**Windows**](./windows-sandboxes.md) | [**macOS**](../python-sdk/macos-sandboxes.md) | [**GPU**](./gpu-sandboxes.md) |
| --- | --- | --- | --- | --- |
| [**Block all egress**](../python-sdk/network-limits.md#block-all-egress) | ✓ | ✓ | ✓ | ✓ |
| [**Allow IPv4 ranges**](../python-sdk/network-limits.md#allow-ipv4-ranges) | ✓ | ✓ | ✓ | ✓ |
| [**Allow domains**](../python-sdk/network-limits.md#allow-domains) | ✓ | ✓ | ✓ | ✓ |
| [**Outbound proxy**](../python-sdk/network-limits.md#route-egress-through-a-proxy) | ✓ | ✓ | ✗ | ✓ |

## Toolbox

A toolbox is the set of services inside a running sandbox that a program outside the sandbox calls to run code and work with files. A proxy in front of the sandbox checks the credential of each request before a daemon inside the sandbox handles it.

| **Service**                                              | **Description**                                                                   |
| -------------------------------------------------------- | --------------------------------------------------------------------------------- |
| [**Code execution**](../python-sdk/code-execution.md)               | Runs Python, TypeScript, and JavaScript code through language kernels.            |
| [**Process execution**](../python-sdk/process-execution.md)         | Runs shell commands and manages long-running processes.                           |
| [**Computer use**](../python-sdk/computer-use.md)                   | Controls the desktop of the sandbox with the mouse, keyboard, and screenshots.   |
| [**File system**](../python-sdk/file-system-operations.md)          | Reads, writes, and manages files and directories.                                 |
| [**Git**](../python-sdk/git-operations.md)                          | Clones repositories and runs Git operations on them.                              |
| [**Pseudo terminal**](../python-sdk/pty.md)                         | Opens interactive pseudo terminal sessions.                                       |
| [**Log streaming**](../python-sdk/log-streaming.md)                 | Gives an application the output of a process while it still runs.               |

| **URL** | **Description** |
| --- | --- |
| **Toolbox URL** | The toolbox_proxy_url field of the sandbox, which each region sets and which does not follow from the region ID.<br />**Format:** `https://{proxyHost}/toolbox` |
| **Sandbox toolbox URL** | The toolbox URL with the sandbox ID appended, which the SDKs and the CLI send every toolbox request to.<br />**Format:** `{toolboxProxyUrl}/{sandboxId}` |
| **Request URL** | The address of one [Toolbox API](../api/README.md#toolbox-api) endpoint, called with an API key or a [sandbox access token](../python-sdk/operations.md#create-an-access-token).<br />**Format:** `{toolboxProxyUrl}/{sandboxId}/{path}` |
| **WebSocket URL** | The request URL with `wss://` in place of `https://`, for streams such as PTY.<br />**Format:** `wss://{proxyHost}/toolbox/{sandboxId}/{path}` |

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
| [**Filesystem persistence**](../python-sdk/persistence.md#filesystem-persistence) | ✓ | ✓ | ✓ | ✗ |
| [**Memory persistence**](../python-sdk/persistence.md#memory-persistence) | ✓ | ✗ | ✓ | ✗ |
