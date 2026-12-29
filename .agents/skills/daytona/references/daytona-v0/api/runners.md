# Runners API


## Contents

- GET `/runners`
- POST `/runners`
- GET `/runners/me`
- GET `/runners/me/snapshots`
- POST `/runners/me/api-key/rotate`
- GET `/runners/by-sandbox/{sandboxId}`}
- GET `/runners/by-snapshot/{snapshotId}`}
- GET `/runners/by-snapshot-ref`
- GET `/runners/{id}`}
- DELETE `/runners/{id}`}
- PATCH `/runners/{id}/scheduling`/scheduling}
- PATCH `/runners/{id}/draining`/draining}
- POST `/runners/{id}/api-key/rotate`/api-key/rotate}
- DELETE `/runners/{id}/api-key/rotate`/api-key/rotate}
- POST `/runners/{id}/api-key/rotate/commit`/api-key/rotate/commit}
- DELETE `/runners/{id}/api-key/previous`/api-key/previous}
- POST `/runners/{id}/api-key/rotate/rollback`/api-key/rotate/rollback}
- POST `/runners/healthcheck`

## GET `/runners` {#daytona/tag/runners/GET/runners}

**List all runners**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `regionId` | query | string | No | Filter runners by region ID |
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  | array of Runner |

---

## POST `/runners` {#daytona/tag/runners/POST/runners}

**Create runner**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Request Body

Schema: **CreateRunner**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `regionId` | string | Yes |  |
| `name` | string | Yes |  |
| `tags` | array of string | No | Tags to associate with the runner |
| `sandboxClass` | object | No | The sandbox class supported by the runner. Defaults to container when omitted or null. |
| `ipAddress` | string | No | When set, the runner's API key only authenticates requests coming from this IPv4 or IPv6 address |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 201 |  | CreateRunnerResponse |

---

## GET `/runners/me` {#daytona/tag/runners/GET/runners/me}

**Get info for authenticated runner**

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Runner info | RunnerFull |

---

## GET `/runners/me/snapshots` {#daytona/tag/runners/GET/runners/me/snapshots}

**Get snapshot refs for authenticated runner**

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Snapshot refs the runner is expected to have | array |

---

## POST `/runners/me/api-key/rotate` {#daytona/tag/runners/POST/runners/me/api-key/rotate}

**Rotate API key for authenticated runner**

Stages a new API key for the authenticated runner. The staged key is accepted for authentication immediately; the rotation is committed automatically once the runner starts authenticating with it. Only available to runners whose API key is bound to an IP address, and only with the active key. Fails with 409 if a rotation is already staged.

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  | RotateRunnerApiKeyResponse |

---

## GET `/runners/by-sandbox/{sandboxId}` {#daytona/tag/runners/GET/runners/by-sandbox/{sandboxId}}

**Get runner by sandbox ID**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `sandboxId` | path | string | Yes |  |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  | RunnerFull |

---

## GET `/runners/by-snapshot/{snapshotId}` {#daytona/tag/runners/GET/runners/by-snapshot/{snapshotId}}

**Get the runner that built a snapshot**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `snapshotId` | path | string | Yes |  |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  | RunnerFull |

---

## GET `/runners/by-snapshot-ref` {#daytona/tag/runners/GET/runners/by-snapshot-ref}

**Get runners by snapshot ref**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `ref` | query | string | Yes | Snapshot ref |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  | array of RunnerSnapshotDto |

---

## GET `/runners/{id}` {#daytona/tag/runners/GET/runners/{id}}

**Get runner by ID**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `id` | path | string | Yes | Runner ID |
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  | Runner |

---

## DELETE `/runners/{id}` {#daytona/tag/runners/DELETE/runners/{id}}

**Delete runner**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `id` | path | string | Yes | Runner ID |
| `force` | query | boolean | No | Delete the runner without waiting for sandboxes already marked for destruction. Requires the runner to have stopped reporting as ready. |
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 |  |  |

---

## PATCH `/runners/{id}/scheduling` {#daytona/tag/runners/PATCH/runners/{id}/scheduling}

**Update runner scheduling status**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `id` | path | string | Yes | Runner ID |
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  | Runner |

---

## PATCH `/runners/{id}/draining` {#daytona/tag/runners/PATCH/runners/{id}/draining}

**Update runner draining status**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `id` | path | string | Yes | Runner ID |
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  | Runner |

---

## POST `/runners/{id}/api-key/rotate` {#daytona/tag/runners/POST/runners/{id}/api-key/rotate}

**Stage runner API key rotation**

Generates and stages a new API key for the runner. The staged key is accepted for authentication immediately, but the API and proxy keep sending the current key to the runner until the rotation is committed. Restart the runner with both keys configured (new key first), then commit. Once the rotation is committed, remove the old key from the runner environment and restart it: an API version 2 runner accepts every key in its environment while the API accepts the first one, so a secondary key stays accepted on the runner until then. A runner that has rotated its own key no longer accepts its environment keys; never put a retired key back into a runner environment, not even as a secondary key.

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `id` | path | string | Yes | Runner ID |
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 |  | RotateRunnerApiKeyResponse |

---

## DELETE `/runners/{id}/api-key/rotate` {#daytona/tag/runners/DELETE/runners/{id}/api-key/rotate}

**Abort runner API key rotation**

Discards the staged API key. Safe at any point before commit. Idempotent.

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `id` | path | string | Yes | Runner ID |
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 |  |  |

---

## POST `/runners/{id}/api-key/rotate/commit` {#daytona/tag/runners/POST/runners/{id}/api-key/rotate/commit}

**Commit runner API key rotation**

Promotes the staged API key to active. Only commit once the runner accepts the staged key. The previous key keeps authenticating until the grace period ends.

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `id` | path | string | Yes | Runner ID |
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Request Body

Schema: **CommitRunnerApiKeyRotation**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `gracePeriodSeconds` | number | No | How long (in seconds) the previous API key keeps authenticating after the commit. Between 300 seconds (longer than the proxy runner-info cache) and 24 hours. Defaults to the server-configured grace period. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 |  |  |

---

## DELETE `/runners/{id}/api-key/previous` {#daytona/tag/runners/DELETE/runners/{id}/api-key/previous}

**Revoke previous runner API key**

Immediately revokes the retiring key from a committed rotation instead of waiting out the grace period. Senders still holding the old key will start failing. This only stops the API from accepting the old key: the runner keeps accepting it for as long as it is in the runner environment, so remove it there too when the key is compromised. Idempotent.

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `id` | path | string | Yes | Runner ID |
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 |  |  |

---

## POST `/runners/{id}/api-key/rotate/rollback` {#daytona/tag/runners/POST/runners/{id}/api-key/rotate/rollback}

**Roll back runner API key rotation**

Reverts a committed rotation while the previous key is still inside its grace period: swaps the active and previous keys and refreshes the grace deadline. The runner itself is not rolled back: a runner that rotated its own key stops accepting the restored key 5 minutes after it confirmed the commit, and an API version 2 runner stops accepting its environment keys once the API rejects the first one. To recover such a runner, re-key it instead: stage a key, start the runner with it first in its environment, then commit.

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `id` | path | string | Yes | Runner ID |
| `X-Daytona-Organization-ID` | header | string | No | Use with JWT to specify the organization ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 |  |  |

---

## POST `/runners/healthcheck` {#daytona/tag/runners/POST/runners/healthcheck}

**Runner healthcheck**

Endpoint for version 2 runners to send healthcheck and metrics. Updates lastChecked timestamp and runner metrics.

### Request Body

Schema: **RunnerHealthcheck**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `fabric` | [RunnerFabricHealth](#schema-runnerfabrichealth) | No |  |
| `metrics` | object | No | Runner metrics |
| `serviceHealth` | array of [RunnerServiceHealth](#schema-runnerservicehealth) | No | Health status of individual services on the runner |
| `domain` | string | No | Runner domain |
| `proxyUrl` | string | No | Runner proxy URL |
| `apiUrl` | string | No | Runner API URL |
| `sshGatewayUrl` | string | No | Address the SSH gateway dials to reach the runner SSH gateway |
| `appVersion` | string | Yes | Runner app version |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Healthcheck received |  |

---
