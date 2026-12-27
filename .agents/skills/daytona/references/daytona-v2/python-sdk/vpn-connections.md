# VPN Connections (Python SDK)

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

```python
from daytona import Daytona, DaytonaConfig
import time
import re

# Configuration
DAYTONA_API_KEY = "YOUR_API_KEY" # Replace with your API key

# Initialize the Daytona client
config = DaytonaConfig(api_key=DAYTONA_API_KEY)
daytona = Daytona(config)

def setup_tailscale_vpn_interactive():
    """
    Connect a Daytona sandbox to a Tailscale network using the Python SDK.
    Uses interactive login via browser URL (no auth key required).
    """
    # Create the sandbox
    print("Creating sandbox...")
    sandbox = daytona.v2.create("daytona-base")
    print(f"Sandbox created: {sandbox.id}")

    # Step 1: Install Tailscale
    print("\nInstalling Tailscale (this may take a few minutes)...")
    response = sandbox.process.run(
        "curl -fsSL https://tailscale.com/install.sh | sh",
        timeout=300
    )
    if response.exit_code != 0:
        print(f"Error installing Tailscale: {response.output}")
        return sandbox
    print("Tailscale installed successfully.")

    # Step 2: Start tailscaled daemon in background
    print("\nStarting tailscaled daemon...")
    sandbox.process.run("nohup sudo tailscaled > /dev/null 2>&1 &", timeout=10)

    # Wait for daemon to initialize
    time.sleep(3)

    # Step 3: Run tailscale up in background and capture output to a file
    print("\nInitiating Tailscale login...")
    sandbox.process.run(
        "sudo tailscale up > /tmp/tailscale-login.txt 2>&1 &",
        timeout=10
    )

    # Wait for the login URL to be written to the file
    time.sleep(3)

    # Read the login URL from the output file
    response = sandbox.process.run("cat /tmp/tailscale-login.txt", timeout=10)
    output = response.output
    url_match = re.search(r'https://login\.tailscale\.com/a/[^\s]+', output)

    if url_match:
        login_url = url_match.group(0)
        print(f"\n{'='*60}")
        print("To authenticate, visit this URL in your browser:")
        print(f"\n  {login_url}")
        print(f"\n{'='*60}")
        print("\nWaiting for authentication...")

        # Poll for connection status
        max_wait = 300
        poll_interval = 5
        waited = 0

        while waited < max_wait:
            time.sleep(poll_interval)
            waited += poll_interval

            status_response = sandbox.process.run("tailscale status 2>&1", timeout=30)
            status_output = status_response.output

            # Check if connected
            if status_response.exit_code == 0 and "logged out" not in status_output.lower():
                # Verify IP is assigned
                ip_response = sandbox.process.run("tailscale ip -4 2>&1", timeout=10)
                if ip_response.exit_code == 0 and ip_response.output.strip():
                    print(f"\nConnected to Tailscale network!")
                    print(f"Tailscale IP: {ip_response.output.strip()}")
                    break

            print(f"  Still waiting... ({waited}s)")
        else:
            print("\nTimeout waiting for authentication. Please try again.")
            return sandbox
    else:
        # Already connected or different output
        print(f"Output from tailscale up:\n{output}")

        # Check if already connected
        status_response = sandbox.process.run("tailscale status", timeout=30)
        if status_response.exit_code == 0:
            print("\nTailscale status:")
            print(status_response.output)

    # Final status check
    print("\nFinal Tailscale status:")
    response = sandbox.process.run("tailscale status", timeout=30)
    print(response.output)

    return sandbox

if __name__ == "__main__":
    sandbox = setup_tailscale_vpn_interactive()

```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `timeout` | Sets how many seconds run() waits for the command, without stopping the command.<br />**Default:** no limit<br />**Value:** `0` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `run()` returns when the shell exits, so a command that ends with `&` and redirects its output leaves its daemon running after `run()` returns.

### Tailscale auth key

A Tailscale auth key joins a device to a Tailscale network without a browser login. It is a secret made in advance that stands in for a person's login, so whoever holds it can add a device.

1. Go to [Tailscale admin console ↗](https://login.tailscale.com/admin/machines)
2. Click **Add device**
3. Select **Linux server**
4. Click **Generate install script**
5. Copy the auth key from the generated script

```python
from daytona import Daytona, DaytonaConfig
import time

# Configuration
DAYTONA_API_KEY = "YOUR_API_KEY" # Replace with your API key
TAILSCALE_AUTH_KEY = "YOUR_AUTH_KEY" # Replace with your auth key

# Initialize the Daytona client
config = DaytonaConfig(api_key=DAYTONA_API_KEY)
daytona = Daytona(config)

def setup_tailscale_vpn(auth_key: str):
    """
    Connect a Daytona sandbox to a Tailscale network using the Python SDK.
    Uses auth-key for non-interactive authentication.
    """
    # Create the sandbox
    print("Creating sandbox...")
    sandbox = daytona.v2.create("daytona-base")
    print(f"Sandbox created: {sandbox.id}")

    # Step 1: Install Tailscale
    print("\nInstalling Tailscale (this may take a few minutes)...")
    response = sandbox.process.run(
        "curl -fsSL https://tailscale.com/install.sh | sh",
        timeout=300
    )
    if response.exit_code != 0:
        print(f"Error installing Tailscale: {response.output}")
        return sandbox
    print("Tailscale installed successfully.")

    # Step 2: Start tailscaled daemon manually (systemd doesn't auto-start in sandboxes)
    print("\nStarting tailscaled daemon...")
    sandbox.process.run("nohup sudo tailscaled > /dev/null 2>&1 &", timeout=10)

    # Wait for daemon to initialize
    time.sleep(3)

    # Step 3: Connect with auth key
    print("\nConnecting to Tailscale network...")
    response = sandbox.process.run(
        f"sudo tailscale up --auth-key={auth_key}",
        timeout=60
    )

    if response.exit_code != 0:
        print(f"Error connecting: {response.output}")
        return sandbox

    print("Connected to Tailscale network.")

    # Verify connection status
    print("\nChecking Tailscale status...")
    response = sandbox.process.run("tailscale status", timeout=30)
    print(f"Status:\n{response.output}")

    return sandbox

if __name__ == "__main__":
    sandbox = setup_tailscale_vpn(TAILSCALE_AUTH_KEY)

```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `timeout` | Sets how many seconds run() waits for the command, without stopping the command.<br />**Default:** no limit<br />**Value:** `0` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `run()` returns when the shell exits, so a command that ends with `&` and redirects its output leaves its daemon running after `run()` returns.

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

```python
from daytona import Daytona, DaytonaConfig
import time

# Configuration
DAYTONA_API_KEY = "YOUR_API_KEY" # Replace with your API key

# OpenVPN client configuration (paste your .ovpn config here)
OPENVPN_CONFIG = """
""".strip()

# Initialize the Daytona client
config = DaytonaConfig(api_key=DAYTONA_API_KEY)
daytona = Daytona(config)

def setup_openvpn(ovpn_config: str):
    """
    Connect a Daytona sandbox to an OpenVPN network using the Python SDK.
    """
    # Create the sandbox
    print("Creating sandbox...")
    sandbox = daytona.v2.create("daytona-base")
    print(f"Sandbox created: {sandbox.id}")

    # Step 1: Install OpenVPN
    print("\nInstalling OpenVPN...")
    response = sandbox.process.run(
        "sudo apt update && sudo apt install -y openvpn",
        timeout=120
    )
    if response.exit_code != 0:
        print(f"Error installing OpenVPN: {response.output}")
        return sandbox
    print("OpenVPN installed successfully.")

    # Step 2: Write the OpenVPN config file
    print("\nWriting OpenVPN configuration...")
    sandbox.fs.write_text("/tmp/client.ovpn", ovpn_config)
    print("Configuration written to /tmp/client.ovpn")

    # Step 3: Start OpenVPN in background
    print("\nStarting OpenVPN tunnel...")
    sandbox.process.run(
        "nohup sudo openvpn /tmp/client.ovpn > /tmp/openvpn.log 2>&1 &",
        timeout=10
    )

    # Wait for connection to establish
    print("Waiting for VPN connection to establish...")
    time.sleep(10)

    # Step 4: Verify connection
    print("\nVerifying OpenVPN connection...")

    # Check if tun interface exists
    response = sandbox.process.run("ip addr show tun0", timeout=10)
    if response.exit_code == 0:
        print("VPN tunnel interface (tun0) is up:")
        print(response.output)
    else:
        print("Warning: tun0 interface not found. Checking OpenVPN logs...")
        log_response = sandbox.process.run("cat /tmp/openvpn.log", timeout=10)
        print(f"OpenVPN log:\n{log_response.output}")
        return sandbox

    # Get public IP through VPN
    print("\nChecking public IP (should be VPN server IP)...")
    response = sandbox.process.run("curl -s ifconfig.me", timeout=30)
    if response.exit_code == 0:
        print(f"Public IP: {response.output}")
    else:
        print(f"Could not determine public IP: {response.output}")

    print("\nOpenVPN connection established successfully.")
    return sandbox

if __name__ == "__main__":
    sandbox = setup_openvpn(OPENVPN_CONFIG)
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `timeout` | Sets how many seconds run() waits for the command, without stopping the command.<br />**Default:** no limit<br />**Value:** `0` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `run()` returns when the shell exits, so a command that ends with `&` and redirects its output leaves its daemon running after `run()` returns.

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

```python
from daytona import Daytona, DaytonaConfig

# Configuration
DAYTONA_API_KEY = "YOUR_API_KEY"
NETBIRD_SETUP_KEY = "YOUR_SETUP_KEY"

# Initialize the Daytona client
config = DaytonaConfig(api_key=DAYTONA_API_KEY)
daytona = Daytona(config)

def setup_netbird():
    """
    Connect a Daytona sandbox to a NetBird network using the Python SDK.
    Uses the official NetBird install script and a Setup Key for non-interactive auth.
    See: https://docs.netbird.io/manage/peers/access-infrastructure/setup-keys-add-servers-to-network
    """
    if NETBIRD_SETUP_KEY == "YOUR_SETUP_KEY":
        print("Error: please set NETBIRD_SETUP_KEY to a valid setup key.")
        return None

    # Create the sandbox
    print("Creating sandbox...")
    sandbox = daytona.v2.create("daytona-base")
    print(f"Sandbox created: {sandbox.id}")
    print("\nInstalling NetBird via the official install script...")
    install_cmd = (
        "sudo rm -f /etc/apt/sources.list.d/yarn.list && "
        "curl -fsSL https://pkgs.netbird.io/install.sh | sudo sh"
    )
    response = sandbox.process.run(install_cmd, timeout=300)
    if response.exit_code != 0:
        print(f"Error installing NetBird: {response.output}")
        return sandbox
    print("NetBird installed successfully.")

    # Connect to the NetBird network using the setup key
    print("\nConnecting to NetBird network with setup key...")
    up_cmd = f"sudo netbird up --setup-key {NETBIRD_SETUP_KEY}"
    response = sandbox.process.run(up_cmd, timeout=120)
    if response.exit_code != 0:
        print(f"Error running 'netbird up': {response.output}")
        return sandbox
    print(response.output)

    # Final status check
    print("\nFinal NetBird status:")
    response = sandbox.process.run("netbird status", timeout=30)
    print(response.output)

    return sandbox

if __name__ == "__main__":
    sandbox = setup_netbird()
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `timeout` | Sets how many seconds run() waits for the command, without stopping the command.<br />**Default:** no limit<br />**Value:** `0` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `run()` returns when the shell exits, so a command that ends with `&` and redirects its output leaves its daemon running after `run()` returns.

### Netbird browser login

A Netbird browser login is an interactive authentication flow in which Netbird generates a unique login URL, and a person visits it in a web browser to authenticate the device. The person signs in through the identity provider of the network, so the password never reaches the device.

```python
from daytona import Daytona, DaytonaConfig
import time
import re

# Configuration
DAYTONA_API_KEY = "YOUR_API_KEY"

# Initialize the Daytona client
config = DaytonaConfig(api_key=DAYTONA_API_KEY)
daytona = Daytona(config)

def setup_netbird():
    """
    Connect a Daytona sandbox to a NetBird network using the Python SDK.
    Uses the official NetBird install script and interactive browser login.
    """
    # Create the sandbox
    print("Creating sandbox...")
    sandbox = daytona.v2.create("daytona-base")
    print(f"Sandbox created: {sandbox.id}")
    # Install NetBird via the official install script
    print("\nInstalling NetBird via the official install script...")
    install_cmd = (
        "sudo rm -f /etc/apt/sources.list.d/yarn.list && "
        "curl -fsSL https://pkgs.netbird.io/install.sh | sudo sh"
    )
    response = sandbox.process.run(install_cmd, timeout=300)
    if response.exit_code != 0:
        print(f"Error installing NetBird: {response.output}")
        return sandbox
    print("NetBird installed successfully.")

    # Run netbird up in background and capture output to a file
    print("\nInitiating NetBird login...")
    sandbox.process.run(
        "sudo netbird up > /tmp/netbird-login.txt 2>&1 &",
        timeout=10
    )

    # Wait for the login URL to be written to the file
    time.sleep(5)

    # Read the login URL from the output file
    response = sandbox.process.run("cat /tmp/netbird-login.txt", timeout=10)
    output = response.output
    url_match = re.search(r'https?://[^\s]+', output)

    if url_match:
        login_url = url_match.group(0)
        print(f"\n{'='*60}")
        print("To authenticate, visit this URL in your browser:")
        print(f"\n  {login_url}")
        print(f"\n{'='*60}")
        print("\nWaiting for authentication...")

        # Poll for connection status
        max_wait = 300  # 5 minutes max wait
        poll_interval = 5
        waited = 0

        while waited < max_wait:
            time.sleep(poll_interval)
            waited += poll_interval

            status_response = sandbox.process.run("netbird status 2>&1", timeout=30)
            status_output = status_response.output

            # Check if we're connected
            if status_response.exit_code == 0 and "connected" in status_output.lower():
                print(f"\nConnected to NetBird network!")
                print(f"NetBird status:\n{status_output}")
                break

            print(f"  Still waiting... ({waited}s)")
        else:
            print("\nTimeout waiting for authentication. Please try again.")
            return sandbox
    else:
        # Maybe already connected or different output
        print(f"Output from netbird up:\n{output}")

        # Check if already connected
        status_response = sandbox.process.run("netbird status", timeout=30)
        if status_response.exit_code == 0:
            print("\nNetBird status:")
            print(status_response.output)

    # Final status check
    print("\nFinal NetBird status:")
    response = sandbox.process.run("netbird status", timeout=30)
    print(response.output)

    return sandbox

if __name__ == "__main__":
    sandbox = setup_netbird()
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `timeout` | Sets how many seconds run() waits for the command, without stopping the command.<br />**Default:** no limit<br />**Value:** `0` for no limit |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The VPN connection ends when the sandbox stops, and the VPN client does not start again when the sandbox starts.
> - **Effects:** `run()` returns when the shell exits, so a command that ends with `&` and redirects its output leaves its daemon running after `run()` returns.
