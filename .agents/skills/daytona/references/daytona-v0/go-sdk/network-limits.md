## Contents

- Tier-based network restrictions
- Create sandboxes with network restrictions
- Update network settings while a sandbox is running
- Combine network limits with Secrets
- Outbound proxy
- Network allow list format
- Domain allow list format
- Test network access
- Security benefits
- Essential services
- See Also




Network limits control outbound internet access from sandboxes. Each sandbox runs behind a firewall that restricts which external IP addresses and domains it can reach. Allowed services can still receive data from sandbox code.

Default network policies are applied automatically based on your organization's tier. You can also configure access per sandbox using these parameters:

- **`networkAllowList`** for IPv4 CIDR ranges
- **`domainAllowList`** for domains and wildcard domains
- **`networkBlockAll`** to block all outbound traffic
- **`outboundProxyUrl`** to route sandbox HTTP(S) traffic through an upstream proxy

Set firewall parameters when [creating a sandbox](#create-sandboxes-with-network-restrictions) or [update them while the sandbox is running](#update-network-settings-while-a-sandbox-is-running). Set [**`outboundProxyUrl`**](#outbound-proxy) only at create time.

## Tier-based network restrictions

Network limits are automatically applied to sandboxes based on your organization's billing tier. This provides secure and controlled internet access for development environments:

- **Tier 1 & Tier 2**: Network access is restricted and cannot be overridden at the sandbox level. Organization-level network restrictions take precedence over sandbox-level settings. Even with [`networkAllowList`](#create-sandboxes-with-network-restrictions) or [`domainAllowList`](#create-sandboxes-with-network-restrictions) specified when creating a sandbox, the organization's network restrictions still apply. [Essential services](#essential-services) remain reachable.
- **Tier 3 & Tier 4**: Full internet access is available by default, including [essential services](#essential-services). You can set custom network settings per sandbox. A sandbox-level `networkAllowList`, `domainAllowList`, or `networkBlockAll` replaces the default policy for that sandbox. Enforcement is strict: only destinations you list are allowed (or none, when blocking all). Essential services do not bypass a sandbox allow list or block-all setting.

## Create sandboxes with network restrictions

Create a sandbox with network restrictions.

Set `networkAllowList`, `domainAllowList`, or `networkBlockAll` when creating a sandbox to control which external hosts the sandbox can reach. The options are mutually exclusive. Set at most one non-empty value. Sending a conflicting combination returns a `400` error. Empty-string allow lists count as unset and never conflict.

On Tier 3 and Tier 4, setting an allow list or `networkBlockAll` at create time applies that policy for the sandbox. Destinations not on the allow list are blocked, including [essential services](#essential-services) such as GitHub, npm, and PyPI, unless you add those domains or CIDRs yourself.

```go
package main

import (
	"context"
	"log"

	"github.com/daytona/clients/sdk-go/pkg/daytona"
	"github.com/daytona/clients/sdk-go/pkg/types"
)

func main() {
	client, err := daytona.NewClient()
	if err != nil {
		log.Fatal(err)
	}
	ctx := context.Background()

	// Allow access to specific IP addresses (Wikipedia, X/Twitter, private network)
	allowList := "208.80.154.232/32,199.16.156.103/32,192.168.1.0/24"
	_, err = client.Create(ctx, types.SnapshotParams{
		SandboxBaseParams: types.SandboxBaseParams{
			NetworkAllowList: &allowList,
		},
	})
	if err != nil {
		log.Fatal(err)
	}

	// Allow access to specific domains
	domainAllowList := "example.com,*.daytona.io"
	_, err = client.Create(ctx, types.SnapshotParams{
		SandboxBaseParams: types.SandboxBaseParams{
			DomainAllowList: &domainAllowList,
		},
	})
	if err != nil {
		log.Fatal(err)
	}

	// Or block all network access
	_, err = client.Create(ctx, types.SnapshotParams{
		SandboxBaseParams: types.SandboxBaseParams{
			NetworkBlockAll: true,
		},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

## Update network settings while a sandbox is running

Update network settings for running sandboxes.

This operation requires the `WRITE_SANDBOXES` permission. Organizations on [Tier 3 and Tier 4](#tier-based-network-restrictions) can change outbound firewall policy on a running sandbox. The API applies the new rules and persists them on the sandbox. The sandbox keeps running; stop or start are not required.

Organizations on Tier 1 or Tier 2 cannot override network policy at the sandbox level, and the API returns an error in that case.

When an allow list or `networkBlockAll` is applied, enforcement is strict for that sandbox: [essential services](#essential-services) are not auto-allowed.

- Sending `networkAllowList` as an empty string clears a stored CIDR allow list
- Sending `domainAllowList` as an empty string clears a stored domain allow list
- Sending `networkBlockAll: true` blocks all outbound traffic and clears both the stored CIDR and domain allow lists
- Sending only `networkBlockAll: false` removes the block-all rule and clears both the stored CIDR and domain allow lists

```go
import apiclient "github.com/daytona/clients/api-client-go"

settings := apiclient.NewUpdateSandboxNetworkSettings()
settings.SetNetworkBlockAll(true)
if err := sandbox.UpdateNetworkSettings(ctx, *settings); err != nil {
	log.Fatal(err)
}

restore := apiclient.NewUpdateSandboxNetworkSettings()
restore.SetNetworkBlockAll(false)
if err := sandbox.UpdateNetworkSettings(ctx, *restore); err != nil {
	log.Fatal(err)
}

allow := apiclient.NewUpdateSandboxNetworkSettings()
allow.SetNetworkAllowList("208.80.154.232/32,192.168.1.0/24")
if err := sandbox.UpdateNetworkSettings(ctx, *allow); err != nil {
	log.Fatal(err)
}

domainAllow := apiclient.NewUpdateSandboxNetworkSettings()
domainAllow.SetDomainAllowList("example.com,*.daytona.io")
if err := sandbox.UpdateNetworkSettings(ctx, *domainAllow); err != nil {
	log.Fatal(err)
}

clearDomainAllow := apiclient.NewUpdateSandboxNetworkSettings()
clearDomainAllow.SetDomainAllowList("")
if err := sandbox.UpdateNetworkSettings(ctx, *clearDomainAllow); err != nil {
	log.Fatal(err)
}
```

## Combine network limits with Secrets

Firewall allowlists control which destinations a sandbox can reach. A [Secret's host allowlist](./secrets.md#host-allowlist) controls where Daytona substitutes that credential into HTTPS request headers. Configure both when sandbox code needs credentials; network access alone does not hide raw environment variable values.

For example, use a named Secret for GitHub REST API requests:

1. In [Daytona Secrets ↗](https://app.daytona.io/dashboard/secrets), select the organization that will own the sandbox.
2. Create `github-token` with your GitHub personal access token as its value and **Allowed Hosts** set to `api.github.com`.
3. Run the following code from your trusted application. Keep `DAYTONA_API_KEY` in that application's environment.

Provisioning the secret requires `manage:secrets`. The application mounting the existing name needs `write:sandboxes`, not `manage:secrets`. Custom firewall rules require a tier that supports [sandbox-level network settings](#tier-based-network-restrictions).


The mounted variable contains a placeholder, which the proxy substitutes in the HTTPS `Authorization` header. Keep non-sensitive settings in `env_vars` / `envVars`. Neither allowlist restricts GitHub API actions or charges; restrict the token's permissions at GitHub. Secrets do not replace credentials used by SSH or local signing.

## Outbound proxy

Create a sandbox with an outbound proxy.

An outbound proxy sends a sandbox's HTTP(S) egress through a proxy you control. You can set the `outboundProxyUrl` parameter when creating a sandbox to specify the upstream proxy URL Daytona should chain to. Daytona routes matching traffic through its egress proxy to that upstream instead of dialing destinations directly.

1. Daytona stores the proxy URL on the sandbox (encrypted at rest) and sets **`HTTP_PROXY`** (and **`HTTPS_PROXY`**) inside the sandbox.
2. HTTP(S) clients that respect those variables send traffic through Daytona's egress proxy, which chains to your upstream.
3. Clients that do not respect **`HTTP_PROXY`** are not sent to your upstream proxy by these variables. To limit the destinations they can reach, also set a [**`domainAllowList`**](#domain-allow-list-format).

Platform telemetry to the Daytona-managed collector is not routed through your outbound proxy.

The URL may use `http` or `https` and may include credentials in the userinfo, for example `http://user:pass@proxy.example.com:3128`. Implement [domain allow listing](#domain-allow-list-format) on your own proxy to control which destinations the sandbox can reach.

Credentials in `outboundProxyUrl` authenticate the upstream proxy connection, not requests to the destination service. Sandbox Secrets do not resolve names or placeholders in that URL. Supply proxy credentials from your trusted application's credential store. Single-sandbox reads return the credential-bearing URL; avoid logging it or the response body.

| **Constraint** | **Value**                                                                    |
| -------------- | ---------------------------------------------------------------------------- |
| Schemes        | **`http`**, **`https`**                                                      |
| Max length     | **`2048`** characters                                                        |
| Host           | Must not be **`localhost`** or a private, loopback, or link-local IP literal |

```go
package main

import (
	"context"
	"log"

	"github.com/daytona/clients/sdk-go/pkg/daytona"
	"github.com/daytona/clients/sdk-go/pkg/types"
)

func main() {
	client, err := daytona.NewClient()
	if err != nil {
		log.Fatal(err)
	}
	ctx := context.Background()

	proxyURL := "http://user:pass@proxy.example.com:3128"
	_, err = client.Create(ctx, types.SnapshotParams{
		SandboxBaseParams: types.SandboxBaseParams{
			OutboundProxyUrl: &proxyURL,
		},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

## Network allow list format

The network allow list is a comma-separated list of IPv4 CIDR blocks. When a CIDR allow list is set, outbound traffic is limited to the listed ranges. Other destinations are blocked, including [essential services](#essential-services) whose resolved addresses are not covered by the list.

- **IPv4 only**: hostnames, domains, and IPv6 are not supported
- **CIDR required**: every entry must include a `/` prefix length integer in the range `0` to `32` (inclusive), for example: `/32`
- **CIDR format**: use standard CIDR notation (`A.B.C.D/N`). Do not include extra `/` segments
- **Max 10 entries**: the list cannot contain more than 10 comma-separated items
- **Whitespace is ignored**: entries are trimmed, so spaces around commas are ok

Examples:

- **Single IP**: `208.80.154.232/32` (Wikipedia)
- **Subnet**: `192.168.1.0/24` (Private network)
- **Multiple networks**: `208.80.154.232/32,199.16.156.103/32,10.0.0.0/8`

## Domain allow list format

The domain allow list is a comma-separated list of DNS domains. When a domain allow list is set, outbound traffic is limited to the listed domains. Other external domains are blocked, including [essential services](#essential-services) that are not on the list.

- **Domains only**: use hostnames such as `example.com` or `api.openai.com`. Do not include protocols, paths, ports, or query strings
- **Wildcards supported**: prefix a domain with `*.` to allow the base domain and its subdomains, for example `*.daytona.io`
- **Max 100 entries**: the list cannot contain more than 100 comma-separated items
- **Whitespace is ignored**: entries are trimmed, so spaces around commas are ok
- **Clear on update**: send `domainAllowList` as an empty string when updating network settings to clear a stored domain allow list
- **No essential-services bypass**: GitHub, npm, PyPI, model providers, and other [essential services](#essential-services) are not auto-allowed. Add each domain you need.

Examples:

- **Single domain**: `example.com`
- **Wildcard domain**: `*.daytona.io`
- **Multiple domains**: `example.com,*.daytona.io,api.openai.com`

### HTTPS traffic

Daytona enforces the domain allow list on HTTPS traffic by the host name each request is sent to. In sandboxes created with a domain allow list, Daytona's egress proxy terminates TLS for allowed hosts and re-encrypts the connection with a certificate issued by a Daytona certificate authority (CA).

Daytona mounts a CA bundle at `/etc/daytona/netleash/ca.crt` that contains the Daytona CA and the standard public root CAs. When the sandbox starts, Daytona adds the Daytona CA to the sandbox's system CA bundle and points `SSL_CERT_FILE`, `NODE_EXTRA_CA_CERTS`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `GIT_SSL_CAINFO`, and `DENO_CERT` at the mounted bundle. Clients that ship their own CA bundle or pin server certificates do not trust the Daytona CA by default. Add the Daytona CA from `/etc/daytona/netleash/ca.crt` to their trust store to reach allowed hosts over HTTPS.

These paths apply to Daytona v0 sandboxes. Daytona v2 Linux sandboxes store the proxy CA at `/etc/rlp/ca.pem` and the system root bundle with the proxy CA appended at `/etc/rlp/ca-bundle.pem`. See [certificate trust](https://www.daytona.com/docs/secrets#certificate-trust) in the Daytona v2 documentation.

## Test network access

To test network connectivity from your sandbox:

```bash
# Test HTTP connectivity to allowed addresses
curl -I https://208.80.154.232

# Test HTTP connectivity to allowed domains
curl -I https://example.com

# Package managers reach registries only when those hosts are allowed
# (default tier policy includes essential services; a sandbox allow list does not)
apt update  # For Ubuntu/Debian
npm ping    # For Node.js
pip install --dry-run requests  # For Python
```

## Security benefits

Network limits provide several security advantages:

- **Reduces exfiltration destinations** by restricting outbound connections; allowed services can still receive sandbox data
- **Reduces attack surface** by limiting external connections
- **Complies with security policies** for development environments
- **Enables fine-grained control** over network access
> **Caution:**
> Enabling unrestricted network access may pose security risks when executing untrusted code. It is recommended to allow only the network addresses or domains you need, or block all network access. Test network connectivity before starting critical development work and consider upgrading your tier if you need access to many external services.

## Essential services

Essential services are package registries, git hosts, model providers, and related hosts that remain reachable under the default tier-based network policy on all tiers.

They do not apply when a sandbox has a custom `networkAllowList`, `domainAllowList`, or `networkBlockAll` on Tier 3 or Tier 4. In those modes, only the destinations you configure are allowed (or none). To keep an essential service reachable under an allow list, include its domains or CIDRs in that list.

The live list is maintained in the [daytonaio/sandbox-network-whitelist](https://github.com/daytonaio/sandbox-network-whitelist) repository. Shared hosting domains where anyone can deploy a service are not included. To reach a host on one of these domains, request that the exact host be added to the list. On Tier 3 and Tier 4, the host is reachable under the default policy, or you can add it to a [**`domainAllowList`**](#domain-allow-list-format).

### NPM registry and package managers

| **Service**   | **Domains**                                                                                                                                    |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| NPM Registry  | **`registry.npmjs.org`**, **`registry.npmjs.com`**, **`nodejs.org`**, **`nodesource.com`**, **`deb.nodesource.com`**, **`npm.pkg.github.com`** |
| Yarn Packages | **`yarnpkg.com`**, **`*.yarnpkg.com`**, **`yarn.npmjs.org`**, **`yarnpkg.netlify.com`**                                                        |
| Bun           | **`bun.sh`**, **`*.bun.sh`**                                                                                                                   |

### Nix package manager

| **Service** | **Domains**                                                               |
| ----------- | ------------------------------------------------------------------------- |
| Nix         | **`cache.nixos.org`**, **`channels.nixos.org`**, **`releases.nixos.org`** |

### Git hosting and version control

| **Service**  | **Domains**                                                                                                                                                                           |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GitHub       | **`github.com`**, **`*.github.com`**, **`*.githubusercontent.com`**, **`gh.io`**, **`ghcr.io`**                                                                                       |
| GitLab       | **`gitlab.com`**, **`*.gitlab.com`**                                                                                                                                                  |
| Bitbucket    | **`bitbucket.org`**                                                                                                                                                                   |
| Code Storage | **`code.storage`**, **`*.code.storage`**                                                                                                                                              |
| Azure DevOps | **`dev.azure.com`**, **`*.dev.azure.com`**, **`login.microsoftonline.com`**, **`visualstudio.com`**, **`*.visualstudio.com`**, **`ssh.dev.azure.com`**, **`vs-ssh.visualstudio.com`** |

### Python package managers

| **Service** | **Domains**                                                                                                                      |
| ----------- | -------------------------------------------------------------------------------------------------------------------------------- |
| PyPI        | **`pypi.org`**, **`pypi.python.org`**, **`files.pythonhosted.org`**, **`bootstrap.pypa.io`**, **`astral.sh`**, **`*.astral.sh`** |
| Conda       | **`repo.anaconda.com`**                                                                                                          |

### Rust package manager and toolchain

| **Service** | **Domains**                                                                                                                                              |
| ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Rust        | **`crates.io`**, **`static.crates.io`**, **`index.crates.io`**, **`static.rust-lang.org`**, **`rustup.rs`**, **`sh.rustup.rs`**, **`doc.rust-lang.org`** |

### Go module proxy and toolchain

| **Service** | **Domains**                                                                                                              |
| ----------- | ------------------------------------------------------------------------------------------------------------------------ |
| Go          | **`proxy.golang.org`**, **`sum.golang.org`**, **`index.golang.org`**, **`go.dev`**, **`golang.org`**, **`*.golang.org`** |

### C/C++ build tools

| **Service** | **Domains**     |
| ----------- | --------------- |
| CMake       | **`cmake.org`** |

### Composer packages

| **Service** | **Domains**                                                     |
| ----------- | --------------------------------------------------------------- |
| Composer    | **`packagist.org`**, **`*.packagist.org`**, **`packagist.com`** |

### NuGet packages

| **Service** | **Domains**                        |
| ----------- | ---------------------------------- |
| NuGet       | **`nuget.org`**, **`*.nuget.org`** |

### Elixir/Erlang packages

| **Service** | **Domains**                  |
| ----------- | ---------------------------- |
| Hex         | **`hex.pm`**, **`*.hex.pm`** |

### Ruby packages

| **Service** | **Domains**                              |
| ----------- | ---------------------------------------- |
| RubyGems    | **`rubygems.org`**, **`*.rubygems.org`** |

### Ubuntu/Debian package repositories

| **Service**  | **Domains**                                         |
| ------------ | --------------------------------------------------- |
| Ubuntu Repos | **`*.ubuntu.com`**                                  |
| Debian Repos | **`*.debian.org`**, **`cdn-fastly.deb.debian.org`** |

### CDN and content delivery

| **Service**     | **Domains**                                                                                                                               |
| --------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| CDN Services    | **`fastly.com`**, **`cloudflare.com`**, **`gateway.ai.cloudflare.com`**, **`r2.cloudflarestorage.com`**, **`*.r2.cloudflarestorage.com`** |
| JavaScript CDNs | **`unpkg.com`**, **`jsdelivr.net`**                                                                                                       |

### AI/ML services

| **Service**       | **Domains**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Anthropic         | **`*.anthropic.com`**, **`claude.ai`**, **`*.claude.ai`**, **`platform.claude.com`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| OpenAI            | **`openai.com`**, **`*.openai.com`**, **`chatgpt.com`**, **`*.chatgpt.com`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Google AI         | **`generativelanguage.googleapis.com`**, **`gemini.google.com`**, **`aistudio.google.com`**, **`ai.google.dev`**, **`models.dev`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| Perplexity        | **`api.perplexity.ai`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| DeepSeek          | **`api.deepseek.com`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Cerebras          | **`api.cerebras.ai`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Groq              | **`api.groq.com`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| Expo              | **`api.expo.dev`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| OpenRouter        | **`openrouter.ai`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Qwen              | **`chat.qwen.ai`**, **`dashscope.aliyuncs.com`**, **`dashscope-intl.aliyuncs.com`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Cursor            | **`cursor.com`**, **`*.cursor.com`**, **`*.cursor.sh`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| OpenCode          | **`opencode.ai`**, **`*.opencode.ai`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| GitHub Copilot    | **`githubcopilot.com`**, **`*.githubcopilot.com`**, **`*.individual.githubcopilot.com`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| Aider             | **`aider.chat`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Hugging Face      | **`huggingface.co`**, **`*.huggingface.co`**, **`hf.co`**, **`*.hf.co`**, **`*.xethub.hf.co`**, **`*.cdn.hf.co`**, **`*.aws.cdn.hf.co`**, **`*.gcp.cdn.hf.co`**                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| Other AI Services | **`api.letta.com`**, **`api.fireworks.ai`**, **`api.tensorx.ai`**, **`open.bigmodel.cn`**, **`*.z.ai`**, **`*.moonshot.ai`**, **`*.minimax.io`**, **`*.kimi.com`**, **`ai-gateway.vercel.sh`**, **`api.elevenlabs.io`**, **`api.featherless.ai`**, **`ampcode.com`**, **`*.ampcode.com`**, **`*.openai.azure.com`**, **`*.services.ai.azure.com`**, **`trynia.ai`**, **`*.trynia.ai`**, **`api.x.ai`**, **`zenmux.ai`**, **`aihubmix.com`**, **`api.aihubmix.com`**, **`*.devin.ai`**, **`*.codeium.com`**, **`you.com`**, **`*.you.com`**, **`ydc-index.io`**, **`*.ydc-index.io`**, **`exa.ai`**, **`*.exa.ai`** |

### Docker registries and container services

| **Service**                  | **Domains**                                            |
| ---------------------------- | ------------------------------------------------------ |
| Docker Registries            | **`docker.io`**, **`*.docker.io`**, **`*.docker.com`** |
| Microsoft Container Registry | **`mcr.microsoft.com`**                                |
| Kubernetes Registry          | **`registry.k8s.io`**                                  |
| Google Container Registry    | **`gcr.io`**, **`*.gcr.io`**, **`*.pkg.dev`**          |
| Quay                         | **`quay.io`**, **`quay-registry.s3.amazonaws.com`**    |
| AWS ECR                      | **`public.ecr.aws`**, **`*.ecr.aws`**                  |

### Maven repositories

| **Service** | **Domains**                                        |
| ----------- | -------------------------------------------------- |
| Maven Repos | **`repo1.maven.org`**, **`repo.maven.apache.org`** |

### Google Fonts

| **Service**  | **Domains**                                         |
| ------------ | --------------------------------------------------- |
| Google Fonts | **`fonts.googleapis.com`**, **`fonts.gstatic.com`** |

### AWS endpoints

| **Region**   | **Domains**                                                                                                                                                                                                                                                                     |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| US East      | **`*.us-east-1.amazonaws.com`**, **`*.us-east-2.amazonaws.com`**                                                                                                                                                                                                                |
| US West      | **`*.us-west-1.amazonaws.com`**, **`*.us-west-2.amazonaws.com`**                                                                                                                                                                                                                |
| EU           | **`*.eu-central-1.amazonaws.com`**, **`*.eu-central-2.amazonaws.com`**, **`*.eu-north-1.amazonaws.com`**, **`*.eu-south-1.amazonaws.com`**, **`*.eu-south-2.amazonaws.com`**, **`*.eu-west-1.amazonaws.com`**, **`*.eu-west-2.amazonaws.com`**, **`*.eu-west-3.amazonaws.com`** |
| Asia Pacific | **`*.ap-south-1.amazonaws.com`**                                                                                                                                                                                                                                                |

### Google Cloud

| **Service**             | **Domains**                                                                                            |
| ----------------------- | ------------------------------------------------------------------------------------------------------ |
| Google Cloud Platform   | **`accounts.google.com`**, **`*.googleapis.com`**, **`*.storage.googleapis.com`**, **`*.gstatic.com`** |
| Google Downloads        | **`dl.google.com`**                                                                                    |
| Google Package Registry | **`packages.cloud.google.com`**                                                                        |

### Cloud storage

| **Service**        | **Domains**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Azure Blob Storage | **`*.blob.core.windows.net`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Box                | **`api.box.com`**, **`app.box.com`**, **`*.app.box.com`**, **`upload.box.com`**, **`account.box.com`**, **`*.ent.box.com`**, **`*.boxcloud.com`**                                                                                                                                                                                                                                                                                                                                                                                              |
| Mountpoint for S3  | **`s3.amazonaws.com`**, **`*.s3.amazonaws.com`**, **`*.s3.us-east-1.amazonaws.com`**, **`*.s3.us-east-2.amazonaws.com`**, **`*.s3.us-west-1.amazonaws.com`**, **`*.s3.us-west-2.amazonaws.com`**, **`*.s3.eu-central-1.amazonaws.com`**, **`*.s3.eu-central-2.amazonaws.com`**, **`*.s3.eu-north-1.amazonaws.com`**, **`*.s3.eu-south-1.amazonaws.com`**, **`*.s3.eu-south-2.amazonaws.com`**, **`*.s3.eu-west-1.amazonaws.com`**, **`*.s3.eu-west-2.amazonaws.com`**, **`*.s3.eu-west-3.amazonaws.com`**, **`*.s3.ap-south-1.amazonaws.com`** |
| Tigris             | **`t3.storage.dev`**, **`*.t3.storage.dev`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| drive9             | **`drive9.ai`**, **`*.drive9.ai`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| TiDB Cloud         | **`*.tidbcloud.com`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| Archil             | **`archil.com`**, **`*.archil.com`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| rclone             | **`rclone.org`**, **`downloads.rclone.org`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Microsoft Packages | **`packages.microsoft.com`**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |

### Daytona

| **Service** | **Domains**          |
| ----------- | -------------------- |
| Daytona     | **`app.daytona.io`** |

### Developer tools and services

| **Service** | **Domains**                                                                                                                                                                                     |
| ----------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Convex      | **`convex.dev`**, **`*.convex.dev`**, **`*.convex.cloud`**, **`*.convex.site`**                                                                                                                 |
| Heroku      | **`herokuapp.com`**, **`*.herokuapp.com`**                                                                                                                                                      |
| Vercel      | **`vercel.com`**, **`*.vercel.com`**                                                                                                                                                            |
| Supabase    | **`supabase.com`**, **`*.supabase.com`**, **`supabase.co`**, **`*.supabase.co`**, **`*.storage.supabase.co`**                                                                                   |
| Neon        | **`console.neon.tech`**, **`*.aws.neon.tech`**, **`neon.com`**, **`*.neon.com`**, **`*.neon.tech`**                                                                                             |
| Clerk       | **`clerk.com`**, **`*.clerk.com`**, **`clerk.dev`**, **`*.clerk.dev`**, **`accounts.dev`**, **`*.accounts.dev`**, **`clerk.accounts.dev`**, **`*.clerk.accounts.dev`**                          |
| WorkOS      | **`workos.com`**, **`*.workos.com`**, **`authkit.app`**, **`*.authkit.app`**                                                                                                                    |
| Inngest     | **`inngest.com`**, **`*.inngest.com`**                                                                                                                                                          |
| PostHog     | **`posthog.com`**, **`*.posthog.com`**                                                                                                                                                          |
| Sentry      | **`sentry.io`**, **`*.sentry.io`**, **`sentry-cdn.com`**, **`*.sentry-cdn.com`**                                                                                                                |
| Linear      | **`linear.app`**, **`*.linear.app`**                                                                                                                                                            |
| Figma       | **`figma.com`**, **`*.figma.com`**                                                                                                                                                              |
| ClickUp     | **`clickup.com`**, **`*.clickup.com`**                                                                                                                                                          |
| Atlassian   | **`acli.atlassian.com`**                                                                                                                                                                        |
| Railway     | **`railway.app`**, **`*.railway.app`**, **`railway.com`**, **`*.railway.com`**                                                                                                                  |
| Autumn      | **`api.useautumn.com`**                                                                                                                                                                         |
| Playwright  | **`playwright.dev`**, **`cdn.playwright.dev`**                                                                                                                                                  |
| Doppler     | **`doppler.com`**, **`*.doppler.com`**                                                                                                                                                          |
| Infisical   | **`infisical.com`**, **`*.infisical.com`**                                                                                                                                                      |
| Auth0       | **`auth0.com`**, **`*.auth0.com`**                                                                                                                                                              |
| Sanity      | **`*.sanity.io`**, **`*.sanity.work`**, **`sanity.io`**, **`sanity.work`**                                                                                                                      |
| Shopify     | **`shopify.com`**, **`*.shopify.com`**, **`*.myshopify.com`**, **`*.shopify.dev`**, **`*.shopifycdn.com`**                                                                                      |
| Mesa        | **`mesa.dev`**, **`*.mesa.dev`**                                                                                                                                                                |
| Buildkite   | **`buildkite.com`**, **`*.buildkite.com`**                                                                                                                                                      |
| Shortcut    | **`api.app.shortcut.com`**, **`app.shortcut.com`**                                                                                                                                              |
| USAspending | **`api.usaspending.gov`**, **`files.usaspending.gov`**                                                                                                                                          |
| Logo Dev    | **`img.logo.dev`**, **`logo.dev`**                                                                                                                                                              |
| Kiro        | **`*.kiro.dev`**, **`*.us-east-1.kiro.dev`**, **`prod.download.cli.kiro.dev`**                                                                                                                  |
| Browserbase | **`browserbase.com`**, **`*.browserbase.com`**, **`connect.usw2.browserbase.com`**, **`connect.use1.browserbase.com`**, **`connect.euc1.browserbase.com`**, **`connect.apse1.browserbase.com`** |
| Omnara      | **`omnara.com`**, **`*.omnara.com`**                                                                                                                                                            |

### Messaging services

| **Service** | **Domains**                                  |
| ----------- | -------------------------------------------- |
| Telegram    | **`api.telegram.org`**                       |
| WhatsApp    | **`web.whatsapp.com`**, **`*.whatsapp.net`** |

### LLM observability

| **Service** | **Domains**                                                            |
| ----------- | ---------------------------------------------------------------------- |
| Langfuse    | **`*.langfuse.com`**, **`*.cloud.langfuse.com`**                       |
| LangSmith   | **`api.smith.langchain.com`**                                          |
| Arize       | **`app.arize.com`**, **`otlp.arize.com`**, **`app.phoenix.arize.com`** |

### Scientific and ML downloads

| **Service** | **Domains**                            |
| ----------- | -------------------------------------- |
| PyTorch     | **`pytorch.org`**, **`*.pytorch.org`** |
| POV-Ray     | **`povray.org`**, **`*.povray.org`**   |
| RCSB        | **`rcsb.org`**, **`*.rcsb.org`**       |
| PubChem     | **`pubchem.ncbi.nlm.nih.gov`**         |
| FPBase      | **`fpbase.org`**, **`*.fpbase.org`**   |

## See Also
- [Python SDK - network-limits](../python-sdk/network-limits.md)
- [TypeScript SDK - network-limits](../typescript-sdk/network-limits.md)
- [Java SDK - network-limits](../java-sdk/network-limits.md)
