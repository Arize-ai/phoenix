# Daytona API: usage

Read project usage.

## Get current sandbox usage

`GET /sandboxes/{sandbox_id}/usage`

Deprecated: this endpoint is retired and always answers `410 GONE` for a well-formed sandbox ID. Read a sandbox's resource use from the analytics API instead (its base URL is the `analytics_url` field of `GET /config`), passing a `from` and a `to` RFC 3339 timestamp. `GET /orgs/{org_id}/sandboxes/{sandbox_id}/telemetry/metrics` returns its CPU, memory and disk readings over time where the deployment collects sandbox telemetry, for an organization API key that can read telemetry; `GET /usage/spending/sandboxes/{sandbox_id}` returns its billed usage, for a project API key that can read spending.

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 410 | The endpoint is retired. The error's message names the analytics routes that replace it, and its replacement field carries the telemetry metrics URL when the deployment advertises an analytics base URL (`GONE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get the project's spend budget

`GET /usage/budget`

Returns the project's monthly spend budget and its current status. A recent change can take up to 30 seconds to appear.

**Auth:** `api_key` (`read:spending`), `platform_token` (`read:spending`)

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The project's spend budget | [ProjectBudget](./schemas.md#projectbudget) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | The spend budget is temporarily unavailable (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---
