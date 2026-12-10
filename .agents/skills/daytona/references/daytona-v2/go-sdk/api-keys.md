# API Keys (Go SDK)

Create and manage API keys for your projects.

API keys are secret tokens that authenticate requests to sandboxes and the other resources of a project. They let a program work with sandboxes without a person signing in, and their permissions limit what anyone with a leaked key can reach.

Daytona issues each project API key for exactly one project, with an explicit list of permissions, and confines its requests to both. A key that a member creates is revoked when the member leaves the organization or loses a permission that the key holds.

Use API keys to authenticate requests from code and from a terminal to the resources of a [project](./projects.md). See [authentication](./authentication.md) for how each request carries a key. Anyone who holds a key acts with its permissions until it expires or is revoked.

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
| `--permission` | Sets the permissions that the key holds.<br />**Required**<br />**Format:** a comma-separated list of permissions, repeatable<br />**Value:** the [project permissions](./api-keys.md#scopes) |
| `--expires` | Sets when the key expires.<br />**Default:** no expiry<br />**Format:** an RFC 3339 timestamp, or a whole-second Go duration counted from now |
| `--name` | Sets the key name.<br />**Default:** `default`<br />**Maximum:** 128 characters |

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

**Response:**

```json
{
  "id": "KEY_ID",
  "name": "my-api-key",
  "project_id": "PROJECT_ID",
  "key_prefix": "dtn_...",
  "token": "YOUR_API_KEY",
  "project_permissions": ["read:sandboxes", "write:sandboxes", "delete:sandboxes"],
  "created_at": "2026-09-10T12:00:00Z",
  "expires_at": "2027-01-01T00:00:00Z",
  "service_account_id": null,
  "sync_to_v0": false
}
```

| **Field** | **Description** |
| --- | --- |
| `project_permissions` | Sets the permissions that the key holds.<br />**Required**<br />**Minimum:** 1 permission<br />**Maximum:** the permissions that the caller holds |
| `expires_at` | Sets when the key expires.<br />**Default:** no expiry<br />**Format:** an RFC 3339 timestamp |
| `name` | Sets the key name.<br />**Default:** `"default"`<br />**Maximum:** 128 characters |
| `service_account_id` | Sets the service account that owns the key.<br />**Default:** the signed-in user<br />**Format:** a service account ID |
| `sync_to_v0` | Sets whether the v0 key sync copies the key to Daytona v0.<br />**Default:** `true` |

## Credentials

Bearer credentials are tokens that grant access to any party that presents them with a request. Possession alone is enough to use one, so each must be kept secret.

The bearer credentials of a project are its API keys and the session tokens of signed-in users. A session token acts as its person, and an API key acts as a program within the scopes it holds.

Send an API key from a program, and a session token for management requests made on behalf of a person. For requests at the level of an organization, use an [organization API key](#organization-api-keys) instead.

| **Credential** | **Description**                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **API KEY**    | A project API key created as described above. It authenticates SDK, toolbox, and sandbox requests, and the few management routes that accept it, such as [getting the current key](#get-current-api-key). This is the credential the SDKs and the `DAYTONA_API_KEY` variable carry. See [authentication](./authentication.md) for how to pass it to the SDKs, the CLI, and API requests.                                                                                             |
| **OIDC TOKEN** | The session token of a signed-in user (an OIDC bearer JWT, the credential the dashboard uses). Management routes that act on behalf of a person require it and reject API keys with `401`: creating, listing, and revoking keys, service accounts, [organizations](./organizations.md), [projects](./projects.md), and [billing](../platform/billing.md). Obtain it by signing in with the dashboard or `daytona login`; the CLI commands in those sections use the saved session for you. |

## Scopes

A scope is a permission that a credential carries, and it allows one kind of action, such as read, write, or delete, on one kind of resource. Scopes keep a credential to the access that its program needs, so a leaked credential reaches no more than that.

The scopes of a project API key are the actions that it performs on the resources of its project, except the read scope of limits, which covers the limits of the whole organization. A key that holds the write or delete scope of a resource also holds its read scope. The scopes stay fixed for the life of the key.

Select the scopes of a key when you [create it](#create-an-api-key), for only the resources and actions that its program needs. To change them later, create a new key and revoke the old one. A key needs at least one scope.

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
| Secrets            | **`read:secrets`**      | View [secrets](./secrets.md)                                   |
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

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/api-keys' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "project_api_keys": [
    {
      "id": "KEY_ID",
      "name": "my-api-key",
      "project_id": "PROJECT_ID",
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

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Get API key

Get an API key to read the record of a single key of a project by its ID. A get reads one resource by its identifier and changes nothing on the server.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/api-keys/KEY_ID' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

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

	key, err := client.CurrentAPIKey(ctx)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(key.Name, key.Context.ProjectName, key.Context.OrgName)
	fmt.Println(key.ProjectPermissions)
}
```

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

**Response:**

```json
{
  "access_token": "eyJ...",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300
}
```

| **Field** | **Description** |
| --- | --- |
| `grant_type` | Sets the grant type.<br />**Required**<br />**Value:** `urn:ietf:params:oauth:grant-type:token-exchange` |
| `subject_token` | Sets the session token to exchange.<br />**Required** |
| `subject_token_type` | Sets the type of the session token.<br />**Required**<br />**Value:** `urn:ietf:params:oauth:token-type:access_token` or `urn:ietf:params:oauth:token-type:jwt` |
| `project_id` | Sets the project that the access token acts in.<br />**Required**<br />**Format:** a project ID |

### Update an API key

Update an API key to change the setting that it keeps after creation. An update changes the settings of an existing resource without replacing it.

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

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/api-keys/KEY_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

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
| `--service-account` | Sets the service account that owns the key.<br />**Format:** a service account ID or name |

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
| `service_account_id` | Sets the service account that owns the key.<br />**Format:** a service account ID |

### List service accounts

List service accounts to see the service accounts of an organization with their names and roles. A list returns the stored records of one kind of resource, one page at a time.

**CLI:**

```bash
daytona service-account list --org ORG_ID
```

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/service-accounts' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Get a service account

Get a service account to read its details and roles by its ID. A get reads one resource by its identifier and changes nothing on the server.

**CLI:**

```bash
daytona service-account get SERVICE_ACCOUNT_ID
```

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/service-accounts/SERVICE_ACCOUNT_ID' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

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
| `--name` | Sets the new service account name.<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** letters, digits, hyphens, and underscores |
| `--role` | Replaces the roles of the service account.<br />**Format:** a comma-separated list of roles, repeatable<br />**Value:** [built-in role](./organizations.md#roles) IDs other than `admin`, or custom role UUIDs or names |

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

### Archive a service account

Archive a service account to stop it, and every key it owns, from being used. Archiving retires a resource from use but keeps its record for later reads.

1. Go to [Daytona Service Accounts ↗](https://app.daytona.com/dashboard/service-accounts)
2. Open the actions of the service account
3. Click **Delete**

**CLI:**

```bash
daytona service-account delete SERVICE_ACCOUNT_ID
```

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/service-accounts/SERVICE_ACCOUNT_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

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

# List
daytona org-key list --org ORG_ID

# Revoke
daytona org-key revoke KEY_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--name` | Sets the key name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 128 characters |
| `--permission` | Sets the organization permissions that the key holds.<br />**Required**<br />**Format:** a comma-separated list of organization API key scopes, repeatable<br />**Value:** `read:audit`, `read:billing`, `write:billing`, `read:spending`, `read:telemetry`, `read:regions`, `write:regions`, `delete:regions`, `read:runners`, `write:runners`, or `delete:runners` |
| `--expires` | Sets when the key expires.<br />**Default:** no expiry<br />**Format:** an RFC 3339 timestamp, or a whole-second Go duration counted from now |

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
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the key name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 128 characters |
| `org_permissions` | Sets the organization permissions that the key holds.<br />**Required**<br />**Minimum:** 1 permission<br />**Maximum:** the permissions that the caller holds<br />**Format:** a list of organization API key scopes<br />**Value:** `read:audit`, `read:billing`, `write:billing`, `read:spending`, `read:telemetry`, `read:regions`, `write:regions`, `delete:regions`, `read:runners`, `write:runners`, or `delete:runners` |
| `expires_at` | Sets when the key expires.<br />**Default:** no expiry<br />**Format:** an RFC 3339 timestamp |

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
