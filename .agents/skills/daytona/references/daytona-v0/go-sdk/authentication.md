## Contents

- Get an API key
- Environment variables
- Authenticate the SDK
- Authenticate the CLI
- Authenticate API requests
- JWT tokens
- See Also



Daytona authenticates SDK, CLI, and API requests with an [API key](../platform/api-keys.md). The key identifies the organization that owns the resources a request touches and carries the [permissions](../platform/api-keys.md#permissions--scopes) the request may use. Every request sends the key as a bearer token.

A [JWT token](#jwt-tokens) from the CLI login is the alternative for account-level operations. A JWT token identifies a user instead of an organization, so every JWT-authenticated request also names the organization it acts on.

| **Term**              | **Description**                                                                                      |
| --------------------- | ---------------------------------------------------------------------------------------------------- |
| **API key**           | A long-lived credential scoped to one organization and a set of permissions. Created in the dashboard. |
| **JWT token**         | A short-lived access token issued when you log in to the CLI. Identifies a user, not an organization. |
| **Organization ID**   | The organization a JWT-authenticated request acts on. Sent in the organization header.               |
| **Target**            | The default region for sandboxes and snapshots a client creates. A per-call target overrides it.     |
| **Profile**           | The CLI's saved login: API URL plus an API key or a JWT token. The active profile serves CLI commands. |

## Get an API key

Create an API key in the dashboard and store it where the SDKs and CLI can read it. See [API keys](../platform/api-keys.md) for permissions, expiration, and key management.

Keep this Daytona API key in the trusted application or local CLI environment, not in a sandbox you create. Sandbox [Secrets](./secrets.md) cannot bootstrap the Daytona client that provisions or mounts them.

For third-party credentials used by sandbox code, prefer [named Secrets](./secrets.md#choose-secrets-or-configuration) when authentication uses HTTPS headers. Provision them from the dashboard or a trusted host with exact allowed hosts. Provisioning needs `manage:secrets`; an application mounting existing names needs `write:sandboxes`, not `manage:secrets`. Non-sensitive sandbox configuration still belongs in environment variables.

A role or API key with `write:sandboxes` can mount any Secret in its organization, including Secrets provisioned for other applications. Secret names are not an access boundary. Restrict organization access and each provider credential's permissions and quota.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/keys)
2. Click **Create Key**
3. Enter the name of the API key, set the expiration date, and [select permissions](../platform/api-keys.md#permissions--scopes)
4. Click **Create**
5. Copy the API key and save it as an environment variable

## Environment variables

The SDKs and the CLI read their configuration from environment variables. The SDKs resolve each value in order of precedence:

1. Configuration in code
2. Environment variables of the process
3. **`.env.local`** and **`.env`** files in the working directory (Python, TypeScript, and Ruby)
4. Default values

The API URL is the exception: the SDKs read it from code or from the process environment only. A `DAYTONA_API_URL` value in a `.env` file is ignored and reported, so a file in the working directory cannot redirect your API key to another endpoint. SDK 2.x (Python and TypeScript) ignores `DAYTONA_API_URL` for both Daytona v0 and Daytona v2 calls, and logs a warning once when it names a URL other than Daytona Cloud. `DAYTONA_V2_API_URL` overrides the Daytona v2 API URL; it is meant for test environments, so leave it unset for Daytona Cloud.

| **Variable**                  | **Description**                                                                                                          |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| **`DAYTONA_API_KEY`**         | Your Daytona API key. <br /> Required unless a JWT token is set.                                                         |
| **`DAYTONA_API_URL`**         | URL of the Daytona API for SDK 0.x and the 0.x CLI. SDK 2.x ignores it. <br /> Default: **`https://app.daytona.io/api`** |
| **`DAYTONA_TARGET`**          | Default [region](./regions.md) for sandboxes and snapshots. <br /> Optional.                                         |
| **`DAYTONA_JWT_TOKEN`**       | JWT token from **`daytona-v0 login`**. <br /> Alternative to the API key.                                                |
| **`DAYTONA_ORGANIZATION_ID`** | Your organization ID. <br /> Required when authenticating with a JWT token.                                              |

### .env file

```bash
DAYTONA_API_KEY=YOUR_API_KEY
DAYTONA_TARGET=us
```

### Shell

**Bash/Zsh:**

```bash
export DAYTONA_API_KEY=YOUR_API_KEY
export DAYTONA_TARGET=us
```

**Windows PowerShell:**

```powershell
$env:DAYTONA_API_KEY="YOUR_API_KEY"
$env:DAYTONA_TARGET="us"
```

## Authenticate the SDK

Construct the client without arguments to read the environment variables, or pass the configuration in code. The target and the API URL are resolved separately from the credentials, so you can set the API key in code and the target in the environment. The Python, TypeScript, and Ruby SDKs resolve the API key and the JWT token together: they use the first source that sets either one, and prefer the API key when that source sets both. A JWT token in the process environment therefore takes precedence over an API key in a `.env` file. When no API key and no JWT token is found, the constructor raises an authentication error. The Python and TypeScript SDKs raise it on the first access to the Daytona v0 namespace instead.

```go
import (
    "github.com/daytona/clients/sdk-go/pkg/daytona"
    "github.com/daytona/clients/sdk-go/pkg/types"
)

// Using environment variables
client, _ := daytona.NewClient()

// Using explicit configuration
client, _ = daytona.NewClientWithConfig(&types.DaytonaConfig{
    APIKey: "YOUR_API_KEY",
    APIUrl: "https://app.daytona.io/api",
    Target: "us",
})
```

## Authenticate the CLI

Log in once and the CLI saves the result in its active profile, so later commands need no key or flags. The login prompt offers two methods: a browser login, which stores a JWT token, or an API key, which stores the key. Pass the key as a flag to skip the prompt.

When both `DAYTONA_API_KEY` and `DAYTONA_API_URL` are set in the environment, the CLI uses them instead of the active profile for that command.

**CLI:**

```bash
# Interactive login: choose browser login or enter an API key
daytona-v0 login

# Store an API key in the active profile without the prompt
daytona-v0 login --api-key YOUR_API_KEY

# Use the saved profile
daytona-v0 sandbox list

# Remove the saved profile from this machine
daytona-v0 logout
```

## Authenticate API requests

Send the API key as a bearer token in the authorization header of every request.

**API:**

```bash
curl 'https://app.daytona.io/api/sandbox' \
  --request GET \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## JWT tokens

JWT tokens authenticate account-level operations with the Daytona API. A JWT token identifies a user, so every JWT-authenticated request must include the `X-Daytona-Organization-ID` header set to the organization it acts on. JWT tokens expire after a short period. The Python, TypeScript, Ruby, and Go SDKs accept a JWT token and an organization ID in place of an API key. The Java SDK accepts API keys only.

1. Run [**`daytona-v0 login`**](../cli.md#daytona-v0-login)
2. Select **Login with Browser**
3. Complete the sign-in in your browser
4. The CLI saves the access token to `config.json` in the Daytona config directory

Daytona resolves the config directory from the `$DAYTONA_CONFIG_DIR` environment variable. If the variable is not set, Daytona uses the `daytona` folder inside your OS user config directory: `~/.config/daytona` on Linux and `~/Library/Application Support/daytona` on macOS. The active profile stores the token in the `api.token.accessToken` field.

```go
import (
    "github.com/daytona/clients/sdk-go/pkg/daytona"
    "github.com/daytona/clients/sdk-go/pkg/types"
)

// Using environment variables: DAYTONA_JWT_TOKEN and DAYTONA_ORGANIZATION_ID
client, _ := daytona.NewClient()

// Using explicit configuration
client, _ = daytona.NewClientWithConfig(&types.DaytonaConfig{
    JWTToken:       "YOUR_JWT_TOKEN",
    OrganizationID: "YOUR_ORGANIZATION_ID",
})
```

## See Also
- [Python SDK - authentication](../python-sdk/authentication.md)
- [TypeScript SDK - authentication](../typescript-sdk/authentication.md)
- [Java SDK - authentication](../java-sdk/authentication.md)
