# Daytona API: projects

Manage projects, their members, and service-account attachments.

## Contents

- [List organization projects](#list-organization-projects)
- [Create a project](#create-a-project)
- [Search organization projects](#search-organization-projects)
- [Get a project](#get-a-project)
- [Update a project](#update-a-project)
- [Delete a project](#delete-a-project)
- [Get the project budget](#get-the-project-budget)
- [Set a project budget](#set-a-project-budget)
- [Reset a project budget](#reset-a-project-budget)
- [Get the project data policy](#get-the-project-data-policy)
- [Set the project data policy](#set-the-project-data-policy)
- [Get the project lifecycle policy](#get-the-project-lifecycle-policy)
- [Update a project lifecycle policy](#update-a-project-lifecycle-policy)
- [Get the project limits](#get-the-project-limits)
- [Update the project limits](#update-the-project-limits)
- [List project members](#list-project-members)
- [Add project members](#add-project-members)
- [Remove a project member](#remove-a-project-member)
- [List project service accounts](#list-project-service-accounts)
- [Add a project service account](#add-a-project-service-account)
- [Remove a project service account](#remove-a-project-service-account)

## List organization projects

`GET /orgs/{org_id}/projects`

Deprecated: use `GET /orgs/{org_id}/projects/search` to list the organization's projects. Non-administrator members see the default project and projects where they have explicit membership. An organization API key owned by a service account sees the projects that service account is a member of, never the default project.

**Auth:** `user_jwt` (`read:projects`), `org_key` (`read:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `org_id` | path | string (uuid) | Yes | The organization ID |
| `limit` | query | integer (int64) | No | Maximum number of items to return, 1–200 (default 100). A value below 1 is treated as 1, and a value above 200 as 200. |
| `cursor` | query | string | No | Opaque continuation token returned as `next_cursor` by a previous request |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The page of projects | [ProjectPage](./schemas.md#projectpage) (`application/json`) |
| 400 | The limit or cursor is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Organization not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Create a project

`POST /orgs/{org_id}/projects`

**Auth:** `user_jwt` (`write:projects`), `org_key` (`write:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `org_id` | path | string (uuid) | Yes | The organization ID |

### Request Body

`application/json`: [CreateProjectRequest](./schemas.md#createprojectrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | The project name: at most 64 characters after trimming, with no control characters. `default` is reserved. |
| `region_id` | string \| null | No | The region the project runs in: one of the organization's BYOC (Bring Your Own Cloud) regions. The project then creates only in that region, no other project can use it, and it cannot change later. Absent means the project uses Daytona's regions. Setting it also requires permission to manage the organization's regions. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 201 | The created project | [Project](./schemas.md#project) (`application/json`) |
| 400 | The project name is invalid, the region is not one of the organization's BYOC regions, or the organization has zero data retention (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Organization not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The project name already exists, another project already has the BYOC region, or the region is the default region of the organization or of another project (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Search organization projects

`GET /orgs/{org_id}/projects/search`

Searches the organization's projects using the supplied filters. Non-administrator members see the default project and projects where they have explicit membership. Results may be briefly stale after a change.

**Auth:** `user_jwt` (`read:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `org_id` | path | string (uuid) | Yes | The organization ID |
| `q` | query | string | No | Free text over the project name (a word, a phrase prefix, or any substring, case-insensitive). |
| `name` | query | string | No | Match this exact project name. |
| `name_prefix` | query | string | No | Match names starting with this case-sensitive prefix. |
| `ids` | query | string | No | Comma-separated project IDs, at most 50. |
| `created_start_at` | query | string (date-time) | No | Inclusive lower bound on creation time. |
| `created_end_at` | query | string (date-time) | No | Exclusive upper bound on creation time. |
| `updated_start_at` | query | string (date-time) | No | Inclusive lower bound on last-modified time. |
| `updated_end_at` | query | string (date-time) | No | Exclusive upper bound on last-modified time. |
| `sort` | query | [ProjectSearchSort](./schemas.md#projectsearchsort) | No | Sort field. Defaults to `name`, which sorts case-insensitively. |
| `order` | query | [SortOrder](./schemas.md#sortorder) | No | Sort order. Defaults to `asc`. |
| `limit` | query | integer (int64) | No | Maximum number of items to return, 1–200 (default 100). A value below 1 is treated as 1, and a value above 200 as 200. |
| `cursor` | query | string | No | Opaque continuation token returned as `next_cursor` by a previous request |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The page of matching projects | [ProjectSearchPage](./schemas.md#projectsearchpage) (`application/json`) |
| 400 | A filter, timestamp, limit, or cursor is invalid (`BAD_REQUEST`). The query string is longer than 12,288 bytes (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Organization not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 501 | Search is not enabled (`SEARCH_NOT_CONFIGURED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Search is temporarily unavailable (`SEARCH_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get a project

`GET /projects/{project_id}`

**Auth:** `user_jwt` (`read:projects`), `org_key` (`read:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project | [Project](./schemas.md#project) (`application/json`) |
| 400 | The project ID is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Update a project

`PATCH /projects/{project_id}`

Updates the fields present in the request body. The default project cannot be updated.

**Auth:** `user_jwt` (`write:projects`), `org_key` (`write:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Request Body

`application/json`: [UpdateProjectRequest](./schemas.md#updateprojectrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | The new project name: at most 64 characters after trimming, with no control characters. `default` is reserved. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project | [Project](./schemas.md#project) (`application/json`) |
| 400 | The project ID or name is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The project is the organization's default project, which cannot be renamed (`CONFLICT`). The new name already exists in the organization (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Delete a project

`DELETE /projects/{project_id}`

**Auth:** `user_jwt` (`delete:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Project deleted |  |
| 400 | The project ID is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The project is the organization's default project, which cannot be deleted (`CONFLICT`). The project still owns live sandboxes, volumes, images or snapshots (`CONFLICT`). The project still has sandboxes or operations winding down (`CONFLICT`). The project still has sandbox creates in flight (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The live resource check for deleting the project is unavailable; try again (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get the project budget

`GET /projects/{project_id}/budget`

**Auth:** `user_jwt` (`read:budgets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project budget | [ProjectBudget](./schemas.md#projectbudget) (`application/json`) |
| 400 | The project ID is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Set a project budget

`PUT /projects/{project_id}/budget`

Sets the monthly spend limit in cents. Reaching the limit blocks new sandboxes and, after the organization's grace period, stops running ones. macOS sandboxes, which run on a prepaid Mac reservation, are exempt from both: reaching the limit instead blocks buying or renewing a reservation for the project.

**Auth:** `user_jwt` (`write:budgets`)

**Required entitlement:** `project_budgets`

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Request Body

`application/json`: [SetProjectBudgetRequest](./schemas.md#setprojectbudgetrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `monthly_limit_cents` | integer (int64) | Yes | The monthly budget, in US cents: an integer from `100` ($1.00) to `100000000000` ($1 billion). |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project budget, updated | [ProjectBudget](./schemas.md#projectbudget) (`application/json`) |
| 400 | The project ID or monthly limit is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The organization's plan does not include this feature (`ENTITLEMENT_REQUIRED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Reset a project budget

`DELETE /projects/{project_id}/budget`

Removes the monthly spend limit and releases its budget hold. Sandboxes already stopped remain stopped.

**Auth:** `user_jwt` (`write:budgets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Project budget reset |  |
| 400 | The project ID is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project budget not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get the project data policy

`GET /projects/{project_id}/data-policy`

Returns the project's data policy, the policy new sandboxes are created under, whether every region has applied the last change of the policy, and the existing resources that policy does not cover. The read waits for the regions only while that change is still being recorded, and for at most two seconds.

**Auth:** `user_jwt` (`read:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project data policy | [ProjectDataPolicy](./schemas.md#projectdatapolicy) (`application/json`) |
| 400 | The project ID is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The list of resources the policy does not cover is temporarily unavailable (`SEARCH_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Set the project data policy

`PUT /projects/{project_id}/data-policy`

Switching a project to the zero-data-retention data policy (`zdr`) is not available yet, so this operation refuses every request. Once available it will accept only `zdr` (only Daytona can switch a project back to `standard`), require the zero-data-retention entitlement, and list the existing resources the policy does not cover.

**Auth:** `user_jwt` (`write:projects`, `read:sandboxes`, `read:images`, `read:snapshots`, `read:volumes`)

**Required entitlement:** `zero_data_retention`

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Request Body

`application/json`: [SetProjectDataPolicyRequest](./schemas.md#setprojectdatapolicyrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `data_policy` | [DataPolicy](./schemas.md#datapolicy) | Yes | The project's data policy. Only `zdr` will be accepted: switching a project back to `standard` is done by Daytona. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project data policy | [ProjectDataPolicy](./schemas.md#projectdatapolicy) (`application/json`) |
| 400 | The project ID or the request body is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller cannot change the project or cannot read all of its sandboxes, images, snapshots and volumes, or the request asks for the standard policy, which only Daytona can set (`FORBIDDEN`). Switching a project to zero data retention is not available yet (`FEATURE_NOT_ENABLED`). The organization's plan does not include zero data retention (`ENTITLEMENT_REQUIRED`). | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | An image copy is in progress (`CONFLICT`). The project runs in one of the organization's BYOC regions, where zero data retention is not available (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The list of resources the policy does not cover is temporarily unavailable (`SEARCH_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get the project lifecycle policy

`GET /projects/{project_id}/lifecycle-policy`

**Auth:** `user_jwt` (`read:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project lifecycle policy | [ProjectLifecyclePolicy](./schemas.md#projectlifecyclepolicy) (`application/json`) |
| 400 | The project ID is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Update a project lifecycle policy

`PATCH /projects/{project_id}/lifecycle-policy`

A missing block is kept, null clears it, and an object replaces the whole block. Fields missing inside a replacement object are unset.

**Auth:** `user_jwt` (`write:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Request Body

`application/json`: [UpdateProjectLifecyclePolicyRequest](./schemas.md#updateprojectlifecyclepolicyrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `ephemeral` | null \| [UpdateEphemeralLifecycleDefaults](./schemas.md#updateephemerallifecycledefaults) | No | Replacement defaults for ephemeral sandboxes; null clears the block. |
| `persistent` | null \| [UpdatePersistentLifecycleDefaults](./schemas.md#updatepersistentlifecycledefaults) | No | Replacement defaults for persistent sandboxes; null clears the block. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project lifecycle policy | [ProjectLifecyclePolicy](./schemas.md#projectlifecyclepolicy) (`application/json`) |
| 400 | The lifecycle policy is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get the project limits

`GET /projects/{project_id}/limits`

A null limit means the project has no limit of its own. The organization's limits apply on top: a sandbox is created, or a Mac reservation bought, only when it fits under both.

**Auth:** `user_jwt` (`read:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project limits | [ProjectLimits](./schemas.md#projectlimits) (`application/json`) |
| 400 | The project ID is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Update the project limits

`PATCH /projects/{project_id}/limits`

A missing limit keeps the stored value, null removes the project's limit, and an integer from 0 to 2147483647 sets it. A limit of 0 stops the project creating any sandbox or image build, or buying any Mac reservation, that limit counts; what it already has keeps running, and lowering a limit never stops anything or ends a reservation. `max_total_vms` and `max_persistent_vms` cannot be set on a project: send null or omit them.

**Auth:** `user_jwt` (`write:projects`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Request Body

`application/json`: [UpdateProjectLimitsRequest](./schemas.md#updateprojectlimitsrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `max_concurrent_builds` | integer (int64) \| null | No | The most image builds the project may run at once, or null for no project limit. |
| `max_concurrent_vms` | integer (int64) \| null | No | The most sandboxes the project may run at once, or null for no project limit. |
| `max_mac_reservations` | integer (int64) \| null | No | The most Mac reservations the project may hold at once in each parent region that sells Macs, or null for no project limit. Each such region (for example, US East) counts the project's reservations in the regions under it on its own, so a project may hold up to this many in each. The organization's Mac reservation limit still applies to the total. Renewals of reservations the project already holds are not refused. |
| `max_persistent_vms` | integer (int64) \| null | No | Cannot be set on a project: projects do not limit their persistent sandbox count. Send null or omit it; an integer is refused. |
| `max_total_vms` | integer (int64) \| null | No | Cannot be set on a project: projects do not limit their total sandbox count. Send null or omit it; an integer is refused. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project limits | [ProjectLimits](./schemas.md#projectlimits) (`application/json`) |
| 400 | A limit is outside the accepted range, a limit that cannot be set on a project is given a value, or the body carries an unknown field (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## List project members

`GET /projects/{project_id}/members`

**Auth:** `user_jwt` (`read:members`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |
| `limit` | query | integer (int64) | No | Maximum number of items to return, 1–200 (default 100). A value below 1 is treated as 1, and a value above 200 as 200. |
| `cursor` | query | string | No | Opaque continuation token returned as `next_cursor` by a previous request |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The page of project members | [ProjectMemberPage](./schemas.md#projectmemberpage) (`application/json`) |
| 400 | The project ID is invalid (`BAD_REQUEST`). The limit or cursor is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Add project members

`POST /projects/{project_id}/members`

**Auth:** `user_jwt` (`write:members`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Request Body

`application/json`: [AddProjectMembersRequest](./schemas.md#addprojectmembersrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_ids` | array of string (uuid) | Yes | The user IDs. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project members, unchanged | [ProjectMemberList](./schemas.md#projectmemberlist) (`application/json`) |
| 201 | The created project memberships | [ProjectMemberList](./schemas.md#projectmemberlist) (`application/json`) |
| 400 | The project ID or request body is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project or organization member not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The project is the organization's default project, whose membership is implicit (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Remove a project member

`DELETE /projects/{project_id}/members/{user_id}`

Removes the project membership and revokes the API keys that depended on it.

**Auth:** `user_jwt` (`write:members`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |
| `user_id` | path | string (uuid) | Yes | The user ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Project member removed |  |
| 400 | The project ID is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project member not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The project is the organization's default project, whose membership is implicit (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## List project service accounts

`GET /projects/{project_id}/service-accounts`

**Auth:** `user_jwt` (`read:service_accounts`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |
| `limit` | query | integer (int64) | No | Maximum number of items to return, 1–200 (default 100). A value below 1 is treated as 1, and a value above 200 as 200. |
| `cursor` | query | string | No | Opaque continuation token returned as `next_cursor` by a previous request |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The page of project service accounts | [ProjectServiceAccountPage](./schemas.md#projectserviceaccountpage) (`application/json`) |
| 400 | The project ID is invalid (`BAD_REQUEST`). The limit or cursor is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Add a project service account

`POST /projects/{project_id}/service-accounts`

**Auth:** `user_jwt` (`write:service_accounts`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |

### Request Body

`application/json`: [AddProjectServiceAccountRequest](./schemas.md#addprojectserviceaccountrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `service_account_id` | string (uuid) | Yes | The service account ID. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project service accounts, unchanged | [ProjectServiceAccountList](./schemas.md#projectserviceaccountlist) (`application/json`) |
| 201 | The created project service accounts | [ProjectServiceAccountList](./schemas.md#projectserviceaccountlist) (`application/json`) |
| 400 | The project ID is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project or service account not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The project is the organization's default project, which is open to every service account (`CONFLICT`). The service account is archived (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Remove a project service account

`DELETE /projects/{project_id}/service-accounts/{service_account_id}`

Removes the project membership and revokes the API keys that depended on it.

**Auth:** `user_jwt` (`write:service_accounts`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `project_id` | path | string | Yes | The project ID |
| `service_account_id` | path | string (uuid) | Yes | The service account ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Project service account removed |  |
| 400 | The project ID is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Project service account not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The project is the organization's default project, which is open to every service account (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---
