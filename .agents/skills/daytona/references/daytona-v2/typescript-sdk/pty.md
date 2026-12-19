# Pseudo Terminal (TypeScript SDK)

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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Without a command the PTY runs an interactive shell; the terminal defaults to 80x24
const handle = await sandbox.pty.start()
console.log(handle.id)
```

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.pty.start('python3 -i', {
  terminal: { cols: 100, rows: 40 },
})
```

| **Parameter** | **Description** |
| --- | --- |
| `command` | Sets the command that runs in the terminal.<br />**Default:** an interactive shell |
| `cwd` | Sets the working directory of the command. |
| `env` | Sets environment variables for the command. |
| `keepLogs` | Sets how long the record and output are kept after the session exits.<br />**Default:** `'until_cleanup'`<br />**Value:** `'until_cleanup'`, `'on_exit_ttl'`, or `'none'` |
| `name` | Sets a name that replaces the session ID in requests while the session runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |
| `terminal` | Sets the terminal size in columns and rows.<br />**Default:** `{ cols: 80, rows: 24 }`<br />**Minimum:** `1` for cols and rows<br />**Maximum:** `65535` for cols and rows, or `32767` on Windows |

## Name PTY session

Name a PTY session to reach it by a name instead of its ID. A process name is an alias that programs use to find a process without knowing the identifier that the sandbox assigned to it.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.pty.start(undefined, { name: 'dev-shell' })

// Names are unique among live processes and resolve wherever an ID is accepted
const info = await sandbox.process.get('dev-shell')
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets a name that replaces the session ID in requests while the session runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |

## Configure shell, user, and timeout

Configure the shell, user, and timeout of a PTY session to control what runs in the terminal and for how long. A login shell is the shell that an operating system assigns to a user account, and the user of a process decides which files it can reach.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.pty.start(undefined, {
  shell: '/bin/bash', // default: login shell, then bash, zsh, sh (Windows: pwsh.exe, then powershell.exe)
  user: 'root', // run as another user
  executionTimeoutSeconds: 600, // SIGKILL after 10 minutes; wait() reports reason 'timed_out'
})
```

| **Parameter** | **Description** |
| --- | --- |
| `executionTimeoutSeconds` | Sets how many seconds the session can run before Daytona kills it.<br />**Value:** `0` for no limit |
| `shell` | Sets the shell that runs the session.<br />**Default:** on Linux and macOS, the login shell of the user, or the first of `bash`, `zsh`, and `sh` in the image, and on Windows, `pwsh.exe`, or `powershell.exe` when PowerShell 7 is missing<br />**Format:** a path, or a name looked up on PATH |
| `user` | Sets the OS user that the session runs as. |

## Connect to PTY session

Connect to a PTY session to drive a terminal that already runs. A client connected to a running terminal sends keystrokes to it and receives its output, as a terminal window does.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const processId = (await sandbox.pty.start()).id

const handle = sandbox.pty.connect(processId)
const connection = await handle.attach()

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

## List PTY sessions

List PTY sessions to find the terminals of a sandbox. A process list shows the processes of a sandbox with their state, so a program can pick one to inspect or stop.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Start a session so that the list has an entry
await sandbox.pty.start()

const processes = await sandbox.pty.list()
for (const info of processes.items) {
  console.log(`PTY: ${info.id} (${info.state})`)
  if (info.terminal) {
    console.log(`  Size: ${info.terminal.cols}x${info.terminal.rows}`)
  }
  console.log(`  Working directory: ${info.cwd}`)
}
```

## Get PTY session info

Get PTY session info to read the state of one session. Process information describes the state of a running or exited process and how it ended.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start()

const info = await handle.get()
console.log(`PTY: ${info.id}`)
console.log(`State: ${info.state}`)
console.log(`PID: ${info.pid}`)
console.log(`Size: ${info.terminal?.cols}x${info.terminal?.rows}`)
console.log(`Working directory: ${info.cwd}`)
if (info.state === 'terminal') {
  console.log(`Exit code: ${info.exitCode}`)
}
```

## Kill PTY session

Kill a PTY session to stop its processes and remove it. A signal stops a process, or asks the process to stop and leaves the choice to its program.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start()

// Sends SIGTERM, then SIGKILL after 5 seconds if the session is still running
await handle.kill({ escalateAfterSeconds: 5 })

// Removes the process record and logs
await handle.delete()
```

| **Parameter** | **Description** |
| --- | --- |
| `escalateAfterSeconds` | Sets how many seconds to wait before sending the escalation signal to a session that still runs.<br />**Minimum:** `0`<br />**Maximum:** `600` |
| `escalateTo` | Sets the escalation signal.<br />**Default:** `'KILL'`<br />**Value:** `'TERM'`, `'KILL'`, `'INT'`, `'HUP'`, `'QUIT'`, `'USR1'`, or `'USR2'` |
| `signal` | Sets the signal to send.<br />**Default:** `'TERM'`<br />**Value:** `'TERM'`, `'KILL'`, `'INT'`, `'HUP'`, `'QUIT'`, `'USR1'`, or `'USR2'` |

### Delete a PTY session

Delete a PTY session to stop it and remove its record in one step. A delete combines the stop of a process with the removal of what the sandbox kept about it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Terminal** tab
4. Click **×** on the session tab

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start()

await sandbox.pty.delete(handle.id)
```

| **Parameter** | **Description** |
| --- | --- |
| `process` | Sets the PTY session to delete.<br />**Required**<br />**Format:** the object from toJSON(), a process ID, or the name of a running process |

## Resize PTY session

Resize a PTY session to change the columns and rows of its terminal. A terminal reports its size to the program inside it, and full-screen programs fit their screen to that size.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start()

await handle.resize(150, 40)
```

| **Parameter** | **Description** |
| --- | --- |
| `cols` | Sets the number of terminal columns.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535`, or `32767` on Windows |
| `rows` | Sets the number of terminal rows.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535`, or `32767` on Windows |

## Send input

Send input to a PTY session to type into its terminal from a program. A terminal passes the bytes it receives to the program in it, as if a person typed them.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start()

await handle.writeStdin('ls -la\n')
```

| **Parameter** | **Description** |
| --- | --- |
| `data` | Sets the input to send to the terminal.<br />**Required**<br />**Format:** a string, or a Uint8Array |

## Read output

Read output to get what a PTY session wrote to its terminal. Terminal output is a stream of bytes that holds text and the escape sequences that set colors and move the cursor.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start()

const page = await handle.logs()
for (const frame of page.items) {
  process.stdout.write(frame.data)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `encoding` | Sets the encoding of the frame data.<br />**Default:** `'text'`<br />**Value:** `'text'` or `'base64'` |
| `limit` | Sets the number of log frames in a page.<br />**Default:** `1000`<br />**Value:** `1` to `5000`, with other values clamped to that range |

## Replay output from a cursor

Replay output from a cursor to continue reading where an earlier read stopped. A cursor marks a position in a stream, so a reader that stores it resumes there instead of from the start.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start('ls -la')
await handle.wait({ timeoutSeconds: 30 })

// Read the first frame and keep its cursor
let cursor = (await handle.logs({ limit: 1 })).items[0].cursor

// Every frame carries a cursor; reading resumes strictly after it. An empty page means the read has caught up
for (;;) {
  const page = await handle.logs({ cursor })
  if (page.items.length === 0) break
  for (const frame of page.items) {
    process.stdout.write(frame.data)
    cursor = frame.cursor
  }
}
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Sets the cursor that the read continues after.<br />**Format:** a log cursor |

## Wait for completion

Wait for completion to block until a PTY session exits. A program that waits for a process learns when the process ended and how, from its exit code or from the signal that stopped it.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const handle = await sandbox.pty.start('ls -la')

const result = await handle.wait({ timeoutSeconds: 30 })
console.log(result.reason, result.exitCode)
```

| **Parameter** | **Description** |
| --- | --- |
| `timeoutSeconds` | Sets how many seconds wait() waits for the session to exit.<br />**Default:** no limit<br />**Value:** `0` for no limit |

## Interactive commands

Interactive commands are commands that a person or a program types into a running shell one after another. The shell runs each command and prints a prompt for the next one.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const { handle, connection } = await sandbox.pty.attach()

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
  connection.write(command + '\n')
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

connection.write('for i in $(seq 1 100); do echo "Line $i"; sleep 1; done\n')

await new Promise((resolve) => setTimeout(resolve, 5000))
connection.write('\x03') // Ctrl+C
connection.write('exit\n')

const result = await handle.wait()
if (result.reason === 'exited') {
  console.log(`\nExit code: ${result.exitCode}`)
}
await handle.delete()
```

## Resource management

Resource management is the release of what a program holds once the program no longer needs it, such as memory and files. A resource that is never released stays reserved, and leaks of this kind add up until no space is left.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const { handle, connection } = await sandbox.pty.attach()
try {
  connection.write('echo hello\n')
  connection.write('exit\n')
  await handle.wait({ timeoutSeconds: 10 })
} finally {
  connection.close()
  await handle.delete()
}
```

## Permissions

A PTY session runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                       |
| --------------------- | ------------------------------------------------ |
| **`write:sandboxes`** | Start, connect to, resize, and kill PTY sessions |
