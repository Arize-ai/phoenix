# Pseudo Terminal (Go SDK)

Interact with pseudo terminal sessions in your sandboxes.

A pseudo terminal (PTY) is an interactive terminal session inside a sandbox, with a window size and live input and output, as in a local terminal. Shells and editors that need a real terminal run in it, so an agent or a person drives them interactively.

Daytona runs each PTY session as a process under a virtual terminal in a sandbox, like the other processes of [process execution](./process-execution.md). The program in it sees a real terminal and receives a signal each time the window size changes. The session keeps running when a client disconnects, until its program exits or it is killed.

Use PTY sessions to run programs that expect a real terminal, such as REPLs and editors, or to give an agent one shell that keeps its state between commands. To run a command to completion and get its exit code without a terminal, use [process execution](./process-execution.md#execute-commands) instead.

## Contents

- [Use cases](#use-cases)
- [Start PTY session](#start-pty-session)
- [Name PTY session](#name-pty-session)
- [Configure shell, user, and timeout](#configure-shell-user-and-timeout)
- [Connect to PTY session](#connect-to-pty-session)
- [List PTY sessions](#list-pty-sessions)
- [Get PTY session info](#get-pty-session-info)
- [Kill PTY session](#kill-pty-session)
- [Resize PTY session](#resize-pty-session)
- [Send input](#send-input)
- [Read output](#read-output)
- [Replay output from a cursor](#replay-output-from-a-cursor)
- [Wait for completion](#wait-for-completion)
- [Interactive commands](#interactive-commands)
- [Long-running processes](#long-running-processes)
- [Resource management](#resource-management)
- [Permissions](#permissions)

## Use cases

PTY sessions are used when a program expects a real terminal.

- **Interactive development.** REPLs, debuggers, and editors that read keystrokes and redraw the screen run in a PTY session. The virtual terminal gives them a terminal size and line discipline, as a real terminal does. The terminal starts at 80 columns by 24 rows unless the start request sets a size.

- **Terminals in web applications.** A browser terminal connects to a PTY session, sends keystrokes, and resizes the session with the window. On each resize, the program in the terminal receives a window size change signal and can redraw. Browsers authenticate the WebSocket connection with the daytona_token query parameter.

- **Builds and tests.** A PTY session runs compilers, test runners, and deploy tools that show progress or colors only when attached to a terminal. A wait for completion returns its exit code, and the CLI exits with the same code. If the wait time elapses first, the result reports a timeout with no exit code, and the session keeps running.

- **Reconnects.** A client that reconnects replays the output from a cursor and sees what it missed. Every output frame carries a cursor, and a read with a cursor returns only the frames after it. Retention can evict old output, and a cursor into evicted output fails.

- **Terminal agents.** An agent works in one interactive shell that keeps its working directory and variables between commands. It reads the output as a terminal shows it, including escape sequences. When a session timeout elapses, the session is killed and reports that it timed out.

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
	handle, err := sandbox.PTY().Start(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(handle.ID())
}
```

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

	_, err = sandbox.PTY().Start(ctx, "python3 -i", &daytona.PTYOptions{
		Terminal: &daytona.TerminalSize{Cols: 100, Rows: 40},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `command` | Sets the command that runs in the terminal.<br />**Default:** an interactive shell |
| `Cwd` | Sets the working directory of the command. |
| `Env` | Sets environment variables for the command. |
| `KeepLogs` | Sets how long the record and output are kept after the session exits.<br />**Default:** `daytona.ProcessKeepLogsUntilCleanup`<br />**Value:** `daytona.ProcessKeepLogsUntilCleanup`, `daytona.ProcessKeepLogsOnExitTTL`, or `daytona.ProcessKeepLogsNone` |
| `Name` | Sets a name that replaces the session ID in requests while the session runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |
| `Terminal` | Sets the terminal size in columns and rows.<br />**Default:** `&daytona.TerminalSize{Cols: 80, Rows: 24}`<br />**Minimum:** `1` for Cols and Rows<br />**Maximum:** `65535` for Cols and Rows, or `32767` on Windows |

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

	_, err = sandbox.PTY().Start(ctx, "", &daytona.PTYOptions{Name: "dev-shell"})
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

	_, err = sandbox.PTY().Start(ctx, "", &daytona.PTYOptions{
		Shell:            "/bin/bash",      // default: login shell, then bash, zsh, sh (Windows: pwsh.exe, then powershell.exe)
		User:             "root",           // run as another user
		ExecutionTimeout: 10 * time.Minute, // SIGKILL after 10 minutes; Wait reports reason timed_out
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `ExecutionTimeout` | Sets how long the session can run before Daytona kills it.<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |
| `Shell` | Sets the shell that runs the session.<br />**Default:** on Linux and macOS, the login shell of the user, or the first of `"bash"`, `"zsh"`, and `"sh"` in the image, and on Windows, `"pwsh.exe"`, or `"powershell.exe"` when PowerShell 7 is missing<br />**Format:** a path, or a name looked up on PATH |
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

	connection, err := sandbox.PTY().Connect(ctx, processID)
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

	processes, err := sandbox.PTY().List(ctx)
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

	info, err := handle.Get(ctx)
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

## Kill PTY session

Kill a PTY session to stop its processes and remove it. A signal stops a process, or asks the process to stop and leaves the choice to its program.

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

	handle, err := sandbox.PTY().Start(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Sends SIGTERM, then SIGKILL after 5 seconds if the session is still running
	if err := handle.Kill(ctx, &daytona.KillProcessOptions{EscalateAfter: new(5 * time.Second)}); err != nil {
		log.Fatal(err)
	}

	// Removes the process record and logs
	if err := handle.Delete(ctx); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `EscalateAfter` | Sets how long to wait before sending the escalation signal to a session that still runs.<br />**Minimum:** `0`<br />**Maximum:** `10*time.Minute`<br />**Format:** a pointer to time.Duration |
| `EscalateTo` | Sets the escalation signal.<br />**Default:** `daytona.ProcessSignalKill`<br />**Value:** `daytona.ProcessSignalTerminate`, `daytona.ProcessSignalKill`, `daytona.ProcessSignalInterrupt`, `daytona.ProcessSignalHangup`, `daytona.ProcessSignalQuit`, `daytona.ProcessSignalUser1`, or `daytona.ProcessSignalUser2` |
| `Signal` | Sets the signal to send.<br />**Default:** `daytona.ProcessSignalTerminate`<br />**Value:** `daytona.ProcessSignalTerminate`, `daytona.ProcessSignalKill`, `daytona.ProcessSignalInterrupt`, `daytona.ProcessSignalHangup`, `daytona.ProcessSignalQuit`, `daytona.ProcessSignalUser1`, or `daytona.ProcessSignalUser2` |

### Delete a PTY session

Delete a PTY session to stop it and remove its record in one step. A delete combines the stop of a process with the removal of what the sandbox kept about it.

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

	if err := sandbox.PTY().Delete(ctx, handle.ID()); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the PTY session to delete.<br />**Required**<br />**Format:** a process ID, or the name of a running process |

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

	if err := handle.Resize(ctx, daytona.TerminalSize{Cols: 150, Rows: 40}); err != nil {
		log.Fatal(err)
	}

	// Resize through an open terminal connection
	connection, err := sandbox.PTY().Connect(ctx, handle.ID())
	if err != nil {
		log.Fatal(err)
	}
	defer connection.Close()
	if err := connection.Resize(ctx, daytona.TerminalSize{Cols: 120, Rows: 30}); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `size` | Sets the terminal size in columns and rows.<br />**Required** |
| `id` | Sets the PTY session that Connect opens a terminal connection to.<br />**Required**<br />**Format:** a process ID |
| `Cols` | Sets the number of terminal columns.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535`, or `32767` on Windows |
| `Rows` | Sets the number of terminal rows.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535`, or `32767` on Windows |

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

	if _, err := handle.Write(ctx, []byte("ls -la\n")); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `data` | Sets the input to send to the terminal.<br />**Required**<br />**Format:** a byte slice |

## Read output

Read output to get what a PTY session wrote to its terminal. Terminal output is a stream of bytes that holds text and the escape sequences that set colors and move the cursor.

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

	page, err := handle.LogPage(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	for _, frame := range page.Items {
		fmt.Print(frame.Data)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Encoding` | Sets the encoding of the frame data.<br />**Default:** `daytona.LogEncodingText`<br />**Value:** `daytona.LogEncodingText` or `daytona.LogEncodingBase64` |
| `Limit` | Sets the number of log frames in a page.<br />**Default:** `0`<br />**Value:** `0` to `5000`, with `0` for the server default of 1000 frames and larger values clamped to `5000` |

## Replay output from a cursor

Replay output from a cursor to continue reading where an earlier read stopped. A cursor marks a position in a stream, so a reader that stores it resumes there instead of from the start.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	handle, err := sandbox.PTY().Start(ctx, "ls -la", nil)
	if err != nil {
		log.Fatal(err)
	}
	if _, err := handle.Wait(ctx, &daytona.WaitProcessOptions{Timeout: 30 * time.Second}); err != nil {
		log.Fatal(err)
	}

	// Read the first frame and keep its cursor
	first, err := handle.LogPage(ctx, &daytona.ProcessLogsOptions{Limit: 1})
	if err != nil {
		log.Fatal(err)
	}
	cursor := first.Items[0].Cursor

	// Every frame carries a cursor; reading resumes strictly after it. An empty page means the read has caught up
	for {
		page, err := handle.LogPage(ctx, &daytona.ProcessLogsOptions{Cursor: cursor})
		if err != nil {
			log.Fatal(err)
		}
		if len(page.Items) == 0 {
			break
		}
		for _, frame := range page.Items {
			fmt.Print(frame.Data)
			cursor = frame.Cursor
		}
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cursor` | Sets the cursor that the read continues after.<br />**Format:** a log cursor |

## Wait for completion

Wait for completion to block until a PTY session exits. A program that waits for a process learns when the process ended and how, from its exit code or from the signal that stopped it.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	handle, err := sandbox.PTY().Start(ctx, "ls -la", nil)
	if err != nil {
		log.Fatal(err)
	}

	result, err := handle.Wait(ctx, &daytona.WaitProcessOptions{Timeout: 30 * time.Second})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(result.Reason)
	if result.ExitCode != nil {
		fmt.Println(*result.ExitCode)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Timeout` | Sets how long Wait waits for the session to exit.<br />**Default:** no limit<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |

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

	connection, err := sandbox.PTY().Create(ctx, "", nil)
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
		if _, err := connection.Write([]byte(command + "\n")); err != nil {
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

	if _, err := connection.Write([]byte("for i in $(seq 1 100); do echo \"Line $i\"; sleep 1; done\n")); err != nil {
		log.Fatal(err)
	}

	time.Sleep(5 * time.Second)
	if _, err := connection.Write([]byte("\x03")); err != nil { // Ctrl+C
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

## Resource management

Resource management is the release of what a program holds once the program no longer needs it, such as memory and files. A resource that is never released stays reserved, and leaks of this kind add up until no space is left.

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
	if err := run(context.Background()); err != nil {
		log.Fatal(err)
	}
}

func run(ctx context.Context) error {
	client, err := daytona.New()
	if err != nil {
		return err
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		return err
	}

	connection, err := sandbox.PTY().Create(ctx, "", nil)
	if err != nil {
		return err
	}
	handle := connection.Handle()
	defer handle.Delete(context.WithoutCancel(ctx))
	defer connection.Close()

	if _, err := connection.Write([]byte("echo hello\n")); err != nil {
		return err
	}
	if _, err := connection.Write([]byte("exit\n")); err != nil {
		return err
	}
	_, err = handle.Wait(ctx, &daytona.WaitProcessOptions{Timeout: 10 * time.Second})
	return err
}
```

## Permissions

A PTY session runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                       |
| --------------------- | ------------------------------------------------ |
| **`write:sandboxes`** | Start, connect to, resize, and kill PTY sessions |
