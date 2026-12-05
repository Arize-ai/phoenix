# Operations (TypeScript SDK)

List, search, read, and label the sandboxes of a project.

Operations are the reads and updates made on resources that already exist. A list reads a scope page by page, and a get reads one resource by its identifier.

Operations on sandboxes work the same on every sandbox type, whether the sandbox is running or stopped. Each operation reaches only the sandboxes of one project, the project that owns the API key of the request.

Use an operation to find a sandbox, read its state, or change its labels after it is created. To create a sandbox, see [Sandboxes](../platform/sandboxes.md#create-sandboxes), and to change its state, see [Lifecycle](./lifecycle.md).

## Contents

- [List sandboxes](#list-sandboxes)
- [Search sandboxes](#search-sandboxes)
- [Get a sandbox](#get-a-sandbox)
- [Find sandboxes by name](#find-sandboxes-by-name)
- [Create an access token](#create-an-access-token)
- [Label sandboxes](#label-sandboxes)
- [Logs](#logs)
- [Metrics](#metrics)

## List sandboxes

List sandboxes to see the sandboxes of a project with their IDs, names, and states. A paginated list returns a large collection in pages, and each page continues where the last one ended.

A list of sandboxes covers one project and returns its sandboxes one page at a time.

Use a list to find a sandbox whose ID you do not know, and [search](#search-sandboxes) to filter by name, state, class, labels, or resources. To read your own writes, such as a sandbox created a moment ago, use [get](#get-a-sandbox).

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const page = await daytona.v2.list()
for (const sandbox of page.items) {
  console.log(sandbox.id, sandbox.name, sandbox.state)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of a previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Iterate over all sandboxes

Iterate over all sandboxes to read every sandbox of the project without handling page cursors. Iteration over a paginated list reads one page after another until no page remains.

Iteration over the sandboxes of a project yields the sandboxes of every page in turn, and it ends after the last page, when the server returns no cursor.

Use iteration when a script needs every sandbox of the project rather than one page. To find only some of them, [search](#search-sandboxes) with filters instead.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
for await (const sandbox of daytona.v2.iter()) {
  console.log(sandbox.id, sandbox.name, sandbox.state)
}
```

## Search sandboxes

Search sandboxes to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

A search of sandboxes covers the project in every region and reads an eventually consistent central index, not the sandboxes themselves. Deleted sandboxes are left out of the results.

Use a search to find sandboxes by text, or by their state, class, labels, or persistence. Filters combine with AND. A create, update, or delete becomes searchable about 2 to 3 seconds after it is committed, so a sandbox created a moment ago may be missing. To read your own writes, use [get](#get-a-sandbox).

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Free text over name and image, or an exact sandbox id
const page = await daytona.v2.search({ q: 'my-sandbox' })
for (const sandbox of page.items) {
  console.log(sandbox.id, sandbox.name, sandbox.state)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of a previous page with the same filters and sort |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `order` | Sets the sort order.<br />**Default:** `desc`<br />**Value:** `asc` or `desc`<br />**Example:** `'asc'` |
| `persistent` | Filters by persistence.<br />**Value:** `true` for persistent sandboxes, `false` for ephemeral ones |
| `q` | Matches free text against the name and image, or one sandbox ID exactly.<br />**Example:** `'my-sandbox'` |
| `sort` | Sets the sort field.<br />**Default:** `created_at`<br />**Value:** `created_at`, `updated_at`, `last_activity_at`, `name`, `cores`, `memory_mib`, or `disk_mib`<br />**Example:** `'name'` |
| `states` | Filters by state.<br />**Format:** one state or a list of states<br />**Value:** `queued`, `creating`, `starting`, `started`, `pausing`, `paused`, `stopping`, `stopped`, `destroying`, `destroyed`, or `error`<br />**Example:** `'started'` |

### Iterate over search results

Iterate over search results to read every sandbox that a search matches without handling page cursors. Iteration over a paginated search reads one page after another until no page remains.

Iteration over a search of sandboxes takes the same filters, sort, and order as the search, and it ends after the last page, when the server returns no cursor. The results stay eventually consistent, as in a search.

Use iteration when a script needs every match rather than one page. To read every sandbox of the project without filters, [iterate over all sandboxes](#iterate-over-all-sandboxes) instead.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Follow every page of the search
for await (const sandbox of daytona.v2.searchIter({ q: 'my-sandbox' })) {
  console.log(sandbox.id, sandbox.name, sandbox.state)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `q` | Matches free text against the name and image, or one sandbox ID exactly.<br />**Example:** `'my-sandbox'` |

## Get a sandbox

Get a sandbox by its ID to read its current state, resources, labels, and lifecycle settings. A get reads one resource by its identifier and changes nothing on the server.

A get of a sandbox reads it from the control plane directly, not from the search index, so the result reflects a change as soon as the change is made.

Use a get to read a sandbox right after a change, which [search](#search-sandboxes) can miss for a few seconds. Store the sandbox ID, or the sandbox data as JSON, to get the sandbox again later.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Fetch the sandbox from the control plane
const sandbox = await daytona.v2.get('{sandboxId}')
console.log(sandbox.state, sandbox.cpu, sandbox.memory, sandbox.disk)

// Store the sandbox data as JSON; it carries no URL or credential
const saved = sandbox.toJSON() // { sandboxId: '...', name: '...', state: '...', ... }

// Later, get the sandbox again by its ID
const again = await daytona.v2.get(saved.sandboxId)
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the sandbox to get.<br />**Required**<br />**Format:** a sandbox ID |
| `toolboxUrl` | Sets the URL that the sandbox sends its toolbox requests and its credential to, in place of the [sandbox toolbox URL](../platform/sandboxes.md#toolbox). Pass only a URL you control.<br />**Default:** the sandbox toolbox URL<br />**Format:** an HTTP or HTTPS URL without a query or fragment that already holds the sandbox ID, or that holds `{sandboxId}` or `{sandbox_id}` in its path, which the SDK replaces with the sandbox ID<br />**Example:** `'https://proxy.example.com/toolbox/{sandboxId}'` |

### Refresh a sandbox

Refresh a sandbox to update a local object with the current data of the sandbox. A refresh replaces the fields that a client holds with the values the server holds now.

A refresh of a sandbox reads it from the control plane and updates the object in place. Until then, the object keeps the fields from the request that returned it, so its state, resources, and labels can be out of date after a change made by another client.

Refresh a sandbox before you act on its state or labels when another client may have changed them. Lifecycle operations such as start and stop refresh the object when they finish.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Re-read the sandbox from the control plane
await sandbox.refreshData()
console.log(sandbox.state, sandbox.labels)
```

## Find sandboxes by name

Find sandboxes by name to look them up without their IDs. A name lookup returns every resource whose name matches exactly, because a name, unlike an ID, need not be unique.

The name of a sandbox is the name label it was created with. A sandbox whose labels no longer include the name label drops out of name lookups and of searches that filter on that label. The dashboard matches the start of a name, so it also lists sandboxes with longer names.

Find a sandbox by name to reuse it instead of creating a new one. The result is a list, newest first, and is empty when no sandbox matches. The lookup reads the [search](#search-sandboxes) index, so a sandbox created a moment ago can be missing.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the search match mode
3. Select **Name starts with**
4. Enter the sandbox name

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Reuse a named sandbox, or create it when none exists
const found = await daytona.v2.findByName('my-sandbox')
const sandbox = found[0] ?? (await daytona.v2.create({ name: 'my-sandbox' }))
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Matches the sandbox name exactly.<br />**Required**<br />**Example:** `'my-sandbox'` |
| `region` | Limits the lookup to the sandboxes in this region or a region inside it.<br />**Default:** every region<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization, or `'local'` for every region<br />**Example:** `'us-east-ash-1'` |

## Create an access token

Create an access token to give a person or program limited access to one sandbox. An access token is a short-lived credential that grants a fixed set of operations on one resource.

An access token of a sandbox works only for that sandbox, and only for the operations and private preview ports it grants. It lasts until it expires and cannot be refreshed or revoked. A client that holds it cannot use it to create other credentials.

Create an access token for a collaborator, CI job, or browser instead of a project API key. The token lasts one hour by default and at most 24 hours. Create a new one when it expires.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Grant file system and SSH access for 15 minutes
const token = await sandbox.createAccessToken({ operations: ['toolbox:fs', 'ssh'], ttlSeconds: 900 })
console.log(token.accessToken, token.expiresAt)
```

| **Parameter** | **Description** |
| --- | --- |
| `operations` | Sets the operations that the token grants.<br />**Default:** every operation that the API key can grant<br />**Value:** any of `toolbox`, `toolbox:exec`, `toolbox:fs`, `toolbox:git`, `desktop`, `ssh`, `sandbox:stop`, `sandbox:pause`, and `sandbox:delete`, or `[]` for preview ports only<br />**Example:** `['toolbox:fs', 'ssh']` |
| `ports` | Sets the private preview ports that the token can reach.<br />**Default:** all ports<br />**Maximum:** 128 ports<br />**Format:** ports from `1` to `65535`, except the sandbox daemon ports 2280, 2281, and 22220<br />**Value:** `[]` for no ports<br />**Example:** `[3000]` |
| `ttlSeconds` | Sets the token lifetime in seconds.<br />**Default:** `3600`<br />**Minimum:** `1`<br />**Maximum:** `86400` |

## Label sandboxes

Label sandboxes to group them and find them again. Labels are key-value pairs that describe a resource, such as the team, environment, or run it belongs to.

The labels of a sandbox are stored with it as one set. A label update replaces the whole set, and it removes any label that is left out of the new label set.

Label sandboxes to filter them by key and value when you [search](#search-sandboxes). A sandbox holds at most 100 labels, and each key and each value holds at most 512 bytes.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Replace the full label set
const labels = await sandbox.setLabels({ team: 'research' })
console.log(labels)
```

| **Parameter** | **Description** |
| --- | --- |
| `labels` | Replaces the labels of the sandbox, except the name label when the new set omits it.<br />**Required**<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each<br />**Value:** `{}` for no labels other than the name label<br />**Example:** `{ team: 'research' }` |

## Logs

Logs are the text output that a program or operating system writes as it runs. They show what happened inside a sandbox after the fact.

The logs of a sandbox are the output of its serial console, which records the boot of the operating system and the messages it prints. A follow reads new output as it is written, until it is interrupted.

Read the logs of a sandbox to find out why it failed to boot or stopped responding. Read them in the dashboard, or follow them from a terminal while the sandbox starts.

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
| `--entrypoint` | Reads the entrypoint log instead of the serial console log. |
| `--follow` | Polls for new log output until interrupted. |

**API:**

```bash
# Serial console log of the sandbox
curl 'https://api.daytona.com/sandboxes/{sandboxId}/console-logs' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## Metrics

Metrics are measurements of how much CPU, memory, and disk is in use at one moment. They show whether a sandbox has spare capacity or is close to its limits.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Metrics** tab

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const metrics = await sandbox.metrics()
console.log(metrics.cpuUtilization, metrics.memoryUsageBytes, metrics.diskUsageBytes)
```
