# Operations (TypeScript SDK)

Work with sandboxes after they are created, without changing their state.

Operations are the reads and changes made on sandboxes that already exist, after they are created. They let a program keep track of the sandboxes it runs, including the ones that another program created.

Daytona runs operations on existing sandboxes without changing their state, so a stopped sandbox stays stopped. Each operation acts on the sandboxes of one project, and a change that it makes, such as a new label, lasts until the next change.

Use operations to find a sandbox and read its current state, or to label it for later lookup. To create a sandbox, see [sandboxes](../platform/sandboxes.md#create-sandboxes), and to change its state, see [lifecycle](./lifecycle.md).

## Contents

- [List sandboxes](#list-sandboxes)
- [Search sandboxes](#search-sandboxes)
- [Get a sandbox](#get-a-sandbox)
- [Find sandboxes by name](#find-sandboxes-by-name)
- [Create an access token](#create-an-access-token)
- [Sign an access URL](#sign-an-access-url)
- [Label sandboxes](#label-sandboxes)
- [Logs](#logs)
- [Metrics](#metrics)

## List sandboxes

List sandboxes to see the sandboxes of a project with their names and states. A paginated list returns a large collection in pages, and each page continues where the last one ended.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const page = await daytona.v2.list() // [!code highlight] [!code word:list:1]
for (const sandbox of page.items) {
  console.log(sandbox.id, sandbox.name, sandbox.state)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

> **Notes:**
>
> - **Effects:** The list holds the newest sandboxes first, including the ones that are being destroyed. It also holds the sandboxes that wait in the [capacity queue](./lifecycle.md#capacity-queue), and for about a day the sandboxes whose create timed out in the queue. A new or changed sandbox can take a few seconds to show in the list, so get it by its ID to read it at once.

### Iterate over all sandboxes

Iterate over all sandboxes to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
for await (const sandbox of daytona.v2.iter()) { // [!code highlight] [!code word:iter:1]
  console.log(sandbox.id, sandbox.name, sandbox.state)
}
```

> **Notes:**
>
> - **Effects:** A new or changed sandbox can take a few seconds to show in the list, so get it by its ID to read it at once.

## Search sandboxes

Search sandboxes to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Enter the search text
3. Click **Filter**
4. Select the filter

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Free text over name and image, or an exact sandbox id
const page = await daytona.v2.search({ q: 'my-sandbox' }) // [!code highlight] [!code word:search:1]
for (const sandbox of page.items) {
  console.log(sandbox.id, sandbox.name, sandbox.state)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of a previous page with the same filters and sort |
| `labels` | Filters by labels that each sandbox must contain.<br />**Format:** an object of string keys and values |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `order` | Sets the sort order.<br />**Default:** `'desc'`<br />**Value:** `asc` or `desc` |
| `persistent` | Filters by persistence.<br />**Value:** `true` for persistent sandboxes, `false` for ephemeral ones |
| `q` | Matches any whole word of the name or image, any part of the name, ignoring letter case, or one sandbox ID exactly. |
| `sort` | Sets the sort field.<br />**Default:** `'created_at'`<br />**Value:** `created_at`, `updated_at`, `last_activity_at`, `name`, `cores`, `memory_mib`, or `disk_mib` |
| `states` | Filters by state.<br />**Format:** one state or a list of states<br />**Value:** `queued`, `creating`, `starting`, `started`, `pausing`, `paused`, `stopping`, `stopped`, `destroying`, `destroyed`, or `error` |

> **Notes:**
>
> - **Effects:** The results include the sandboxes that are being destroyed, so filter by state to leave them out. They also include the sandboxes that wait in the [capacity queue](./lifecycle.md#capacity-queue), and for about a day the sandboxes whose create timed out in the queue. A new or changed sandbox can take a few seconds to show in the results, so get it by its ID to read it at once.

### Iterate over search results

Iterate over search results to read every page of the results in one pass. Iteration over a paginated search reads one page after another until no page remains.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Follow every page of the search
for await (const sandbox of daytona.v2.searchIter({ q: 'my-sandbox' })) { // [!code highlight] [!code word:searchIter:1]
  console.log(sandbox.id, sandbox.name, sandbox.state)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `q` | Matches any whole word of the name or image, any part of the name, ignoring letter case, or one sandbox ID exactly. |

> **Notes:**
>
> - **Effects:** A new or changed sandbox can take a few seconds to show in the results, so get it by its ID to read it at once.

## Get a sandbox

Get a sandbox by its ID to read its current state and settings. A get reads one resource by its identifier and changes nothing on the server.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Fetch the sandbox from the control plane
const sandbox = await daytona.v2.get('{sandboxId}') // [!code highlight] [!code word:get:1]
console.log(sandbox.state, sandbox.cpu, sandbox.memory, sandbox.disk)

// Store the sandbox data as JSON; it carries no URL or credential
const saved = sandbox.toJSON() // { sandboxId: '...', name: '...', state: '...', ... }

// Later, get the sandbox again by its ID
const again = await daytona.v2.get(saved.sandboxId)
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the sandbox to get.<br />**Required**<br />**Format:** a sandbox ID |
| `toolboxUrl` | Sets the URL that the sandbox sends its toolbox requests and its credential to, in place of the [sandbox toolbox URL](../platform/sandboxes.md#toolbox). Pass only a URL you control.<br />**Default:** the sandbox toolbox URL<br />**Format:** an HTTP or HTTPS URL without a query or fragment that already holds the sandbox ID, or that holds `{sandboxId}` or `{sandbox_id}` in its path, which the SDK replaces with the sandbox ID |

### Refresh a sandbox

Refresh a sandbox to update a local object with the current data of the sandbox. A refresh replaces the fields that a client holds with the values the server holds now.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Re-read the sandbox from the control plane
await sandbox.refreshData() // [!code highlight] [!code word:refreshData:1]
console.log(sandbox.state, sandbox.labels)
```

## Find sandboxes by name

Find sandboxes by name to look them up without their IDs. A name, unlike an ID, need not be unique, so a lookup by name can return several resources.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the search match mode
3. Select **Name starts with**
4. Enter the sandbox name

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Reuse a named sandbox, or create it when none exists
const found = await daytona.v2.findByName('my-sandbox') // [!code highlight] [!code word:findByName:1]
const sandbox = found[0] ?? (await daytona.v2.create({ name: 'my-sandbox' }))
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Matches the sandbox name exactly.<br />**Required** |
| `region` | Limits the lookup to the sandboxes in this region or a region inside it.<br />**Default:** every region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bhm-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `us-east-ric-1`, `us-east-wha-1`, `us-west-fre-2`, `us-west-scl-2`, `eu`, `eu-central`, `eu-central-fra-1`, `eu-central-prg-1`, `eu-west-dub-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization, or `local` for every region |

> **Notes:**
>
> - **Compatibility:** The lookup matches the name label, which a create with a name sets through an SDK or the CLI, and through the API only when the labels of the create hold it.
> - **Effects:** The result leaves out the sandboxes that are being destroyed. A new sandbox can take a few seconds to show in the result.

## Create an access token

Create an access token to give a person or program limited access to one sandbox. An access token is a short-lived credential that grants a fixed set of operations on one resource.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Grant file system and SSH access for 15 minutes
const token = await sandbox.createAccessToken({ operations: ['toolbox:fs', 'ssh'], ttlSeconds: 900 }) // [!code highlight] [!code word:createAccessToken:1]
console.log(token.accessToken, token.expiresAt)
```

| **Parameter** | **Description** |
| --- | --- |
| `operations` | Sets the operations that the token grants.<br />**Default:** every operation that the caller can grant<br />**Value:** any of `toolbox`, `toolbox:exec`, `toolbox:fs`, `toolbox:git`, `desktop`, `ssh`, `sandbox:stop`, `sandbox:pause`, and `sandbox:delete`, or `[]` for preview ports only |
| `ports` | Sets the private preview ports that the token can reach.<br />**Default:** all ports<br />**Maximum:** 128 ports<br />**Format:** ports from `1` to `65535`, except the sandbox daemon ports 2280, 2281, and 22220<br />**Value:** `[]` for no ports |
| `ttlSeconds` | Sets the token lifetime in seconds.<br />**Default:** `3600`<br />**Minimum:** `1`<br />**Maximum:** `86400` |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Compatibility:** A token that grants `toolbox:git` without `toolbox:exec` cannot write the git configuration.
> - **Limits:** The token reaches only this sandbox and cannot be refreshed, so create a new token before it expires.

## Sign an access URL

Sign an access URL to open a terminal or desktop connection to one sandbox from a browser. A signed URL carries a signature and an expiry time in its address, so a client that cannot send an authorization header can use it.

**API:**

```bash
curl 'https://api.daytona.com/sandboxes/{sandboxId}/access/sign' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --data '{ "operation": "desktop" }'

# WebSocket URL for the desktop operation
# wss://{proxyHost}/vnc/{sandboxId}?signature={signature}&expires={expires}

# WebSocket URL for the process_attach operation
# {toolboxWebSocketUrl}/{sandboxId}/processes/{processId}/attach?signature={signature}&expires={expires}
```

| **Field** | **Description** |
| --- | --- |
| `operation` | Sets the connection that the signature opens.<br />**Required**<br />**Value:** `desktop` for the [desktop](./vnc-access.md#connect-your-own-vnc-client), or `process_attach` for a [PTY session](./pty.md#connect-to-pty-session) or another process |

**Response:**

```json
{
  "operation": "desktop",
  "signature": "v1_IreUy_iuKycKcsT45J7qoEz02gQqg8Ua2F1qivDfHns",
  "expires": 1788220830,
  "expires_at": "2026-09-01T00:00:30Z"
}
```

| **Response field** | **Description** |
| --- | --- |
| `operation` | The connection that the signature opens.<br />**Value:** `desktop` or `process_attach` |
| `signature` | The value of the signature query parameter. |
| `expires` | The value of the expires query parameter.<br />**Format:** a Unix time in seconds |
| `expires_at` | The same expiry time as a timestamp.<br />**Format:** an RFC 3339 timestamp |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Limits:** The signature expires 30 seconds after signing, or sooner when the API key expires first. Until then, it can open more than one connection.
> - **Effects:** A connection that opens before the signature expires stays open after it.

## Label sandboxes

Label sandboxes to group them and find them again. Labels are key-value pairs that describe a resource, such as the team or run it belongs to.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Replace the full label set
const labels = await sandbox.setLabels({ team: 'research' }) // [!code highlight] [!code word:setLabels:1]
console.log(labels)
```

| **Parameter** | **Description** |
| --- | --- |
| `labels` | Replaces the labels of the sandbox, except the name label when the new set omits it.<br />**Required**<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each<br />**Value:** `{}` for no labels other than the name label |

> **Notes:**
>
> - **Prerequisites:** The API key must have the `write:sandboxes` permission.
> - **Effects:** The new labels can take a few seconds to show in search results.

## Logs

Logs are the text output that a program or operating system writes as it runs. They show what happened inside a sandbox after the fact.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Logs** tab
4. Open the **Serial console** tab

**CLI:**

```bash
# Serial console log of the sandbox
daytona sandbox logs {sandboxId}

# Keep printing new output until interrupted
daytona sandbox logs {sandboxId} --follow
```

| **Flag** | **Description** |
| --- | --- |
| `<id>` | Sets the sandbox whose logs to read.<br />**Required**<br />**Format:** a sandbox ID, or a name that only one sandbox has |
| `--entrypoint` | Reads the entrypoint log instead of the serial console log. |
| `--follow` | Polls for new log output until interrupted. |

> **Notes:**
>
> - **Effects:** The log stays readable after the sandbox stops or fails.

**API:**

```bash
# Serial console log of the sandbox
curl 'https://api.daytona.com/sandboxes/{sandboxId}/console-logs' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

> **Notes:**
>
> - **Effects:** The log stays readable after the sandbox stops or fails.

## Metrics

Metrics are measurements of the resources in use at one moment, such as CPU and memory. They show whether a sandbox has spare capacity or is close to its limits.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Metrics** tab

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const metrics = await sandbox.metrics() // [!code highlight] [!code word:sandbox.metrics:1]
console.log(metrics.cpuUtilization, metrics.memoryUsageBytes, metrics.diskUsageBytes)
```

> **Notes:**
>
> - **Prerequisites:** The sandbox must be running.

### Metrics over time

Metrics over time are the measurements of a sandbox in a series of equal intervals. They show how its CPU, memory, and disk use changed over a period.

**API:**

```bash
curl 'https://analytics.api.daytona.com/orgs/ORG_ID/sandboxes/SANDBOX_ID/telemetry/metrics?from=2026-09-01T00:00:00Z&to=2026-09-01T06:00:00Z&metric_names=system.memory.usage&resolution=1m' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `from` | Sets the inclusive start of the range.<br />**Required**<br />**Format:** an RFC 3339 timestamp |
| `to` | Sets the exclusive end of the range.<br />**Required**<br />**Maximum:** 7 days after from<br />**Format:** an RFC 3339 timestamp |
| `metric_names` | Selects the metrics to return.<br />**Default:** every metric<br />**Maximum:** 20 names<br />**Format:** a comma-separated list of metric names |
| `resolution` | Sets the length of each interval.<br />**Default:** `1m` for a range of up to 6 hours, `5m` for up to 48 hours, and `15m` beyond<br />**Value:** `1m`, `5m`, `15m`, or `1h`, with `1m` taking a range of at most 24 hours |

**Response:**

```json
{
  "resolution": "1m",
  "series": [
    {
      "metric_name": "system.memory.usage",
      "unit": "By",
      "points": [
        {
          "t": "2026-09-01T00:00:00Z",
          "value": 536870912
        }
      ]
    }
  ]
}
```

| **Response field** | **Description** |
| --- | --- |
| `resolution` | The length of each interval.<br />**Value:** `1m`, `5m`, `15m`, or `1h` |
| `series[].metric_name` | The name of the metric. |
| `series[].unit` | The unit of the metric. |
| `series[].points[].t` | The start of the interval.<br />**Format:** an RFC 3339 timestamp |
| `series[].points[].value` | The value of the metric in the interval. |

> **Notes:**
>
> - **Prerequisites:** The credential must be an organization API key with the `read:telemetry` permission.
> - **Limits:** The response holds at most 100 series.
