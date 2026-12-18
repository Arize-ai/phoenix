# macOS Ports (TypeScript SDK)

Forward TCP and UDP ports to macOS sandboxes.

Ports are numbered endpoints on a network address that let a program accept connections, one port per service, such as 22 for SSH or 443 for HTTPS. Each port carries a transport protocol: TCP for ordered streams of data, or UDP for individual messages.

Daytona gives each macOS sandbox forwarded ports of its own, which carry connections from outside the sandbox to the programs that listen on them. Each forwarded port belongs to that one sandbox.

Use macOS ports to reach a web server or a remote debugger that runs in a sandbox. To reach a port from your computer without exposing it, use [SSH port forwarding](../ssh-access.md) instead.

## TCP port

A TCP port is a port that carries TCP, the protocol of web servers and most other services.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.createMacos('base-macos', { ports: [{ port: 8080 }] }) // [!code highlight] [!code word:ports:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp`, with each port and protocol pair at most once |

> **Notes:**
>
> - **Effects:** The ports open each time the sandbox starts, and each connection reaches the same port number inside the sandbox.

## UDP port

A UDP port is a port that carries UDP, the protocol of DNS, games, and streaming media.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:udp:1]
const sandbox = await daytona.v2.createMacos('base-macos', { ports: [{ port: 5353, proto: 'udp' }] }) // [!code highlight] [!code word:ports:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp`, with each port and protocol pair at most once |

> **Notes:**
>
> - **Effects:** The ports open each time the sandbox starts, and each connection reaches the same port number inside the sandbox.

## Several ports

Several ports are forwarded at once, each with its own protocol.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.createMacos('base-macos', { // [!code highlight]
  ports: [{ port: 8080 }, { port: 5353, proto: 'udp' }], // [!code highlight] [!code word:ports:1]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp`, with each port and protocol pair at most once |

> **Notes:**
>
> - **Effects:** The ports open each time the sandbox starts, and each connection reaches the same port number inside the sandbox.
