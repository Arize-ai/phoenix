# SSH (Go SDK)

Access your sandboxes over SSH with a sandbox access token or a project API key.

SSH access is encrypted access to a sandbox over the SSH (Secure Shell) network protocol. Local tools such as terminals and IDEs use it to edit and run code inside the sandbox.

Daytona serves SSH access to every sandbox at the SSH gateway of the sandbox's region. Each session is a shell or a forwarded port inside one sandbox, with the files and programs of that sandbox.

Use SSH access to connect an IDE to a sandbox, or to open a shell in it from your terminal. Your local tools then work on the code in the sandbox as if it were on your machine.

## Contents

- [Use cases](#use-cases)
- [SSH gateway](#ssh-gateway)
- [Connect to a sandbox](#connect-to-a-sandbox)
- [Run commands and transfer files](#run-commands-and-transfer-files)
- [Forward ports](#forward-ports)
- [Connect from an IDE](#connect-from-an-ide)
- [Session environment](#session-environment)
- [Connection lifetime](#connection-lifetime)
- [Host keys](#host-keys)
- [Permissions](#permissions)

## Use cases

SSH access is used when a local tool needs a shell or a TCP connection inside a sandbox.

- **IDE remote development.** VS Code and JetBrains IDEs connect over SSH, then edit and run code in the sandbox.

- **Local terminals.** A developer opens a shell in the sandbox from their own terminal, with no software installed in the sandbox. Resizing the local window resizes the remote shell.

- **File transfer.** `scp` and `sftp` copy files between your computer and the sandbox with the standard OpenSSH clients.

- **Scripts and pipelines.** A one-shot command returns the exit code of the remote command, with stdout and stderr on separate streams. Input piped into `ssh` reaches the remote command.

- **Local service access.** Local port forwarding connects a local port to a database or web server in the sandbox, without exposing it to the internet.

## SSH gateway

An SSH gateway is a server that accepts SSH connections for many hosts and forwards each session to its destination host. SSH has no equivalent of a bearer header, so the client cannot send a credential next to the connection the way an HTTP client does.

**CLI:**

```bash
ssh -p 2222 '<sandboxId>#<token>'@<sshGatewayHost>
```

| **Flag** | **Description** |
| --- | --- |
| `-p` | Sets the port of the SSH gateway. |

> **Notes:**
>
> - **Compatibility:** The gateway reads the credential only from the username, so it never asks for a password or a key.

## Connect to a sandbox

Connect to a sandbox to open an SSH session in it from a local computer. An SSH connection runs from a local client to the sandbox and stays open until one side closes it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **SSH** tab
4. Copy the SSH command
5. Run the SSH command in your terminal

**CLI:**

```bash
# Interactive shell
daytona sandbox ssh {sandboxId}

# One-shot command
daytona sandbox ssh {sandboxId} uname -a

# Forward a sandbox port to your machine
daytona sandbox ssh {sandboxId} -L 8080:localhost:8080
```

| **Flag** | **Description** |
| --- | --- |
| `<sandbox-id>` | Sets the sandbox to connect to.<br />**Required**<br />**Format:** a sandbox ID, or a name that only one sandbox has |
| `[command]` | Sets the command to run in the sandbox instead of an interactive shell.<br />**Format:** a command and its arguments |
| `-L` | Forwards a local port to an address that resolves inside the sandbox.<br />**Format:** LOCAL_PORT:HOST:PORT |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be running, unless [wake on request](./lifecycle.md#wake-on-request) starts it. The OpenSSH `ssh` client must be on your PATH.
> - **Compatibility:** CLI flags go before the sandbox ID, and every argument after the sandbox ID goes to `ssh`.
> - **Effects:** Each connection uses a new SSH token that expires after five minutes, and the open session outlives it.

**API:**

```bash
# Read the SSH gateway endpoint of the sandbox's region
curl 'https://api.daytona.com/sandboxes/{sandboxId}' \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Connect with the gateway host and port from the response
ssh -p 2222 '<sandboxId>#<token>'@<sshGatewayHost>
```

> **Notes:**
>
> - **Prerequisites:** The sandbox must be running, unless [wake on request](./lifecycle.md#wake-on-request) starts it.
> - **Effects:** The response holds ssh_gateway_host and ssh_gateway_port, so connect to that host and port.

### Create an SSH token

Create an SSH token to hand SSH access to one sandbox without sharing a project-wide credential. An access token is a short-lived credential that grants a fixed set of operations on one resource.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **SSH** tab
4. Click **New token**
5. Click **Reveal token**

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

	token, err := sandbox.CreateAccessToken(ctx, &daytona.CreateAccessTokenOptions{ // [!code highlight] [!code word:sandbox.CreateAccessToken:1]
		Operations: []string{"ssh"}, // [!code highlight] [!code word:"ssh":1]
		Ports:      []int{}, // [!code highlight]
		TTL:        time.Hour, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("ssh -p 2222 '%s#%s'@<sshGatewayHost>\n", sandbox.ID(), token.AccessToken)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Operations` | Sets the operations that the token grants.<br />**Default:** every operation that the caller can grant<br />**Value:** any of `toolbox`, `toolbox:exec`, `toolbox:fs`, `toolbox:git`, `desktop`, `ssh`, `sandbox:stop`, `sandbox:pause`, and `sandbox:delete`, or `[]string{}` for preview ports only |
| `Ports` | Sets the private preview ports that the token can reach.<br />**Default:** all ports<br />**Maximum:** 128 ports<br />**Format:** ports from `1` to `65535`, except the sandbox daemon ports 2280, 2281, and 22220<br />**Value:** `[]int{}` for no ports |
| `TTL` | Sets the token lifetime.<br />**Default:** `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `24*time.Hour`<br />**Format:** a time.Duration in whole seconds |

> **Notes:**
>
> - **Effects:** The gateway checks the token only when a client connects, so an open session stays open after the token expires.

## Run commands and transfer files

Run commands and transfer files to work in a sandbox from a local terminal or script. An SSH client runs one command or an interactive shell on the remote host, and file transfer clients copy files over the same protocol.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **SSH** tab
4. Copy a command in the **Examples** section
5. Run the command in your terminal

**CLI:**

```bash
# Interactive shell
ssh -p 2222 '<sandboxId>#<token>'@<sshGatewayHost>

# One-shot command
ssh -p 2222 '<sandboxId>#<token>'@<sshGatewayHost> uname -a

# Pipe stdin into a remote command
cat ./input.txt | ssh -p 2222 '<sandboxId>#<token>'@<sshGatewayHost> wc -l

# Copy a file into the sandbox
scp -P 2222 ./file.txt '<sandboxId>#<token>'@<sshGatewayHost>:/tmp/

# Interactive file transfer
sftp -P 2222 '<sandboxId>#<token>'@<sshGatewayHost>
```

| **Flag** | **Description** |
| --- | --- |
| `-p` | Sets the port of the SSH gateway for ssh. |
| `-P` | Sets the port of the SSH gateway for scp and sftp. |

> **Notes:**
>
> - **Effects:** A one-shot command keeps the sandbox active until it exits, while an interactive session counts as activity only when you type. Closing the connection ends the remote command.

## Forward ports

Forward ports to reach a service in a sandbox from a local computer. Local port forwarding listens on a local port and carries each connection through the SSH connection to a remote address.

**CLI:**

```bash
# Reach a sandbox web server on http://localhost:8080
ssh -p 2222 -N -L 8080:localhost:8080 '<sandboxId>#<token>'@<sshGatewayHost>
```

| **Flag** | **Description** |
| --- | --- |
| `-L` | Forwards a local port to an address that resolves inside the sandbox.<br />**Format:** LOCAL_PORT:HOST:PORT |
| `-N` | Runs no remote command, so the connection only forwards ports. |
| `-p` | Sets the port of the SSH gateway. |

> **Notes:**
>
> - **Compatibility:** The gateway refuses remote forwarding with `-R`, so only local forwarding works.
> - **Effects:** A forward counts as sandbox activity only while your computer sends data through it.

## Connect from an IDE

Connect from an IDE to edit and run code in a sandbox with local development tools. An IDE with remote development support opens files and runs code inside a sandbox over an SSH connection, while its window stays on the local computer.

### VS Code

VS Code is a code editor that works on remote hosts through its Remote - SSH extension. The extension connects the editor to a host over SSH.

1. Install the [Remote - SSH extension ↗](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-ssh)
2. Add a new SSH connection
3. Paste the [SSH command](#connect-to-a-sandbox) as the connection URL

### JetBrains IDEs

JetBrains IDEs are development environments that connect to remote hosts through JetBrains Gateway. Gateway runs on the local computer and opens the IDE on the remote host.

1. Download [JetBrains Gateway ↗](https://www.jetbrains.com/remote-development/gateway/)
2. Add a new connection
3. Paste the [SSH command](#connect-to-a-sandbox) as the connection URL
4. Select the IDE to install in your sandbox

## Session environment

A session environment is the shell, the working directory, and the terminal that a remote login starts in. The server that accepts the login sets them up before the first command runs.

The session environment of a sandbox is the shell and working directory that its SSH sessions start in, taken from the sandbox and its image. Every session of the sandbox starts in it, whether it opens a shell, runs one command, or copies files.

Rely on the session environment to run commands or copy files over SSH without setup. To change where sessions start, set the working directory and shell in the [image](./images.md) of the sandbox. Scripts and interactive sessions then see the same files at the same relative paths.

| **Property**          | **Behavior**                                                                                                                                                        |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Shell**             | The first of `bash`, then `zsh`, listed in the sandbox's `/etc/shells`, or `sh` when neither is listed. A sandbox created with a default `user` uses that user's login shell when it is executable. Interactive sessions and one-shot commands use the same shell. |
| **Working directory** | The image's `WORKDIR`, or the home directory when the image sets none or sets `/`. A sandbox created with a default `user` uses that user's home directory when it exists. One-shot commands run there, and relative `scp` and `sftp` paths resolve against it.  |
| **Terminal**          | Honors `pty-req` and `window-change`, so resizes reach the shell.                                                                                                   |
| **Idle timeout**      | None. The sandbox lifecycle, not the SSH server, ends idle sessions.                                                                                                |

## Connection lifetime

A connection lifetime is the time from the moment a client connects to the moment either side closes the connection. A network failure can end a connection without either side closing it.

**CLI:**

```bash
ssh -p 2222 -o ServerAliveInterval=3 -o ServerAliveCountMax=2 '<sandboxId>#<token>'@<sshGatewayHost>
```

| **Flag** | **Description** |
| --- | --- |
| `-o ServerAliveCountMax` | Sets the number of unanswered keepalive messages before the client closes the connection. |
| `-o ServerAliveInterval` | Sets the seconds without data from the gateway before the client sends a keepalive message. Set it with ServerAliveCountMax so that the client detects a dead connection quickly. |
| `-p` | Sets the port of the SSH gateway. |

> **Notes:**
>
> - **Effects:** The gateway closes the connection when the sandbox stops or pauses, and the session cannot resume. The gateway also closes a session opened with an API key within about 40 seconds after the key is revoked or rotated.
> - **Recovery:** On a dropped connection, connect again to start a new session.

## Host keys

A host key is the key that an SSH server proves its identity with. The client stores the server's public key on the first connection and warns when the key changes. A changed key can mean that the server was rebuilt, or that another host sits between the client and the server.

The host key that a client sees for a sandbox is the key of the SSH gateway of the sandbox's region, not a key of the sandbox itself. Each gateway presents one stable host key for every sandbox it serves.

Treat a host key change warning for a gateway host you have connected to before as suspicious, and verify it before accepting the new key. Accept the key of each gateway host once, and the same entry then verifies every sandbox that the gateway serves.

## Permissions

SSH access is governed by the sandbox permissions of the project. You can grant these permissions to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md). Without an API key, a [sandbox access token](./operations.md#create-an-access-token) with the ssh operation grants SSH access to a single sandbox. Only members whose project API key has the sandbox write permission see the **SSH** tab in the dashboard.

Getting the sandbox to connect to requires the sandbox read permission, and a token that also allows the delete operation requires the sandbox delete permission. SSH access is stateless, with no per-sandbox access list. A sandbox access token reaches only its sandbox and only the operations and private preview ports it allows, until it expires. A project API key reaches every sandbox in the project and the API, so prefer a token for SSH.

> **Warning:**
>
> Anyone with the SSH command can access the sandbox while its credential is valid. Treat it like a secret. A sandbox access token stays valid until it expires and cannot be revoked. To cut off access through an API key, revoke or rotate the key on the [API keys](./api-keys.md) page, which also ends the open sessions of the key.

| **Permission**        | **Grants**                                                     |
| --------------------- | -------------------------------------------------------------- |
| **`write:sandboxes`** | Connect over SSH with an API key, and create SSH access tokens |
