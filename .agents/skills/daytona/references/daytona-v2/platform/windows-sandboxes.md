# Windows Sandboxes

Windows virtual machine sandboxes and their capabilities.

> **Note:**
>
> Windows sandboxes for Daytona v2 are coming soon.

Windows sandboxes are **Windows virtual machines (VMs)**. Each sandbox runs its own Windows operating system on shared physical hardware and has its own files, network connection, and a fixed amount of processor, memory, and disk. The hypervisor enforces the boundary and the isolation between sandboxes and the host machine.

A Windows sandbox starts from a prepared Windows base image or from an image captured from another Windows sandbox. The base image stays read-only, and each sandbox writes its changes to its own disk. A persistent Windows sandbox keeps its disk across stop and start.

While the sandbox is running, it exposes a toolbox for command and process execution, sessions, filesystem and git operations, and computer use. Commands run in PowerShell, and the desktop is reached over the remote desktop protocol. The features and limits of Windows sandboxes can differ from those of Linux sandboxes and may change over time.
