# Network Limits (Go SDK)

Control network access to your sandboxes.

Network limits are rules that decide which network destinations a sandbox can reach. They are enforced outside the sandbox, so untrusted code inside it cannot lift them.

Daytona applies network limits to the outbound traffic of each sandbox, from open access to a short list of approved destinations. A sandbox with a network policy runs behind a firewall that filters the addresses and names it can reach.

Use network limits to keep untrusted code or an agent from reaching hosts it was not given. Set the policy when you create a sandbox, and replace or remove it later without recreating it. Egress is open by default.

## Contents

- [Use cases](#use-cases)
- [Create sandboxes with network restrictions](#create-sandboxes-with-network-restrictions)
- [Network allow list format](#network-allow-list-format)
- [Domain allow list format](#domain-allow-list-format)
- [Operations](#operations)
- [Permissions](#permissions)

## Use cases

Network limits are used when code in a sandbox must not reach arbitrary hosts.

- **Untrusted or generated code.** Code from users or agents runs with no outbound access, so it cannot send data out of the sandbox. With blocking on and empty allow lists, DNS resolves no names either.

- **Agents that call known services.** A domain allow list lets an agent reach the model provider and the APIs it needs, and blocks every other host. The sandbox resolves only the names on the list. A domain allow list turns blocking on by itself.

- **Dependency installs.** The domains of package registries, such as PyPI or npm, are allowed, and the rest of the internet is blocked. A wildcard entry covers the subdomains of a registry host but not the host itself, which needs its own entry. Each entry is a hostname without a protocol, path, port, or query string.

- **Sensitive data.** A sandbox that processes private files or datasets reaches only the hosts on its allow list. DNS is filtered as well, so a name that is not on the list does not resolve. Egress is open by default, so the sandbox gets its policy when it is created.

- **Restrict after setup.** A sandbox installs its dependencies with open egress, and its policy is updated to block all egress before untrusted code runs. The update applies in the background, and the policy status reads applied once the sandbox enforces it. An update works while the sandbox is running, paused, or stopped.

- **Corporate egress gateways.** A Linux sandbox sends its web traffic through a forward proxy that the organization runs, so its requests leave from the proxy. The proxy credentials stay in a project secret and never enter the sandbox. Traffic to addresses on the network allow list skips the proxy.

## Create sandboxes with network restrictions

Create a sandbox with network restrictions to control which destinations it can send traffic to. An egress policy blocks all outbound traffic except to an allow list, which keeps the code in the sandbox from sending any data to hosts it was not given.

A network policy turns the open outbound access of a sandbox into an explicit allow list. With blocking on, the sandbox reaches only the domains and IPv4 ranges the policy names, and every other destination, by address or by name, is closed to it.

Set the network policy when you create a sandbox, so it is in force before any code runs. The examples create [Linux sandboxes](./linux-sandboxes.md), and a [macOS sandbox](./macos-sandboxes.md) create takes the same policy. A [Windows sandbox](../platform/windows-sandboxes.md) takes no network policy.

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
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{
		NetworkPolicy: &daytona.NetworkPolicySpec{BlockAll: &blockAll, AllowDomains: &domains},
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `NetworkPolicy` | Sets the outbound network policy.<br />**Format:** BlockAll, AllowCIDRs, AllowDomains, and OutboundProxy<br />**Example:** `&daytona.NetworkPolicySpec{BlockAll: &blockAll, AllowDomains: &domains}` |
| `BlockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` with AllowDomains, otherwise `false`<br />**Format:** a pointer to a bool<br />**Rules:** not `false` with AllowDomains |
| `AllowCIDRs` | Allows egress to IPv4 addresses and CIDR blocks, on any port.<br />**Default:** `nil`<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** the [network allow list format](#network-allow-list-format)<br />**Rules:** only with BlockAll set to `true` or with AllowDomains<br />**Example:** `[]string{"1.1.1.1/32"}` |
| `AllowDomains` | Allows egress to hostnames and wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** a pointer to a list in the [domain allow list format](#domain-allow-list-format)<br />**Rules:** not with BlockAll set to `false`<br />**Example:** `&domains` |
| `OutboundProxy` | Sends web egress through an HTTP or HTTPS forward proxy.<br />**Format:** a pointer to an OutboundProxySpec with URL and CredentialsSecret<br />**Example:** `&daytona.OutboundProxySpec{URL: "https://proxy.example.com:8443"}` |
| `URL` | Sets the address of the forward proxy.<br />**Required**<br />**Format:** an http or https URL with a hostname or a public IP address and an optional port, which defaults to 80 for http and 443 for https, and no credentials, path, query, or fragment<br />**Example:** `"https://proxy.example.com:8443"` |
| `CredentialsSecret` | Names the project secret that holds the proxy credentials.<br />**Format:** the name of a [secret](./secrets.md) whose value is username:password<br />**Rules:** only with an https URL, a secret whose allowed_domains include the proxy host or are `["*"]` for an IP address host<br />**Example:** `"PROXY_CREDENTIALS"` |

### Block all egress

Block all egress to cut a sandbox off from every network destination, for code that needs no network. A block on all egress drops every outbound connection, so no data leaves the sandbox.

A block on all egress of a sandbox leaves it with no reachable external address. DNS in the sandbox resolves no names either, so every lookup fails.

Block all egress when you create the sandbox, or [update the policy](#update-network-policy) of an existing sandbox before untrusted code runs. A sandbox under a full block also loses access to package registries, so install dependencies first.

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
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{
		NetworkPolicy: &daytona.NetworkPolicySpec{BlockAll: &blockAll},
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `BlockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` with AllowDomains, otherwise `false`<br />**Format:** a pointer to a bool<br />**Rules:** not `false` with AllowDomains |

### Allow IPv4 ranges

Allow IPv4 ranges to limit a sandbox to specific destinations by address, for hosts that have no stable name. Each entry is a single address or a range of consecutive addresses.

A sandbox with a network allow list reaches only the addresses and ranges on it, and the list applies only when blocking is on. Each entry opens an address rather than a service, so the sandbox can reach an allowed address on any of its ports.

Turn blocking on when you create the sandbox, because an IPv4 allow list does not turn it on by itself. Under an IPv4 allow list alone, a name resolves only when one of its addresses is in an allowed range.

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
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{
		NetworkPolicy: &daytona.NetworkPolicySpec{
			BlockAll:   &blockAll,
			AllowCIDRs: []string{"1.1.1.1/32", "208.80.152.0/22"},
		},
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `AllowCIDRs` | Allows egress to IPv4 addresses and CIDR blocks, on any port.<br />**Default:** `nil`<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** the [network allow list format](#network-allow-list-format)<br />**Rules:** only with BlockAll set to `true` or with AllowDomains<br />**Example:** `[]string{"208.80.152.0/22"}` |
| `BlockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` with AllowDomains, otherwise `false`<br />**Format:** a pointer to a bool<br />**Rules:** not `false` with AllowDomains |

### Allow domains

Allow domains to limit a sandbox to specific hosts by name, for services whose addresses change. Each entry is a hostname, or a wildcard domain that starts with an asterisk.

A sandbox with a domain allow list resolves and connects only to the listed domains. A wildcard covers every subdomain of a host but not the host itself.

Set the domain allow list when you create the sandbox. The domain list turns blocking on by itself, so the policy does not need to set the blocking field.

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
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{
		NetworkPolicy: &daytona.NetworkPolicySpec{AllowDomains: &domains},
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `AllowDomains` | Allows egress to hostnames and wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** a pointer to a list in the [domain allow list format](#domain-allow-list-format)<br />**Rules:** not with BlockAll set to `false`<br />**Example:** `&domains` |

### Route egress through a proxy

Route egress through a proxy to send the web traffic of a sandbox through a forward proxy, such as a corporate gateway. A forward proxy makes each request on behalf of its client, so the destination sees the address of the proxy instead of the address of the client.

A proxy route of a sandbox sends its web egress to one HTTP or HTTPS forward proxy, except traffic to addresses on the network allow list. A policy read shows the proxy address and the name of the secret that holds its credentials, which code in the sandbox never sees.

Route egress through a proxy when a sandbox must reach the internet through a gateway that your organization controls. When the proxy needs a username and password, [create a secret](./secrets.md#create-a-secret) for them first, because the policy names the secret. Only Linux sandboxes take a proxy route.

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
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{
		NetworkPolicy: &daytona.NetworkPolicySpec{
			OutboundProxy: &daytona.OutboundProxySpec{
				URL:               "https://proxy.example.com:8443",
				CredentialsSecret: "PROXY_CREDENTIALS",
			},
		},
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(sandbox.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `OutboundProxy` | Sends web egress through an HTTP or HTTPS forward proxy.<br />**Format:** a pointer to an OutboundProxySpec with URL and CredentialsSecret<br />**Example:** `&daytona.OutboundProxySpec{URL: "https://proxy.example.com:8443"}` |
| `URL` | Sets the address of the forward proxy.<br />**Required**<br />**Format:** an http or https URL with a hostname or a public IP address and an optional port, which defaults to 80 for http and 443 for https, and no credentials, path, query, or fragment<br />**Example:** `"https://proxy.example.com:8443"` |
| `CredentialsSecret` | Names the project secret that holds the proxy credentials.<br />**Format:** the name of a [secret](./secrets.md) whose value is username:password<br />**Rules:** only with an https URL, a secret whose allowed_domains include the proxy host or are `["*"]` for an IP address host<br />**Example:** `"PROXY_CREDENTIALS"` |

## Network allow list format

A network allow list names allowed destinations by IPv4 address, as a single address or a CIDR block that covers a range. Traffic to an address outside the list is not allowed.

The network allow list of a sandbox opens addresses, not services: each entry lets the sandbox reach that address or range on any port. Under a domain allow list, ports 80 and 443 are the exception, because they are checked by hostname.

Use the network allow list for hosts reached by address, and the [domain allow list](#domain-allow-list-format) for those reached by name. Entries must be public IPv4 addresses or ranges, so a private or reserved range is rejected.

| **Rule**                  | **Description**                                                                                                                                               |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **IPv4 only**             | IPv6 addresses and IPv6 CIDR blocks are not supported.                                                                                                        |
| **CIDR format**           | Use standard CIDR notation (`A.B.C.D/N`) with a prefix length up to `32`, or a bare address such as `208.80.154.232`.                                         |
| **Network address**       | A CIDR block starts at the network address of its range, so a block with host bits set, such as `208.80.154.0/22`, returns `400`.                             |
| **No private ranges**     | Loopback (`127.0.0.0/8`), private (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`), carrier-grade NAT (`100.64.0.0/10`), multicast (`224.0.0.0/4`), benchmarking (`198.18.0.0/15`), `0.0.0.0/8`, `192.0.0.0/24`, `240.0.0.0/4` (which includes the broadcast address), and `168.63.129.16` return `400`, as does any range that overlaps them, such as `0.0.0.0/0`. |
| **No nested entries**     | An entry inside another entry, such as `208.80.154.232/32` with `208.80.152.0/22`, is accepted but stops a new sandbox from starting or fails an update, with an error that does not name the entry. |
| **DNS**                   | Without a domain allow list, DNS resolves a name only to its IPv4 addresses inside the allowed ranges and refuses IPv6 and all other query types.            |
| **Max 128 entries**       | The two allow lists hold at most 128 entries combined, and duplicate entries count toward the limit as sent but are stored once.                             |
| **Whitespace is ignored** | Entries are trimmed, and an empty entry returns `400`.                                                                                                        |

| **Example**           | **Value**                                    |
| --------------------- | -------------------------------------------- |
| **Single IP**         | `208.80.154.232/32` (Wikipedia)              |
| **Subnet**            | `208.80.152.0/22` (Wikimedia)                |
| **Multiple networks** | `["1.1.1.1/32", "208.80.152.0/22"]`          |

## Domain allow list format

A domain allow list names allowed destinations by hostname instead of by address. A service that moves between addresses stays reachable, because the rule follows its name.

The domain allow list of a sandbox governs names as well as connections. DNS in the sandbox resolves only the names on the list and refuses all others, so an unlisted host cannot even be looked up.

Use the domain allow list to let a sandbox reach only the services it names. Its web traffic then passes through a proxy that checks each hostname. A client that pins certificates or trusts only its own store fails.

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
| **Proxy protocol**        | The proxy handles HTTP/1.1 on ports 80 and 443, so a client that requires HTTP/2 fails.                                                                   |
| **Proxy certificates**    | The proxy terminates TLS with a certificate authority installed in the sandbox, which clients that read the files and variables under [certificate trust](./secrets.md#certificate-trust) trust without configuration. |
| **Certificate issuer**    | HTTPS responses through the proxy carry a certificate issued by its certificate authority instead of the destination's.                                   |
| **Requests by address**   | An HTTP request to an IP address returns status 403, even when the address is on the network allow list, and an HTTPS request to an IP address fails the TLS handshake. |
| **UDP on port 443**       | The sandbox blocks UDP traffic on port 443 whenever its web traffic passes through the proxy.                                                             |
| **Proxy without domains** | A policy without a domain allow list routes ports 80 and 443 through the proxy only when the sandbox has [secrets](./secrets.md).                         |
| **Max 128 entries**       | The two allow lists hold at most 128 entries combined, and duplicate entries count toward the limit as sent but are stored once.                          |

| **Example**          | **Value**                                           |
| -------------------- | --------------------------------------------------- |
| **Single domain**    | `example.com`                                       |
| **Wildcard domain**  | `*.daytona.io`                                      |
| **Multiple domains** | `["example.com", "*.daytona.io", "api.openai.com"]` |

## Operations

Operations on a network policy are reads and changes made after a sandbox exists. They let its network access change while the sandbox itself stays in place.

A sandbox carries two policies: the desired policy, the last one requested, and the applied policy, the one in force. A change can name the revision it replaces, so a client that sends it cannot overwrite a newer change.

Use these operations to tighten or lift the network access of a sandbox after it is created, without recreating it. The dashboard sets a policy only when it creates a sandbox.

### Get network policy

Get the network policy of a sandbox to see its restrictions and status. A policy read reports the rules a sandbox is meant to have and whether those rules are in force.

A read of the network policy of a sandbox shows the desired policy, the last one set, next to the applied policy, the last one the sandbox applied. A change is applied in the background, so the applied policy trails the desired one until the sandbox catches up.

Use the result to check the status after an update or reset, and to read the ETag that identifies the current revision. The applied policy is in force only once the status shows that the sandbox has applied it.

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

	policy, err := sandbox.GetNetworkPolicy(ctx)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(policy.Status, policy.Desired, policy.Applied, policy.ETag)
}
```

### Update network policy

Update a network policy to replace the restrictions of an existing sandbox, for example to block all egress once its dependencies are installed with open egress. A policy update swaps one set of network rules for another without recreating the sandbox.

An update replaces the whole policy, with the same format and rules as at [create time](#create-sandboxes-with-network-restrictions). The new policy is stored at once and applied in the background.

Update the policy before untrusted code runs, because a stopped or paused sandbox applies it only when it next runs. If a Linux sandbox cannot apply the policy, it blocks all outbound traffic until a valid update or a reset applies.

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

	current, err := sandbox.GetNetworkPolicy(ctx)
	if err != nil {
		log.Fatal(err)
	}
	blockAll := true
	domains := []string{"pypi.org", "files.pythonhosted.org"}
	updated, err := sandbox.UpdateNetworkPolicy(ctx,
		daytona.NetworkPolicySpec{BlockAll: &blockAll, AllowDomains: &domains},
		&daytona.IfMatchOptions{IfMatch: current.ETag},
	)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(updated.Status) // pending until the sandbox applies it
}
```

| **Parameter** | **Description** |
| --- | --- |
| `spec` | Sets the full new outbound network policy.<br />**Required**<br />**Format:** BlockAll, AllowCIDRs, AllowDomains, and OutboundProxy, as at [create](#create-sandboxes-with-network-restrictions)<br />**Example:** `daytona.NetworkPolicySpec{BlockAll: &blockAll, AllowDomains: &domains}` |
| `OutboundProxy` | Sends web egress through an HTTP or HTTPS forward proxy.<br />**Default:** no proxy, which removes the proxy of the current policy<br />**Format:** a pointer to an OutboundProxySpec with URL and CredentialsSecret, as in [route egress through a proxy](#route-egress-through-a-proxy)<br />**Example:** `&daytona.OutboundProxySpec{URL: "https://proxy.example.com:8443"}` |
| `IfMatch` | Sets the revision token of the policy that the update replaces.<br />**Required**<br />**Format:** the ETag field of the last get or update |

### Reset network policy

Reset a network policy to remove the restrictions of a sandbox and return it to open egress. A reset clears the rules of a policy and restores the default network access.

A reset removes the restrictions of the policy and increments its revision, as an update does. Like an update, a reset is applied in the background, and it takes effect once the sandbox applies it.

Reset the policy once the code that needed it has finished, to give the sandbox open egress again. Like an [update](#update-network-policy), a reset names the revision it replaces.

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

	current, err := sandbox.GetNetworkPolicy(ctx)
	if err != nil {
		log.Fatal(err)
	}
	if _, err := sandbox.ResetNetworkPolicy(ctx, &daytona.IfMatchOptions{IfMatch: current.ETag}); err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `IfMatch` | Sets the revision token of the policy that the reset replaces.<br />**Required**<br />**Format:** the ETag field of the last get or update |

### Test network access

Test network access to confirm that a policy allows the expected destinations and blocks all others, from inside the sandbox it restricts. A network test sends a request to a destination and reports whether it connects, so it checks the policy in force.

The tests check the allow lists only when blocking is on: without a network policy, egress is open and every test succeeds. With blocking on, a test succeeds only when its target is listed.

Run the commands below in the sandbox, for example through [process execution](./process-execution.md), and read the status code or error of each request. Under a domain allow list, DNS refuses unlisted hostnames, so a request to one fails before it connects.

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
| `--connect-timeout` | Sets the seconds that curl waits for the connection.<br />**Example:** `10` |
| `-I` | Sends a HEAD request and prints only the response headers. |

## Permissions

Network policies belong to a sandbox and use the sandbox permissions of its project. Two permissions govern access, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A policy that names a secret for the [proxy credentials](#route-egress-through-a-proxy) also needs the secrets read permission, except in an update that keeps the secret and proxy address of the current policy. The [audit logs](./audit-logs.md) record network policy updates.

| **Permission**        | **Grants**                                                                         |
| --------------------- | ---------------------------------------------------------------------------------- |
| **`read:sandboxes`**  | Get the network policy of a sandbox                                                |
| **`write:sandboxes`** | Create sandboxes with network restrictions, and update or reset the network policy |
