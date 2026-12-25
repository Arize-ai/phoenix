## Contents

- Access from Dashboard
- Access via CLI
- Access via token
- Connect with VS Code
- Connect with JetBrains IDEs
- Token management
- See Also




Daytona provides SSH access to your sandboxes using token-based authentication. This allows you to connect from local terminals, IDEs, and development tools without installing additional software.

## Access from Dashboard

Create an SSH access token directly from the [Daytona Dashboard ↗](https://app.daytona.io/dashboard/sandboxes).

1. Go to [Sandboxes ↗](https://app.daytona.io/dashboard/sandboxes)
2. Locate the sandbox you want to create an SSH access token for
3. Click the sandbox options menu (**⋮**)
4. Select <Button>Create SSH Access</Button>
5. Set the expiration time (defaults to 60 minutes)
6. Click <Button>Create</Button>

Daytona generates a token and displays it in the modal. Copy the token and use it to connect to your sandbox.

## Access via CLI

Daytona provides a CLI command to create an SSH access token for a sandbox:

```shell
daytona-v0 create
```

When you create a sandbox, Daytona displays the SSH command automatically in the output:

```text
Sandbox '<sandboxId>' created successfully
Connect via SSH:         daytona-v0 ssh <sandboxId>
Open the Web Terminal:   https://22222-<sandboxId>.{previewDomain}
```

To SSH into an existing sandbox, use the following command:

```bash
daytona-v0 ssh <sandbox> --expires 60
```

## Access via token

You can create SSH access tokens programmatically. The token can then be used to connect manually:

```ruby
require 'daytona'

daytona = Daytona::Daytona.new
sandbox = daytona.get('sandbox-abc123')

# Create SSH access token
ssh_access = sandbox.create_ssh_access(expires_in_minutes: 60)
puts "SSH Token: #{ssh_access.token}"
```

To connect to your sandbox, use the following command:

```bash
ssh <token>@ssh.app.daytona.io
```

## Connect with VS Code

You can connect VS Code directly to your sandbox using the Remote SSH extension.

1. Install the [Remote Explorer extension ↗](https://marketplace.visualstudio.com/items?itemName=ms-vscode.remote-explorer)
2. Add a new SSH connection
3. When prompted for the SSH connection URL, paste the SSH command from above

For more information, see the [VS Code Remote SSH documentation ↗](https://code.visualstudio.com/docs/remote/ssh).

## Connect with JetBrains IDEs

JetBrains Gateway provides remote development support for connecting to your sandbox.

1. Download [JetBrains Gateway ↗](https://www.jetbrains.com/remote-development/gateway/)
2. Add a new connection
3. When prompted for the SSH connection URL, paste the SSH command from above
4. Select the IDE to install in your sandbox

## Token management

### Expiration

SSH access tokens expire automatically after 60 minutes. You can specify a custom expiration time when creating the token using the `expires_in_minutes` parameter.

### Validate token

Check whether an SSH access token is valid. The result also returns the ID of the sandbox that the token gives access to.

```ruby
validation = sandbox.validate_ssh_access('specific-token')
puts "Valid: #{validation.valid}"
puts "Sandbox ID: #{validation.sandbox_id}"
```

### Revoke token

Revoke SSH access tokens before expiry:

```ruby
# Revoke specific SSH access token for the sandbox
sandbox.revoke_ssh_access(token: 'specific-token')
```

## See Also
- [Python SDK - ssh-access](../python-sdk/ssh-access.md)
- [TypeScript SDK - ssh-access](../typescript-sdk/ssh-access.md)
- [Java SDK - ssh-access](../java-sdk/ssh-access.md)
- [Go SDK - ssh-access](../go-sdk/ssh-access.md)
