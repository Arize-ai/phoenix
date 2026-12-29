# Linux Sandboxes (Python SDK)

Isolated Linux virtual machines for autonomous agents.

Linux sandboxes are **Linux virtual machines (VMs)** that each run their own Linux kernel, with their own files and a fixed share of the hardware of their host. They let an agent or a program run untrusted Linux code isolated from the host and from other sandboxes.

Daytona runs each Linux sandbox as a virtual machine of its own on a host that it shares with other sandboxes. Code inside it sees a Linux operating system and nothing of the host or other sandboxes. Each sandbox belongs to one project of its organization.

Use Linux sandboxes to run code from agents and users in isolation from your infrastructure and from each other, or as development environments. For software that needs macOS or Xcode, use [macOS sandboxes](./macos-sandboxes.md) instead.

## Use cases

Sandboxes are used wherever code must run in a real environment, but you cannot trust the code or you cannot afford for it to affect anything else. Use Linux sandboxes when the software, build, or task requires Linux.

- **Code execution for AI agents.** An agent writes code, runs it in a sandbox, reads the output, and decides what to do next. The sandbox gives the agent a real shell and filesystem while keeping its actions away from your infrastructure.

- **Coding agents.** An agent clones a repository, installs dependencies, edits files, runs the test suite, and opens a pull request, all inside one sandbox. A filesystem snapshot saves that filesystem as an image, and new sandboxes boot from it with the captured files.

- **Reinforcement learning (RL).** Training runs create very large numbers of identical environments, run one episode in each, score the result, and discard the environment. Fast creation from a shared snapshot keeps the cost of each environment low. A restored sandbox resumes the captured processes and memory instead of booting.

- **Untrusted user code.** Online coding platforms, grading systems, and plugin hosts run code submitted by users without exposing other users or the service. The hardware enforces the boundary between sandboxes.

- **Development environments.** A developer gets a preconfigured machine from an image, connects over SSH or from an editor, and previews web applications through a URL.

## Create a Linux sandbox

Create a Linux sandbox to get a Linux machine of its own for running code. For supported outbound HTTPS credentials, [attach project secrets](./secrets.md#use-a-secret-in-a-sandbox) instead of putting raw keys in its environment or files. Keep the Daytona API key on the trusted host that creates the sandbox.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Click **Create Sandbox**

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()  # [!code highlight] [!code word:create:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `cpu_arch` | Sets the CPU architecture.<br />**Default:** the region's default architecture, or `"amd64"` if the region sets none<br />**Value:** `amd64` or `arm64`<br />**Only with:** cpu_type unset or of the same CPU architecture |
| `cpu_type` | Sets the CPU type and the CPU architecture.<br />**Default:** the region's default CPU type when no CPU architecture is set, otherwise any CPU type of the CPU architecture<br />**Format:** the ID of a [CPU type](./linux-sandboxes/cpu-types.md)<br />**Only with:** cpu_arch unset or set to the CPU architecture of the CPU type |
| `create_timeout_seconds` | Sets how many seconds the sandbox has to be placed and reach running before the create fails.<br />**Default:** `86400` on a deployment that keeps timed-out creates, otherwise `3600`<br />**Minimum:** `1`<br />**Maximum:** `86400`<br />**Value:** `-1` for the maximum |
| `env` | Sets environment variables inside the sandbox.<br />**Format:** names of 1 to 256 letters, digits, and underscores that do not start with a digit, RLP_, or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START, and values of at most 64 KiB |
| `idempotency_key` | Makes a retried create return the same sandbox until the sandbox is deleted.<br />**Default:** a key derived from name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each |
| `lifecycle_policy` | Sets the timeouts of the sandbox. |
| `lifecycle_policy.timeout_seconds` | Sets the wall-clock lifetime of the sandbox in seconds.<br />**Default:** the project's lifecycle default on a sandbox other than macOS, otherwise `300`, lowered to the organization's maximum<br />**Minimum:** `1`<br />**Maximum:** `86400`, unless the organization or its plan sets a different maximum |
| `lifecycle_policy.on_timeout` | Sets the action when the timeout elapses.<br />**Default:** the project's lifecycle default when timeout_seconds is not set on a sandbox other than macOS, otherwise `"delete"`, or `"pause"` for a persistent Linux sandbox and `"stop"` for a persistent Windows or macOS sandbox<br />**Value:** `delete`, or `stop` for a persistent sandbox, and `pause` for a persistent Linux sandbox |
| `lifecycle_policy.idle_expiry_seconds` | Sets the seconds without activity before the idle action fires.<br />**Default:** none, unless the project sets one for a sandbox other than macOS<br />**Minimum:** `60`<br />**Maximum:** `2147483647`<br />**Value:** `DISABLED` for no idle timeout<br />**Only with:** lifecycle_policy.on_idle_timeout |
| `lifecycle_policy.on_idle_timeout` | Sets the action when the idle timeout elapses.<br />**Value:** `delete`, or `stop` for a persistent sandbox, and `pause` for a persistent Linux sandbox<br />**Only with:** lifecycle_policy.idle_expiry_seconds, or an idle timeout of the project |
| `lifecycle_policy.wake_on_request` | Starts or resumes the sandbox when an authenticated toolbox, SSH, or private-preview request arrives.<br />**Default:** the project's lifecycle default for a persistent Linux sandbox, otherwise `False`<br />**Value:** `False`, or `True` for a persistent Linux sandbox |
| `name` | Sets the display name.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb- |
| `network_policy` | Sets the outbound network policy. |
| `network_policy.block_all` | Denies all egress that is not explicitly allowed.<br />**Default:** `True` with allow_domains, otherwise `False` |
| `network_policy.allow_domains` | Allows egress to hostnames and wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** the [domain allow list format](./network-limits.md#domain-allow-list-format)<br />**Only with:** network_policy.block_all unset or `True` |
| `network_policy.allow_cidrs` | Allows egress to IPv4 addresses and CIDR blocks, on any port.<br />**Default:** `[]`<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** the [network allow list format](./network-limits.md#network-allow-list-format)<br />**Only with:** network_policy.block_all `True`, or network_policy.allow_domains |
| `network_policy.outbound_proxy` | Sends web egress through an HTTP or HTTPS forward proxy, with the sandbox ID in the X-Daytona-Sandbox-Id header of each request. |
| `network_policy.outbound_proxy.url` | Sets the address of the forward proxy.<br />**Required**<br />**Format:** an http or https URL with a hostname or a public IP address and an optional port, which defaults to 80 for http and 443 for https, and no credentials, path, query, or fragment |
| `network_policy.outbound_proxy.credentials_secret` | Names the project secret that holds the proxy credentials.<br />**Format:** the name of a [secret](./secrets.md) whose value is username:password<br />**Only with:** an https url, and a secret whose allowed_domains include the proxy host, or are `["*"]` for an IP address host |
| `persistent` | Keeps the disk across stop and start, and the memory across pause and resume.<br />**Default:** `False` |
| `ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping objects with a port from `1` to `65535` and a proto of `tcp` or `udp`, which defaults to `tcp` |
| `region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |
| `resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `resources.cpu` | Sets the guaranteed CPU in cores.<br />**Default:** `0.5`<br />**Minimum:** `0.125`<br />**Maximum:** the CPU limit |
| `resources.memory_mib` | Sets the guaranteed memory in MiB.<br />**Default:** `1024`<br />**Minimum:** `512`<br />**Maximum:** the memory limit |
| `resources.disk_mib` | Sets the guaranteed writable disk in MiB.<br />**Default:** `512`, or `10240` when the CPU or memory guarantee is set<br />**Minimum:** `10240`<br />**Maximum:** the disk limit |
| `resources.cpu_max` | Sets the CPU limit in cores.<br />**Default:** `16`, or the CPU guarantee rounded up to a multiple of `0.5` when that is larger<br />**Minimum:** `0.5`<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Format:** a multiple of `0.5` |
| `resources.memory_max_mib` | Sets the memory limit in MiB.<br />**Default:** the [sandbox limit](./limits.md#sandbox-limits)<br />**Minimum:** `256`, or `512` with resources.memory_mib<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |
| `resources.disk_max_mib` | Sets the writable disk limit in MiB.<br />**Default:** `262144`, or the disk guarantee when that is larger<br />**Minimum:** `512`, or `10240` with resources.disk_mib<br />**Maximum:** the [sandbox limit](./limits.md#sandbox-limits) |
| `secrets` | Attaches project secrets by name at sandbox create.<br />**Maximum:** 64 secrets<br />**Format:** secret names, or objects with a name and an optional env, the environment variable that the secret is injected under, which defaults to the name |
| `spot` | Places the sandbox on discounted, reclaimable capacity.<br />**Default:** `False` |
| `user` | Sets the default OS user inside the sandbox.<br />**Default:** the image's USER, or `"root"` if the image sets none, sets root, sets a numeric user ID, or sets a name outside the format<br />**Format:** a lowercase letter or underscore, followed by up to 31 lowercase letters, digits, underscores, periods, or hyphens |
| `volumes` | Attaches volumes to the sandbox.<br />**Maximum:** 8 volumes |
| `volumes[].volume_id` | Sets the volume to mount.<br />**Required**<br />**Format:** a volume name or ID |
| `volumes[].mount_path` | Sets the path of the mount inside the sandbox.<br />**Required**<br />**Format:** an absolute path without control characters or .., and not / or a path at or under /bin, /boot, /dev, /etc, /lib, /lib32, /lib64, /mnt/scratch, /overlay, /proc, /sbin, /sys, or /usr |
| `volumes[].subpath` | Sets the part of the volume that appears at the mount path: a directory of a disk volume, or a key prefix under the prefix of a bucket volume.<br />**Maximum:** 511 bytes, together with the prefix of a bucket volume<br />**Format:** a relative path with no empty, current-directory, or parent-directory segments |
| `volumes[].read_only` | Mounts the volume without write access.<br />**Default:** `False` |
| `wait_seconds` | Sets how many seconds create waits for the sandbox to start.<br />**Default:** `60`<br />**Value:** `0` for no wait |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `read:secrets` permission when the request attaches secrets or names a secret for the proxy credentials.
> - **Effects:** A request that wakes the sandbox waits until the sandbox runs, and a private-preview request also waits until a program in the sandbox listens on the port. A disk guarantee below the minimum is raised to the minimum, so set only the disk limit to keep the disk smaller.
