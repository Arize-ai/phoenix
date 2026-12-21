# Go SDK

Install, configure, and use the Go SDK to manage sandboxes from Go.

The Go SDK is a Go module for managing sandboxes from code. It lets a Go program or agent control the lifecycle of a sandbox without writing HTTP requests.

Daytona provides the Go SDK as one client for the v2 platform, in the package daytona. The client holds one credential and builds the handles of every sandbox and project resource itself. It is safe for concurrent use, and it keeps its network connections open until the program closes it.

Use the Go SDK to run sandboxes from Go 1.26 or later. Pass a context.Context as the first argument of every call that reaches the platform, because a canceled context stops the call and its wait. Pass nil as the last argument of a call to use the default options.

## Contents

- [Install the Go SDK](#install-the-go-sdk)
- [Configure the client](#configure-the-client)
- [Create a sandbox](#create-a-sandbox)
- [Reference](#reference)

## Install the Go SDK

Install the Go SDK to call sandboxes from a Go program. An installation adds a module and its dependencies to the go.mod file of a module.

**CLI:**

```bash
go get go.daytona.com/sdk/v2@latest
```

## Configure the client

Configure the client to choose its credential and how it connects to the platform. A configuration is the set of values that a program starts with instead of values written into its code.

**Go:**

```go
package main

import (
	"log"
	"time"

	"go.daytona.com/sdk/v2"
)

func main() {
	// Using environment variables (DAYTONA_API_KEY)
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	// Using explicit configuration
	configured, err := daytona.New( // [!code highlight]
		daytona.WithAPIKey("YOUR_API_KEY"), // [!code highlight] [!code word:WithAPIKey:1]
		daytona.WithRequestTimeout(30*time.Second), // [!code highlight] [!code word:WithRequestTimeout:1]
	) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	defer configured.Close()
}
```

| **Parameter**              | **Description**                                                                                                  |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `WithAPIKey`               | Sets the project API key.<br />**Default:** the value of DAYTONA_API_KEY                                         |
| `WithJWTToken`             | Sets the JWT of a signed-in user, which the client exchanges for a short-lived project token.<br />**Default:** the value of DAYTONA_JWT_TOKEN |
| `WithProjectID`            | Scopes the JWT to a project.<br />**Default:** the value of DAYTONA_PROJECT_ID                                   |
| `WithRequestTimeout`       | Sets the total time of one request.<br />**Default:** `60*time.Second`<br />**Value:** `daytona.NoTimeout` for no limit |
| `WithMaxResponseBytes`     | Sets the maximum size of a response body that the client reads into memory.<br />**Default:** 1 GiB<br />**Value:** `daytona.NoLimit` for no limit |
| `WithHTTPClient`           | Sets the HTTP client whose transport sends the requests. The caller keeps ownership of the transport.            |
| `WithLogger`               | Sets the logger for SDK diagnostics.<br />**Default:** `slog.Default()`                                          |
| `WithSandboxEvents`        | Configures the subscription that keeps the state of sandbox handles current.                                     |

## Create a sandbox

Create a sandbox to run code in an isolated virtual machine. Creation provisions a resource and returns a handle to it, and can wait for the resource to start.

**Go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"time"

	"go.daytona.com/sdk/v2"
)

func main() {
	if err := run(context.Background()); err != nil {
		log.Fatal(err)
	}
}

// run returns its errors instead of exiting, so the deferred cleanup runs.
func run(ctx context.Context) error {
	// Initialize the SDK (reads DAYTONA_API_KEY from the environment)
	client, err := daytona.New()
	if err != nil {
		return err
	}
	defer client.Close()

	// Create a new sandbox from the default image
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Wait: 60 * time.Second}) // [!code highlight] [!code word:client.Create:1]
	if sandbox != nil {
		defer sandbox.Delete(context.WithoutCancel(ctx), nil)
	}
	if err != nil {
		return err
	}

	// Execute a command
	result, err := sandbox.Exec(ctx, `echo "Hello, World!"`, nil)
	if err != nil {
		return err
	}
	fmt.Println(result.Output)
	return nil
}
```

| **Parameter** | **Description**                                                                   |
| ------------- | --------------------------------------------------------------------------------- |
| `Wait`        | Sets how long the create waits for the sandbox to start, in whole seconds.<br />**Default:** `60*time.Second` |

## Reference

A library reference is the documentation of every type, function, and method that a library exposes. It is generated from the source code of the library, so it matches the released module.

The reference of the Go SDK has one page for each part of the client, from the client to its error types.

Open a page to look up the parameters, defaults, and return values of a method.

- [Daytona](./reference/daytona.md)
- [Sandbox](./reference/sandbox.md)
- [FileSystem](./reference/file-system.md)
- [Git](./reference/git.md)
- [Process](./reference/process.md)
- [Interpreter](./reference/interpreter.md)
- [ComputerUse](./reference/computer-use.md)
- [Ports](./reference/ports.md)
- [Docker](./reference/docker.md)
- [Image](./reference/image.md)
- [Snapshot](./reference/snapshot.md)
- [Volume](./reference/volume.md)
- [Reservations](./reference/reservations.md)
- [MacModels](./reference/mac-models.md)
- [Secret](./reference/secret.md)
- [Desktop](./reference/desktop.md)
- [GpuCreate](./reference/gpu-create.md)
- [Registry](./reference/registry.md)
- [RegistryModel](./reference/registry-model.md)
- [Errors](./reference/errors.md)
