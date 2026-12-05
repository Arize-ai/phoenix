# Daytona CLI

Install the Daytona CLI and look up its commands and flags.

The Daytona CLI is a command-line program for managing sandboxes from a terminal or a script. It lets a person, a shell script, or an agent control sandboxes and the organization that owns them without writing code.

Daytona provides the CLI as one binary for Linux, macOS, and Windows. At a terminal it asks for confirmation before destructive actions, and when its output is piped or redirected it never prompts and writes JSON unless another output format is selected. It acts with one credential at a time, and the server decides what that credential may do. Its login and profiles are saved in a configuration directory on the local computer.

Use the CLI to manage sandboxes from a terminal or a shell script. Run any command with --help or -h to print its description and flags. This reference is generated from the source of the CLI and lists every command and flag.

## Contents

- [Install the Daytona CLI](#install-the-daytona-cli)
- [Output for scripts and agents](#output-for-scripts-and-agents)
- [Sections](#sections)
- [daytona](#daytona)

## Install the Daytona CLI

Install the Daytona CLI to run its commands on a local computer. An installation places the program in a directory on the search path of the shell.

An installation of the CLI is one binary for the operating system and architecture of the computer. The installer checks that a new binary runs before it replaces the installed one.

Install the CLI with Homebrew on macOS, or with the install script on Linux, macOS, and Windows. The daytona Homebrew formula and the latest GitHub release install the v2 CLI. The scripts verify the release checksum before they install it.

**Homebrew:**

```bash
brew install daytonaio/cli/daytona

# Keep brew upgrade from skipping the tap
brew trust daytonaio/cli

# Upgrade to the latest release
brew upgrade daytonaio/cli/daytona
```

> **Notes:**
>
> - Recent Homebrew versions skip a third-party tap in a bare brew upgrade until the tap is trusted, so trust it once after the install.

**Linux and macOS:**

```bash
curl -fsSL https://github.com/daytona/clients/releases/latest/download/install.sh | sh
```

| **Flag**    | **Description** |
| ----------- | --------------- |
| `--version` | Sets the release to install.<br />**Default:** the highest stable 2.x release, or the highest 2.x pre-release if no stable one exists<br />**Format:** a release version, with or without a leading v<br />**Example:** `2.1.0` |
| `--dir`     | Sets the directory to install to.<br />**Default:** the value of DAYTONA_INSTALL_DIR, otherwise /usr/local/bin when it is writable, otherwise ~/.local/bin<br />**Example:** `~/bin` |

> **Notes:**
>
> - The script prints a note when the install directory is not on your PATH.

**Windows:**

```powershell
irm https://github.com/daytona/clients/releases/latest/download/install.ps1 | iex
```

| **Variable**          | **Description** |
| --------------------- | --------------- |
| `DAYTONA_VERSION`     | Sets the release to install.<br />**Default:** the highest stable 2.x release, or the highest 2.x pre-release if no stable one exists<br />**Format:** a release version, with or without a leading v<br />**Example:** `2.1.0` |
| `DAYTONA_INSTALL_DIR` | Sets the directory to install to.<br />**Default:** %LOCALAPPDATA%\Daytona\bin<br />**Example:** `C:\Tools\Daytona` |

> **Notes:**
>
> - The script adds the install directory to your user PATH, so open a new terminal after it runs.

## Output for scripts and agents

Output for scripts and agents is the structured form of what a command prints. A program reads the output, the error, and the exit code of a command instead of the text that a person reads.

Output for scripts and agents is JSON when the output of the CLI is piped or redirected, or YAML with `-o yaml`. YAML has the same fields as JSON. An object in the output is the object that the [Daytona API](../api/README.md) returns, with the same schema as in the API reference.

Use `-o json` and read the exit code to drive the CLI from a script or an agent. Pass a request body as a JSON file with `--file` on commands that accept it.

### Lists

A list command prints one object that holds the items. The items have the schema of the object in the API reference.

| **Field**     | **Type** | **Description** |
| ------------- | -------- | --------------- |
| `items`       | array    | The items of the page. It is an empty array when there are no items, never `null`. |
| `next_cursor` | string   | The cursor of the next page, passed to `--cursor`. It is absent on the last page. |
| `incomplete`  | boolean  | `true` when one or more regions did not answer, so the list is missing their items. |
| `errors`      | array    | One object per region that did not answer: `region`, `status`, `code`, `source`, `trace_id`, and `message`. It is absent when every region answered. |

### Errors

An error is one JSON object on stderr, also with `-o yaml`. Stdout holds only the output of the command, and a field without a value is absent from the error.

**JSON:**

```json
{
  "error": {
    "exit_code": 2,
    "message": "invalid --cursor: it names region \"us-east-bos-9\", which the region catalog does not have",
    "source": "CLI",
    "hint": "the cursor is stale or was not printed by `daytona sandbox list`; list again without --cursor"
  }
}
```

| **Field**   | **Type** | **Description** |
| ----------- | -------- | --------------- |
| `exit_code` | integer  | The exit code of the command. |
| `code`      | string   | The error code that the server returned. It is absent for an error of the CLI. |
| `message`   | string   | A description of the error. |
| `source`    | string   | The component that raised the error: `CLI` for an error of the CLI itself, or the component that the server names, such as `DAYTONA_API`. |
| `trace_id`  | string   | The trace ID of the request, for support. |
| `hint`      | string   | A next step that fixes the error. |

### Exit codes

The exit codes are stable, so a script can branch on them.

| **Code** | **Meaning** |
| -------- | ----------- |
| `0`      | The command succeeded. |
| `1`      | The command failed. |
| `2`      | A flag, an argument, or the `--file` body is not valid, or the command needs `--yes` when it does not run at a terminal. |
| `3`      | There is no credential, or the credential is not valid or has expired. |
| `4`      | The credential does not have the permission. The error names the permission. |
| `5`      | The resource does not exist. |
| `6`      | The request conflicts with the state of the resource. |
| `7`      | Some regions or items failed. The output keeps the items that succeeded. |
| `8`      | A wait timed out. The work continues on the server. |
| `130`    | The command was interrupted, or a confirmation was declined. |
| `143`    | The command was terminated. |

### Request bodies

A command with a `--file` flag reads a JSON object from a file, or from stdin with `--file -`. The object is the request body of the matching API endpoint, with the schema of the request in the [API reference](../api/README.md), unless the description of the flag names other fields. A flag that is set replaces the field that it maps to.

**CLI:**

```bash
daytona sandbox create --file sandbox.json --cpu 4 -o json
```

## Sections

The reference groups commands into the following sections. Global flags that apply to every command are listed under [`daytona`](#daytona).

| Section | Commands |
| :------ | :------- |
| [Login and context](./login-and-context.md) | [`daytona login`](./login-and-context.md#daytona-login), [`daytona logout`](./login-and-context.md#daytona-logout), [`daytona profile`](./login-and-context.md#daytona-profile), [`daytona whoami`](./login-and-context.md#daytona-whoami) |
| [Sandboxes and resources](./sandboxes-and-resources.md) | [`daytona cpu-type`](./sandboxes-and-resources.md#daytona-cpu-type), [`daytona image`](./sandboxes-and-resources.md#daytona-image), [`daytona mac-model`](./sandboxes-and-resources.md#daytona-mac-model), [`daytona region`](./sandboxes-and-resources.md#daytona-region), [`daytona reservation`](./sandboxes-and-resources.md#daytona-reservation), [`daytona sandbox`](./sandboxes-and-resources.md#daytona-sandbox), [`daytona snapshot`](./sandboxes-and-resources.md#daytona-snapshot), [`daytona volume`](./sandboxes-and-resources.md#daytona-volume) |
| [Organization management](./organization-management.md) | [`daytona audit`](./organization-management.md#daytona-audit), [`daytona billing`](./organization-management.md#daytona-billing), [`daytona invite`](./organization-management.md#daytona-invite), [`daytona key`](./organization-management.md#daytona-key), [`daytona member`](./organization-management.md#daytona-member), [`daytona org`](./organization-management.md#daytona-org), [`daytona org-key`](./organization-management.md#daytona-org-key), [`daytona project`](./organization-management.md#daytona-project), [`daytona registry`](./organization-management.md#daytona-registry), [`daytona role`](./organization-management.md#daytona-role), [`daytona secret`](./organization-management.md#daytona-secret), [`daytona service-account`](./organization-management.md#daytona-service-account) |
| [Other](./other.md) | [`daytona completion`](./other.md#daytona-completion), [`daytona config`](./other.md#daytona-config), [`daytona docs`](./other.md#daytona-docs), [`daytona upgrade`](./other.md#daytona-upgrade), [`daytona version`](./other.md#daytona-version) |

## daytona

Daytona — sandboxes, images, snapshots and your organization, from the terminal

daytona is the command line for the Daytona platform.

At a terminal it is interactive: tables, pickers and a confirmation before
the commands --yes lists (deletes, removals, Mac purchases, plan changes).
When piped, redirected or run with --output json it is a strict tool: no
prompts, --yes required where a terminal would ask, JSON on stdout,
diagnostics on stderr, and an error is one JSON object on stderr.
Authorization is decided by the server; the CLI only presents the credential
you give it, except that commands that need a login session refuse an API key
before sending it.

Get started:

```shell
daytona login                     browser login (or --device on a remote host)
daytona image create py312 --ref python:3.12   import a registry image once
daytona sandbox create --image py312
daytona sandbox exec <id> -- python -c 'print(1)'
daytona sandbox port expose <id> 8080 --public   a preview URL with no credential
daytona docs --full               the whole reference in one page
```

```shell
daytona [flags]
```

__Global flags__

Global flags apply to every command.

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--api-key` |  | `string` |  | static credential sent as-is; disables the saved login for this call (env DAYTONA_API_KEY) |
| `--api-url` |  | `string` |  | API base URL, for test environments (env DAYTONA_V2_API_URL; default https://api.daytona.com) |
| `--debug` |  | `bool` |  | log every request to stderr |
| `--org` |  | `string` |  | organization id or name for this call (env DAYTONA_ORG) |
| `--output` | `-o` | `string` |  | output format: table\|json\|yaml (yml is an alias of yaml; default table at a terminal, json otherwise) |
| `--profile` |  | `string` |  | saved profile to use; it must exist (env DAYTONA_PROFILE) |
| `--project` |  | `string` |  | project id or name for this call (env DAYTONA_PROJECT) |
| `--quiet` | `-q` | `bool` |  | suppress progress and informational output on stderr |
| `--version` | `-v` | `bool` |  | print the CLI version and exit |
| `--yes` | `-y` | `bool` |  | confirm the commands that ask first: every delete, remove, revoke and leave command, Mac reservation purchases (reservation create, sandbox create-macos without a reservation, a macOS sandbox start that auto-reserves), reservation renew, reservation update --auto-renew=true, org region proxy-token rotate with no or a zero --overlap (it ends the old token at once), billing plan set and billing automatic-top-up set; non-interactive runs (no terminal, -o json\|yaml, or CI) refuse them without it. --dry-run previews and every other command, including creates that buy no Mac reservation and the other billing writes, never ask (env DAYTONA_YES=1) |
