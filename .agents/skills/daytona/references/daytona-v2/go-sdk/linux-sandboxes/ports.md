# Linux Ports (Go SDK)

Forward TCP and UDP ports to Linux sandboxes.

Ports are numbered endpoints on a network address that let a program accept connections, one port per service, such as 22 for SSH or 443 for HTTPS. Each port carries a transport protocol: TCP for ordered streams of data, or UDP for individual messages.

Daytona forwards inbound connections on the ports of a Linux sandbox to the programs that listen on them inside it. Each forwarded port belongs to that one sandbox, and a program inside it sees those connections arrive at its own machine.

Use Linux ports to accept TCP or UDP traffic from outside, such as for a game server or a DNS service. For an HTTP service, reach its port through a [preview URL](../preview.md) instead. Clients then reach the service as they would any other server.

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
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
> - **Compatibility:** The ports cannot change after the sandbox is created.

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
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
> - **Compatibility:** The ports cannot change after the sandbox is created.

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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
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
> - **Compatibility:** The ports cannot change after the sandbox is created.
