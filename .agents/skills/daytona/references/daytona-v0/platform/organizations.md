## Contents

- Personal vs Collaborative
- Create organization
- List organizations
- Leave organization
- Delete organization
- Roles
- Members
- Invitations
- Regions
- Organization settings
- Advanced operations
- OpenTelemetry configuration
- See Also




Daytona provides organizations as a way to group resources and enable collaboration. Users can work individually in their personal organization or together in a collaborative organization.

Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard) to manage your organizations, or use the [API](../api/README.md#daytona/tag/organizations) to manage them programmatically.

## Personal vs Collaborative

Every Daytona user starts with a personal organization, ideal for solo use and experimentation. Collaborative organizations are created manually and designed for company-wide collaboration with shared access and controls.

| **Feature**        | **Personal organization**        | **Collaborative organization**                 |
| ------------------ | -------------------------------- | ---------------------------------------------- |
| **Creation**       | Automatic on signup              | Manually by a user                             |
| **Members**        | Single user only                 | Multiple users (invite-based)                  |
| **Access Control** | No roles or permissions          | Roles with granular resource-based assignments |
| **Billing**        | Tied to individual user          | Shared across team members                     |
| **Use Case**       | Personal testing, small projects | Company/team development and production        |
| **Quota Scope**    | Per user                         | Shared across all members                      |
| **Deletable**      | No                               | Yes (by Owner)                                 |

Users can switch between their personal and collaborative organizations by using the dropdown in the [Daytona Dashboard ↗](https://app.daytona.io/dashboard) sidebar. Each organization has its own sandboxes, API keys, and resource quotas.

## Create organization

Daytona provides options to create organizations in [Daytona Dashboard ↗](https://app.daytona.io/dashboard/) or programmatically using the [API](../api/README.md#daytona/tag/organizations).

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/)
2. Expand the dropdown at the top-left corner of the sidebar to view your organizations
3. Click <Button>Create Organization</Button>
4. Enter the organization name
5. Select a [region](../python-sdk/regions.md)
6. Click <Button>Create</Button>

**API:**

```bash
curl 'https://app.daytona.io/api/organizations' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --data '{
  "name": "My Organization",
  "defaultRegionId": "us"
}'
```

## List organizations

List all organizations the authenticated user belongs to.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### Get by ID

Get an organization by ID.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## Leave organization

Leave an organization.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/)
2. Expand the dropdown at the top-left corner of the sidebar to view your organizations
3. Select the organization you want to leave
4. Click <Button>Settings</Button> in the sidebar
5. Click <Button>Leave Organization</Button>
6. Confirm by clicking <Button>Leave</Button>

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/leave' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## Delete organization

Delete an organization.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/)
2. Expand the dropdown at the top-left corner of the sidebar to view your organizations
3. Select the organization you want to delete
4. Click <Button>Settings</Button> in the sidebar
5. Click <Button>Delete Organization</Button>
6. Confirm the deletion by typing the organization name and clicking <Button>Delete</Button>

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## Roles

Users within an organization can have one of two different roles:

1. **Owners** have full administrative access to the organization and its resources. Organization owners can perform administrative actions.
2. **Members** have no administrative access to the organization, while their access to organization resources is based on [**Assignments**](#role-assignments).

### Role assignments

Assignments govern what a member can do to the organization's resources: which ones they can create, delete, configure or read. They do not govern what a member can do inside a running sandbox. Every member of an organization can address that organization's running sandboxes — running processes, reading and writing files, opening preview URLs and using the web terminal and the Computer Use desktop — whatever assignments they hold, including none. The organization is the trust boundary for sandbox compute, and no assignment withholds sandbox runtime access.

The list of available role assignments includes:

| Assignment                 | Description                                                                                        |
| -------------------------- | -------------------------------------------------------------------------------------------------- |
| **`Viewer (required)`**    | Grants read access to sandboxes, snapshots, and registries in the organization                     |
| **`Developer`**            | Grants the ability to create sandboxes in the organization                                         |
| **`Sandboxes Admin`**      | Grants admin access to sandboxes in the organization                                               |
| **`Snapshots Admin`**      | Grants admin access to snapshots in the organization                                               |
| **`Registries Admin`**     | Grants admin access to registries in the organization                                              |
| **`Volumes Admin`**        | Grants admin access to volumes in the organization                                                 |
| **`Super Admin`**          | Grants full access to all resources in the organization                                            |
| **`SSO Admin`**            | Grants permission to manage the organization's [SSO](./sso.md) connections and directory sync  |
| **`Auditor`**              | Grants access to audit logs in the organization                                                    |
| **`Infrastructure Admin`** | Grants admin access to infrastructure in the organization                                          |
| **`Limits Viewer`**        | Grants read-only access to the organization's usage and limits                                     |
| **`Billing Viewer`**       | Grants read-only access to the organization's spending, wallet, and billing information            |
| **`Billing Admin`**        | Grants full access to view and manage the organization's spending, wallet, and billing information |

### Create role

Create a new role in an organization.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/roles' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --data '{
  "name": "Maintainer",
  "description": "Can manage all resources",
  "permissions": ["write:sandboxes", "delete:sandboxes"]
}'
```

### List roles

List all roles in an organization.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/roles' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### Update role

Update a role in an organization.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/roles/ROLE_ID' \
  --request PUT \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --data '{
  "name": "Maintainer",
  "description": "Can manage all resources",
  "permissions": ["write:sandboxes", "delete:sandboxes"]
}'
```

### Delete role

Delete a role in an organization.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/roles/ROLE_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## Members

Daytona provides methods to manage members in an organization.

### List members

List all members in an organization.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/users' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### Invite members

Invite a new user to an organization.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/members)
2. Click <Button>Invite Member</Button>
3. Enter the email address of the user you want to invite
4. [Select a role](#roles) for the new user. If you select the **`Member`** role, define their [assignments](#role-assignments)

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/invitations' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --data '{
  "email": "mail@example.com",
  "role": "member",
  "assignedRoleIds": ["00000000-0000-0000-0000-000000000001"]
}'
```

### Remove members

Remove a user from an organization.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/members)
2. Click <Button>Remove</Button> next to the user you want to remove
3. Confirm the removal by clicking <Button>Remove</Button>

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/users/USER_ID' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### Update access

Update the access of a member in an organization.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/members)
2. Click the three-dot menu on the member row
3. Click <Button>Change Role</Button> or <Button>Manage Assignments</Button>
4. Update the role or assignments and click <Button>Save</Button>

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/users/USER_ID/access' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --data '{
  "role": "member",
  "assignedRoleIds": ["00000000-0000-0000-0000-000000000001"]
}'
```

## Invitations

Manage invitations in an organization.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/user/invitations)
2. Expand the dropdown at the bottom of the sidebar to view pending invitations to join other organizations.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/invitations' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### Get invitations count

Get the number of invitations in an organization.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/invitations/count' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### Accept invitation

Accept a pending organization invitation.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/)
2. Click your profile at the bottom-left of the sidebar
3. Click <Button>Invitations</Button>
4. Click the checkmark button on the invitation row

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/invitations/INVITATION_ID/accept' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

Once a user accepts an invitation to join an organization, they get access to resource quotas assigned to that organization and they may proceed by issuing a new [API key](./api-keys.md) and creating sandboxes.

### Decline invitation

Decline a pending organization invitation.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/)
2. Click your profile at the bottom-left of the sidebar
3. Click <Button>Invitations</Button>
4. Click the X button on the invitation row
5. Confirm by clicking <Button>Decline</Button>

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/invitations/INVITATION_ID/decline' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### List pending

List pending invitations for an organization.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/invitations' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### Update invitation

Update an invitation for an organization.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/members)
2. Scroll to the **Invitations** table
3. Click the three-dot menu on the invitation row
4. Click <Button>Edit</Button>
5. Update the role or assignments and click <Button>Update</Button>

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/invitations/INVITATION_ID' \
  --request PUT \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --data '{
  "role": "member",
  "assignedRoleIds": ["00000000-0000-0000-0000-000000000001"],
  "expiresAt": "2030-01-01T00:00:00.000Z"
}'
```

### Cancel invitation

Cancel an invitation for an organization.

1. Go to [Daytona Dashboard ↗](https://app.daytona.io/dashboard/members)
2. Scroll to the **Invitations** table
3. Click the three-dot menu on the invitation row
4. Click <Button>Cancel</Button>
5. Confirm by clicking <Button>Confirm</Button>

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/invitations/INVITATION_ID/cancel' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## Regions

Each organization has a default [region](../python-sdk/regions.md) that determines where sandboxes are created when no specific target is provided. Regions represent geographic or logical groupings of compute infrastructure. Organizations can update their default region and list the sandbox classes available in each region.

For more information on available region types, see the [Regions](../python-sdk/regions.md) guide.

### Set default region

Set the default region.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/default-region' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --data '{
  "defaultRegionId": "us"
}'
```

### List available sandbox classes

List the sandbox classes available to an organization. Each entry includes the region ID, the sandbox class, whether GPUs are available, and the allowed GPU types.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/available-sandbox-classes' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## Organization settings

The settings page in the [Daytona Dashboard ↗](https://app.daytona.io/dashboard/settings) allows you to view the organization ID and name, and optionally delete the organization if you don't need it anymore. This action is irreversible, so please proceed with caution. Personal organizations are there by default and cannot be deleted.

## Advanced operations

Daytona provides methods to perform advanced operations on an organization.

### Usage overview

Get the usage overview for an organization.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/usage' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### Legacy telemetry configuration

The experimental configuration endpoint rejects the `otel` field. Use [Update OTEL configuration](#update-otel-configuration) to configure collector endpoints and authentication headers.


## OpenTelemetry configuration

Manage the OpenTelemetry (OTEL) configuration for an organization. The configuration consists of a collector endpoint and optional headers sent with each export request.

Use a public HTTPS collector endpoint and put credentials in headers, not in the endpoint URL. Configure these values from a trusted administrative environment. Daytona's telemetry exporter uses these credentials; sandbox [Secrets](../python-sdk/secrets.md) do not resolve secret names or placeholders in this configuration.

### Get OTEL configuration

Get the OTEL configuration for an organization.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/otel-config' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### Get OTEL configuration by sandbox auth token

Get the OTEL configuration of the organization that owns a sandbox, identified by the sandbox auth token.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/otel-config/by-sandbox-auth-token/SANDBOX_AUTH_TOKEN' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

### Update OTEL configuration

Update the OTEL configuration for an organization. `endpoint` is required; `headers` and the sandbox signal fields are optional.

| **Field**                   | **Description**                                                                                                                                             |
| --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`endpoint`**              | Collector endpoint that receives the telemetry.                                                                                                             |
| **`headers`**               | Headers sent with each export request.                                                                                                                      |
| **`sandboxMetricsEnabled`** | Whether metrics reported by the organization's sandboxes are forwarded to the endpoint. Organization-level metrics are forwarded regardless. Default: `true`. |
| **`sandboxTracesEnabled`**  | Whether traces reported by the organization's sandboxes are forwarded to the endpoint. Default: `true`.                                                       |
| **`sandboxLogsEnabled`**    | Whether logs reported by the organization's sandboxes are forwarded to the endpoint. Default: `true`.                                                         |

When a sandbox signal field is omitted on update, the current value is kept.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/otel-config' \
  --request PUT \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --data '{
  "endpoint": "https://otel-collector.example.com:4318",
  "headers": {
    "x-api-key": "YOUR_COLLECTOR_API_KEY"
  },
  "sandboxMetricsEnabled": true,
  "sandboxTracesEnabled": true,
  "sandboxLogsEnabled": true
}'
```

### Delete OTEL configuration

Delete the OTEL configuration for an organization.

**API:**

```bash
curl 'https://app.daytona.io/api/organizations/ORGANIZATION_ID/otel-config' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## See Also

- [Python SDK](../python-sdk/README.md)
- [TypeScript SDK](../typescript-sdk/README.md)
- [Java SDK](../java-sdk/README.md)
- [Go SDK](../go-sdk/README.md)
- [Ruby SDK](../ruby-sdk/README.md)
