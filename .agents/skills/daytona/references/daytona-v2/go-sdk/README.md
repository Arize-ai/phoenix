# Go SDK

Install, configure, and use the Go SDK to manage sandboxes from Go.

The Go SDK is a Go module for managing sandboxes from code. It lets a Go program or agent control the lifecycle of a sandbox without writing HTTP requests.

Daytona provides the Go SDK as one client for the v2 platform, in the package daytona. The client holds one credential and builds the handles of every sandbox and project resource itself. It is safe for concurrent use, and it keeps its network connections open until the program closes it.

Use the Go SDK to run sandboxes from Go 1.26 or later. Pass a context.Context as the first argument of every call that reaches the platform, because a canceled context stops the call and its wait. Pass nil as the last argument of a call to use the default options.

| **Concept**              | **Description**                                                                     |
| ------------------------ | ----------------------------------------------------------------------------------- |
| **Client**               | The object a program creates first, which holds the credential and the connections. |
| **Handle**               | An object that stands for one sandbox or resource and sends its calls.              |
| **Client configuration** | The credential and connection settings that a client is created with.               |

## Contents

- [Install the Go SDK](#install-the-go-sdk)
- [Configure the client](#configure-the-client)
- [Create a sandbox](#create-a-sandbox)
- [Reference](#reference)

## Install the Go SDK

Install the Go SDK to call sandboxes from a Go program. An installation adds a module and its dependencies to the go.mod file of a module.

An installation of the Go SDK adds the module go.daytona.com/sdk/v2, whose package is named daytona. The module supports the v2 platform only.

Add the module with go get in the directory of your module. The module requires Go 1.26 or later.

**CLI:**

```bash
go get go.daytona.com/sdk/v2@latest
```

> **Notes:**
>
> - The import path ends in v2, but the package name is daytona, so code calls daytona.New().

## Configure the client

Configure the client to choose its credential and how it connects to the platform. A configuration is the set of values that a program starts with instead of values written into its code.

A client configuration is read once, when the client is created, and the client makes no network request until its first call.

Configure the client with option functions, or pass no option to read the credential from the environment, as [authentication](./authentication.md) describes. Set exactly one credential: an API key, or a JWT with a project. The configuration has no API URL or region option, so pass the region to each create. The [Option reference](./reference/daytona.md#option) lists every option.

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
	configured, err := daytona.New(
		daytona.WithAPIKey("YOUR_API_KEY"),
		daytona.WithRequestTimeout(30*time.Second),
	)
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
| `WithRequestTimeout`       | Sets the total time of one request.<br />**Default:** `60*time.Second`<br />**Value:** `daytona.NoTimeout` for no limit<br />**Example:** `30*time.Second` |
| `WithMaxResponseBytes`     | Sets the maximum size of a response body that the client reads into memory.<br />**Default:** 1 GiB<br />**Value:** `daytona.NoLimit` for no limit |
| `WithHTTPClient`           | Sets the HTTP client whose transport sends the requests. The caller keeps ownership of the transport.            |
| `WithLogger`               | Sets the logger for SDK diagnostics.<br />**Default:** `slog.Default()`                                          |
| `WithSandboxEvents`        | Configures the subscription that keeps the state of sandbox handles current.                                     |

> **Notes:**
>
> - New() returns an error when it finds no credential, or more than one credential.
> - The DAYTONA_V2_API_URL environment variable selects the API endpoint, and the SDK ignores DAYTONA_API_URL.

## Create a sandbox

Create a sandbox to run code in an isolated virtual machine. Creation provisions a resource and returns a handle to it, and can wait for the resource to start.

A creation of a sandbox returns a sandbox handle that the program uses for every later call on that sandbox. When the wait ends before the sandbox starts, Create returns the handle in its last observed state with no error, so check State() before you use it. The calls of a handle go through the client that created it, so they stop working once that client closes.

Create the sandbox with the Create method of the client, and delete it with a context that is not canceled. Once the platform accepts the create, Create returns the handle even when it also returns an error, so delete a handle that is not nil.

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
	sandbox, err := client.Create(ctx, "", &daytona.CreateOptions{Wait: 60 * time.Second})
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

> **Notes:**
>
> - An empty image name starts the default image of the platform, which includes Python 3.
> - Exec returns an error only when the call fails. A command that exits with a non-zero code returns its ExitCode in the result.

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
- [Errors](./reference/errors.md)
