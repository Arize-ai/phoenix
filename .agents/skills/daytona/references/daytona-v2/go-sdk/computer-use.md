# Computer Use (Go SDK)

Desktop control for agents, through screenshots, mouse, and keyboard.

Computer use is the control of a graphical desktop in a sandbox by an AI agent or a program, through screenshots and mouse and keyboard input. The desktop runs inside the sandbox, so an agent operates desktop applications and websites built only for people, isolated from the computers and accounts of its users.

Daytona runs the desktop of a sandbox as a virtual display inside it, from a start of Computer Use to its stop. Application windows live in that display, and programs in the sandbox see it as their screen.

Use Computer Use to build agents that operate desktop applications, or to test the interface of a GUI application. To watch the desktop or take it over while an agent works, connect to it through [VNC](./vnc-access.md).

## Contents

- [Use cases](#use-cases)
- [Start Computer Use](#start-computer-use)
- [Stop Computer Use](#stop-computer-use)
- [Restart Computer Use](#restart-computer-use)
- [Get status](#get-status)
- [Get process status](#get-process-status)
- [Get all process statuses](#get-all-process-statuses)
- [Restart process](#restart-process)
- [Get process logs](#get-process-logs)
- [Get process errors](#get-process-errors)
- [Mouse operations](#mouse-operations)
- [Keyboard operations](#keyboard-operations)
- [Accessibility operations](#accessibility-operations)
- [Screenshot operations](#screenshot-operations)
- [Screen recording](#screen-recording)
- [Display operations](#display-operations)
- [Permissions](#permissions)

## Use cases

Computer Use is used when a task needs a graphical desktop instead of an API or a shell.

- **Computer-use agents.** An agent reads screenshots and the accessibility tree, then moves the mouse and types to operate desktop applications.

- **Desktop application tests.** GUI tests click, type, and take screenshots to check the state of an application. Each screenshot shows the result of the last action, so a test checks what a person at the desktop would see.

- **Browser automation.** A browser on the sandbox desktop is driven through mouse and keyboard input, for sites that have no API.

- **Agents on Windows and macOS.** Windows and macOS sandboxes provide screenshots, mouse and keyboard input, the accessibility tree, and screen recordings through the same API.

- **Human in the loop.** A person watches or takes over the same desktop through VNC while an agent works.

## Start Computer Use

Start Computer Use to bring up a desktop that a program can see and control. A desktop on a server without a monitor runs on a virtual display server, which draws windows in memory instead of on a screen. A window manager places the windows.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the running Linux sandbox
3. Open the **Desktop** tab
4. Click **Start Desktop**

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

	result, err := sandbox.ComputerUse().Start(ctx, nil) // [!code highlight] [!code word:ComputerUse().Start:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println("Computer use processes started:", result.Message)
	for name, process := range result.Status {
		pid := 0
		if process.PID != nil {
			pid = *process.PID
		}
		fmt.Printf("%s: running=%t pid=%d\n", name, process.Running, pid)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Environment` | Sets the desktop environment of a sandbox.<br />**Default:** the environment last selected by a start or restart, or `daytona.ComputerUseEnvironmentXFCE`<br />**Value:** `daytona.ComputerUseEnvironmentXFCE` or `daytona.ComputerUseEnvironmentGNOME` |
| `Resolution` | Sets the desktop resolution of a sandbox in pixels.<br />**Default:** the resolution last selected by a start or restart, or 1280x720<br />**Value:** 1024x768, 1280x720, or 1920x1080 |

> **Notes:**
>
> - **Compatibility:** A start cannot change the settings of a running desktop, so change them with a [restart](#restart-computer-use).
> - **Effects:** The request also starts the x11vnc server that [VNC access](./vnc-access.md) connects to. A reboot of the sandbox leaves the desktop stopped, so start it again after each reboot.

## Stop Computer Use

Stop Computer Use to shut the desktop down and end the processes that run it. When the display server of a desktop exits, the windows on it are lost.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	result, err := sandbox.ComputerUse().Stop(ctx) // [!code highlight] [!code word:ComputerUse().Stop:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println("Computer use processes stopped:", result.Message)
}
```

> **Notes:**
>
> - **Effects:** The request closes every application window and ends every running recording. Finished recordings stay available to [download](#download-recording).

## Restart Computer Use

Restart Computer Use to replace a desktop with a new one. A restart tears the desktop down and builds a new one, which recovers a desktop that no longer works.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the running Linux sandbox
3. Open the **Desktop** tab
4. Click **Restart Desktop**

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	result, err := sandbox.ComputerUse().Restart(ctx, nil) // [!code highlight] [!code word:ComputerUse().Restart:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(result.Message, result.Desktop) // computer use restarted ready
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Environment` | Sets the desktop environment of a sandbox.<br />**Default:** the environment last selected by a start or restart, or `daytona.ComputerUseEnvironmentXFCE`<br />**Value:** `daytona.ComputerUseEnvironmentXFCE` or `daytona.ComputerUseEnvironmentGNOME` |
| `Resolution` | Sets the desktop resolution of a sandbox in pixels.<br />**Default:** the resolution last selected by a start or restart, or 1280x720<br />**Value:** 1024x768, 1280x720, or 1920x1080 |

> **Notes:**
>
> - **Effects:** The request closes every application window and ends every running recording. A restart of a stopped desktop starts it.

## Get status

Get the status of the desktop to learn whether it accepts actions. A desktop moves through states over its lifecycle, and a program that controls it checks the state before it acts.

| **`desktop`**     | **`status`** | **Meaning**                                                                                               |
| ----------------- | ------------ | --------------------------------------------------------------------------------------------------------- |
| `not_started` | `inactive`   | No desktop exists. Call [start](#start-computer-use).                                                     |
| `starting`    | `inactive`   | Start is in progress. Poll status.                                                                        |
| `ready`       | `active`     | Actions are accepted.                                                                                     |
| `failed`      | `inactive`   | The desktop is gone. `cause.code` and `cause.message` explain why. Call [restart](#restart-computer-use). |

| **Code**                      | **Meaning**                                                                                   |
| ----------------------------- | --------------------------------------------------------------------------------------------- |
| **`desktop_exited`**          | The X server (`xvfb`) exited. Windows in it are lost.                                         |
| **`addon_crashed`**           | The add-on that supervises the desktop died while the desktop was ready.                      |
| **`start_failed`**            | Creating the desktop or probing its readiness failed, for example a missing binary.           |
| **`start_interrupted`**       | The add-on died while the desktop was being created.                                          |
| **`state_corrupt`**           | Retained desktop state could not be read or validated.                                        |
| **`state_persistence_failed`** | A state transition could not be persisted.                                                    |
| **`session_ended`**           | The interactive desktop session ended or left the console.            |
| **`session_replaced`**        | Another interactive desktop session replaced the one the desktop was bound to.  |

| **Python**       | **TypeScript**  | **Go**          | **Description**                      |
| ---------------- | --------------- | --------------- | ------------------------------------ |
| `raw_status`     | `rawStatus`     | `RawStatus`     | The status value the API returned.   |
| `raw_desktop`    | `rawDesktop`    | `RawDesktop`    | The desktop value the API returned.  |
| `cause.raw_code` | `cause.rawCode` | `Cause.RawCode` | The cause code the API returned.     |
| `resolution`     | `resolution`    | `Resolution`    | The resolution the desktop runs at, or the one the next start uses. |
| `environment`    | `environment`   | `Environment`   | The desktop environment of the desktop, or the one the next start uses. |
| `raw_environment` | `rawEnvironment` | `RawEnvironment` | The environment value the API returned. |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the running Linux sandbox
3. Open the **Desktop** tab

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

	status, err := sandbox.ComputerUse().Status(ctx) // [!code highlight] [!code word:ComputerUse().Status:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println("Computer use status:", status.Status, status.Desktop)
	if status.Desktop == daytona.ComputerUseDesktopFailed {
		fmt.Printf("Failure: %s: %s\n", status.Cause.Code, status.Cause.Message)
	}
}
```

> **Notes:**
>
> - **Recovery:** If the desktop is failed, [restart Computer Use](#restart-computer-use).

## Get process status

Get the status of a desktop process to check whether it runs. A desktop is made of several processes, and one of them can fail while the others keep running.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	xvfbStatus, err := sandbox.ComputerUse().Addons().ProcessStatus(ctx, "xvfb") // [!code highlight] [!code word:ComputerUse().Addons().ProcessStatus:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(xvfbStatus.ProcessName, xvfbStatus.Running)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the desktop process.<br />**Required**<br />**Value:** `dbus`, `xvfb`, `wm`, or `x11vnc` |

## Get all process statuses

Get all process statuses to see the state of the whole desktop at once. One view of every process shows which part of a desktop stopped or failed.

| **API field**          | **Description**                                                     |
| ---------------------- | ------------------------------------------------------------------- |
| **`Running`**          | Whether the process is alive.                                       |
| **`Pid`**              | Process ID while the process is running.                            |
| **`Status`**           | `running`, `stopped`, or `failed`.                      |
| **`Failed`**           | Whether the supervisor gave up on the process: `xvfb` after it exits, the other processes after their automatic restarts run out. A process restart or a desktop restart clears it. |
| **`AutoRestart`**      | Whether the supervisor restarts the process automatically.          |
| **`RestartAttempts`**  | Exits in a row within 30 s of starting. It reaches `6` when the supervisor marks the process failed. Resets after a run of 30 s or longer, a process restart, or a desktop start. |
| **`RestartBackoffMs`** | Current restart backoff in milliseconds. The SDKs return it as `restart_backoff` in seconds in Python, `restartBackoffSeconds` in seconds in TypeScript, and `RestartBackoff`, a `time.Duration`, in Go. |
| **`Priority`**         | Relative startup priority within the desktop stack.                 |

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	statuses, err := sandbox.ComputerUse().Addons().Status(ctx) // [!code highlight] [!code word:ComputerUse().Addons().Status:1]
	if err != nil {
		log.Fatal(err)
	}
	for name, process := range statuses {
		pid := 0
		if process.PID != nil {
			pid = *process.PID
		}
		fmt.Printf("%s: %s pid=%d restarts=%d\n", name, process.Status, pid, process.RestartAttempts)
	}
}
```

> **Notes:**
>
> - **Effects:** The response is empty while Computer Use is stopped.

## Restart process

Restart a process to bring one part of a desktop back without tearing down the rest. A process supervisor restarts the programs it watches when they exit, and gives up on a program that keeps failing so that it does not restart forever.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	result, err := sandbox.ComputerUse().Addons().Restart(ctx, "wm") // [!code highlight] [!code word:ComputerUse().Addons().Restart:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(result.Message, result.ProcessName)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the desktop process.<br />**Required**<br />**Value:** `dbus`, `wm`, or `x11vnc` |

> **Notes:**
>
> - **Limits:** A process that exits 6 times in a row within 30 seconds of its start stops restarting and is marked failed.
> - **Effects:** The request clears the failed mark of the process and resets its restart attempts.

## Get process logs

Get process logs to read what a desktop process wrote while it ran. A log records the output of a program, and it can show the cause of a failure that a status does not.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	logs, err := sandbox.ComputerUse().Addons().Logs(ctx, "x11vnc") // [!code highlight] [!code word:ComputerUse().Addons().Logs:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println("x11vnc logs:", logs.Logs)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the desktop process.<br />**Required**<br />**Value:** `dbus`, `xvfb`, `wm`, or `x11vnc` |

> **Notes:**
>
> - **Effects:** The response also holds the output of earlier runs of the process, and it stays readable after Computer Use stops or fails to start.

## Get process errors

Get process errors to read only the error output of a desktop process. Programs write errors to a stream separate from their normal output, so the errors of a program can be read on their own.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	errors, err := sandbox.ComputerUse().Addons().Errors(ctx, "x11vnc") // [!code highlight] [!code word:ComputerUse().Addons().Errors:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println("x11vnc errors:", errors.Errors)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the desktop process.<br />**Required**<br />**Value:** `dbus`, `xvfb`, `wm`, or `x11vnc` |

> **Notes:**
>
> - **Effects:** The response also holds the output of earlier runs of the process, and it stays readable after Computer Use stops or fails to start.

## Mouse operations

Mouse operations are pointer input that a program sends to a desktop in place of a physical mouse. Each operation names a point on the screen in pixels.

### Click

Click to press and release a mouse button at a point on the screen. Applications treat a click as a command on the element under the pointer, and a double click as a separate command.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	_, err = sandbox.ComputerUse().Mouse().Click(ctx, daytona.ComputerUsePoint{X: 100, Y: 200}, nil) // [!code highlight] [!code word:ComputerUse().Mouse().Click:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `position` | Sets the point to click.<br />**Required** |
| `position.X` | Sets the horizontal coordinate in screen pixels.<br />**Required**<br />**Minimum:** `-32768`<br />**Maximum:** `32767` |
| `position.Y` | Sets the vertical coordinate in screen pixels.<br />**Required**<br />**Minimum:** `-32768`<br />**Maximum:** `32767` |
| `Button` | Sets the mouse button.<br />**Default:** `daytona.ComputerUseMouseButtonLeft`<br />**Value:** `daytona.ComputerUseMouseButtonLeft`, `daytona.ComputerUseMouseButtonRight`, or `daytona.ComputerUseMouseButtonMiddle` |
| `Clicks` | Sets the number of clicks and overrides `Double`.<br />**Default:** `1`, or `2` when `Double` is `true`<br />**Minimum:** `1`<br />**Maximum:** `10` |
| `Double` | Makes the click a double click.<br />**Default:** `false` |
| `Modifiers` | Sets the modifier keys to hold during the clicks.<br />**Value:** `daytona.ComputerUseModifierCtrl`, `daytona.ComputerUseModifierAlt`, `daytona.ComputerUseModifierShift`, or `daytona.ComputerUseModifierCmd` |

> **Notes:**
>
> - **Effects:** The request releases a mouse button that a [hold](#hold-a-button) keeps down before it clicks. A modifier key that a [held key](#hold-a-key) keeps down stays down after the clicks.

### Move

Move the pointer to place it over a point on the screen without pressing a button. Applications react to a pointer that rests over an element, for example by showing a tooltip.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	result, err := sandbox.ComputerUse().Mouse().Move(ctx, daytona.ComputerUsePoint{X: 100, Y: 200}) // [!code highlight] [!code word:ComputerUse().Mouse().Move:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Mouse moved to: %d, %d\n", result.X, result.Y)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `position` | Sets the point to move the pointer to.<br />**Required** |
| `position.X` | Sets the horizontal coordinate in screen pixels.<br />**Required**<br />**Minimum:** `-32768`<br />**Maximum:** `32767` |
| `position.Y` | Sets the vertical coordinate in screen pixels.<br />**Required**<br />**Minimum:** `-32768`<br />**Maximum:** `32767` |

### Drag

Drag to press a mouse button at one point, move the pointer to another point, and release the button there. Applications use a drag to move items and select text.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	result, err := sandbox.ComputerUse().Mouse().Drag(ctx, daytona.ComputerUseDrag{ // [!code highlight] [!code word:ComputerUse().Mouse().Drag:1]
		Start: daytona.ComputerUsePoint{X: 50, Y: 50}, // [!code highlight]
		End:   daytona.ComputerUsePoint{X: 150, Y: 150}, // [!code highlight]
	}, &daytona.ComputerUseDragOptions{Button: daytona.ComputerUseMouseButtonLeft}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Drag ended at %d, %d\n", result.X, result.Y)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `gesture` | Sets the start and end points of the drag.<br />**Required** |
| `gesture.Start` | Sets the start point in screen pixels.<br />**Required**<br />**Format:** a ComputerUsePoint whose X and Y are screen pixels from -32768 to 32767 |
| `gesture.End` | Sets the end point in screen pixels.<br />**Required**<br />**Format:** a ComputerUsePoint whose X and Y are screen pixels from -32768 to 32767 |
| `Button` | Sets the mouse button to hold.<br />**Default:** `daytona.ComputerUseMouseButtonLeft`<br />**Value:** `daytona.ComputerUseMouseButtonLeft`, `daytona.ComputerUseMouseButtonRight`, or `daytona.ComputerUseMouseButtonMiddle` |
| `Modifiers` | Sets the modifier keys to hold during the drag.<br />**Value:** `daytona.ComputerUseModifierCtrl`, `daytona.ComputerUseModifierAlt`, `daytona.ComputerUseModifierShift`, or `daytona.ComputerUseModifierCmd` |

> **Notes:**
>
> - **Effects:** The request releases a mouse button that a [hold](#hold-a-button) keeps down before it drags. A modifier key that a [held key](#hold-a-key) keeps down stays down after the drag.

### Hold a button

Hold a button to press a mouse button and keep it down across later operations. Programs use a held button to build a drag from separate moves, or to press on an element for as long as an application needs.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	result, err := sandbox.ComputerUse().Mouse().Down(ctx, &daytona.ComputerUseMouseButtonOptions{ // [!code highlight] [!code word:ComputerUse().Mouse().Down:1]
		Button:   daytona.ComputerUseMouseButtonLeft, // [!code highlight]
		Position: &daytona.ComputerUsePoint{X: 100, Y: 200}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Button held at %d, %d\n", result.X, result.Y)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Button` | Sets the mouse button to hold.<br />**Default:** `daytona.ComputerUseMouseButtonLeft`<br />**Value:** `daytona.ComputerUseMouseButtonLeft`, `daytona.ComputerUseMouseButtonRight`, or `daytona.ComputerUseMouseButtonMiddle` |
| `Position` | Sets the point in screen pixels to move the pointer to first.<br />**Default:** the current pointer position<br />**Format:** a ComputerUsePoint whose X and Y are screen pixels |

> **Notes:**
>
> - **Effects:** The button stays down until a [release](#release-a-button), or until the desktop stops or restarts. Holding a button that is already down does nothing.

### Release a button

Release a button to let go of a mouse button that a hold keeps down. A hold and a release at two points make a drag from separate operations.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	result, err := sandbox.ComputerUse().Mouse().Up(ctx, &daytona.ComputerUseMouseButtonOptions{ // [!code highlight] [!code word:ComputerUse().Mouse().Up:1]
		Button:   daytona.ComputerUseMouseButtonLeft, // [!code highlight]
		Position: &daytona.ComputerUsePoint{X: 150, Y: 250}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Button released at %d, %d\n", result.X, result.Y)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Button` | Sets the mouse button to release.<br />**Default:** `daytona.ComputerUseMouseButtonLeft`<br />**Value:** `daytona.ComputerUseMouseButtonLeft`, `daytona.ComputerUseMouseButtonRight`, or `daytona.ComputerUseMouseButtonMiddle` |
| `Position` | Sets the point in screen pixels to move the pointer to first.<br />**Default:** the current pointer position<br />**Format:** a ComputerUsePoint whose X and Y are screen pixels |

> **Notes:**
>
> - **Effects:** Releasing a button that is not held does nothing.

### Scroll

Scroll to turn the mouse wheel over a point on the screen, vertically or horizontally. The application under the pointer decides how far one turn of the wheel moves its content.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	result, err := sandbox.ComputerUse().Mouse().Scroll(ctx, daytona.ComputerUseScroll{ // [!code highlight] [!code word:ComputerUse().Mouse().Scroll:1]
		Position:  daytona.ComputerUsePoint{X: 100, Y: 200}, // [!code highlight]
		Direction: daytona.ComputerUseScrollDown, // [!code highlight]
	}, nil) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(result.Success)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `gesture` | Sets the point and the direction of the scroll.<br />**Required** |
| `gesture.Position` | Sets the point to scroll at in screen pixels.<br />**Required**<br />**Format:** a ComputerUsePoint whose X and Y are screen pixels from -32768 to 32767 |
| `gesture.Direction` | Sets the scroll direction.<br />**Required**<br />**Value:** `daytona.ComputerUseScrollUp`, `daytona.ComputerUseScrollDown`, `daytona.ComputerUseScrollLeft`, or `daytona.ComputerUseScrollRight` |
| `Amount` | Sets the number of wheel ticks.<br />**Default:** `1`<br />**Minimum:** `0`<br />**Maximum:** `100` |
| `Modifiers` | Sets the modifier keys to hold during the scroll.<br />**Value:** `daytona.ComputerUseModifierCtrl`, `daytona.ComputerUseModifierAlt`, `daytona.ComputerUseModifierShift`, or `daytona.ComputerUseModifierCmd` |

> **Notes:**
>
> - **Effects:** A modifier key that a [held key](#hold-a-key) keeps down stays down after the scroll.

### Get position

Get the position of the pointer to learn where it is on the screen. A program that shares the desktop with a person cannot assume that the pointer is where the program left it.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	position, err := sandbox.ComputerUse().Mouse().Position(ctx) // [!code highlight] [!code word:ComputerUse().Mouse().Position:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Mouse is at: %d, %d\n", position.X, position.Y)
}
```

## Keyboard operations

Keyboard operations are key input that a program sends to a desktop in place of a physical keyboard. A keyboard map translates each key to the characters it produces, so the same key can produce different characters on different maps.

### Type

Type to enter text on the desktop as a sequence of key presses. Each character becomes the key, or the key with a modifier, that produces it on the keyboard map.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	err = sandbox.ComputerUse().Keyboard().Type(ctx, "Hello, World!", nil) // [!code highlight] [!code word:ComputerUse().Keyboard().Type:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `text` | Sets the text to type.<br />**Required**<br />**Maximum:** 4096 Unicode code points |
| `Delay` | Sets the pause between characters, rounded up to whole milliseconds.<br />**Default:** `0`<br />**Minimum:** `0`<br />**Maximum:** `time.Second`, or 25 seconds divided by the number of characters in text when that is lower<br />**Format:** a time.Duration |

### Press

Press a key to send one key stroke, with or without modifier keys held down. A modifier key, such as Ctrl or Shift, changes what another key does while it is held.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	err = sandbox.ComputerUse().Keyboard().Key(ctx, "enter", nil) // [!code highlight] [!code word:ComputerUse().Keyboard().Key:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `key` | Sets the key to press.<br />**Required**<br />**Format:** a [supported key](#supported-keys) name |
| `Modifiers` | Sets the modifier keys to hold during the press, in order.<br />**Value:** `daytona.ComputerUseModifierCtrl`, `daytona.ComputerUseModifierAlt`, `daytona.ComputerUseModifierShift`, or `daytona.ComputerUseModifierCmd` |

> **Notes:**
>
> - **Effects:** A modifier key that a [held key](#hold-a-key) keeps down stays down after the press.

### Press a hotkey

Press a hotkey to send a combination of keys as one command. A hotkey, such as Ctrl+C, is a chord of modifier keys and one key, pressed together.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	err = sandbox.ComputerUse().Keyboard().Hotkey(ctx, "ctrl+c") // [!code highlight] [!code word:ComputerUse().Keyboard().Hotkey:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `keys` | Sets the key combination to press.<br />**Required**<br />**Format:** [supported key](#supported-keys) names joined by plus signs, with the key last |

### Hold a key

Hold a key to press a key and keep it down across later operations. A held modifier key, such as Shift, changes the clicks, drags, scrolls, and key presses that follow it.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	err = sandbox.ComputerUse().Keyboard().Down(ctx, "shift") // [!code highlight] [!code word:ComputerUse().Keyboard().Down:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `key` | Sets the key to hold.<br />**Required**<br />**Format:** a [supported key](#supported-keys) name |

> **Notes:**
>
> - **Compatibility:** On macOS, a character works only when the US keyboard layout has a key for it.
> - **Effects:** The key stays down until a [release](#release-a-key), or until the desktop stops or restarts. Holding a key that is already down does nothing.

### Release a key

Release a key to let go of a key that a hold keeps down. A held modifier key changes the key presses and mouse operations that follow it until its release.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	err = sandbox.ComputerUse().Keyboard().Up(ctx, "shift") // [!code highlight] [!code word:ComputerUse().Keyboard().Up:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `key` | Sets the key to release.<br />**Required**<br />**Format:** a [supported key](#supported-keys) name |

> **Notes:**
>
> - **Compatibility:** On macOS, a character works only when the US keyboard layout has a key for it.
> - **Effects:** Releasing a key that is not held does nothing.

### Supported keys

Key names are the words that identify keys in keyboard input, such as enter for the Enter key. A key name stands for a physical key, while a single character stands for the key that produces it.

The key names of a sandbox desktop are the vocabulary that its key presses and hotkeys share, so one name presses the same key in both. The application with focus receives a named key as it would a key from a physical keyboard.

Use these names for the key of a [press](#press), a [hold](#hold-a-key), or a [release](#release-a-key), and for each key of a [hotkey](#press-a-hotkey). For a character outside the keymap of the display, use [type](#type) instead.

| **Category**  | **Keys**                                                                                                      |
| ------------- | ------------------------------------------------------------------------------------------------------------- |
| Modifiers     | `ctrl` (alias `control`), `alt`, `shift`, `cmd` (aliases `super`, `meta`, `win`)                             |
| Editing       | `enter` (alias `return`), `tab`, `escape` (alias `esc`), `backspace`, `delete` (alias `del`), `space`        |
| Navigation    | `home`, `end`, `pageup` (alias `page_up`), `pagedown` (alias `page_down`), `insert`, `up`, `down`, `left`, `right` |
| Function keys | `f1` through `f12`                                                                                            |
| Symbols       | `minus`, `plus`, `equal` (alias `equals`)                                                                     |
| Characters    | Any single character in the keymap of the display, for example `a`, `A`, `5`, `/`, `-`. A character keeps its case, so `A` presses Shift and `a`, while the key names in the other rows ignore case. In press and hotkey, a character outside the keymap returns `400`; use [type](#type) for it. In the keys parameter, write `plus` for `+`. |

## Accessibility operations

Accessibility operations are reads and actions on the accessibility tree, the structure that applications expose to assistive technology such as screen readers. Each element of an interface is a node in the tree with a role, a name, and states, so a program finds a button by name.

| **Scope**     | **Root**                                                                                           |
| ------------- | -------------------------------------------------------------------------------------------------- |
| **`focused`** | The application whose state includes `active`, else the first registered application. Default.     |
| **`pid`**     | The application owned by process `pid`. Returns `404` if no accessible application has that PID.   |
| **`all`**     | The AT-SPI registry root, covering every application.                                              |

| **API field**     | **Description**                                                                                            |
| ----------------- | ---------------------------------------------------------------------------------------------------------- |
| **`id`**          | The bus name and the object path of the element, joined with a colon.                                      |
| **`role`**        | The AT-SPI role name, passed through unchanged.                                                            |
| **`name`**        | The accessible name.                                                                                       |
| **`bounds`**      | The x, y, width, and height in screen pixels, all zero for a node without the AT-SPI component interface. |
| **`states`**      | The [node states](#find-nodes), with any other state as `state:` followed by the AT-SPI state number.      |
| **`description`** | The accessible description, omitted when empty.                                                            |
| **`actions`**     | The names of the actions that the node supports, omitted when empty.                                       |
| **`children`**    | The child nodes, omitted when empty and never included in find matches.                                    |
| **`value`**       | Never set on Linux.                                                                                        |

### Get tree

Get the tree to read the accessibility structure of an interface in one call. The tree starts at a root and holds the elements below it, so it shows how the elements of a window nest.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	tree, err := sandbox.ComputerUse().A11y().Tree(ctx, daytona.ComputerUseA11yScopeFocused, nil) // [!code highlight] [!code word:ComputerUse().A11y().Tree:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(tree.Root.Role, tree.Root.Name, tree.Truncated)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `scope` | Sets the root of the search.<br />**Required**<br />**Value:** `daytona.ComputerUseA11yScopeFocused`, `daytona.ComputerUseA11yScopePID`, or `daytona.ComputerUseA11yScopeAll` |
| `MaxDepth` | Limits the depth below the root.<br />**Default:** `256`<br />**Minimum:** `0`<br />**Maximum:** `256`<br />**Value:** `0` for the root only |
| `PID` | Selects the application by the ID of its process.<br />**Only with:** scope `daytona.ComputerUseA11yScopePID` |

> **Notes:**
>
> - **Limits:** A tree holds at most 2000 nodes and takes at most 2 seconds to read, so a larger tree comes back cut short and marked truncated.

### Find nodes

Find nodes to locate the elements in an accessibility tree that match a description. A search by role and name finds an element, such as a button labeled Submit, without reading the whole tree.

**Node states:**

| **Node states** |
| --- |
| `invalid`, `active`, `armed`, `busy`, `checked`, `collapsed`, `defunct`, `editable`, `enabled`, `expandable`, `expanded`, `focusable`, `focused`, `has-tooltip`, `horizontal`, `iconified`, `modal`, `multi-line`, `multiselectable`, `opaque`, `pressed`, `resizable`, `selectable`, `selected`, `sensitive`, `showing`, `single-line`, `stale`, `transient`, `vertical`, `visible`, `manages-descendants`, `indeterminate`, `required`, `truncated`, `animated` |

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	role, name := "button", "Submit"
	buttons, err := sandbox.ComputerUse().A11y().Find(ctx, daytona.ComputerUseA11yScopeFocused, &daytona.ComputerUseA11yFindOptions{ // [!code highlight] [!code word:ComputerUse().A11y().Find:1]
		Role: &role, // [!code highlight]
		Name: &name, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	for _, node := range buttons.Matches {
		fmt.Println(node.ID, node.Name, node.Bounds.X, node.Bounds.Y)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `scope` | Sets the root of the search.<br />**Required**<br />**Value:** `daytona.ComputerUseA11yScopeFocused`, `daytona.ComputerUseA11yScopePID`, or `daytona.ComputerUseA11yScopeAll` |
| `Limit` | Caps the number of matches.<br />**Default:** `50`<br />**Value:** `0` or less for the default |
| `Name` | Matches the accessible name. |
| `NameMatch` | Sets how Name is compared.<br />**Default:** `daytona.ComputerUseA11yNameMatchExact`<br />**Value:** `daytona.ComputerUseA11yNameMatchExact`, `daytona.ComputerUseA11yNameMatchSubstring`, or `daytona.ComputerUseA11yNameMatchRegex`, with the regex mode taking a valid regular expression in Name |
| `PID` | Selects the application by the ID of its process.<br />**Only with:** scope `daytona.ComputerUseA11yScopePID` |
| `Role` | Matches the node role exactly. |
| `States` | Requires every listed state on the node.<br />**Format:** a list of state names<br />**Value:** the [node states](#find-nodes) |

> **Notes:**
>
> - **Limits:** A search visits at most 5000 nodes in at most 2 seconds, so a larger search comes back cut short and marked truncated.

### Focus node

Focus a node to make it the element that receives keyboard input. One element of a desktop has focus at a time, and typed text goes to that element.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	role, name := "button", "Submit"
	found, err := sandbox.ComputerUse().A11y().Find(ctx, daytona.ComputerUseA11yScopeFocused, &daytona.ComputerUseA11yFindOptions{
		Role: &role,
		Name: &name,
	})
	if err != nil {
		log.Fatal(err)
	}
	node := found.Matches[0]

	if err = sandbox.ComputerUse().A11y().Focus(ctx, node.ID); err != nil { // [!code highlight] [!code word:ComputerUse().A11y().Focus:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the node to focus.<br />**Required**<br />**Format:** a node ID from [get tree](#get-tree) or [find nodes](#find-nodes) |

### Invoke node

Invoke a node to run one of its actions, such as pressing a button. An accessible element lists the actions it supports by name, and a program runs one without the mouse or the keyboard.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	role, name := "button", "Submit"
	found, err := sandbox.ComputerUse().A11y().Find(ctx, daytona.ComputerUseA11yScopeFocused, &daytona.ComputerUseA11yFindOptions{
		Role: &role,
		Name: &name,
	})
	if err != nil {
		log.Fatal(err)
	}
	node := found.Matches[0]

	if err = sandbox.ComputerUse().A11y().Invoke(ctx, node.ID, nil); err != nil { // [!code highlight] [!code word:ComputerUse().A11y().Invoke:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the node to invoke.<br />**Required**<br />**Format:** a node ID from [get tree](#get-tree) or [find nodes](#find-nodes) |
| `Action` | Sets the action to run.<br />**Default:** the node's click action, or its first action<br />**Format:** a name from the node's actions list |

### Set node value

Set the value of a node to write text into an editable element in one step. Editable elements, such as text fields and text areas, hold their content as text that a program can replace directly.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	role := "entry"
	found, err := sandbox.ComputerUse().A11y().Find(ctx, daytona.ComputerUseA11yScopeFocused, &daytona.ComputerUseA11yFindOptions{
		Role: &role,
	})
	if err != nil {
		log.Fatal(err)
	}
	node := found.Matches[0]
	if err = sandbox.ComputerUse().A11y().SetValue(ctx, node.ID, "hello"); err != nil { // [!code highlight] [!code word:ComputerUse().A11y().SetValue:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the node to write to.<br />**Required**<br />**Format:** a node ID from [get tree](#get-tree) or [find nodes](#find-nodes) |
| `value` | Sets the text that replaces the content of the node.<br />**Required** |

## Screenshot operations

Screenshot operations are captures of the pixels of a screen as an image. A program that controls a desktop reads screenshots to see the result of its last action and to find the next element.

### Take full screen

Take a full-screen screenshot to capture everything that a person at the desktop sees. A full-screen image covers every window on the display and the background behind them.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	screenshot, err := sandbox.ComputerUse().Screen().Screenshot(ctx, nil) // [!code highlight] [!code word:ComputerUse().Screen().Screenshot:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Screenshot size: %d bytes\n", screenshot.SizeBytes)
	if err = os.WriteFile("screen.png", screenshot.Data, 0o644); err != nil {
		log.Fatal(err)
	}
}
```

### Take region

Take a region screenshot to capture one rectangle of the screen. An image of a smaller area holds only the part that matters, and it is smaller to transfer and to process.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	screenshot, err := sandbox.ComputerUse().Screen().Screenshot(ctx, &daytona.ComputerUseScreenshotOptions{ // [!code highlight]
		Region: &daytona.ComputerUseRegion{X: 100, Y: 100, Width: 300, Height: 200}, // [!code highlight] [!code word:Region\::1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Captured region: %d bytes\n", screenshot.SizeBytes)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the screen rectangle to capture.<br />**Format:** x, y, width, and height in pixels, with a width and height of at least `1` |

### Take compressed

Take a compressed screenshot to capture the screen as a smaller image. Lossy formats such as JPEG, and a lower scale, trade image detail for size.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	quality := 80
	screenshot, err := sandbox.ComputerUse().Screen().Screenshot(ctx, &daytona.ComputerUseScreenshotOptions{ // [!code highlight]
		Format:  daytona.ComputerUseScreenshotJPEG, // [!code highlight] [!code word:Format:1]
		Quality: &quality, // [!code highlight] [!code word:Quality:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Compressed size: %d bytes\n", screenshot.SizeBytes)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Format` | Sets the image format.<br />**Default:** `daytona.ComputerUseScreenshotPNG`<br />**Value:** `daytona.ComputerUseScreenshotPNG` or `daytona.ComputerUseScreenshotJPEG` |
| `Quality` | Sets the JPEG quality.<br />**Default:** `85`<br />**Minimum:** `1`<br />**Maximum:** `100` |
| `Scale` | Resizes the captured image by a factor.<br />**Default:** `1.0`<br />**Minimum:** `0.1`<br />**Maximum:** `1.0` |
| `ShowCursor` | Returns the pointer coordinates with the screenshot.<br />**Default:** `false` |

### Take compressed region

Take a compressed region screenshot to capture one rectangle of the screen as a smaller image. It combines the smaller area of a region with the smaller encoding of compression.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	quality := 80
	screenshot, err := sandbox.ComputerUse().Screen().Screenshot(ctx, &daytona.ComputerUseScreenshotOptions{ // [!code highlight]
		Region:  &daytona.ComputerUseRegion{X: 0, Y: 0, Width: 800, Height: 600}, // [!code highlight] [!code word:Region\::1]
		Format:  daytona.ComputerUseScreenshotJPEG, // [!code highlight] [!code word:Format:1]
		Quality: &quality, // [!code highlight] [!code word:Quality:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Compressed size: %d bytes\n", screenshot.SizeBytes)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Format` | Sets the image format.<br />**Default:** `daytona.ComputerUseScreenshotPNG`<br />**Value:** `daytona.ComputerUseScreenshotPNG` or `daytona.ComputerUseScreenshotJPEG` |
| `Quality` | Sets the JPEG quality.<br />**Default:** `85`<br />**Minimum:** `1`<br />**Maximum:** `100` |
| `Region` | Sets the screen rectangle to capture.<br />**Format:** x, y, width, and height in pixels, with a width and height of at least `1` |

## Screen recording

Screen recording is the capture of a desktop as a video over time. A recording shows a sequence of actions and their effects, which a single screenshot cannot show.

| **Field**              | **Description**                                                                                           |
| ---------------------- | --------------------------------------------------------------------------------------------------------- |
| `id`, `ID` | Recording ID, prefixed `rec_`. Used for stop, get, download, and delete.                                 |
| `fileName`, `file_name`, `FileName` | `<label>-<id>.mp4`. Label characters other than letters, digits, and `-` are replaced with `_`. The label defaults to `recording`. |
| `filePath`, `file_path`, `FilePath` | Path of the file inside the sandbox.                                                                 |
| `startTime`, `start_time`, `StartTime` | Start time: an RFC 3339 string in TypeScript and the API, a `datetime` in Python, a `time.Time` in Go.                 |
| `endTime`, `end_time`, `EndTime` | End time, in the same type as the start time. Absent, or zero in Go, until the recording is finalized.               |
| `status`, `Status` | See the status table below.                                                                               |
| `durationSeconds`, `duration_seconds`, `Duration` | Elapsed seconds while active, or the final duration. Go returns a `*time.Duration`, nil until reported.                                   |
| `sizeBytes`, `size_bytes`, `SizeBytes` | Current file size while active, or the final size. Go returns a `*int64`, nil until reported.                                                 |

| **Status**                   | **Meaning**                                                                          |
| ---------------------------- | ------------------------------------------------------------------------------------ |
| `recording`              | Capturing.                                                                           |
| `stopping`               | Stop was requested and the encoder is finalizing the file.                          |
| `duration_limit_reached` | The 15 minute cap was hit. The recording keeps this status once the file is finalized. |
| `size_limit_reached`     | The 512 MiB cap was hit. The recording keeps this status once the file is finalized.  |
| `completed`              | Terminal. The file is ready to download.                                             |
| `interrupted`            | Terminal. The recording was cut off before the encoder finished the file, for example because the encoder was killed after a stop or a cap. The partial file is kept. |
| `failed`                 | Terminal. The encoder exited with an error, or the file is smaller than 1 KiB. The partial file of an encoder that failed after a stop or a cap is kept. Otherwise the file is deleted, so download returns `404`. |

### Start recording

Start a recording to capture what happens on the desktop from that moment until the recording ends. A recording is a video file that grows while the capture runs.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	recording, err := sandbox.ComputerUse().Recordings().Start(ctx, nil) // [!code highlight] [!code word:ComputerUse().Recordings().Start:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Recording started: %s\n", recording.ID)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Label` | Sets the prefix of the file name.<br />**Default:** `"recording"`<br />**Maximum:** 120 characters<br />**Format:** letters, digits, and hyphens, with any other character replaced by an underscore |

> **Notes:**
>
> - **Limits:** A desktop runs at most 2 recordings at once. A recording ends on its own after 15 minutes or 512 MiB.
> - **Effects:** The desktop keeps the 20 newest finished recordings and deletes the files of older ones.

### Stop recording

Stop a recording to end the capture and have the encoder finalize the video file. A video file is complete only after the encoder writes the last frames and the index that players read.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	recording, err := sandbox.ComputerUse().Recordings().Start(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}

	stoppedRecording, err := sandbox.ComputerUse().Recordings().Stop(ctx, recording.ID) // [!code highlight] [!code word:ComputerUse().Recordings().Stop:1]
	if err != nil {
		log.Fatal(err)
	}
	if stoppedRecording.Duration != nil {
		fmt.Printf("Recording stopped: %s\n", *stoppedRecording.Duration)
	}
	fmt.Printf("Saved to: %s\n", stoppedRecording.FilePath)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the recording to stop.<br />**Required**<br />**Format:** a recording ID |

> **Notes:**
>
> - **Effects:** The response holds the final status, so use the file only when the status is `completed`, `duration_limit_reached`, or `size_limit_reached`.

### List recordings

List recordings to find the recordings that a desktop holds. A list returns the stored records of one kind of resource.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	recordings, err := sandbox.ComputerUse().Recordings().List(ctx) // [!code highlight] [!code word:ComputerUse().Recordings().List:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Total recordings: %d\n", len(recordings))
	for _, rec := range recordings {
		fmt.Printf("- %s: %s\n", rec.FileName, rec.Status)
	}
}
```

> **Notes:**
>
> - **Effects:** The list also holds failed recordings and recordings that are still capturing, so check the status and end time of each before you use its file.

### Get recording

Get a recording to read its details by ID. The details of a recording change while the recording captures, and they no longer change after it ends.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	recording, err := sandbox.ComputerUse().Recordings().Start(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}

	recordingDetail, err := sandbox.ComputerUse().Recordings().Get(ctx, recording.ID) // [!code highlight] [!code word:ComputerUse().Recordings().Get:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Recording: %s\n", recordingDetail.FileName)
	fmt.Printf("Status: %s\n", recordingDetail.Status)
	if recordingDetail.Duration != nil {
		fmt.Printf("Duration: %s\n", *recordingDetail.Duration)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the recording to get.<br />**Required**<br />**Format:** a recording ID |

> **Notes:**
>
> - **Effects:** A recording without an end time is still capturing, so wait for the end time before you use its file.

### Delete recording

Delete a recording to remove its video file from the sandbox and free its disk space. Deletion removes a file permanently, so a recording that is not copied elsewhere cannot be recovered.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	recording, err := sandbox.ComputerUse().Recordings().Start(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}

	if err = sandbox.ComputerUse().Recordings().Delete(ctx, recording.ID); err != nil { // [!code highlight] [!code word:ComputerUse().Recordings().Delete:1]
		log.Fatal(err)
	}
	fmt.Println("Recording deleted successfully")
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the recording to delete.<br />**Required**<br />**Format:** a recording ID |

> **Notes:**
>
> - **Effects:** The request stops a recording that is still capturing before it deletes the file.

### Download recording

Download a recording to copy its video file from the sandbox to local disk. A download is a copy over the network: the file arrives on local disk, and the original stays where it was.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	recording, err := sandbox.ComputerUse().Recordings().Start(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	if _, err = sandbox.ComputerUse().Recordings().Stop(ctx, recording.ID); err != nil {
		log.Fatal(err)
	}

	data, err := sandbox.ComputerUse().Recordings().Download(ctx, recording.ID, nil) // [!code highlight] [!code word:ComputerUse().Recordings().Download:1]
	if err != nil {
		log.Fatal(err)
	}
	if err = os.WriteFile("local_recording.mp4", data, 0o644); err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Downloaded %d bytes\n", len(data))
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the recording to download.<br />**Required**<br />**Format:** a recording ID |
| `MaxResponseBytes` | Sets the response size cap for this call in bytes.<br />**Default:** the client's cap, 1 GiB unless the client sets another<br />**Value:** `daytona.NoLimit` for no limit |

> **Notes:**
>
> - **Prerequisites:** The recording must have ended with a status of `completed`, `duration_limit_reached`, or `size_limit_reached`.
> - **Compatibility:** The client holds the whole file in memory, so download a large recording from its file path with a [large file download](./file-system-operations.md#download-large-files).

## Display operations

Display operations are reads of the layout of a screen and the windows on it. A program uses them to learn the size of the screen and where each window sits before it acts.

### Get info

Get display information to learn the size and position of each screen. A display server can show several screens, each placed at an offset in one shared coordinate space.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	displays, err := sandbox.ComputerUse().Displays().Info(ctx) // [!code highlight] [!code word:ComputerUse().Displays().Info:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Total displays: %d\n", len(displays))
	for _, display := range displays {
		fmt.Printf("Display %d: %dx%d at %d,%d\n", display.ID, display.Width, display.Height, display.X, display.Y)
	}
}
```

### Get windows

Get windows to list the windows open on a desktop. Each application draws in one or more windows, and the window manager keeps track of them.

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
	if _, err = sandbox.ComputerUse().Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	windows, err := sandbox.ComputerUse().Displays().Windows(ctx) // [!code highlight] [!code word:ComputerUse().Displays().Windows:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Found %d open windows:\n", len(windows))
	for _, window := range windows {
		fmt.Printf("- %s (ID: %d, active: %t)\n", window.Title, window.ID, window.IsActive)
	}
}
```

## Permissions

Computer Use runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the desktop or toolbox operation grants the same access to one sandbox, without an API key. The sandbox read permission alone grants no toolbox access.

| **Permission**        | **Grants**                                                        |
| --------------------- | ----------------------------------------------------------------- |
| **`write:sandboxes`** | Control the desktop, mouse, keyboard, screenshots, and recordings |
