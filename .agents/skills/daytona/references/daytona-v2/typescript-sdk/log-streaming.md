# Log Streaming (TypeScript SDK)

Stream logs as they are being produced, while the process is still running.

Log streaming is the live delivery of the output of a process in a sandbox, such as a build or a server, to a reader outside the sandbox. The reader follows long-running work as it happens instead of waiting for it to exit.

Daytona records the output of every process that it starts in a sandbox as a log, which grows while the process runs. A reader sees each part of that output with the time it was written. Each log belongs to one process in one sandbox.

Use log streaming to follow builds and servers while they run, and read the stored logs when only the output so far matters. To stream logs while you send input to a command, see [execute interactive commands](./process-execution.md#execute-interactive-commands), and for the program that a sandbox starts with, see [entrypoint process](./process-execution.md#entrypoint-process).

## Contents

- [Use cases](#use-cases)
- [Stream logs](#stream-logs)
- [Retrieve all existing logs](#retrieve-all-existing-logs)
- [Log frames](#log-frames)
- [Log retention](#log-retention)
- [Permissions](#permissions)

## Use cases

Log streaming gives an application the output of a process while it still runs.

- **Live output in a UI.** Build, test, or training output appears in a web application as the process writes it. Each frame carries a timestamp, so the UI shows when the output was written.

- **Agent feedback.** An agent reads the output of a long command as it arrives and stops the command early on an error. A stream sends new output as it is written and ends once the process exits.

- **Reconnects.** A client that loses its connection resumes from its last cursor.

- **Server logs.** The output of a background web server or worker is followed for as long as the process runs.

- **Error handling.** Stdout and stderr arrive on separate channels, so an application handles errors apart from regular output. An agent reads the error channel on its own to find why a command failed.

## Stream logs

Stream logs to receive the output of a process as it is written. A log stream is a connection that stays open and carries each new piece of output to the reader until the program ends.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.process.start(
  'for i in {1..5}; do echo "Step $i"; echo "Error $i" >&2; sleep 1; done',
)

for await (const event of handle.streamLogs()) { // [!code highlight] [!code word:streamLogs:1]
  if (event.type === 'log') {
    process.stdout.write(`[${event.frame.channel.toUpperCase()}]: ${event.frame.data}`)
  }
}
```

> **Notes:**
>
> - **Effects:** The stream ends after the eof event, once the process has exited and every frame is delivered.
> - **Recovery:** If the stream ends before the eof event, start it again from the cursor of the last event, as [resume a stream](#resume-a-stream) shows.

### Stream events

Stream events are the typed messages that a server sends over an open connection, each with a name and a payload. A server-sent event also carries an ID that a client sends back to resume.

| **Event**     | **Payload**                                                              | **Meaning**                                                                                                                                |
| ------------- | ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| **`log`**     | A [log frame](#log-frames)                                               | One chunk of process output.                                                                                                               |
| **`state`**   | The process record with `exitCode`, `signal`, `reason`, and `cursor`     | The process reached the `terminal` state. Sent once. Frames written before exit can still follow it.                                       |
| **`warning`** | `cursor`, `message`, `firstAvailableCursor`                              | The requested position was evicted by [log retention](#log-retention). The stream resumes from `firstAvailableCursor` on its own. Its `cursor` is the requested position, and its event ID is `firstAvailableCursor`. |
| **`eof`**     | `cursor`                                                                 | The process is terminal and every frame has been delivered. The stream closes after this event.                                            |
| **`error`**   | `cursor`, `message`                                                      | The daemon failed to read the ledger. The stream closes after this event. The SDKs raise it as an error instead of yielding it.            |

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.process.start('for i in {1..3}; do echo "Step $i"; sleep 1; done')

// The iterator returns after the eof event; a stream error is thrown
for await (const event of handle.streamLogs()) { // [!code highlight] [!code word:streamLogs:1]
  switch (event.type) {
    case 'log':
      process.stdout.write(`[${event.frame.channel.toUpperCase()}]: ${event.frame.data}`)
      break
    case 'state':
      console.log('Process finished:', event.result)
      break
    case 'warning':
      console.warn(`Older logs were evicted, resuming from ${event.firstAvailableCursor}`)
      break
    case 'eof':
      console.log('Stream complete at cursor', event.cursor)
      break
  }
}
```

### Resume a stream

Resume a stream to continue reading after a dropped connection. A cursor marks a position in a log, and a reader that keeps the cursor of the last item it read can start again right after it.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.process.start('for i in {1..5}; do echo "Step $i"; sleep 1; done')

// Stop early, remembering the cursor of the last event processed
let lastCursor: string | undefined
for await (const event of handle.streamLogs()) {
  lastCursor = event.cursor ?? lastCursor // [!code highlight] [!code word:event.cursor:1]
  if (event.type !== 'log') continue
  process.stdout.write(event.frame.data)
  if (event.frame.data.startsWith('Step 3')) break
}

// Resume strictly after the last event seen
for await (const event of handle.streamLogs({ cursor: lastCursor })) { // [!code highlight] [!code word:cursor\: lastCursor:1]
  if (event.type === 'log') process.stdout.write(event.frame.data)
}
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `cursor`      | Starts the stream strictly after this cursor. |

> **Notes:**
>
> - **Effects:** If log retention removed the position of the cursor, the stream sends a warning event and continues from the oldest retained frame.

## Retrieve all existing logs

Retrieve all existing logs to read the output that a process has written up to now. A log read returns what is stored at the moment of the request, unlike a stream, which waits for more.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.process.start('for i in {1..3}; do echo "Step $i"; echo "Error $i" >&2; done')
await handle.wait()

// Logs produced up to the current point in time
const page = await handle.logs() // [!code highlight] [!code word:logs:1]
for (const frame of page.items) {
  process.stdout.write(`[${frame.channel.toUpperCase()}]: ${frame.data}`)
}
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `limit`       | Sets the maximum number of frames on the page.<br />**Default:** `1000`<br />**Minimum:** `1`<br />**Maximum:** `5000` |

### Paginate logs

Paginate logs to read long output in parts. Pagination splits a long result into pages, and each page names the position where the next page starts.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// One line every 10 ms, so the output spans many frames
const handle = await sandbox.process.start('for i in $(seq 1 1200); do echo "$i"; sleep 0.01; done')
await handle.wait()

const frames = []
let cursor: string | undefined
let pages = 0
for (;;) {
  const page = await handle.logs({ cursor, limit: 500 }) // [!code highlight] [!code word:logs:1]
  frames.push(...page.items)
  pages += 1
  cursor = page.nextCursor // [!code highlight] [!code word:nextCursor:1]
  if (page.eof) break
}

const stdout = frames.filter((frame) => frame.channel === 'stdout').map((frame) => frame.data).join('')
console.log(`${frames.length} frames in ${pages} pages, ${stdout.length} bytes of stdout`)
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `cursor`      | Starts the page strictly after this cursor.<br />**Default:** the first frame |
| `limit`       | Sets the maximum number of frames on the page.<br />**Default:** `1000`<br />**Minimum:** `1`<br />**Maximum:** `5000` |

> **Notes:**
>
> - **Effects:** While the process runs, a page can hold no frames and eof stays false, so read again later from the same cursor.
> - **Recovery:** If the read fails because log retention removed the position of the cursor, read again from the first available cursor that the failure reports.

### Binary output

Binary output is output that is not text, such as compressed data or images, and it can hold byte sequences that are not valid UTF-8. Base64 encodes any bytes as text, so binary data can travel in a text format such as JSON without change.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const handle = await sandbox.process.start('head -c 1024 /dev/urandom')
await handle.wait()

const page = await handle.logs({ encoding: 'base64' }) // [!code highlight] [!code word:encoding:1]
const raw = Buffer.concat(
  page.items
    .filter((frame) => frame.channel === 'stdout')
    .map((frame) => Buffer.from(frame.data, 'base64')),
)
console.log(`${raw.length} bytes`)
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `encoding`    | Sets the encoding of the frame data.<br />**Default:** `'text'`<br />**Value:** `text`, with bytes that are not valid UTF-8 as U+FFFD, or `base64` |

## Log frames

A log frame is a chunk of output that a reader takes from a program's output stream in one read. A frame is not a line, because one read can return part of a line or many lines.

A log frame of a sandbox process is one chunk of output from one of its channels, in the order the process wrote it. Each frame marks its own place in the log, so a reader knows where it left off.

Read frames by channel to handle errors apart from regular output, and join the data of consecutive frames to rebuild lines. Your application then shows the output as the program wrote it, line by line.

| **Field**       | **Description**                                                                                                          |
| --------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `cursor`    | Opaque position of this frame. Pass it as `cursor` to read strictly after this frame. `""` and `start` mean the beginning. |
| `channel`   | Which stream the frame came from. See the channel table below.                                                           |
| `data`      | The payload, at most 64 KiB of output, as UTF-8 text or as a standard base64 string with padding when `encoding` is `base64`.                     |
| `timestamp` | When the daemon recorded the frame, in Unix milliseconds. The SDKs name this field `timestamp_ms` (Python), `timestampMs` (TypeScript), and `Timestamp` (Go, as a time.Time). |

| **Channel**   | **Emitted by**                                                                            | **Content**                                                                                                                                     |
| ------------- | ----------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| **`stdout`**  | `exec` and `code` processes                                                               | Standard output. `exec` processes keep `stdout` and `stderr` on separate pipes, so ordering is preserved within a channel, not across channels.  |
| **`stderr`**  | `exec` and `code` processes                                                               | Standard error.                                                                                                                                 |
| **`pty`**     | [PTY processes](./pty.md)                                                             | The merged terminal byte stream, including escape sequences.                                                                                    |
| **`setup`**   | The daemon                                                                                | Progress messages emitted while the daemon provisions something the process needs, for example a language kernel before the first code execution. |
| **`display`** | [Code executions](./code-execution.md)                         | A kernel side output (`display_data` or `update_display_data`) as a JSON object keyed by media type.                                            |
| **`execute_result`** | [Code executions](./code-execution.md)                  | The kernel's primary result (`execute_result`) as a JSON object keyed by media type.                                                            |
| **`error`**   | [Code executions](./code-execution.md)                         | A kernel exception as JSON: `{"ename", "evalue", "traceback"}`.                                                                                 |

## Log retention

Log retention is the set of rules that decide how long a sandbox keeps the output of a program and how much of the output it keeps. Output outside those rules is removed.

| **Policy**          | **Default for**                                                                            | **Behavior**                                                                                                                                                         |
| ------------------- | ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`until_cleanup`** | API requests that set `name`, sessions, [PTY processes](./pty.md) started through the SDKs, and the entrypoint process | The record and logs stay until the process is deleted. A process that fails to start is downgraded to `on_exit_ttl` so failed records do not accumulate.            |
| **`on_exit_ttl`**   | API requests without `name` other than sessions, and every SDK `process.start()` and `run()` call              | The record and logs are removed 10 to 11 minutes after the process exits. Reading them afterwards fails with `404 PROCESS_NOT_FOUND`.                                  |
| **`none`**          |                                                                                            | Logs are discarded the moment the process exits. Reading the output of a process that wrote any fails afterwards with `409 CURSOR_EXPIRED`. The record stays for the same 10 to 11 minutes, so `wait()` still returns the exit result. `run()` never uses it. |

```typescript
import { Daytona } from '@daytona/sdk'
import { CursorExpiredError } from '@daytona/sdk/v2'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Keep the logs of an unnamed process until delete(); the process writes 16 MiB
const handle = await sandbox.process.start( // [!code highlight]
  'echo first; sleep 2; yes 0123456789abcdef | head -c 16777216', // [!code highlight]
  { keepLogs: 'until_cleanup' }, // [!code highlight] [!code word:keepLogs:1]
) // [!code highlight]

await new Promise((resolve) => setTimeout(resolve, 1000))
const savedCursor = (await handle.logs()).nextCursor // a cursor stored from an earlier read
await handle.wait()

let page
try {
  page = await handle.logs({ cursor: savedCursor }) // [!code highlight] [!code word:logs:1]
} catch (error) {
  if (!(error instanceof CursorExpiredError)) throw error // [!code highlight] [!code word:CursorExpiredError:1]
  // The position was evicted; restart from the oldest retained frame
  console.log(`${savedCursor} was evicted, reading from ${error.firstAvailableCursor}`)
  page = await handle.logs({ cursor: error.firstAvailableCursor }) // [!code highlight] [!code word:firstAvailableCursor:1]
}

console.log(`${page.items.length} frames, first cursor ${page.items[0].cursor}`)
await handle.delete()
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `cursor`      | Starts the page strictly after this cursor.<br />**Default:** the first frame |
| `keepLogs`    | Sets how long the sandbox keeps the process record and its log.<br />**Default:** `'on_exit_ttl'`<br />**Value:** `until_cleanup`, `on_exit_ttl`, or `none` |

> **Notes:**
>
> - **Limits:** Log retention keeps at most the newest 8 MiB of output per process and 256 MiB across the processes of a sandbox, and removes the oldest frames first.

## Permissions

Log streaming runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                   |
| --------------------- | ---------------------------- |
| **`write:sandboxes`** | Stream and read process logs |
