# Audit Logs (Go SDK)

View and monitor all user actions across your Daytona organization.

Audit logs are records of the actions in an organization and its sandboxes: who acted, with which credential, on which resource, and with what result. They serve as evidence in security investigations and compliance reviews, and trace a change to the request that made it.

Daytona records an audit log for every organization, and the log belongs to that organization alone. Each entry describes one action, from a change to members or credentials to activity inside a sandbox, together with the result that it ended with.

Use audit logs to trace security incidents and review member access and role changes for compliance. Read them in the dashboard, and filter them down to the entries that a review needs. Each finding then traces back to the request and the person or program behind it.

## Contents

- [Use cases](#use-cases)
- [List audit logs](#list-audit-logs)
- [List audit actions](#list-audit-actions)
- [Log structure](#log-structure)
- [Turn audit logging off](#turn-audit-logging-off)
- [Permissions](#permissions)

## Use cases

Audit logs are used when you must know who did what, when, and with which credential.

- **Security audits.** Unauthorized access or sandbox misuse is traced to a user, an API key, an IP address, and a time.

- **Debugging.** Sandbox lifecycle problems, such as a failed start, are traced to the request that caused them. Each entry carries the HTTP status code and the error message.

- **Compliance reviews.** Actions across the organization stay on record for later review.

- **Access reviews.** Member role changes and removals, invitations, and the creation and role updates of service accounts are recorded with the previous and the new roles. A review shows who granted which access and when.

- **Scripted reviews.** A script filters the entries down to the ones that a review needs. It pages through the results to collect every matching entry for the review.

## List audit logs

List audit logs to review the actions recorded in an organization. An audit log list holds one entry per recorded action, and each entry names the actor and the result.

| **Column**                | **Description**                                |
| ------------------------- | ---------------------------------------------- |
| **Time**                  | The timestamp of the action.                   |
| **Actor**                 | The user or API key that performed the action. |
| **Action**                | The action performed.                          |
| **Target**                | The resource affected by the action.           |
| [**Outcome**](#outcomes)  | The result of the action.                      |

1. Go to [Daytona Audit Logs ↗](https://app.daytona.com/dashboard/audit-logs)
2. Click a row

**CLI:**

```bash
daytona audit list --org {organizationId}
```

| **Flag** | **Description** |
| --- | --- |
| `--org` | Sets the organization to read.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |

> **Notes:**
>
> - **Prerequisites:** The organization must be on the Enterprise plan. The request must use a user sign-in or an organization API key, because a project API key cannot read the log.
> - **Limits:** An entry stays in the log for 365 days.
> - **Effects:** The list holds entries newest first.

**API:**

```bash
curl 'https://api.daytona.com/orgs/{organizationId}/audit-logs' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |

**Response:**

```json
{
  "next_cursor": "MjAyNi0wOS0wOVQxMDoxMjozMy4xMjM0NTY3ODlafDAxOTliMmMx...",
  "audit_logs": [
    {
      "id": "{auditLogId}",
      "org_id": "{organizationId}",
      "project_id": "{projectId}",
      "actor_kind": "user",
      "actor_user_id": "{userId}",
      "actor_email": "user@example.com",
      "actor_key_id": null,
      "actor_key_prefix": null,
      "actor_service_account_id": null,
      "actor_created_by": null,
      "actor_partner": null,
      "action": "create",
      "target_type": "sandbox",
      "target_id": "{sandboxId}",
      "status_code": 200,
      "error_message": null,
      "ip_address": "203.0.113.42",
      "user_agent": "daytona-sdk-python",
      "metadata": { "class": "linux", "region": "{regionId}" },
      "created_at": "2026-09-09T10:12:33.123456789Z"
    }
  ]
}
```

| **Response field** | **Description** |
| --- | --- |
| `next_cursor` | Cursor for the next page.<br />**Optional**<br />**Value:** `null` on the last page |
| `audit_logs[].id` | ID of the audit log entry.<br />**Format:** a UUID |
| `audit_logs[].org_id` | ID of the organization that the action belongs to.<br />**Format:** a UUID |
| `audit_logs[].project_id` | ID of the project that the action belongs to.<br />**Optional**<br />**Format:** a UUID<br />**Value:** `null` for an organization-level action |
| `audit_logs[].actor_kind` | Credential type of the actor.<br />**Value:** `user`, `api_key`, `org_key`, `vm`, `system` |
| `audit_logs[].actor_user_id` | ID of the user who performed the action.<br />**Optional**<br />**Format:** a UUID |
| `audit_logs[].actor_email` | Email address of the user who performed the action.<br />**Optional** |
| `audit_logs[].actor_key_id` | ID of the API key used.<br />**Optional**<br />**Format:** a UUID |
| `audit_logs[].actor_key_prefix` | Prefix of the API key used.<br />**Optional** |
| `audit_logs[].actor_service_account_id` | ID of the service account that performed the action.<br />**Optional**<br />**Format:** a UUID |
| `audit_logs[].actor_created_by` | ID of the user who created the API key used.<br />**Optional**<br />**Format:** a UUID<br />**Value:** `null` when the caller cannot view organization members |
| `audit_logs[].actor_partner` | Partner application that authenticated the actor.<br />**Optional** |
| `audit_logs[].action` | Action performed.<br />**Value:** an action of the [audit actions](#list-audit-actions) |
| `audit_logs[].target_type` | Type of the target resource.<br />**Value:** a target type of the [audit actions](#list-audit-actions) |
| `audit_logs[].target_id` | ID of the target resource.<br />**Optional** |
| `audit_logs[].status_code` | HTTP status code of the result. |
| `audit_logs[].error_message` | Error message of the action.<br />**Optional**<br />**Value:** `null` for a successful action |
| `audit_logs[].ip_address` | IP address of the request origin.<br />**Optional** |
| `audit_logs[].user_agent` | User agent of the request origin.<br />**Optional** |
| `audit_logs[].metadata` | Context about the action.<br />**Optional**<br />**Format:** an object whose keys depend on the target type and the action, as in [metadata](#metadata) |
| `audit_logs[].created_at` | Time of the action.<br />**Format:** an RFC 3339 timestamp |

> **Notes:**
>
> - **Prerequisites:** The organization must be on the Enterprise plan. The request must use a user sign-in or an organization API key, because a project API key cannot read the log.
> - **Limits:** An entry stays in the log for 365 days.
> - **Effects:** The list holds entries newest first.

### Filter audit logs

Filter audit logs to narrow the list to the entries that a review needs. A filter keeps only the entries whose value for one field matches the value it sets.

1. Go to [Daytona Audit Logs ↗](https://app.daytona.com/dashboard/audit-logs)
2. Click **Select date range**
3. Select a time range
4. Click **Filter**
5. Select **Action**
6. Select an action

**CLI:**

```bash
daytona audit list --org {organizationId} --limit 100 --action create --target-type sandbox
```

| **Flag** | **Description** |
| --- | --- |
| `--action` | Filters by action.<br />**Value:** the [audit actions](#list-audit-actions) |
| `--action-not-in` | Leaves out entries with any of the listed actions.<br />**Maximum:** 100 actions<br />**Format:** a comma-separated list<br />**Value:** the [audit actions](#list-audit-actions) |
| `--actor` | Filters by actor.<br />**Format:** a user ID or API key ID |
| `--all` | Lists every page. |
| `--cursor` | Continues from a previous page.<br />**Format:** the cursor that the previous page prints<br />**Only with:** the same filters as the page that returned it |
| `--end-at` | Filters out entries recorded at or after this time.<br />**Format:** an RFC 3339 timestamp |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `--start-at` | Filters out entries recorded before this time.<br />**Format:** an RFC 3339 timestamp |
| `--status` | Filters by HTTP status code. |
| `--target-id` | Filters by the ID of the affected resource. |
| `--target-type` | Filters by target type.<br />**Value:** the [target types](#list-audit-actions) |

> **Notes:**
>
> - **Prerequisites:** The organization must be on the Enterprise plan. The request must use a user sign-in or an organization API key, because a project API key cannot read the log.
> - **Effects:** The list keeps only the entries that match every filter.

**API:**

```bash
curl 'https://api.daytona.com/orgs/{organizationId}/audit-logs?limit=100&action=create&target_type=sandbox' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `action` | Filters by action.<br />**Value:** the [audit actions](#list-audit-actions) |
| `actor` | Filters by actor.<br />**Format:** a user ID or API key ID |
| `actor_partner` | Filters by the partner application that authenticated the actor. |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page<br />**Only with:** the same filters as the page that returned it |
| `end_at` | Filters out entries recorded at or after this time.<br />**Format:** an RFC 3339 timestamp |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `start_at` | Filters out entries recorded before this time.<br />**Format:** an RFC 3339 timestamp |
| `status` | Filters by HTTP status code. |
| `target_id` | Filters by the ID of the affected resource. |
| `target_type` | Filters by target type.<br />**Value:** the [target types](#list-audit-actions) |

> **Notes:**
>
> - **Prerequisites:** The organization must be on the Enterprise plan. The request must use a user sign-in or an organization API key, because a project API key cannot read the log.
> - **Limits:** A request holds at most 10 filters. The time range does not count toward them.

### Refresh audit logs

Refresh audit logs to keep the list current as new events occur in the organization. A refresh fetches the current page of entries again at once.

1. Go to [Daytona Audit Logs ↗](https://app.daytona.com/dashboard/audit-logs)
2. Click **Refresh now**
3. Click **Off**
4. Select **Every 30s**

## List audit actions

List audit actions to see which actions the audit log records for each target type. An audit action is the operation an entry records, such as a delete, on a target type such as a sandbox.

**Target types:**

| **Target type**               | **Resource**                 |
| ----------------------------- | ---------------------------- |
| **`api_key`**                 | API key                      |
| **`function`**                | Function                     |
| **`image`**                   | Image                        |
| **`mac_reservation`**         | Mac reservation              |
| **`org_api_key`**             | Organization API key         |
| **`org_role`**                | Organization role            |
| **`organization`**            | Organization                 |
| **`organization_invitation`** | Organization invitation      |
| **`organization_user`**       | Organization member          |
| **`otel_config`**             | OpenTelemetry configuration  |
| **`platform_token`**          | Platform token               |
| **`preview_endpoint`**        | Preview endpoint             |
| **`preview_session`**         | Preview session              |
| **`project`**                 | Project                      |
| **`project_budget`**          | Project budget               |
| **`project_member`**          | Project member               |
| **`project_service_account`** | Project service account      |
| **`region`**                  | Region                       |
| **`region_proxy_token`**      | Region proxy token           |
| **`registration_token`**      | Registration token           |
| **`registry`**                | Registry                     |
| **`runner`**                  | Host                         |
| **`sandbox`**                 | Sandbox                      |
| **`secret`**                  | Secret                       |
| **`service_account`**         | Service account              |
| **`snapshot`**                | Snapshot                     |
| **`volume`**                  | Volume                       |

**Action meanings:**

| **Target type**               | **Action** | **Records**                                                                                                                                                                                                                              |
| ----------------------------- | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`organization`**            | `update`   | Changes to the organization itself, the [audit logging toggle](#turn-audit-logging-off), and billing changes: wallet top-ups, the automatic top-up rule, coupon redemption, plan changes, the balance notification rule, and the billing contact email. |
| **`organization_invitation`** | `update`   | The invitee accepting the invitation.                                                                                                                                                                                                    |
| **`organization_invitation`** | `delete`   | The organization revoking the invitation.                                                                                                                                                                                                |
| **`organization_invitation`** | `decline`  | The invitee refusing the invitation.                                                                                                                                                                                                     |
| **`sandbox`**                 | `create`   | The creation of the sandbox, and also every pre-signed file URL and every sandbox access token minted for the sandbox.                                                                                                                   |
| **`sandbox`**                 | `update`   | Label, network policy, secret, and lifecycle policy changes, and signing key rotation.                                                                                                                                                   |
| **`service_account`**         | `delete`   | The archiving of the account and its keys, after which the record survives.                                                                                                                                                              |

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

	actions, err := client.ListAuditActions(ctx) // [!code highlight] [!code word:ListAuditActions:1]
	if err != nil {
		log.Fatal(err)
	}
	for _, target := range actions.Targets {
		fmt.Println(target.TargetType, target.Actions)
	}
}
```

## Log structure

A log structure is the set of fields that every entry of a log holds. Each field records one part of an action, such as its actor or its result, so that entries from different actions can be compared and filtered field by field.

An audit log entry is a fixed set of fields that every entry shares, whatever the action. A field that does not apply to an action stays empty, such as the project of an action on the organization itself.

Read the fields to trace an action to its actor, credential, and request origin. Read the [metadata](#metadata) of an entry for the details of a change that the fields cannot hold, and its [outcome](#outcomes) for the class of its result.

| **Field**          | **Type**         | **Description**                                                                   |
| ------------------ | ---------------- | --------------------------------------------------------------------------------- |
| `id`               | string           | Unique log entry identifier                                                       |
| `org_id`           | string           | ID of the organization the action belongs to                                      |
| `project_id`       | string \| null   | ID of the project the action belongs to, or `null` for organization-level actions |
| `actor_kind`       | string           | Credential type of the actor: `user`, `api_key`, `org_key`, `vm`, or `system`     |
| `actor_user_id`    | string \| null   | ID of the user who performed the action, or `null` for a machine credential       |
| `actor_email`      | string \| null   | Email of the user who performed the action                                        |
| `actor_key_id`     | string \| null   | ID of the API key used, or `null` when the actor is a signed-in user              |
| `actor_key_prefix` | string \| null   | Prefix of the API key used, for identifying a key without exposing it             |
| `actor_service_account_id` | string \| null | ID of the service account that performed the action                          |
| `actor_created_by` | string \| null   | ID of the user who created the API key used, or `null` when the caller cannot view organization members |
| `actor_partner`    | string \| null   | Partner application that authenticated the actor                                  |
| `action`           | string           | Operation executed (e.g. `create`, `start`, `stop`)                               |
| `target_type`      | string           | Resource type affected (e.g. `sandbox`, `snapshot`)                               |
| `target_id`        | string \| null   | ID of the affected resource                                                       |
| `status_code`      | number           | HTTP status code of the result                                                    |
| `error_message`    | string \| null   | Error message if the action failed, or `null` for a successful action             |
| `ip_address`       | string \| null   | IP address of the request origin                                                  |
| `user_agent`       | string \| null   | User agent of the request origin                                                  |
| `metadata`         | object \| null   | Additional context about the action                                               |
| `created_at`       | string           | RFC 3339 timestamp of when the action occurred                                    |

### Metadata

Metadata is the extra context that an audit log entry carries about its action. It holds the details of one action that the fixed fields of an entry cannot express.

The metadata of an audit log entry is context about its action as it stood when the action was handled, and it never contains secret values. Its keys depend on the type of target and on the action.

Read the metadata to see the details of a change, such as the roles before and after it. A review then shows what a change did, not only that it happened.

| **Target type**               | **Action** | **Keys**                                                                                                                       |
| ----------------------------- | ---------- | -------------------------------------------------------------------------------------------------------------------------- |
| **`sandbox`**                 | `create`  | `class`, `region`                                                                                                           |
| **`sandbox`**                 | `fork`    | `forked_from`: ID of the source sandbox                                                                                    |
| **`snapshot`**                | `create`  | `kind`: `disk` or `full`                                                                                                   |
| **`image`**                   | `create`  | `region`                                                                                                                   |
| **`api_key`**                 | `create`  | `service_account_id` when the key was minted for a service account. Otherwise no metadata                                  |
| **`project`**                 | `update`  | `previous_name`, `name`                                                                                                    |
| **`project`**                 | `delete`  | `revoked_keys`: number of API keys revoked with the project                                                                |
| **`project_member`**          | `create`  | `user_ids` on a bulk add, where `target_id` is the project ID. A single add has no metadata and `target_id` is the user ID |
| **`project_member`**          | `delete`  | `revoked_keys`: number of API keys revoked with the membership                                                             |
| **`project_service_account`** | `delete`  | `revoked_keys`: number of API keys revoked with the membership                                                             |
| **`organization`**            | `update`  | `audit_logs_disabled` (boolean) when the entry records the audit logging toggle                                             |
| **`organization`**            | `delete`  | `revoked_keys`: number of API keys revoked, `revoked_org_keys`: number of organization API keys revoked, `projects`: number of projects deleted with the organization |
| **`organization_user`**       | `update`  | `previous_roles`, `roles`: arrays of role slugs                                                                            |
| **`organization_user`**       | `delete`  | `previous_roles`, `roles` (empty), `self_removal` (boolean), `revoked_keys`: number of API keys revoked with the membership |
| **`organization_invitation`** | `create`  | `email`, `previous_roles`, `roles`                                                                                         |
| **`organization_invitation`** | `delete`  | `email`, `previous_roles`, `roles` (empty)                                                                                 |
| **`organization_invitation`** | `decline` | `previous_roles`, `roles` (empty)                                                                                          |
| **`service_account`**         | `create`  | `previous_roles` (empty), `roles`                                                                                          |
| **`service_account`**         | `update`  | `previous_roles`, `roles`                                                                                                  |
| **`service_account`**         | `delete`  | `already_archived` (boolean), `revoked_keys`: number of API keys revoked with the account                                  |

### Outcomes

An outcome is the class of result that an action ended with, such as success or error. One class covers many specific results, which makes the results of different actions comparable.

The outcome of an audit log entry is the class of the status code that records the result of its action. It appears next to each entry as a short label, so a list of entries can be scanned by result.

Use outcomes to spot failed actions in the dashboard without reading the status code of each entry. An outcome names the class of a result, never its cause, which the entry itself holds.

| **Outcome**  | **Description**                          |
| ------------ | ---------------------------------------- |
| **Info**    | Informational (1xx codes)                |
| **Success** | Action succeeded (2xx codes)             |
| **Redirect** | Redirects (3xx codes)                    |
| **Error**   | Client/server error (4xx/5xx)            |
| **Unknown** | No status code was recorded on the entry |

## Turn audit logging off

Turn audit logging off to stop recording sandbox activity in the audit log of an organization. Audit logging is the capture of actions as audit log entries.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Turn off **Capture organization activity**

**API:**

```bash
# Read the current setting
curl 'https://api.daytona.com/orgs/{organizationId}/audit-logs/config' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

# Turn workload-plane capture off
curl 'https://api.daytona.com/orgs/{organizationId}/audit-logs/config' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{ "disabled": true }'
```

| **Field** | **Description** |
| --- | --- |
| `disabled` | Turns workload-plane capture off, or back on.<br />**Required** |

**Response:**

```json
{
  "disabled": true
}
```

| **Response field** | **Description** |
| --- | --- |
| `disabled` | Flag that is `true` when workload-plane capture is off. |

> **Notes:**
>
> - **Prerequisites:** The request must use a user sign-in token, because API keys cannot read or change the setting.
> - **Effects:** The setting stops only workload-plane capture, and only for actions after the request, so management-plane actions and earlier entries stay in the log. The change itself is recorded as an `update` entry on the organization.

## Permissions

Audit logs are scoped to the organization. Access is governed by two organization permissions, which you can grant through an [organization role](./organizations.md#roles). Administrators hold both permissions. The **Auditor** role holds only the read permission, so it can read the log but not turn logging off. An [organization API key](./api-keys.md#organization-api-keys) can hold the read permission but never the write permission.

| **Permission**    | **Grants**                                         |
| ----------------- | -------------------------------------------------- |
| **`read:audit`**  | Query audit logs and get the audit logging setting |
| **`write:audit`** | Turn audit logging on or off                       |
