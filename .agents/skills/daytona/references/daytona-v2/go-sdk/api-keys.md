# API Keys (Go SDK)

Create and manage API keys for your projects.

API keys are secret tokens that authenticate requests to sandboxes and the other resources of a project. They let a program work with sandboxes without a person signing in, and their permissions limit what anyone with a leaked key can reach.

Daytona issues each project API key for exactly one project and confines its requests to that project and to the permissions that the key holds. Each key has one owner, a member of the organization or a service account.

Use API keys to authenticate requests from code and from a terminal to the resources of a [project](./projects.md). See [authentication](./authentication.md) for how each request carries a key. Each program then reaches only what its own key allows, so one key can be revoked without affecting the others.

## Contents

- [Create an API key](#create-an-api-key)
- [Credentials](#credentials)
- [Scopes](#scopes)
- [Operations](#operations)
- [Service accounts](#service-accounts)
- [Organization API keys](#organization-api-keys)
- [Permissions](#permissions)

## Create an API key

Create an API key to authenticate the requests of a program to a project. An API key is a secret token that a program sends with its requests, so a service can identify the caller.

1. Go to [Daytona API Keys ↗](https://app.daytona.com/dashboard/keys)
2. Select the project in the header switcher
3. Click **Create API Key**
4. Enter the name
5. Optionally, clear **Also allow this key on Daytona v0**
6. Optionally, select the expiry date
7. Select **Restricted**
8. Select the [permissions](#scopes)
9. Click **Create**
10. Copy the API key

**CLI:**

```bash
daytona key mint --project PROJECT_ID \
  --name my-api-key \
  --permission write:sandboxes,delete:sandboxes \
  --expires 2027-01-01T00:00:00Z
```

| **Flag** | **Description** |
| --- | --- |
| `--permission` | Sets the permissions that the key holds. A write or delete permission adds the read permission of its resource.<br />**Required**<br />**Format:** a comma-separated list of permissions, repeatable<br />**Value:** the [project permissions](#scopes) |
| `--expires` | Sets when the key expires.<br />**Default:** no expiry<br />**Format:** an RFC 3339 timestamp, or a whole-second Go duration counted from now |
| `--name` | Sets the key name.<br />**Default:** `default`<br />**Maximum:** 128 characters |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in or an organization API key that a service account owns, because a project API key cannot manage API keys.
> - **Limits:** The permissions of the key cannot change after it is created. The key stops working when it expires, or when the member who created it leaves the organization or loses a permission that the key holds.
> - **Effects:** The response holds the secret token only once, so store it when the key is created.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/api-keys' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
  "name": "my-api-key",
  "project_permissions": ["write:sandboxes", "delete:sandboxes"],
  "expires_at": "2027-01-01T00:00:00Z"
}'
```

| **Field** | **Description** |
| --- | --- |
| `project_permissions` | Sets the permissions that the key holds. A write or delete permission adds the read permission of its resource.<br />**Required**<br />**Minimum:** 1 permission<br />**Maximum:** the permissions that the caller holds, and that the service account also holds for a service account key<br />**Format:** [permission](#scopes) names |
| `expires_at` | Sets when the key expires.<br />**Default:** no expiry<br />**Format:** an RFC 3339 timestamp |
| `name` | Sets the key name.<br />**Default:** `"default"`<br />**Maximum:** 128 characters |
| `service_account_id` | Sets the service account that owns the key.<br />**Default:** the signed-in user<br />**Format:** a service account ID<br />**Only with:** a name other than `default` |
| `sync_to_v0` | Sets whether the v0 key sync copies the key to Daytona v0.<br />**Default:** `true` |

**Response:**

```json
{
  "id": "KEY_ID",
  "project_id": "PROJECT_ID",
  "name": "my-api-key",
  "key_prefix": "dtn_...",
  "created_at": "2026-09-10T12:00:00Z",
  "project_permissions": ["read:sandboxes", "write:sandboxes", "delete:sandboxes"],
  "expires_at": "2027-01-01T00:00:00Z",
  "service_account_id": null,
  "sync_to_v0": false,
  "token": "YOUR_API_KEY"
}
```

| **Response field** | **Description** |
| --- | --- |
| `id` | ID of the API key.<br />**Format:** a UUID |
| `project_id` | ID of the project that the key belongs to.<br />**Format:** a UUID |
| `name` | Name of the API key. |
| `key_prefix` | Leading characters of the secret token.<br />**Optional** |
| `created_at` | Time when the key was created.<br />**Format:** an RFC 3339 timestamp |
| `project_permissions` | Project permissions of the key.<br />**Format:** a list of [permission](#scopes) names |
| `expires_at` | Time when the key expires.<br />**Optional**<br />**Format:** an RFC 3339 timestamp<br />**Value:** `null` for no expiry |
| `service_account_id` | ID of the service account that owns the key.<br />**Optional**<br />**Format:** a UUID<br />**Value:** `null` for a key that a user owns |
| `sync_to_v0` | Flag that marks a key that the v0 key sync copies to Daytona v0. |
| `token` | Secret token of the key. |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in or an organization API key that a service account owns, because a project API key cannot manage API keys.
> - **Limits:** The permissions of the key cannot change after it is created. The key stops working when it expires, or when the member who created it leaves the organization or loses a permission that the key holds.
> - **Effects:** The response holds the secret token only once, so store it when the key is created.

## Credentials

[Bearer credentials](./authentication.md#credentials) are tokens that grant access to any party that presents them with a request. Possession alone is enough to use one, so each must be kept secret.

> **Keep orchestration credentials outside sandboxes:**
>
> Keep API keys and user session tokens in your trusted client or backend, not in sandbox environment variables or files. For supported outbound HTTPS request credentials, attach named project [secrets](./secrets.md). Keep credentials for local signing or unsupported protocols on a trusted backend.

## Scopes

A scope is a permission that a credential carries, and it allows one kind of action, such as read, write, or delete, on one kind of resource. Scopes keep a credential to the access that its program needs, so a leaked credential reaches no more than that.

The scopes of a project API key are the actions that it may perform. Together they make up the whole access of the key, and a request outside them is refused whoever sends it.

Select the scopes of a key when you [create it](#create-an-api-key), for only the resources and actions that its program needs. A key with narrow scopes keeps a mistake or a leak in its program to the resources that the program works with. For a key synced from Daytona v0, see [how its permissions translate](../platform/migrate-from-v0.md#api-key-permissions).

| **Resource**       | **Scope**               | **Description**                                                    |
| ------------------ | ----------------------- | ------------------------------------------------------------------ |
| Sandboxes          | **`read:sandboxes`**    | View sandboxes                                                     |
|                    | **`write:sandboxes`**   | Create/modify sandboxes and use the toolbox                        |
|                    | **`delete:sandboxes`**  | Delete sandboxes                                                   |
| Snapshots          | **`read:snapshots`**    | View [snapshots](./snapshots.md)                               |
|                    | **`write:snapshots`**   | Create/modify snapshots                                            |
|                    | **`delete:snapshots`**  | Delete snapshots                                                   |
| Images             | **`read:images`**       | View [images](./images.md)                                     |
|                    | **`write:images`**      | Create/modify images                                               |
|                    | **`delete:images`**     | Delete images                                                      |
| Volumes            | **`read:volumes`**      | View [volumes](./volumes.md)                                   |
|                    | **`write:volumes`**     | Create/modify volumes                                              |
|                    | **`delete:volumes`**    | Delete volumes                                                     |
| Registries         | **`read:registries`**   | View [registries](./registries.md)                             |
|                    | **`write:registries`**  | Create/modify registries                                           |
|                    | **`delete:registries`** | Delete registries                                                  |
| Secrets            | **`read:secrets`**      | View [secret metadata](./secrets.md), never values; attaching secrets also requires `write:sandboxes` |
|                    | **`write:secrets`**     | Create/modify secrets                                              |
|                    | **`delete:secrets`**    | Delete secrets                                                     |
| Spending           | **`read:spending`**     | View project spending                                              |
| Limits             | **`read:limits`**       | View [organization limits](./organizations.md#limits)          |
| Functions          | **`read:functions`**    | View functions                                                     |
|                    | **`write:functions`**   | Deploy and configure functions                                     |
|                    | **`delete:functions`**  | Delete functions                                                   |
| Invocations        | **`read:invocations`**  | View invocation history                                            |
|                    | **`write:invocations`** | Invoke functions                                                   |

## Operations

Operations on API keys act on keys that already exist in a project. They show which credentials a project holds and retire the ones that are no longer needed.

### List API keys

List API keys to see the keys of a project with their permissions and expiry. A list returns the stored records of one kind of resource, one page at a time.

1. Go to [Daytona API Keys ↗](https://app.daytona.com/dashboard/keys)
2. Select the project in the header switcher

**CLI:**

```bash
daytona key list --project PROJECT_ID
```

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in or an organization API key that a service account owns, because a project API key cannot manage API keys.
> - **Effects:** The list holds only the keys that are not revoked, newest first.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/api-keys' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

**Response:**

```json
{
  "project_api_keys": [
    {
      "id": "KEY_ID",
      "project_id": "PROJECT_ID",
      "name": "my-api-key",
      "key_prefix": "dtn_...",
      "created_at": "2026-09-10T12:00:00Z",
      "revoked_at": null,
      "last_used_at": "2026-09-11T08:30:00Z",
      "project_permissions": ["read:sandboxes", "write:sandboxes", "delete:sandboxes"],
      "expires_at": "2027-01-01T00:00:00Z",
      "service_account_id": null,
      "service_account_name": null,
      "sync_to_v0": false
    }
  ],
  "next_cursor": null
}
```

| **Response field** | **Description** |
| --- | --- |
| `project_api_keys[].id` | ID of the API key.<br />**Format:** a UUID |
| `project_api_keys[].project_id` | ID of the project that the key belongs to.<br />**Format:** a UUID |
| `project_api_keys[].name` | Name of the API key. |
| `project_api_keys[].key_prefix` | Leading characters of the secret token.<br />**Optional** |
| `project_api_keys[].created_at` | Time when the key was created.<br />**Format:** an RFC 3339 timestamp |
| `project_api_keys[].revoked_at` | Time when the key was revoked.<br />**Optional**<br />**Format:** an RFC 3339 timestamp<br />**Value:** `null` for an active key |
| `project_api_keys[].last_used_at` | Time when the key was last used.<br />**Optional**<br />**Format:** an RFC 3339 timestamp<br />**Value:** `null` for an unknown time |
| `project_api_keys[].project_permissions` | Project permissions of the key.<br />**Format:** a list of [permission](#scopes) names |
| `project_api_keys[].expires_at` | Time when the key expires.<br />**Optional**<br />**Format:** an RFC 3339 timestamp<br />**Value:** `null` for no expiry |
| `project_api_keys[].service_account_id` | ID of the service account that owns the key.<br />**Optional**<br />**Format:** a UUID<br />**Value:** `null` for a key that a user owns |
| `project_api_keys[].service_account_name` | Name of the service account that owns the key.<br />**Optional** |
| `project_api_keys[].sync_to_v0` | Flag that marks a key that the v0 key sync copies to Daytona v0. |
| `next_cursor` | Cursor of the next page.<br />**Optional**<br />**Value:** `null` for the last page |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in or an organization API key that a service account owns, because a project API key cannot manage API keys.
> - **Effects:** The list holds only the keys that are not revoked, newest first.

### Get API key

Get an API key to read the record of a single key of a project by its ID. A get reads one resource by its identifier and changes nothing on the server.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/api-keys/KEY_ID' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in or an organization API key that a service account owns, because a project API key cannot manage API keys.

### Get current API key

Get the current API key to find out which key authenticates a request. Token introspection is a request in which a credential describes itself, such as its owner and scope.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	key, err := client.CurrentAPIKey(ctx) // [!code highlight] [!code word:CurrentAPIKey:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(key.Name, key.Context.ProjectName, key.Context.OrgName)
	fmt.Println(key.ProjectPermissions)
}
```

> **Notes:**
>
> - **Compatibility:** The request works only with a project API key.

### Exchange a token

Exchange a token to trade the session token of a signed-in user for a short-lived access token. A token exchange, defined by the OAuth 2.0 Token Exchange standard (RFC 8693), issues a new token in place of a token that the caller already holds.

**API:**

```bash
curl 'https://api.daytona.com/auth/token' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
  "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
  "subject_token": "YOUR_OIDC_TOKEN",
  "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "project_id": "PROJECT_ID"
}'
```

| **Field** | **Description** |
| --- | --- |
| `grant_type` | Sets the grant type.<br />**Required**<br />**Value:** `urn:ietf:params:oauth:grant-type:token-exchange` |
| `subject_token` | Sets the session token to exchange.<br />**Required**<br />**Format:** the same token as the one in the Authorization header |
| `subject_token_type` | Sets the type of the session token.<br />**Required**<br />**Value:** `urn:ietf:params:oauth:token-type:access_token` or `urn:ietf:params:oauth:token-type:jwt` |
| `project_id` | Sets the project that the access token acts in.<br />**Required**<br />**Format:** a project ID |

**Response:**

```json
{
  "access_token": "eyJ...",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300
}
```

| **Response field** | **Description** |
| --- | --- |
| `access_token` | Short-lived access token that acts in the project. |
| `issued_token_type` | Type of the access token.<br />**Value:** `urn:ietf:params:oauth:token-type:access_token` |
| `token_type` | Authorization scheme of the access token.<br />**Value:** `Bearer` |
| `expires_in` | Lifetime of the access token, in seconds. |

### Update an API key

Update an API key to change it after it is created. An update changes the settings of an existing resource without replacing it.

1. Go to [Daytona API Keys ↗](https://app.daytona.com/dashboard/keys)
2. Select the default project in the header switcher
3. Open the actions of the API key
4. Click **Remove from Daytona v0** or **Allow on Daytona v0**

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/api-keys/KEY_ID' \
  --request PATCH \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "sync_to_v0": false }'
```

| **Field** | **Description** |
| --- | --- |
| `sync_to_v0` | Sets whether the v0 key sync copies the key to Daytona v0.<br />**Required** |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Compatibility:** Only a key that a person created in the default project of the organization is copied to Daytona v0. A key imported from Daytona v0 is always copied.
> - **Effects:** Turning the copy off deletes the Daytona v0 key, and the key keeps working on Daytona v2.

### Revoke an API key

Revoke an API key to stop it from authenticating any further requests. A revocation invalidates a credential permanently, before it would otherwise expire.

1. Go to [Daytona API Keys ↗](https://app.daytona.com/dashboard/keys)
2. Select the project in the header switcher
3. Open the actions of the API key
4. Click **Delete**

**CLI:**

```bash
daytona key revoke KEY_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<id>` | Sets the API key to revoke.<br />**Required**<br />**Format:** an API key ID |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in or an organization API key that a service account owns, because a project API key cannot manage API keys.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/api-keys/KEY_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in or an organization API key that a service account owns, because a project API key cannot manage API keys.

## Service accounts

Service accounts are non-human identities that belong to programs instead of people. They let automation hold credentials that do not depend on any one person staying in an organization.

### Create a service account

Create a service account to give automation an identity of its own in an organization. A new identity starts with the roles it is given and holds no credential until one is created for it.

1. Go to [Daytona Service Accounts ↗](https://app.daytona.com/dashboard/service-accounts)
2. Click **Create Service Account**
3. Enter the name
4. Optionally, enter the description
5. Select the roles
6. Click **Create**

**CLI:**

```bash
daytona service-account create my-service-account --role developer --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<name>` | Sets the service account name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** letters, digits, hyphens, and underscores |
| `--role` | Sets the roles of the service account.<br />**Required**<br />**Format:** a comma-separated list of roles, repeatable<br />**Value:** [built-in role](./organizations.md#roles) IDs other than `admin`, or custom role UUIDs or names |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Compatibility:** A personal organization cannot have service accounts.
> - **Effects:** A new service account holds keys only in the default project until you [add it to another project](./projects.md#add-project-service-accounts).

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/service-accounts' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
  "name": "my-service-account",
  "roles": ["developer"]
}'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the service account name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** letters, digits, hyphens, and underscores |
| `roles` | Sets the roles of the service account.<br />**Required**<br />**Minimum:** 1 role<br />**Maximum:** the roles whose permissions the caller holds<br />**Format:** a list of role IDs<br />**Value:** [built-in role](./organizations.md#roles) IDs other than `admin`, or custom role UUIDs |
| `description` | Sets the purpose of the service account.<br />**Maximum:** 512 characters |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Compatibility:** A personal organization cannot have service accounts.
> - **Effects:** A new service account holds keys only in the default project until you [add it to another project](./projects.md#add-project-service-accounts).

### Create a service account key

Create a service account key to give automation an API key that a service account owns. A key owned by a non-human identity does not depend on the membership of its creator.

1. Go to [Daytona API Keys ↗](https://app.daytona.com/dashboard/keys)
2. Select the project in the header switcher
3. Click **Create API Key**
4. Enter the name
5. Select the service account in **Owner**
6. Select **Restricted**
7. Select the [permissions](#scopes)
8. Click **Create**
9. Copy the API key

**CLI:**

```bash
daytona key mint --project PROJECT_ID \
  --name my-service-account-key \
  --permission write:sandboxes \
  --service-account SERVICE_ACCOUNT_ID \
  --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--service-account` | Sets the service account that owns the key.<br />**Format:** a service account ID or name<br />**Only with:** a --name other than `default` |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts. The service account must be a member of the project, unless the project is the default project of the organization.
> - **Effects:** The response holds the secret token only once, so store it when the key is created.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/api-keys' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
  "name": "my-service-account-key",
  "project_permissions": ["write:sandboxes"],
  "service_account_id": "SERVICE_ACCOUNT_ID"
}'
```

| **Field** | **Description** |
| --- | --- |
| `service_account_id` | Sets the service account that owns the key.<br />**Default:** the signed-in user<br />**Format:** a service account ID<br />**Only with:** a name other than `default` |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts. The service account must be a member of the project, unless the project is the default project of the organization.
> - **Effects:** The response holds the secret token only once, so store it when the key is created.

### List service accounts

List service accounts to see the service accounts of an organization with their names and roles. A list returns the stored records of one kind of resource, one page at a time.

**CLI:**

```bash
daytona service-account list --org ORG_ID
```

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Effects:** The list leaves out archived service accounts.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/service-accounts' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Effects:** The list leaves out archived service accounts.

### Get a service account

Get a service account to read its details and roles by its ID. A get reads one resource by its identifier and changes nothing on the server.

**CLI:**

```bash
daytona service-account get SERVICE_ACCOUNT_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<id>` | Sets the service account to get.<br />**Required**<br />**Format:** a service account ID |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/service-accounts/SERVICE_ACCOUNT_ID' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.

### Update a service account

Update a service account to change its details or its roles. An update changes the settings of an existing resource without replacing it.

1. Go to [Daytona Service Accounts ↗](https://app.daytona.com/dashboard/service-accounts)
2. Open the actions of the service account
3. Click **Edit**
4. Optionally, enter the new name
5. Optionally, enter the new description
6. Optionally, select the new roles
7. Click **Save**

**CLI:**

```bash
# The CLI updates the name (--name) and roles (--role); it cannot set the description
daytona service-account update SERVICE_ACCOUNT_ID --role maintainer
```

| **Flag** | **Description** |
| --- | --- |
| `<id>` | Sets the service account to update.<br />**Required**<br />**Format:** a service account ID |
| `--name` | Sets the new service account name.<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** letters, digits, hyphens, and underscores |
| `--role` | Replaces the roles of the service account.<br />**Format:** a comma-separated list of roles, repeatable<br />**Value:** [built-in role](./organizations.md#roles) IDs other than `admin`, or custom role UUIDs or names |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Compatibility:** Set at least one of --name or --role.
> - **Effects:** Narrowing the roles revokes every key of the service account that holds a permission the new roles do not grant.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/service-accounts/SERVICE_ACCOUNT_ID' \
  --request PATCH \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
  "description": "CI runner",
  "roles": ["maintainer"]
}'

# Preview the change without applying it: { "revoked_api_keys": ..., "revoked_preview_grants": ... }
curl 'https://api.daytona.com/orgs/ORG_ID/service-accounts/SERVICE_ACCOUNT_ID/update-preview' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
  "roles": ["maintainer"]
}'
```

| **Field** | **Description** |
| --- | --- |
| `description` | Sets the new purpose of the service account.<br />**Maximum:** 512 characters<br />**Value:** `null` to clear the description |
| `name` | Sets the new service account name.<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** letters, digits, hyphens, and underscores |
| `roles` | Replaces the roles of the service account.<br />**Minimum:** 1 role<br />**Maximum:** the roles whose permissions the caller holds<br />**Format:** a list of role IDs<br />**Value:** [built-in role](./organizations.md#roles) IDs other than `admin`, or custom role UUIDs |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Compatibility:** Set at least one of name, description, or roles.
> - **Effects:** Narrowing the roles revokes every key of the service account that holds a permission the new roles do not grant.

### Archive a service account

Archive a service account to stop it, and every key it owns, from being used. Archiving retires a resource from use but keeps its record for later reads.

1. Go to [Daytona Service Accounts ↗](https://app.daytona.com/dashboard/service-accounts)
2. Open the actions of the service account
3. Click **Delete**

**CLI:**

```bash
daytona service-account delete SERVICE_ACCOUNT_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<id>` | Sets the service account to archive.<br />**Required**<br />**Format:** a service account ID |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Effects:** The request revokes every live key that the service account owns.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/service-accounts/SERVICE_ACCOUNT_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Effects:** The request revokes every live key that the service account owns.

## Organization API keys

Organization API keys are API keys that authenticate operations at the level of an organization, not of one project. Scoping a key to one level, an organization or a project, narrows what a leaked key can reach.

| **Resource**        | **Scope**                                                     | **Description**                             |
| ------------------- | ------------------------------------------------------------- | ------------------------------------------- |
| Audit logs          | **`read:audit`**                                              | View [audit logs](./audit-logs.md)      |
| Regions             | **`read:regions`**, **`write:regions`**, **`delete:regions`** | View, create, and delete the organization's dedicated regions |
| Runners             | **`read:runners`**, **`write:runners`**, **`delete:runners`** | View, enroll, and delete the runners of dedicated regions |
| Billing             | **`read:billing`**, **`write:billing`**                       | List [region price multipliers](./regions.md#list-region-price-multipliers). Other [billing](../platform/billing.md#permissions) requests require a signed-in user. |
| Spending            | **`read:spending`**                                           | View organization spending                  |
| Telemetry           | **`read:telemetry`**                                          | Read sandbox logs, traces, and metrics      |
| Projects | **`read:projects`**, **`write:projects`** | List, get, create, and rename [projects](./projects.md), with a key that a service account owns |
| Project API keys | **`read:project_api_keys`**, **`write:project_api_keys`**, **`delete:project_api_keys`** | List, get, create, and revoke project API keys, with a key that a service account owns |

1. Go to [Daytona API Keys ↗](https://app.daytona.com/dashboard/keys)
2. Open the **Organization API keys** tab
3. Click **Create Org Key**
4. Enter the name
5. Optionally, select the expiry date
6. Select **Restricted**
7. Select the permissions
8. Click **Create**
9. Copy the API key

**CLI:**

```bash
# Create
daytona org-key mint --org ORG_ID --name my-org-key --permission read:audit

# Create a key that a service account owns
daytona org-key mint --org ORG_ID --name my-provisioner-key --permission write:projects,write:project_api_keys \
  --service-account my-service-account \
  --assignable-project-permissions read:sandboxes,write:sandboxes \
  --expires 720h

# List
daytona org-key list --org ORG_ID

# Get
daytona org-key get KEY_ID

# Revoke
daytona org-key revoke KEY_ID

# Revoke, with the project API keys that the key created
daytona org-key revoke KEY_ID --revoke-minted-keys
```

| **Flag** | **Description** |
| --- | --- |
| `<id>` | Sets the organization API key to get or revoke.<br />**Required**<br />**Format:** an organization API key ID |
| `--name` | Sets the key name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 128 characters |
| `--permission` | Sets the organization permissions that the key holds.<br />**Required**<br />**Format:** a comma-separated list of organization API key scopes, repeatable<br />**Value:** `read:audit`, `read:billing`, `write:billing`, `read:spending`, `read:telemetry`, `read:regions`, `write:regions`, `delete:regions`, `read:runners`, `write:runners`, `delete:runners`, `read:projects`, `write:projects`, `read:project_api_keys`, `write:project_api_keys`, or `delete:project_api_keys` |
| `--expires` | Sets when the key expires.<br />**Required** with --service-account<br />**Default:** no expiry<br />**Maximum:** 365 days from now with --service-account<br />**Format:** an RFC 3339 timestamp, or a whole-second Go duration counted from now |
| `--service-account` | Sets the service account that owns the key.<br />**Default:** the signed-in user<br />**Format:** a service account ID or name<br />**Only with:** --assignable-project-permissions and --expires |
| `--assignable-project-permissions` | Sets the project permissions that the key can grant to the project API keys it creates.<br />**Required** with --service-account<br />**Minimum:** 1 permission<br />**Format:** a comma-separated list of [permission](#scopes) names, repeatable<br />**Only with:** --service-account |
| `--revoke-minted-keys` | Also revokes every active project API key that the key created.<br />**Only with:** a key that a service account owns |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Limits:** A project API key created with a key that a service account owns belongs to that service account, and it holds at most the assignable project permissions.
> - **Effects:** The response holds the secret token only once, so store it when the key is created.

**API:**

```bash
# Create
curl 'https://api.daytona.com/orgs/ORG_ID/api-keys' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
  "name": "my-org-key",
  "org_permissions": ["read:audit"]
}'

# Create a key that a service account owns
curl 'https://api.daytona.com/orgs/ORG_ID/api-keys' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
  "name": "my-provisioner-key",
  "org_permissions": ["write:projects", "write:project_api_keys"],
  "service_account_id": "SERVICE_ACCOUNT_ID",
  "assignable_project_permissions": ["read:sandboxes", "write:sandboxes"],
  "expires_at": "2027-06-30T00:00:00Z"
}'

# List
curl 'https://api.daytona.com/orgs/ORG_ID/api-keys' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

# Get
curl 'https://api.daytona.com/orgs/ORG_ID/api-keys/KEY_ID' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

# Revoke
curl 'https://api.daytona.com/orgs/ORG_ID/api-keys/KEY_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
# Revoke, with the project API keys that the key created
curl 'https://api.daytona.com/orgs/ORG_ID/api-keys/KEY_ID?revoke_minted_keys=true' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the key name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 128 characters |
| `org_permissions` | Sets the organization permissions that the key holds.<br />**Required**<br />**Minimum:** 1 permission<br />**Maximum:** the permissions that the caller holds<br />**Format:** a list of organization API key scopes<br />**Value:** `read:audit`, `read:billing`, `write:billing`, `read:spending`, `read:telemetry`, `read:regions`, `write:regions`, `delete:regions`, `read:runners`, `write:runners`, `delete:runners`, `read:projects`, `write:projects`, `read:project_api_keys`, `write:project_api_keys`, or `delete:project_api_keys` |
| `expires_at` | Sets when the key expires.<br />**Required** with service_account_id<br />**Default:** no expiry<br />**Maximum:** 365 days from now with service_account_id<br />**Format:** an RFC 3339 timestamp |
| `service_account_id` | Sets the service account that owns the key.<br />**Default:** the signed-in user<br />**Format:** a service account ID<br />**Only with:** assignable_project_permissions and expires_at |
| `assignable_project_permissions` | Sets the project permissions that the key can grant to the project API keys it creates.<br />**Required** with service_account_id<br />**Minimum:** 1 permission<br />**Format:** a list of [permission](#scopes) names<br />**Only with:** service_account_id |
| `revoke_minted_keys` | Also revokes every active project API key that the key created, as a query parameter of the revoke.<br />**Value:** `true`<br />**Only with:** a key that a service account owns |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot manage API keys or service accounts.
> - **Limits:** A project API key created with a key that a service account owns belongs to that service account, and it holds at most the assignable project permissions.
> - **Effects:** The response holds the secret token only once, so store it when the key is created.

## Permissions

API keys and service accounts are managed with organization permissions, which you can grant through an [organization role](./organizations.md#roles). A key can hold only the permissions its creator holds. The [audit logs](./audit-logs.md) record key creates, updates, and revocations, and service account changes.

| **Permission**                | **Grants**                                                          |
| ----------------------------- | ------------------------------------------------------------------- |
| **`read:project_api_keys`**   | List and get project API keys                                       |
| **`write:project_api_keys`**  | Create project API keys, and update and revoke the keys you created |
| **`delete:project_api_keys`** | Update and revoke keys that other members created                   |
| **`read:org_api_keys`**       | List and get organization API keys                                  |
| **`write:org_api_keys`**      | Create organization API keys                                        |
| **`delete:org_api_keys`**     | Revoke organization API keys                                        |
| **`read:service_accounts`**   | List and get service accounts                                       |
| **`write:service_accounts`**  | Create and update service accounts, and create their keys together with `write:project_api_keys` |
| **`delete:service_accounts`** | Archive service accounts, and update and revoke their keys          |
