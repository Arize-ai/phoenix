# Linux Environment Variables (Go SDK)

Set the environment variables of Linux sandboxes.

Environment variables are named values that a process inherits from the process that starts it, and programs read them for settings such as paths and log levels. They change how a program runs without a change to its code or its image.

Daytona gives each Linux sandbox environment variables of its own, which every command in the sandbox starts with. The variables belong to that one sandbox, and no other sandbox of its project sees them.

Use Linux environment variables to pass settings, such as a log level or a service address, to the code in a sandbox. For a credential that the code must never read, use [secrets](../secrets.md) instead.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Environment** section
4. Click **Add variable**
5. Enter the variable name
6. Enter the variable value
7. Click **Create Sandbox**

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
		Env: map[string]string{"LOG_LEVEL": "debug"}, // [!code highlight] [!code word:Env:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Env` | Sets environment variables inside the sandbox.<br />**Format:** names of 1 to 256 letters, digits, and underscores that do not start with a digit, RLP_, or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START, and values of at most 64 KiB |

> **Notes:**
>
> - **Compatibility:** The create sets the variables of the sandbox. To change them for new processes later, [update the environment](../process-execution.md#update-the-environment).
> - **Effects:** Commands in the sandbox inherit the variables, and sandbox reads do not return them.
