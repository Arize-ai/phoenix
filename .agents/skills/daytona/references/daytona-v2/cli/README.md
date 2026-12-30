# Daytona CLI

Install the Daytona CLI and look up its commands and flags.

The Daytona CLI is a command-line program for managing sandboxes from a terminal or a script. It lets a person, a shell script, or an agent control sandboxes and the organization that owns them without writing code.

Daytona provides the CLI as one binary for Linux, macOS, and Windows. At a terminal it asks for confirmation before destructive actions, and when its output is piped or redirected it never prompts and writes JSON unless another output format is selected. It acts with one credential at a time, and the server decides what that credential may do. Its login and profiles are saved in a configuration directory on the local computer.

Use the CLI to manage sandboxes from a terminal or a shell script. Run any command with --help or -h to print its description and flags. This reference is generated from the source of the CLI and lists every command and flag.

## Contents

- [Install the Daytona CLI](#install-the-daytona-cli)
- [Sections](#sections)
- [Output](#output)
- [daytona](#daytona)

## Install the Daytona CLI

Install the Daytona CLI to run its commands on a local computer. An installation places the program in a directory on the search path of the shell.

**Homebrew:**

```bash
brew install daytonaio/cli/daytona

# Keep brew upgrade from skipping the tap
brew trust daytonaio/cli

# Upgrade to the latest release
brew upgrade daytonaio/cli/daytona
```

**Linux and macOS:**

```bash
curl -fsSL https://github.com/daytona/clients/releases/latest/download/install.sh | sh
```

| **Flag**    | **Description** |
| ----------- | --------------- |
| `--version` | Sets the release to install.<br />**Default:** the highest stable 2.x release, or the highest 2.x pre-release if no stable one exists<br />**Format:** a release version, with or without a leading v |
| `--dir`     | Sets the directory to install to.<br />**Default:** the value of DAYTONA_INSTALL_DIR, otherwise /usr/local/bin when it is writable, otherwise ~/.local/bin |

**Windows:**

```powershell
irm https://github.com/daytona/clients/releases/latest/download/install.ps1 | iex
```

| **Variable**          | **Description** |
| --------------------- | --------------- |
| `DAYTONA_VERSION`     | Sets the release to install.<br />**Default:** the highest stable 2.x release, or the highest 2.x pre-release if no stable one exists<br />**Format:** a release version, with or without a leading v |
| `DAYTONA_INSTALL_DIR` | Sets the directory to install to.<br />**Default:** %LOCALAPPDATA%\Daytona\bin |

### Check the version

Check the version to confirm an installation and to report it with a problem. A version is the number that identifies one release of a program.

**CLI:**

```bash
# Version of the CLI, and of the API when it answers
daytona version

# Version of the CLI only
daytona --version
```

### Set up shell completion

Set up shell completion to complete commands and flags with the Tab key. Shell completion is a script that a shell loads to suggest the rest of a command while a person types it.

**Bash:**

```bash
# Current session
source <(daytona completion bash)

# Every new session on Linux
daytona completion bash | sudo tee /etc/bash_completion.d/daytona > /dev/null

# Every new session on macOS
daytona completion bash > $(brew --prefix)/etc/bash_completion.d/daytona
```

> **Notes:**
>
> - **Prerequisites:** The `bash-completion` package must be installed.
> - **Effects:** A saved script applies from the next shell that you start.

**Zsh:**

```bash
# Current session
source <(daytona completion zsh)

# Every new session on Linux
daytona completion zsh > "${fpath[1]}/_daytona"

# Every new session on macOS
daytona completion zsh > $(brew --prefix)/share/zsh/site-functions/_daytona
```

> **Notes:**
>
> - **Prerequisites:** Completion must be enabled in Zsh. To enable it, add `autoload -U compinit; compinit` to `~/.zshrc`.
> - **Effects:** A saved script applies from the next shell that you start.

**Fish:**

```bash
# Current session
daytona completion fish | source

# Every new session
daytona completion fish > ~/.config/fish/completions/daytona.fish
```

> **Notes:**
>
> - **Effects:** A saved script applies from the next shell that you start.

**PowerShell:**

```powershell
# Current session; add this line to the file at $PROFILE for every new session
daytona completion powershell | Out-String | Invoke-Expression
```

## Sections

The reference groups commands into the following sections. Global flags that apply to every command are listed under [`daytona`](#daytona).

| Section | Commands |
| :------ | :------- |
| [Login and context](./login-and-context.md) | [`daytona login`](./login-and-context.md#daytona-login), [`daytona logout`](./login-and-context.md#daytona-logout), [`daytona profile`](./login-and-context.md#daytona-profile), [`daytona whoami`](./login-and-context.md#daytona-whoami) |
| [Sandboxes and resources](./sandboxes-and-resources.md) | [`daytona cpu-type`](./sandboxes-and-resources.md#daytona-cpu-type), [`daytona image`](./sandboxes-and-resources.md#daytona-image), [`daytona mac-model`](./sandboxes-and-resources.md#daytona-mac-model), [`daytona region`](./sandboxes-and-resources.md#daytona-region), [`daytona reservation`](./sandboxes-and-resources.md#daytona-reservation), [`daytona sandbox`](./sandboxes-and-resources.md#daytona-sandbox), [`daytona snapshot`](./sandboxes-and-resources.md#daytona-snapshot), [`daytona volume`](./sandboxes-and-resources.md#daytona-volume) |
| [Organization management](./organization-management.md) | [`daytona audit`](./organization-management.md#daytona-audit), [`daytona billing`](./organization-management.md#daytona-billing), [`daytona invite`](./organization-management.md#daytona-invite), [`daytona key`](./organization-management.md#daytona-key), [`daytona member`](./organization-management.md#daytona-member), [`daytona org`](./organization-management.md#daytona-org), [`daytona org-key`](./organization-management.md#daytona-org-key), [`daytona project`](./organization-management.md#daytona-project), [`daytona registry`](./organization-management.md#daytona-registry), [`daytona role`](./organization-management.md#daytona-role), [`daytona secret`](./organization-management.md#daytona-secret), [`daytona service-account`](./organization-management.md#daytona-service-account) |
| [Other](./other.md) | [`daytona completion`](./other.md#daytona-completion), [`daytona config`](./other.md#daytona-config), [`daytona docs`](./other.md#daytona-docs), [`daytona mcp`](./other.md#daytona-mcp), [`daytona upgrade`](./other.md#daytona-upgrade), [`daytona version`](./other.md#daytona-version) |

## Output

Output is the text that a command-line tool writes for a person to read or for another program to parse. A tool that writes structured data gives a script fields to read, instead of the columns of a table to match.

### Output formats

Output formats are the encodings that a command-line tool writes its results in. A tool that checks where its output goes can print a table at a terminal and structured data into a pipe or a file.

| **Format** | **ID**  | **Description**                                                              |
| ---------- | ------- | ---------------------------------------------------------------------------- |
| **Table**  | `table` | Prints columns for a person to read, the default at a terminal.              |
| **JSON**   | `json`  | Prints one JSON document, the default when the output is not a terminal.     |
| **YAML**   | `yaml`  | Prints the same data as JSON in YAML, also selected by `yml`.                |

**CLI:**

```bash
# A table at a terminal
daytona sandbox list

# JSON when the output goes to a pipe
daytona sandbox list | jq -r '.items[].id'

# A table when the output goes to a pipe
daytona sandbox list --output table | less
```

| **Flag** | **Description** |
| --- | --- |
| `--output` | Sets the format of the output.<br />**Default:** `table` at a terminal, otherwise `json`<br />**Value:** `table`, `json`, `yaml`, `yml` |

### Lists

A list is a response that holds a set of items, returned one page at a time when the set is large. Each page carries a cursor, an opaque token that the next request sends to continue where the page ended.

| **Field**       | **ID**        | **Description**                                                                          |
| --------------- | ------------- | ---------------------------------------------------------------------------------------- |
| **Items**       | `items`       | Holds the items of the page as an array, which is empty when nothing matches.            |
| **Next cursor** | `next_cursor` | Continues the list on the next page, and is left out on the last page.                   |
| **Incomplete**  | `incomplete`  | Is true when a region failed to answer and its items are missing from the page.          |
| **Errors**      | `errors`      | Holds the region, status, code, and message of each region that failed to answer.        |

**CLI:**

```bash
# First page of 50 sandboxes
daytona sandbox list --limit 50

# Next page, from the next_cursor of the page before
daytona sandbox list --limit 50 --cursor NEXT_CURSOR

# Every page, as one list
daytona sandbox list --all
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Reads every page and prints the items as one list. |
| `--cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `--limit` | Sets the maximum number of items on one page.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Acknowledgements

An acknowledgement is the short answer of a command that leaves no resource to print, such as a delete. It confirms what the command did, so a script can check the result.

| **Identifier** | **ID**       | **Description**                                                                   |
| -------------- | ------------ | --------------------------------------------------------------------------------- |
| **Reference**  | `ref`        | Repeats the ID or name given to an image, snapshot, or volume delete.             |
| **ID**         | `id`         | Holds the ID of the resource, for the commands that no other row names.           |
| **User ID**    | `user_id`    | Holds the ID of the user that a member or project member remove acted on.         |
| **Name**       | `name`       | Holds the name of the secret that a secret delete acted on.                       |
| **Host**       | `host`       | Holds the host of the registry that a registry delete acted on.                   |
| **Project ID** | `project_id` | Holds the ID of the project whose budget a budget remove acted on.                |
| **Organization ID** | `org_id` | Holds the ID of the organization whose billing setting a delete acted on.        |

**CLI:**

```bash
# Prints {"ref": "data", "deleted": true}
daytona volume delete data --yes --output json
```

| **Flag** | **Description** |
| --- | --- |
| `--yes` | Confirms a command that asks first, which a run without a terminal refuses without it.<br />**Default:** the DAYTONA_YES environment variable |

### Exit status

An exit status is the number that a process returns to the program that started it when it ends. Zero means success, and every other number names a kind of failure that a script can branch on. A tool that writes structured output can write the error of a failure as structured data too.

| **Exit status** | **Description**                                                                                   |
| --------------- | ------------------------------------------------------------------------------------------------- |
| **0**           | The command succeeded.                                                                            |
| **1**           | The command failed for a reason that no other status names.                                       |
| **2**           | The command was used wrongly, such as a missing argument, an unknown flag, or a missing `--yes`.  |
| **3**           | The credential is missing, invalid, or expired.                                                   |
| **4**           | The credential does not have the permission that the command needs.                               |
| **5**           | The resource does not exist.                                                                      |
| **6**           | The request conflicts with the state of the resource.                                             |
| **7**           | Some regions or items failed, and the output holds the results of the rest.                       |
| **8**           | A wait timed out, and the work on the server goes on.                                             |
| **127**         | The command that sandbox exec runs could not start.                                               |
| **130**         | The command was interrupted, or a confirmation prompt was answered no.                            |
| **143**         | The command was terminated.                                                                       |

| **Error field** | **ID**    | **Description**                                                                         |
| ----------- | ------------- | --------------------------------------------------------------------------------------- |
| **Exit status** | `exit_code` | Repeats the exit status of the command, in the object written to standard error with JSON or YAML output. |
| **Code**    | `code`        | Holds the error code that the server returned, when it returned one.                    |
| **Message** | `message`     | Describes the error.                                                                    |
| **Source**  | `source`      | Names where the error comes from: `CLI`, `PROCESS`, `SSH`, `UPGRADE`, or the service, such as `DAYTONA_API`. |
| **Trace ID** | `trace_id`   | Identifies the request in the logs of the server, when the server returned one.         |
| **Hint**    | `hint`        | Suggests how to fix the error, when the command has a suggestion.                       |

**CLI:**

```bash
# Branch on the exit status
daytona sandbox get SANDBOX_ID --output json > sandbox.json
case $? in
  0) echo "found" ;;
  5) echo "no such sandbox" ;;
  *) echo "failed" ;;
esac

# sandbox exec exits with the exit status of the command it runs
daytona sandbox exec SANDBOX_ID -- python -c 'import sys; sys.exit(3)'
echo $?
```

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
| `--yes` | `-y` | `bool` |  | confirm the commands that ask first: every delete, remove, revoke and leave command, Mac reservation purchases (reservation create, sandbox create-macos without a reservation, a macOS sandbox start that auto-reserves), reservation renew, reservation update --auto-renew=true or --auto-renew-when-empty=true, org region proxy-token rotate with no or a zero --overlap (it ends the old token at once), billing plan set and billing automatic-top-up set; non-interactive runs (no terminal, -o json\|yaml, or CI) refuse them without it. --dry-run previews and every other command, including creates that buy no Mac reservation and the other billing writes, never ask (env DAYTONA_YES=1) |
