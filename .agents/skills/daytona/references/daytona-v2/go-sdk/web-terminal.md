# Web Terminal (Go SDK)

Interact with your sandboxes using a browser-based web terminal.

A web terminal is a terminal emulator that runs in a browser and connects to a shell inside a sandbox. It makes the sandbox usable from any browser, without a local terminal or SSH client.

Daytona runs each tab of the web terminal as an interactive shell in a [PTY process](./pty.md) inside the sandbox. Each session belongs to that sandbox, and the commands it runs see the files and programs of the sandbox, not those of the computer that runs the browser.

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

- **Command execution.** A person runs shell commands in the sandbox from the sandbox details page. Each command runs inside the sandbox, not on the computer of that person.

- **File management.** A person moves through the file system and views and edits files. **Open terminal here** in the **Files** tab starts a shell in the selected folder.

- **Full-screen programs.** Programs such as `top`, `vim`, and `htop` work as in a local terminal once the image provides them. Resizing the browser window resizes the terminal in the sandbox.

- **Debugging.** A person reads logs, checks processes, and finds the cause of a problem in a running sandbox.

- **Shells shared with code.** Each session is a PTY process, so the SDK, the CLI, or the API can attach to the same shell. The browser and the attached client share keystrokes and output.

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

The shell of a web terminal session is a shell of the sandbox user, picked for the operating system of the sandbox when the session starts. Every tab starts a shell of its own, so a command in one tab does not change the state of another.

Run full-screen programs such as top or vim in the shell as in a local terminal. To work in the same shell from code, [attach to its session](#attach-to-a-session). Programs in the shell then draw and respond as they would in a terminal on your own computer.

| **Operating system** | **Shell**                                                                                     |
| -------------------- | --------------------------------------------------------------------------------------------- |
| **Linux and macOS**  | The login shell of the sandbox user, otherwise the first of bash, zsh, and sh on the PATH     |
| **Windows**          | PowerShell 7 when the sandbox has it, otherwise Windows PowerShell                            |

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
	handle, err := sandbox.Process().Connect(session.ID) // [!code highlight] [!code word:Process().Connect:1]
	if err != nil {
		log.Fatal(err)
	}
	connection, err := handle.Attach(ctx) // [!code highlight] [!code word:Attach:1]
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
| `id` | Sets the PTY process to connect to.<br />**Required**<br />**Format:** a process ID, or the name of a running process |
| `data` | Sets the input to write to the terminal.<br />**Required** |
| `Kind` | Filters by process kind.<br />**Value:** `daytona.ProcessKindExec`, `daytona.ProcessKindPTY`, `daytona.ProcessKindCode`, or `daytona.ProcessKindSession` |
| `State` | Filters by process state.<br />**Default:** `daytona.ProcessListStateAll`<br />**Value:** `daytona.ProcessListStateRunning`, `daytona.ProcessListStateTerminal`, or `daytona.ProcessListStateAll` |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be running. A session must be open in the **Terminal** tab of the dashboard.
> - **Effects:** Closing the session's tab in the dashboard or stopping the sandbox ends the shell for every attached client.

## Permissions

The web terminal is governed by the project's sandbox permissions, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md). Terminal access is restricted to authenticated members of your [organization](./organizations.md) whose role grants the sandbox write permission in the project. Members without it do not see the **Terminal**, **Files**, **Desktop**, or **SSH** tabs, or the terminal icon in the sandbox list.

The terminal is served through the toolbox proxy, which authenticates every request with a short-lived token for the sandbox. A public [preview endpoint](./preview.md) does not expose the terminal.

> **Warning:**
>
> The web terminal provides full shell access to your sandbox. Grant the sandbox write permission only to members who should be able to run arbitrary commands in your sandboxes.

| **Permission**        | **Grants**                                                 |
| --------------------- | ---------------------------------------------------------- |
| **`write:sandboxes`** | Open the web terminal, and list and attach to its sessions |
