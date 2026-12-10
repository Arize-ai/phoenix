# Other

Reference for the daytona completion, config, docs, upgrade, and version commands.

## Contents

- [Commands](#commands)
- [daytona completion](#daytona-completion)
- [daytona config](#daytona-config)
- [daytona docs](#daytona-docs)
- [daytona upgrade](#daytona-upgrade)
- [daytona version](#daytona-version)

## Commands

This page documents the following commands. Global flags that apply to every command are listed under [`daytona`](./README.md#daytona).

| Command | Description |
| :------ | :---------- |
| [`daytona completion`](#daytona-completion) | Generate the autocompletion script for the specified shell |
| [`daytona config`](#daytona-config) | Read and change CLI settings |
| [`daytona docs`](#daytona-docs) | Print the command reference (--full: every command, one page) |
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
reservation update --auto-renew=true, org region proxy-token rotate with no or a zero --overlap,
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
Daytona API (npx and uvx download the tool from the npm registry and PyPI).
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
