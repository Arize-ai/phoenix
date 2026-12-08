# Process Execution (TypeScript SDK)

Run shell commands and manage long-running processes in your sandboxes.

Process execution is the running of shell commands and programs inside a sandbox, from one-off commands that return an exit code to long-running servers in the background. A package install or a build changes the sandbox and not the application that sent it.

Daytona runs shell commands and long-running processes inside a sandbox, isolated from the application that sends them. A process lasts until it exits or is stopped, and a stop of the sandbox ends every process in it. Its retention setting decides how long its record and logs stay after it exits.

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

- **Build and test.** Package installs, compilers, and test runners run in the sandbox, and their exit code and output return to the application. When a run times out, the result has no exit code and the command keeps running. The result holds stdout, stderr, and the output of both channels in recorded order.

- **Agent tools.** An agent runs shell commands as tools and reads their results. The commands run inside the sandbox, isolated from the application that hosts the agent. Python, TypeScript, and JavaScript snippets run through code execution instead.

- **Servers and workers.** A web server or worker starts as a background process, and the application checks its state, reads its logs, or stops it through its handle. By default, a process keeps its record and logs for 10 to 11 minutes after it exits. A process started through the API with a name keeps them until it is deleted. A retention option overrides either default.

- **Multi-step shell work.** A session keeps the working directory and environment variables, so a sequence of commands runs as it does in one terminal. Commands in a session run one at a time and in order. A session survives pause and resume, but not stop and start.

- **Reconnects.** An application reconnects to a process it started earlier and continues to read its output. Any client with the sandbox ID and the process ID can wait for the process, read its logs, or stop it. A process name resolves only while the process runs, and the ID still works after it exits.

## Command execution

Command execution is the running of a single command until it exits, with its exit code and output returned to the program that sent the command. The caller waits for the result and acts on it, for example by stopping a build when a test fails.

### Execute commands

Execute a command to run it to completion and get its result. A command is a line of shell input that starts a program, and the program reports success or failure through its exit code.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const response = await sandbox.exec('ls -la')
console.log(response.exitCode, response.stdout)
```

| **Parameter** | **Description** |
| --- | --- |
| `timeoutSeconds` | Sets how many seconds exec() waits for the command to exit.<br />**Default:** no limit<br />**Value:** `0` for no limit |

### Set the user and shell

Set the user and shell to control which account runs a command and which program interprets it. An operating system user owns the processes it starts, and a shell is the program that parses a command line and starts the programs that it names.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const response = await sandbox.process.run('whoami', { user: 'nobody', shell: 'bash' })
console.log(response.output)
```

| **Parameter** | **Description** |
| --- | --- |
| `shell` | Sets the shell that runs the command.<br />**Default:** `bash`, or `sh` if bash is not installed<br />**Format:** a path, or a name looked up on PATH |
| `user` | Sets the OS user that runs the command. |

### Update the environment

Update the environment to change the variables that new processes start with. Environment variables are named values that a process inherits from the process that starts it, and programs read them for settings such as paths and log levels.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Processes started after this call inherit the change
await sandbox.updateEnv({ LOG_LEVEL: 'debug' }, { unset: ['HTTP_PROXY'] })

const response = await sandbox.process.run('echo $LOG_LEVEL')
console.log(response.stdout)
```

| **Parameter** | **Description** |
| --- | --- |
| `env` | Adds or replaces environment variables.<br />**Maximum:** under 128 KiB per KEY=VALUE entry, 1 MiB for all variables added to the sandbox, and for the whole environment 32,767 UTF-16 characters on Windows or 512 KiB on macOS<br />**Format:** non-empty names without =, NUL, or line breaks, not starting with RLP_ or DAYTONA_, and values without NUL |
| `unset` | Removes environment variables set by an earlier update or when the sandbox was created.<br />**Format:** names in the same format as in env |

### Execute interactive commands

Execute an interactive command to send it input while it runs. Standard input, or stdin, is the stream a program reads its input from, and closing it signals the end of the input.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.process.start('tr a-z A-Z', {
    stdin: 'open',
})

// Send input to the command, then end it
await handle.writeStdin('hello\n')
await handle.closeStdin()

const wait = await handle.wait()
const page = await handle.logs()
for (const frame of page.items) {
    console.log(`[${frame.channel}]:`, frame.data)
}
console.log(wait.exitCode)
```

| **Parameter** | **Description** |
| --- | --- |
| `stdin` | Sets whether the command accepts input after it starts.<br />**Default:** `'closed'`<br />**Value:** `'open'` or `'closed'` |

## Process control

Process control is the management of a program after it starts, while it runs in the background. The program that started a process keeps its identifier and uses it to observe or end the process.

### Start a background process

Start a background process to run a program without waiting for it to exit. A background process runs alongside the program that started it, which goes on with other work.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.process.start('python -m http.server 8000', { tag: 'web' })
console.log(handle.id)
```

| **Parameter** | **Description** |
| --- | --- |
| `tag` | Groups the process with others for [listing](#list-processes) and [stopping by tag](#stop-processes-by-tag).<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period |

### List processes

List processes to see what runs in a sandbox and what has finished. A process list shows the processes of a sandbox at one moment, with the ID and state of each.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const running = await sandbox.process.list({ state: 'running' })
for (const info of running.items) {
    console.log(info.id, info.name, info.state, info.pid)
}

// Only the processes started with the tag
const web = await sandbox.process.list({ tag: 'web' })
```

| **Parameter** | **Description** |
| --- | --- |
| `state` | Filters by state.<br />**Default:** `'all'`<br />**Value:** `'running'`, `'terminal'`, or `'all'` |
| `tag` | Filters by tag. |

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

### Log retention

Log retention is the set of rules that decide how long a sandbox keeps the output of a program and how much of the output it keeps. Output outside those rules is removed.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Keep the record and logs until delete() is called
const handle = await sandbox.process.start('pip list', { keepLogs: 'until_cleanup' })
await handle.wait()

for (const frame of (await handle.logs()).items) {
    process.stdout.write(frame.data)
}
await handle.delete()
```

| **Parameter** | **Description** |
| --- | --- |
| `keepLogs` | Sets how long the record and logs are kept after the process exits.<br />**Default:** `'on_exit_ttl'`<br />**Value:** `'until_cleanup'`, `'on_exit_ttl'`, or `'none'` |

### Wait for a process

Wait for a process to get its result once it finishes. A wait holds the caller until the process ends or a time limit passes, and then reports how the process ended.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.process.start('pip install requests')

// Wait up to 2 minutes; without timeout, wait() blocks until the process is terminal
const result = await handle.wait({ timeoutSeconds: 120 })
console.log(result.reason, result.exitCode)
```

| **Parameter** | **Description** |
| --- | --- |
| `timeoutSeconds` | Sets how many seconds wait() waits for the process to exit.<br />**Default:** no limit<br />**Value:** `0` for no limit |

### Stop a process

Stop a process to end it before it finishes. A signal is a message the operating system sends to a process. Most programs exit on the terminate signal, and the kill signal ends a process at once.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.process.start('python -m http.server 8000')

// Sends SIGTERM
await handle.kill()
```

| **Parameter** | **Description** |
| --- | --- |
| `escalateAfterSeconds` | Sets how many seconds to wait before sending the escalation signal to a process that still runs.<br />**Minimum:** `0`<br />**Maximum:** `600` |
| `escalateTo` | Sets the escalation signal.<br />**Default:** `'KILL'`<br />**Value:** `'TERM'`, `'KILL'`, `'INT'`, `'HUP'`, `'QUIT'`, `'USR1'`, or `'USR2'` |
| `signal` | Sets the signal to send.<br />**Default:** `'TERM'`<br />**Value:** `'TERM'`, `'KILL'`, `'INT'`, `'HUP'`, `'QUIT'`, `'USR1'`, or `'USR2'` |

### Stop processes by tag

Stop processes by tag to end a group of related processes in one call. A tag is a label attached to related processes, so that they can be found and handled as one group.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

await sandbox.process.start('python -m http.server 8000', { tag: 'web' })
await sandbox.process.start('python -m http.server 8001', { tag: 'web' })

const stopped = await sandbox.process.killAll({ tag: 'web', timeoutSeconds: 30 })
console.log(stopped)
```

| **Parameter** | **Description** |
| --- | --- |
| `tag` | Sets the tag of the processes to stop. The tag can be used again right after the call.<br />**Required** |
| `timeoutSeconds` | Sets how many seconds the call waits for the processes to exit.<br />**Default:** `10`<br />**Minimum:** more than `0`<br />**Maximum:** `60` |

### Reconnect to a process

Reconnect to a process to control it from a client other than the one that started it. Reconnecting attaches a new client to a running process through an identifier that the first client kept.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Worker A: start the process and persist the handle
const handle = await sandbox.process.start('pip install requests')
const saved = handle.toJSON() // { sandboxId: '...', processId: '...', kind: 'exec' }

// Worker B: reconnect and wait for the same process
const reconnected = sandbox.process.connect(saved)
const result = await reconnected.wait()
```

| **Parameter** | **Description** |
| --- | --- |
| `process` | Sets the process that connect() reconnects to.<br />**Required**<br />**Format:** the object from toJSON(), a process ID, or the name of a running process |

### Entrypoint process

An entrypoint process is the program that an image names to run when a sandbox starts from it. An image names it so that every instance started from the image runs the same program first.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Logs** tab
4. Open the **Entrypoint** tab

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Entrypoint process details
const info = await sandbox.process.get('entrypoint')
console.log('Command:', info.argv ?? info.shellCommand)

// Entrypoint logs
const handle = sandbox.process.connect('entrypoint')
for (const frame of (await handle.logs()).items) {
    console.log(`[${frame.channel}]:`, frame.data)
}

// Control-plane entrypoint logs
console.log(await sandbox.entrypointLogs())
```

## Session operations

A session is a long-lived shell that runs the commands sent to it. Its commands run one at a time, in order, and share shell state, such as the working directory and exported variables.

### Create a session

Create a session to get a shell that keeps its state across commands. A shell starts with a working directory and a set of environment variables, and the commands it runs inherit both.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const session = await sandbox.process.createSession({ cwd: '/tmp', env: { CI: '1' }, name: 'build-session' })
console.log(session.id)
```

| **Parameter** | **Description** |
| --- | --- |
| `cwd` | Sets the working directory of the shell.<br />**Default:** the sandbox's default working directory |
| `env` | Sets environment variables for the shell. |
| `login` | Starts the shell as a login shell. |
| `name` | Sets a name that replaces the session ID in requests while the session runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |
| `shell` | Sets the shell of the session.<br />**Default:** `bash`, or `sh` if bash is not installed<br />**Format:** a path or name of a POSIX shell<br />**Value:** `bash`, `sh`, `dash`, `zsh`, or `ksh` |
| `tag` | Sets the tag that every command in the session takes.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period |

### Execute session commands

Execute session commands to run a sequence of commands in the same shell. A shell keeps the changes that one command makes, such as a new working directory or an exported variable, and the next command that runs in the shell sees them.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

await using session = await sandbox.process.createSession()

// Shell state persists between commands
await session.run('cd /tmp && export STAGE=dev')
const result = await session.run('pwd && echo $STAGE', { executionTimeoutSeconds: 30 })
console.log(result.stdout)

// Interrupt one command; the session keeps running
const command = await session.start('sleep 600')
await command.kill({ signal: 'INT' })
```

| **Parameter** | **Description** |
| --- | --- |
| `executionTimeoutSeconds` | Sets how many seconds the command can run before Daytona stops it.<br />**Value:** `0` for no limit |
| `name` | Sets a name for the command process.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |
| `timeoutSeconds` | Sets how many seconds run() waits for the command to exit.<br />**Default:** no limit<br />**Value:** `0` for no limit |

### Reconnect to a session

Reconnect to a session to run commands in it from a client other than the one that created it. Reconnecting attaches a new client to a running shell through an identifier the first client kept.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Worker A: create the session and persist it
const session = await sandbox.process.createSession()
await session.run('cd /tmp')
const saved = session.toJSON() // { sandboxId: '...', sessionId: '...' }

// Worker B: reconnect and run in the same shell
const reconnected = sandbox.process.connectSession(saved)
const result = await reconnected.run('pwd')
```

| **Parameter** | **Description** |
| --- | --- |
| `session` | Sets the session that connectSession() reconnects to.<br />**Required**<br />**Format:** the object from toJSON(), or a session ID |

### Get session status

Get session status to see whether a session still runs and where its shell works. A shell tracks its current working directory, which changes with each command that changes directory.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const session = await sandbox.process.createSession()
await session.run('cd /tmp')

const info = await session.get()
console.log(info.state, info.cwd)

const listed = await sandbox.process.list({ sessionId: session.id })
for (const proc of listed.items) {
  console.log(`Process: ${proc.id}, Command: ${proc.shellCommand}, Exit Code: ${proc.exitCode}`)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `sessionId` | Filters by the session that the processes ran in. |

### List sessions

List sessions to find the shell sessions in a sandbox and their states. A session list is a process list narrowed to shells, with the ID and state of each.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const session = await sandbox.process.createSession()

const sessions = await sandbox.process.list({ kind: 'session' })
for (const proc of sessions.items) {
  console.log(proc.id, proc.state)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `kind` | Filters by process kind.<br />**Value:** `'exec'`, `'pty'`, `'code'`, or `'session'` |

### Get session command

Get a session command to read the details of one command that a session ran. Each command that a shell runs ends with its own exit code, separate from the shell itself.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const session = await sandbox.process.createSession()
await session.run('echo hello')

const listed = await sandbox.process.list({ sessionId: session.id })
const command = await sandbox.process.get(listed.items[0].id)
console.log(`Command: ${command.shellCommand}, Exit Code: ${command.exitCode}`)
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the command process that get() returns.<br />**Required**<br />**Format:** a process ID, or the name of a running process |

### Delete a session

Delete a session to end its shell when the work in the session is done. Ending a shell also ends the commands that the shell started and that still run.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
const session = await sandbox.process.createSession()

await session.delete()
```

## Resource management

Resource management is the release of what a program holds once the program no longer needs it, such as memory and files. A resource that is never released stays reserved, and leaks of this kind add up until no space is left.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();

const handle = await sandbox.process.start("sleep 3600", { name: "my-process", keepLogs: "until_cleanup" });
try {
    // Do work...
} finally {
    await handle.delete(); // kills the process if it is still running
}
```

| **Parameter** | **Description** |
| --- | --- |
| `keepLogs` | Sets how long the record and logs are kept after the process exits.<br />**Default:** `"on_exit_ttl"`<br />**Value:** `"until_cleanup"`, `"on_exit_ttl"`, or `"none"` |
| `name` | Sets a name that replaces the process ID in requests while the process runs.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, other than a single or double period, entrypoint, or dockerd |

## Permissions

Process execution runs through the toolbox of a sandbox. Toolbox access is governed by one project permission, and access to the control-plane entrypoint logs by another. You can grant both permissions to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants toolbox access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                                        |
| --------------------- | ----------------------------------------------------------------- |
| **`write:sandboxes`** | Run commands, processes, and sessions, and update the environment |
| **`read:sandboxes`**  | Read the control-plane entrypoint logs                            |
