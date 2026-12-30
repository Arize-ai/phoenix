# macOS Sandboxes (Go SDK)

Isolated macOS virtual machines for autonomous agents.

macOS sandboxes are **macOS virtual machines (VMs)** that each run their own macOS on dedicated Apple silicon, with their own files and a share of the hardware of their Mac. They let an agent or a person use macOS and Apple developer tools without owning or managing a Mac.

Daytona runs each macOS sandbox as a virtual machine of its own, on a Mac that one organization reserves. Code inside it sees a full macOS with a desktop and a shell, and nothing of the Mac or other sandboxes.

Use macOS sandboxes to build and test software that needs macOS or Apple developer tools. For code that runs on Linux, use [Linux sandboxes](./linux-sandboxes.md) instead. Each new sandbox starts from its image, so a build or a test on one image runs in the same environment every time.

## Use cases

Sandboxes are used wherever code must run in a real environment, but you cannot trust the code or you cannot afford for it to affect anything else. Use macOS sandboxes when the software, build, or task requires macOS or Apple tooling.

- **Build and test Apple apps.** An agent or a CI job builds and tests iOS and macOS apps with Xcode and the iPhone simulator on a clean Mac.

- **Computer-use agents on macOS.** An agent operates macOS applications through screenshots and mouse and keyboard input. Computer use also reads the accessibility tree, acts on controls, and records the screen.

- **Long-lived build machines.** Installed tools and build caches stay between sessions on a persistent sandbox.

- **Remote access over SSH.** A developer or a script connects to the Mac over SSH to run commands and inspect builds.

- **Fleets of Macs.** One request reserves many Macs for parallel builds and tests. Each Mac is a separate reservation with its own ID, period, charge, and renewal.

## Create a macOS sandbox

Create a macOS sandbox to run macOS on a reserved Mac. Creation boots the sandbox from an image and gives it a fixed share of the hardware of its host.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Click **Create Sandbox**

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

	_, err = client.CreateMacOS(ctx, "base-macos", &daytona.CreateMacOSOptions{Region: "us-east-bos-1"}) // [!code highlight] [!code word:client.CreateMacOS:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the macOS image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `AutoRenew` | Turns on [automatic renewal](./macos-sandboxes/reservations.md#automatic-renewal) of the reservation that the create buys.<br />**Default:** the organization's auto-reserve setting<br />**Only with:** Reservation `"new"` |
| `CACertificates` | Adds CA certificates that the processes started in the sandbox and its egress proxy trust for TLS, but not the apps that use the macOS system trust store.<br />**Maximum:** 4 certificates<br />**Format:** PEM-encoded X.509 certificates of at most 16384 characters each |
| `CreateTimeout` | Sets how long the sandbox has to be placed and reach running before the create fails.<br />**Default:** `24*time.Hour` on a deployment that keeps timed-out creates or for an image that the Mac converts first, otherwise `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a pointer to a time.Duration in whole seconds<br />**Value:** `daytona.WaitForever` for the maximum |
| `Env` | Sets environment variables inside the sandbox.<br />**Format:** names of 1 to 256 letters, digits, and underscores that do not start with a digit, RLP_, or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START, and values of at most 64 KiB |
| `IdempotencyKey` | Makes a retried create return the same sandbox and buy no second reservation until the sandbox is deleted.<br />**Default:** a key derived from Name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |
| `Labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each |
| `LifecyclePolicy` | Sets the timeouts of the sandbox. |
| `LifecyclePolicy.Timeout` | Sets the wall-clock lifetime of the sandbox.<br />**Default:** `5*time.Minute`, lowered to the organization's maximum<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`, unless the organization or its plan sets a different maximum<br />**Format:** a time.Duration in whole seconds |
| `LifecyclePolicy.OnTimeout` | Sets the action when the timeout elapses.<br />**Default:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox |
| `LifecyclePolicy.IdleExpiry` | Sets the time without activity before the idle action fires.<br />**Minimum:** `time.Minute`<br />**Maximum:** `2147483647*time.Second`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoTimeout` for no idle timeout |
| `LifecyclePolicy.OnIdleTimeout` | Sets the action when the idle timeout elapses.<br />**Value:** `daytona.LifecycleActionDelete`, or `daytona.LifecycleActionStop` for a persistent sandbox |
| `Model` | Sets the [Mac model](./macos-sandboxes/mac-models.md) of the reservation that the create buys.<br />**Default:** the cheapest available model that fits<br />**Format:** a Mac model ID, in any letter case<br />**Only with:** Reservation `"new"` |
| `Name` | Sets the display name.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb- |
| `NetworkPolicy` | Sets the outbound network policy. |
| `NetworkPolicy.BlockAll` | Denies all egress that is not explicitly allowed.<br />**Default:** `true` with AllowDomains, otherwise `false`<br />**Format:** a pointer to a bool |
| `NetworkPolicy.AllowCIDRs` | Allows egress to IPv4 addresses and CIDR blocks, on any port.<br />**Default:** `nil`<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** the [network allow list format](./network-limits.md#network-allow-list-format) |
| `NetworkPolicy.AllowDomains` | Allows egress to hostnames and wildcard domains.<br />**Maximum:** 128 domains and CIDR blocks combined<br />**Format:** a pointer to a list in the [domain allow list format](./network-limits.md#domain-allow-list-format) |
| `NetworkPolicy.PassthroughDomains` | Relays HTTPS connections on port 443 to allowed domains without [HTTPS interception](./network-limits.md#https-interception).<br />**Default:** `nil`<br />**Format:** entries of AllowDomains<br />**Only with:** AllowDomains |
| `Persistent` | Keeps the disk across stop and start.<br />**Default:** `false`<br />**Format:** a pointer to a bool |
| `Ports` | Forwards inbound ports to the sandbox.<br />**Maximum:** 32 mappings<br />**Format:** PortMapping values with a Port from `1` to `65535` and a Protocol of `"tcp"` or `"udp"`, which defaults to `"tcp"` |
| `Region` | Sets the region.<br />**Default:** the region of the named reservation, otherwise the only region with Macs, otherwise the project's or organization's default region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, or `eu-west-dub-1` |
| `Reservation` | Sets the [reservation](./macos-sandboxes/reservations.md#reserve-a-mac) that the sandbox runs on. A reservation that the create buys stays bought, even when the sandbox fails to start in time.<br />**Default:** any reservation of the organization in the region with room, or one that auto-reserve buys<br />**Format:** a reservation ID<br />**Value:** `new` for a new reservation of the cheapest model that fits |
| `Resources` | Sets the CPU cores, memory, and disk of the sandbox.<br />**Default:** the default resources of the Mac model |
| `Resources.CPU` | Sets the number of CPU cores.<br />**Default:** the default resources of the Mac model<br />**Minimum:** `4`<br />**Maximum:** the cores of the [Mac model](./macos-sandboxes/mac-models.md) |
| `Resources.MemoryMiB` | Sets the memory in MiB.<br />**Default:** the default resources of the Mac model<br />**Minimum:** `4096`<br />**Maximum:** the memory of the [Mac model](./macos-sandboxes/mac-models.md) |
| `Resources.DiskMiB` | Sets the whole guest disk in MiB, macOS included.<br />**Default:** the default resources of the Mac model, or the disk size of a captured image<br />**Minimum:** `81920`<br />**Maximum:** the sandbox disk space of the [Mac model](./macos-sandboxes/mac-models.md) |
| `SecretAttachments` | Attaches project secrets at sandbox create, each with the environment variable it is injected under.<br />**Maximum:** 64 secrets<br />**Format:** SandboxSecretAttachment values with a Name and an optional Env, which uses Name when it is empty<br />**Only with:** no Secrets |
| `Secrets` | Attaches project secrets by name at sandbox create.<br />**Maximum:** 64 secrets<br />**Only with:** no SecretAttachments |
| `Volumes` | Attaches read-write disk volumes to the sandbox.<br />**Maximum:** 8 volumes, or 0 for a persistent sandbox |
| `Volumes[].VolumeID` | Sets the volume to mount.<br />**Required**<br />**Format:** a non-blank volume identifier |
| `Volumes[].MountPath` | Sets the path of the mount inside the sandbox.<br />**Required**<br />**Format:** an absolute path without control characters or .., and not / or a protected system path |
| `Volumes[].Subpath` | Sets the directory of the volume that appears at the mount path.<br />**Maximum:** 511 bytes<br />**Format:** a relative path with no empty, current-directory, or parent-directory segments |
| `Wait` | Sets how long create waits for the sandbox to start.<br />**Default:** `time.Minute`<br />**Format:** a time.Duration in whole seconds<br />**Value:** `daytona.NoWait` for no wait, `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The organization must hold a reservation in the region with room for the sandbox, unless the create buys one with Reservation set to `"new"` or through [auto-reserve](./macos-sandboxes/reservations.md#auto-reserve).
> - **Compatibility:** A create that names a reservation accepts only the create options that the [software](./macos-sandboxes/reservations.md#get-a-reservation) of the reservation lists.
> - **Limits:** A sandbox that is not persistent lasts only until its reservation ends. At that [end](./macos-sandboxes/reservations.md#reservation-end), a persistent sandbox stops and keeps its disk.
