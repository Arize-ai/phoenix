# Windows Sandboxes

Isolated Windows virtual machines for autonomous agents.

> **Note:**
>
> Windows sandboxes for Daytona v2 are coming soon.

Windows sandboxes are **Windows virtual machines (VMs)** that each run their own Windows operating system, with their own files and a fixed share of the hardware of their host. They let an agent or a program run Windows software and desktop apps isolated from the host and from other sandboxes.

Daytona runs each Windows sandbox as a QEMU virtual machine on a Linux host. Code inside it sees a full Windows with a desktop, and nothing of the host or other sandboxes. It writes its changes to a disk of its own over a read-only Windows image, and a persistent sandbox keeps that disk across stop and start.

Use Windows sandboxes to run software that needs Windows, or to automate desktop apps through [computer use](../python-sdk/computer-use.md). For code that runs on Linux, use [Linux sandboxes](../python-sdk/linux-sandboxes.md) instead. They do not pause, and they fork only when persistent, running, and without attached volumes.

## Use cases

Sandboxes are used wherever code must run in a real environment, but you cannot trust the code or you cannot afford for it to affect anything else. Use Windows sandboxes when the software, build, or task requires Windows.

- **Computer-use agents on Windows.** An agent operates Windows apps through screenshots and mouse and keyboard input. Computer use also reads the accessibility tree and records the screen. A desktop session must be open, and the desktop fails with a cause that names the reason when that session ends.

- **Windows-only software.** An agent runs applications that have no API and no Linux build, such as record systems on Windows servers. Each sandbox runs Windows Server 2022 with its own disk, network, and desktop.

- **Clean builds and tests.** Every build, test run, or evaluation starts from the same Windows image, with nothing left over from the last run. An image captured from another Windows sandbox carries its installed tools and files to each new sandbox. The image stays read-only, and each sandbox writes its changes to a disk of its own.

- **PowerShell automation.** An agent or a script runs commands and long-lived sessions in PowerShell. The web terminal opens PowerShell, and PowerShell 7 when the sandbox has it. A persistent sandbox keeps its disk across stop and start, so installed modules and files stay.
