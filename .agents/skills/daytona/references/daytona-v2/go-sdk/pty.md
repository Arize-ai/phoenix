# Pseudo Terminal (Go SDK)

Interact with pseudo terminal sessions in your sandboxes.

A pseudo terminal (PTY) is an interactive terminal session inside a sandbox, with a window size and live input and output, as in a local terminal. Shells and editors that need a real terminal run in it, so an agent or a person drives them interactively.

Daytona runs each PTY session as a process under a virtual terminal in a sandbox, like the other processes of [process execution](./process-execution.md). The program in it sees a real terminal and receives a signal each time the window size changes.

Use PTY sessions to run programs that expect a real terminal, such as REPLs and editors, or to give an agent one shell that keeps its state between commands. To run a command to completion and get its exit code without a terminal, use [process execution](./process-execution.md#execute-commands) instead.

## Contents

- [Use cases](#use-cases)
- [Start PTY session](#start-pty-session)
- [Name PTY session](#name-pty-session)
- [Configure shell, user, and timeout](#configure-shell-user-and-timeout)
- [Connect to PTY session](#connect-to-pty-session)
- [List PTY sessions](#list-pty-sessions)
- [Get PTY session info](#get-pty-session-info)
- [Delete PTY session](#delete-pty-session)
- [Resize PTY session](#resize-pty-session)
- [Send input](#send-input)
- [Interactive commands](#interactive-commands)
- [Long-running processes](#long-running-processes)
- [Permissions](#permissions)

## Use cases

PTY sessions are used when a program expects a real terminal.

- **Interactive development.** REPLs, debuggers, and editors that read keystrokes and redraw the screen run in a PTY session. The virtual terminal gives them a terminal size and line discipline, as a real terminal does.

- **Terminals in web applications.** A browser terminal connects to a PTY session, sends keystrokes, and resizes the session with the window. On each resize, the program in the terminal receives a window size change signal and can redraw.

- **Builds and tests.** A PTY session runs compilers, test runners, and deploy tools that show progress or colors only when attached to a terminal.

- **Reconnects.** A client that reconnects replays the output from a cursor and sees what it missed.

- **Terminal agents.** An agent works in one interactive shell that keeps its working directory and variables between commands. It reads the output as a terminal shows it, including escape sequences.

## Start PTY session

Start a PTY session to run a shell or a program in a terminal inside a sandbox. A new terminal session opens a pseudo terminal, starts the program on one end, and leaves the other end to the program that controls it, such as a terminal window.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Terminal** tab
4. Click **+**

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

	// Without a command the PTY runs an interactive shell; the terminal defaults to 80x24
	handle, err := sandbox.PTY().Start(ctx, "", nil) // [!code highlight] [!code word:PTY().Start:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(handle.ID())
}
```

> **Notes:**
>
> - **Effects:** The request starts the session without connecting to its terminal, so [connect to it](#connect-to-pty-session) to send keystrokes and read output. The program sees TERM `xterm-256color` unless env sets it.

**main.go:**

```go
package main

import (
	"context"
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

	_, err = sandbox.PTY().Start(ctx, "python3 -i", &daytona.PTYOptions{ // [!code highlight] [!code word:PTY().Start:1]
		Terminal: &daytona.TerminalSize{Cols: 100, Rows: 40}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `command` | Sets the command that runs in the terminal.<br />**Default:** an interactive shell |
| `Cwd` | Sets the working directory of the command.<br />**Default:** the WORKDIR of the image, or the home directory of the sandbox's default user when the image sets none or `/` |
| `Env` | Sets environment variables for the command. |
| `ExecutionTimeout` | Sets how long the session can run before Daytona kills it.<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |
| `KeepLogs` | Sets how long the sandbox keeps the process record and its log.<br />**Default:** `daytona.ProcessKeepLogsUntilCleanup`<br />**Value:** `daytona.ProcessKeepLogsUntilCleanup`, `daytona.ProcessKeepLogsOnExitTTL`, or `daytona.ProcessKeepLogsNone` |
| `Login` | Starts the shell as a login shell. |
| `Name` | Sets a name that replaces the session ID in requests while the session runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |
| `Shell` | Sets the shell that runs the session.<br />**Default:** the login shell of the user, or the first of `"bash"`, `"zsh"`, and `"sh"` in the image<br />**Format:** a path, or a name looked up on PATH |
| `Stdin` | Sets whether the session accepts input after it starts.<br />**Default:** `daytona.ProcessStdinOpen`<br />**Value:** `daytona.ProcessStdinOpen` or `daytona.ProcessStdinClosed` |
| `Tag` | Groups the session with others for listing and stopping by tag.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period |
| `Terminal` | Sets the terminal size in columns and rows.<br />**Default:** `&daytona.TerminalSize{Cols: 80, Rows: 24}`<br />**Minimum:** `1` for Cols and Rows<br />**Maximum:** `65535` for Cols and Rows |
| `User` | Sets the OS user that the session runs as. |

> **Notes:**
>
> - **Effects:** The request starts the session without connecting to its terminal, so [connect to it](#connect-to-pty-session) to send keystrokes and read output. The program sees TERM `xterm-256color` unless env sets it.

## Name PTY session

Name a PTY session to reach it by a name instead of its ID. A process name is an alias that programs use to find a process without knowing the identifier that the sandbox assigned to it.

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

	_, err = sandbox.PTY().Start(ctx, "", &daytona.PTYOptions{Name: "dev-shell"}) // [!code highlight] [!code word:Name:1]
	if err != nil {
		log.Fatal(err)
	}

	// Names are unique among live processes and resolve wherever an ID is accepted
	info, err := sandbox.Process().Get(ctx, "dev-shell")
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(info.ID)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Name` | Sets a name that replaces the session ID in requests while the session runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |

> **Notes:**
>
> - **Effects:** The name stops resolving when the session exits, so use the session ID to read its result and log.

## Configure shell, user, and timeout

Configure the shell, user, and timeout of a PTY session to control what runs in the terminal and for how long. A login shell is the shell that an operating system assigns to a user account, and the user of a process decides which files it can reach.

**main.go:**

```go
package main

import (
	"context"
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

	login := true
	_, err = sandbox.PTY().Start(ctx, "", &daytona.PTYOptions{ // [!code highlight]
		Shell:            "/bin/bash",      // default: login shell, then bash, zsh, sh (Windows: pwsh.exe, then powershell.exe) // [!code highlight] [!code word:Shell:1]
		Login:            &login,           // pass -l to the shell // [!code highlight] [!code word:Login:1]
		User:             "root",           // run as another user // [!code highlight] [!code word:User:1]
		ExecutionTimeout: 10 * time.Minute, // SIGKILL after 10 minutes; Wait reports reason timed_out // [!code highlight] [!code word:ExecutionTimeout:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `ExecutionTimeout` | Sets how long the session can run before Daytona kills it.<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |
| `Login` | Starts the shell as a login shell. |
| `Shell` | Sets the shell that runs the session.<br />**Default:** the login shell of the user, or the first of `"bash"`, `"zsh"`, and `"sh"` in the image<br />**Format:** a path, or a name looked up on PATH |
| `User` | Sets the OS user that the session runs as. |

## Connect to PTY session

Connect to a PTY session to drive a terminal that already runs. A client connected to a running terminal sends keystrokes to it and receives its output, as a terminal window does.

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

	started, err := sandbox.PTY().Start(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}
	processID := started.ID()

	connection, err := sandbox.PTY().Connect(ctx, processID) // [!code highlight] [!code word:PTY().Connect:1]
	if err != nil {
		log.Fatal(err)
	}

	if _, err := connection.Write([]byte("echo \"Reconnected\"\n")); err != nil {
		log.Fatal(err)
	}
	buf := make([]byte, 4096)
	n, err := connection.Read(buf)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Print(string(buf[:n]))

	// Disconnect; the session keeps running
	if err := connection.Close(); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the PTY session that Connect attaches to.<br />**Required**<br />**Format:** a process ID, or the name of a running process |

> **Notes:**
>
> - **Effects:** The connection carries only output written after it opens, so read earlier output from the [session log](./log-streaming.md#retrieve-all-existing-logs).

## List PTY sessions

List PTY sessions to find the terminals of a sandbox. A process list shows the processes of a sandbox with their state, so a program can pick one to inspect or stop.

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

	// Start a session so that the list has an entry
	if _, err := sandbox.PTY().Start(ctx, "", nil); err != nil {
		log.Fatal(err)
	}

	processes, err := sandbox.PTY().List(ctx) // [!code highlight] [!code word:PTY().List:1]
	if err != nil {
		log.Fatal(err)
	}
	for _, info := range processes.Items {
		fmt.Printf("PTY: %s (%s)\n", info.ID, info.State)
		if info.Terminal != nil {
			fmt.Printf("  Size: %dx%d\n", info.Terminal.Cols, info.Terminal.Rows)
		}
		fmt.Printf("  Working directory: %s\n", info.Cwd)
	}
}
```

> **Notes:**
>
> - **Effects:** The list also holds exited sessions whose records the sandbox still keeps, so check the state before you connect.

## Get PTY session info

Get PTY session info to read the state of one session. Process information describes the state of a running or exited process and how it ended.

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

	handle, err := sandbox.PTY().Start(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	info, err := handle.Get(ctx) // [!code highlight] [!code word:Get:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("PTY: %s\n", info.ID)
	fmt.Printf("State: %s\n", info.State)
	if info.PID != nil {
		fmt.Printf("PID: %d\n", *info.PID)
	}
	if info.Terminal != nil {
		fmt.Printf("Size: %dx%d\n", info.Terminal.Cols, info.Terminal.Rows)
	}
	fmt.Printf("Working directory: %s\n", info.Cwd)
	if info.State == daytona.ProcessStateTerminal && info.ExitCode != nil {
		fmt.Printf("Exit code: %d\n", *info.ExitCode)
	}
}
```

## Delete PTY session

Delete a PTY session to stop it and remove its record in one step. Deletion removes a resource permanently, together with the data stored only in it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Terminal** tab
4. Click **×** on the session tab

**main.go:**

```go
package main

import (
	"context"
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

	handle, err := sandbox.PTY().Start(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	if err := sandbox.PTY().Delete(ctx, handle.ID()); err != nil { // [!code highlight] [!code word:PTY().Delete:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the PTY session to delete.<br />**Required**<br />**Format:** a process ID, or the name of a running process |

> **Notes:**
>
> - **Compatibility:** PTY().Delete works only on PTY sessions.
> - **Effects:** The request also deletes the log of the session, so read its output before you delete it.

## Resize PTY session

Resize a PTY session to change the columns and rows of its terminal. A terminal reports its size to the program inside it, and full-screen programs fit their screen to that size.

**main.go:**

```go
package main

import (
	"context"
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

	handle, err := sandbox.PTY().Start(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	if err := handle.Resize(ctx, daytona.TerminalSize{Cols: 150, Rows: 40}); err != nil { // [!code highlight] [!code word:Resize:1]
		log.Fatal(err)
	}

	// Resize through an open terminal connection
	connection, err := sandbox.PTY().Connect(ctx, handle.ID())
	if err != nil {
		log.Fatal(err)
	}
	defer connection.Close()
	if err := connection.Resize(ctx, daytona.TerminalSize{Cols: 120, Rows: 30}); err != nil { // [!code highlight] [!code word:Resize:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `size` | Sets the terminal size in columns and rows.<br />**Required** |
| `id` | Sets the PTY session that Connect opens a terminal connection to.<br />**Required**<br />**Format:** a process ID, or the name of a running process |
| `size.Cols` | Sets the number of terminal columns.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535` |
| `size.Rows` | Sets the number of terminal rows.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535` |

> **Notes:**
>
> - **Compatibility:** Resize works only on PTY sessions, not on other processes.
> - **Effects:** The program in the terminal receives a window size change signal, and the session info shows the new size.

## Send input

Send input to a PTY session to type into its terminal from a program. A terminal passes the bytes it receives to the program in it, as if a person typed them.

**main.go:**

```go
package main

import (
	"context"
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

	handle, err := sandbox.PTY().Start(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	if _, err := handle.Write(ctx, []byte("ls -la\n")); err != nil { // [!code highlight] [!code word:Write:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `data` | Sets the input to send to the terminal.<br />**Required**<br />**Format:** a byte slice |

> **Notes:**
>
> - **Compatibility:** A PTY session cannot close its input, so send `\x04` (Ctrl+D) as data to end input at the start of a line.

## Interactive commands

Interactive commands are commands that a person or a program types into a running shell one after another. The shell runs each command and prints a prompt for the next one.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"io"
	"log"
	"os"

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

	connection, err := sandbox.PTY().Create(ctx, "", nil) // [!code highlight] [!code word:PTY().Create:1]
	if err != nil {
		log.Fatal(err)
	}
	defer connection.Close()
	handle := connection.Handle()

	done := make(chan struct{})
	go func() {
		io.Copy(os.Stdout, connection)
		close(done)
	}()

	for _, command := range []string{
		"pwd",
		"ls -la",
		"echo 'Hello from PTY'",
		"python3 -c 'print(2 + 2)'",
		"exit",
	} {
		if _, err := connection.Write([]byte(command + "\n")); err != nil { // [!code highlight] [!code word:Write:1]
			log.Fatal(err)
		}
	}

	result, err := handle.Wait(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	<-done
	if result.Reason == daytona.ProcessReasonExited && result.ExitCode != nil {
		fmt.Printf("\nShell exited with code: %d\n", *result.ExitCode)
	}
	if err := handle.Delete(ctx); err != nil {
		log.Fatal(err)
	}
}
```

## Long-running processes

A long-running process is a command that runs until it finishes or until something interrupts it, such as a server or a loop. In a terminal, Ctrl+C interrupts the command in the foreground.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"io"
	"log"
	"os"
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

	connection, err := sandbox.PTY().Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}
	defer connection.Close()
	handle := connection.Handle()

	go io.Copy(os.Stdout, connection)

	if _, err := connection.Write([]byte("for i in $(seq 1 100); do echo \"Line $i\"; sleep 1; done\n")); err != nil { // [!code highlight] [!code word:Write:1]
		log.Fatal(err)
	}

	time.Sleep(5 * time.Second)
	if _, err := connection.Write([]byte("\x03")); err != nil { // Ctrl+C // [!code highlight] [!code word:Write:1]
		log.Fatal(err)
	}
	if _, err := connection.Write([]byte("exit\n")); err != nil {
		log.Fatal(err)
	}

	result, err := handle.Wait(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	if result.Reason == daytona.ProcessReasonExited && result.ExitCode != nil {
		fmt.Printf("\nExit code: %d\n", *result.ExitCode)
	}
	if err := handle.Delete(ctx); err != nil {
		log.Fatal(err)
	}
}
```

## Permissions

A PTY session runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                       |
| --------------------- | ------------------------------------------------ |
| **`write:sandboxes`** | Start, connect to, resize, and kill PTY sessions |
