# GPU Ports (Python SDK)

Forward TCP and UDP ports to GPU sandboxes.

Ports are numbered endpoints on a network address that let a program accept connections, one port per service, such as 22 for SSH or 443 for HTTPS. Each port carries a transport protocol: TCP for ordered streams of data, or UDP for individual messages.

Daytona gives each GPU sandbox ports that carry connections from outside it to the services that listen inside it. Each port belongs to that one sandbox, and a service inside it sees those connections arrive at its own machine.

Use GPU ports to reach a service in a GPU sandbox from outside it, such as an inference server that clients call or a notebook that a person opens. Clients reach the service as they would reach a server of their own.

## TCP port

A TCP port is a port that carries TCP, the protocol of web servers and most other services.

```python
from daytona import Daytona
from daytona.v2 import PortMapping

daytona = Daytona()
sandbox = daytona.v2.create_gpu("{imageId}", ports=[PortMapping(port=8080)])  # [!code highlight] [!code word:ports:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp`, with each port and protocol pair at most once<br />**Only with:** a GPU type other than gb10 |

## UDP port

A UDP port is a port that carries UDP, the protocol of DNS, games, and streaming media.

```python
from daytona import Daytona
from daytona.v2 import PortMapping

daytona = Daytona()
# [!code word:udp:1]
sandbox = daytona.v2.create_gpu("{imageId}", ports=[PortMapping(port=5353, proto="udp")])  # [!code highlight] [!code word:ports:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp`, with each port and protocol pair at most once<br />**Only with:** a GPU type other than gb10 |

## Several ports

Several ports are forwarded at once, each with its own protocol.

```python
from daytona import Daytona
from daytona.v2 import PortMapping

daytona = Daytona()
sandbox = daytona.v2.create_gpu("{imageId}", ports=[PortMapping(port=8080), PortMapping(port=5353, proto="udp")])  # [!code highlight] [!code word:ports:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp`, with each port and protocol pair at most once<br />**Only with:** a GPU type other than gb10 |
