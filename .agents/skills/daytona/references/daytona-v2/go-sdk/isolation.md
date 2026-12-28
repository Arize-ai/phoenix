# Isolation (Go SDK)

Sandbox runtime, network, and project isolation.

Isolation is the separation of sandboxes that share the same hosts, each with its own processes and memory. It lets untrusted code run on shared hardware, and it limits what that code can do to the host and the other sandboxes while the boundary holds.

Isolation applies to every sandbox, and the sandbox is its unit: many sandboxes share hardware, and each one keeps its state to itself. Each sandbox is a hardware-isolated virtual machine with its own kernel, and code in it cannot read another sandbox's filesystem or memory.

Use isolation to judge what code in a sandbox can reach before you run code that you do not trust in it. Raw credentials copied into a sandbox remain readable by its code. Use [secrets](./secrets.md) for supported outbound HTTPS credentials and [network limits](./network-limits.md) to control destinations.

| **Boundary** | **What is separated**                                        | **Methods**                                                                                                                                                       |
| ------------ | ------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Runtime**  | Kernel, processes, filesystem, and memory of each sandbox    | [**Sandboxes**](../platform/sandboxes.md) <br /> [**Resources**](./linux-sandboxes/cpu-cores.md)                                                                      |
| **Network**  | Traffic entering (ingress) and leaving (egress) each sandbox | [**Network policy**](./network-limits.md) <br /> [**Preview**](./preview.md) <br /> [**Ports**](./linux-sandboxes.md#create-a-linux-sandbox) |
| **Project**  | Access to sandboxes, data, and credentials                   | [**Projects**](./projects.md) <br /> [**API keys**](./api-keys.md#scopes) <br /> [**Secrets**](./secrets.md)                       |

## Contents

- [Runtime isolation](#runtime-isolation)
- [Network isolation](#network-isolation)
- [Project isolation](#project-isolation)

## Runtime isolation

Runtime isolation is the separation of what runs inside one sandbox from the host it executes on and from every other sandbox. Under hardware virtualization, the hypervisor on the host enforces the boundary, not the guest operating system inside the sandbox.

| **Resource**             | **What the guest reports**                                                                                                                                  |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **CPU count**            | The guest boots with the vCPUs of the sandbox's CPU limit, so the CPU count it reports follows the limit, not the guarantee. Tools that size themselves from the number of CPUs, such as parallel test runners and build tools, start one worker for each of these vCPUs. |
| **Memory at boot**       | A sandbox whose memory limit is at least **1GiB** above its boot memory can boot with its guaranteed memory, or **1GiB** when the guarantee is lower, and gets **1GiB** more right after boot. Tools that size themselves from total memory at startup, such as a Java virtual machine choosing its default heap, see this starting amount. |
| **Memory while running** | Daytona attaches memory as the workload uses it, up to the limit, and can detach it once freed, so the total the guest reports changes while the sandbox runs. |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Terminal** tab
4. Run the commands

**CLI:**

```bash
# Run inside a sandbox, for example: daytona sandbox exec {sandboxId} -- nproc
nproc                         # 2 vCPUs per core of the sandbox's CPU limit
grep MemTotal /proc/meminfo   # memory attached to the virtual machine now
```

## Network isolation

Network isolation is the control of the traffic that leaves a sandbox, called egress, and the traffic that enters it, called ingress. Each direction has its own default and its own controls.

| **Direction**           | **Default**                                | **Controls**                                                                                                                                                                              |
| ----------------------- | ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Sandbox to internet** | Open egress                                | [**Network policy**](./network-limits.md)                                                                |
| **Internet to sandbox** | Closed until a port is exposed             | [**Preview URLs**](./preview.md) (token-authenticated unless an endpoint is made public) and [**SSH**](./ssh-access.md)                                             |
| **Sandbox to sandbox**  | No shared network                          | None. Sandboxes reach each other only through exposed endpoints.                                                                                                                          |

**Outbound:**

**Outbound** traffic is open by default. A [network policy](./network-limits.md) enables blocking and admits only the domains and public IPv4 ranges on its allow lists, rejecting private and reserved ranges. With blocking on and empty allow lists, no external address is reachable and no domain resolves. Under any policy, a Linux or Windows sandbox has IPv4 connectivity only. Apart from the platform service endpoints of its host, it never reaches the cloud metadata service, private or link-local addresses on Daytona's networks, the host, or other sandboxes on it.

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

	blockAll := true
	domains := []string{"example.com", "*.daytona.io"}

	// Block all outbound traffic
	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		NetworkPolicy: &daytona.NetworkPolicySpec{BlockAll: &blockAll}, // [!code highlight] [!code word:NetworkPolicySpec:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// Or allow specific domains only
	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		NetworkPolicy: &daytona.NetworkPolicySpec{AllowDomains: &domains}, // [!code highlight] [!code word:NetworkPolicySpec:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// Or allow specific public IPv4 ranges only
	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		NetworkPolicy: &daytona.NetworkPolicySpec{ // [!code highlight] [!code word:NetworkPolicySpec:1]
			BlockAll:   &blockAll, // [!code highlight]
			AllowCIDRs: []string{"1.1.1.1/32", "208.80.152.0/22"}, // [!code highlight]
		}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `NetworkPolicy` | Sets the outbound network policy. |
| `NetworkPolicy.BlockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` with AllowDomains, otherwise `false`<br />**Format:** a pointer to a bool |
| `NetworkPolicy.AllowDomains` | Allows egress to hostnames and wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** a pointer to a list in the [domain allow list format](./network-limits.md#domain-allow-list-format)<br />**Only with:** NetworkPolicy.BlockAll unset or `true` |
| `NetworkPolicy.AllowCIDRs` | Allows egress to IPv4 addresses and CIDR blocks, on any port.<br />**Default:** `nil`<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** the [network allow list format](./network-limits.md#network-allow-list-format)<br />**Only with:** NetworkPolicy.BlockAll `true`, or NetworkPolicy.AllowDomains |
| `NetworkPolicy.OutboundProxy` | Sends web egress through an HTTP or HTTPS forward proxy, with the sandbox ID in the X-Daytona-Sandbox-Id header of each request.<br />**Format:** a pointer to an OutboundProxySpec |
| `NetworkPolicy.OutboundProxy.URL` | Sets the address of the forward proxy.<br />**Required**<br />**Format:** an http or https URL with a hostname or a public IP address and an optional port, which defaults to 80 for http and 443 for https, and no credentials, path, query, or fragment |
| `NetworkPolicy.OutboundProxy.CredentialsSecret` | Names the project secret that holds the proxy credentials.<br />**Format:** the name of a [secret](./secrets.md) whose value is username:password<br />**Only with:** an https URL, and a secret whose allowed_domains include the proxy host, or are `["*"]` for an IP address host |

> **Notes:**
>
> - **Prerequisites:** The caller must hold `read:secrets` when the policy sets CredentialsSecret.
> - **Effects:** Under any policy, a sandbox has IPv4 connectivity only. Apart from the platform service endpoints of its host, it never reaches the cloud metadata service, private or link-local addresses on Daytona's networks, the host, or other sandboxes on it.

**Inbound:**

**Inbound** traffic reaches a sandbox only through a port exposed as a [preview](./preview.md) endpoint or through [SSH access](./ssh-access.md). A port is exposed as a private endpoint when you first request its preview URL, and a private endpoint requires a preview token or an API key. A port made public accepts requests without a credential. Use the URL the request returns: its hostname contains the sandbox UUID, not the sandbox ID that the SDKs, the CLI, and the API use. Start a server on the port inside the sandbox before you send requests to the URL.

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

	// Requesting a preview link exposes the port as a private endpoint
	preview, err := sandbox.Ports().PreviewLink(ctx, 3000) // [!code highlight] [!code word:Ports().PreviewLink:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(preview.URL)   // https://3000-{sandboxUuid}.{proxy-domain}
	fmt.Println(preview.Token) // sent in the x-daytona-preview-token header

	// A public endpoint accepts requests without a credential
	// [!code word:Public:1]
	_, err = sandbox.Ports().Expose(ctx, 8080, &daytona.ExposePortOptions{Public: true}) // [!code highlight] [!code word:Ports().Expose:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `port` | Sets the sandbox port to expose.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535`<br />**Format:** a TCP port other than the sandbox daemon ports 2280, 2281, and 22220 |
| `Public` | Makes the endpoint public.<br />**Default:** `false` |

> **Notes:**
>
> - **Effects:** The request returns the URL to use, whose hostname contains the sandbox UUID, not the sandbox ID, so send requests to the returned URL. Requests reach the service only once a server listens on the port inside the sandbox.

## Project isolation

Project isolation is the separation of tenants that share one platform, so that each tenant reaches only its own resources and credentials. Access control enforces the boundary.

| **Mechanism**                                                | **What it scopes**            | **Limits**                                                                                                                                                                                                                                                       |
| ------------------------------------------------------------ | ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [**Scoped API keys**](./api-keys.md#scopes) | What a key can do             | `write:` and `delete:` imply `read:` on the same resource. Revocation takes effect immediately on the API, and toolbox and SSH access through the proxy can continue for up to 30 seconds after revocation. |
| [**Secrets**](./secrets.md)                              | Credentials used in a sandbox | Only requests in the [substitution scope](./secrets.md#substitution-scope) carry the real value. |

**Scoped API keys:**

**[API key permissions](./api-keys.md#scopes)** scope what a key can do. A key created with only the sandbox write and delete permissions can manage sandboxes but cannot read secrets or delete images. A key can hold only the permissions that its creator also holds.

**CLI:**

```bash
# Requires a signed-in user session from daytona login; a project API key is rejected
# PROJECT_ID is a project ID from daytona project list

# A key limited to creating and deleting sandboxes in one project
daytona key mint --project PROJECT_ID \
  --name tenant-a-key \
  --permission write:sandboxes,delete:sandboxes \
  --expires 720h
```

| **Flag** | **Description** |
| --- | --- |
| `--permission` | Sets the project permissions of the key.<br />**Required**<br />**Format:** a comma-separated list of permissions, repeatable<br />**Value:** the [project permissions](./api-keys.md#scopes) |
| `--expires` | Sets when the key expires.<br />**Default:** no expiry<br />**Format:** an RFC 3339 timestamp, or a whole-second Go duration counted from now |
| `--name` | Sets the key name.<br />**Default:** `default`<br />**Maximum:** 128 characters |
| `--project` | Selects the project that the key belongs to.<br />**Format:** a project ID or name |

> **Notes:**
>
> - **Prerequisites:** The request must be sent with a signed-in user session, not an API key. The caller must hold `write:project_api_keys`.
> - **Effects:** The key token is returned only once, so store it when the key is created.

**API:**

```bash
# A key limited to creating and deleting sandboxes in one project
curl 'https://api.daytona.com/projects/PROJECT_ID/api-keys' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
  "name": "tenant-a-key",
  "project_permissions": ["write:sandboxes", "delete:sandboxes"],
  "expires_at": "2027-01-01T00:00:00Z"
}'
```

| **Field** | **Description** |
| --- | --- |
| `project_permissions` | Sets the project permissions of the key.<br />**Required**<br />**Minimum:** 1 permission<br />**Maximum:** the permissions that the caller holds<br />**Format:** [permission](./api-keys.md#scopes) names |
| `expires_at` | Sets when the key expires.<br />**Default:** no expiry<br />**Format:** an RFC 3339 timestamp |
| `name` | Sets the key name.<br />**Default:** `"default"`<br />**Maximum:** 128 characters |

> **Notes:**
>
> - **Prerequisites:** The request must be sent with a signed-in user session, not an API key. The caller must hold `write:project_api_keys`.
> - **Effects:** The key token is returned only once, so store it when the key is created.

**Secrets:**

**[Secrets](./secrets.md)** keep credentials out of sandboxes. A sandbox holds an opaque placeholder; an outbound proxy substitutes the real value only for HTTPS requests to the secret's allowed domains. The sandbox can use the credential but cannot read it directly or send it to another host. To confirm substitution on a real service, see [verify substitution](./secrets.md#verify-substitution).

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

	// Creates the secret, or replaces an existing secret of the same name
	_, err = client.Secrets().Set(ctx, "MY_API_KEY", "secret-value", &daytona.SetSecretOptions{ // [!code highlight] [!code word:Secrets().Set:1]
		AllowedDomains: []string{"api.example.com"}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// The sandbox receives a placeholder, never the plaintext value
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		Secrets: []string{"MY_API_KEY"}, // [!code highlight] [!code word:Secrets:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// The variable holds the placeholder that code sends as the credential
	result, err := sandbox.Process().Run(ctx, `echo "$MY_API_KEY"`, nil) // [!code highlight] [!code word:Process().Run:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(result.Stdout) // dtns_..., the placeholder
}
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the secret name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** a letter or underscore, followed by letters, digits, underscores, and hyphens |
| `value` | Sets the secret value.<br />**Required**<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB |
| `AllowedDomains` | Sets the hosts that the secret may be sent to.<br />**Required**<br />**Minimum:** 1 host<br />**Maximum:** 50 hosts<br />**Format:** hostnames, or an asterisk and a period followed by a hostname to match its subdomains<br />**Value:** `[]string{"*"}` for any verified host |
| `Secrets` | Attaches project secrets by name at sandbox create.<br />**Maximum:** 64 secrets<br />**Only with:** no SecretAttachments |

> **Notes:**
>
> - **Compatibility:** The proxy substitutes the real value only in HTTPS requests to the secret's allowed hosts.
> - **Effects:** The proxy puts the placeholder back in responses from those hosts, so a host that echoes the credential returns only the placeholder.
