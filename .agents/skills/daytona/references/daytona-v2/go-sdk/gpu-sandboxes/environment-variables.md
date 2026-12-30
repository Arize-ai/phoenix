# GPU Environment Variables (Go SDK)

Set the environment variables of GPU sandboxes.

Environment variables are named values that a process inherits from the process that starts it, and programs read them for settings such as paths and log levels. They change how a program runs without a change to its code or its image.

Daytona gives each GPU sandbox environment variables of its own, which every command that runs inside it inherits. Code inside the sandbox reads them as the environment of its processes.

Use GPU environment variables to pass settings to a GPU job, such as the device that a framework runs on or the detail of its logs. For a credential that the code must never read, use [secrets](../secrets.md) instead.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **GPU**
4. Select the image in **Source**
5. Open the **Environment** section
6. Click **Add variable**
7. Enter the variable name
8. Enter the variable value
9. Click **Create Sandbox**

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

	_, err = client.CreateGPU(ctx, "{imageId}", &daytona.CreateGPUOptions{ // [!code highlight]
		Env: map[string]string{"LOG_LEVEL": "debug"}, // [!code highlight] [!code word:Env:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `Env` | Sets environment variables inside the sandbox.<br />**Format:** names of 1 to 256 letters, digits, and underscores that do not start with a digit, RLP_, or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START, and values of at most 64 KiB<br />**Only with:** a GPU type other than gb10 |

> **Notes:**
>
> - **Compatibility:** A sandbox of the gb10 type cannot take secrets.
> - **Effects:** Commands in the sandbox inherit the variables, and sandbox reads do not return them.
