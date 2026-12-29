# Daytona API: secrets

Manage project secrets. Values are encrypted at rest and never returned.

## Contents

- [List project secrets](#list-project-secrets)
- [Search secrets](#search-secrets)
- [Get a secret's metadata](#get-a-secrets-metadata)
- [Create or update a secret](#create-or-update-a-secret)
- [Update a secret](#update-a-secret)
- [Delete a secret](#delete-a-secret)

## List project secrets

`GET /secrets`

Deprecated: use `GET /secrets/search` to list the project's secrets.

**Auth:** `api_key` (`read:secrets`), `platform_token` (`read:secrets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `limit` | query | integer (int64) | No | Maximum number of items to return, 1–200 (default 100). A value below 1 is treated as 1, and a value above 200 as 200. |
| `cursor` | query | string | No | Opaque continuation token returned as `next_cursor` by a previous request |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The page of secrets | [SecretPage](./schemas.md#secretpage) (`application/json`) |
| 400 | The limit or cursor is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 410 | This deployment serves secret lists from search; use the search route named in the error's replacement field (`GONE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | Secrets are temporarily unavailable; try again (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Secrets are temporarily unavailable; try again (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Search secrets

`GET /secrets/search`

Searches the project's secrets using the supplied filters. Results may be briefly stale after a change.

**Auth:** `api_key` (`read:secrets`), `platform_token` (`read:secrets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `q` | query | string | No | Free text over the secret name (any substring, case-insensitive) and description. |
| `name` | query | string | No | Match this exact secret name. |
| `name_prefix` | query | string | No | Match names starting with this case-sensitive prefix. |
| `allowed_domain` | query | string | No | Match an allowed domain exactly. |
| `created_start_at` | query | string (date-time) | No | Inclusive lower bound on creation time. |
| `created_end_at` | query | string (date-time) | No | Exclusive upper bound on creation time. |
| `updated_start_at` | query | string (date-time) | No | Inclusive lower bound on last-modified time. |
| `updated_end_at` | query | string (date-time) | No | Exclusive upper bound on last-modified time. |
| `sort` | query | [SecretSearchSort](./schemas.md#secretsearchsort) | No | Sort field. Defaults to `name`. |
| `order` | query | [SortOrder](./schemas.md#sortorder) | No | Sort order. Defaults to `asc`. |
| `limit` | query | integer (int64) | No | Maximum number of items to return, 1–200 (default 100). A value below 1 is treated as 1, and a value above 200 as 200. |
| `cursor` | query | string | No | Opaque continuation token returned as `next_cursor` by a previous request |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The page of matching secrets | [SecretSearchPage](./schemas.md#secretsearchpage) (`application/json`) |
| 400 | A filter, timestamp, limit, or cursor is invalid (`BAD_REQUEST`). The query string is longer than 12,288 bytes (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 501 | Search is not enabled (`SEARCH_NOT_CONFIGURED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | Secrets are temporarily unavailable; try again (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Search is temporarily unavailable (`SEARCH_UNAVAILABLE`). Secrets are temporarily unavailable (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get a secret's metadata

`GET /secrets/{name}`

**Auth:** `api_key` (`read:secrets`), `platform_token` (`read:secrets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `name` | path | string | Yes | The secret name |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The secret metadata | [Secret](./schemas.md#secret) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Secret not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | Secrets are temporarily unavailable; try again (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Secrets are temporarily unavailable; try again (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Create or update a secret

`PUT /secrets/{name}`

Values are encrypted at rest and are write-only. A name is 1 to 256
characters: a letter or underscore, then letters, digits, underscores or
hyphens. A name with a hyphen is attached to a sandbox under an explicit
`env`.

**Auth:** `api_key` (`write:secrets`), `platform_token` (`write:secrets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `name` | path | string | Yes | The secret name |
| `If-None-Match` | header | string \| null | No | Set to `*` to create only when the secret is absent |

### Request Body

`application/json`: [SetSecretRequest](./schemas.md#setsecretrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `allowed_domains` | array of string | No | Required per-secret egress scope: hostnames or `*.` wildcards, or `["*"]` for any verified host. Hostnames must be ASCII with at least two LDH labels (1..63 characters each, no leading/trailing hyphen; at most 253 characters total). IP literals and public-suffix wildcards are rejected. Entries are lowercased, one trailing dot is removed, and duplicates are removed in input order on create and update. Empty or omitted is rejected. Existing stored rows are not migrated. |
| `aws` | [AwsSecretCredentials](./schemas.md#awssecretcredentials) | No | An AWS access key pair, for an `aws` secret: requests the sandbox signs with the stand-in key in `AWS_ACCESS_KEY_ID` are signed again with it on their way to the secret's allowed domains. Exactly one of `value` and `aws` is required. Write-only — never echoed back. Every call to IAM, Lake Formation, Deadline Cloud, DataZone and EKS Pod Identity, STS calls other than `GetCallerIdentity`, and some other calls whose answers carry AWS credentials are refused with 403; every other call within those domains is signed, and its answer reaches the sandbox, credentials included (an ECR registry token, for example). |
| `description` | string \| null | No | An optional user-facing description. |
| `value` | string | No | The secret value (max 64 KiB), for a `value` secret. Exactly one of `value` and `aws` is required. Write-only — never echoed back. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The secret metadata, updated | [Secret](./schemas.md#secret) (`application/json`) |
| 201 | The created secret metadata | [Secret](./schemas.md#secret) (`application/json`) |
| 400 | The name, request body, or conditional header is invalid, or the write would change the secret's kind (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | A concurrent request created the secret; retry the request (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 412 | The secret already exists (`SECRET_ALREADY_EXISTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | Secrets are temporarily unavailable; try again (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Secrets are temporarily unavailable (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Update a secret

`PATCH /secrets/{name}`

Update the value, allowed domains, description, or any combination of these;
omitted fields are unchanged. If you omit `value`, you can remove hosts from
the allowed domains but cannot add hosts. Running Linux, GPU, and macOS
sandboxes that support runtime secrets apply changes without a restart; use
`GET /sandboxes/{id}/secrets` to check when the revision is applied.

**Auth:** `api_key` (`write:secrets`), `platform_token` (`write:secrets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `name` | path | string | Yes | The secret name |

### Request Body

`application/json`: [UpdateSecretRequest](./schemas.md#updatesecretrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `allowed_domains` | array of string | No | The replacement egress scope, in the same form as on create. Without `value` or `aws`, every entry must already be covered by the stored scope: a request can remove hosts the secret reaches, never add them. To add hosts, send `value` or `aws` too. Omit it to keep the stored scope. |
| `aws` | [AwsSecretCredentials](./schemas.md#awssecretcredentials) | No | The replacement credentials of an `aws` secret, in the same form as on create. They replace the stored credentials whole: a `session_token` left out is removed. Write-only — never echoed back. Omit it to keep the stored credentials. |
| `description` | string \| null | No | The replacement description; `null` clears it. Omit it to keep the stored description. |
| `value` | string | No | The replacement value (max 64 KiB) of a `value` secret. Write-only — never echoed back. Omit it to keep the stored value. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The secret | [Secret](./schemas.md#secret) (`application/json`) |
| 400 | The request body is invalid, sends the field of the other secret kind, or adds hosts to the allowed domains without a new value or key pair (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Secret not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | Secrets are temporarily unavailable; try again (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Secrets are temporarily unavailable; try again (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Delete a secret

`DELETE /secrets/{name}`

Refused while a sandbox or bucket volume still references the secret.

**Auth:** `api_key` (`delete:secrets`), `platform_token` (`delete:secrets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `name` | path | string | Yes | The secret name |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Secret deleted |  |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Secret not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | A sandbox or bucket volume still references the secret, and the error names up to 20 of those the caller can read (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | Secrets are temporarily unavailable; try again (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Secrets are temporarily unavailable; try again (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---
