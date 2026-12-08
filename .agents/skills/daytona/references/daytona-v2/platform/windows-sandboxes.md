# Windows Sandboxes

Windows virtual machine sandboxes and their capabilities.

> **Note:**
>
> Windows sandboxes for Daytona v2 are coming soon.

Windows sandboxes are **Windows virtual machines (VMs)** that each run their own Windows operating system, with their own files and a fixed share of the hardware of their host. They let an agent or a program run Windows software and desktop apps isolated from the host and from other sandboxes.

Daytona boots each Windows sandbox from a read-only Windows base image or from an image captured from another Windows sandbox, and writes its changes to a disk of its own. A persistent Windows sandbox keeps that disk across stop and start.

Use Windows sandboxes to run software that needs Windows, or to automate desktop apps through [computer use](../python-sdk/computer-use.md). Run commands in PowerShell, and open the desktop over the remote desktop protocol. Unlike [Linux sandboxes](../python-sdk/linux-sandboxes.md), Windows sandboxes do not pause, and they fork only when persistent, running, and without attached volumes.
