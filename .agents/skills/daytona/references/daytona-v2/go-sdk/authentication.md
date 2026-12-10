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

**.env:**

```dotenv
DAYTONA_API_KEY=YOUR_API_KEY
```

**Bash/Zsh:**

```bash
export DAYTONA_API_KEY=YOUR_API_KEY
```

**Windows PowerShell:**

```powershell
$env:DAYTONA_API_KEY="YOUR_API_KEY"
```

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
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	// Using explicit configuration
	clientWithConfig, err := daytona.New(daytona.WithAPIKey("YOUR_API_KEY"))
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
| `Region` | Sets the region.<br />**Default:** the project's default region, then the organization's, then `earth`<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |
| `WithAPIKey` | Sets the API key that authenticates the client.<br />**Default:** the DAYTONA_API_KEY environment variable |
| `WithJWTToken` | Sets the OIDC token of a signed-in user in place of an API key.<br />**Default:** the DAYTONA_JWT_TOKEN environment variable |
| `WithProjectID` | Sets the project that the JWT is scoped to.<br />**Default:** the DAYTONA_PROJECT_ID environment variable |
| `WithRequestTimeout` | Sets the time limit of one request.<br />**Default:** `60*time.Second`<br />**Value:** `daytona.NoTimeout` for no limit |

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
	defer client.Close()

	_, err = client.Create(ctx, "", nil)
	return err
}
```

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
| `--device` | Signs in with a device code on a host without a browser. |
| `--profile` | Selects a saved profile other than the active one.<br />**Default:** the DAYTONA_PROFILE environment variable, then the active profile, then the profile named default<br />**Format:** 1 to 64 ASCII letters, digits, periods, underscores, and hyphens, other than a single or double period |
| `--token` | Stores a static credential in the profile in place of a sign-in. |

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
| `--profile` | Selects a saved profile other than the active one.<br />**Default:** the DAYTONA_PROFILE environment variable, then the active profile, then the profile named default<br />**Format:** 1 to 64 ASCII letters, digits, periods, underscores, and hyphens, other than a single or double period |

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
| `confirm` | Sets whether destructive and billable commands ask for confirmation at a terminal.<br />**Default:** `true` |

## Authenticate API requests

Authenticate API requests to prove which caller sends each of them. A bearer token grants access to whoever presents it, without any further proof of identity, which is why it is sent only over encrypted connections such as HTTPS.

**API:**

```bash
curl 'https://api.daytona.com/sandboxes' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```
