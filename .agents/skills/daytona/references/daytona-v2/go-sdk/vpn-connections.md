# VPN Connections (Go SDK)

Connect your sandboxes to private networks.

VPN connections are encrypted links that join a sandbox to a private network over the internet. A sandbox on a virtual private network (VPN) gets an address on that network, so it reaches internal databases and services by their private IP addresses.

Daytona joins a sandbox to a private network through a VPN client that runs as a process inside the sandbox. The sandbox reaches the services of the network, and other devices on the network reach the sandbox. The connection belongs to that one sandbox, not to its project or organization.

Use VPN connections to test applications against services in a private network, or to reach resources behind a corporate firewall. To make a service in a sandbox reachable from the internet without a VPN, use a [preview URL](./preview.md) instead.

> **VPN credentials remain accessible to the client:**
>
> The auth-key and setup-key examples pass raw enrollment credentials to commands inside the sandbox. The OpenVPN examples write private keys into its filesystem. Use browser login when possible, and treat these sandboxes as credential-bearing devices. [Project secrets](./secrets.md#substitution-scope) substitute credentials in supported outbound HTTPS requests; they are not a replacement for VPN private keys or native tunnel authentication. No placeholder compatibility is assumed for the VPN clients below.

## Contents

- [Tailscale](#tailscale)
- [OpenVPN](#openvpn)
- [Netbird](#netbird)

## Tailscale

Tailscale is a VPN service that joins devices into a private network, where each device has its own address and reaches the other devices on the network. It builds on WireGuard: a coordination server hands out the public keys of each device, and devices open encrypted tunnels directly to each other where the network allows it.

### Tailscale browser login

A Tailscale browser login is an interactive authentication flow in which Tailscale generates a unique login URL, and a person visits it in a web browser to authenticate the device. The person signs in with their own account and identity provider, so the device never sees the password.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"regexp"
	"strings"
	"time"

	"go.daytona.com/sdk/v2"
)

// Configuration
const daytonaAPIKey = "YOUR_API_KEY" // Replace with your API key

func run(ctx context.Context, sandbox *daytona.Sandbox, command string, timeout time.Duration) *daytona.ProcessResult {
	res, err := sandbox.Process().Run(ctx, command, &daytona.ExecOptions{Timeout: timeout})
	if err != nil {
		log.Fatal(err)
	}
	return res
}

func succeeded(res *daytona.ProcessResult) bool {
	return res.ExitCode != nil && *res.ExitCode == 0
}

func main() {
	// Connect a Daytona sandbox to a Tailscale network using the Go SDK.
	// Uses interactive login via browser URL (no auth key required).
	ctx := context.Background()
	client, err := daytona.New(daytona.WithAPIKey(daytonaAPIKey))
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	// Create the sandbox
	fmt.Println("Creating sandbox...")
	sandbox, err := client.Create(ctx, "daytona-base", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Sandbox created: %s\n", sandbox.ID())

	// Step 1: Install Tailscale
	fmt.Println("\nInstalling Tailscale (this may take a few minutes)...")
	res := run(ctx, sandbox, "curl -fsSL https://tailscale.com/install.sh | sh", 300*time.Second)
	if !succeeded(res) {
		fmt.Printf("Error installing Tailscale: %s\n", res.Output)
		return
	}
	fmt.Println("Tailscale installed successfully.")

	// Step 2: Start tailscaled daemon in background
	fmt.Println("\nStarting tailscaled daemon...")
	run(ctx, sandbox, "nohup sudo tailscaled > /dev/null 2>&1 &", 10*time.Second)

	// Wait for daemon to initialize
	time.Sleep(3 * time.Second)

	// Step 3: Run tailscale up in background and capture output to a file
	fmt.Println("\nInitiating Tailscale login...")
	run(ctx, sandbox, "sudo tailscale up > /tmp/tailscale-login.txt 2>&1 &", 10*time.Second)

	// Wait for the login URL to be written to the file
	time.Sleep(3 * time.Second)

	// Read the login URL from the output file
	output := run(ctx, sandbox, "cat /tmp/tailscale-login.txt", 10*time.Second).Output
	loginURL := regexp.MustCompile(`https://login\.tailscale\.com/a/[^\s]+`).FindString(output)

	if loginURL != "" {
		fmt.Println("\n" + strings.Repeat("=", 60))
		fmt.Println("To authenticate, visit this URL in your browser:")
		fmt.Printf("\n  %s\n", loginURL)
		fmt.Println("\n" + strings.Repeat("=", 60))
		fmt.Println("\nWaiting for authentication...")

		// Poll for connection status
		const maxWait = 300 // 5 minutes max wait
		const pollInterval = 5
		waited := 0
		connected := false

		for waited < maxWait && !connected {
			time.Sleep(pollInterval * time.Second)
			waited += pollInterval

			status := run(ctx, sandbox, "tailscale status 2>&1", 30*time.Second)

			// Check if we're connected (status shows our machine without login prompt)
			if succeeded(status) && !strings.Contains(strings.ToLower(status.Output), "logged out") {
				// Verify we have an IP assigned
				ip := run(ctx, sandbox, "tailscale ip -4 2>&1", 10*time.Second)
				if succeeded(ip) && strings.TrimSpace(ip.Output) != "" {
					fmt.Println("\nConnected to Tailscale network!")
					fmt.Printf("Tailscale IP: %s\n", strings.TrimSpace(ip.Output))
					connected = true
					break
				}
			}

			fmt.Printf("  Still waiting... (%ds)\n", waited)
		}

		if !connected {
			fmt.Println("\nTimeout waiting for authentication. Please try again.")
			return
		}
	} else {
		// Maybe already connected or different output
		fmt.Printf("Output from tailscale up:\n%s\n", output)

		// Check if already connected
		status := run(ctx, sandbox, "tailscale status", 30*time.Second)
		if succeeded(status) {
			fmt.Println("\nTailscale status:")
			fmt.Println(status.Output)
		}
	}

	// Final status check
	fmt.Println("\nFinal Tailscale status:")
	fmt.Println(run(ctx, sandbox, "tailscale status", 30*time.Second).Output)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `Timeout` | Sets how long Run waits for the command, without stopping the command.<br />**Default:** no limit<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `Run` returns when the shell exits, so a command that ends with `&` and redirects its output leaves its daemon running after `Run` returns. ExitCode is nil when the sandbox does not report it, and a non-zero exit code is not an error, so check ExitCode before reading Output.

### Tailscale auth key

A Tailscale auth key joins a device to a Tailscale network without a browser login. It is a secret made in advance that stands in for a person's login, so whoever holds it can add a device.

1. Go to [Tailscale admin console ↗](https://login.tailscale.com/admin/machines)
2. Click **Add device**
3. Select **Linux server**
4. Click **Generate install script**
5. Copy the auth key from the generated script

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"time"

	"go.daytona.com/sdk/v2"
)

// Configuration
const (
	daytonaAPIKey    = "YOUR_API_KEY"  // Replace with your API key
	tailscaleAuthKey = "YOUR_AUTH_KEY" // Replace with your auth key
)

func run(ctx context.Context, sandbox *daytona.Sandbox, command string, timeout time.Duration) *daytona.ProcessResult {
	res, err := sandbox.Process().Run(ctx, command, &daytona.ExecOptions{Timeout: timeout})
	if err != nil {
		log.Fatal(err)
	}
	return res
}

func succeeded(res *daytona.ProcessResult) bool {
	return res.ExitCode != nil && *res.ExitCode == 0
}

func main() {
	// Connect a Daytona sandbox to a Tailscale network using the Go SDK.
	// Uses auth-key for non-interactive authentication.
	ctx := context.Background()
	client, err := daytona.New(daytona.WithAPIKey(daytonaAPIKey))
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	// Create the sandbox
	fmt.Println("Creating sandbox...")
	sandbox, err := client.Create(ctx, "daytona-base", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Sandbox created: %s\n", sandbox.ID())

	// Step 1: Install Tailscale
	fmt.Println("\nInstalling Tailscale (this may take a few minutes)...")
	res := run(ctx, sandbox, "curl -fsSL https://tailscale.com/install.sh | sh", 300*time.Second)
	if !succeeded(res) {
		fmt.Printf("Error installing Tailscale: %s\n", res.Output)
		return
	}
	fmt.Println("Tailscale installed successfully.")

	// Step 2: Start tailscaled daemon manually (systemd doesn't auto-start in sandboxes)
	fmt.Println("\nStarting tailscaled daemon...")
	run(ctx, sandbox, "nohup sudo tailscaled > /dev/null 2>&1 &", 10*time.Second)

	// Wait for daemon to initialize
	time.Sleep(3 * time.Second)

	// Step 3: Connect with auth key
	fmt.Println("\nConnecting to Tailscale network...")
	res = run(ctx, sandbox, "sudo tailscale up --auth-key="+tailscaleAuthKey, 60*time.Second)
	if !succeeded(res) {
		fmt.Printf("Error connecting: %s\n", res.Output)
		return
	}

	fmt.Println("Connected to Tailscale network.")

	// Verify connection status
	fmt.Println("\nChecking Tailscale status...")
	res = run(ctx, sandbox, "tailscale status", 30*time.Second)
	fmt.Printf("Status:\n%s\n", res.Output)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `Timeout` | Sets how long Run waits for the command, without stopping the command.<br />**Default:** no limit<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `Run` returns when the shell exits, so a command that ends with `&` and redirects its output leaves its daemon running after `Run` returns. ExitCode is nil when the sandbox does not report it, and a non-zero exit code is not an error, so check ExitCode before reading Output.

### Tailscale web terminal

A Tailscale web terminal setup is a manual installation of Tailscale from a shell, one command at a time. Each step shows its output, so a person can follow and customize the setup.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Terminal** tab
4. Run the commands

**CLI:**

```bash
# Install Tailscale using the official installation script
curl -fsSL https://tailscale.com/install.sh | sh

# Install tmux
sudo apt install tmux

# Start the Tailscale daemon in a detached tmux session
tmux new -d -s tailscale 'sudo tailscaled'

# Connect and authenticate your sandbox with the Tailscale network
sudo tailscale up
```

| **Flag** | **Description** |
| --- | --- |
| `-d` | Starts the tmux session detached from the terminal. |
| `-s` | Sets the name of the tmux session. |

> **Notes:**
>
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `sudo tailscale up` prints a login URL of the form `https://login.tailscale.com/a/<id>`, so open it in a browser and sign in.

## OpenVPN

OpenVPN is a VPN protocol and software that uses a client-server model, in which a client connects to an OpenVPN server and joins the network behind it. It carries traffic through a tunnel secured with TLS, and the client and server prove who they are with certificates or keys.

### OpenVPN client configuration file

An OpenVPN client configuration file contains the connection settings and credentials that a client needs to establish a secure connection to an OpenVPN server. A network administrator typically provides it, or the OpenVPN server setup generates it.

**CLI:**

```text
client
proto udp
explicit-exit-notify
remote <YOUR_OPENVPN_SERVER_IP> <YOUR_OPENVPN_SERVER_PORT>
dev tun
resolv-retry infinite
nobind
persist-key
persist-tun
remote-cert-tls server
verify-x509-name <YOUR_OPENVPN_SERVER_NAME> name
auth SHA256
auth-nocache
cipher AES-128-GCM
ignore-unknown-option data-ciphers
data-ciphers AES-128-GCM
ncp-ciphers AES-128-GCM
tls-client
tls-version-min 1.2
tls-cipher TLS-ECDHE-ECDSA-WITH-AES-128-GCM-SHA256
tls-ciphersuites TLS_AES_256_GCM_SHA384:TLS_AES_128_GCM_SHA256:TLS_CHACHA20_POLY1305_SHA256
ignore-unknown-option block-outside-dns
setenv opt block-outside-dns # Prevent Windows 10 DNS leak
verb 3
<ca>
-----BEGIN CERTIFICATE-----
<YOUR_OPENVPN_SERVER_CERTIFICATE>
-----END CERTIFICATE-----
</ca>
<cert>
-----BEGIN CERTIFICATE-----
<YOUR_OPENVPN_CLIENT_CERTIFICATE>
-----END CERTIFICATE-----
</cert>
<key>
-----BEGIN PRIVATE KEY-----
<YOUR_OPENVPN_CLIENT_PRIVATE_KEY>
-----END PRIVATE KEY-----
</key>
<tls-crypt-v2>
-----BEGIN OpenVPN tls-crypt-v2 client key-----
<YOUR_OPENVPN_TLS_CRYPT_V2_CLIENT_KEY>
-----END OpenVPN tls-crypt-v2 client key-----
</tls-crypt-v2>
```

### OpenVPN client configuration

An OpenVPN client configuration connection starts the OpenVPN client with a client configuration file, which holds the settings and credentials that the tunnel needs. The client reads the file at startup, then connects to the server the file names and opens an encrypted tunnel to it.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"strings"
	"time"

	"go.daytona.com/sdk/v2"
)

// Configuration
const daytonaAPIKey = "YOUR_API_KEY" // Replace with your API key

// OpenVPN client configuration (paste your .ovpn config here)
const openvpnConfig = `
`

func run(ctx context.Context, sandbox *daytona.Sandbox, command string, timeout time.Duration) *daytona.ProcessResult {
	res, err := sandbox.Process().Run(ctx, command, &daytona.ExecOptions{Timeout: timeout})
	if err != nil {
		log.Fatal(err)
	}
	return res
}

func succeeded(res *daytona.ProcessResult) bool {
	return res.ExitCode != nil && *res.ExitCode == 0
}

func main() {
	// Connect a Daytona sandbox to an OpenVPN network using the Go SDK.
	ctx := context.Background()
	client, err := daytona.New(daytona.WithAPIKey(daytonaAPIKey))
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	// Create the sandbox
	fmt.Println("Creating sandbox...")
	sandbox, err := client.Create(ctx, "daytona-base", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Sandbox created: %s\n", sandbox.ID())

	// Step 1: Install OpenVPN
	fmt.Println("\nInstalling OpenVPN...")
	res := run(ctx, sandbox, "sudo apt update && sudo apt install -y openvpn", 120*time.Second)
	if !succeeded(res) {
		fmt.Printf("Error installing OpenVPN: %s\n", res.Output)
		return
	}
	fmt.Println("OpenVPN installed successfully.")

	// Step 2: Write the OpenVPN config file
	fmt.Println("\nWriting OpenVPN configuration...")
	// Use heredoc to write the config file
	run(ctx, sandbox, "cat << 'OVPNEOF' > /tmp/client.ovpn\n"+strings.TrimSpace(openvpnConfig)+"\nOVPNEOF", 30*time.Second)
	fmt.Println("Configuration written to /tmp/client.ovpn")

	// Step 3: Start OpenVPN in background
	fmt.Println("\nStarting OpenVPN tunnel...")
	run(ctx, sandbox, "nohup sudo openvpn /tmp/client.ovpn > /tmp/openvpn.log 2>&1 &", 10*time.Second)

	// Wait for connection to establish
	fmt.Println("Waiting for VPN connection to establish...")
	time.Sleep(10 * time.Second)

	// Step 4: Verify connection
	fmt.Println("\nVerifying OpenVPN connection...")

	// Check if tun interface exists
	res = run(ctx, sandbox, "ip addr show tun0", 10*time.Second)
	if succeeded(res) {
		fmt.Println("VPN tunnel interface (tun0) is up:")
		fmt.Println(res.Output)
	} else {
		fmt.Println("Warning: tun0 interface not found. Checking OpenVPN logs...")
		logs := run(ctx, sandbox, "cat /tmp/openvpn.log", 10*time.Second)
		fmt.Printf("OpenVPN log:\n%s\n", logs.Output)
		return
	}

	// Get public IP through VPN
	fmt.Println("\nChecking public IP (should be VPN server IP)...")
	res = run(ctx, sandbox, "curl -s ifconfig.me", 30*time.Second)
	if succeeded(res) {
		fmt.Printf("Public IP: %s\n", res.Output)
	} else {
		fmt.Printf("Could not determine public IP: %s\n", res.Output)
	}

	fmt.Println("\nOpenVPN connection established successfully.")
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `Timeout` | Sets how long Run waits for the command, without stopping the command.<br />**Default:** no limit<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `Run` returns when the shell exits, so a command that ends with `&` and redirects its output leaves its daemon running after `Run` returns. ExitCode is nil when the sandbox does not report it, and a non-zero exit code is not an error, so check ExitCode before reading Output.

### OpenVPN web terminal

An OpenVPN web terminal setup installs OpenVPN by hand, one command at a time. Each command prints its output, so a person can check the result before running the next one.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Terminal** tab
4. Run the commands

**CLI:**

```bash
# Install OpenVPN and tmux
sudo apt update && sudo apt install -y openvpn tmux

# Create the OpenVPN client configuration file for your Daytona sandbox
sudo nano client.ovpn

# Start the OpenVPN tunnel in a background tmux session
tmux new -d -s openvpn 'sudo openvpn client.ovpn'

# Verify the OpenVPN connection
curl ifconfig.me
```

| **Flag** | **Description** |
| --- | --- |
| `-d` | Starts the tmux session detached from the terminal. |
| `-s` | Sets the name of the tmux session. |

> **Notes:**
>
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `sudo nano client.ovpn` opens an editor, so paste the [client configuration file](#openvpn-client-configuration-file), save with `Ctrl+O` and `Enter`, and exit with `Ctrl+X`.

## Netbird

Netbird is a VPN service that joins devices into a private network, where each device has its own address and reaches the other devices on the network. It builds on WireGuard: a management service shares keys and access rules, and devices connect over direct encrypted tunnels.

### Netbird setup key

A Netbird setup key joins a device to a Netbird network without a browser login. It is a secret made in advance that stands in for a person's login, so whoever holds it can register a device.

1. Go to [Netbird dashboard ↗](https://app.netbird.io/)
2. Click **Setup Keys**
3. Click **Create Setup Key**
4. Enter the name
5. Click **Create Setup Key**
6. Copy the setup key

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"strings"
	"time"

	"go.daytona.com/sdk/v2"
)

// Configuration
const (
	daytonaAPIKey   = "YOUR_API_KEY"
	netbirdSetupKey = "YOUR_SETUP_KEY"
)

func run(ctx context.Context, sandbox *daytona.Sandbox, command string, timeout time.Duration) *daytona.ProcessResult {
	res, err := sandbox.Process().Run(ctx, command, &daytona.ExecOptions{Timeout: timeout})
	if err != nil {
		log.Fatal(err)
	}
	return res
}

func succeeded(res *daytona.ProcessResult) bool {
	return res.ExitCode != nil && *res.ExitCode == 0
}

func main() {
	// Connect a Daytona sandbox to a NetBird network using the Go SDK.
	// Uses the official NetBird install script and a Setup Key for non-interactive auth.
	// See: https://docs.netbird.io/manage/peers/access-infrastructure/setup-keys-add-servers-to-network
	ctx := context.Background()
	client, err := daytona.New(daytona.WithAPIKey(daytonaAPIKey))
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	// Create the sandbox
	fmt.Println("Creating sandbox...")
	sandbox, err := client.Create(ctx, "daytona-base", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Sandbox created: %s\n", sandbox.ID())

	// Install NetBird via the official install script
	fmt.Println("\nInstalling NetBird via the official install script...")
	installCmd := strings.Join([]string{
		"sudo rm -f /etc/apt/sources.list.d/yarn.list",
		"curl -fsSL https://pkgs.netbird.io/install.sh | sudo sh",
	}, " && ")
	res := run(ctx, sandbox, installCmd, 300*time.Second)
	if !succeeded(res) {
		fmt.Printf("Error installing NetBird: %s\n", res.Output)
		return
	}
	fmt.Println("NetBird installed successfully.")

	// Connect to the NetBird network using the setup key
	fmt.Println("\nConnecting to NetBird network with setup key...")
	res = run(ctx, sandbox, "sudo netbird up --setup-key "+netbirdSetupKey, 120*time.Second)
	if !succeeded(res) {
		fmt.Printf("Error running 'netbird up': %s\n", res.Output)
		return
	}
	fmt.Println(res.Output)

	// Final status check
	fmt.Println("\nFinal NetBird status:")
	fmt.Println(run(ctx, sandbox, "netbird status", 30*time.Second).Output)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `Timeout` | Sets how long Run waits for the command, without stopping the command.<br />**Default:** no limit<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `Run` returns when the shell exits, so a command that ends with `&` and redirects its output leaves its daemon running after `Run` returns. ExitCode is nil when the sandbox does not report it, and a non-zero exit code is not an error, so check ExitCode before reading Output.

### Netbird browser login

A Netbird browser login is an interactive authentication flow in which Netbird generates a unique login URL, and a person visits it in a web browser to authenticate the device. The person signs in through the identity provider of the network, so the password never reaches the device.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"regexp"
	"strings"
	"time"

	"go.daytona.com/sdk/v2"
)

// Configuration
const daytonaAPIKey = "YOUR_API_KEY"

func run(ctx context.Context, sandbox *daytona.Sandbox, command string, timeout time.Duration) *daytona.ProcessResult {
	res, err := sandbox.Process().Run(ctx, command, &daytona.ExecOptions{Timeout: timeout})
	if err != nil {
		log.Fatal(err)
	}
	return res
}

func succeeded(res *daytona.ProcessResult) bool {
	return res.ExitCode != nil && *res.ExitCode == 0
}

func main() {
	// Connect a Daytona sandbox to a NetBird network using the Go SDK.
	// Uses the official NetBird install script and interactive browser login.
	ctx := context.Background()
	client, err := daytona.New(daytona.WithAPIKey(daytonaAPIKey))
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	// Create the sandbox
	fmt.Println("Creating sandbox...")
	sandbox, err := client.Create(ctx, "daytona-base", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Sandbox created: %s\n", sandbox.ID())

	// Remove the broken Yarn list so apt-get update inside the installer succeeds,
	// then run the official NetBird install script. The script adds the NetBird
	// APT repo, imports the signing key, and installs the package.
	fmt.Println("\nInstalling NetBird via the official install script...")
	installCmd := strings.Join([]string{
		"sudo rm -f /etc/apt/sources.list.d/yarn.list",
		"curl -fsSL https://pkgs.netbird.io/install.sh | sudo sh",
	}, " && ")
	res := run(ctx, sandbox, installCmd, 300*time.Second)
	if !succeeded(res) {
		fmt.Printf("Error installing NetBird: %s\n", res.Output)
		return
	}
	fmt.Println("NetBird installed successfully.")

	// Run netbird up in background and capture output to a file
	fmt.Println("\nInitiating NetBird login...")
	run(ctx, sandbox, "sudo netbird up > /tmp/netbird-login.txt 2>&1 &", 10*time.Second)

	// Wait for the login URL to be written to the file
	time.Sleep(5 * time.Second)

	// Read the login URL from the output file
	output := run(ctx, sandbox, "cat /tmp/netbird-login.txt", 10*time.Second).Output
	loginURL := regexp.MustCompile(`https?://[^\s]+`).FindString(output)

	if loginURL != "" {
		fmt.Println("\n" + strings.Repeat("=", 60))
		fmt.Println("To authenticate, visit this URL in your browser:")
		fmt.Printf("\n  %s\n", loginURL)
		fmt.Println("\n" + strings.Repeat("=", 60))
		fmt.Println("\nWaiting for authentication...")

		// Poll for connection status
		const maxWait = 300 // 5 minutes max wait
		const pollInterval = 5
		waited := 0
		connected := false

		for waited < maxWait && !connected {
			time.Sleep(pollInterval * time.Second)
			waited += pollInterval

			status := run(ctx, sandbox, "netbird status 2>&1", 30*time.Second)

			// Check if we're connected
			if succeeded(status) && strings.Contains(strings.ToLower(status.Output), "connected") {
				fmt.Println("\nConnected to NetBird network!")
				fmt.Printf("NetBird status:\n%s\n", status.Output)
				connected = true
				break
			}

			fmt.Printf("  Still waiting... (%ds)\n", waited)
		}

		if !connected {
			fmt.Println("\nTimeout waiting for authentication. Please try again.")
			return
		}
	} else {
		// Maybe already connected or different output
		fmt.Printf("Output from netbird up:\n%s\n", output)

		// Check if already connected
		status := run(ctx, sandbox, "netbird status", 30*time.Second)
		if succeeded(status) {
			fmt.Println("\nNetBird status:")
			fmt.Println(status.Output)
		}
	}

	// Final status check
	fmt.Println("\nFinal NetBird status:")
	fmt.Println(run(ctx, sandbox, "netbird status", 30*time.Second).Output)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `Timeout` | Sets how long Run waits for the command, without stopping the command.<br />**Default:** no limit<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `Run` returns when the shell exits, so a command that ends with `&` and redirects its output leaves its daemon running after `Run` returns. ExitCode is nil when the sandbox does not report it, and a non-zero exit code is not an error, so check ExitCode before reading Output.
