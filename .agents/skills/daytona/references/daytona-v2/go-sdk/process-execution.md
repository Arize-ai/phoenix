# Process Execution (Go SDK)

Run shell commands and manage long-running processes in your sandboxes.

Process execution is the running of shell commands and programs inside a sandbox, from one-off commands that return an exit code to long-running servers in the background. A package install or a build changes the sandbox and not the application that sent it.

Daytona runs shell commands and long-running processes inside a sandbox, isolated from the application that sends them. Each process belongs to the sandbox that runs it and lasts until it exits or is stopped, and its record holds its state and logs.

Use process execution to build and test code, or to give an agent shell commands as tools. To run code in a language kernel, see [code execution](./code-execution.md), and for an interactive terminal, see [pseudo terminal (PTY)](./pty.md).

## Contents

- [Use cases](#use-cases)
- [Command execution](#command-execution)
- [Process control](#process-control)
- [Session operations](#session-operations)
- [Resource management](#resource-management)
- [Permissions](#permissions)

## Use cases

Process execution is used for shell commands and programs rather than code snippets.

- **Build and test.** Package installs, compilers, and test runners run in the sandbox, and their exit code and output return to the application.

- **Agent tools.** An agent runs shell commands as tools and reads their results. The commands run inside the sandbox, isolated from the application that hosts the agent. Code snippets for a language kernel run through code execution instead.

- **Servers and workers.** A web server or worker starts as a background process, and the application checks its state, reads its logs, or stops it through its handle. A process keeps its record and logs after it exits, so the application reads how it ended.

- **Multi-step shell work.** A session keeps the working directory and environment variables, so a sequence of commands runs as it does in one terminal. Commands in a session run one at a time and in order.

- **Reconnects.** An application reconnects to a process it started earlier and continues to read its output. Any client with the sandbox ID and the process ID can wait for the process, read its logs, or stop it.

## Command execution

Command execution is the running of a single command until it exits, with its exit code and output returned to the program that sent the command. The caller waits for the result and acts on it, for example by stopping a build when a test fails.

### Execute commands

Execute a command to run it to completion and get its result. A command is a line of shell input that starts a program. For supported outbound HTTPS credentials, [attach project secrets](./secrets.md#use-a-secret-in-a-sandbox) instead of passing raw keys through command arguments, environment variables, or files.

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

	response, err := sandbox.Exec(ctx, "ls -la", nil) // [!code highlight] [!code word:Exec:1]
	if err != nil {
		log.Fatal(err)
	}
	if response.ExitCode != nil {
		fmt.Println(*response.ExitCode, response.Stdout)
	}

	// Run an argument list without a shell, so no shell interpolation applies to its values
	args, err := sandbox.ExecArgs(ctx, []string{"ls", "-la", "/home/daytona"}, nil) // [!code highlight] [!code word:ExecArgs:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(args.Stdout)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `argv` | Sets the program and its arguments that ExecArgs runs without a shell.<br />**Required**<br />**Format:** a list whose first item is a non-empty executable |
| `Cwd` | Sets the working directory of the command.<br />**Default:** the WORKDIR of the image, or the home directory of the sandbox's default user when the image sets none or `/` |
| `Env` | Sets environment variables for the command. |
| `ExecutionTimeout` | Sets how long the command can run before Daytona stops it.<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |
| `Timeout` | Sets how long Exec waits for the command to exit.<br />**Default:** no limit<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Limits:** The log of a process keeps at most 8 MiB of output and drops the oldest output first.
> - **Effects:** If Timeout elapses first, the result holds no exit code and the command keeps running. Output that a background child writes more than 2 seconds after the command exits is not recorded.

### Set the user and shell

Set the user and shell to control which account runs a command and which program interprets it. An operating system user owns the processes it starts, and a shell is the program that parses a command line and starts the programs that it names.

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

	// [!code word:Shell:1]
	response, err := sandbox.Process().Run(ctx, "whoami", &daytona.ExecOptions{User: "nobody", Shell: "bash"}) // [!code highlight] [!code word:User:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(response.Output)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Login` | Starts the shell as a login shell.<br />**Only with:** a command string |
| `Shell` | Sets the shell that runs the command.<br />**Default:** `"bash"`, or `"sh"` if bash is not installed<br />**Format:** a path, or a name looked up on PATH<br />**Only with:** a command string |
| `User` | Sets the OS user that runs the command. |

### Update the environment

Update the environment to change the variables that new processes start with. Environment variables are named values that a process inherits from the process that starts it, and programs read them for settings such as paths and log levels.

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

	// Processes started after this call inherit the change
	err = sandbox.UpdateEnv(ctx, map[string]string{"LOG_LEVEL": "debug"}, &daytona.UpdateEnvOptions{Unset: []string{"HTTP_PROXY"}}) // [!code highlight] [!code word:sandbox.UpdateEnv:1]
	if err != nil {
		log.Fatal(err)
	}

	response, err := sandbox.Process().Run(ctx, "echo $LOG_LEVEL", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(response.Stdout)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `env` | Adds or replaces environment variables.<br />**Required**<br />**Maximum:** under 128 KiB per KEY=VALUE entry, 1 MiB for all variables added to the sandbox<br />**Format:** non-empty names without =, NUL, or line breaks, not starting with RLP_ or DAYTONA_, and not in Unset, and values without NUL |
| `Unset` | Removes environment variables set by an earlier update or when the sandbox was created.<br />**Format:** names in the same format as in env, and not in env |

> **Notes:**
>
> - **Effects:** Running processes and existing sessions keep the environment they started with.

### Execute interactive commands

Execute an interactive command to send it input while it runs. Standard input, or stdin, is the stream a program reads its input from, and closing it signals the end of the input.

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

	handle, err := sandbox.Process().Start(ctx, "tr a-z A-Z", &daytona.ProcessStartOptions{ // [!code highlight]
		Stdin: daytona.ProcessStdinOpen, // [!code highlight] [!code word:ProcessStdinOpen:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// Send input to the command, then end it
	if _, err := handle.Write(ctx, []byte("hello\n")); err != nil { // [!code highlight] [!code word:Write:1]
		log.Fatal(err)
	}
	if err := handle.CloseStdin(ctx); err != nil { // [!code highlight] [!code word:CloseStdin:1]
		log.Fatal(err)
	}

	wait, err := handle.Wait(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	page, err := handle.LogPage(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	for _, frame := range page.Items {
		fmt.Printf("[%s]: %s\n", frame.Channel, frame.Data)
	}
	if wait.ExitCode != nil {
		fmt.Println(*wait.ExitCode)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Stdin` | Sets whether the command accepts input after it starts.<br />**Default:** `daytona.ProcessStdinClosed`<br />**Value:** `daytona.ProcessStdinOpen` or `daytona.ProcessStdinClosed` |

> **Notes:**
>
> - **Compatibility:** Exec and Run cannot open stdin, so start the command with Start.
> - **Effects:** The logs call returns one page of at most 1,000 frames by default, so pass its next cursor to read the rest.

## Process control

Process control is the management of a program after it starts, while it runs in the background. The program that started a process keeps its identifier and uses it to observe or end the process.

### Start a background process

Start a background process to run a program without waiting for it to exit. A background process runs alongside the program that started it, which goes on with other work.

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

	handle, err := sandbox.Process().Start(ctx, "python -m http.server 8000", &daytona.ProcessStartOptions{Tag: "web"}) // [!code highlight] [!code word:Process().Start:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(handle.ID())

	// Start an argument list without a shell
	worker, err := sandbox.Process().StartArgs(ctx, []string{"python", "-m", "http.server", "8001"}, &daytona.ProcessStartOptions{Tag: "web"}) // [!code highlight] [!code word:Process().StartArgs:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(worker.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `argv` | Sets the program and its arguments that StartArgs starts without a shell.<br />**Required**<br />**Format:** a list whose first item is a non-empty executable |
| `Cwd` | Sets the working directory of the process.<br />**Default:** the WORKDIR of the image, or the home directory of the sandbox's default user when the image sets none or `/` |
| `Env` | Sets environment variables for the process. |
| `ExecutionTimeout` | Sets how long the process can run before Daytona stops it.<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |
| `Tag` | Groups the process with others for listing and stopping by tag.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period |

> **Notes:**
>
> - **Limits:** The log of a process keeps at most 8 MiB of output and drops the oldest output first. By default, the record of a process expires 10 to 11 minutes after the process exits.

### List processes

List processes to see what runs in a sandbox and what has finished. A process list is a snapshot of the processes of a sandbox at one moment, the running and the finished alike.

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

	running := &daytona.ListProcessesOptions{State: daytona.ProcessListStateRunning}
	for info, err := range sandbox.Process().ListAll(ctx, running) { // [!code highlight] [!code word:Process().ListAll:1]
		if err != nil {
			log.Fatal(err)
		}
		fmt.Println(info.ID, info.Name, info.State)
	}

	// Only the processes started with the tag
	web, err := sandbox.Process().List(ctx, &daytona.ListProcessesOptions{Tag: "web"}) // [!code highlight] [!code word:Process().List:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(len(web.Items))
}
```

| **Parameter** | **Description** |
| --- | --- |
| `State` | Filters by state.<br />**Default:** `daytona.ProcessListStateAll`<br />**Value:** `daytona.ProcessListStateRunning`, `daytona.ProcessListStateTerminal`, or `daytona.ProcessListStateAll` |
| `Tag` | Filters by tag. |

> **Notes:**
>
> - **Effects:** The list also holds the entrypoint process of the sandbox. It leaves out processes whose records expired or were deleted.

### Process states

Process states are the stages a process passes through from its creation to its end. A finished process records how it ended, such as a normal exit with an exit code or a stop by a signal.

The states of a process in a sandbox are the stages of its record, which exists from the moment the process is requested, before it runs. After the process finishes, the record keeps its final state until the record itself is removed.

Check the state and the end reason of a process to tell a normal exit from a failure. To act as soon as a process ends, [wait for it](#wait-for-a-process) instead of reading its state again.

| **State**          | **Meaning**                                                                                           |
| ------------------ | ----------------------------------------------------------------------------------------------------- |
| **`starting`**     | The record exists; the process has not been spawned yet. A command in a session stays in this state while the commands ahead of it finish. A [code execution](./code-execution.md) stays in it while its language kernel is installed and started, with progress reported on the `setup` log channel. |
| **`provisioning`** | Reserved. The API and the SDK types define this state, and no process enters it.                      |
| **`running`**      | The process has a PID and is executing.                                                               |
| **`terminal`**     | The process has finished. `reason`, `exitCode`, and `signal` describe how.                            |

| **Reason**      | **Meaning**                                                                                                   |
| --------------- | ------------------------------------------------------------------------------------------------------------- |
| **`exited`**    | Exited on its own; `exitCode` is set. A code execution that raised an exception exits with `1`.               |
| **`signaled`**  | Killed by a signal; `signal` is set. The SDKs and the CLI report bare names (`TERM`, `KILL`), and the API reports `SIGTERM`, `SIGKILL`. |
| **`timed_out`** | The `timeoutMs` set at start elapsed and the process was stopped. A standalone process reports `signal` as `SIGKILL`, and a command in a session reports no signal. Also returned by `wait` itself when its own long-poll window elapses first, with no `exitCode`. |
| **`lost`**      | The process disappeared without the daemon observing its exit, for example after a sandbox stop and start, or when its session was deleted while it was still running. |
| **`failed`**    | The process could not be started or ran into a daemon-side error.                                             |

### Wait for a process

Wait for a process to get its result once it finishes. A wait holds the caller until the process ends, and then reports how the process ended.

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

	handle, err := sandbox.Process().Start(ctx, "pip install requests", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Wait up to 2 minutes; without Timeout, Wait blocks until the process is terminal
	result, err := handle.Wait(ctx, &daytona.WaitProcessOptions{Timeout: 2 * time.Minute}) // [!code highlight] [!code word:handle.Wait:1]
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
| `Timeout` | Sets how long Wait waits for the process to exit.<br />**Default:** no limit<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Effects:** If Timeout elapses first, the result has the reason `timed_out` and no exit code, and the process keeps running.

### Stop a process

Stop a process to end it before it finishes. A signal is a message the operating system sends to a process. Most programs exit on the terminate signal, and the kill signal ends a process at once.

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

	handle, err := sandbox.Process().Start(ctx, "python -m http.server 8000", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Sends SIGTERM
	if err := handle.Kill(ctx, nil); err != nil { // [!code highlight] [!code word:Kill:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `EscalateAfter` | Sets how long to wait before sending the escalation signal to a process that still runs.<br />**Minimum:** `0`<br />**Maximum:** `10*time.Minute`<br />**Format:** a pointer to time.Duration |
| `EscalateTo` | Sets the escalation signal.<br />**Default:** `daytona.ProcessSignalKill`<br />**Value:** `daytona.ProcessSignalTerminate`, `daytona.ProcessSignalKill`, `daytona.ProcessSignalInterrupt`, `daytona.ProcessSignalHangup`, `daytona.ProcessSignalQuit`, `daytona.ProcessSignalUser1`, or `daytona.ProcessSignalUser2`<br />**Only with:** EscalateAfter |
| `Signal` | Sets the signal to send.<br />**Default:** `daytona.ProcessSignalTerminate`<br />**Value:** `daytona.ProcessSignalTerminate`, `daytona.ProcessSignalKill`, `daytona.ProcessSignalInterrupt`, `daytona.ProcessSignalHangup`, `daytona.ProcessSignalQuit`, `daytona.ProcessSignalUser1`, or `daytona.ProcessSignalUser2` |

> **Notes:**
>
> - **Effects:** The terminate and kill signals also reach every process that the process started, including detached ones.

### Stop processes by tag

Stop processes by tag to end a group of related processes in one call. A tag is a label attached to related processes, so that they can be found and handled as one group.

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

	for _, command := range []string{"python -m http.server 8000", "python -m http.server 8001"} {
		if _, err := sandbox.Process().Start(ctx, command, &daytona.ProcessStartOptions{Tag: "web"}); err != nil {
			log.Fatal(err)
		}
	}

	// [!code word:"web":1]
	stopped, err := sandbox.Process().KillAll(ctx, "web", &daytona.KillAllProcessesOptions{Timeout: 30 * time.Second}) // [!code highlight] [!code word:Process().KillAll:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(stopped)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `tag` | Sets the tag of the processes to stop.<br />**Required** |
| `Timeout` | Sets how long the call waits for the processes to exit.<br />**Default:** `10*time.Second`<br />**Minimum:** more than `0`<br />**Maximum:** `60*time.Second`<br />**Format:** a time.Duration |

> **Notes:**
>
> - **Effects:** The request also stops every process that the tagged processes started, and keeps their records and logs. The result leaves out processes whose records expired, so an empty result does not mean that nothing stopped.
> - **Recovery:** If the timeout elapses before every process exits, send the request again.

### Reconnect to a process

Reconnect to a process to control it from a client other than the one that started it. Reconnecting attaches a new client to a running process through an identifier that the first client kept.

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

	// Worker A: start the process and persist the handle
	handle, err := sandbox.Process().Start(ctx, "pip install requests", nil)
	if err != nil {
		log.Fatal(err)
	}
	saved := handle.ToJSON() // {SandboxID: "...", ProcessID: "...", Kind: "exec"} // [!code highlight] [!code word:ToJSON:1]

	// Worker B: reconnect and wait for the same process
	reconnected, err := sandbox.Process().ConnectIdentity(saved) // [!code highlight] [!code word:Process().ConnectIdentity:1]
	if err != nil {
		log.Fatal(err)
	}
	if _, err := reconnected.Wait(ctx, nil); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `identity` | Sets the process that ConnectIdentity reconnects to.<br />**Required**<br />**Format:** the ProcessHandleJSON from ToJSON() |

> **Notes:**
>
> - **Compatibility:** ConnectIdentity accepts a saved handle only on the sandbox that started the process.
> - **Limits:** By default, the record of a process expires 10 to 11 minutes after the process exits.
> - **Effects:** ConnectIdentity sends no request, so a wrong ID shows only at the first call on the handle.

### Entrypoint process

An entrypoint process is the program that an image names to run when a sandbox starts from it. An image names it so that every instance started from the image runs the same program first.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Logs** tab
4. Open the **Entrypoint** tab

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

	// Entrypoint process details
	info, err := sandbox.Process().Get(ctx, "entrypoint") // [!code highlight] [!code word:"entrypoint":1]
	if err != nil {
		log.Fatal(err)
	}
	if len(info.Argv) > 0 {
		fmt.Println("Command:", info.Argv)
	} else {
		fmt.Println("Command:", info.ShellCommand)
	}

	// Entrypoint logs
	handle, err := sandbox.Process().Connect("entrypoint") // [!code highlight] [!code word:"entrypoint":1]
	if err != nil {
		log.Fatal(err)
	}
	page, err := handle.LogPage(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	for _, frame := range page.Items {
		fmt.Printf("[%s]: %s\n", frame.Channel, frame.Data)
	}

	// Control-plane entrypoint logs
	logs, err := sandbox.EntrypointLogs(ctx) // [!code highlight] [!code word:EntrypointLogs:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(logs)
}
```

> **Notes:**
>
> - **Compatibility:** The entrypoint process cannot be stopped, deleted, or sent input.

## Session operations

A session is a long-lived shell that runs the commands sent to it. Its commands run one at a time, in order, and share shell state, such as the working directory and exported variables.

### Create a session

Create a session to get a shell that keeps its state across commands. A shell starts with a working directory and a set of environment variables, and the commands it runs inherit both.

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

	session, err := sandbox.Process().CreateSession(ctx, &daytona.CreateSessionOptions{ // [!code highlight] [!code word:Process().CreateSession:1]
		Cwd:  "/tmp", // [!code highlight]
		Env:  map[string]string{"CI": "1"}, // [!code highlight]
		Name: "build-session", // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(session.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cwd` | Sets the working directory of the shell.<br />**Default:** the WORKDIR of the image, or the home directory of the sandbox's default user when the image sets none or `/` |
| `Env` | Sets environment variables for the shell. |
| `Login` | Starts the shell as a login shell. |
| `Name` | Sets a name that replaces the session ID in requests while the session runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |
| `Shell` | Sets the shell of the session.<br />**Default:** `"bash"`, or `"sh"` if bash is not installed<br />**Format:** a path or name of a POSIX shell<br />**Value:** `bash`, `sh`, `dash`, `zsh`, or `ksh` |
| `Tag` | Sets the tag that every command in the session takes.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period |

> **Notes:**
>
> - **Limits:** A session lasts until it is deleted or the sandbox stops, and it survives pause and resume.
> - **Effects:** Every command in the session runs with the working directory and environment of the session, and cannot set its own.

### Execute session commands

Execute session commands to run a sequence of commands in the same shell. A shell keeps the changes that one command makes, such as a new working directory or an exported variable, and the next command that runs in the shell sees them.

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

	session, err := sandbox.Process().CreateSession(ctx, nil)
	if err != nil {
		return err
	}
	defer session.Delete(context.WithoutCancel(ctx))

	// Shell state persists between commands
	if _, err := session.Run(ctx, "cd /tmp && export STAGE=dev", nil); err != nil { // [!code highlight] [!code word:session.Run:1]
		return err
	}
	result, err := session.Run(ctx, "pwd && echo $STAGE", &daytona.SessionRunOptions{ExecutionTimeout: 30 * time.Second}) // [!code highlight] [!code word:session.Run:1]
	if err != nil {
		return err
	}
	fmt.Println(result.Stdout)

	// Interrupt one command; the session keeps running
	command, err := session.Start(ctx, "sleep 600", nil)
	if err != nil {
		return err
	}
	return command.Kill(ctx, &daytona.KillProcessOptions{Signal: daytona.ProcessSignalInterrupt})
}
```

| **Parameter** | **Description** |
| --- | --- |
| `ExecutionTimeout` | Sets how long the command can run before Daytona stops it.<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |
| `Name` | Sets a name for the command process.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |
| `Timeout` | Sets how long Run waits for the command to exit.<br />**Default:** no limit<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Effects:** Commands in a session run one at a time and in order, so a command waits for the commands ahead of it. A command runs inside the shell of the session, so `exit` ends the session and `return` ends only the command.
> - **Recovery:** If a command still runs 5 seconds after its execution timeout and the session ends, create a new session.

### Reconnect to a session

Reconnect to a session to run commands in it from a client other than the one that created it. Reconnecting attaches a new client to a running shell through an identifier the first client kept.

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

	// Worker A: create the session and persist it
	session, err := sandbox.Process().CreateSession(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	if _, err := session.Run(ctx, "cd /tmp", nil); err != nil {
		log.Fatal(err)
	}
	saved := session.ToJSON() // {SandboxID: "...", SessionID: "..."} // [!code highlight] [!code word:ToJSON:1]

	// Worker B: reconnect and run in the same shell
	reconnected, err := sandbox.Process().ConnectSessionIdentity(saved) // [!code highlight] [!code word:Process().ConnectSessionIdentity:1]
	if err != nil {
		log.Fatal(err)
	}
	result, err := reconnected.Run(ctx, "pwd", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(result.Stdout)

	// Reconnect with the session ID alone, when the sandbox is already known
	byID, err := sandbox.Process().ConnectSession(saved.SessionID) // [!code highlight] [!code word:Process().ConnectSession:1]
	if err != nil {
		log.Fatal(err)
	}
	if _, err := byID.Run(ctx, "ls", nil); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `identity` | Sets the session that ConnectSessionIdentity reconnects to.<br />**Required**<br />**Format:** the SessionJSON from ToJSON() |
| `id` | Sets the session that ConnectSession reconnects to in this sandbox.<br />**Required**<br />**Format:** a session ID |

> **Notes:**
>
> - **Compatibility:** ConnectSessionIdentity accepts a saved session only on the sandbox that created it.
> - **Limits:** A session lasts until it is deleted or the sandbox stops, and it survives pause and resume.
> - **Effects:** ConnectSessionIdentity and ConnectSession send no request, so a wrong ID shows only at the first command.

### Get session status

Get session status to see whether a session still runs and where its shell works. A shell tracks its current working directory, which changes with each command that changes directory.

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

	session, err := sandbox.Process().CreateSession(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	if _, err := session.Run(ctx, "cd /tmp", nil); err != nil {
		log.Fatal(err)
	}

	info, err := session.Get(ctx) // [!code highlight] [!code word:Get:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(info.State, info.Cwd)

	listed, err := sandbox.Process().List(ctx, &daytona.ListProcessesOptions{SessionID: session.ID()})
	if err != nil {
		log.Fatal(err)
	}
	for _, proc := range listed.Items {
		fmt.Printf("Process: %s, Command: %s\n", proc.ID, proc.ShellCommand)
		if proc.ExitCode != nil {
			fmt.Printf("Exit Code: %d\n", *proc.ExitCode)
		}
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `SessionID` | Filters by the session that the processes ran in. |

> **Notes:**
>
> - **Limits:** By default, the record of a command expires 10 to 11 minutes after the command exits.
> - **Effects:** The session record holds the working directory of the shell after its last command, and each command record holds the directory it started in. The list holds the commands of the session in the order they were sent.

### List sessions

List sessions to find the shell sessions in a sandbox and their states. A session list is a process list narrowed to shells, the running and the finished alike.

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

	if _, err := sandbox.Process().CreateSession(ctx, nil); err != nil {
		log.Fatal(err)
	}

	// [!code word:ProcessKindSession:1]
	sessions, err := sandbox.Process().List(ctx, &daytona.ListProcessesOptions{Kind: daytona.ProcessKindSession}) // [!code highlight] [!code word:Process().List:1]
	if err != nil {
		log.Fatal(err)
	}
	for _, proc := range sessions.Items {
		fmt.Println(proc.ID, proc.State)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Kind` | Filters by process kind.<br />**Value:** `daytona.ProcessKindExec`, `daytona.ProcessKindPTY`, `daytona.ProcessKindCode`, or `daytona.ProcessKindSession` |

> **Notes:**
>
> - **Effects:** The list also holds sessions that ended, so check the state of each.

### Get session command

Get a session command to read the details of one command that a session ran. Each command that a shell runs ends with its own exit code, separate from the shell itself.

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

	session, err := sandbox.Process().CreateSession(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	if _, err := session.Run(ctx, "echo hello", nil); err != nil {
		log.Fatal(err)
	}

	listed, err := sandbox.Process().List(ctx, &daytona.ListProcessesOptions{SessionID: session.ID()})
	if err != nil {
		log.Fatal(err)
	}
	command, err := sandbox.Process().Get(ctx, listed.Items[0].ID) // [!code highlight] [!code word:Process().Get:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Command: %s\n", command.ShellCommand)
	if command.ExitCode != nil {
		fmt.Printf("Exit Code: %d\n", *command.ExitCode)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the command process that Get returns.<br />**Required**<br />**Format:** a process ID, or the name of a running process |

> **Notes:**
>
> - **Limits:** By default, the record of a command expires 10 to 11 minutes after the command exits.
> - **Effects:** A command in a session has no PID of its own, and the session record holds the PID of the shell.

### Delete a session

Delete a session to end its shell when the work in the session is done. Ending a shell also ends the commands that the shell started and that still run.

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

	session, err := sandbox.Process().CreateSession(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}

	if err := session.Delete(ctx); err != nil { // [!code highlight] [!code word:Delete:1]
		log.Fatal(err)
	}
}
```

> **Notes:**
>
> - **Effects:** The request also ends a command that still runs in the session, and deletes the records and logs of every command in the session.

## Resource management

Resource management is the release of what a program holds once the program no longer needs it, such as memory and files. A resource that is never released stays reserved, and leaks of this kind add up until no space is left.

**main.go:**

```go
package main

import (
	"context"
	"log"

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

	handle, err := sandbox.Process().Start(ctx, "sleep 3600", &daytona.ProcessStartOptions{
		Name:     "my-process",
		KeepLogs: daytona.ProcessKeepLogsUntilCleanup,
	})
	if err != nil {
		return err
	}
	defer handle.Delete(context.WithoutCancel(ctx)) // kills the process if it is still running // [!code highlight] [!code word:Delete:1]

	// Do work...

	// Another client deletes a process by its ID or name
	other, err := sandbox.Process().Start(ctx, "sleep 3600", &daytona.ProcessStartOptions{
		Name:     "other-process",
		KeepLogs: daytona.ProcessKeepLogsUntilCleanup,
	})
	if err != nil {
		return err
	}
	return sandbox.Process().Delete(ctx, other.ID()) // [!code highlight] [!code word:Process().Delete:1]
}
```

| **Parameter** | **Description** |
| --- | --- |
| `KeepLogs` | Sets how long the sandbox keeps the process record and its log.<br />**Default:** `daytona.ProcessKeepLogsOnExitTTL`<br />**Value:** `daytona.ProcessKeepLogsUntilCleanup`, `daytona.ProcessKeepLogsOnExitTTL`, or `daytona.ProcessKeepLogsNone` |
| `Name` | Sets a name that replaces the process ID in requests while the process runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |
| `id` | Sets the process that Delete stops and removes.<br />**Required**<br />**Format:** a process ID or name |

> **Notes:**
>
> - **Effects:** The request stops a process that still runs, then removes its record and logs, so its ID no longer resolves.

## Permissions

Process execution runs through the toolbox of a sandbox. Toolbox access is governed by one project permission, and access to the control-plane entrypoint logs by another. You can grant both permissions to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants toolbox access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                                        |
| --------------------- | ----------------------------------------------------------------- |
| **`write:sandboxes`** | Run commands, processes, and sessions, and update the environment |
| **`read:sandboxes`**  | Read the control-plane entrypoint logs                            |
