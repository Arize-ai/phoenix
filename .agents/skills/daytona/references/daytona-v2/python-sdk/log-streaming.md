# Log Streaming (Python SDK)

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

**Python:**

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

handle = sandbox.process.start(
    'for i in {1..5}; do echo "Step $i"; echo "Error $i" >&2; sleep 1; done'
)

for event in handle.stream_logs():  # [!code highlight] [!code word:stream_logs:1]
    if event.type == "log":
        print(f"[{event.frame.channel.upper()}]: {event.frame.data}", end="")
```

> **Notes:**
>
> - **Effects:** The stream ends after the eof event, once the process has exited and every frame is delivered.
> - **Recovery:** If the stream ends before the eof event, start it again from the cursor of the last event, as [Resume a stream](#resume-a-stream) shows.

**Python (async):**

```python
import asyncio

from daytona import AsyncDaytona

async def main() -> None:
    async with AsyncDaytona() as daytona:
        sandbox = await daytona.v2.create()

        handle = await sandbox.process.start(
            'for i in {1..5}; do echo "Step $i"; echo "Error $i" >&2; sleep 1; done'
        )

        async for event in handle.stream_logs():  # [!code highlight] [!code word:stream_logs:1]
            if event.type == "log":
                print(f"[{event.frame.channel.upper()}]: {event.frame.data}", end="")

asyncio.run(main())
```

> **Notes:**
>
> - **Effects:** The stream ends after the eof event, once the process has exited and every frame is delivered.
> - **Recovery:** If the stream ends before the eof event, start it again from the cursor of the last event, as [Resume a stream](#resume-a-stream) shows.

### Stream events

Stream events are the typed messages that a server sends over an open connection, each with a name and a payload. A server-sent event also carries an ID that a client sends back to resume.

| **Event**     | **Payload**                                                              | **Meaning**                                                                                                                                |
| ------------- | ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| **`log`**     | A [log frame](#log-frames)                                               | One chunk of process output.                                                                                                               |
| **`state`**   | The process record with `exitCode`, `signal`, `reason`, and `cursor`     | The process reached the `terminal` state. Sent once. Frames written before exit can still follow it.                                       |
| **`warning`** | `cursor`, `message`, `firstAvailableCursor`                              | The requested position was evicted by [log retention](#log-retention). The stream resumes from `firstAvailableCursor` on its own. Its `cursor` is the requested position, and its event ID is `firstAvailableCursor`. |
| **`eof`**     | `cursor`                                                                 | The process is terminal and every frame has been delivered. The stream closes after this event.                                            |
| **`error`**   | `cursor`, `message`                                                      | The daemon failed to read the ledger. The stream closes after this event. The SDKs raise it as an error instead of yielding it.            |

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

handle = sandbox.process.start("for i in {1..3}; do echo \"Step $i\"; sleep 1; done")

# The generator returns after the eof event; a stream error is raised
for event in handle.stream_logs():  # [!code highlight] [!code word:stream_logs:1]
    if event.type == "log":
        print(f"[{event.frame.channel.upper()}]: {event.frame.data}", end="")
    elif event.type == "state":
        print(f"Exit code: {event.result.exit_code}, reason: {event.result.reason}")
    elif event.type == "warning":
        print(f"Older logs were evicted, resuming from {event.first_available_cursor}")
    elif event.type == "eof":
        print(f"Stream complete at cursor {event.cursor}")
```

### Resume a stream

Resume a stream to continue reading after a dropped connection. A cursor marks a position in a log, and a reader that keeps the cursor of the last item it read can start again right after it.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

handle = sandbox.process.start("for i in {1..5}; do echo \"Step $i\"; sleep 1; done")

# Stop early, remembering the cursor of the last frame processed
last_cursor = None
for event in handle.stream_logs():
    if event.type != "log":
        continue
    print(event.frame.data, end="")
    last_cursor = event.cursor  # [!code highlight] [!code word:event.cursor:1]
    if event.frame.data.startswith("Step 3"):
        break

# Resume strictly after the last frame seen
for event in handle.stream_logs(cursor=last_cursor):  # [!code highlight] [!code word:cursor=last_cursor:1]
    if event.type == "log":
        print(event.frame.data, end="")
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `cursor`      | Starts the stream strictly after this cursor. |

> **Notes:**
>
> - **Effects:** If log retention removed the position of the cursor, the stream sends a warning event and continues from the oldest retained frame.

## Retrieve all existing logs

Retrieve all existing logs to read the output that a process has written up to now. A log read returns what is stored at the moment of the request, unlike a stream, which waits for more.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

handle = sandbox.process.start('for i in {1..3}; do echo "Step $i"; echo "Error $i" >&2; done')
handle.wait()

# Logs produced up to the current point in time
page = handle.logs()  # [!code highlight] [!code word:logs:1]
for frame in page.items:
    print(f"[{frame.channel.upper()}]: {frame.data}", end="")
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `limit`       | Sets the maximum number of frames on the page.<br />**Default:** `1000`<br />**Minimum:** `1`<br />**Maximum:** `5000` |

### Paginate logs

Paginate logs to read long output in parts. Pagination splits a long result into pages, and each page names the position where the next page starts.

```python
from daytona import Daytona
from daytona.v2 import LogFrame

daytona = Daytona()
sandbox = daytona.v2.create()

# One line every 10 ms, so the output spans many frames
handle = sandbox.process.start('for i in $(seq 1 1200); do echo "$i"; sleep 0.01; done')
handle.wait()

frames: list[LogFrame] = []
cursor = None
pages = 0
while True:
    page = handle.logs(cursor=cursor, limit=500)  # [!code highlight] [!code word:logs:1]
    frames.extend(page.items)
    pages += 1
    cursor = page.next_cursor  # [!code highlight] [!code word:next_cursor:1]
    if page.eof:
        break

stdout = "".join(frame.data for frame in frames if frame.channel == "stdout")
print(f"{len(frames)} frames in {pages} pages, {len(stdout)} bytes of stdout")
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

```python
import base64

from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

handle = sandbox.process.start("head -c 1024 /dev/urandom")
handle.wait()

page = handle.logs(encoding="base64")  # [!code highlight] [!code word:encoding:1]
raw = b"".join(
    base64.b64decode(frame.data)
    for frame in page.items
    if frame.channel == "stdout"
)
print(f"{len(raw)} bytes")
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `encoding`    | Sets the encoding of the frame data.<br />**Default:** `"text"`<br />**Value:** `text`, with bytes that are not valid UTF-8 as U+FFFD, or `base64` |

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

```python
import time

from daytona import Daytona
from daytona.v2 import CursorExpiredError

daytona = Daytona()
sandbox = daytona.v2.create()

# Keep the logs of an unnamed process until delete(); the process writes 16 MiB
handle = sandbox.process.start(  # [!code highlight]
    "echo first; sleep 2; yes 0123456789abcdef | head -c 16777216",  # [!code highlight]
    keep_logs="until_cleanup",  # [!code highlight] [!code word:keep_logs:1]
)  # [!code highlight]

time.sleep(1)
saved_cursor = handle.logs().next_cursor  # a cursor stored from an earlier read
handle.wait()

try:
    page = handle.logs(cursor=saved_cursor)  # [!code highlight] [!code word:logs:1]
except CursorExpiredError as e:  # [!code highlight] [!code word:CursorExpiredError:1]
    # The position was evicted; restart from the oldest retained frame
    print(f"{saved_cursor} was evicted, reading from {e.first_available_cursor}")
    page = handle.logs(cursor=e.first_available_cursor)  # [!code highlight] [!code word:first_available_cursor:1]

print(f"{len(page.items)} frames, first cursor {page.items[0].cursor}")
handle.delete()
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `cursor`      | Starts the page strictly after this cursor.<br />**Default:** the first frame |
| `keep_logs`   | Sets how long the sandbox keeps the process record and its log.<br />**Default:** `"on_exit_ttl"`<br />**Value:** `until_cleanup`, `on_exit_ttl`, or `none` |

> **Notes:**
>
> - **Limits:** Log retention keeps at most the newest 8 MiB of output per process and 256 MiB across the processes of a sandbox, and removes the oldest frames first.

## Permissions

Log streaming runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                   |
| --------------------- | ---------------------------- |
| **`write:sandboxes`** | Stream and read process logs |
