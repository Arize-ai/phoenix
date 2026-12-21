# Pseudo Terminal (TypeScript SDK)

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Without a command the PTY runs an interactive shell; the terminal defaults to 80x24
const handle = await sandbox.pty.start() // [!code highlight] [!code word:pty.start:1]
console.log(handle.id)
```

> **Notes:**
>
> - **Effects:** The request starts the session without connecting to its terminal, so [connect to it](#connect-to-pty-session) to send keystrokes and read output. The program sees TERM `xterm-256color` unless env sets it.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.pty.start('python3 -i', { // [!code highlight] [!code word:pty.start:1]
  terminal: { cols: 100, rows: 40 }, // [!code highlight]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `command` | Sets the command that runs in the terminal.<br />**Default:** an interactive shell |
| `cwd` | Sets the working directory of the command.<br />**Default:** the WORKDIR of the image, or the home directory of the sandbox's default user when the image sets none or `/` |
| `env` | Sets environment variables for the command. |
| `executionTimeoutSeconds` | Sets how many seconds the session can run before Daytona kills it.<br />**Value:** `0` for no limit |
| `keepLogs` | Sets how long the sandbox keeps the process record and its log.<br />**Default:** `'until_cleanup'`<br />**Value:** `until_cleanup`, `on_exit_ttl`, or `none` |
| `login` | Starts the shell as a login shell. |
| `name` | Sets a name that replaces the session ID in requests while the session runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |
| `shell` | Sets the shell that runs the session.<br />**Default:** the login shell of the user, or the first of `'bash'`, `'zsh'`, and `'sh'` in the image<br />**Format:** a path, or a name looked up on PATH |
| `stdin` | Sets whether the session accepts input after it starts.<br />**Default:** `'open'`<br />**Value:** `open` or `closed` |
| `tag` | Groups the session with others for listing and stopping by tag.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period |
| `terminal` | Sets the terminal size in columns and rows.<br />**Default:** `{ cols: 80, rows: 24 }`<br />**Minimum:** `1` for cols and rows<br />**Maximum:** `65535` for cols and rows |
| `user` | Sets the OS user that the session runs as. |

> **Notes:**
>
> - **Effects:** The request starts the session without connecting to its terminal, so [connect to it](#connect-to-pty-session) to send keystrokes and read output. The program sees TERM `xterm-256color` unless env sets it.

## Name PTY session

Name a PTY session to reach it by a name instead of its ID. A process name is an alias that programs use to find a process without knowing the identifier that the sandbox assigned to it.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.pty.start(undefined, { name: 'dev-shell' }) // [!code highlight] [!code word:name:1]

// Names are unique among live processes and resolve wherever an ID is accepted
const info = await sandbox.process.get('dev-shell')
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets a name that replaces the session ID in requests while the session runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |

> **Notes:**
>
> - **Effects:** The name stops resolving when the session exits, so use the session ID to read its result and log.

## Configure shell, user, and timeout

Configure the shell, user, and timeout of a PTY session to control what runs in the terminal and for how long. A login shell is the shell that an operating system assigns to a user account, and the user of a process decides which files it can reach.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.pty.start(undefined, { // [!code highlight]
  shell: '/bin/bash', // default: login shell, then bash, zsh, sh (Windows: pwsh.exe, then powershell.exe) // [!code highlight] [!code word:shell\::1]
  login: true, // pass -l to the shell // [!code highlight] [!code word:login:1]
  user: 'root', // run as another user // [!code highlight] [!code word:user\::1]
  executionTimeoutSeconds: 600, // SIGKILL after 10 minutes; wait() reports reason 'timed_out' // [!code highlight] [!code word:executionTimeoutSeconds:1]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `executionTimeoutSeconds` | Sets how many seconds the session can run before Daytona kills it.<br />**Value:** `0` for no limit |
| `login` | Starts the shell as a login shell. |
| `shell` | Sets the shell that runs the session.<br />**Default:** the login shell of the user, or the first of `'bash'`, `'zsh'`, and `'sh'` in the image<br />**Format:** a path, or a name looked up on PATH |
| `user` | Sets the OS user that the session runs as. |

## Connect to PTY session

Connect to a PTY session to drive a terminal that already runs. A client connected to a running terminal sends keystrokes to it and receives its output, as a terminal window does.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const processId = (await sandbox.pty.start()).id

const handle = sandbox.pty.connect(processId) // [!code highlight] [!code word:pty.connect:1]
const connection = await handle.attach() // [!code highlight] [!code word:attach:1]

const decoder = new TextDecoder()
;(async () => {
  for await (const chunk of connection.readable) {
    process.stdout.write(decoder.decode(chunk))
  }
})()

connection.write('echo "Reconnected"\n')

// Disconnect; the session keeps running
connection.close()
```

| **Parameter** | **Description** |
| --- | --- |
| `process` | Sets the PTY session that connect() reconnects to.<br />**Required**<br />**Format:** the object from toJSON(), a process ID, or the name of a running process |

> **Notes:**
>
> - **Compatibility:** In a browser, attach() works only with a client that holds an API key or a JWT, or with a [sandbox access token](./operations.md#create-an-access-token) for the toolbox:exec operation that lives at most 300 seconds.
> - **Effects:** The connection carries only output written after it opens, so read earlier output from the [session log](./log-streaming.md#retrieve-all-existing-logs).

## List PTY sessions

List PTY sessions to find the terminals of a sandbox. A process list shows the processes of a sandbox with their state, so a program can pick one to inspect or stop.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Start a session so that the list has an entry
await sandbox.pty.start()

const processes = await sandbox.pty.list() // [!code highlight] [!code word:pty.list:1]
for (const info of processes.items) {
  console.log(`PTY: ${info.id} (${info.state})`)
  if (info.terminal) {
    console.log(`  Size: ${info.terminal.cols}x${info.terminal.rows}`)
  }
  console.log(`  Working directory: ${info.cwd}`)
}
```

> **Notes:**
>
> - **Effects:** The list also holds exited sessions whose records the sandbox still keeps, so check the state before you connect.

## Get PTY session info

Get PTY session info to read the state of one session. Process information describes the state of a running or exited process and how it ended.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start()

const info = await handle.get() // [!code highlight] [!code word:get:1]
console.log(`PTY: ${info.id}`)
console.log(`State: ${info.state}`)
console.log(`PID: ${info.pid}`)
console.log(`Size: ${info.terminal?.cols}x${info.terminal?.rows}`)
console.log(`Working directory: ${info.cwd}`)
if (info.state === 'terminal') {
  console.log(`Exit code: ${info.exitCode}`)
}
```

## Delete PTY session

Delete a PTY session to stop it and remove its record in one step. Deletion removes a resource permanently, together with the data stored only in it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Terminal** tab
4. Click **×** on the session tab

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start()

await sandbox.pty.delete(handle.id) // [!code highlight] [!code word:pty.delete:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `process` | Sets the PTY session to delete.<br />**Required**<br />**Format:** the object from toJSON(), a process ID, or the name of a running process |

> **Notes:**
>
> - **Compatibility:** pty.delete() works only on PTY sessions.
> - **Effects:** The request also deletes the log of the session, so read its output before you delete it.

## Resize PTY session

Resize a PTY session to change the columns and rows of its terminal. A terminal reports its size to the program inside it, and full-screen programs fit their screen to that size.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start()

await handle.resize(150, 40) // [!code highlight] [!code word:resize:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `cols` | Sets the number of terminal columns.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535` |
| `rows` | Sets the number of terminal rows.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535` |

> **Notes:**
>
> - **Compatibility:** Resize works only on PTY sessions, not on other processes.
> - **Effects:** The program in the terminal receives a window size change signal, and the session info shows the new size.

## Send input

Send input to a PTY session to type into its terminal from a program. A terminal passes the bytes it receives to the program in it, as if a person typed them.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start()

await handle.writeStdin('ls -la\n') // [!code highlight] [!code word:writeStdin:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `data` | Sets the input to send to the terminal.<br />**Required**<br />**Format:** a string, or a Uint8Array |

> **Notes:**
>
> - **Compatibility:** A PTY session cannot close its input, so send `\x04` (Ctrl+D) as data to end input at the start of a line.

## Interactive commands

Interactive commands are commands that a person or a program types into a running shell one after another. The shell runs each command and prints a prompt for the next one.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const { handle, connection } = await sandbox.pty.attach() // [!code highlight] [!code word:pty.attach:1]

const decoder = new TextDecoder()
const reader = (async () => {
  for await (const chunk of connection.readable) {
    process.stdout.write(decoder.decode(chunk))
  }
})()

for (const command of [
  'pwd',
  'ls -la',
  "echo 'Hello from PTY'",
  "python3 -c 'print(2 + 2)'",
  'exit',
]) {
  connection.write(command + '\n') // [!code highlight] [!code word:write:1]
}

const result = await handle.wait()
await reader
if (result.reason === 'exited') {
  console.log(`\nShell exited with code: ${result.exitCode}`)
}
await handle.delete()
```

## Long-running processes

A long-running process is a command that runs until it finishes or until something interrupts it, such as a server or a loop. In a terminal, Ctrl+C interrupts the command in the foreground.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const { handle, connection } = await sandbox.pty.attach()

const decoder = new TextDecoder()
;(async () => {
  for await (const chunk of connection.readable) {
    process.stdout.write(decoder.decode(chunk))
  }
})()

connection.write('for i in $(seq 1 100); do echo "Line $i"; sleep 1; done\n') // [!code highlight] [!code word:write:1]

await new Promise((resolve) => setTimeout(resolve, 5000))
connection.write('\x03') // Ctrl+C // [!code highlight] [!code word:write:1]
connection.write('exit\n')

const result = await handle.wait()
if (result.reason === 'exited') {
  console.log(`\nExit code: ${result.exitCode}`)
}
await handle.delete()
```

## Permissions

A PTY session runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                       |
| --------------------- | ------------------------------------------------ |
| **`write:sandboxes`** | Start, connect to, resize, and kill PTY sessions |
