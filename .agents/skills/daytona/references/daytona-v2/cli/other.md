# Other

Reference for the daytona completion, config, docs, mcp, upgrade, and version commands.

## Contents

- [Commands](#commands)
- [daytona completion](#daytona-completion)
- [daytona config](#daytona-config)
- [daytona docs](#daytona-docs)
- [daytona mcp](#daytona-mcp)
- [daytona upgrade](#daytona-upgrade)
- [daytona version](#daytona-version)

## Commands

This page documents the following commands. Global flags that apply to every command are listed under [`daytona`](./README.md#daytona).

| Command | Description |
| :------ | :---------- |
| [`daytona completion`](#daytona-completion) | Generate the autocompletion script for the specified shell |
| [`daytona config`](#daytona-config) | Read and change CLI settings |
| [`daytona docs`](#daytona-docs) | Print the command reference (--full: every command, one page) |
| [`daytona mcp`](#daytona-mcp) | Serve the Daytona MCP over stdio |
| [`daytona upgrade`](#daytona-upgrade) | Migrate a project from SDK 0.x to SDK 2.x with the Daytona migration tool |
| [`daytona version`](#daytona-version) | Print the CLI version and, when reachable, the connected API build identity |

## daytona completion

Generate the autocompletion script for the specified shell

Generate the autocompletion script for daytona for the specified shell.
See each sub-command's help for details on how to use the generated script.

```shell
daytona completion
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona completion bash`](#daytona-completion-bash) | Generate the autocompletion script for bash |
| [`daytona completion fish`](#daytona-completion-fish) | Generate the autocompletion script for fish |
| [`daytona completion powershell`](#daytona-completion-powershell) | Generate the autocompletion script for powershell |
| [`daytona completion zsh`](#daytona-completion-zsh) | Generate the autocompletion script for zsh |

### daytona completion bash

Generate the autocompletion script for bash

Generate the autocompletion script for the bash shell.

This script depends on the 'bash-completion' package.
If it is not installed already, you can install it via your OS's package manager.

To load completions in your current shell session:

```shell
source <(daytona completion bash)
```

To load completions for every new session, execute once:

__Linux__

```shell
daytona completion bash > /etc/bash_completion.d/daytona
```

__macOS__

```shell
daytona completion bash > $(brew --prefix)/etc/bash_completion.d/daytona
```

You will need to start a new shell for this setup to take effect.

```shell
daytona completion bash
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--no-descriptions` |  | `bool` |  | disable completion descriptions |

### daytona completion fish

Generate the autocompletion script for fish

Generate the autocompletion script for the fish shell.

To load completions in your current shell session:

```shell
daytona completion fish | source
```

To load completions for every new session, execute once:

```shell
daytona completion fish > ~/.config/fish/completions/daytona.fish
```

You will need to start a new shell for this setup to take effect.

```shell
daytona completion fish [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--no-descriptions` |  | `bool` |  | disable completion descriptions |

### daytona completion powershell

Generate the autocompletion script for powershell

To load completions in your current shell session:

```shell
daytona completion powershell | Out-String | Invoke-Expression
```

To load completions for every new session, add the output of the above command
to your powershell profile.

```shell
daytona completion powershell [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--no-descriptions` |  | `bool` |  | disable completion descriptions |

### daytona completion zsh

Generate the autocompletion script for zsh

Generate the autocompletion script for the zsh shell.

If shell completion is not already enabled in your environment you will need
to enable it.  You can execute the following once:

```shell
echo "autoload -U compinit; compinit" >> ~/.zshrc
```

To load completions in your current shell session:

```shell
source <(daytona completion zsh)
```

To load completions for every new session, execute once:

__Linux__

```shell
daytona completion zsh > "${fpath[1]}/_daytona"
```

__macOS__

```shell
daytona completion zsh > $(brew --prefix)/share/zsh/site-functions/_daytona
```

You will need to start a new shell for this setup to take effect.

```shell
daytona completion zsh [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--no-descriptions` |  | `bool` |  | disable completion descriptions |

## daytona config

Read and change CLI settings

```shell
daytona config
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona config get`](#daytona-config-get) | Print a setting (confirm) |
| [`daytona config path`](#daytona-config-path) | Print the config directory |
| [`daytona config set`](#daytona-config-set) | Change a setting (confirm true\|false — whether the commands --yes lists prompt at a terminal) |

### daytona config get

Print a setting (confirm)

```shell
daytona config get <key>
```

### daytona config path

Print the config directory

```shell
daytona config path
```

### daytona config set

Change a setting (confirm true|false — whether the commands --yes lists prompt at a terminal)

Change a setting.

confirm true|false: whether the commands that confirm ask at a terminal: every delete, remove,
revoke and leave command, Mac reservation purchases (reservation create, sandbox create-macos
without a reservation, a macOS sandbox start that auto-reserves), reservation renew,
reservation update --auto-renew=true or --auto-renew-when-empty=true,
org region proxy-token rotate with no or a zero --overlap,
billing plan set and billing automatic-top-up set.
It affects prompts only: in non-interactive mode (no terminal, --output json or yaml, or CI)
those commands always need --yes or DAYTONA_YES=1. --dry-run previews and every other
command, including creates that buy no Mac reservation and the other billing writes, never ask.

```shell
daytona config set <key> <value>
```

## daytona docs

Print the command reference (--full: every command, one page)

Prints documentation for the CLI. With --full the entire command tree is
rendered as Markdown on stdout — one page an agent or a human can read in a
single pass. With --dir the same reference is written as one Markdown file per
command. --full and --dir cannot be combined.

```shell
daytona docs [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--dir` |  | `string` |  | write one Markdown file per command into this directory |
| `--full` |  | `bool` |  | render the whole command tree as one Markdown page |

## daytona mcp

Serve the Daytona MCP over stdio

Serve the Daytona MCP using the CLI's sign-in or API key. Stdout carries the protocol; diagnostics use stderr only.

Connect with:

```shell
Claude Code: claude mcp add --transport http daytona https://mcp.daytona.com/mcp
Codex: codex mcp add daytona --url https://mcp.daytona.com/mcp
OpenCode: opencode mcp add daytona --url https://mcp.daytona.com/mcp
Claude Desktop / claude.ai: Connectors → Add custom connector → https://mcp.daytona.com/mcp
ChatGPT: Add custom MCP server → https://mcp.daytona.com/mcp
VS Code: MCP: Add Server → HTTP → https://mcp.daytona.com/mcp
Cursor: {"mcpServers":{"daytona":{"url":"https://mcp.daytona.com/mcp"}}}
Local clients: command daytona, arguments mcp
```

```shell
daytona mcp [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--allow-private-dial` |  | `stringArray` |  | private proxy CIDR to admit (repeatable) |
| `--api-writes` |  | `bool` |  | offer API operations that change resources |
| `--no-api` |  | `bool` |  | leave out the API tools: daytona_api_search and daytona_api_read |
| `--sandbox` |  | `string` |  | serve only this sandbox's tools and links |

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona mcp config`](#daytona-mcp-config) | Show MCP setup guidance |
| [`daytona mcp init`](#daytona-mcp-init) | Show MCP setup guidance |
| [`daytona mcp serve`](#daytona-mcp-serve) | Serve the Daytona MCP over HTTP using each request's bearer |
| [`daytona mcp start`](#daytona-mcp-start) | Deprecated alias for daytona mcp |

### daytona mcp config

Show MCP setup guidance

```shell
daytona mcp config
```

### daytona mcp init

Show MCP setup guidance

```shell
daytona mcp init
```

### daytona mcp serve

Serve the Daytona MCP over HTTP using each request's bearer

Serve stateless Streamable HTTP. Every request supplies its own API key or hosted OAuth token; the local sign-in is never used.

Hosted operator settings (outside the client stability promise): DAYTONA_MCP_OAUTH_ISSUER, DAYTONA_MCP_OAUTH_CLIENT_ID, DAYTONA_MCP_OAUTH_CLIENT_SECRET, DAYTONA_MCP_API_RESOURCE, DAYTONA_MCP_OAUTH_ADVERTISE_SCOPE, DAYTONA_MCP_RELAY_SECRET, DAYTONA_MCP_POSTHOG_TOKEN, DAYTONA_MCP_POSTHOG_HOST, DAYTONA_MCP_OPENAI_APPS_CHALLENGE.

With --sandbox-token-issuer, it serves the Sandbox MCP instead, beside a toolbox proxy: POST /toolbox/\<sandbox id\>/mcp with a sandbox access token, which it verifies against --sandbox-token-jwks-url and forwards to the proxy named by --toolbox-upstream. It then serves nothing of the Daytona MCP and needs no API URL.

Connect with:

```shell
Claude Code: claude mcp add --transport http daytona https://mcp.daytona.com/mcp
Codex: codex mcp add daytona --url https://mcp.daytona.com/mcp
OpenCode: opencode mcp add daytona --url https://mcp.daytona.com/mcp
Claude Desktop / claude.ai: Connectors → Add custom connector → https://mcp.daytona.com/mcp
ChatGPT: Add custom MCP server → https://mcp.daytona.com/mcp
VS Code: MCP: Add Server → HTTP → https://mcp.daytona.com/mcp
Cursor: {"mcpServers":{"daytona":{"url":"https://mcp.daytona.com/mcp"}}}
Local clients: command daytona, arguments mcp
```

```shell
daytona mcp serve [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--allow-private-dial` |  | `stringArray` |  | private toolbox proxy CIDR to admit (repeatable) |
| `--allowed-origin` |  | `stringArray` |  | browser origin to admit on a local listener (repeatable) |
| `--listen` |  | `string` | `127.0.0.1:8080` | HTTP listen address |
| `--metrics-listen` |  | `string` |  | separate metrics listen address (off when unset) |
| `--public-url` |  | `string` |  | public resource URL ending in /mcp (default from --listen) |
| `--sandbox-token-issuer` |  | `string` |  | serve the Sandbox MCP for sandbox access tokens from this issuer |
| `--sandbox-token-jwks-url` |  | `string` |  | the sandbox token issuer's JWKS URL (with --sandbox-token-issuer) |
| `--toolbox-upstream` |  | `stringArray` |  | \[host=\]URL of the toolbox proxy serving a host, without host for the default (repeatable, with --sandbox-token-issuer) |
| `--trusted-proxy` |  | `stringArray` |  | load balancer CIDR whose appended address is trusted (repeatable) |

### daytona mcp start

Deprecated alias for daytona mcp

```shell
daytona mcp start [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--allow-private-dial` |  | `stringArray` |  | private proxy CIDR to admit (repeatable) |
| `--api-writes` |  | `bool` |  | offer API operations that change resources |
| `--no-api` |  | `bool` |  | leave out the API tools: daytona_api_search and daytona_api_read |
| `--sandbox` |  | `string` |  | serve only this sandbox's tools and links |

## daytona upgrade

Migrate a project from SDK 0.x to SDK 2.x with the Daytona migration tool

Runs the Daytona migration tool that matches the project: `npx @daytona/upgrade` for
TypeScript and JavaScript, `uvx daytona-upgrade` for Python. A release CLI runs the
newest tool release of its major at or below its own version (a CLI-only
release publishes no tool of its own version); a pre-release CLI
(X.Y.Z-alpha.N) runs the newest pre-release of X.Y.Z at or below its version;
a development build runs the latest release. Every argument after `upgrade` is
passed to the tool unchanged (-h / --help print this help instead), and its
exit status is the command's.

The project is the path argument (default: the current directory). A
package.json or Python manifest (pyproject.toml, setup.py, setup.cfg, Pipfile,
requirements\*.txt) that requires the Daytona SDK, or a source file or notebook
that imports it, selects its language; without one, any package.json or
JavaScript / TypeScript source selects TypeScript and any Python manifest or
source selects Python. node_modules, .git, virtual environments, caches and
build output are not searched. A project with both runs the TypeScript tool,
then the Python tool. When the SDK selected both, a refusal (exit 2) of the
first stops there, and a first run that succeeded has checked the Git tree,
so the second gets --force. After any other exit of the first (its runner may
have failed before starting it), or when no SDK reference selected the tools,
the second checks the tree itself, and so refuses changes the first left
uncommitted; without an SDK reference the first's refusal does not stop it.
With --yes, npx is also told not to ask before installing the tool. With
--json each tool prints its own report.

The tool's options (see the migration guide, upgrade/MIGRATION.md):

```shell
--suggest-v2          write daytona-v2: suggestion comments; no code or dependency change
--remove-suggestions  remove daytona-v2: suggestion comments
--dry                 show the diff, write nothing (skips the Git check); the CLI
                      also prints each command it runs on stderr first
--print               print changed files instead of writing them (skips the Git check)
--json                print the report as JSON (with --suggest-v2, writes nothing)
--force               run on a Git tree with uncommitted changes
-y, --yes             do not prompt (automatic when stdin is not a terminal)
--drop-api-url        accept API URLs the tool cannot verify, asserting they point at Daytona Cloud
--strict              exit 1 when manual items remain
--allow-newer-v0      migrate a project on a newer 0.x minor than SDK 2.x runs as .v0
```

The command needs npx (Node.js) or uvx (uv) on PATH and runs locally: it
reads no Daytona configuration or credential and sends no request to the
Daytona API. npx runs in the current directory, so the project there decides
where the tool comes from: npx downloads it from the registry npm is
configured to use, which includes a registry set in that project's .npmrc, or
runs a matching @daytona/upgrade that is already in its node_modules. uvx
downloads the tool from the package index uv is configured to use (PyPI by
default). Run the command only in a project you trust.
The CLI's global flags (--api-key, --profile, -o, ...) are refused, except
-y/--yes, which is also the tool's.

```shell
daytona upgrade [path] [options...]
```

__Examples__

```shell
daytona upgrade ./app --yes    migrate ./app without prompting
```

## daytona version

Print the CLI version and, when reachable, the connected API build identity

```shell
daytona version
```
