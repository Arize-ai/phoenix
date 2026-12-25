# Network Limits (Go SDK)

Control which network destinations a sandbox can reach.

Network limits are rules that decide which network destinations a sandbox can reach. Each rule allows or blocks traffic by the address or the domain name of its destination. They are enforced outside the sandbox, so untrusted code inside it cannot lift them.

Daytona applies network limits to the outbound traffic of each sandbox, so code inside it reaches only the destinations that its policy allows. The policy belongs to one sandbox, so other sandboxes of the project keep their own limits.

Use network limits to keep untrusted code or an agent from reaching hosts it was not given. A [secret host allowlist](./secrets.md#host-allowlist) controls credential substitution, not network access. Use both when code needs a credential and restricted destinations.

## Contents

- [Use cases](#use-cases)
- [Default network access](#default-network-access)
- [Create sandboxes with network restrictions](#create-sandboxes-with-network-restrictions)
- [Outbound proxy](#outbound-proxy)
- [Network allow list format](#network-allow-list-format)
- [Domain allow list format](#domain-allow-list-format)
- [HTTPS interception](#https-interception)
- [Operations](#operations)
- [Permissions](#permissions)

## Use cases

Network limits are used when code in a sandbox must not reach arbitrary hosts.

- **Untrusted or generated code.** Code from users or agents runs with no outbound access, so it cannot send data out of the sandbox.

- **Agents that call known services.** A domain allow list lets an agent reach the model provider and the APIs it needs, and blocks every other host.

- **Dependency installs.** The domains of package registries, such as PyPI or npm, are allowed, and the rest of the internet is blocked. Installs then reach only the registries that they name.

- **Sensitive data.** A sandbox that processes private files or datasets reaches only the hosts on its allow list. The sandbox gets its policy when it is created, before it processes any data.

- **Restrict after setup.** A sandbox installs its dependencies with open egress, and its policy is updated to block all egress before untrusted code runs. The sandbox stays in place through the update.

- **Corporate egress gateways.** A sandbox sends its web traffic through a forward proxy that the organization runs, so its requests leave from the proxy. The proxy credentials stay in a project secret and never enter the sandbox.

## Default network access

Default network access is the traffic that a sandbox can send and receive before a policy or an exposed port changes it. It is part of the [network isolation](./isolation.md#network-isolation) of the sandbox. A sandbox reaches a private network through a [VPN connection](./vpn-connections.md).

| **Direction**           | **Default**                    | **Controls**                                                                                                                                              |
| ----------------------- | ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Sandbox to internet** | Open egress                    | [Network policy](#create-sandboxes-with-network-restrictions)                                                                                             |
| **Internet to sandbox** | Closed until a port is exposed | [Preview URLs](./preview.md) (token-authenticated unless an endpoint is made public) and [SSH](./ssh-access.md)                                         |
| **Sandbox to sandbox**  | No shared network              | None. Sandboxes reach each other only through exposed endpoints.                                                                                          |

## Create sandboxes with network restrictions

Create sandboxes with network restrictions to control which destinations they can send traffic to. An egress policy blocks all outbound traffic except to an allow list, which keeps the code in the sandbox from sending any data to hosts it was not given.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Network** section
4. Select **Block all other egress**
5. Enter the **Allowed domains**
6. Enter the **Allowed CIDRs**
7. Click **Create Sandbox**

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

	// Allow access to specific domains; everything else is denied
	blockAll := true
	domains := []string{"example.com", "*.daytona.io"}
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		NetworkPolicy: &daytona.NetworkPolicySpec{BlockAll: &blockAll, AllowDomains: &domains}, // [!code highlight] [!code word:NetworkPolicySpec:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `NetworkPolicy` | Sets the outbound network policy. |
| `NetworkPolicy.BlockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` with AllowDomains, otherwise `false`<br />**Format:** a pointer to a bool<br />**Value:** `true`, or `false` without AllowDomains |
| `NetworkPolicy.AllowCIDRs` | Allows egress to IPv4 addresses and CIDR blocks, on any port.<br />**Default:** `nil`<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** the [network allow list format](#network-allow-list-format)<br />**Only with:** BlockAll `true` or AllowDomains |
| `NetworkPolicy.AllowDomains` | Allows egress to hostnames and wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** a pointer to a list in the [domain allow list format](#domain-allow-list-format)<br />**Only with:** BlockAll `true` or not set |
| `NetworkPolicy.OutboundProxy` | Sends web egress through an HTTP or HTTPS forward proxy, with the sandbox ID in the X-Daytona-Sandbox-Id header of each request.<br />**Format:** a pointer to an OutboundProxySpec |
| `NetworkPolicy.OutboundProxy.URL` | Sets the address of the forward proxy.<br />**Required**<br />**Format:** an http or https URL with a hostname or a public IP address and an optional port, which defaults to 80 for http and 443 for https, and no credentials, path, query, or fragment |
| `NetworkPolicy.OutboundProxy.CredentialsSecret` | Names the project secret that holds the proxy credentials.<br />**Format:** the name of a [secret](./secrets.md) whose value is username:password<br />**Only with:** an `https` URL |

> **Notes:**
>
> - **Prerequisites:** The secret that CredentialsSecret names must list the proxy host in its allowed domains, or `["*"]` for a proxy at an IP address.
> - **Effects:** Traffic from a sandbox to addresses on the network allow list skips the proxy.

### Block all egress

Block all egress to cut a sandbox off from every network destination, for code that needs no network. A block on all egress drops every outbound connection, so no data leaves the sandbox.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Network** section
4. Select **Block all other egress**
5. Click **Create Sandbox**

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

	// Deny all outbound traffic
	blockAll := true
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		NetworkPolicy: &daytona.NetworkPolicySpec{BlockAll: &blockAll}, // [!code highlight] [!code word:BlockAll:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `NetworkPolicy.BlockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` with AllowDomains, otherwise `false`<br />**Format:** a pointer to a bool<br />**Value:** `true`, or `false` without AllowDomains |

> **Notes:**
>
> - **Effects:** The sandbox also resolves no DNS names, so code fails at the name lookup instead of the connection.

### Allow IPv4 ranges

Allow IPv4 ranges to limit a sandbox to specific destinations by address, for hosts that have no stable name.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Network** section
4. Select **Block all other egress**
5. Enter the **Allowed CIDRs**
6. Click **Create Sandbox**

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

	// Allow one address and one subnet; everything else is denied
	blockAll := true
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		NetworkPolicy: &daytona.NetworkPolicySpec{ // [!code highlight]
			BlockAll:   &blockAll, // [!code highlight]
			AllowCIDRs: []string{"1.1.1.1/32", "208.80.152.0/22"}, // [!code highlight] [!code word:AllowCIDRs:1]
		}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `NetworkPolicy.AllowCIDRs` | Allows egress to IPv4 addresses and CIDR blocks, on any port.<br />**Default:** `nil`<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** the [network allow list format](#network-allow-list-format)<br />**Only with:** BlockAll `true` or AllowDomains |
| `NetworkPolicy.BlockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` with AllowDomains, otherwise `false`<br />**Format:** a pointer to a bool<br />**Value:** `true`, or `false` without AllowDomains |

### Allow domains

Allow domains to limit a sandbox to specific hosts by name, for services whose addresses change.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Network** section
4. Enter the **Allowed domains**
5. Click **Create Sandbox**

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

	// Allow a host and all of its subdomains; everything else is denied
	domains := []string{"pythonhosted.org", "*.pythonhosted.org", "pypi.org"}
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		NetworkPolicy: &daytona.NetworkPolicySpec{AllowDomains: &domains}, // [!code highlight] [!code word:AllowDomains:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `NetworkPolicy.AllowDomains` | Allows egress to hostnames and wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** a pointer to a list in the [domain allow list format](#domain-allow-list-format)<br />**Only with:** BlockAll `true` or not set |

### Pass through domains

Pass through domains to let clients that pin certificates or require HTTP/2 reach allowed hosts without [HTTPS interception](#https-interception).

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

	// Relay HTTPS to api.example.com without interception
	domains := []string{"pypi.org", "api.example.com"}
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		NetworkPolicy: &daytona.NetworkPolicySpec{ // [!code highlight]
			AllowDomains:       &domains, // [!code highlight]
			PassthroughDomains: []string{"api.example.com"}, // [!code highlight] [!code word:PassthroughDomains:1]
		}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `NetworkPolicy.AllowDomains` | Allows egress to hostnames and wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** a pointer to a list in the [domain allow list format](#domain-allow-list-format)<br />**Only with:** BlockAll `true` or not set |
| `NetworkPolicy.PassthroughDomains` | Relays HTTPS connections on port 443 to allowed domains without HTTPS interception.<br />**Default:** `nil`, which intercepts every allowed domain<br />**Format:** entries of AllowDomains, written as there<br />**Only with:** AllowDomains |

> **Notes:**
>
> - **Compatibility:** Passthrough domains work on every sandbox type except Windows.
> - **Limits:** A passthrough domain cannot overlap the allowed domains of a secret attached to the sandbox, and a secret that overlaps a passthrough domain cannot be attached later.
> - **Effects:** The proxy relays each connection by its server name without decrypting it, so it neither checks its HTTP requests nor substitutes secrets in it. Code in the sandbox can then reach other hosts that share the TLS endpoint of a passthrough domain.

## Outbound proxy

An outbound proxy is a forward proxy, such as a corporate gateway, that the web traffic of a sandbox passes through. It makes each request on behalf of the sandbox, so the destination sees the address of the proxy instead of the address of the sandbox.

### Proxy without credentials

Use an outbound proxy without credentials when the proxy accepts every request from the sandbox.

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
		NetworkPolicy: &daytona.NetworkPolicySpec{ // [!code highlight]
			OutboundProxy: &daytona.OutboundProxySpec{URL: "https://proxy.example.com:8443"}, // [!code highlight] [!code word:OutboundProxySpec:1]
		}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `NetworkPolicy.OutboundProxy` | Sends web egress through an HTTP or HTTPS forward proxy, with the sandbox ID in the X-Daytona-Sandbox-Id header of each request.<br />**Format:** a pointer to an OutboundProxySpec |
| `NetworkPolicy.OutboundProxy.URL` | Sets the address of the forward proxy.<br />**Required**<br />**Format:** an http or https URL with a hostname or a public IP address and an optional port, which defaults to 80 for http and 443 for https, and no credentials, path, query, or fragment |

> **Notes:**
>
> - **Effects:** Traffic from a sandbox to addresses on the network allow list skips the proxy.

### Proxy with credentials

Use an outbound proxy with credentials when the proxy asks for a username and password.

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

	// Send web egress through a forward proxy that takes a username and password
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		NetworkPolicy: &daytona.NetworkPolicySpec{ // [!code highlight]
			OutboundProxy: &daytona.OutboundProxySpec{ // [!code highlight] [!code word:OutboundProxySpec:1]
				URL:               "https://proxy.example.com:8443", // [!code highlight]
				CredentialsSecret: "PROXY_CREDENTIALS", // [!code highlight] [!code word:CredentialsSecret:1]
			}, // [!code highlight]
		}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `NetworkPolicy.OutboundProxy` | Sends web egress through an HTTP or HTTPS forward proxy, with the sandbox ID in the X-Daytona-Sandbox-Id header of each request.<br />**Format:** a pointer to an OutboundProxySpec |
| `NetworkPolicy.OutboundProxy.URL` | Sets the address of the forward proxy.<br />**Required**<br />**Format:** an http or https URL with a hostname or a public IP address and an optional port, which defaults to 80 for http and 443 for https, and no credentials, path, query, or fragment |
| `NetworkPolicy.OutboundProxy.CredentialsSecret` | Names the project secret that holds the proxy credentials.<br />**Format:** the name of a [secret](./secrets.md) whose value is username:password<br />**Only with:** an `https` URL |

> **Notes:**
>
> - **Prerequisites:** The secret that CredentialsSecret names must list the proxy host in its allowed domains, or `["*"]` for a proxy at an IP address.
> - **Limits:** After you [update the secret](./secrets.md#update-a-secret), a running sandbox keeps the previous credentials until its next start or resume. To apply the new credentials sooner, send the current policy again with [update network policy](#update-network-policy), which can interrupt open connections.
> - **Effects:** The proxy credentials never enter the sandbox. Traffic from a sandbox to addresses on the network allow list skips the proxy.

## Network allow list format

A network allow list is a list of the destinations allowed by IPv4 address, each a single address or a CIDR block that covers a range. Traffic to an address outside the list is not allowed.

The network allow list of a sandbox is the part of its policy that opens destinations by address. It belongs to that sandbox alone, beside the domain allow list of the same policy.

Use the network allow list for hosts reached by address, and the [domain allow list](#domain-allow-list-format) for those reached by name. A sandbox then reaches the fixed addresses that it needs and nothing else.

| **Rule**                  | **Description**                                                                                                                                               |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **IPv4 only**             | IPv6 addresses and IPv6 CIDR blocks are not supported.                                                                                                        |
| **CIDR format**           | Use standard CIDR notation (`A.B.C.D/N`) with a prefix length up to `32`, or a bare address such as `208.80.154.232`.                                         |
| **Network address**       | A CIDR block starts at the network address of its range, so a block with host bits set, such as `208.80.154.0/22`, returns `400`.                             |
| **No private ranges**     | Loopback (`127.0.0.0/8`), private (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`), carrier-grade NAT (`100.64.0.0/10`), multicast (`224.0.0.0/4`), benchmarking (`198.18.0.0/15`), `0.0.0.0/8`, `192.0.0.0/24`, `240.0.0.0/4` (which includes the broadcast address), and `168.63.129.16` return `400`, as does any range that overlaps them, such as `0.0.0.0/0`. |
| **No nested entries**     | An entry inside another entry, such as `208.80.154.232/32` with `208.80.152.0/22`, is accepted but stops a new sandbox from starting or fails an update, with an error that does not name the entry. |
| **Web ports**             | Each entry opens its address or range on every port, except that under a domain allow list, traffic on ports 80 and 443 is checked by hostname, not by the network allow list. |
| **DNS**                   | Without a domain allow list, DNS resolves a name only to its IPv4 addresses inside the allowed ranges and refuses IPv6 and all other query types.            |
| **Max 128 entries**       | The two allow lists hold at most 128 entries combined, and duplicate entries count toward the limit as sent but are stored once.                             |
| **Whitespace is ignored** | Entries are trimmed, and an empty entry returns `400`.                                                                                                        |

| **Example**           | **Value**                                    |
| --------------------- | -------------------------------------------- |
| **Single IP**         | `208.80.154.232/32` (Wikipedia)              |
| **Subnet**            | `208.80.152.0/22` (Wikimedia)                |
| **Multiple networks** | `["1.1.1.1/32", "208.80.152.0/22"]`          |

## Domain allow list format

A domain allow list is a list of the destinations allowed by hostname instead of by address. A service that moves between addresses stays reachable, because the rule follows its name.

The domain allow list of a sandbox is the part of its policy that governs names, in lookups as well as connections. Inside the sandbox, only the names on the list resolve, so code cannot look up an unlisted host.

Use the domain allow list to let a sandbox reach only the services it names. For hosts reached by address, use the [network allow list](#network-allow-list-format) instead. Code in the sandbox then reaches each listed service by the name it already uses.

| **Rule**                  | **Description**                                                                                                                                            |
| ------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Hostnames only**        | Use hostnames such as `example.com` or `api.openai.com`, without protocols, paths, ports, or query strings.                                               |
| **Labels**                | Each entry needs at least two labels of letters, digits, and hyphens, each at most 63 characters long and not starting or ending with a hyphen.            |
| **Rejected names**        | A single label such as `localhost`, an IP address, or a label with an underscore returns `400`.                                                           |
| **Trailing dot**          | One trailing dot is removed.                                                                                                                               |
| **Wildcards supported**   | Prefix a domain with `*.` to allow its subdomains but not the bare domain, so list `daytona.io` next to `*.daytona.io` to allow both.                     |
| **Wildcard labels**       | A wildcard needs at least two labels after `*.`, so `*.com` returns `400`.                                                                                 |
| **ASCII only**            | Write internationalized names in punycode, such as `xn--bcher-kva.de` for `bücher.de`, because a name with other characters returns `400`.                |
| **Case-insensitive**      | Entries are lowercased before matching.                                                                                                                    |
| **Whitespace is ignored** | Entries are trimmed, and an empty entry returns `400`.                                                                                                     |
| **Empty list**            | An empty domain allow list also turns blocking on.                                                                                                         |
| **HTTPS interception**    | A domain allow list turns on [HTTPS interception](#https-interception) for the web traffic of the sandbox.                                                |
| **Requests by address**   | An HTTP request to an IP address returns status 403, even when the address is on the network allow list, and an HTTPS request to an IP address fails the TLS handshake. |
| **Max 128 entries**       | The two allow lists hold at most 128 entries combined, and duplicate entries count toward the limit as sent but are stored once.                          |

| **Example**          | **Value**                                           |
| -------------------- | --------------------------------------------------- |
| **Single domain**    | `example.com`                                       |
| **Wildcard domain**  | `*.daytona.io`                                      |
| **Multiple domains** | `["example.com", "*.daytona.io", "api.openai.com"]` |

## HTTPS interception

HTTPS interception is the decryption of HTTPS traffic by a proxy between a client and its destination. The proxy ends the encrypted connection of the client, reads each request, and opens a second encrypted connection to the destination.

The HTTPS interception of a sandbox is the work of an interception proxy that runs outside the sandbox. The proxy checks the hostname of each request against the domain allow list, and replaces the placeholders of [secrets](./secrets.md) with their values.

Plan for HTTPS interception when code in a sandbox uses a client that pins certificates or requires HTTP/2. To restrict destinations without it, use a [network allow list](#network-allow-list-format) in a sandbox that has no secrets, or [pass the domain through](#pass-through-domains). Each client then keeps its own encrypted connection to the destination.

| **Configuration**       | **Intercepted** | **Description**                                                                                                                  |
| ----------------------- | --------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| **Domain allow list**   | ✓               | The proxy decrypts HTTPS traffic to check the hostname of each request.                                                          |
| **Secrets**             | ✓               | The proxy decrypts HTTPS traffic to every host, not only to the allowed hosts of the secrets.                                    |
| **Outbound proxy only** | ✗               | HTTPS traffic reaches the [outbound proxy](#outbound-proxy) without decryption, so TLS stays end to end.                         |
| **Passthrough domains** | ✗               | HTTPS traffic on port 443 to a [passthrough domain](#pass-through-domains) is relayed by its server name without decryption.     |
| **Network allow list only** | ✗           | HTTPS traffic goes directly to the allowed addresses.                                                                            |

| **Rule**               | **Description**                                                                                                                                                                                |
| ---------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Ports**              | The interception proxy handles traffic on ports 80 and 443 only.                                                                                                                               |
| **HTTP/2**             | The interception proxy speaks HTTP/1.1, so a client that also offers HTTP/1.1 uses it, and a client that offers only HTTP/2 fails.                                                             |
| **Certificate issuer** | HTTPS responses carry a certificate from the certificate authority of the interception proxy instead of the destination's, so a client that pins certificates or trusts only its own store fails. |
| **Certificate trust**  | The certificate authority is installed in the sandbox, and clients that read the files and variables under [certificate trust](./secrets.md#certificate-trust) trust it without configuration. |
| **UDP on port 443**    | The sandbox blocks UDP traffic on port 443, which HTTP/3 uses, under interception and also with an outbound proxy only.                                                                       |

## Operations

Operations on a network policy are reads and changes made after a sandbox exists. They let its network access change while the sandbox itself stays in place.

### Get network policy

Get the network policy of a sandbox to see its restrictions and status. A policy read reports the rules a sandbox is meant to have and whether those rules are in force.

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

	blockAll := true
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{
		NetworkPolicy: &daytona.NetworkPolicySpec{BlockAll: &blockAll},
	})
	if err != nil {
		log.Fatal(err)
	}

	policy, err := sandbox.GetNetworkPolicy(ctx) // [!code highlight] [!code word:GetNetworkPolicy:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(policy.Status, policy.Desired, policy.Applied, policy.ETag)
}
```

> **Notes:**
>
> - **Effects:** The response holds the requested rules in Desired and the enforced rules in Applied, so wait for Status to read `applied` before you rely on a change.

### Update network policy

Update a network policy to replace the restrictions of an existing sandbox, for example to block all egress once its dependencies are installed with open egress. A policy update swaps one set of network rules for another without recreating the sandbox.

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

	current, err := sandbox.GetNetworkPolicy(ctx) // [!code highlight] [!code word:GetNetworkPolicy:1]
	if err != nil {
		log.Fatal(err)
	}
	blockAll := true
	domains := []string{"pypi.org", "files.pythonhosted.org"}
	updated, err := sandbox.UpdateNetworkPolicy(ctx, // [!code highlight] [!code word:UpdateNetworkPolicy:1]
		daytona.NetworkPolicySpec{BlockAll: &blockAll, AllowDomains: &domains}, // [!code highlight]
		&daytona.IfMatchOptions{IfMatch: current.ETag}, // [!code highlight] [!code word:IfMatchOptions:1]
	) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(updated.Status) // pending until the sandbox applies it
}
```

| **Parameter** | **Description** |
| --- | --- |
| `spec` | Sets the full new outbound network policy.<br />**Required**<br />**Format:** BlockAll, AllowCIDRs, AllowDomains, OutboundProxy, and PassthroughDomains, as at [create](#create-sandboxes-with-network-restrictions) |
| `spec.OutboundProxy` | Sends web egress through an HTTP or HTTPS forward proxy, with the sandbox ID in the X-Daytona-Sandbox-Id header of each request.<br />**Default:** no proxy, which removes the proxy of the current policy<br />**Format:** a pointer to an OutboundProxySpec with URL and CredentialsSecret, as in [outbound proxy](#outbound-proxy) |
| `IfMatch` | Sets the revision token of the policy that the update replaces.<br />**Required**<br />**Format:** the ETag field of the last get or update |

> **Notes:**
>
> - **Compatibility:** The update works while the sandbox is running, paused, or stopped. Removing the proxy of a running or paused sandbox can fail until the sandbox is stopped.
> - **Effects:** The sandbox keeps its applied policy until the update applies, so get the policy and wait for Status to read `applied` before you rely on the change.
> - **Recovery:** If the revision token is stale, get the policy again and send the update with its new token. If Status reads `failed`, send a corrected policy.

### Reset network policy

Reset a network policy to remove the restrictions of a sandbox and return it to open egress. A reset clears the rules of a policy and restores the default network access.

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

	current, err := sandbox.GetNetworkPolicy(ctx) // [!code highlight] [!code word:GetNetworkPolicy:1]
	if err != nil {
		log.Fatal(err)
	}
	// [!code word:IfMatchOptions:1]
	if _, err := sandbox.ResetNetworkPolicy(ctx, &daytona.IfMatchOptions{IfMatch: current.ETag}); err != nil { // [!code highlight] [!code word:ResetNetworkPolicy:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `IfMatch` | Sets the revision token of the policy that the reset replaces.<br />**Required**<br />**Format:** the ETag field of the last get or update |

> **Notes:**
>
> - **Compatibility:** The reset works while the sandbox is running, paused, or stopped. Removing the proxy of a running or paused sandbox can fail until the sandbox is stopped.
> - **Effects:** The sandbox keeps its applied policy until the reset applies, so get the policy and wait for Status to read `applied` before you rely on open egress.
> - **Recovery:** If the revision token is stale, get the policy again and send the reset with its new token.

### Test network access

Test network access to confirm that a policy allows the expected destinations and blocks all others, from inside the sandbox it restricts. A network test sends a request to a destination and reports whether it connects, so it checks the policy in force.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Terminal** tab
4. Run the commands

**CLI:**

```bash
# Test HTTP connectivity to an allowed address; needs 208.80.152.0/22 on the network allow list and no domain allow list
curl -I --connect-timeout 10 http://208.80.154.232
# An HTTP status such as 301 when allowed, 403 when the policy has a domain allow list, a connection timeout when blocked

# Test HTTP connectivity to an allowed domain; needs example.com on the domain allow list
curl -I --connect-timeout 10 https://example.com
# 200 when allowed, "Could not resolve host" when blocked

# In a sandbox image without curl, run the same tests with Python
# Test HTTP connectivity to an allowed address; needs 208.80.152.0/22 on the network allow list and no domain allow list
python3 -c "import http.client as h; c = h.HTTPConnection('208.80.154.232', timeout=10); c.request('HEAD', '/'); print(c.getresponse().status)"
# An HTTP status such as 301 when allowed, 403 when the policy has a domain allow list, TimeoutError when blocked

# Test HTTP connectivity to an allowed domain; needs example.com on the domain allow list
python3 -c "import urllib.request as u; print(u.urlopen('https://example.com', timeout=10).status)"
# 200 when allowed, a name resolution error when blocked
```

| **Flag** | **Description** |
| --- | --- |
| `--connect-timeout` | Sets the seconds that curl waits for the connection. |
| `-I` | Sends a HEAD request and prints only the response headers. |

> **Notes:**
>
> - **Prerequisites:** The status of the network policy must read `applied`.

## Permissions

Network policies belong to a sandbox and use the sandbox permissions of its project. Two permissions govern access, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A policy that names a secret for the [proxy credentials](#outbound-proxy) also needs the secrets read permission, except in an update that keeps the secret and proxy address of the current policy. An update that sets [passthrough domains](#pass-through-domains) on a sandbox with secrets also needs it. The [audit logs](./audit-logs.md) record network policy updates.

| **Permission**        | **Grants**                                                                         |
| --------------------- | ---------------------------------------------------------------------------------- |
| **`read:sandboxes`**  | Get the network policy of a sandbox                                                |
| **`write:sandboxes`** | Create sandboxes with network restrictions, and update or reset the network policy |
