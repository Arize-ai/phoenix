# Linux Metadata (Go SDK)

Names, labels, and idempotency keys of Linux sandboxes.

Metadata is the data that describes a resource apart from its contents, such as the names and labels that identify it. People and programs use it to find, group, and refer to resources without their generated IDs.

Daytona keeps the metadata of a Linux sandbox as part of the sandbox, next to its generated ID, where it identifies and describes the sandbox apart from its files. The metadata belongs to that one sandbox, within the project that owns it.

Use Linux metadata to tie a sandbox to the user or task that it serves, and to find it again among many sandboxes. To find or relabel a sandbox later, use [operations](../operations.md). Metadata keeps a large fleet readable, so each sandbox can be traced back to the work it does.

## Contents

- [Names](#names)
- [Labels](#labels)
- [Idempotency](#idempotency)

## Names

Names are human-readable identifiers that people and programs use to refer to a resource instead of its generated ID. A name describes what a resource is for, such as the user or task it belongs to, and stays readable in lists and logs.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Enter the **Name**
4. Click **Create Sandbox**

**main.go:**

```go
package main

import (
	"context"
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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{Name: "my-sandbox"}) // [!code highlight] [!code word:Name:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Name` | Sets the display name.<br />**Default:** a generated name, sandbox- followed by 8 hexadecimal characters<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb- |

> **Notes:**
>
> - **Compatibility:** A repeated create with the same name and different arguments is refused, unless the create sets its own idempotency key.
> - **Effects:** The request also sets the label `name` to the name, and a repeated create with the same name and no idempotency key of its own returns the same sandbox until that sandbox is deleted.

## Labels

Labels are key-value pairs that describe a resource, such as the team or run it belongs to. Tools filter, group, and search resources by their labels without reading them.

**main.go:**

```go
package main

import (
	"context"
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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{ // [!code highlight]
		Labels: map[string]string{"team": "research", "run": "42"}, // [!code highlight] [!code word:Labels:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Labels` | Attaches key-value metadata to the sandbox.<br />**Maximum:** 100 labels<br />**Format:** a non-empty key and a value of at most 512 bytes each |

## Idempotency

Idempotency is the property of a request that takes effect only once, however many times a client sends it. A client marks the request with a unique key, and when a response is lost, a retry with the same key gets the result of the first attempt.

**main.go:**

```go
package main

import (
	"context"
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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{IdempotencyKey: "run-42-create"}) // [!code highlight] [!code word:IdempotencyKey:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `IdempotencyKey` | Makes a retried create return the same sandbox.<br />**Default:** a key derived from Name if set, otherwise a new key for each call<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** printable ASCII, with no leading or trailing space |

> **Notes:**
>
> - **Compatibility:** A key cannot be reused with different arguments.
> - **Limits:** A key expires when its sandbox is deleted, so a later create with the same key makes a new sandbox.
