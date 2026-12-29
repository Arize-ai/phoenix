# Jobs API


## Contents

- GET `/jobs`
- GET `/jobs/poll`
- GET `/jobs/{jobId}`}
- POST `/jobs/{jobId}/registry-mtls/{registryId}`/registry-mtls/{registryId}}
- POST `/jobs/{jobId}/status`/status}

## GET `/jobs` {#daytona/tag/jobs/GET/jobs}

**List jobs for the runner**

Returns a paginated list of jobs for the runner, optionally filtered by status.

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `page` | query | integer | No | Page number of the results |
| `limit` | query | integer | No | Maximum number of jobs to return (default: 100, max: 500) |
| `status` | query | string | No | Filter jobs by status |
| `offset` | query | integer | No | Number of jobs to skip for pagination (default: 0) |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | List of jobs for the runner | PaginatedJobs |

---

## GET `/jobs/poll` {#daytona/tag/jobs/GET/jobs/poll}

**Long poll for jobs**

Long poll endpoint for runners to fetch pending jobs. Returns immediately if jobs are available, otherwise waits up to timeout seconds.

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `timeout` | query | integer | No | Timeout in seconds for long polling (default: 30, max: 60) |
| `limit` | query | integer | No | Maximum number of jobs to return (default: 10, max: 100) |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | List of jobs for the runner | PollJobsResponse |

---

## GET `/jobs/{jobId}` {#daytona/tag/jobs/GET/jobs/{jobId}}

**Get job details**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `jobId` | path | string | Yes | ID of the job |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Job details | Job |

---

## POST `/jobs/{jobId}/registry-mtls/{registryId}` {#daytona/tag/jobs/POST/jobs/{jobId}/registry-mtls/{registryId}}

**Redeem registry mTLS credentials for an active job**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `jobId` | path | string | Yes | ID of the job |
| `registryId` | path | string | Yes | Registry credential reference from the job payload |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Ephemeral registry mTLS credentials | RegistryMtlsCredentialsDto |
| 404 | Registry credentials not found |  |

---

## POST `/jobs/{jobId}/status` {#daytona/tag/jobs/POST/jobs/{jobId}/status}

**Update job status**

### Parameters

| Name | In | Type | Required | Description |
|------|-----|------|----------|-------------|
| `jobId` | path | string | Yes | ID of the job |

### Request Body

Schema: **UpdateJobStatus**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `status` | object | Yes | The new status of the job |
| `errorMessage` | string | No | Error message if the job failed |
| `resultMetadata` | string | No | Result metadata for the job |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | Job status updated successfully | Job |

---
