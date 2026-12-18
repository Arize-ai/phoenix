# GPU Ports (Go SDK)

Forward TCP and UDP ports to GPU sandboxes.

Ports are numbered endpoints on a network address that let a program accept connections, one port per service, such as 22 for SSH or 443 for HTTPS. Each port carries a transport protocol: TCP for ordered streams of data, or UDP for individual messages.

Daytona gives each GPU sandbox ports that carry connections from outside it to the services that listen inside it. Each port belongs to that one sandbox, and a service inside it sees those connections arrive at its own machine.

Use GPU ports to reach a service in a GPU sandbox from outside it, such as an inference server that clients call or a notebook that a person opens. Clients reach the service as they would reach a server of their own.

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

	_, err = client.CreateGPU(ctx, "{imageId}", &daytona.CreateGPUOptions{ // [!code highlight]
		Ports: []daytona.PortMapping{{Port: 8080}}, // [!code highlight] [!code word:Ports:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"`, with each port and protocol pair at most once<br />**Only with:** a GPU type other than gb10 |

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

	_, err = client.CreateGPU(ctx, "{imageId}", &daytona.CreateGPUOptions{ // [!code highlight]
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
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"`, with each port and protocol pair at most once<br />**Only with:** a GPU type other than gb10 |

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

	_, err = client.CreateGPU(ctx, "{imageId}", &daytona.CreateGPUOptions{ // [!code highlight]
		Ports: []daytona.PortMapping{{Port: 8080}, {Port: 5353, Protocol: "udp"}}, // [!code highlight] [!code word:Ports:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"`, with each port and protocol pair at most once<br />**Only with:** a GPU type other than gb10 |
