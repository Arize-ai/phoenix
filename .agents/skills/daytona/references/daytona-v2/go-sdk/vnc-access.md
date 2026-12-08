# Desktop (Go SDK)

Interact with your sandbox's graphical desktop environment directly in the browser.

VNC access is viewing and controlling the graphical desktop of a sandbox over VNC (Virtual Network Computing). A person uses it to watch an agent on the desktop, or to take it over. It also lets a person run GUI applications in a sandbox that has no physical display.

Daytona gives every Linux sandbox except a GPU sandbox a graphical desktop, which all connected viewers share. The desktop is part of the sandbox runtime rather than its image, and it runs from its start until it is stopped or the sandbox stops.

Use VNC access to work with GUI applications in a Linux sandbox, or to watch GUI tests and inspect the desktop after a failure. To let an AI agent operate the desktop from code instead, use [computer use](./computer-use.md). A viewer reaches the desktop only after the desktop is started and while the sandbox runs.

## Contents

- [Use cases](#use-cases)
- [Start the desktop](#start-the-desktop)
- [Desktop operations](#desktop-operations)
- [Desktop states](#desktop-states)
- [Connect your own VNC client](#connect-your-own-vnc-client)
- [Automate the desktop](#automate-the-desktop)
- [Sandbox activity](#sandbox-activity)
- [Permissions](#permissions)

## Use cases

VNC access is used when a person needs to see or operate the desktop of a sandbox.

- **Computer-use agents.** A person follows what an agent does on the desktop as it happens, from the browser. The agent drives the mouse and keyboard through Computer Use, and VNC shows the same desktop. Desktop interaction calls, such as screenshots and mouse and keyboard input, fail with a desktop-not-ready error until the desktop is ready.

- **Takeover from an agent.** A person operates the desktop directly when an agent cannot continue, for example at a login screen. The **Desktop** tab in the dashboard gives mouse and keyboard control over the same desktop. Only members whose project API key has the sandbox write permission see that tab.

- **GUI applications.** Desktop applications with no web or command-line interface run in the sandbox and are used from the browser. The desktop stack ships with the sandbox runtime, so it works on any Linux image, including custom images without desktop packages. The virtual display runs at 1280x720 unless you start or restart it at 1024x768 or 1920x1080.

- **Desktop test debugging.** A person watches GUI tests run and inspects the desktop after a failure. A desktop restart clears all application windows, so inspect the desktop before you restart it. When the desktop itself fails, its status carries a cause with a code and a message.

- **Your own VNC client.** Any VNC client that supports WebSocket, such as noVNC, connects to the desktop through the Daytona proxy. An application embeds the desktop in its own interface. Browser clients that cannot set headers pass the API key as a query parameter.

## Start the desktop

Start the desktop to give a sandbox a graphical session for viewers and agents. A Linux desktop is a set of processes around a display server that holds the windows.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Desktop** tab
4. Click **Start Desktop**

## Desktop operations

Desktop operations are the actions that inspect or change a desktop after it starts. A desktop is the graphical interface of an operating system, drawn by a display server.

### Get desktop status

Get the desktop status to learn whether a desktop is running before a step that needs it. A status is a report of the state of a process or service at the moment of the request.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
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

	status, err := sandbox.ComputerUse().Status(ctx)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println("VNC status:", status.Status, status.Desktop)
}
```

### Stop the desktop

Stop the desktop to end its processes when the sandbox no longer needs a graphical session. Stopping a desktop ends the programs that draw and share the screen, and every application window on the display closes with them. A desktop that no one watches or drives still holds memory and processor time.

A stop of a desktop ends all of its processes, even those that ignore the request to exit, and leaves the sandbox running without a desktop. A failed desktop keeps its failed state through a stop, until a restart clears it.

Stop the desktop [in code](./computer-use.md#stop-computer-use) when no one needs it, such as after an agent finishes a GUI task. Stopping the sandbox ends its desktop as well, so a separate stop matters only while the sandbox keeps running. [Restart](#restart-the-desktop) a failed desktop instead of starting it, because a start on a failed desktop is refused.

### Restart the desktop

Restart the desktop to replace its processes with a fresh desktop. A restart tears down the running processes and starts new ones in their place.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Desktop** tab
4. Click **Restart Desktop**

## Desktop states

Desktop states are the stages of the lifecycle of a desktop, from the first start to a stop or a failure. Each state decides which actions the desktop accepts.

| **`desktop`**     | **Meaning**                                                          | **Next step**                                      |
| ----------------- | -------------------------------------------------------------------- | -------------------------------------------------- |
| `not_started`     | No desktop is running. Also the state after a sandbox stop or start. | [Start](#start-the-desktop) the desktop.           |
| `starting`        | The desktop stack is coming up.                                      | Poll the status until `ready`.                     |
| `ready`           | The desktop is running and the VNC server accepts connections.       | Connect a viewer or run Computer Use operations.   |
| `failed`          | The desktop stopped working. `cause` carries `code` and `message`.   | [Restart](#restart-the-desktop) the desktop.       |

| **`cause.code`**           | **Meaning**                                                                   |
| -------------------------- | ----------------------------------------------------------------------------- |
| `desktop_exited`           | The X server (`xvfb`) exited. Windows live inside it, so the desktop is gone. |
| `addon_crashed`            | The desktop supervisor died while a desktop existed.                          |
| `start_failed`             | Starting the stack or probing its readiness failed.                           |
| `start_interrupted`        | The supervisor died while the desktop was starting.                           |
| `session_ended`            | The bound interactive session ended.                                          |
| `session_replaced`         | The bound interactive session was replaced by another logon.                  |
| `state_corrupt`            | The retained desktop state could not be read or validated.                    |
| `state_persistence_failed` | A desktop state transition could not be persisted.                            |

**main.go:**

```go
package main

import (
	"context"
	"errors"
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

	status, err := sandbox.ComputerUse().Status(ctx)
	if err != nil {
		log.Fatal(err)
	}
	if status.Desktop == daytona.ComputerUseDesktopFailed {
		fmt.Println("Desktop failed:", status.Cause.Code, status.Cause.Message)
		if _, err := sandbox.ComputerUse().Restart(ctx, nil); err != nil {
			log.Fatal(err)
		}
	}

	_, err = sandbox.ComputerUse().Screen().Screenshot(ctx, nil)
	if errors.Is(err, daytona.ErrDesktopNotReady) {
		fmt.Println("Desktop not ready:", err)
	} else if err != nil {
		log.Fatal(err)
	}
}
```

## Connect your own VNC client

Connect your own VNC client to show the desktop of a sandbox in a separate viewer or application. A VNC client speaks the RFB protocol, and a client that supports WebSocket carries RFB over a WebSocket connection from a browser.

A connection to the desktop of a sandbox joins the single shared session of that desktop, beside the dashboard viewer and any other client. Every viewer sees the same screen, and input from any of them reaches the same applications.

Connect any WebSocket-capable VNC client, such as noVNC, once the desktop is [started](#start-the-desktop) and the sandbox is running. For a viewer without a client of your own, open the desktop in the dashboard. A refused connection fails with an HTTP status before the WebSocket handshake completes, never inside the RFB session.

| **Part**              | **Value**                                                   | **Description**                                                                                                         |
| --------------------- | ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| **WebSocket address** | `wss://{proxyHost}/vnc/{sandboxId}`                         | The `{proxyHost}` is the host of the [toolbox URL](../platform/sandboxes.md#toolbox) of the sandbox. |
| **Header credential** | `Authorization: Bearer <API_KEY>`                           | The header carries the API key.                                                                                         |
| **Query credential**  | `wss://{proxyHost}/vnc/{sandboxId}?daytona_token=<API_KEY>` | The daytona_token query parameter carries the API key for browser clients that cannot set headers.                      |

| **Status**     | **Cause**                                                                                                  |
| -------------- | ---------------------------------------------------------------------------------------------------------- |
| `401`          | The credential is missing or invalid, and an unknown sandbox ID usually returns it too because the proxy checks the credential against the sandbox first. |
| `403`          | The sandbox token does not grant desktop access.                                                           |
| `404`          | The sandbox is unknown.                                                                                    |
| `409`          | The sandbox is not running or failed to start.                                                             |
| `502` or `503` | The VNC server is unreachable.                                                                             |

## Automate the desktop

Automate the desktop to let an AI agent or a script operate GUI applications in a sandbox. Desktop automation sends mouse and keyboard input to a desktop from code and reads the screen back as images, with no person at a viewer.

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
	desktop := sandbox.ComputerUse()

	// Start VNC processes
	if _, err := desktop.Start(ctx, nil); err != nil {
		log.Fatal(err)
	}

	// Click to open browser
	_, err = desktop.Mouse().Click(ctx, daytona.ComputerUsePoint{X: 50, Y: 50}, &daytona.ComputerUseClickOptions{
		Button: daytona.ComputerUseMouseButtonLeft,
	})
	if err != nil {
		log.Fatal(err)
	}

	// Type a URL
	if err := desktop.Keyboard().Type(ctx, "https://www.daytona.com/docs/", nil); err != nil {
		log.Fatal(err)
	}
	if err := desktop.Keyboard().Key(ctx, "enter", nil); err != nil {
		log.Fatal(err)
	}

	// Take a screenshot
	screenshot, err := desktop.Screen().Screenshot(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println("Screenshot bytes:", len(screenshot.Data))
}
```

| **Parameter** | **Description** |
| --- | --- |
| `position` | Sets the position of the click in desktop pixels.<br />**Required** |
| `text` | Sets the text to type.<br />**Required** |
| `key` | Sets the name of the key to press.<br />**Required** |
| `Button` | Sets the mouse button.<br />**Default:** `daytona.ComputerUseMouseButtonLeft`<br />**Value:** `daytona.ComputerUseMouseButtonLeft`, `daytona.ComputerUseMouseButtonMiddle`, or `daytona.ComputerUseMouseButtonRight` |

## Sandbox activity

Sandbox activity is the traffic that marks a sandbox as in use and resets its idle timer. An idle timer stops unused resources: each sign of use restarts it, and it acts when it runs out. Platforms use idle timers so that forgotten resources stop consuming compute, while resources that are still in use keep running.

A VNC session counts toward the sandbox's idle timeout only while the viewer sends input. A viewer left open on an unchanging screen sends nothing, so the idle timer runs. Screen updates that the sandbox sends to the viewer never count, so a busy screen alone does not keep the sandbox active.

Interact with the desktop to keep the sandbox active before its [idle timer](./lifecycle.md#timeouts) runs out. To keep the sandbox active while no one uses the desktop, [reset the idle timer](./lifecycle.md#reset-the-idle-timer) from code instead of leaving a viewer open. Connecting a viewer counts as activity once, so a viewer that then sends nothing does not hold the sandbox open.

## Permissions

VNC access runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md). The **Desktop** tab in the dashboard is shown only to members whose project API key has the sandbox write permission, alongside the **Terminal**, **Files**, and **SSH** tabs of the sandbox.

A [sandbox access token](./operations.md#create-an-access-token) with the desktop operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                              |
| --------------------- | --------------------------------------- |
| **`write:sandboxes`** | Start, stop, and connect to the desktop |
