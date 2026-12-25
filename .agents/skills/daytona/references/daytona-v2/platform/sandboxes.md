# Sandboxes

Compute for autonomous agents in isolated virtual machines.

A sandbox is a hardware-isolated virtual machine with its own kernel, filesystem, network stack, and allocated CPU cores, RAM, and disk, with isolation enforced by the hypervisor.

Sandboxes run as [Linux](#linux-sandboxes), [Windows](#windows-sandboxes), [macOS](#macos-sandboxes), or [GPU](#gpu-sandboxes)-accelerated virtual machines. Every sandbox moves through a lifecycle of several states and transitions. A running sandbox exposes a toolbox for code, command, and process execution, sessions, file system, git operations, computer use, and log streaming.

Use sandboxes to run code written by an agent, or to spin up thousands of identical sandboxes for evaluation and reinforcement learning. Choose the sandbox type by the operating system and hardware that the code needs.

## Contents

- [Create sandboxes](#create-sandboxes)
- [Hardware](#hardware)
- [Software](#software)
- [CPU cores](#cpu-cores)
- [Memory](#memory)
- [Storage](#storage)
- [Regions](#regions)
- [Network](#network)
- [Toolbox](#toolbox)
- [Lifecycle](#lifecycle)
- [Persistence](#persistence)

## Create sandboxes

Create sandboxes from the dashboard or programmatically.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **[Linux sandbox](#linux-sandboxes)**, **[Windows sandbox](./windows-sandboxes.md)**, **[GPU sandbox](../python-sdk/gpu-sandboxes.md)**, or **[macOS sandbox](../python-sdk/macos-sandboxes.md)**
4. Click **Create**

### Linux sandboxes

[Linux sandboxes](../python-sdk/linux-sandboxes.md) are Linux virtual machines (VMs) that each run their own Linux kernel, with their own files and a fixed share of the hardware of their host. A Linux sandbox boots from an image or from a snapshot of another Linux sandbox.

### Windows sandboxes

[Windows sandboxes](./windows-sandboxes.md) are Windows virtual machines (VMs) that each run their own Windows operating system, with their own files and a fixed share of the hardware of their host. Each one runs Windows Server 2022 and boots from a read-only Windows base image or from an image captured from another Windows sandbox.

### macOS sandboxes

[macOS sandboxes](../python-sdk/macos-sandboxes.md) are macOS virtual machines (VMs) that run on dedicated Apple silicon. A create request can set the sandbox's cores, memory, and disk, up to the whole Mac. On a model that runs two sandboxes, a sandbox gets half of the Mac's cores and memory by default, so two sandboxes share one Mac.

### GPU sandboxes

[GPU sandboxes](../python-sdk/gpu-sandboxes.md) are Linux sandboxes with one or more dedicated GPUs attached for GPU acceleration. They let an agent or a program train and run models without owning or managing a GPU server.

## Hardware

Hardware is the physical servers, processors, and accelerators that run sandboxes. Each sandbox gets a share of one host, and the processor of that host decides which compiled programs run natively in the sandbox.

### Virtualization

Virtualization is the running of virtual machines directly on server processors, which include instructions for it. A virtual machine monitor uses these instructions to give each guest its own virtual processors, memory, and devices.

| **Sandbox**                               | **Host**               | **Runtime**                              |
| ----------------------------------------- | ---------------------- | ---------------------------------------- |
| **Linux** | Linux with KVM         | Firecracker virtual machine              |
| **Windows** | Linux with KVM         | QEMU virtual machine                     |
| **macOS** | Mac with Apple silicon | Virtualization framework virtual machine |
| **GPU**         | Linux with KVM         | QEMU virtual machine                     |

**Linux** sandboxes run on Firecracker, a virtual machine monitor built to run many small, short-lived virtual machines on one host. Linux exposes the processor's virtualization through the Kernel-based Virtual Machine (KVM). Firecracker provides only the devices a server needs: virtual disks, a network card, and a serial console. Each Linux sandbox runs as a Firecracker microVM on a host that it shares with other sandboxes, in its own network namespace, with its own virtual processors and memory.

**Windows** sandboxes run on QEMU, a virtual machine monitor with a full device model that can start an operating system from firmware. They also use KVM, but Firecracker does not support Windows guests. Each Windows sandbox runs as one QEMU process in its own network namespace, with its own virtual processors and memory.

**macOS** sandboxes run on Apple's Virtualization framework, on Macs with Apple silicon. Apple silicon includes hardware support for virtual machines, which macOS exposes through the framework. Each macOS sandbox is its own virtual machine on a Mac, with its own virtual processors, memory, disk, and network card.

**GPU** sandboxes run on QEMU under KVM, because their GPUs attach to the virtual machine as devices of the host. The GPUs of a GPU sandbox are dedicated devices of its host, reserved for that one sandbox while it runs.

### Nested virtualization

[Nested virtualization](../python-sdk/linux-sandboxes/virtualization.md#nested-virtualization) is the running of virtual machines inside a virtual machine, which passes the virtualization instructions of the processor on to its guest. It lets a sandbox run software that needs a hypervisor of its own, such as a device emulator.

### CPU architectures

[CPU architectures](../python-sdk/linux-sandboxes/cpu-architectures.md) are the instruction sets that processors run, and a program compiled for one architecture does not run natively in a sandbox of another, only through slower emulation. A sandbox has the architecture of the processor of its host.

| **CPU architecture** | **Instruction set** |
| -------------------- | ------------------- |
| **amd64**            | x86-64              |
| **arm64**            | AArch64             |

### CPU types

[CPU types](../python-sdk/linux-sandboxes/cpu-types.md) are the processor models that the hosts of sandboxes are built with. Models of the same architecture run the same base instructions but differ in speed and in optional instructions, which some programs need.

| **CPU type**                                                                                      | **CPU architecture** |
| ------------------------------------------------------------------------------------------------- | -------------------- |
| [**AMD Zen 3**](../python-sdk/linux-sandboxes/cpu-types.md#amd-zen-3)                                        | amd64                |
| [**AMD Zen 4**](../python-sdk/linux-sandboxes/cpu-types.md#amd-zen-4)                                        | amd64                |
| [**AMD Zen 5**](../python-sdk/linux-sandboxes/cpu-types.md#amd-zen-5)                                        | amd64                |
| [**AMD Zen 5c**](../python-sdk/linux-sandboxes/cpu-types.md#amd-zen-5c)                                      | amd64                |
| [**AWS Graviton3**](../python-sdk/linux-sandboxes/cpu-types.md#aws-graviton3)                                | arm64                |
| [**AWS Graviton4**](../python-sdk/linux-sandboxes/cpu-types.md#aws-graviton4)                                | arm64                |
| [**Graviton**](../python-sdk/linux-sandboxes/cpu-types.md#graviton)                                          | arm64                |
| [**Intel Granite Rapids**](../python-sdk/linux-sandboxes/cpu-types.md#intel-granite-rapids)                  | amd64                |
| [**Intel Ice Lake**](../python-sdk/linux-sandboxes/cpu-types.md#intel-ice-lake)                              | amd64                |
| [**Intel Sapphire/Emerald Rapids**](../python-sdk/linux-sandboxes/cpu-types.md#intel-sapphireemerald-rapids) | amd64                |

### Capacity

Capacity is the hardware that is kept ready to run sandboxes, measured in the resources that it can give to them. Kinds of capacity differ in whether a sandbox keeps its hardware until it is deleted.

| **Capacity**                                         | **Linux** | **Windows** | **macOS** | **GPU** |
| ---------------------------------------------------- | --------- | ----------- | --------- | ------- |
| **On-demand**                                        | ✓         | ✓           | ✗         | ✓       |
| [**Preemptible**](../python-sdk/preemption.md#spot-sandboxes)   | ✓         | ✓           | ✗         | ✗       |
| [**Reservation**](../python-sdk/macos-sandboxes/reservations.md#reserve-a-mac) | ✗       | ✗           | ✓         | ✗       |

**On-demand** capacity is hardware held for the sandboxes placed on it, so an on-demand sandbox keeps its resources until it is deleted. It is the capacity of every Linux, Windows, and GPU sandbox that does not ask for another, and it is billed per second while the sandbox runs. A create lands on it whenever a host in the region has room.

**Preemptible** capacity, known as spot capacity, is spare hardware sold at a lower price that the platform takes back from a running sandbox when on-demand sandboxes need it. A spot sandbox is reclaimed without warning, and newer spot sandboxes go before older ones. The capacity is chosen when the sandbox is created and never changes.

**Reservation** capacity is the exclusive use of a whole Mac by one organization for a fixed period, so no other workload competes for it. A reservation is paid per 24-hour period when each period starts, whether sandboxes run on the Mac or not, and it can renew on its own. macOS sandboxes run only on reserved Macs, and a create can buy the reservation it needs.

### GPU models

[GPU models](../python-sdk/gpu-sandboxes/gpu-types.md) are the types of GPU, defined by their chip and memory. A model decides how fast a sandbox runs GPU work, such as training and inference, and how large a model fits in its memory.

| **Model**                                                             | **Vendor** |
| --------------------------------------------------------------------- | ---------- |
| [**GB10 (DGX Spark)**](../python-sdk/gpu-sandboxes/gpu-types.md#nvidia-gb10)     | NVIDIA     |
| [**RTX 4090**](../python-sdk/gpu-sandboxes/gpu-types.md#nvidia-rtx-4090)         | NVIDIA     |
| [**RTX 5090**](../python-sdk/gpu-sandboxes/gpu-types.md#nvidia-rtx-5090)         | NVIDIA     |
| [**L40S**](../python-sdk/gpu-sandboxes/gpu-types.md#nvidia-l40s)                 | NVIDIA     |
| [**RTX PRO 6000**](../python-sdk/gpu-sandboxes/gpu-types.md#nvidia-rtx-pro-6000) | NVIDIA     |
| [**H100**](../python-sdk/gpu-sandboxes/gpu-types.md#nvidia-h100)                 | NVIDIA     |
| [**H200**](../python-sdk/gpu-sandboxes/gpu-types.md#nvidia-h200)                 | NVIDIA     |
| [**B200**](../python-sdk/gpu-sandboxes/gpu-types.md#nvidia-b200)                 | NVIDIA     |
| [**B300**](../python-sdk/gpu-sandboxes/gpu-types.md#nvidia-b300)                 | NVIDIA     |
| [**MI355X**](../python-sdk/gpu-sandboxes/gpu-types.md#amd-mi355x)                | AMD        |

### Mac models

[Mac models](../python-sdk/macos-sandboxes/mac-models.md) are the types of Mac, defined by their chip, memory, and disk. A model decides how much hardware a Mac offers to the sandboxes that run on it.

| **Model**                                                                                  | **CPU cores** | **Memory** | **Disk** |
| ------------------------------------------------------------------------------------------ | ------------- | ---------- | -------- |
| [**Apple M4**](../python-sdk/macos-sandboxes/mac-models.md#apple-m4-with-16-gib)                      | 10            | 16 GiB     | 80 GiB   |
| [**Apple M4**](../python-sdk/macos-sandboxes/mac-models.md#apple-m4-with-24-gib)                      | 10            | 24 GiB     | 335 GiB  |
| [**Apple M4 Pro**](../python-sdk/macos-sandboxes/mac-models.md#apple-m4-pro-with-24-gib)              | 12            | 24 GiB     | 276 GiB  |
| [**Apple M4 Pro**](../python-sdk/macos-sandboxes/mac-models.md#apple-m4-pro-with-48-gib)              | 12            | 48 GiB     | 236 GiB  |
| [**Apple M5 Pro**](../python-sdk/macos-sandboxes/mac-models.md#apple-m5-pro-with-24-gib)              | 15            | 24 GiB     | 287 GiB  |
| [**Apple M5 Pro**](../python-sdk/macos-sandboxes/mac-models.md#apple-m5-pro-with-15-cores-and-48-gib) | 15            | 48 GiB     | 236 GiB  |
| [**Apple M5 Pro**](../python-sdk/macos-sandboxes/mac-models.md#apple-m5-pro-with-18-cores-and-48-gib) | 18            | 48 GiB     | 236 GiB  |
| [**Apple M6**](../python-sdk/macos-sandboxes/mac-models.md#apple-m6-with-32-gib)                      | 12            | 32 GiB     | 252 GiB  |

## Software

Software is the programs that run in a sandbox, from the operating system that manages it to the tools and applications on top. A sandbox has its own software, apart from the software of its host.

### Operating systems

Operating systems are the software that manages the processor, memory, files, and devices of a sandbox, and provides the services that programs run on. The guest is the operating system that runs inside a sandbox, as opposed to the operating system of the host.

| **Sandbox**                            | **Operating system** |
| -------------------------------------- | -------------------- |
| **Linux**     | Linux                |
| **Windows** | Windows Server 2022  |
| **macOS**     | macOS                |
| **GPU**         | Linux                |

### Kernel

A kernel is the core of an operating system, which manages the processor, memory, and devices, and which every program calls for files, processes, and network access. A program that needs a kernel feature runs only on a kernel that was built with that feature.

| **Sandbox**                            | **Kernel**                   |
| -------------------------------------- | ---------------------------- |
| **Linux**     | Linux 6.18                   |
| **Windows** | Windows NT, build 20348      |
| **macOS**     | XNU, Darwin 25               |

**Linux** sandboxes run a Linux kernel of the 6.18 long-term series that belongs to each sandbox alone, and every Linux sandbox has the same one, whichever image it starts from. It runs containers and firewalls inside a sandbox without a virtual machine of their own. Nested virtual machines do not run, because the kernel gets no hardware virtualization from the host.

**Windows** sandboxes run the Windows NT kernel of Windows Server 2022, the same kernel that Windows Server runs on a physical server. Programs built for Windows Server 2022 run on it unchanged. Every Windows sandbox starts with the kernel of the Windows base image, and an image captured from a Windows sandbox keeps the kernel it had.

**macOS** sandboxes run XNU, the kernel of macOS, which macOS 26 ships as Darwin 25. It runs as a guest of Apple's Virtualization framework on Apple silicon, so programs built for macOS on Apple silicon run on it unchanged. Every macOS sandbox starts with the kernel of the macOS base image.

### Desktop

A desktop is the graphical interface of an operating system, operated with a mouse and keyboard. Remote desktop protocols, such as VNC, show the desktop of a sandbox on another screen and pass input back to it.

| **Sandbox**                            | **Desktop**             |
| -------------------------------------- | ----------------------- |
| **Linux**     | [VNC](../python-sdk/vnc-access.md) |
| **Windows** | Remote desktop (RDP)    |
| **macOS**     | VNC                     |
| **GPU**         |                         |

### Base images

Base images are general-purpose images that combine an operating system with the language runtimes and command-line tools that programs call most often. One shared base gives every sandbox started from it the same tools.

| **Base image**                             | **Contents**                                                                  |
| ------------------------------------------ | ----------------------------------------------------------------------------- |
| [**Linux**](../python-sdk/images.md#linux-base-image) | Debian 13, Python 3.12, curl, jq, ripgrep, tmux, and other command-line tools |
| [**Windows**](../python-sdk/images.md#windows-images) | Windows Server 2022                                                           |
| [**macOS**](../python-sdk/images.md#macos-images)     | macOS 26.6.2, Xcode 26.6, Homebrew, and Python 3.14                           |

## CPU cores

A CPU core is one processing unit of a processor, which runs its own stream of instructions. With simultaneous multithreading, a core runs two threads at once, and a sandbox sees each thread as a virtual CPU, or vCPU. Cloud platforms size and bill sandboxes in cores or in vCPUs.

| **CPU cores** | **Linux** | **Windows** | **macOS** | **GPU** |
| --- | --- | --- | --- | --- |
| [**CPU guarantee**](../python-sdk/linux-sandboxes/cpu-cores.md#cpu-guarantee) | ✓ | ✓ | ✗ | ✓ |
| [**CPU limit**](../python-sdk/linux-sandboxes/cpu-cores.md#cpu-limit) | ✓ | ✓ | ✗ | ✓ |
| [**Fixed CPU**](../python-sdk/linux-sandboxes/cpu-cores.md#fixed-cpu) | ✓ | ✓ | ✓ | ✓ |
| **vCPUs per core** | 2 where SMT is available and enabled, and 1 otherwise | 2 | 1 | 2 |

## Memory

Memory is the working storage that a processor reads and writes while programs run, and its contents are lost when the sandbox stops. A sandbox gets a share of the memory of its host, which its guest sees as its own physical memory. Cloud platforms size and bill sandboxes in gibibytes of memory.

| **Memory** | **Linux** | **Windows** | **macOS** | **GPU** |
| --- | --- | --- | --- | --- |
| [**Memory guarantee**](../python-sdk/linux-sandboxes/memory.md#memory-guarantee) | ✓ | ✓ | ✗ | ✗ |
| [**Memory limit**](../python-sdk/linux-sandboxes/memory.md#memory-limit) | ✓ | ✓ | ✗ | ✗ |
| [**Fixed memory**](../python-sdk/linux-sandboxes/memory.md#fixed-memory) | ✓ | ✓ | ✓ | ✓ |

## Storage

Storage is the disk space that a sandbox reads and writes, on a disk of its host or on storage that outlives the sandbox. A disk on the host belongs to one sandbox, while network storage can keep files beyond any one sandbox and be shared between them.

| **Storage**                                                   | **Linux** | **Windows** | **macOS** | **GPU** |
| ------------------------------------------------------------- | --------- | ----------- | --------- | ------- |
| [**Disk guarantee**](../python-sdk/linux-sandboxes/storage.md#disk-guarantee) | ✓ | ✓ | ✗ | ✓ |
| [**Disk limit**](../python-sdk/linux-sandboxes/storage.md#disk-limit) | ✓ | ✓ | ✗ | ✓ |
| [**Fixed disk**](../python-sdk/linux-sandboxes/storage.md#fixed-disk) | ✓ | ✓ | ✓ | ✓ |
| **Ephemeral disk**                                            | ✓         | ✓           | ✓         | ✓       |
| [**Persistent disk**](../python-sdk/persistence.md#filesystem-persistence) | ✓       | ✓           | ✓         | ✗       |
| [**Disk volumes**](../python-sdk/volumes.md)                             | ✓         | ✗           | ✓         | ✗       |
| [**Bucket volumes**](../python-sdk/volumes.md)                           | ✓         | ✗           | ✗         | ✓       |

## Regions

[Regions](../python-sdk/regions.md) are geographic or logical areas in which sandboxes run. The region of a sandbox sets the physical distance between the sandbox and its users and data, and with it the latency between them.

| **Region**                                                                   | **Multiplier** |
| ---------------------------------------------------------------------------- | -------------- |
| **Earth**                                                                    | 1.0×           |
| `├─` **United States**       | 1.15×          |
| `│  ├─` **US East**          | 1.75×          |
| `│  │  ├─` **Ashburn**       | 2.0×           |
| `│  │  ├─` **Birmingham**    | 2.0×           |
| `│  │  ├─` **Boston**        | 2.0×           |
| `│  │  ├─` **N. Virginia**   | 2.0×           |
| `│  │  ├─` **N. Virginia 2** | 2.0×           |
| `│  │  ├─` **Richmond**      | 2.0×           |
| `│  │  └─` **Wharton**       | 2.0×           |
| `│  └─` **US West**          |                |
| `│     ├─` **Fremont 2**     | 2.0×           |
| `│     └─` **Santa Clara**   | 2.0×           |
| `└─` **Europe**              | 1.15×          |
| `   └─` **EU Central**       | 1.75×          |
| `      ├─` **Frankfurt**     | 2.0×           |
| `      └─` **Dublin**        | 2.0×           |

## Network

[Network limits](../python-sdk/network-limits.md) are rules that decide which network destinations a sandbox can reach. They are enforced outside the sandbox, so untrusted code inside it cannot lift them.

| **Network** | **Linux** | **Windows** | **macOS** | **GPU** |
| --- | --- | --- | --- | --- |
| [**Block all egress**](../python-sdk/network-limits.md#block-all-egress) | ✓ | ✓ | ✓ | ✓ |
| [**Allow IPv4 ranges**](../python-sdk/network-limits.md#allow-ipv4-ranges) | ✓ | ✓ | ✓ | ✓ |
| [**Allow domains**](../python-sdk/network-limits.md#allow-domains) | ✓ | ✓ | ✓ | ✓ |
| [**Outbound proxy**](../python-sdk/network-limits.md#outbound-proxy) | ✓ | ✓ | ✓ | ✓ |

## Toolbox

A toolbox is the set of services inside a running sandbox that a program outside the sandbox calls to run code and work with files.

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

A [sandbox lifecycle](../python-sdk/lifecycle.md) is the set of states that a sandbox moves through from creation to deletion. A sandbox changes state when a user acts on it, or on its own when a timeout elapses.

| **Lifecycle**              | **Linux** | **Windows** | **macOS** | **GPU** |
| -------------------------- | --------- | ----------- | --------- | ------- |
| [**Stop and start**](../python-sdk/lifecycle.md#stop--start) | ✓         | ✓           | ✓         | ✗       |
| [**Pause and resume**](../python-sdk/lifecycle.md#pause--resume) | ✓         | ✓           | ✓         | ✗       |
| [**Fork**](../python-sdk/lifecycle.md#fork) | ✓         | ✓           | ✓         | ✗       |
| [**Delete**](../python-sdk/lifecycle.md#delete) | ✓         | ✓           | ✓         | ✓       |
| [**Spot (Preemption)**](../python-sdk/preemption.md) | ✓ | ✓ | ✗ | ✗ |

## Persistence

[Persistence](../python-sdk/persistence.md) is how long the state of a sandbox lasts: the files on its disk, and the processes and data in its memory. State that persists outlives the events that would otherwise discard it.

| **Persistence** | **Linux** | **Windows** | **macOS** | **GPU** |
| --- | --- | --- | --- | --- |
| [**Ephemeral**](../python-sdk/persistence.md#ephemeral-sandboxes) | ✓ | ✓ | ✓ | ✓ |
| [**Persistent**](../python-sdk/persistence.md#persistent-sandboxes) | ✓ | ✓ | ✓ | ✗ |
| [**Filesystem persistence**](../python-sdk/persistence.md#filesystem-persistence) | ✓ | ✓ | ✓ | ✗ |
| [**Memory persistence**](../python-sdk/persistence.md#memory-persistence) | ✓ | ✓ | ✓ | ✗ |
