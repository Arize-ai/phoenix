# Organizations (Go SDK)

Manage your organizations and their resources.

Organizations are accounts that group the people who work together and the sandboxes and other resources they share. A user works alone in a personal organization, or shares sandboxes and API keys with a team in a collaborative organization.

Daytona places every project, with the sandboxes and API keys in it, in exactly one organization. The organization holds the members, their roles, and the billing of all its projects.

Use organizations to share sandboxes and billing with a team. Each member then works on the same sandboxes as the rest of the team, under the roles that the organization gives them.

## Contents

- [Personal vs Collaborative](#personal-vs-collaborative)
- [Create organization](#create-organization)
- [Operations](#operations)
- [Roles](#roles)
- [Members](#members)
- [Invitations](#invitations)
- [Limits](#limits)
- [Entitlements and feature flags](#entitlements-and-feature-flags)
- [Preview warning](#preview-warning)
- [OpenTelemetry configuration](#opentelemetry-configuration)
- [Permissions](#permissions)

## Personal vs Collaborative

Personal and collaborative organizations are the two kinds of organization: one belongs to a single user, and the other is shared by a team. A single-user account needs no roles or invitations, while a team account uses both to control who joins and what each person can do.

Every user has a personal organization of their own, and can also be a member of collaborative ones. Each organization of either kind holds its own sandboxes and API keys, with quotas of its own.

Use the personal organization to work alone, and [create a collaborative organization](#create-organization) when others need access to the same sandboxes. Team work then stays apart from the work that each member does alone.

| **Feature**        | **Personal organization**        | **Collaborative organization**                 |
| ------------------ | -------------------------------- | ---------------------------------------------- |
| **Creation**       | Automatic on signup              | Manually by a user                             |
| **Members**        | Single user only                 | Multiple users (invite-based)                  |
| **Access Control** | No roles or permissions          | Roles with fixed permission sets               |
| **Billing**        | Tied to individual user          | Shared across team members                     |
| **Use Case**       | Personal testing, small projects | Company/team development and production        |
| **Quota Scope**    | Per user                         | Shared across all members                      |
| **Deletable**      | No                               | Yes (by admins)                                |

## Create organization

Create an organization to set up an account that a team shares. An organization is an account that groups users and the resources they share, and controls what each member can access.

1. Go to [Daytona Dashboard ↗](https://app.daytona.com/dashboard)
2. Open the organization switcher in the header
3. Click **Create Organization**
4. Enter the name
5. Click **Create Organization**

**CLI:**

```bash
daytona org create 'My Organization'
```

| **Flag** | **Description** |
| --- | --- |
| `<name>` | Sets the organization name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters |

**API:**

```bash
curl 'https://api.daytona.com/orgs' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{
  "name": "My Organization"
}'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the organization name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters |

## Operations

Operations on organizations are the reads and changes made to organizations that a user already belongs to. They change the organizations a user works in and end the ones that are no longer needed.

### List organizations

List organizations to see every organization the authenticated user belongs to. A list operation returns the items in a collection that the calling user has permission to see.

1. Go to [Daytona Dashboard ↗](https://app.daytona.com/dashboard)
2. Open the organization switcher in the header

**CLI:**

```bash
daytona org list
```

**API:**

```bash
curl 'https://api.daytona.com/orgs' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Select organization

Select an organization to make it the default target of the requests that follow. A selection is a stored default that saves naming the target in every request.

1. Go to [Daytona Dashboard ↗](https://app.daytona.com/dashboard)
2. Open the organization switcher in the header
3. Select the organization

**CLI:**

```bash
daytona org use ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `[id\|name]` | Sets the organization to select.<br />**Format:** an organization ID or name |

> **Notes:**
>
> - **Effects:** Selecting an organization also selects the project you last used in it, or its default project.

### Get by ID

Get an organization by ID to read its name and settings. An ID is a unique value assigned to one resource when it is created, so a request by ID returns that resource and no other.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Open the organization switcher in the header
3. Select the organization

**CLI:**

```bash
daytona org get ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `[id\|name]` | Sets the organization to show.<br />**Format:** an organization ID or name |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

### Current user

The current user is the account that a request is authenticated as, identified by the credential the request carries. A client reads it to confirm which account its next requests act for.

1. Go to [Daytona Dashboard ↗](https://app.daytona.com/dashboard)
2. Open the profile menu

**CLI:**

```bash
# The signed-in user, the credential in use, and the selected organization and project
daytona whoami
```

**API:**

```bash
# The calling user: id, email, name
curl 'https://api.daytona.com/me' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

### Current organization API key

The current organization API key is the key that authenticates a request, described back to the program that presents it. A program reads it to learn what it may do without a second credential.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/api-keys/current' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

**Response:**

```json
{
  "id": "KEY_ID",
  "org_id": "ORGANIZATION_ID",
  "name": "my-org-key",
  "key_prefix": "dtno_...",
  "created_at": "2026-09-10T12:00:00Z",
  "revoked_at": null,
  "last_used_at": "2026-09-11T08:30:00Z",
  "org_permissions": ["read:audit"],
  "expires_at": null
}
```

| **Response field** | **Description** |
| --- | --- |
| `id` | ID of the API key.<br />**Format:** a UUID |
| `org_id` | ID of the organization that the key belongs to.<br />**Format:** a UUID |
| `name` | Name of the API key. |
| `key_prefix` | Leading characters of the secret token.<br />**Optional** |
| `created_at` | Time when the key was created.<br />**Format:** an RFC 3339 timestamp |
| `revoked_at` | Time when the key was revoked.<br />**Optional**<br />**Format:** an RFC 3339 timestamp<br />**Value:** `null` for an active key |
| `last_used_at` | Time when the key was last used.<br />**Optional**<br />**Format:** an RFC 3339 timestamp<br />**Value:** `null` for an unknown time |
| `org_permissions` | Organization permissions of the key.<br />**Format:** a list of permission names |
| `expires_at` | Time when the key expires.<br />**Optional**<br />**Format:** an RFC 3339 timestamp<br />**Value:** `null` for no expiry |

### Rename organization

Rename an organization to change the name that its members see. A rename changes the name of a resource and keeps its ID, so references by ID keep working.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Enter the new name in **Organization Name**
3. Click **Save**

**CLI:**

```bash
daytona org update ORGANIZATION_ID --name 'New Organization Name'
```

| **Flag** | **Description** |
| --- | --- |
| `<id\|name>` | Sets the organization to rename.<br />**Required**<br />**Format:** an organization ID or name |
| `--name` | Sets the new organization name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{
  "name": "New Organization Name"
}'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the new organization name.<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control characters |

### Leave organization

Leave an organization to give up access to it. Leaving a group ends the caller's own membership and the access that came with it, while the group and its resources remain.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Open the organization switcher in the header
3. Select the organization
4. Click **Leave Organization**

**CLI:**

```bash
daytona org leave ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `[id\|name]` | Sets the organization to leave.<br />**Format:** an organization ID or name |

> **Notes:**
>
> - **Compatibility:** The last admin of the organization cannot leave it.
> - **Effects:** Leaving revokes every API key that you created in the organization. The CLI also forgets its cached credentials for the organization.

**API:**

```bash
# Leaving is a self-removal: USER_ID is the id returned by GET /me
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/members/USER_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Compatibility:** The last admin of the organization cannot leave it.
> - **Effects:** Leaving revokes every API key that you created in the organization.

### Delete organization

Delete an organization to close an account that its team no longer uses. Deletion removes a resource permanently, together with the data stored only in it.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Open the organization switcher in the header
3. Select the organization
4. Click **Delete Organization**
5. Enter the organization name
6. Click **Delete**

**CLI:**

```bash
daytona org delete ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<id\|name>` | Sets the organization to delete.<br />**Required**<br />**Format:** an organization ID or name |

> **Notes:**
>
> - **Prerequisites:** The organization must hold no sandboxes, volumes, images, snapshots, or functions. The organization must have no outstanding balance.
> - **Compatibility:** The personal organization cannot be deleted. An organization synced from Daytona v0 cannot be deleted here, so contact support to delete it.
> - **Effects:** The deletion also removes the projects, members, roles, invitations, and API keys of the organization.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Prerequisites:** The organization must hold no sandboxes, volumes, images, snapshots, or functions. The organization must have no outstanding balance.
> - **Compatibility:** The personal organization cannot be deleted. An organization synced from Daytona v0 cannot be deleted here, so contact support to delete it.
> - **Effects:** The deletion also removes the projects, members, roles, invitations, and API keys of the organization.

## Roles

Roles are named sets of permissions that are granted to users as a unit. A user who holds several roles has the union of the permissions of all of them.

| **Role**                       | **Description**                                                                                      |
| ------------------------------ | ---------------------------------------------------------------------------------------------------- |
| **`admin`**                    | Full control of the organization, its members, and everything in it. Protected, so the organization always keeps at least one admin, and only an admin can grant or remove it |
| **`maintainer`**               | Full control of everything inside the organization's projects, with no authority over the organization itself |
| **`developer`**                | Run and manage sandboxes, invoke functions, and view everything a sandbox can use                    |
| **`read-only`**                | View every project resource, and change none of them                                                 |
| **`member`**                   | Sign in and see the organization, with no access to any resource                                     |
| **`auditor`**                  | Read the organization's [audit log](./audit-logs.md), without the ability to turn it off         |
| **`billing`**                  | See what the organization spends and manage how it pays                                              |
| **`spending-viewer`**          | See what the organization spends, and nothing about how it pays                                      |
| **`budget-manager`**           | Set and remove monthly budgets on the projects the member can access                                 |
| **`sso-admin`**                | Configure [single sign-on](../platform/sso.md) for the organization                                        |
| **`infrastructure-admin`**     | Read-only access to the organization. A reserved role kept so existing assignments continue to work  |
| **`sandboxes-manager`**        | Create, change, and delete sandboxes                                                                 |
| **`snapshots-manager`**        | Create, change, and delete snapshots and images                                                      |
| **`volumes-manager`**          | Create, change, and delete volumes                                                                   |
| **`registries-manager`**       | Create, change, and delete private container registries                                              |
| **`secrets-manager`**          | Create, change, and delete project secrets                                                           |
| **`functions-manager`**        | Deploy, invoke, change, and delete serverless functions                                              |

### List roles

List roles to see which roles can be granted and what each one allows. A role list names each role together with the permissions it grants, so roles can be compared before one is granted.

**CLI:**

```bash
# The built-in roles and the permissions each role grants
daytona role list

# The built-in roles, then the organization's custom roles
daytona role list --custom
```

| **Flag** | **Description** |
| --- | --- |
| `--custom` | Lists the roles of the selected organization, built-in and custom.<br />**Default:** `false` |

> **Notes:**
>
> - **Prerequisites:** `daytona role list --custom` must run under a sign-in, not an API key.

**API:**

```bash
# The built-in roles, then the organization's custom roles
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/roles' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

# The built-in roles only
curl 'https://api.daytona.com/roles' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

### Get role

Get a role to read the permissions that it grants. A permission is the right to perform one action on one kind of resource, such as reading sandboxes.

1. Go to [Daytona Roles ↗](https://app.daytona.com/dashboard/roles)
2. Click the permission count of the role

**CLI:**

```bash
daytona role get developer --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<role>` | Sets the role to show.<br />**Required**<br />**Format:** a built-in role ID, or a custom role UUID or name |
| `--org` | Sets the organization that the command acts on.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |

**API:**

```bash
# ROLE_ID is the identifier of a built-in role, such as developer, or the UUID of a custom role
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/roles/ROLE_ID' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

### Create custom role

Create a custom role to grant a set of permissions that no built-in role matches. A custom role is a role that an organization defines from its own choice of permissions.

1. Go to [Daytona Roles ↗](https://app.daytona.com/dashboard/roles)
2. Click **Create Role**
3. Enter the name
4. Optionally, enter the description
5. Select the permissions
6. Click **Create**

**CLI:**

```bash
daytona role create --org ORGANIZATION_ID \
  --name 'Sandbox operator' \
  --description 'Runs and manages sandboxes' \
  --project-permission read:sandboxes,write:sandboxes \
  --org-permission read:organization,read:projects,write:project_api_keys
```

| **Flag** | **Description** |
| --- | --- |
| `--name` | Sets the role name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control or invisible characters, unique in the organization ignoring case, and not the name of a built-in role |
| `--description` | Sets the purpose of the role.<br />**Maximum:** 256 characters |
| `--org` | Sets the organization that the command acts on.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |
| `--org-permission` | Sets the organization permissions that the role grants.<br />**Format:** a comma-separated list of permissions, repeatable<br />**Value:** the permissions that you hold |
| `--project-permission` | Sets the project permissions that the role grants.<br />**Format:** a comma-separated list of permissions, repeatable<br />**Value:** the permissions that you hold |

> **Notes:**
>
> - **Prerequisites:** The plan of the organization must include custom roles.
> - **Limits:** An organization holds at most 100 custom roles.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/roles' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{
  "name": "Sandbox operator",
  "description": "Runs and manages sandboxes",
  "project_permissions": ["read:sandboxes", "write:sandboxes"],
  "organization_permissions": ["read:organization", "read:projects", "write:project_api_keys"]
}'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the role name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control or invisible characters, unique in the organization ignoring case, and not the name of a built-in role |
| `project_permissions` | Sets the project permissions that the role grants.<br />**Required**<br />**Value:** the permissions that you hold |
| `organization_permissions` | Sets the organization permissions that the role grants.<br />**Required**<br />**Value:** the permissions that you hold |
| `description` | Sets the purpose of the role.<br />**Maximum:** 256 characters |

> **Notes:**
>
> - **Prerequisites:** The plan of the organization must include custom roles.
> - **Limits:** An organization holds at most 100 custom roles.

### Update custom role

Update a custom role to change its name and description, or what it grants. An update replaces the fields it names and leaves the others as they are.

1. Go to [Daytona Roles ↗](https://app.daytona.com/dashboard/roles)
2. Open the actions of the role
3. Click **Edit**
4. Select the permissions
5. Click **Save**

**CLI:**

```bash
# Report what the update would change, without applying it
daytona role update ROLE_ID --org ORGANIZATION_ID --project-permission read:sandboxes --dry-run

# Apply the update
daytona role update ROLE_ID --org ORGANIZATION_ID --project-permission read:sandboxes
```

| **Flag** | **Description** |
| --- | --- |
| `<role>` | Sets the custom role to change.<br />**Required**<br />**Format:** a custom role UUID or name |
| `--clear-org-permissions` | Removes every organization permission from the role. |
| `--clear-project-permissions` | Removes every project permission from the role. |
| `--description` | Sets the new purpose of the role.<br />**Maximum:** 256 characters |
| `--dry-run` | Shows the number of members, service accounts, pending invitations, and API keys that the update affects, without applying the update. |
| `--name` | Sets the new role name.<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control or invisible characters, unique in the organization ignoring case, and not the name of a built-in role |
| `--org` | Sets the organization that the command acts on.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |
| `--org-permission` | Replaces the organization permissions that the role grants.<br />**Format:** a comma-separated list of permissions, repeatable |
| `--project-permission` | Replaces the project permissions that the role grants.<br />**Format:** a comma-separated list of permissions, repeatable |

> **Notes:**
>
> - **Prerequisites:** The plan of the organization must include custom roles, unless the update only removes permissions.
> - **Compatibility:** --clear-org-permissions cannot be set with --org-permission, nor --clear-project-permissions with --project-permission.
> - **Effects:** The update applies to every member, service account, and invitation that holds the role, and revokes their API keys that exceed the new permissions.

**API:**

```bash
# Report what the update would change, without applying it
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/roles/ROLE_ID/update-preview' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{
  "project_permissions": ["read:sandboxes"]
}'

# Apply the update
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/roles/ROLE_ID' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{
  "project_permissions": ["read:sandboxes"]
}'
```

| **Field** | **Description** |
| --- | --- |
| `description` | Sets the new purpose of the role.<br />**Maximum:** 256 characters |
| `name` | Sets the new role name.<br />**Minimum:** 1 character<br />**Maximum:** 64 characters<br />**Format:** text without control or invisible characters, unique in the organization ignoring case, and not the name of a built-in role |
| `organization_permissions` | Replaces the organization permissions that the role grants. |
| `project_permissions` | Replaces the project permissions that the role grants. |

> **Notes:**
>
> - **Prerequisites:** The plan of the organization must include custom roles, unless the update only removes permissions.
> - **Effects:** The update applies to every member, service account, and invitation that holds the role, and revokes their API keys that exceed the new permissions.

### Delete custom role

Delete a custom role to remove a role that no one needs anymore. Deleting a role removes it from the set of roles that members can be granted.

1. Go to [Daytona Roles ↗](https://app.daytona.com/dashboard/roles)
2. Open the actions of the role
3. Click **Delete**

**CLI:**

```bash
daytona role delete ROLE_ID --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<role>` | Sets the custom role to delete.<br />**Required**<br />**Format:** a custom role UUID or name |
| `--org` | Sets the organization that the command acts on.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |

> **Notes:**
>
> - **Prerequisites:** No member, service account, or pending invitation can hold the role.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/roles/ROLE_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Prerequisites:** No member, service account, or pending invitation can hold the role.

### List permissions

List permissions to see every permission that roles and API keys can grant. A permission list names each permission once, so roles and keys refer to the same set of names.

**API:**

```bash
# Every permission; scope=project or scope=organization restricts the list to one scope
curl 'https://api.daytona.com/permissions?scope=project' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `scope` | Restricts the list to one permission scope.<br />**Default:** both scopes<br />**Value:** `project` or `organization` |

## Members

Members are user accounts that belong to a group and hold access to its shared resources through the roles they are granted. A membership ties one account to one group, so the same account can be a member of several groups at once.

### List members

List members to see who belongs to an organization. A membership list shows every user who belongs to a group, together with the roles that each of those users holds.

**CLI:**

```bash
daytona member list --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--org` | Sets the organization that the command acts on.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/members' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Invite members

Invite a user to an organization to give that user access to its resources. An invitation is an offer of membership sent to an email address, and the invited user joins only after accepting it.

1. Go to [Daytona Members ↗](https://app.daytona.com/dashboard/members)
2. Click **Invite Member**
3. Enter the email address
4. Select the [roles](#roles)
5. Click **Send Invitation**

**CLI:**

```bash
daytona invite create mail@example.com --org ORGANIZATION_ID --role developer
```

| **Flag** | **Description** |
| --- | --- |
| `<email>` | Sets the email address to invite.<br />**Required** |
| `--org` | Sets the organization that the command acts on.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |
| `--role` | Sets the roles that the invitee receives.<br />**Default:** `developer`<br />**Format:** a comma-separated list of roles, repeatable<br />**Value:** [built-in role](./organizations.md#roles) IDs, or custom role UUIDs or names, of roles that grant only the permissions that you hold |

> **Notes:**
>
> - **Compatibility:** The personal organization cannot have invitations.
> - **Limits:** An invitation expires after 14 days. Pending invitations count toward the member limit of the organization.
> - **Effects:** Inviting the same address again replaces the roles of its invitation and restarts its expiry. A new invitation email carries a new link, and the link of the earlier email stops working.

**API:**

```bash
# roles defaults to ["developer"] when omitted
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/invitations' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{
  "email": "mail@example.com",
  "roles": ["developer"]
}'
```

| **Field** | **Description** |
| --- | --- |
| `email` | Sets the email address to invite.<br />**Required** |
| `roles` | Sets the roles that the invitee receives.<br />**Default:** `["developer"]`<br />**Minimum:** 1 role<br />**Maximum:** every built-in and custom role of the organization<br />**Value:** roles that grant only the permissions that you hold |

> **Notes:**
>
> - **Compatibility:** The personal organization cannot have invitations.
> - **Limits:** An invitation expires after 14 days. Pending invitations count toward the member limit of the organization.
> - **Effects:** Inviting the same address again replaces the roles of its invitation and restarts its expiry. A new invitation email carries a new link, and the link of the earlier email stops working.

### Remove members

Remove a member from an organization to take away that member's access. Removal ends the membership of another user in a group and revokes the access that the membership granted.

1. Go to [Daytona Members ↗](https://app.daytona.com/dashboard/members)
2. Open the actions of the member
3. Click **Remove from organization**

**CLI:**

```bash
# Preview what the member loses before removing them
daytona member remove USER_ID --org ORGANIZATION_ID --dry-run

daytona member remove USER_ID --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<user>` | Sets the member to remove.<br />**Required**<br />**Format:** a user ID, email address, or name<br />**Value:** `me` for the signed-in user |
| `--dry-run` | Shows the number of API keys that the removal revokes, without removing the member. |
| `--org` | Sets the organization that the command acts on.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |

> **Notes:**
>
> - **Compatibility:** The last admin of the organization cannot be removed. You cannot remove a member who holds permissions that you do not have.
> - **Effects:** The removal revokes every API key that the member created in the organization. The API keys of service accounts stay.

**API:**

```bash
# Preview what the member loses before removing them
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/members/USER_ID/removal-preview' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/members/USER_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Compatibility:** The last admin of the organization cannot be removed. You cannot remove a member who holds permissions that you do not have.
> - **Effects:** The removal revokes every API key that the member created in the organization. The API keys of service accounts stay.

### Update access

Update the access of a member to change what that member is allowed to do in an organization. Access is the set of actions that a user may perform, and under role-based access control it changes only when the roles of that user change.

1. Go to [Daytona Members ↗](https://app.daytona.com/dashboard/members)
2. Open the actions of the member
3. Click **Edit roles**
4. Select the [roles](#roles)
5. Click **Save**

**CLI:**

```bash
# Replace the member's role set
daytona member update USER_ID --org ORGANIZATION_ID --role maintainer,billing

# Rehearse the change without applying it
daytona member update USER_ID --org ORGANIZATION_ID --role read-only --dry-run
```

| **Flag** | **Description** |
| --- | --- |
| `<user>` | Sets the member whose roles to replace.<br />**Required**<br />**Format:** a user ID, email address, or name |
| `--role` | Replaces the roles of the member.<br />**Required**<br />**Format:** a comma-separated list of roles, repeatable<br />**Value:** [built-in role](./organizations.md#roles) IDs, or custom role UUIDs or names, of roles that grant only the permissions that you hold |
| `--dry-run` | Shows the number of API keys that the change revokes, without applying the change. |
| `--org` | Sets the organization that the command acts on.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |

> **Notes:**
>
> - **Compatibility:** You cannot change your own roles. The last admin of the organization cannot lose the admin role.
> - **Effects:** The change revokes the API keys of the member that grant permissions the new roles do not allow.

**API:**

```bash
# Replace the member's role set
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/members/USER_ID' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{
  "roles": ["maintainer", "billing"]
}'

# Rehearse the change without applying it: { "revoked_api_keys": ..., "revoked_preview_grants": ... }
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/members/USER_ID/update-preview' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{
  "roles": ["read-only"]
}'
```

| **Field** | **Description** |
| --- | --- |
| `roles` | Replaces the roles of the member.<br />**Required**<br />**Minimum:** 1 role<br />**Maximum:** every built-in and custom role of the organization<br />**Value:** roles that grant only the permissions that you hold |

> **Notes:**
>
> - **Compatibility:** You cannot change your own roles. The last admin of the organization cannot lose the admin role.
> - **Effects:** The change revokes the API keys of the member that grant permissions the new roles do not allow.

## Invitations

Invitations are offers of membership that wait for an answer from the person invited. An invitation token is a long random string that identifies one invitation and is hard to guess.

**CLI:**

```bash
# Show the invitation behind the dtni_ token or the link from the invitation email
daytona invite get INVITATION_TOKEN
```

| **Flag** | **Description** |
| --- | --- |
| `<token\|link>` | Sets the invitation to show.<br />**Required**<br />**Format:** the invitation token, which starts with dtni_, or the invitation link |

**API:**

```bash
# Show the invitation behind the dtni_ token from the invitation email
curl 'https://api.daytona.com/invitations/lookup' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{ "token": "INVITATION_TOKEN" }'
```

| **Field** | **Description** |
| --- | --- |
| `token` | Sets the invitation to show.<br />**Required**<br />**Format:** the invitation token, which starts with dtni_ |

### Accept invitation

Accept a pending organization invitation to join the organization that sent it. Accepting an invitation turns an offer of membership into actual membership in the group that sent the offer.

1. Open the link in the invitation email
2. Click **Accept**

**CLI:**

```bash
daytona invite accept INVITATION_TOKEN
```

| **Flag** | **Description** |
| --- | --- |
| `<token\|link>` | Sets the invitation to accept.<br />**Required**<br />**Format:** the invitation token, which starts with dtni_, or the invitation link |

> **Notes:**
>
> - **Limits:** An invitation expires 14 days after it is sent.
> - **Effects:** The request adds the signed-in account, whatever its email address. An account that is already a member keeps its current roles.

**API:**

```bash
curl 'https://api.daytona.com/invitations/accept' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{ "token": "INVITATION_TOKEN" }'
```

| **Field** | **Description** |
| --- | --- |
| `token` | Sets the invitation to accept.<br />**Required**<br />**Format:** the invitation token, which starts with dtni_ |

> **Notes:**
>
> - **Limits:** An invitation expires 14 days after it is sent.
> - **Effects:** The request adds the signed-in account, whatever its email address. An account that is already a member keeps its current roles.

### Decline invitation

Decline a pending invitation to refuse membership in the organization that sent it. Declining an invitation refuses the offer of membership, so the invited user does not join.

1. Open the link in the invitation email
2. Click **Decline**

**CLI:**

```bash
daytona invite decline INVITATION_TOKEN
```

| **Flag** | **Description** |
| --- | --- |
| `<token\|link>` | Sets the invitation to decline.<br />**Required**<br />**Format:** the invitation token, which starts with dtni_, or the invitation link |

> **Notes:**
>
> - **Effects:** The invitation stays in the invitation list of the organization as declined until it is canceled or sent again.

**API:**

```bash
curl 'https://api.daytona.com/invitations/decline' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{ "token": "INVITATION_TOKEN" }'
```

| **Field** | **Description** |
| --- | --- |
| `token` | Sets the invitation to decline.<br />**Required**<br />**Format:** the invitation token, which starts with dtni_ |

> **Notes:**
>
> - **Effects:** The invitation stays in the invitation list of the organization as declined until it is canceled or sent again.

### List pending

List pending invitations to see who has been invited to an organization and has not joined yet. A pending invitation is one that has been sent and still waits for its recipient to accept or decline.

1. Go to [Daytona Members ↗](https://app.daytona.com/dashboard/members)
2. Navigate to the **Invitations** section

**CLI:**

```bash
daytona invite list --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--org` | Sets the organization that the command acts on.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |

> **Notes:**
>
> - **Effects:** The list also holds declined and expired invitations, each with its status, newest first.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/invitations' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

> **Notes:**
>
> - **Effects:** The list also holds declined and expired invitations, each with its status, newest first.

### Cancel invitation

Cancel an invitation to withdraw an offer of membership that should no longer stand. Canceling an invitation withdraws the offer before its recipient answers, so it can no longer be accepted.

1. Go to [Daytona Members ↗](https://app.daytona.com/dashboard/members)
2. Open the actions of the invitation
3. Click **Revoke invitation**

**CLI:**

```bash
daytona invite revoke INVITATION_ID --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<id>` | Sets the invitation to revoke.<br />**Required**<br />**Format:** an invitation ID |
| `--org` | Sets the organization that the command acts on.<br />**Default:** the selected organization<br />**Format:** an organization ID or name |

> **Notes:**
>
> - **Compatibility:** The request also works on declined and expired invitations, and removes them from the list.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/invitations/INVITATION_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Compatibility:** The request also works on declined and expired invitations, and removes them from the list.

## Limits

Limits are caps on how many resources an account can hold or run at the same time. A request that would take the usage of an account past a cap is refused.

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

	limits, err := client.Limits(ctx, nil) // [!code highlight] [!code word:Limits:1]
	if err != nil {
		log.Fatal(err)
	}
	concurrent := limits.Sandboxes.Concurrent
	if concurrent.Limit == nil {
		fmt.Printf("Concurrent sandboxes: %d of unlimited\n", concurrent.Usage)
	} else {
		fmt.Printf("Concurrent sandboxes: %d of %d\n", concurrent.Usage, *concurrent.Limit)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `OrganizationID` | Sets the organization whose limits to get.<br />**Default:** the organization of the API key, with API key authentication only<br />**Format:** an organization ID |

> **Notes:**
>
> - **Effects:** With a project API key, the response leaves out the member counts. Some limits that Daytona sets for each organization are not in the response.

### Set the timeout cap

Set the timeout cap to bound how long the timeouts of sandboxes in an organization can be. A cap is an upper bound that every request is checked against.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Click **Edit** in **Sandbox Timeouts**
3. Enter the **Maximum timeout (seconds)**
4. Click **Save**

**API:**

```bash
# Cap every sandbox timeout in the organization at 1 hour
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{ "max_sandbox_timeout_seconds": 3600 }'

# Clear the cap and inherit the platform maximum
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{ "max_sandbox_timeout_seconds": null }'
```

| **Field** | **Description** |
| --- | --- |
| `max_sandbox_timeout_seconds` | Sets the longest timeout that a sandbox in the organization can have, in seconds.<br />**Minimum:** `1`<br />**Maximum:** the plan maximum, or the platform maximum of `86400` by default when the plan sets none<br />**Value:** `null` for the plan or platform maximum |

> **Notes:**
>
> - **Effects:** A later request that asks for a sandbox timeout longer than the cap is refused, not shortened to fit.

## Entitlements and feature flags

Entitlements are the capabilities that a plan grants to an account, and feature flags turn platform features on or off per account. A client reads both to decide which features to offer.

### Entitlements

Entitlements are the plan features that an account may use, each named by a key. A client checks a key before it offers the feature that the key names.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/entitlements' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "entitlements": {
    "preview_warning_opt_out": false
  }
}
```

| **Response field** | **Description** |
| --- | --- |
| `entitlements` | Entitlements of the organization, keyed by entitlement name.<br />**Format:** an object that maps each entitlement key to `true` or `false` |

### Feature flags

Feature flags are switches that turn a feature on or off for some accounts without a new release. They let a platform roll a feature out in stages or limit it to chosen accounts.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/feature-flags' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

## Preview warning

A preview warning is a page that a browser visitor sees, and has to click through, before a sandbox preview opens. It warns the visitor before content served from a sandbox loads.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Turn off **Show a warning page before sandbox previews**

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/preview-warning' \
  --request PATCH \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "disabled": true }'
```

| **Field** | **Description** |
| --- | --- |
| `disabled` | Sets whether sandbox previews skip the warning page.<br />**Required** |

> **Notes:**
>
> - **Prerequisites:** The plan of the organization must include turning off the preview warning when disabled is `true`.
> - **Effects:** A plan change that drops this feature turns the warning page back on.

## OpenTelemetry configuration

[OpenTelemetry configuration](./opentelemetry.md#forward-sandbox-telemetry) is the setting that tells a platform where to send its telemetry: the logs, traces, and metrics that programs and the systems they run on produce. A collector at that address receives the data in the OpenTelemetry format and forwards it to one or more observability backends. The backends can then change without a change to the setting.

## Permissions

Organization settings and membership are governed by organization permissions. You can grant each of these permissions through an [organization role](./organizations.md#roles).

Every role includes the organization read permission, and leaving an organization requires only that permission. A project API key gets the organization limits with the permission to read limits instead. The [audit logs](./audit-logs.md) record organization changes, invitations, and member changes.

| **Permission**            | **Grants**                                                                                       |
| ------------------------- | ------------------------------------------------------------------------------------------------ |
| **`read:organization`**   | Get the organization, its limits, entitlements, feature flags, and telemetry configuration       |
| **`write:organization`**  | Rename the organization, change its timeout cap, preview warning, and telemetry configuration, and manage [webhooks](../platform/webhooks.md) |
| **`delete:organization`** | Delete the organization                                                                          |
| **`read:members`**        | List members and pending invitations                                                             |
| **`write:members`**       | Invite members, change their access, and cancel invitations                                      |
| **`delete:members`**      | Remove members                                                                                   |
| **`write:roles`**         | Create and update custom roles                                                                   |
| **`delete:roles`**        | Delete custom roles                                                                              |
| **`read:sso`**            | List [SSO](../platform/sso.md) connections                                                                |
| **`write:sso`**           | Create SSO and directory sync setup links                                                        |
