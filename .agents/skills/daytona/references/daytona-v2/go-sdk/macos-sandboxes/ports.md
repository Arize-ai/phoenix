# macOS Ports (Go SDK)

Forward TCP and UDP ports to macOS sandboxes.

Ports are numbered endpoints on a network address that let a program accept connections, one port per service, such as 22 for SSH or 443 for HTTPS. Each port carries a transport protocol: TCP for ordered streams of data, or UDP for individual messages.

Daytona gives each macOS sandbox forwarded ports of its own, which carry connections from outside the sandbox to the programs that listen on them. Each forwarded port belongs to that one sandbox.

Use macOS ports to reach a web server or a remote debugger that runs in a sandbox. To reach a port from your computer without exposing it, use [SSH port forwarding](../ssh-access.md) instead.

## Contents

- [TCP port](#tcp-port)
- [UDP port](#udp-port)
- [Several ports](#several-ports)

## TCP port

A TCP port is a port that carries TCP, the protocol of web servers and most other services.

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

	_, err = client.CreateMacOS(ctx, "base-macos", &daytona.CreateMacOSOptions{ // [!code highlight]
		Ports: []daytona.PortMapping{{Port: 8080}}, // [!code highlight] [!code word:Ports:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"`, with each port and protocol pair at most once |

> **Notes:**
>
> - **Effects:** The ports open each time the sandbox starts, and each connection reaches the same port number inside the sandbox.

## UDP port

A UDP port is a port that carries UDP, the protocol of DNS, games, and streaming media.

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

	_, err = client.CreateMacOS(ctx, "base-macos", &daytona.CreateMacOSOptions{ // [!code highlight]
		// [!code word:udp:1]
		Ports: []daytona.PortMapping{{Port: 5353, Protocol: "udp"}}, // [!code highlight] [!code word:Ports:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"`, with each port and protocol pair at most once |

> **Notes:**
>
> - **Effects:** The ports open each time the sandbox starts, and each connection reaches the same port number inside the sandbox.

## Several ports

Several ports are forwarded at once, each with its own protocol.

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

	_, err = client.CreateMacOS(ctx, "base-macos", &daytona.CreateMacOSOptions{ // [!code highlight]
		Ports: []daytona.PortMapping{{Port: 8080}, {Port: 5353, Protocol: "udp"}}, // [!code highlight] [!code word:Ports:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"`, with each port and protocol pair at most once |

> **Notes:**
>
> - **Effects:** The ports open each time the sandbox starts, and each connection reaches the same port number inside the sandbox.
