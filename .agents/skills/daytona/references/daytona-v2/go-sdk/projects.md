# Projects (Go SDK)

Create and manage projects within your organization.

Projects are groups of sandboxes and the resources and credentials they use, inside an organization. Organizations contain projects, and projects contain everything else. A project is the unit of isolation: it keeps its sandboxes and credentials apart from those of other projects.

Daytona scopes every resource and credential to exactly one project, and shares nothing between projects implicitly. The organization above them stays the unit of membership and billing. Every organization has a default project alongside the projects that its members create.

Use projects to keep sandboxes and credentials that must not reach each other apart within one [organization](./organizations.md). Start in the default project, and create another one for each group of sandboxes that needs its own credentials. A mistake or a leaked credential in one project then stays within that project.

| **Concept**      | **Description**                                                                                                                      |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| **Organization** | The unit of membership and billing. Members, invitations, and credits belong to the organization. Contains projects up to its [organization limit](./limits.md#organization-limits). |
| **Project**      | The unit of isolation. Holds sandboxes, images, snapshots, volumes, secrets, registry credentials, and API keys.                     |
| **API key**      | Minted per project. Confined to that project and to its permission scopes; revoking a key takes effect immediately for new requests. |

## Contents

- [Create projects](#create-projects)
- [Operations](#operations)
- [Project budgets](#project-budgets)
- [Lifecycle defaults](#lifecycle-defaults)
- [Project limits](#project-limits)
- [Access](#access)
- [Project members](#project-members)
- [Project service accounts](#project-service-accounts)
- [Project secrets and registries](#project-secrets-and-registries)
- [Permissions](#permissions)

## Create projects

Create a project to set up a separate group for sandboxes and the credentials they use. Creation adds a new resource to a collection, where later requests find it by its ID.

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

> **Notes:**
>
> - **Limits:** An organization holds a limited number of projects. To raise the limit, contact support.
> - **Effects:** The request adds you as a member of the new project.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/projects' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "name": "my-project" }'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the project name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters, other than default |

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

| **Response field** | **Description** |
| --- | --- |
| `id` | ID of the project.<br />**Format:** a UUID |
| `org_id` | ID of the organization that holds the project.<br />**Format:** a UUID |
| `name` | Name of the project. |
| `default` | Flag that marks the default project of the organization. |
| `created_by` | ID of the user who created the project.<br />**Optional**<br />**Format:** a UUID |
| `created_at` | Time when the project was created.<br />**Format:** an RFC 3339 timestamp |
| `updated_at` | Time when the project was last updated.<br />**Format:** an RFC 3339 timestamp |

> **Notes:**
>
> - **Limits:** An organization holds a limited number of projects. To raise the limit, contact support.
> - **Effects:** The request adds you as a member of the new project.

### Create projects in a BYOC region

Create a project in a [BYOC region](./bring-your-own-compute.md) to run all of its sandboxes on the hosts of that region, apart from every other project of the organization.

**CLI:**

```bash
daytona project create my-project --org ORG_ID --region {regionId}
```

| **Flag** | **Description** |
| --- | --- |
| `<name>` | Sets the project name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters, other than default |
| `--region` | Sets the region that the project runs in.<br />**Default:** the regions of Daytona<br />**Format:** a BYOC region ID of the organization that no project uses and that is not the default region of the organization or of a project |

> **Notes:**
>
> - **Prerequisites:** You must have permission to manage the regions of the organization.
> - **Effects:** The project creates sandboxes only in the region, and no other project can use the region. The region of the project cannot change later.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/projects' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "name": "my-project", "region_id": "{regionId}" }'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the project name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters, other than default |
| `region_id` | Sets the region that the project runs in.<br />**Default:** `null`, which uses the regions of Daytona<br />**Format:** a BYOC region ID of the organization that no project uses and that is not the default region of the organization or of a project |

> **Notes:**
>
> - **Prerequisites:** You must have permission to manage the regions of the organization.
> - **Effects:** The project creates sandboxes only in the region, and no other project can use the region. The region of the project, in its region_id field, cannot change later.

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
| `--cursor` | Continues from a previous page.<br />**Format:** the cursor that the previous page prints |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/projects' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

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
  ],
  "next_cursor": null
}
```

| **Response field** | **Description** |
| --- | --- |
| `projects[].id` | ID of the project.<br />**Format:** a UUID |
| `projects[].org_id` | ID of the organization that holds the project.<br />**Format:** a UUID |
| `projects[].name` | Name of the project. |
| `projects[].default` | Flag that marks the default project of the organization. |
| `projects[].created_by` | ID of the user who created the project.<br />**Optional**<br />**Format:** a UUID |
| `projects[].created_at` | Time when the project was created.<br />**Format:** an RFC 3339 timestamp |
| `projects[].updated_at` | Time when the project was last updated.<br />**Format:** an RFC 3339 timestamp |
| `next_cursor` | Cursor of the next page.<br />**Optional**<br />**Value:** `null` for the last page |

### Search projects

Search projects to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

**CLI:**

```bash
daytona project search web --sort updated_at --order desc --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `[query]` | Matches free text against any part of the name, ignoring letter case. |
| `--all` | Follows every page until the results are exhausted. |
| `--created-end-at` | Matches the projects created before this time.<br />**Format:** an RFC 3339 timestamp |
| `--created-start-at` | Matches the projects created at or after this time.<br />**Format:** an RFC 3339 timestamp |
| `--cursor` | Continues from a previous page.<br />**Format:** the cursor that a previous page with the same filters and sort prints |
| `--id` | Matches the projects with these IDs.<br />**Maximum:** 50 IDs<br />**Format:** a comma-separated list of project IDs, repeatable |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `--name` | Matches one project name exactly. |
| `--name-prefix` | Matches the names that start with this prefix, with letter case. |
| `--order` | Sets the sort order.<br />**Default:** `asc`<br />**Value:** `asc` or `desc` |
| `--sort` | Sets the sort field.<br />**Default:** `name`<br />**Value:** `name`, `created_at`, or `updated_at` |
| `--updated-end-at` | Matches the projects last updated before this time.<br />**Format:** an RFC 3339 timestamp |
| `--updated-start-at` | Matches the projects last updated at or after this time.<br />**Format:** an RFC 3339 timestamp |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot search projects.
> - **Effects:** Results can lag briefly behind a change, so [get a project by ID](#get-by-id) when you need its current state.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORG_ID/projects/search?q=web&sort=updated_at&order=desc' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `created_end_at` | Matches the projects created before this time.<br />**Format:** an RFC 3339 timestamp |
| `created_start_at` | Matches the projects created at or after this time.<br />**Format:** an RFC 3339 timestamp |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of a previous page with the same filters and sort |
| `ids` | Matches the projects with these IDs.<br />**Maximum:** 50 IDs<br />**Format:** a comma-separated list of project IDs |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `name` | Matches one project name exactly. |
| `name_prefix` | Matches the names that start with this prefix, with letter case. |
| `order` | Sets the sort order.<br />**Default:** `"asc"`<br />**Value:** `asc` or `desc` |
| `q` | Matches free text against any part of the name, ignoring letter case. |
| `sort` | Sets the sort field.<br />**Default:** `"name"`<br />**Value:** `name`, `created_at`, or `updated_at` |
| `updated_end_at` | Matches the projects last updated before this time.<br />**Format:** an RFC 3339 timestamp |
| `updated_start_at` | Matches the projects last updated at or after this time.<br />**Format:** an RFC 3339 timestamp |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in, because an API key cannot search projects.
> - **Effects:** Results can lag briefly behind a change, so [get a project by ID](#get-by-id) when you need its current state.

### Select project

Select a project to make it the target of the commands that follow. A selection is a default that a client keeps between commands, so each command does not have to name its target.

1. Go to [Daytona Dashboard ↗](https://app.daytona.com/dashboard)
2. Select the project in the header switcher

**CLI:**

```bash
daytona project use PROJECT_ID
```

| **Flag** | **Description** |
| --- | --- |
| `[id\|name]` | Sets the project to select.<br />**Format:** a project ID or name |

> **Notes:**
>
> - **Effects:** The CLI keeps one selected project for each organization, and --project or DAYTONA_PROJECT overrides it for one command.

### Get by ID

Get a project to read its name and whether it is the default one. A get is a read of one resource by its unique identifier, which returns its current state and changes nothing.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project

**CLI:**

```bash
daytona project get PROJECT_ID
```

| **Flag** | **Description** |
| --- | --- |
| `[id\|name]` | Sets the project to show.<br />**Format:** a project ID or name |

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

### Rename projects

Rename a project to give it a name that matches its current use. A rename changes the name of a resource and keeps its ID, so references by ID keep working.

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
| `<id\|name>` | Sets the project to rename.<br />**Required**<br />**Format:** a project ID or name |
| `--name` | Sets the new project name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters, other than default |

> **Notes:**
>
> - **Compatibility:** The default project cannot be renamed.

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

> **Notes:**
>
> - **Compatibility:** The default project cannot be renamed.

### Delete projects

Delete a project to remove it from its organization once its work is done. Deletion removes a resource permanently, and a later request that names it finds nothing.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Open the actions of the project
3. Click **Delete**

**CLI:**

```bash
daytona project delete PROJECT_ID --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<id\|name>` | Sets the project to delete.<br />**Required**<br />**Format:** a project ID or name |

> **Notes:**
>
> - **Prerequisites:** The project must hold no sandboxes, volumes, images, or snapshots.
> - **Compatibility:** The default project cannot be deleted.
> - **Effects:** The request also deletes the secrets and registry credentials of the project and revokes its API keys.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Prerequisites:** The project must hold no sandboxes, volumes, images, or snapshots.
> - **Compatibility:** The default project cannot be deleted.
> - **Effects:** The request also deletes the secrets and registry credentials of the project and revokes its API keys.

## Project budgets

Project budgets are spending limits on everything that a project runs. A spending limit stops new usage once spend reaches it, so costs stay within a planned amount. It bounds spend over a period, unlike a quota, which bounds how much of a resource is in use at one time.

The budget of a project is the amount that the project may spend in each budget period, across everything that it runs. Reaching it places the project on a hold, which stops new usage from adding to its spend.

Set a budget on each project whose spend must stop at a planned amount. The table shows what a hold does to the sandboxes that run in the project. Costs then stay close to the plan even when a workload runs longer than expected.

| **Running sandbox** | **After the grace period**                                                                                                                         |
| ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Persistent**      | It is stopped.                                                                                                                                     |
| **Ephemeral**       | It is deleted.                                                                                                                                     |
| **macOS**           | It keeps running on its prepaid Mac reservation until the paid period ends, because a renewal fails while the project is held.                     |

### Get a project budget

Get a project budget to compare the spend of the current period with the budget. A get reads the current state of a resource and changes nothing on the server.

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

	budget, err := client.ProjectBudget(ctx) // [!code highlight] [!code word:ProjectBudget:1]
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

> **Notes:**
>
> - **Compatibility:** The request works only on the project of the API key.
> - **Effects:** The spend in the response lags usage by several minutes.

### Set a project budget

Set a project budget to cap its spend, or to replace the current one. A budget is an upper limit on spend over a set period, checked against the actual spend while it accrues.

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
| `[id\|name]` | Sets the project whose budget to set.<br />**Format:** a project ID or name |
| `--monthly-usd` | Sets the monthly budget in US dollars.<br />**Required**<br />**Minimum:** `1.00`<br />**Maximum:** `1000000000`<br />**Format:** a dollar amount with at most two decimals |

> **Notes:**
>
> - **Prerequisites:** The plan of the organization must include project budgets.
> - **Limits:** A hold lasts until the next UTC month starts, unless the budget is raised or removed first. Spend is checked periodically, so a hold can start after the spend has passed the budget.
> - **Effects:** Raising the budget above this month's spend releases the hold at once, and sandboxes that the hold stopped stay stopped.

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

> **Notes:**
>
> - **Prerequisites:** The plan of the organization must include project budgets.
> - **Limits:** A hold lasts until the next UTC month starts, unless the budget is raised or removed first. Spend is checked periodically, so a hold can start after the spend has passed the budget.
> - **Effects:** Raising the budget above this month's spend releases the hold at once, and sandboxes that the hold stopped stay stopped.

### Remove a project budget

Remove a project budget to stop capping the spend of the project. A removal deletes the limit itself, so spend is no longer checked against it.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Click **Remove budget**

**CLI:**

```bash
# The argument is optional; omit it to use the selected project
daytona project budget remove PROJECT_ID
```

| **Flag** | **Description** |
| --- | --- |
| `[id\|name]` | Sets the project whose budget to remove.<br />**Format:** a project ID or name |

> **Notes:**
>
> - **Effects:** The request releases the hold at once, and sandboxes that the hold stopped stay stopped.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/budget' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Effects:** The request releases the hold at once, and sandboxes that the hold stopped stay stopped.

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

| **Flag** | **Description** |
| --- | --- |
| `[id\|name]` | Sets the project whose lifecycle defaults to show.<br />**Format:** a project ID or name |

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
      "ephemeral": { "timeout_seconds": 1800, "on_timeout": "delete", "timeout_source": "project", "timeout_capped": false, "idle_timeout_seconds": 600, "on_idle_timeout": "delete", "wake_on_request": false }
    },
    "macos": {
      "ephemeral": { "timeout_seconds": null, "on_timeout": null, "timeout_source": "none", "timeout_capped": false, "idle_timeout_seconds": null, "on_idle_timeout": null, "wake_on_request": false },
      "persistent": { "timeout_seconds": null, "on_timeout": null, "timeout_source": "none", "timeout_capped": false, "idle_timeout_seconds": null, "on_idle_timeout": null, "wake_on_request": false }
    }
  }
}
```

| **Response field** | **Description** |
| --- | --- |
| `policy.ephemeral.timeout_seconds` | Stored maximum lifetime of an ephemeral sandbox, in seconds.<br />**Optional**<br />**Value:** `null` for the platform default |
| `policy.ephemeral.idle_timeout_seconds` | Stored idle time before an ephemeral sandbox is deleted, in seconds.<br />**Optional**<br />**Value:** `null` for no idle timeout |
| `effective.linux.ephemeral.timeout_seconds` | Effective maximum lifetime of a new sandbox, in seconds.<br />**Optional**<br />**Value:** `null` for no maximum lifetime |
| `effective.linux.ephemeral.on_timeout` | Effective action when the maximum lifetime elapses.<br />**Optional**<br />**Value:** `delete`, `stop`, or `pause` |
| `effective.linux.ephemeral.timeout_source` | Source of the effective maximum lifetime.<br />**Value:** `project`, `platform`, or `none` |
| `effective.linux.ephemeral.timeout_capped` | Flag that marks a project default lowered to the organization's timeout cap. |
| `effective.linux.ephemeral.idle_timeout_seconds` | Effective idle time before on_idle_timeout fires, in seconds.<br />**Optional**<br />**Value:** `null` for no idle timeout |
| `effective.linux.ephemeral.on_idle_timeout` | Effective action when the idle timeout elapses.<br />**Optional**<br />**Value:** `delete`, `stop`, or `pause` |
| `effective.linux.ephemeral.wake_on_request` | Flag that marks a stopped sandbox that an incoming request may wake. |
| `effective.macos.ephemeral.timeout_seconds` | Effective maximum lifetime of a new sandbox, in seconds.<br />**Optional**<br />**Value:** `null` for no maximum lifetime |
| `effective.macos.ephemeral.on_timeout` | Effective action when the maximum lifetime elapses.<br />**Optional**<br />**Value:** `delete`, `stop`, or `pause` |
| `effective.macos.ephemeral.timeout_source` | Source of the effective maximum lifetime.<br />**Value:** `project`, `platform`, or `none` |
| `effective.macos.ephemeral.timeout_capped` | Flag that marks a project default lowered to the organization's timeout cap. |
| `effective.macos.ephemeral.idle_timeout_seconds` | Effective idle time before on_idle_timeout fires, in seconds.<br />**Optional**<br />**Value:** `null` for no idle timeout |
| `effective.macos.ephemeral.on_idle_timeout` | Effective action when the idle timeout elapses.<br />**Optional**<br />**Value:** `delete`, `stop`, or `pause` |
| `effective.macos.ephemeral.wake_on_request` | Flag that marks a stopped sandbox that an incoming request may wake. |
| `effective.macos.persistent.timeout_seconds` | Effective maximum lifetime of a new sandbox, in seconds.<br />**Optional**<br />**Value:** `null` for no maximum lifetime |
| `effective.macos.persistent.on_timeout` | Effective action when the maximum lifetime elapses.<br />**Optional**<br />**Value:** `delete`, `stop`, or `pause` |
| `effective.macos.persistent.timeout_source` | Source of the effective maximum lifetime.<br />**Value:** `project`, `platform`, or `none` |
| `effective.macos.persistent.timeout_capped` | Flag that marks a project default lowered to the organization's timeout cap. |
| `effective.macos.persistent.idle_timeout_seconds` | Effective idle time before on_idle_timeout fires, in seconds.<br />**Optional**<br />**Value:** `null` for no idle timeout |
| `effective.macos.persistent.on_idle_timeout` | Effective action when the idle timeout elapses.<br />**Optional**<br />**Value:** `delete`, `stop`, or `pause` |
| `effective.macos.persistent.wake_on_request` | Flag that marks a stopped sandbox that an incoming request may wake. |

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
| `[id\|name]` | Sets the project whose lifecycle defaults to replace.<br />**Format:** a project ID or name |
| `--clear-ephemeral` | Clears the stored defaults for ephemeral sandboxes. |
| `--clear-persistent` | Clears the stored defaults for persistent sandboxes. |
| `--ephemeral-idle-timeout` | Sets the time without activity before an ephemeral sandbox is deleted.<br />**Minimum:** `1m`<br />**Maximum:** `2147483647s`<br />**Format:** a Go duration in whole seconds |
| `--ephemeral-timeout` | Sets how long an ephemeral sandbox runs before it is deleted.<br />**Minimum:** `1s`<br />**Maximum:** the organization's [timeout cap](./organizations.md#set-the-timeout-cap)<br />**Format:** a Go duration in whole seconds |
| `--persistent-idle-timeout` | Sets the time without activity before --persistent-on-idle-timeout fires.<br />**Minimum:** `1m`<br />**Maximum:** `2147483647s`<br />**Format:** a Go duration in whole seconds<br />**Only with:** --persistent-on-idle-timeout |
| `--persistent-on-idle-timeout` | Sets the action when --persistent-idle-timeout elapses.<br />**Value:** `delete`, `stop`, or `pause`<br />**Only with:** --persistent-idle-timeout |
| `--persistent-on-timeout` | Sets the action when --persistent-timeout elapses.<br />**Default:** `pause`<br />**Value:** `delete`, `stop`, or `pause`<br />**Only with:** --persistent-timeout |
| `--persistent-timeout` | Sets how long a persistent sandbox runs before --persistent-on-timeout fires.<br />**Minimum:** `1s`<br />**Maximum:** the organization's [timeout cap](./organizations.md#set-the-timeout-cap)<br />**Format:** a Go duration in whole seconds |
| `--persistent-wake-on-request` | Wakes a stopped persistent sandbox when a toolbox, SSH, or private preview request reaches it.<br />**Default:** `false` |

> **Notes:**
>
> - **Compatibility:** --clear-ephemeral and --clear-persistent cannot be set with another flag of the same block.
> - **Effects:** The command replaces each block that its flags name, so set every field of the block that you want to keep. The new defaults reach only sandboxes created later.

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
| `persistent.on_timeout` | Sets the action when the timeout elapses.<br />**Default:** `"pause"`<br />**Value:** `delete`, `stop`, or `pause`<br />**Only with:** persistent.timeout_seconds |
| `persistent.idle_timeout_seconds` | Sets how many idle seconds pass before on_idle_timeout fires.<br />**Minimum:** `60`<br />**Maximum:** `2147483647`<br />**Value:** `null` for no idle timeout<br />**Only with:** persistent.on_idle_timeout |
| `persistent.on_idle_timeout` | Sets the action when the idle timeout elapses.<br />**Value:** `delete`, `stop`, or `pause`<br />**Only with:** persistent.idle_timeout_seconds |
| `persistent.wake_on_request` | Wakes a stopped sandbox when a request reaches it.<br />**Default:** `false` |

> **Notes:**
>
> - **Effects:** The request replaces each block that it sends, so send every field of the block that you want to keep. The new defaults reach only sandboxes created later.

## Project limits

Project limits cap the number of sandboxes that a group of users can run, the number of images it can build, and the number of Macs it can reserve, at one time. Each limit is a ceiling, not a reservation: reaching it refuses new work, but nothing is set aside.

### Get project limits

Get project limits to see how many sandboxes a project may run, how many images it may build, and how many Macs it may reserve at once, and how many sandboxes and builds it uses now. A usage figure is the current count that a limit is checked against.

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
  },
  "mac_reservations": { "limit": 4 }
}
```

| **Response field** | **Description** |
| --- | --- |
| `sandboxes.concurrent.limit` | Number of sandboxes outside BYOC regions, macOS sandboxes included, that the project may run at one time.<br />**Optional**<br />**Value:** `null` for no project limit |
| `sandboxes.concurrent.usage` | Number of sandboxes outside BYOC regions, macOS sandboxes included, that the project runs now. |
| `sandboxes.total.limit` | Total sandbox limit of the project.<br />**Optional**<br />**Value:** `null` for no project limit |
| `sandboxes.total.usage` | Number of sandboxes in the project. |
| `sandboxes.persistent.limit` | Persistent sandbox limit of the project.<br />**Optional**<br />**Value:** `null` for no project limit |
| `sandboxes.persistent.usage` | Number of persistent sandboxes in the project, stopped and paused ones included. |
| `image_builds.concurrent.limit` | Number of image builds that the project may run at one time.<br />**Optional**<br />**Value:** `null` for no project limit |
| `image_builds.concurrent.usage` | Number of image builds that the project runs now. |
| `mac_reservations.limit` | Number of [Mac reservations](./macos-sandboxes/reservations.md) that the project may hold at one time in each parent region that sells Macs.<br />**Value:** `null` for no project limit |

> **Notes:**
>
> - **Effects:** A null limit means that the project has no limit of its own. The organization limits still apply, so a sandbox is created, or a Mac reserved, only when it fits under both.

### Update project limits

Update project limits to change how many sandboxes a project may run, how many images it may build, and how many Macs it may reserve at once. An update changes the stored settings of a resource without creating the resource again.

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
  --data '{ "max_concurrent_vms": 20, "max_concurrent_builds": 2, "max_mac_reservations": 4 }'
```

| **Field** | **Description** |
| --- | --- |
| `max_concurrent_builds` | Sets the number of image builds that the project may run at one time.<br />**Minimum:** `0`<br />**Maximum:** `2147483647`<br />**Value:** `null` for no project limit |
| `max_concurrent_vms` | Sets the number of sandboxes that the project may run at one time.<br />**Minimum:** `0`<br />**Maximum:** `2147483647`<br />**Value:** `null` for no project limit |
| `max_mac_reservations` | Sets the number of [Mac reservations](./macos-sandboxes/reservations.md) that the project may hold at one time in each parent region that sells Macs, such as US East.<br />**Minimum:** `0`<br />**Maximum:** `2147483647`<br />**Value:** `null` for no project limit |

> **Notes:**
>
> - **Compatibility:** The total and persistent sandbox limits cannot be set on a project.
> - **Effects:** A field left out keeps its stored value, and lowering a limit stops nothing that already runs and ends no reservation. The Mac reservation limit refuses no renewal of a reservation that the project holds.

## Access

Project access is the set of rules that decides which members of an organization can reach the resources of a project. Access control allows the callers that its rules name and refuses everyone else, so a resource stays closed to everyone by default.

The access of a member to a project comes from their organization role and their project membership: the role decides what the member may do, and membership decides where. A project stays hidden from a member who has no access to it.

Grant a member access to a project by adding them to its [members](#project-members). To let a program reach the project instead of a person, add a [service account](#project-service-accounts) to it. Each project then stays open only to the people and programs that its work needs.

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
| `--cursor` | Continues from a previous page.<br />**Format:** the cursor that the previous page prints |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

> **Notes:**
>
> - **Effects:** The list also holds the organization admins, marked implicit, and on the default project it holds every organization member.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/members' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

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
  ],
  "next_cursor": null
}
```

| **Response field** | **Description** |
| --- | --- |
| `members[].user_id` | ID of the member.<br />**Format:** a UUID |
| `members[].email` | Email address of the member. |
| `members[].name` | Display name of the member.<br />**Optional** |
| `members[].implicit` | Flag that marks a membership that the member holds without being added. |
| `members[].added_at` | Time when the member was added.<br />**Optional**<br />**Format:** an RFC 3339 timestamp<br />**Value:** `null` for an implicit membership |
| `next_cursor` | Cursor of the next page.<br />**Optional**<br />**Value:** `null` for the last page |

> **Notes:**
>
> - **Effects:** The list also holds the organization admins, marked implicit, and on the default project it holds every organization member.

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

> **Notes:**
>
> - **Prerequisites:** Each user must be a member of the organization.
> - **Compatibility:** The default project cannot take members, because every organization member can access it. The user argument cannot be set with --bulk.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/members' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "user_ids": ["USER_ID_1", "USER_ID_2"] }'
```

| **Field** | **Description** |
| --- | --- |
| `user_ids` | Sets the users to add.<br />**Required**<br />**Minimum:** 1 user ID<br />**Maximum:** 200 user IDs<br />**Format:** a list of user IDs |

**Response:**

```json
{ "added_user_ids": ["USER_ID_1", "USER_ID_2"] }
```

| **Response field** | **Description** |
| --- | --- |
| `added_user_ids` | IDs of the users that the request added.<br />**Format:** a list of UUIDs |

> **Notes:**
>
> - **Prerequisites:** Each user must be a member of the organization.
> - **Compatibility:** The default project cannot take members, because every organization member can access it.
> - **Effects:** The response lists only the users that the request added, and leaves out the users who were already members.

### Remove project members

Remove a project member to take away their access to the project's resources. Removal from a group ends the access that the group granted to that user.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Open the actions of the member
4. Click **Remove from project**

**CLI:**

```bash
daytona project member remove USER_ID --project PROJECT_ID --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<user>` | Sets the member to remove.<br />**Required**<br />**Format:** a user ID, email, or name |

> **Notes:**
>
> - **Compatibility:** Members cannot be removed from the default project, because every organization member can access it.
> - **Effects:** The request also revokes the API keys that the member created in the project, unless the member is an organization admin.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/members/USER_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Compatibility:** Members cannot be removed from the default project, because every organization member can access it.
> - **Effects:** The request also revokes the API keys that the member created in the project, unless the member is an organization admin.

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
| `--cursor` | Continues from a previous page.<br />**Format:** the cursor that the previous page prints |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

> **Notes:**
>
> - **Effects:** On the default project, the list holds every service account of the organization, marked implicit. On other projects, it also holds archived service accounts.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/service-accounts' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

> **Notes:**
>
> - **Effects:** On the default project, the list holds every service account of the organization, marked implicit. On other projects, it also holds archived service accounts.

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

> **Notes:**
>
> - **Prerequisites:** The service account must belong to the organization and must not be archived.
> - **Compatibility:** The default project cannot take service accounts, because it is open to every service account of the organization.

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

> **Notes:**
>
> - **Prerequisites:** The service account must belong to the organization and must not be archived.
> - **Compatibility:** The default project cannot take service accounts, because it is open to every service account of the organization.

### Remove project service accounts

Remove a service account from a project to end its access there. Removing an identity from a group cuts it off from everything that the group let it reach.

1. Go to [Daytona Projects ↗](https://app.daytona.com/dashboard/projects)
2. Click the project
3. Open the actions of the service account
4. Click **Remove from project**

**CLI:**

```bash
daytona project service-account remove SERVICE_ACCOUNT_ID --project PROJECT_ID --org ORG_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<service-account>` | Sets the service account to remove.<br />**Required**<br />**Format:** a service account ID or name |

> **Notes:**
>
> - **Compatibility:** Service accounts cannot be removed from the default project, because it is open to every service account of the organization.
> - **Effects:** The request also revokes the API keys that the service account holds in the project, and the service account itself stays.

**API:**

```bash
curl 'https://api.daytona.com/projects/PROJECT_ID/service-accounts/SERVICE_ACCOUNT_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Compatibility:** Service accounts cannot be removed from the default project, because it is open to every service account of the organization.
> - **Effects:** The request also revokes the API keys that the service account holds in the project, and the service account itself stays.

## Project secrets and registries

Project secrets and registries are the credentials that a project stores for its sandboxes. [Secrets](./secrets.md) serve the external services that sandbox code calls, and [registry credentials](./registries.md) the private registries that sandbox images come from. A stored credential stays out of the code and images that use it.

Secrets and registry credentials belong to the project that stores them, like its sandboxes and API keys. No read returns the secret part of a credential after it is stored, not even to its creator.

Store a secret or a registry credential in the project whose sandboxes use it, and manage it on its own page. A project never sees the credentials of another, so a credential that two projects need is stored in each of them.

## Permissions

Projects and their budgets, members, and service accounts are governed by organization permissions, which you can grant through an [organization role](./organizations.md#roles). A project API key or project access token reads the budget of its own project with the project spending permission.

Changing a lifecycle default whose action is delete also requires the permission to delete sandboxes. A project response names its creator only when the caller holds the permission to read members. Adding a service account to a project, or removing it, requires every permission that the service account holds. The [audit logs](./audit-logs.md) record project creates, updates, and deletes. They also record changes to project budgets, members, and service accounts.

| **Permission**               | **Grants**                                                                          |
| ---------------------------- | ----------------------------------------------------------------------------------- |
| **`read:projects`**          | List and get projects, their lifecycle defaults, and their project limits           |
| **`write:projects`**         | Create and rename projects and change their lifecycle defaults and project limits   |
| **`delete:projects`**        | Delete projects                                                                     |
| **`read:budgets`**           | Get project budgets                                                                 |
| **`write:budgets`**          | Set and remove project budgets                                                      |
| **`read:spending`**          | Get the budget of the project of the API key or access token, and the [spending](../platform/billing.md#spending) of the project of the API key |
| **`read:members`**           | List project members                                                                |
| **`write:members`**          | Add and remove project members                                                      |
| **`read:service_accounts`**  | List project service accounts                                                       |
| **`write:service_accounts`** | Add and remove project service accounts                                             |
