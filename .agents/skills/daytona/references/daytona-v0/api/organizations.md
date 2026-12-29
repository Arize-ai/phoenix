# Organizations API


## Contents

- GET `/organizations/invitations`
- GET `/organizations/invitations/count`
- POST `/organizations/invitations/{invitationId}/accept`/accept}
- POST `/organizations/invitations/{invitationId}/decline`/decline}
- GET `/organizations`
- POST `/organizations`
- PATCH `/organizations/{organizationId}/default-region`/default-region}
- PATCH `/organizations/{organizationId}/default-queue-timeout`/default-queue-timeout}
- GET `/organizations/{organizationId}`}
- DELETE `/organizations/{organizationId}`}
- GET `/organizations/{organizationId}/usage`/usage}
- GET `/organizations/{organizationId}/available-sandbox-classes`/available-sandbox-classes}
- POST `/organizations/{organizationId}/leave`/leave}
- GET `/organizations/otel-config/by-sandbox-auth-token/{authToken}`}
- GET `/organizations/sandbox-identity/by-sandbox-auth-token/{authToken}`}
- GET `/organizations/sandbox-telemetry/disabled-organization-ids`
- GET `/organizations/{organizationId}/otel-config`/otel-config}
- PUT `/organizations/{organizationId}/otel-config`/otel-config}
- DELETE `/organizations/{organizationId}/otel-config`/otel-config}
- PUT `/organizations/{organizationId}/experimental-config`/experimental-config}
- GET `/organizations/{organizationId}/roles`/roles}
- POST `/organizations/{organizationId}/roles`/roles}
- PUT `/organizations/{organizationId}/roles/{roleId}`/roles/{roleId}}
- DELETE `/organizations/{organizationId}/roles/{roleId}`/roles/{roleId}}
- GET `/organizations/{organizationId}/users`/users}
- POST `/organizations/{organizationId}/users/{userId}/access`/users/{userId}/access}
- DELETE `/organizations/{organizationId}/users/{userId}`/users/{userId}}
- GET `/organizations/{organizationId}/invitations`/invitations}
- POST `/organizations/{organizationId}/invitations`/invitations}
- PUT `/organizations/{organizationId}/invitations/{invitationId}`/invitations/{invitationId}}
- POST `/organizations/{organizationId}/invitations/{invitationId}/cancel`/invitations/{invitationId}/cancel}
- GET `/regions`
- POST `/regions`
- GET `/regions/{id}`}
- PATCH `/regions/{id}`}
- DELETE `/regions/{id}`}
- POST `/regions/{id}/regenerate-proxy-api-key`/regenerate-proxy-api-key}
- POST `/regions/{id}/regenerate-ssh-gateway-api-key`/regenerate-ssh-gateway-api-key}
- POST `/regions/{id}/regenerate-snapshot-manager-credentials`/regenerate-snapshot-manager-credentials}
- POST `/organizations/{organizationId}/identity-providers/workos-admin-portal-link`/identity-providers/workos-admin-portal-link}
- GET `/organizations/{organizationId}/identity-providers/workos-sso-connections`/identity-providers/workos-sso-connections}
- GET `/organizations/{organizationId}/identity-providers`/identity-providers}
- POST `/organizations/{organizationId}/identity-providers`/identity-providers}
- GET `/organizations/{organizationId}/identity-providers/{id}`/identity-providers/{id}}
- PATCH `/organizations/{organizationId}/identity-providers/{id}`/identity-providers/{id}}
- DELETE `/organizations/{organizationId}/identity-providers/{id}`/identity-providers/{id}}
- POST `/organizations/{organizationId}/identity-providers/test-connection`/identity-providers/test-connection}
- GET `/organizations/{organizationId}/gpu-capacity`/gpu-capacity}

## GET `/organizations/invitations` {#daytona/tag/organizations/GET/organizations/invitations}

**List organization invitations for authenticated user**

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | List of organization invitations | array of OrganizationInvitation |

---

## GET `/organizations/invitations/count` {#daytona/tag/organizations/GET/organizations/invitations/count}

**Get count of organization invitations for authenticated user**

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Count of organization invitations | number |

---

## POST `/organizations/invitations/{invitationId}/accept` {#daytona/tag/organizations/POST/organizations/invitations/{invitationId}/accept}

**Accept organization invitation**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `invitationId` | path | string | Yes | Invitation ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Organization invitation accepted successfully | OrganizationInvitation |

---

## POST `/organizations/invitations/{invitationId}/decline` {#daytona/tag/organizations/POST/organizations/invitations/{invitationId}/decline}

**Decline organization invitation**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `invitationId` | path | string | Yes | Invitation ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Organization invitation declined successfully |  |

---

## GET `/organizations` {#daytona/tag/organizations/GET/organizations}

**List organizations**

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | List of organizations | array of Organization |

---

## POST `/organizations` {#daytona/tag/organizations/POST/organizations}

**Create organization**

### Request Body

Schema: **CreateOrganization**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | The name of organization |
| `defaultRegionId` | string | Yes | The ID of the default region for the organization |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 201 | Organization created successfully | Organization |

---

## PATCH `/organizations/{organizationId}/default-region` {#daytona/tag/organizations/PATCH/organizations/{organizationId}/default-region}

**Set default region for organization**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Request Body

Schema: **UpdateOrganizationDefaultRegion**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `defaultRegionId` | string | Yes | The ID of the default region for the organization |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Default region set successfully |  |

---

## PATCH `/organizations/{organizationId}/default-queue-timeout` {#daytona/tag/organizations/PATCH/organizations/{organizationId}/default-queue-timeout}

**Set organization default queue timeout**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Request Body

Schema: **UpdateOrganizationDefaultQueueTimeout**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `defaultQueueTimeout` | integer | Yes | Default minutes to wait for runner assignment before cancelling sandbox creation. Null disables the default. A number must be a positive integer. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Default queue timeout updated successfully |  |

---

## GET `/organizations/{organizationId}` {#daytona/tag/organizations/GET/organizations/{organizationId}}

**Get organization by ID**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Organization details | Organization |

---

## DELETE `/organizations/{organizationId}` {#daytona/tag/organizations/DELETE/organizations/{organizationId}}

**Delete organization**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Organization deleted successfully |  |

---

## GET `/organizations/{organizationId}/usage` {#daytona/tag/organizations/GET/organizations/{organizationId}/usage}

**Get organization current usage overview**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Current usage overview | OrganizationUsageOverview |

---

## GET `/organizations/{organizationId}/available-sandbox-classes` {#daytona/tag/organizations/GET/organizations/{organizationId}/available-sandbox-classes}

**List available sandbox classes for organization**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Available sandbox classes | array of AvailableSandboxClass |

---

## POST `/organizations/{organizationId}/leave` {#daytona/tag/organizations/POST/organizations/{organizationId}/leave}

**Leave organization**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Organization left successfully |  |

---

## GET `/organizations/otel-config/by-sandbox-auth-token/{authToken}` {#daytona/tag/organizations/GET/organizations/otel-config/by-sandbox-auth-token/{authToken}}

**Get organization OTEL config by sandbox auth token**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `authToken` | path | string | Yes | Sandbox Auth Token |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | OTEL Config | OtelConfig |

---

## GET `/organizations/sandbox-identity/by-sandbox-auth-token/{authToken}` {#daytona/tag/organizations/GET/organizations/sandbox-identity/by-sandbox-auth-token/{authToken}}

**Get sandbox identity by sandbox auth token**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `authToken` | path | string | Yes | Sandbox Auth Token |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Sandbox identity | SandboxIdentity |

---

## GET `/organizations/sandbox-telemetry/disabled-organization-ids` {#daytona/tag/organizations/GET/organizations/sandbox-telemetry/disabled-organization-ids}

**List organizations whose sandbox telemetry must not be stored**

Used by the OTEL collector's store pipeline to drop these organizations' records before ClickHouse. Read from the database on every call; the collector polls it.

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Telemetry-disabled organization IDs | TelemetryDisabledOrganizations |

---

## GET `/organizations/{organizationId}/otel-config` {#daytona/tag/organizations/GET/organizations/{organizationId}/otel-config}

**Get organization OTEL config by organization ID**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | OTEL Config | OtelConfig |

---

## PUT `/organizations/{organizationId}/otel-config` {#daytona/tag/organizations/PUT/organizations/{organizationId}/otel-config}

**Update organization OpenTelemetry configuration**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Request Body

Schema: **OtelConfig**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `endpoint` | string | Yes | Endpoint |
| `headers` | object | No | Headers |
| `sandboxMetricsEnabled` | boolean | No | Whether metrics reported by the organization's sandboxes are forwarded to the endpoint. Organization-level metrics are forwarded regardless. Defaults to true; when omitted on update, the current value is kept. |
| `sandboxTracesEnabled` | boolean | No | Whether traces reported by the organization's sandboxes are forwarded to the endpoint. Defaults to true; when omitted on update, the current value is kept. |
| `sandboxLogsEnabled` | boolean | No | Whether logs reported by the organization's sandboxes are forwarded to the endpoint. Defaults to true; when omitted on update, the current value is kept. |
| `organizationId` | string | No | Organization ID the config belongs to |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | OpenTelemetry configuration updated successfully |  |

---

## DELETE `/organizations/{organizationId}/otel-config` {#daytona/tag/organizations/DELETE/organizations/{organizationId}/otel-config}

**Delete organization OpenTelemetry configuration**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | OpenTelemetry configuration deleted successfully |  |

---

## PUT `/organizations/{organizationId}/experimental-config` {#daytona/tag/organizations/PUT/organizations/{organizationId}/experimental-config}

**Update experimental configuration**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Request Body

Experimental configuration as a JSON object. Set to null to clear the configuration.


### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  |  |

---

## GET `/organizations/{organizationId}/roles` {#daytona/tag/organizations/GET/organizations/{organizationId}/roles}

**List organization roles**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | List of organization roles | array of OrganizationRole |

---

## POST `/organizations/{organizationId}/roles` {#daytona/tag/organizations/POST/organizations/{organizationId}/roles}

**Create organization role**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Request Body

Schema: **CreateOrganizationRole**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | The name of the role |
| `description` | string | Yes | The description of the role |
| `permissions` | array of string | Yes | The list of permissions assigned to the role |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 201 | Organization role created successfully | OrganizationRole |

---

## PUT `/organizations/{organizationId}/roles/{roleId}` {#daytona/tag/organizations/PUT/organizations/{organizationId}/roles/{roleId}}

**Update organization role**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |
| `roleId` | path | string | Yes | Role ID |

### Request Body

Schema: **UpdateOrganizationRole**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | The name of the role |
| `description` | string | Yes | The description of the role |
| `permissions` | array of string | Yes | The list of permissions assigned to the role |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Role updated successfully | OrganizationRole |

---

## DELETE `/organizations/{organizationId}/roles/{roleId}` {#daytona/tag/organizations/DELETE/organizations/{organizationId}/roles/{roleId}}

**Delete organization role**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |
| `roleId` | path | string | Yes | Role ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Organization role deleted successfully |  |

---

## GET `/organizations/{organizationId}/users` {#daytona/tag/organizations/GET/organizations/{organizationId}/users}

**List organization members**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | List of organization members | array of OrganizationUser |

---

## POST `/organizations/{organizationId}/users/{userId}/access` {#daytona/tag/organizations/POST/organizations/{organizationId}/users/{userId}/access}

**Update access for organization member**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |
| `userId` | path | string | Yes | User ID |

### Request Body

Schema: **UpdateOrganizationMemberAccess**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `role` | string | Yes | Organization member role |
| `assignedRoleIds` | array of string | Yes | Array of assigned role IDs |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Access updated successfully | OrganizationUser |

---

## DELETE `/organizations/{organizationId}/users/{userId}` {#daytona/tag/organizations/DELETE/organizations/{organizationId}/users/{userId}}

**Delete organization member**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |
| `userId` | path | string | Yes | User ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | User removed from organization successfully |  |

---

## GET `/organizations/{organizationId}/invitations` {#daytona/tag/organizations/GET/organizations/{organizationId}/invitations}

**List pending organization invitations**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | List of pending organization invitations | array of OrganizationInvitation |

---

## POST `/organizations/{organizationId}/invitations` {#daytona/tag/organizations/POST/organizations/{organizationId}/invitations}

**Create organization invitation**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Request Body

Schema: **CreateOrganizationInvitation**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `email` | string | Yes | Email address of the invitee |
| `role` | string | Yes | Organization member role for the invitee |
| `assignedRoleIds` | array of string | Yes | Array of assigned role IDs for the invitee |
| `expiresAt` | string (date-time) | No | Expiration date of the invitation |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 201 | Organization invitation created successfully | OrganizationInvitation |

---

## PUT `/organizations/{organizationId}/invitations/{invitationId}` {#daytona/tag/organizations/PUT/organizations/{organizationId}/invitations/{invitationId}}

**Update organization invitation**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |
| `invitationId` | path | string | Yes | Invitation ID |

### Request Body

Schema: **UpdateOrganizationInvitation**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `role` | string | Yes | Organization member role |
| `assignedRoleIds` | array of string | Yes | Array of role IDs |
| `expiresAt` | string (date-time) | No | Expiration date of the invitation |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Organization invitation updated successfully | OrganizationInvitation |

---

## POST `/organizations/{organizationId}/invitations/{invitationId}/cancel` {#daytona/tag/organizations/POST/organizations/{organizationId}/invitations/{invitationId}/cancel}

**Cancel organization invitation**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |
| `invitationId` | path | string | Yes | Invitation ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Organization invitation cancelled successfully |  |

---

## GET `/regions` {#daytona/tag/organizations/GET/regions}

**List all available regions for the organization**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | List of all available regions | array of Region |

---

## POST `/regions` {#daytona/tag/organizations/POST/regions}

**Create a new region**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Request Body

Schema: **CreateRegion**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | Region name |
| `proxyUrl` | string | No | Proxy URL for the region |
| `sshGatewayUrl` | string | No | SSH Gateway URL for the region |
| `snapshotManagerUrl` | string | No | Snapshot Manager URL for the region |
| `otelEndpoint` | string | No | OTel collector endpoint for sandboxes created in this region. When set, sandbox OTel data is sent to this endpoint instead of the Daytona-hosted collector and will not be available in the Daytona analytics API or dashboard. |
| `buildContextBucket` | string | No | S3 bucket in your AWS account that declarative-build context is uploaded to for this region. Requires buildContextBucketRegion and buildContextRoleArn. |
| `buildContextBucketRegion` | string | No | AWS region of buildContextBucket (standard aws partition only) |
| `buildContextRoleArn` | string | No | IAM role Daytona assumes (with your organization ID as ExternalId) to issue upload credentials for buildContextBucket |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 201 | The region has been successfully created. | CreateRegionResponse |

---

## GET `/regions/{id}` {#daytona/tag/organizations/GET/regions/{id}}

**Get region by ID**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |
| `id` | path | string | Yes | Region ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  | Region |

---

## PATCH `/regions/{id}` {#daytona/tag/organizations/PATCH/regions/{id}}

**Update region configuration**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |
| `id` | path | string | Yes | Region ID |

### Request Body

Schema: **UpdateRegion**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `proxyUrl` | string | No | Proxy URL for the region |
| `sshGatewayUrl` | string | No | SSH Gateway URL for the region |
| `snapshotManagerUrl` | string | No | Snapshot Manager URL for the region |
| `otelEndpoint` | string | No | OTel collector endpoint for sandboxes created in this region. When set, sandbox OTel data is sent to this endpoint instead of the Daytona-hosted collector and will not be available in the Daytona analytics API or dashboard. |
| `buildContextBucket` | string | No | S3 bucket in your AWS account that declarative-build context is uploaded to for this region. Requires buildContextBucketRegion and buildContextRoleArn. |
| `buildContextBucketRegion` | string | No | AWS region of buildContextBucket (standard aws partition only) |
| `buildContextRoleArn` | string | No | IAM role Daytona assumes (with your organization ID as ExternalId) to issue upload credentials for buildContextBucket |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  |  |

---

## DELETE `/regions/{id}` {#daytona/tag/organizations/DELETE/regions/{id}}

**Delete a region**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |
| `id` | path | string | Yes | Region ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | The region has been successfully deleted. |  |

---

## POST `/regions/{id}/regenerate-proxy-api-key` {#daytona/tag/organizations/POST/regions/{id}/regenerate-proxy-api-key}

**Regenerate proxy API key for a region**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |
| `id` | path | string | Yes | Region ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The proxy API key has been successfully regenerated. | RegenerateApiKeyResponse |

---

## POST `/regions/{id}/regenerate-ssh-gateway-api-key` {#daytona/tag/organizations/POST/regions/{id}/regenerate-ssh-gateway-api-key}

**Regenerate SSH gateway API key for a region**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |
| `id` | path | string | Yes | Region ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The SSH gateway API key has been successfully regenerated. | RegenerateApiKeyResponse |

---

## POST `/regions/{id}/regenerate-snapshot-manager-credentials` {#daytona/tag/organizations/POST/regions/{id}/regenerate-snapshot-manager-credentials}

**Regenerate snapshot manager credentials for a region**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |
| `id` | path | string | Yes | Region ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The snapshot manager credentials have been successfully regenerated. | SnapshotManagerCredentials |

---

## POST `/organizations/{organizationId}/identity-providers/workos-admin-portal-link` {#daytona/tag/organizations/POST/organizations/{organizationId}/identity-providers/workos-admin-portal-link}

**Generate a WorkOS Admin Portal link for configuring SSO or SCIM directory sync**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Request Body

Schema: **GenerateWorkosAdminPortalLink**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `intent` | object | Yes | Which setup flow to open: sso for a single sign-on connection, dsync for SCIM directory sync |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 201 | Admin Portal link generated; it expires five minutes after issuance | WorkosAdminPortalLink |

---

## GET `/organizations/{organizationId}/identity-providers/workos-sso-connections` {#daytona/tag/organizations/GET/organizations/{organizationId}/identity-providers/workos-sso-connections}

**List the SSO connections configured for the organization in WorkOS**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | SSO connections as configured in the WorkOS Admin Portal; empty when none exist | array of WorkosSsoConnection |

---

## GET `/organizations/{organizationId}/identity-providers` {#daytona/tag/organizations/GET/organizations/{organizationId}/identity-providers}

**List organization identity providers**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | List of identity providers | array of IdentityProvider |

---

## POST `/organizations/{organizationId}/identity-providers` {#daytona/tag/organizations/POST/organizations/{organizationId}/identity-providers}

**Create organization identity provider**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Request Body

Schema: **CreateIdentityProvider**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | Display name for the identity provider |
| `oidcConfig` | object | Yes | OIDC configuration |
| `emailDomains` | array of string | Yes | Email domains used for IdP discovery on the login form and to validate the user identity returned by the IdP. Required and must be non-empty unless `allowAnyDomain` is true. |
| `allowAnyDomain` | boolean | No | When true, the IdP accepts any email domain returned by the external provider. Disables the post-callback domain check and allows `emailDomains` to be empty. Only enable for trusted IdPs that strictly control which users can authenticate. |
| `trustEmailVerified` | boolean | No | When true, skip the `email_verified` claim check on SSO logins through this identity provider. Only intended for providers that never emit the claim (e.g. Microsoft Entra ID). Risky: only enable if the IdP strictly controls its users' email addresses. |
| `defaultAssignedRoleIds` | array of string | No | Organization role IDs assigned to users who join the organization via SSO through this identity provider. Roles must be global or belong to this organization. Empty (default) grants the lowest access: membership with no resource permissions. |
| `enabled` | boolean | No | Whether the identity provider is enabled |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 201 | Identity provider created successfully | IdentityProvider |

---

## GET `/organizations/{organizationId}/identity-providers/{id}` {#daytona/tag/organizations/GET/organizations/{organizationId}/identity-providers/{id}}

**Get organization identity provider**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |
| `id` | path | string | Yes | Identity provider ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Identity provider details | IdentityProvider |

---

## PATCH `/organizations/{organizationId}/identity-providers/{id}` {#daytona/tag/organizations/PATCH/organizations/{organizationId}/identity-providers/{id}}

**Update organization identity provider**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |
| `id` | path | string | Yes | Identity provider ID |

### Request Body

Schema: **UpdateIdentityProvider**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | No | Display name for the identity provider |
| `oidcConfig` | object | No | OIDC configuration |
| `emailDomains` | array of string | No | Email domains used for IdP discovery on the login form and to validate the user identity returned by the IdP. If provided and `allowAnyDomain` is not being set to true, must contain at least one domain. To clear domains in the same request, set `allowAnyDomain: true` and `emailDomains: []`. |
| `allowAnyDomain` | boolean | No | When true, the IdP accepts any email domain returned by the external provider. Disables the post-callback domain check and allows `emailDomains` to be empty. Only enable for trusted IdPs that strictly control which users can authenticate. |
| `trustEmailVerified` | boolean | No | When true, skip the `email_verified` claim check on SSO logins through this identity provider. Only intended for providers that never emit the claim (e.g. Microsoft Entra ID). Risky: only enable if the IdP strictly controls its users' email addresses. |
| `defaultAssignedRoleIds` | array of string | No | Organization role IDs assigned to users who join the organization via SSO through this identity provider. Roles must be global or belong to this organization. Empty grants the lowest access: membership with no resource permissions. |
| `enabled` | boolean | No | Whether the identity provider is enabled |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Identity provider updated successfully | IdentityProvider |

---

## DELETE `/organizations/{organizationId}/identity-providers/{id}` {#daytona/tag/organizations/DELETE/organizations/{organizationId}/identity-providers/{id}}

**Delete organization identity provider**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |
| `id` | path | string | Yes | Identity provider ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Identity provider deleted successfully |  |

---

## POST `/organizations/{organizationId}/identity-providers/test-connection` {#daytona/tag/organizations/POST/organizations/{organizationId}/identity-providers/test-connection}

**Test OIDC identity provider connection**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Request Body

Schema: **TestIdentityProviderConnection**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `issuerUrl` | string | Yes | OIDC Issuer URL to test |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Connection test result | TestIdentityProviderConnectionResponse |

---

## GET `/organizations/{organizationId}/gpu-capacity` {#daytona/tag/organizations/GET/organizations/{organizationId}/gpu-capacity}

**Get shared GPU capacity**

Returns a short-lived observation of the shared GPU fleet. Organization quotas and entitlements are not applied. Capacity can change immediately and sandbox creation remains authoritative.

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `organizationId` | path | string | Yes | Organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Shared GPU capacity grouped by GPU type. | GpuCapacityResponse |

---
