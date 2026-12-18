# Windows Sandboxes

Isolated Windows virtual machines for autonomous agents.

> **Note:**
>
> Full support for Windows sandboxes in Daytona v2 is coming soon.

Windows sandboxes are **Windows virtual machines (VMs)** that each run their own Windows operating system, with their own files and a fixed share of the hardware of their host. They let an agent or a program run Windows software and desktop apps isolated from the host and from other sandboxes.

Daytona runs each Windows sandbox as a virtual machine of its own on a host that it shares with other sandboxes. Code inside it sees a full Windows with a desktop, and nothing of the host or other sandboxes. Each sandbox belongs to one project of its organization.

Use Windows sandboxes to run software that needs Windows, or to automate desktop apps through [computer use](../python-sdk/computer-use.md). For code that runs on Linux, use [Linux sandboxes](../python-sdk/linux-sandboxes.md) instead. Each new sandbox starts from its image, so software runs in the same environment every time.

## Use cases

Sandboxes are used wherever code must run in a real environment, but you cannot trust the code or you cannot afford for it to affect anything else. Use Windows sandboxes when the software, build, or task requires Windows.

- **Computer-use agents on Windows.** An agent operates Windows apps through screenshots and mouse and keyboard input. Computer use also reads the accessibility tree and records the screen.

- **Windows-only software.** An agent runs applications that have no API and no Linux build, such as record systems on Windows servers. Each sandbox runs Windows Server with its own disk, network, and desktop.

- **Clean builds and tests.** Every build, test run, or evaluation starts from the same Windows image, with nothing left over from the last run. An image captured from another Windows sandbox carries its installed tools and files to each new sandbox.

- **PowerShell automation.** An agent or a script runs commands and long-lived sessions in PowerShell. The web terminal opens a PowerShell session in the sandbox.
