# Log Streaming (Go SDK)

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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	handle, err := sandbox.Process().Start(ctx,
		`for i in {1..5}; do echo "Step $i"; echo "Error $i" >&2; sleep 1; done`, nil)
	if err != nil {
		log.Fatal(err)
	}

	for event, err := range handle.StreamLogs(ctx, nil) { // [!code highlight] [!code word:StreamLogs:1]
		if err != nil {
			log.Fatal(err)
		}
		if event, ok := event.(daytona.ProcessLogFrameEvent); ok {
			fmt.Printf("[%s]: %s", strings.ToUpper(string(event.Frame.Channel)), event.Frame.Data)
		}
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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	handle, err := sandbox.Process().Start(ctx, `for i in {1..3}; do echo "Step $i"; sleep 1; done`, nil)
	if err != nil {
		log.Fatal(err)
	}

	// The iterator returns after the eof event; a stream error is returned as err
	for event, err := range handle.StreamLogs(ctx, nil) { // [!code highlight] [!code word:StreamLogs:1]
		if err != nil {
			log.Fatal(err)
		}
		switch event := event.(type) {
		case daytona.ProcessLogFrameEvent:
			fmt.Printf("[%s]: %s", strings.ToUpper(string(event.Frame.Channel)), event.Frame.Data)
		case daytona.ProcessLogStateEvent:
			fmt.Println("Process finished:", event.Result)
		case daytona.ProcessLogWarningEvent:
			fmt.Println("Older logs were evicted, resuming from", event.FirstAvailableCursor)
		case daytona.ProcessLogEOFEvent:
			fmt.Println("Stream complete at cursor", event.Cursor)
		}
	}
}
```

### Resume a stream

Resume a stream to continue reading after a dropped connection. A cursor marks a position in a log, and a reader that keeps the cursor of the last item it read can start again right after it.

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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	handle, err := sandbox.Process().Start(ctx, `for i in {1..5}; do echo "Step $i"; sleep 1; done`, nil)
	if err != nil {
		log.Fatal(err)
	}

	// Stop early, remembering the cursor of the last frame processed
	lastCursor := ""
	for frame, err := range handle.Logs(ctx, nil) {
		if err != nil {
			log.Fatal(err)
		}
		lastCursor = frame.Cursor // [!code highlight] [!code word:frame.Cursor:1]
		fmt.Print(frame.Data)
		if strings.HasPrefix(frame.Data, "Step 3") {
			break
		}
	}

	// Resume strictly after the last frame seen
	for frame, err := range handle.Logs(ctx, &daytona.ProcessLogsOptions{Cursor: lastCursor}) { // [!code highlight] [!code word:Cursor\: lastCursor:1]
		if err != nil {
			log.Fatal(err)
		}
		fmt.Print(frame.Data)
	}
}
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `Cursor`      | Starts the stream strictly after this cursor. |

> **Notes:**
>
> - **Effects:** If log retention removed the position of the cursor, the stream continues from the oldest retained frame. `handle.Logs` yields only frames, so use `handle.StreamLogs` to receive the warning event.

## Retrieve all existing logs

Retrieve all existing logs to read the output that a process has written up to now. A log read returns what is stored at the moment of the request, unlike a stream, which waits for more.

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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	handle, err := sandbox.Process().Start(ctx, `for i in {1..3}; do echo "Step $i"; echo "Error $i" >&2; done`, nil)
	if err != nil {
		log.Fatal(err)
	}
	if _, err := handle.Wait(ctx, nil); err != nil {
		log.Fatal(err)
	}

	// Logs produced up to the current point in time
	page, err := handle.LogPage(ctx, nil) // [!code highlight] [!code word:LogPage:1]
	if err != nil {
		log.Fatal(err)
	}
	for _, frame := range page.Items {
		fmt.Printf("[%s]: %s", strings.ToUpper(string(frame.Channel)), frame.Data)
	}
}
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `Limit` | Sets the maximum number of frames on the page.<br />**Default:** `0`<br />**Minimum:** `0`<br />**Maximum:** `5000`<br />**Value:** `0` for the server default of 1000 frames |

### Paginate logs

Paginate logs to read long output in parts. Pagination splits a long result into pages, and each page names the position where the next page starts.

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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// One line every 10 ms, so the output spans many frames
	handle, err := sandbox.Process().Start(ctx, `for i in $(seq 1 1200); do echo "$i"; sleep 0.01; done`, nil)
	if err != nil {
		log.Fatal(err)
	}
	if _, err := handle.Wait(ctx, nil); err != nil {
		log.Fatal(err)
	}

	var frames []daytona.LogFrame
	cursor := ""
	pages := 0
	for {
		page, err := handle.LogPage(ctx, &daytona.ProcessLogsOptions{Cursor: cursor, Limit: 500}) // [!code highlight] [!code word:LogPage:1]
		if err != nil {
			log.Fatal(err)
		}
		frames = append(frames, page.Items...)
		pages++
		cursor = page.NextCursor // [!code highlight] [!code word:NextCursor:1]
		if page.EOF {
			break
		}
	}

	var stdout strings.Builder
	for _, frame := range frames {
		if frame.Channel == daytona.LogChannelStdout {
			stdout.WriteString(frame.Data)
		}
	}
	fmt.Printf("%d frames in %d pages, %d bytes of stdout\n", len(frames), pages, stdout.Len())
}
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `Cursor` | Starts the page strictly after this cursor.<br />**Default:** the first frame |
| `Limit` | Sets the maximum number of frames on the page.<br />**Default:** `0`<br />**Minimum:** `0`<br />**Maximum:** `5000`<br />**Value:** `0` for the server default of 1000 frames |

> **Notes:**
>
> - **Effects:** While the process runs, a page can hold no frames and eof stays false, so read again later from the same cursor.
> - **Recovery:** If the read fails because log retention removed the position of the cursor, read again from the first available cursor that the failure reports.

### Binary output

Binary output is output that is not text, such as compressed data or images, and it can hold byte sequences that are not valid UTF-8. Base64 encodes any bytes as text, so binary data can travel in a text format such as JSON without change.

**main.go:**

```go
package main

import (
	"context"
	"encoding/base64"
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

	handle, err := sandbox.Process().Start(ctx, "head -c 1024 /dev/urandom", nil)
	if err != nil {
		log.Fatal(err)
	}
	if _, err := handle.Wait(ctx, nil); err != nil {
		log.Fatal(err)
	}

	page, err := handle.LogPage(ctx, &daytona.ProcessLogsOptions{Encoding: daytona.LogEncodingBase64}) // [!code highlight] [!code word:LogEncodingBase64:1]
	if err != nil {
		log.Fatal(err)
	}
	var raw []byte
	for _, frame := range page.Items {
		if frame.Channel != daytona.LogChannelStdout {
			continue
		}
		data, err := base64.StdEncoding.DecodeString(frame.Data)
		if err != nil {
			log.Fatal(err)
		}
		raw = append(raw, data...)
	}
	fmt.Printf("%d bytes\n", len(raw))
}
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `Encoding`    | Sets the encoding of the frame data.<br />**Default:** `daytona.LogEncodingText`<br />**Value:** `daytona.LogEncodingText`, with bytes that are not valid UTF-8 as U+FFFD, or `daytona.LogEncodingBase64` |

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

**main.go:**

```go
package main

import (
	"context"
	"errors"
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

	// Keep the logs of an unnamed process until Delete(); the process writes 16 MiB
	handle, err := sandbox.Process().Start(ctx, // [!code highlight]
		"echo first; sleep 2; yes 0123456789abcdef | head -c 16777216", // [!code highlight]
		&daytona.ProcessStartOptions{KeepLogs: daytona.ProcessKeepLogsUntilCleanup}, // [!code highlight] [!code word:KeepLogs\::1]
	) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	time.Sleep(time.Second)
	first, err := handle.LogPage(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	savedCursor := first.NextCursor // a cursor stored from an earlier read
	if _, err := handle.Wait(ctx, nil); err != nil {
		log.Fatal(err)
	}

	page, err := handle.LogPage(ctx, &daytona.ProcessLogsOptions{Cursor: savedCursor}) // [!code highlight] [!code word:LogPage:1]
	var expired *daytona.Error
	if errors.Is(err, daytona.ErrCursorExpired) && errors.As(err, &expired) { // [!code highlight] [!code word:ErrCursorExpired:1]
		// The position was evicted; restart from the oldest retained frame
		oldest := expired.Details.FirstAvailableCursor // [!code highlight] [!code word:FirstAvailableCursor:1]
		fmt.Printf("%s was evicted, reading from %s\n", savedCursor, oldest)
		page, err = handle.LogPage(ctx, &daytona.ProcessLogsOptions{Cursor: oldest}) // [!code highlight] [!code word:LogPage:1]
	}
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("%d frames, first cursor %s\n", len(page.Items), page.Items[0].Cursor)
	if err := handle.Delete(ctx); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| ------------- | --------------- |
| `Cursor` | Starts the page strictly after this cursor.<br />**Default:** the first frame |
| `KeepLogs`    | Sets how long the sandbox keeps the process record and its log.<br />**Default:** `daytona.ProcessKeepLogsOnExitTTL`<br />**Value:** `daytona.ProcessKeepLogsUntilCleanup`, `daytona.ProcessKeepLogsOnExitTTL`, or `daytona.ProcessKeepLogsNone` |

> **Notes:**
>
> - **Limits:** Log retention keeps at most the newest 8 MiB of output per process and 256 MiB across the processes of a sandbox, and removes the oldest frames first.

## Permissions

Log streaming runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                   |
| --------------------- | ---------------------------- |
| **`write:sandboxes`** | Stream and read process logs |
