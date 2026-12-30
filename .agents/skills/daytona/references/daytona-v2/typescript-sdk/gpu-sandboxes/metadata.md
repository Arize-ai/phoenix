# GPU Metadata (TypeScript SDK)

Names, labels, and idempotency keys of GPU sandboxes.

Metadata is the data that describes a resource apart from its contents, such as the names and labels that identify it. People and programs use it to find, group, and refer to resources without their generated IDs.

Daytona keeps the metadata of each GPU sandbox with the sandbox, as data that describes it and does not change how it runs. The metadata belongs to that one sandbox, inside its project.

Use GPU metadata to find a sandbox by the task or run that it belongs to, and to retry a create safely after a lost response. To find or relabel a sandbox later, use [operations](../operations.md).

## Names

Names are human-readable identifiers that people and programs use to refer to a resource instead of its generated ID. A name describes what a resource is for, such as the user or task it belongs to, and stays readable in lists and logs.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **GPU**
4. Enter the **Name**
5. Select the image in **Source**
6. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.createGpu('{imageId}', { name: 'my-sandbox' }) // [!code highlight] [!code word:name:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `name` | Sets the display name.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb- |

> **Notes:**
>
> - **Effects:** The create also sets the `name` label to the name. A second create with the same name and no idempotency key returns the first sandbox until it is deleted, or is refused if its settings differ.

## Labels

Labels are key-value pairs that describe a resource, such as the team or run it belongs to. Tools filter, group, and search resources by their labels without reading them.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.createGpu('{imageId}', { labels: { team: 'research', run: '42' } }) // [!code highlight] [!code word:labels:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each, with a value equal to name for the key `name` |

## Idempotency

Idempotency is the property of a request that takes effect only once, however many times a client sends it. A client marks the request with a unique key, and when a response is lost, a retry with the same key gets the result of the first attempt.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.createGpu('{imageId}', { idempotencyKey: 'run-42-create' }) // [!code highlight] [!code word:idempotencyKey:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `idempotencyKey` | Makes a retried create return the same sandbox.<br />**Default:** a key derived from name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |

> **Notes:**
>
> - **Compatibility:** A retry with the same key must send the same settings.
> - **Limits:** The key expires when its sandbox is deleted.
