# Projects (Go SDK)

Create and manage projects within your organization.

Projects are groups of sandboxes and the resources and credentials they use, inside an organization. Organizations contain projects, and projects contain everything else. A project is the unit of isolation: it keeps its sandboxes and credentials apart from those of other projects.

Daytona scopes every resource and credential to exactly one project, and shares nothing between projects implicitly. The organization above them stays the unit of membership and billing. Every organization has a default project, which exists as long as the organization and cannot be renamed or deleted.

Use projects to keep sandboxes and credentials that must not reach each other apart within one [organization](./organizations.md). Start in the default project, and create another one for each group of sandboxes that needs its own credentials. A project is deleted only once it holds no resources, so remove its sandboxes and credentials first.

| **Concept**      | **Description**                                                                                                                      |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| **Organization** | The unit of membership and billing. Members, invitations, and credits belong to the organization. Contains any number of projects.   |
| **Project**      | The unit of isolation. Holds sandboxes, images, snapshots, volumes, secrets, registry credentials, and API keys.                     |
| **API key**      | Minted per project. Confined to that project and to its permission scopes; revoking a key takes effect immediately for new requests. |

### Project access

Project access is the set of rules that decides which members of an organization can reach the resources of a project. Access control allows the callers that its rules name and refuses everyone else, so a resource stays closed to everyone by default. One set of rules covers every resource of the project, instead of one rule for each.

The access of a member to a project comes from their organization role or project membership: the role decides what the member may do, and membership decides where. Organization admins can access every project, and every member can access the default project. Any other project is visible only to members who have been added to it.

Grant a member access to a non-default project by adding them to its [members](#project-members). To let a program reach the project instead of a person, add a [service account](#project-service-accounts) to it. To a member who is not on a project, the project does not exist: every request for it fails as if it were never created.

## Contents

- [Create projects](#create-projects)
- [Operations](#operations)
- [Project budgets](#project-budgets)
- [Lifecycle defaults](#lifecycle-defaults)
- [Sandbox limits](#sandbox-limits)
- [Project members](#project-members)
- [Project service accounts](#project-service-accounts)
- [Project secrets and registries](#project-secrets-and-registries)
- [Permissions](#permissions)

## Create projects

Create a project to set up a separate group for sandboxes and the credentials they use. Creation adds a new resource under a name that no other resource of its kind in the same scope holds.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click **Create Project**
3. Enter the name
4. Click **Create Project**

**CLI:**

```bash
daytona project create my-project --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<name>` | Sets the project name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters, other than default |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/projects' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "name": "my-project" }'
```

**Response:**

```json
{
  "id": "PROJECT_ID",
  "org_id": "ORG_ID",
  "name": "my-project",
  "default": false,
  "created_by": "USER_ID",
  "created_at": "2026-09-10T12:00:00Z",
  "updated_at": "2026-09-10T12:00:00Z"
}
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the project name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters, other than default |

## Operations

Operations on projects act on projects that already exist in an organization. They read what the organization holds and remove the projects it no longer needs.

### List projects

List projects to find the projects of an organization that the caller can access. A list returns the resources of one kind that the caller may see, often split into pages.

**CLI:**

```bash
daytona project list --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |
| `--cursor` | Continues from a previous page. |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/projects' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "projects": [
    {
      "id": "PROJECT_ID",
      "org_id": "ORG_ID",
      "name": "my-project",
      "default": false,
      "created_by": "USER_ID",
      "created_at": "2026-09-10T12:00:00Z",
      "updated_at": "2026-09-10T12:00:00Z"
    },
    {
      "id": "DEFAULT_PROJECT_ID",
      "org_id": "ORG_ID",
      "name": "default",
      "default": true,
      "created_by": null,
      "created_at": "2026-09-01T09:00:00Z",
      "updated_at": "2026-09-01T09:00:00Z"
    }
  ]
}
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Select project

Select a project to make it the target of the commands that follow. A selection is a default that a client keeps between commands, so each command does not have to name its target.

**CLI:**

```bash
daytona project use PROJECT_ID
```

### Get by ID

Get a project to read its name and whether it is the default one. A get is a read of one resource by its unique identifier, which returns its current state and changes nothing.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project

**CLI:**

```bash
daytona project get PROJECT_ID
```

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

### Rename projects

Rename a project to give it a name that matches its current use. A rename changes the name of a resource and keeps its identifier, so references by ID keep working.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Open the actions of the project
3. Click **Rename**
4. Enter the new name
5. Click **Save**

**CLI:**

```bash
daytona project update PROJECT_ID --name my-renamed-project --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--name` | Sets the new project name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters, other than default |

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID' \
  --request PATCH \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "name": "my-renamed-project" }'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the new project name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters, other than default |

### Delete projects

Delete a project to remove it from its organization once its work is done. Deletion removes a resource permanently, and a later request that names it finds nothing.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Open the actions of the project
3. Click **Delete**

**CLI:**

```bash
daytona project delete PROJECT_ID --org ORG_ID
```

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

## Project budgets

Project budgets are spending limits on everything that a project runs. A spending limit stops new usage once spend reaches it, so costs stay within a planned amount. It bounds spend over a period, unlike a quota, which bounds how much of a resource is in use at one time.

The budget of a project caps its spend in each calendar month, in UTC, at list price and before credits. When the month-to-date spend reaches the budget, the project is held until the start of the next month, or until the budget is raised above the spend or removed.

Set a budget on each project whose spend must stop at a fixed monthly amount. Expect a held project to refuse to start any sandbox, and its running sandboxes to end after the grace period of the organization, as the table shows. Spend is checked periodically and can lag usage by several minutes.

| **Running sandbox** | **After the grace period**                                                                                                                         |
| ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Persistent**      | It is stopped.                                                                                                                                     |
| **Ephemeral**       | It is deleted.                                                                                                                                     |
| **macOS**           | It keeps running on its prepaid Mac reservation until the paid period ends, because a renewal fails while the project is held.                     |

### Get a project budget

Get a project budget to compare this month's spend with the monthly budget. A get reads the current state of a resource and changes nothing on the server.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project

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

	budget, err := client.ProjectBudget(ctx)
	if err != nil {
		log.Fatal(err)
	}
	if budget.MonthlyLimitCents == nil {
		fmt.Println("The project has no budget")
	} else if budget.SpentCents != nil {
		fmt.Printf("Spent %d of %d cents\n", *budget.SpentCents, *budget.MonthlyLimitCents)
	} else {
		fmt.Printf("No spend reported yet against %d cents\n", *budget.MonthlyLimitCents)
	}
}
```

### Set a project budget

Set a project budget to cap its monthly spend, or to replace the current one. A budget is an upper limit on spend over a set period, checked against the actual spend while it accrues.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Click **Set budget** or **Edit budget**
4. Enter the **Monthly budget**
5. Click **Save**

**CLI:**

```bash
# The argument is optional; omit it to use the selected project
daytona project budget set PROJECT_ID --monthly-usd 500
```

| **Flag** | **Description** |
| --- | --- |
| `--monthly-usd` | Sets the monthly budget in US dollars.<br />**Required**<br />**Minimum:** `1.00`<br />**Maximum:** `1000000000`<br />**Format:** a dollar amount with at most two decimals |

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/budget' \
  --request PUT \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{ "monthly_limit_cents": 50000 }'
```

| **Field** | **Description** |
| --- | --- |
| `monthly_limit_cents` | Sets the monthly budget in US cents.<br />**Required**<br />**Minimum:** `100`<br />**Maximum:** `100000000000` |

### Remove a project budget

Remove a project budget to stop capping the monthly spend of the project. A removal deletes the limit itself, so spend is no longer checked against it.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Click **Remove budget**
4. Click **Remove**

**CLI:**

```bash
# The argument is optional; omit it to use the selected project
daytona project budget remove PROJECT_ID
```

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/budget' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

## Lifecycle defaults

Lifecycle defaults are the timeouts that a new sandbox receives when its create request leaves them out. They limit how long a sandbox runs or stays idle when its creator sets no limit.

### Get lifecycle defaults

Get lifecycle defaults to see the timeouts that new sandboxes in a project receive. A default is the value that a setting takes when nothing sets it explicitly, and any explicit value overrides it.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Open the **Settings** tab

**CLI:**

```bash
# The argument is optional; omit it to use the selected project
daytona project lifecycle get PROJECT_ID
```

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/lifecycle-policy' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

The following response is abridged to the effective defaults of ephemeral Linux sandboxes and the platform defaults of macOS sandboxes. The full response also has the stored persistent defaults, and the effective defaults of persistent Linux sandboxes and of Windows and GPU sandboxes.

**Response:**

```json
{
  "policy": {
    "ephemeral": { "timeout_seconds": 1800, "idle_timeout_seconds": 600 }
  },
  "effective": {
    "linux": {
      "ephemeral": { "timeout_seconds": 1800, "on_timeout": "delete", "timeout_source": "project", "timeout_capped": false, "idle_timeout_seconds": 600, "on_idle_timeout": "delete" }
    },
    "macos": {
      "ephemeral": { "timeout_seconds": null, "on_timeout": null, "timeout_source": "none", "timeout_capped": false, "idle_timeout_seconds": null, "on_idle_timeout": null },
      "persistent": { "timeout_seconds": null, "on_timeout": null, "timeout_source": "none", "timeout_capped": false, "idle_timeout_seconds": null, "on_idle_timeout": null }
    }
  }
}
```

### Update lifecycle defaults

Update lifecycle defaults to change the timeouts that new sandboxes in a project receive. An update changes the stored settings of a resource without creating the resource again.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Open the **Settings** tab
4. Click the edit button of **Ephemeral sandboxes** or **Persistent sandboxes**
5. Enter the **Timeout (seconds)**
6. Select the **Timeout action** of persistent sandboxes
7. Enter the **Idle timeout (seconds)**
8. Select the **Idle timeout action** of persistent sandboxes
9. Select the **Wake on request** checkbox of persistent sandboxes
10. Click **Save**

**CLI:**

```bash
# The argument is optional; omit it to use the selected project
daytona project lifecycle set PROJECT_ID \
  --ephemeral-timeout 30m --ephemeral-idle-timeout 10m \
  --persistent-timeout 2h --persistent-on-timeout pause --persistent-wake-on-request
```

| **Flag** | **Description** |
| --- | --- |
| `--clear-ephemeral` | Clears the stored defaults for ephemeral sandboxes. |
| `--clear-persistent` | Clears the stored defaults for persistent sandboxes. |
| `--ephemeral-idle-timeout` | Sets the time without activity before an ephemeral sandbox is deleted.<br />**Minimum:** `1m`<br />**Maximum:** `2147483647s`<br />**Format:** a Go duration in whole seconds |
| `--ephemeral-timeout` | Sets how long an ephemeral sandbox runs before it is deleted.<br />**Minimum:** `1s`<br />**Maximum:** the organization's [timeout cap](./organizations.md#set-the-timeout-cap)<br />**Format:** a Go duration in whole seconds |
| `--persistent-idle-timeout` | Sets the time without activity before --persistent-on-idle-timeout fires.<br />**Minimum:** `1m`<br />**Maximum:** `2147483647s`<br />**Format:** a Go duration in whole seconds |
| `--persistent-on-idle-timeout` | Sets the action when --persistent-idle-timeout elapses.<br />**Value:** `delete`, `stop`, or `pause` |
| `--persistent-on-timeout` | Sets the action when --persistent-timeout elapses.<br />**Default:** `pause` for a Linux sandbox<br />**Value:** `delete`, `stop`, or `pause` |
| `--persistent-timeout` | Sets how long a persistent sandbox runs before --persistent-on-timeout fires.<br />**Minimum:** `1s`<br />**Maximum:** the organization's [timeout cap](./organizations.md#set-the-timeout-cap)<br />**Format:** a Go duration in whole seconds |
| `--persistent-wake-on-request` | Wakes a stopped persistent Linux sandbox when a toolbox, SSH, or private preview request reaches it.<br />**Default:** `false` |

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/lifecycle-policy' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{
    "ephemeral": { "timeout_seconds": 1800, "idle_timeout_seconds": 600 },
    "persistent": { "timeout_seconds": 7200, "on_timeout": "pause", "wake_on_request": true }
  }'
```

| **Field** | **Description** |
| --- | --- |
| `ephemeral` | Replaces the stored defaults for ephemeral sandboxes.<br />**Value:** `null` for no stored defaults |
| `ephemeral.timeout_seconds` | Sets how many seconds a sandbox runs before it is deleted.<br />**Minimum:** `1`<br />**Maximum:** the organization's [timeout cap](./organizations.md#set-the-timeout-cap)<br />**Value:** `null` for the platform default |
| `ephemeral.idle_timeout_seconds` | Sets how many idle seconds pass before a sandbox is deleted.<br />**Minimum:** `60`<br />**Maximum:** `2147483647`<br />**Value:** `null` for no idle timeout |
| `persistent` | Replaces the stored defaults for persistent sandboxes.<br />**Value:** `null` for no stored defaults |
| `persistent.timeout_seconds` | Sets how many seconds a sandbox runs before on_timeout fires.<br />**Minimum:** `1`<br />**Maximum:** the organization's [timeout cap](./organizations.md#set-the-timeout-cap)<br />**Value:** `null` for the platform default |
| `persistent.on_timeout` | Sets the action when the timeout elapses.<br />**Default:** `"pause"` for a Linux sandbox<br />**Value:** `"delete"`, `"stop"`, or `"pause"` |
| `persistent.idle_timeout_seconds` | Sets how many idle seconds pass before on_idle_timeout fires.<br />**Minimum:** `60`<br />**Maximum:** `2147483647`<br />**Value:** `null` for no idle timeout |
| `persistent.on_idle_timeout` | Sets the action when the idle timeout elapses.<br />**Value:** `"delete"`, `"stop"`, or `"pause"` |
| `persistent.wake_on_request` | Wakes a stopped Linux sandbox when a request reaches it.<br />**Default:** `false` |

## Sandbox limits

Sandbox limits cap the number of sandboxes that a group of users can run, and the number of images it can build, at one time. Each limit is a ceiling, not a reservation: reaching it refuses new work, but nothing is set aside.

### Get sandbox limits

Get sandbox limits to see how many sandboxes a project may run and how many images it may build at once, and how many it uses now. A usage figure is the current count that a limit is checked against.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Open the **Settings** tab

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/limits' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "sandboxes": {
    "concurrent": { "limit": 20, "usage": 4 },
    "total": { "limit": null, "usage": 9 },
    "persistent": { "limit": null, "usage": 2 }
  },
  "image_builds": {
    "concurrent": { "limit": 2, "usage": 1 }
  }
}
```

### Update sandbox limits

Update sandbox limits to change how many sandboxes a project may run and how many images it may build at once. An update changes the stored settings of a resource without creating the resource again.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Open the **Settings** tab
4. Click the edit button of **Sandbox Limits**
5. Enter the **Concurrent sandboxes** limit
6. Enter the **Concurrent image builds** limit
7. Click **Save**

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/limits' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{ "max_concurrent_vms": 20, "max_concurrent_builds": 2 }'
```

| **Field** | **Description** |
| --- | --- |
| `max_concurrent_builds` | Sets the number of image builds that the project may run at one time.<br />**Minimum:** `0`<br />**Maximum:** `2147483647`<br />**Value:** `null` for no project limit |
| `max_concurrent_vms` | Sets the number of sandboxes that the project may run at one time.<br />**Minimum:** `0`<br />**Maximum:** `2147483647`<br />**Value:** `null` for no project limit |

## Project members

Project members are the organization members who have been added to a project. A membership list names the users who belong to a group, and access checks read it to decide which users may reach the resources of the group.

### List project members

List project members to see who can access a project. A list reads the entries of a collection one page at a time and changes nothing on the server.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project

**CLI:**

```bash
daytona project member list --project PROJECT_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |
| `--cursor` | Continues from a previous page. |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/members' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "members": [
    {
      "user_id": "USER_ID",
      "email": "jane@example.com",
      "name": "Jane Doe",
      "implicit": false,
      "added_at": "2026-09-10T12:00:00Z"
    }
  ]
}
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Add project members

Add project members to give organization members access to a project. Membership in a group grants a user the access that the group holds, until the user is removed from it.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Click **Add Members**
4. Select the members
5. Click **Add members**

**CLI:**

```bash
daytona project member add USER_ID --project PROJECT_ID --org ORG_ID

daytona project member add --bulk USER_ID_1,USER_ID_2 --project PROJECT_ID --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<user>` | Sets the member to add.<br />**Format:** a user ID, email, or name |
| `--bulk` | Adds several members in one request.<br />**Minimum:** 1 member<br />**Maximum:** 200 members<br />**Format:** a comma-separated list of user IDs, emails, or names |

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/members' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "user_ids": ["USER_ID_1", "USER_ID_2"] }'
```

**Response:**

```json
{ "added_user_ids": ["USER_ID_1", "USER_ID_2"] }
```

| **Field** | **Description** |
| --- | --- |
| `user_ids` | Sets the users to add.<br />**Required**<br />**Minimum:** 1 user ID<br />**Maximum:** 200 user IDs<br />**Format:** a list of user IDs |

### Remove project members

Remove a project member to take away their access to the project's resources. Removal from a group ends the access that the group granted to that user.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Open the actions of the member
4. Click **Remove from project**
5. Click **Remove**

**CLI:**

```bash
daytona project member remove USER_ID --project PROJECT_ID --org ORG_ID
```

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/members/USER_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

## Project service accounts

Project service accounts are the [service accounts](./api-keys.md#service-accounts) that can hold API keys in a project. A service account is an identity for software rather than a person, and programs sign in as it with keys.

### List project service accounts

List project service accounts to see which service accounts can hold API keys in a project. A list reads a collection page by page and changes nothing.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project

**CLI:**

```bash
daytona project service-account list --project PROJECT_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |
| `--cursor` | Continues from a previous page. |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/service-accounts' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Add project service accounts

Add a service account to a project to let it hold API keys in that project. Adding an identity to a group lets the identity reach everything that the group holds.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Click **Add Service Accounts**
4. Select the service accounts
5. Click **Add service accounts**

**CLI:**

```bash
daytona project service-account add SERVICE_ACCOUNT_ID --project PROJECT_ID --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<service-account>` | Sets the service account to add.<br />**Required**<br />**Format:** a service account ID or name |

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/service-accounts' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "service_account_id": "SERVICE_ACCOUNT_ID" }'
```

| **Field** | **Description** |
| --- | --- |
| `service_account_id` | Sets the service account to add.<br />**Required**<br />**Format:** a service account ID |

### Remove project service accounts

Remove a service account from a project to end its access there. Removing an identity from a group cuts it off from everything that the group let it reach.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Open the actions of the service account
4. Click **Remove from project**
5. Click **Remove**

**CLI:**

```bash
daytona project service-account remove SERVICE_ACCOUNT_ID --project PROJECT_ID --org ORG_ID
```

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/service-accounts/SERVICE_ACCOUNT_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

## Project secrets and registries

Project secrets and registries are the credentials that a project stores for its sandboxes. [Secrets](./secrets.md) serve the external services that sandbox code calls, and [registry credentials](./registries.md) the private registries that sandbox images come from. A stored credential stays apart from the code and images that use it, so neither of them has to contain it.

Secrets and registry credentials belong to a project and are deleted together with it. Both are encrypted at rest, and no read returns the secret part of a credential after it is stored, not even to its creator.

Store a secret or a registry credential in the project whose sandboxes use it, and manage it on its own page. A project never sees the credentials of another, so a credential that two projects need is stored in each of them.

## Permissions

Projects and their budgets, members, and service accounts are governed by organization permissions, which you can grant through an [organization role](./organizations.md#roles). A project API key or project access token reads the budget of its own project with the project spending permission.

Changing a lifecycle default whose action is delete also requires the permission to delete sandboxes. A project response names its creator only when the caller holds the permission to read members. Adding a service account to a project, or removing it, requires every permission that the service account holds. The [audit logs](./audit-logs.md) record project creates, updates, and deletes. They also record changes to project budgets, members, and service accounts.

| **Permission**               | **Grants**                                                                          |
| ---------------------------- | ----------------------------------------------------------------------------------- |
| **`read:projects`**          | List and get projects, their lifecycle defaults, and their sandbox limits           |
| **`write:projects`**         | Create and rename projects and change their lifecycle defaults and sandbox limits   |
| **`delete:projects`**        | Delete projects                                                                     |
| **`read:budgets`**           | Get project budgets                                                                 |
| **`write:budgets`**          | Set and remove project budgets                                                      |
| **`read:spending`**          | Get the budget of the project of the API key or access token, and the [spending](../platform/billing.md#spending) of the project of the API key |
| **`read:members`**           | List project members                                                                |
| **`write:members`**          | Add and remove project members                                                      |
| **`read:service_accounts`**  | List project service accounts                                                       |
| **`write:service_accounts`** | Add and remove project service accounts                                             |
