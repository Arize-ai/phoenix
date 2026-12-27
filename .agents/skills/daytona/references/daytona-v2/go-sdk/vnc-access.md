# Desktop (Go SDK)

Interact with your sandbox's graphical desktop environment directly in the browser.

VNC access is viewing and controlling the graphical desktop of a sandbox over VNC (Virtual Network Computing). A person uses it to watch an agent on the desktop, or to take it over. It also lets a person run GUI applications in a sandbox that has no physical display.

Daytona gives each sandbox a graphical desktop of its own, which all connected viewers share. GUI applications in the sandbox draw their windows on that desktop, and each viewer sees them as they appear there.

Use VNC access to work with GUI applications in a sandbox, or to watch GUI tests and inspect the desktop after a failure. To let an AI agent operate the desktop from code instead, use [computer use](./computer-use.md). You then see what an agent or a test saw as it happened.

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

- **Computer-use agents.** A person follows what an agent does on the desktop as it happens, from the browser. The agent drives the mouse and keyboard through Computer Use, and VNC shows the same desktop.

- **Takeover from an agent.** A person operates the desktop directly when an agent cannot continue, for example at a login screen. The **Desktop** tab in the dashboard gives mouse and keyboard control over the same desktop.

- **GUI applications.** Desktop applications with no web or command-line interface run in the sandbox and are used from the browser. Each viewer sees the windows of those applications on the shared desktop and works them with mouse and keyboard.

- **Desktop test debugging.** A person watches GUI tests run and inspects the desktop after a failure.

- **Your own VNC client.** Any VNC client that supports WebSocket, such as noVNC, connects to the desktop through the Daytona proxy. An application embeds the desktop in its own interface.

## Start the desktop

Start the desktop to give a sandbox a graphical session for viewers and agents. The desktop is a set of processes around a display server that holds the windows.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Desktop** tab
4. Click **Start Desktop**

## Desktop operations

Desktop operations are the actions that inspect or change a desktop after it starts. A desktop is the graphical interface of an operating system, operated with a mouse and keyboard.

### Get desktop status

Get the desktop status to learn whether a desktop is running before a step that needs it. A status is a report of the state of a service at the moment of the request.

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

	status, err := sandbox.ComputerUse().Status(ctx) // [!code highlight] [!code word:ComputerUse().Status:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println("VNC status:", status.Status, status.Desktop)
}
```

> **Notes:**
>
> - **Prerequisites:** The sandbox must be running.
> - **Effects:** The response holds the desktop state, so wait for `ready` before you connect a viewer or send input.

### Stop the desktop

Stop the desktop to end its processes when the sandbox no longer needs a graphical session. Stopping a desktop ends the programs that draw and share the screen, and every application window on the display closes with them. A desktop that no one watches or drives still holds memory and processor time.

A stop of a desktop ends the desktop of a sandbox, not the sandbox itself, which keeps running without one. The stop applies to every viewer at once, because they all share the one desktop of the sandbox.

Stop the desktop [in code](./computer-use.md#stop-computer-use) when no one needs it, such as after an agent finishes a GUI task. To replace a desktop that failed, [restart](#restart-the-desktop) it instead. The sandbox then keeps its memory and processor time for the work that still runs in it.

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
| `failed`          | The desktop stopped working. `cause` carries a [failure code](./computer-use.md#get-status) and a message. | [Restart](#restart-the-desktop) the desktop.       |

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

	status, err := sandbox.ComputerUse().Status(ctx) // [!code highlight] [!code word:ComputerUse().Status:1]
	if err != nil {
		log.Fatal(err)
	}
	if status.Desktop == daytona.ComputerUseDesktopFailed { // [!code highlight] [!code word:ComputerUseDesktopFailed:1]
		fmt.Println("Desktop failed:", status.Cause.Code, status.Cause.Message)
		if _, err := sandbox.ComputerUse().Restart(ctx, nil); err != nil {
			log.Fatal(err)
		}
	}

	_, err = sandbox.ComputerUse().Screen().Screenshot(ctx, nil)
	if errors.Is(err, daytona.ErrDesktopNotReady) { // [!code highlight] [!code word:ErrDesktopNotReady:1]
		fmt.Println("Desktop not ready:", err)
	} else if err != nil {
		log.Fatal(err)
	}
}
```

> **Notes:**
>
> - **Effects:** A restart closes every application window, so inspect the desktop before you restart it.
> - **Recovery:** If the desktop is `failed`, restart it, because a start on a failed desktop is refused and a stop keeps the failed state.

## Connect your own VNC client

Connect your own VNC client to show the desktop of a sandbox in a separate viewer or application. A VNC client speaks the RFB protocol, and a client that supports WebSocket carries RFB over a WebSocket connection from a browser.

A connection to the desktop of a sandbox joins the single shared session of that desktop, beside the dashboard viewer and any other client. Every viewer sees the same screen, and input from any of them reaches the same applications.

Connect any VNC client that supports WebSocket, such as noVNC, to embed the desktop in your own application. For a viewer without a client of your own, open the desktop in the dashboard. Your application then shows the live desktop of the sandbox beside its own interface.

| **Part**              | **Value**                                                   | **Description**                                                                                                         |
| --------------------- | ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| **WebSocket address** | `wss://{proxyHost}/vnc/{sandboxId}`                         | The `{proxyHost}` is the host of the [toolbox URL](../platform/sandboxes.md#toolbox) of the sandbox. |
| **Header credential** | `Authorization: Bearer <TOKEN>`                           | The header carries a sandbox access token or API key.                                                                    |
| **Query credential**  | `wss://{proxyHost}/vnc/{sandboxId}?daytona_token=<TOKEN>` | The daytona_token query parameter carries the token for browser clients that cannot set headers.                          |
| **Signed credential** | `wss://{proxyHost}/vnc/{sandboxId}?signature=<SIGNATURE>&expires=<EXPIRES>` | The signature and expires query parameters carry a [signed access URL](./operations.md#sign-an-access-url) in place of a token. |

> **Viewer credentials:**
>
> Give viewers a [sandbox access token](./operations.md#create-an-access-token) with only the desktop operation and no preview ports, rather than a project API key. Project [secrets](./secrets.md) do not authenticate inbound VNC connections or rewrite WebSocket frames.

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
	_, err = desktop.Mouse().Click(ctx, daytona.ComputerUsePoint{X: 50, Y: 50}, &daytona.ComputerUseClickOptions{ // [!code highlight] [!code word:Mouse().Click:1]
		Button: daytona.ComputerUseMouseButtonLeft, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// Type a URL
	if err := desktop.Keyboard().Type(ctx, "https://www.daytona.com/docs/", nil); err != nil { // [!code highlight] [!code word:Keyboard().Type:1]
		log.Fatal(err)
	}
	if err := desktop.Keyboard().Key(ctx, "enter", nil); err != nil { // [!code highlight] [!code word:Keyboard().Key:1]
		log.Fatal(err)
	}

	// Take a screenshot
	screenshot, err := desktop.Screen().Screenshot(ctx, nil) // [!code highlight] [!code word:Screen().Screenshot:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println("Screenshot bytes:", len(screenshot.Data))
}
```

| **Parameter** | **Description** |
| --- | --- |
| `position` | Sets the position of the click in desktop pixels.<br />**Required** |
| `text` | Sets the text to type.<br />**Required**<br />**Maximum:** 4096 Unicode code points |
| `key` | Sets the name of the key to press.<br />**Required**<br />**Format:** a [supported key](./computer-use.md#supported-keys) name |
| `Button` | Sets the mouse button.<br />**Default:** `daytona.ComputerUseMouseButtonLeft`<br />**Value:** `daytona.ComputerUseMouseButtonLeft`, `daytona.ComputerUseMouseButtonRight`, or `daytona.ComputerUseMouseButtonMiddle` |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be running.
> - **Effects:** The start returns once the desktop is `ready`, so input and screenshot calls can follow it right away.

## Sandbox activity

Sandbox activity is the traffic that marks a sandbox as in use and resets its idle timer. An idle timer stops unused resources: each sign of use restarts it, and it acts when it runs out. Platforms use idle timers so that forgotten resources stop consuming compute, while resources that are still in use keep running.

Sandbox activity on a desktop is the input that a viewer sends to it, such as mouse movement and key presses. What a viewer only watches, such as a changing screen, is not activity, so it does not keep the sandbox in use.

Interact with the desktop to keep the sandbox active while a person works on it. To keep it active while no one uses the desktop, [reset the idle timer](./lifecycle.md#reset-the-idle-timer) from code instead of leaving a viewer open. The [idle timer](./lifecycle.md#idle-timeout) then follows the work on the sandbox, not an open window.

## Permissions

VNC access runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md). The **Desktop** tab in the dashboard is shown only to members whose project API key has the sandbox write permission, alongside the **Terminal**, **Files**, and **SSH** tabs of the sandbox.

A [sandbox access token](./operations.md#create-an-access-token) with the desktop operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                              |
| --------------------- | --------------------------------------- |
| **`write:sandboxes`** | Start, stop, and connect to the desktop |
