# Linux Ports (Python SDK)

Forward TCP and UDP ports to Linux sandboxes.

Ports are numbered endpoints on a network address that let a program accept connections, one port per service, such as 22 for SSH or 443 for HTTPS. Each port carries a transport protocol: TCP for ordered streams of data, or UDP for individual messages.

Daytona forwards inbound connections on the ports of a Linux sandbox to the programs that listen on them inside it. Each forwarded port belongs to that one sandbox, and a program inside it sees those connections arrive at its own machine.

Use Linux ports to accept TCP or UDP traffic from outside, such as for a game server or a DNS service. For an HTTP service, reach its port through a [preview URL](../preview.md) instead. Clients then reach the service as they would any other server.

## TCP port

A TCP port is a port that carries TCP, the protocol of web servers and most other services.

```python
from daytona import Daytona
from daytona.v2 import PortMapping

daytona = Daytona()
sandbox = daytona.v2.create(ports=[PortMapping(port=8080)])  # [!code highlight] [!code word:ports:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp`, with each port and protocol pair at most once |

> **Notes:**
>
> - **Compatibility:** The ports cannot change after the sandbox is created.

## UDP port

A UDP port is a port that carries UDP, the protocol of DNS, games, and streaming media.

```python
from daytona import Daytona
from daytona.v2 import PortMapping

daytona = Daytona()
# [!code word:udp:1]
sandbox = daytona.v2.create(ports=[PortMapping(port=5353, proto="udp")])  # [!code highlight] [!code word:ports:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp`, with each port and protocol pair at most once |

> **Notes:**
>
> - **Compatibility:** The ports cannot change after the sandbox is created.

## Several ports

Several ports are forwarded at once, each with its own protocol.

```python
from daytona import Daytona
from daytona.v2 import PortMapping

daytona = Daytona()
sandbox = daytona.v2.create(  # [!code highlight]
    ports=[PortMapping(port=8080), PortMapping(port=5353, proto="udp")],  # [!code highlight] [!code word:ports:1]
)  # [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp`, with each port and protocol pair at most once |

> **Notes:**
>
> - **Compatibility:** The ports cannot change after the sandbox is created.
