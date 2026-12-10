# Web Terminal (Go SDK)

Interact with your sandboxes using a browser-based web terminal.

A web terminal is a terminal emulator that runs in a browser and connects to a shell inside a sandbox. It makes the sandbox usable from any browser, without a local terminal or SSH client.

Daytona runs each tab of the web terminal as an interactive shell in a [PTY process](./pty.md) inside the sandbox. Each session belongs to that sandbox and ends when its shell exits or its tab closes, and stopping the sandbox ends every session.

Use the web terminal to run commands and debug a running sandbox from your browser, without installing local tools. For a shell in a local terminal or an IDE, use [SSH access](./ssh-access.md) instead.

## Contents

- [Use cases](#use-cases)
- [Open the web terminal](#open-the-web-terminal)
- [Manage sessions](#manage-sessions)
- [Shell](#shell)
- [Attach to a session](#attach-to-a-session)
- [Permissions](#permissions)

## Use cases

The web terminal gives a person a sandbox shell in the browser, with no local tools.

- **Command execution.** A person runs shell commands in the sandbox from the sandbox details page. On a Linux sandbox whose desktop is neither starting nor ready, the **Terminal** tab opens by default, so opening the sandbox lands in a shell. On Linux and macOS, the shell is the login shell of the sandbox user, or the first of bash, zsh, and sh found on the PATH. On Windows, it is PowerShell.

- **File management.** A person moves through the file system and views and edits files. **Open terminal here** in the **Files** tab starts a shell in the selected folder. Members without the sandbox write permission do not see the **Files** tab.

- **Full-screen programs.** Programs such as `top`, `vim`, and `htop` work as in a local terminal once the image provides them. Resizing the browser window resizes the terminal in the sandbox. Each session starts at 80x24 and is resized to fit the browser viewport right away.

- **Debugging.** A person reads logs, checks processes, and finds the cause of a problem in a running sandbox. The terminal works only while the sandbox is running, so a stopped sandbox must be started first. Stopping or restarting the sandbox ends every shell, and the **Terminal** tab starts a fresh session once the sandbox runs again. An ephemeral sandbox cannot be stopped, and neither can a GPU sandbox: they run until they are deleted.

- **Shells shared with code.** Each session is a PTY process, so the SDK, the CLI, or the API can attach to the same shell. The browser and the attached client share keystrokes and output. A client finds a session by its name, `web-term-` followed by a number.

## Open the web terminal

Open the web terminal to get a shell in a running sandbox from the browser. A terminal emulator in a web page connects to the remote shell and renders its output as a local terminal does.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Terminal** tab

### Open a terminal in a directory

Open a terminal in a directory to start a shell with that directory as its working directory. Every process has a working directory, and a shell resolves relative paths from it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click **⋯** next to the folder
5. Click **Open terminal here**

## Manage sessions

Manage sessions to keep several shells of one sandbox open side by side. A terminal session is one shell with its own input and output, and a terminal application shows each one in a tab.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Terminal** tab
4. Click **+**

## Shell

A shell is the program that reads commands, runs them, and prints their output. A login shell is the shell that an operating system assigns to a user account. An interactive shell reads its commands from a terminal, and full-screen programs that it starts draw on the same terminal screen.

The shell of a web terminal session is the login shell of the sandbox user on Linux and macOS, and PowerShell on Windows. A user without a usable login shell gets the first common shell on its path, and Windows uses PowerShell 7 when the sandbox has it.

Run full-screen programs such as top or vim as in a local terminal, once the image of the sandbox provides them. To work in the same shell from code, [attach to its session](#attach-to-a-session). Resizing the browser window or the side panel resizes the terminal, and the program in it receives the new size and can redraw.

## Attach to a session

Attach to a session to share a web terminal shell with a program. Several clients attached to one terminal see the same output, and the keystrokes of each client reach the same shell.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"strings"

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
	if err != nil {
		log.Fatal(err)
	}

	processes, err := sandbox.Process().List(ctx, &daytona.ListProcessesOptions{
		Kind:  daytona.ProcessKindPTY,
		State: daytona.ProcessListStateRunning,
	})
	if err != nil {
		log.Fatal(err)
	}
	var session *daytona.ProcessInfo
	for i := range processes.Items {
		if strings.HasPrefix(processes.Items[i].Name, "web-term-") {
			session = &processes.Items[i]
			break
		}
	}
	if session == nil {
		log.Fatal("no web terminal session")
	}
	fmt.Printf("%s: %s (cwd %s)\n", session.Name, session.ID, session.Cwd)

	// Attach to the web terminal session by its process id
	handle, err := sandbox.Process().Connect(session.ID)
	if err != nil {
		log.Fatal(err)
	}
	connection, err := handle.Attach(ctx)
	if err != nil {
		log.Fatal(err)
	}
	defer connection.Close()
	_, err = connection.Write([]byte("echo \"Hello from the SDK\"\n"))
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the PTY process to connect to.<br />**Required**<br />**Format:** a process ID or a live process name |
| `data` | Sets the input to write to the terminal.<br />**Required** |
| `Kind` | Filters by process kind.<br />**Value:** `daytona.ProcessKindExec`, `daytona.ProcessKindPTY`, `daytona.ProcessKindCode`, or `daytona.ProcessKindSession` |
| `State` | Filters by process state.<br />**Default:** `daytona.ProcessListStateAll`<br />**Value:** `daytona.ProcessListStateRunning`, `daytona.ProcessListStateTerminal`, or `daytona.ProcessListStateAll` |

## Permissions

The web terminal is governed by the project's sandbox permissions, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md). Terminal access is restricted to authenticated members of your [organization](./organizations.md) whose role grants the sandbox write permission in the project. Members without it do not see the **Terminal**, **Files**, **Desktop**, or **SSH** tabs, or the terminal icon in the sandbox list.

The terminal is served through the toolbox proxy, which authenticates every request with a short-lived token for the sandbox. A public [preview endpoint](./preview.md) does not expose the terminal.

> **Warning:**
>
> The web terminal provides full shell access to your sandbox. Grant the sandbox write permission only to members who should be able to run arbitrary commands in your sandboxes.

| **Permission**        | **Grants**                                                 |
| --------------------- | ---------------------------------------------------------- |
| **`write:sandboxes`** | Open the web terminal, and list and attach to its sessions |
