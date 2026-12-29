# Authentication (Go SDK)

Authenticate the Daytona SDKs, CLI, and API to create sandboxes.

Authentication is the check of who sends a request to create or manage sandboxes, made before the request acts. Only the people and programs that hold a valid credential reach the sandboxes, and each reaches only the ones its credential covers.

Daytona authenticates the project requests of a program with a project [API key](./api-keys.md). The key identifies the [project](./projects.md) that owns the sandboxes a request creates, and carries the [permissions](./api-keys.md#scopes) that the request may use.

Use authentication to give each program the access of one project and no more. To work with the resources of an organization that no project holds, use an [organization API key](./api-keys.md#organization-api-keys) instead.

## Contents

- [Get an API key](#get-an-api-key)
- [Environment variables](#environment-variables)
- [Connect to the API](#connect-to-the-api)
- [Authenticate the SDK](#authenticate-the-sdk)
- [Authenticate the CLI](#authenticate-the-cli)
- [Authenticate API requests](#authenticate-api-requests)
- [Credentials](#credentials)

## Get an API key

Get an [API key](./api-keys.md#create-an-api-key) to authenticate the requests of a program to a project. An API key is a secret token that a program sends with its requests, so a service can identify the caller.

1. Go to [Daytona API Keys ↗](https://app.daytona.com/dashboard/keys)
2. Select the project in the header switcher
3. Click **Create API Key**
4. Enter the name
5. Select **Sandboxes**
6. Click **Create**
7. Copy the API key

## Environment variables

Environment variables are named values that a process inherits from the process that starts it, and programs read them for settings such as paths and log levels. A program can read its configuration from them without changes to its source code.

| **Variable**              | **Description**                                                                                |
| ------------------------- | ---------------------------------------------------------------------------------------------- |
| **`DAYTONA_API_KEY`**     | Your Daytona API key. <br /> Required unless `DAYTONA_JWT_TOKEN` is set                     |
| **`DAYTONA_JWT_TOKEN`**   | The OIDC token of a signed-in user instead of an API key, [exchanged](./api-keys.md#exchange-a-token) for a project token. <br /> Optional; needs `DAYTONA_PROJECT_ID` |
| **`DAYTONA_PROJECT_ID`**  | The project a JWT is scoped to. <br /> Required with `DAYTONA_JWT_TOKEN`                   |
| **`DAYTONA_ORG`**         | The organization ID or name that CLI commands act in, in place of the one saved in the profile. <br /> Optional; overridden by `--org` |
| **`DAYTONA_PROJECT`**     | The project ID or name that CLI commands act in, in place of the one saved in the profile. <br /> Optional; overridden by `--project` |
| **`DAYTONA_PROFILE`**     | The saved [CLI profile](#profiles) to use, which must exist. <br /> Optional; overridden by `--profile` |
| **`DAYTONA_YES`**         | Confirms the CLI commands that ask first, as `--yes` does, when set to `1` or `true`. <br /> Optional |
| **`DAYTONA_CONFIG_DIR`**  | The directory where the CLI keeps profiles, credentials, and settings. <br /> Optional; defaults to `$XDG_CONFIG_HOME/daytona` when `XDG_CONFIG_HOME` is an absolute path, otherwise `~/.config/daytona` |

> **Host credentials and sandbox credentials:**
>
> These variables configure the SDK or CLI on your trusted host. Do not copy the Daytona API key or user token into the sandbox. For supported outbound HTTPS credentials used by sandbox code, attach project [secrets](./secrets.md) instead. Keep credentials for local signing on a trusted backend.

**.env:**

```dotenv
DAYTONA_API_KEY=YOUR_API_KEY
```

> **Notes:**
>
> - **Compatibility:** SDK 2.x and the CLI do not read a `.env` file, so load it into the environment of the program first, for example with a dotenv library.

**Bash/Zsh:**

```bash
export DAYTONA_API_KEY=YOUR_API_KEY
```

> **Notes:**
>
> - **Effects:** The variable holds only in the current shell session and the processes it starts, so add the line to a shell profile such as `~/.zshrc` to keep it.

**Windows PowerShell:**

```powershell
$env:DAYTONA_API_KEY="YOUR_API_KEY"
```

> **Notes:**
>
> - **Effects:** The variable holds only in the current PowerShell session and the processes it starts, so add the line to your PowerShell profile to keep it.

## Connect to the API

Connect to the API to send the requests that create and manage sandboxes. A connection to a service needs its address and a credential, and reading both from the environment keeps them out of the source code that calls the service.

| **Service**     | **Address**                   |
| --------------- | ----------------------------- |
| **Dashboard**   | **`https://app.daytona.com`** |
| **Daytona API** | **`https://api.daytona.com`** |

**main.go:**

```go
package main

import (
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	client, err := daytona.New() // reads DAYTONA_API_KEY
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()
}
```

> **Notes:**
>
> - **Compatibility:** SDK 2.x ignores the DAYTONA_API_URL environment variable of SDK 0.x and connects to `https://api.daytona.com`.

## Authenticate the SDK

Authenticate the SDK to send every call of a program with its credential. A client library reads the address and the credential of a service once, and attaches the credential to each request that it sends.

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

	// Using environment variables
	client, err := daytona.New() // [!code highlight] [!code word:New:1]
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	// Using explicit configuration
	clientWithConfig, err := daytona.New(daytona.WithAPIKey("YOUR_API_KEY")) // [!code highlight] [!code word:WithAPIKey:1]
	if err != nil {
		log.Fatal(err)
	}
	defer clientWithConfig.Close()

	// Pick the region per create
	_, err = clientWithConfig.Create(ctx, "", &daytona.CreateOptions{Region: "earth"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `"earth"`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |
| `WithAPIKey` | Sets the API key that authenticates the client.<br />**Default:** the DAYTONA_API_KEY environment variable |
| `WithJWTToken` | Sets the OIDC token of a signed-in user in place of an API key.<br />**Default:** the DAYTONA_JWT_TOKEN environment variable |
| `WithProjectID` | Sets the project that the JWT is scoped to.<br />**Default:** the DAYTONA_PROJECT_ID environment variable |
| `WithRequestTimeout` | Sets the time limit of one request.<br />**Default:** `60*time.Second`<br />**Value:** `daytona.NoTimeout` for no limit |

> **Notes:**
>
> - **Compatibility:** The client takes exactly one credential, an API key or a JWT. A credential set in the configuration replaces the environment variable of the other kind.
> - **Effects:** With a JWT, the client exchanges it for a project token and renews that token before it expires.

### Close the client

Close the client to release the network resources that it holds between calls. Closing a client ends its connections to the service, not the resources that it created there.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	if err := run(context.Background()); err != nil {
		log.Fatal(err)
	}
}

func run(ctx context.Context) error {
	client, err := daytona.New()
	if err != nil {
		return err
	}
	// Close the client when run returns
	defer client.Close() // [!code highlight] [!code word:Close:1]

	_, err = client.Create(ctx, "", nil)
	return err
}
```

> **Notes:**
>
> - **Effects:** After the client closes, its sandbox handles reject new requests, and its sandboxes keep running.

## Authenticate the CLI

Authenticate the CLI to sign in once and run later commands without a key. A command-line tool saves the session of a signed-in user on the local computer and sends its credential with each command.

**CLI:**

```bash
# Browser login
daytona login --api-url https://api.daytona.com

# Device-code login on a host without a browser
daytona login --device --api-url https://api.daytona.com

# Store an API key in the active profile
daytona login --token YOUR_API_KEY --api-url https://api.daytona.com

# Confirm who you are and what is selected
daytona whoami

# Create a sandbox with the saved session
daytona sandbox create

# Remove the saved session from this machine
daytona logout
```

```bash
# Using environment variables (DAYTONA_API_KEY, DAYTONA_V2_API_URL)
daytona sandbox create

# Using explicit flags
daytona sandbox create --api-key YOUR_API_KEY --api-url https://api.daytona.com
```

| **Flag** | **Description** |
| --- | --- |
| `--api-key` | Sends a static credential in place of the saved login.<br />**Default:** the DAYTONA_API_KEY environment variable |
| `--api-url` | Sets the API base URL.<br />**Default:** the DAYTONA_V2_API_URL environment variable, then the URL saved in the profile, then `https://api.daytona.com` |
| `--browser` | Signs in through the browser inside an SSH session.<br />**Only with:** a callback port forwarded over SSH, and no --device or --token |
| `--device` | Signs in with a device code on a host without a browser or on a shared computer. |
| `--profile` | Selects a saved profile other than the active one.<br />**Default:** the DAYTONA_PROFILE environment variable, then the active profile, then the profile named default<br />**Format:** 1 to 64 ASCII letters, digits, periods, underscores, and hyphens, other than a single or double period |
| `--token` | Stores a static credential in the profile in place of a sign-in. |

> **Notes:**
>
> - **Compatibility:** Without a terminal or inside an SSH session, `daytona login` signs in with a device code on its own. The commands that manage the organization, such as billing, members, projects, and keys, need a sign-in or a sign-in access token, not an API key stored with `--token`.
> - **Effects:** The first browser or device sign-in selects your personal organization and its default project. `daytona logout` attempts to revoke the project keys that the sign-in created and the CLI still holds, not a credential stored with `--token`.
> - **Recovery:** On a browser sign-in that fails or waits because another local process opened its link, run `daytona login` again or sign in with `--device`.

### Profiles

Profiles are named sets of connection settings, such as an address and a credential, that a command-line tool keeps on one computer. Several profiles let a user switch between accounts or deployments without signing in again.

**CLI:**

```bash
# Sign in to a second profile
daytona login --profile work --api-url https://api.daytona.com

# List profiles
daytona profile list

# Run one command with another profile
daytona sandbox list --profile work

# Make a profile active for following commands
daytona profile use work

# Delete a profile and its saved credentials
daytona profile delete work
```

| **Flag** | **Description** |
| --- | --- |
| `<name>` | Sets the saved profile to use or delete.<br />**Required**<br />**Format:** a saved profile name |
| `--profile` | Selects a saved profile other than the active one.<br />**Default:** the DAYTONA_PROFILE environment variable, then the active profile, then the profile named default<br />**Format:** 1 to 64 ASCII letters, digits, periods, underscores, and hyphens, other than a single or double period |

> **Notes:**
>
> - **Compatibility:** The saved credential of a profile works only with the API URL that it was saved for. For another API URL, pass `--api-key`, or sign in to that URL with `--api-url` and `--profile`.
> - **Effects:** Deleting a profile attempts to revoke the project keys that its sign-ins created. Deleting the active profile makes the profile named `default` active when it exists, otherwise no profile.

### Confirmation prompts

Confirmation prompts are questions that a command-line tool asks before a command that cannot be undone or that costs money. They stop a mistyped command before it acts.

**CLI:**

```bash
# Turn off confirmation prompts
daytona config set confirm false

# Print the current value
daytona config get confirm

# Print the directory that holds profiles, credentials, and settings
daytona config path
```

| **Flag** | **Description** |
| --- | --- |
| `<key>` | Sets the setting to read or change.<br />**Required**<br />**Value:** `confirm` |
| `<value>` | Sets the new value of the setting.<br />**Required**<br />**Value:** `true` or `false` |
| `confirm` | Sets whether destructive and billable commands ask for confirmation at a terminal.<br />**Default:** `true` |

> **Notes:**
>
> - **Compatibility:** The setting changes only the prompts at a terminal. Without a terminal, with `--output json` or `--output yaml`, or in CI, the commands that confirm need `--yes` or `DAYTONA_YES=1`.

## Authenticate API requests

Authenticate API requests to prove which caller sends each of them. A bearer token grants access to whoever presents it, without any further proof of identity, which is why it is sent only over encrypted connections such as HTTPS.

**API:**

```bash
curl 'https://api.daytona.com/sandboxes/search' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## Credentials

Bearer credentials are tokens that grant access to any party that presents them with a request. Possession alone is enough to use one, so each must be kept secret.

| **Credential**                                                                  | **Scope**                | **Description**                                                                                                                  |
| ------------------------------------------------------------------------------- | ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| [**Project API key**](./api-keys.md)                                           | One project              | Authenticates the SDKs, the CLI, the API, and the toolbox within its scopes, until it expires or is revoked.                     |
| [**Service account key**](./api-keys.md#create-a-service-account-key)          | One project              | A project API key that a service account owns, so it does not depend on the person who created it.                              |
| [**Organization API key**](./api-keys.md#organization-api-keys)                | One organization         | Authenticates the requests at the level of an organization, such as audit logs and dedicated regions.                            |
| **Session token**                                                               | One signed-in user       | Acts as its person in the dashboard and the CLI, and on the management requests that only a person may send.                     |
| [**Platform token**](./api-keys.md#exchange-a-token)                           | One project or organization | A token of five minutes that a session token is exchanged for: a project token is accepted wherever a project API key is, and an organization token reads analytics. |
| [**Sandbox access token**](./operations.md#create-an-access-token)             | One sandbox              | Grants only the toolbox, desktop, SSH, and lifecycle operations it was created with, for up to 24 hours.                         |
| [**Preview token**](./preview.md#authenticate-requests)                        | One sandbox              | Opens the private preview URLs of the sandbox, sent in a header with each request.                                               |
| [**Signed preview URL**](./preview.md#create-signed-preview-urls)              | One port of one sandbox  | Carries its own token in the address, so anyone with the link reaches the port until it expires or is revoked.                   |
| [**Signed access URL**](./operations.md#sign-an-access-url)                    | One sandbox              | Opens the desktop or a process stream of the sandbox from a browser, with a signature that expires within seconds.               |
| [**Registration token**](./bring-your-own-compute.md#create-a-registration-token) | One BYOC region       | Lets a host join the region and receive credentials of its own.                                                                  |
| [**Proxy token**](./bring-your-own-compute.md#create-a-proxy-token)            | One BYOC region          | Authenticates the proxy of the region to the platform.                                                                           |
