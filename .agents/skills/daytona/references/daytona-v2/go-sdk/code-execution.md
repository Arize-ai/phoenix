# Code Execution (Go SDK)

Code execution for agents, through Python, TypeScript, and JavaScript kernels.

Code execution is the running of untrusted or AI-generated code in an isolated sandbox, which returns its output and errors to the application that sent it. The code runs outside the application, so a failure or a malicious instruction cannot read or change the memory or the files of the application.

Daytona runs code in a sandbox through a language kernel, a process inside the sandbox that keeps state between runs. Code that the kernel runs sees the files and the network of the sandbox, not those of the application that sent it.

Use code execution to run code that an agent writes and to feed its output and errors back into the next attempt. To run shell commands, see [process execution](./process-execution.md), and to follow a run as it happens, see [log streaming](./log-streaming.md).

## Contents

- [Use cases](#use-cases)
- [Run code](#run-code)
- [Run code in an isolated kernel](#run-code-in-an-isolated-kernel)
- [Interpreter contexts](#interpreter-contexts)
- [Permissions](#permissions)

## Use cases

Code execution is used when an application runs code that it did not write or does not trust, as in the following cases:

- **AI-generated code.** An agent writes code, runs it in a sandbox, reads the output, and decides what to do next. The code runs isolated from the application.

- **Data analysis.** The kernel keeps data, imports, and functions in memory between runs, so each step builds on the previous one, as in a notebook.

- **Charts and tables.** Runs that plot or display data return charts and tables as artifacts with the result.

- **Code interpreters for users.** Each user or conversation gets its own interpreter context, so state from one does not reach another. A context has its own kernel, working directory, and environment.

- **One-off runs.** An isolated kernel runs code with no state from earlier runs. The session is deleted after the run, so nothing the code defines reaches other runs.

## Run code

Run code to execute a piece of source code and get its result. A run sends code to an interpreter, which executes it and returns what the code printed or raised. For supported outbound HTTPS credentials, [attach project secrets](./secrets.md#use-a-secret-in-a-sandbox) instead of passing plaintext into the kernel environment.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// [!code highlight:6] [!code word:RunCode:1]
	response, err := sandbox.RunCode(ctx, `
def greet(name):
    return f"Hello, {name}!"

print(greet("Daytona"))
`, nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(response.Logs.Stdout)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `code` | Sets the code to run.<br />**Required** |
| `Context` | Runs the code in an [interpreter context](#interpreter-contexts).<br />**Only with:** no ContextID, Env, or Isolated |
| `ContextID` | Runs the code in an [interpreter context](#interpreter-contexts) by its ID.<br />**Format:** a context ID<br />**Only with:** Language, and no Context, Env, or Isolated |
| `Cwd` | Sets the working directory of the shared kernel when this run starts it.<br />**Default:** the sandbox's default working directory<br />**Only with:** the same directory once the shared kernel runs, and the directory of Context or ContextID when one is set |
| `Env` | Sets environment variables of the shared kernel when this run starts it.<br />**Format:** variable names mapped to string values<br />**Only with:** no Context or ContextID, and the same variables once the shared kernel runs |
| `Isolated` | Runs the code in a [temporary kernel](#run-code-in-an-isolated-kernel).<br />**Default:** `false`<br />**Only with:** no Context or ContextID |
| `Language` | Sets the language of the code.<br />**Default:** `"python"`, or the language of Context<br />**Value:** `python`, `typescript`, or `javascript`, the same as the language of Context when both are set |
| `OnError` | Receives each exception that the kernel raises, as it arrives.<br />**Format:** a `func(daytona.InterpreterError) error`, where an error ends the delivery |
| `OnLog` | Receives every log frame as it arrives, including setup frames.<br />**Format:** a `func(daytona.LogFrame) error`, where an error ends the delivery |
| `OnOutput` | Receives each rich output, such as a chart, as it arrives.<br />**Format:** a `func(daytona.InterpreterOutput) error`, where an error ends the delivery |
| `Stderr` | Receives stderr as it arrives. The result keeps it in Logs too.<br />**Format:** an io.Writer |
| `Stdout` | Receives stdout as it arrives. The result keeps it in Logs too.<br />**Format:** an io.Writer |
| `Timeout` | Sets how long the call waits for the run, including the time queued behind other runs in the same kernel.<br />**Default:** no limit<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` or `daytona.NoTimeout` for no limit on the setup request either |

> **Notes:**
>
> - **Prerequisites:** A macOS sandbox with [network limits](./network-limits.md) must reach `pypi.org` and `files.pythonhosted.org` for the first Python run, unless the image's Python has ipykernel and the venv module. It must reach `dl.deno.land` for the first TypeScript or JavaScript run, unless `deno` is on the image's PATH. A Linux sandbox with network limits must reach `pypi.org` and `files.pythonhosted.org` only for a Python other than a standard build of CPython 3.9 to 3.14 on glibc, or 3.11 to 3.13 on musl.
> - **Compatibility:** Python code runs only on an image that includes Python. TypeScript and JavaScript on a musl-based image, such as Alpine, need a `deno` built for musl in the image, because the Deno that Daytona provides needs glibc.
> - **Effects:** When Timeout ends during the run, the call interrupts the kernel and returns the output so far, so the call can take about 15 seconds longer than Timeout.

### Artifacts

Artifacts are the rich outputs of a run, such as charts and tables. Each artifact holds the same output in one or more MIME types, so a client can pick the format it renders.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"maps"
	"slices"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}
	install, err := sandbox.Process().Run(ctx, "pip install matplotlib numpy", nil)
	if err != nil {
		log.Fatal(err)
	}
	if install.ExitCode == nil || *install.ExitCode != 0 {
		log.Fatal(install.Stderr)
	}

	// [!code highlight:9] [!code word:RunCode:1]
	response, err := sandbox.RunCode(ctx, `
import matplotlib.pyplot as plt
import numpy as np

x = np.linspace(0, 10, 30)
plt.plot(x, np.sin(x))
plt.title("Sine wave")
plt.show()
`, nil)
	if err != nil {
		log.Fatal(err)
	}

	if response.Error != nil {
		fmt.Println(response.Error.Name, response.Error.Value)
	}
	for _, result := range response.Results { // [!code highlight] [!code word:response.Results:1]
		fmt.Println(slices.Sorted(maps.Keys(result.Data))) // MIME types, for example [image/png text/plain]
	}
}
```

> **Notes:**
>
> - **Effects:** Each result holds IsMainResult, which is true only for the value of the last expression, so an application can tell that value apart from displayed outputs.

## Run code in an isolated kernel

Run code in an isolated kernel to execute it with no state from earlier runs. An isolated kernel is a temporary interpreter that starts with no state and ends with its run.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	if _, err := sandbox.RunCode(ctx, "value = 42", nil); err != nil {
		log.Fatal(err)
	}

	// The isolated kernel does not see variables from the shared kernel
	response, err := sandbox.RunCode(ctx, "print(value)", &daytona.RunCodeOptions{Isolated: true}) // [!code highlight] [!code word:Isolated:1]
	if err != nil {
		log.Fatal(err)
	}
	if response.Error != nil {
		fmt.Println(response.Error.Name) // NameError
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cwd` | Sets the working directory of the temporary kernel.<br />**Default:** the sandbox's default working directory |
| `Env` | Sets environment variables of the temporary kernel.<br />**Format:** variable names mapped to string values |
| `Isolated` | Runs the code in a temporary kernel.<br />**Default:** `false`<br />**Only with:** no Context or ContextID |

> **Notes:**
>
> - **Effects:** Timeout also counts the time to start the temporary kernel, and the call deletes the kernel after the run.

## Interpreter contexts

An interpreter context is an interpreter with its own state, separate from other interpreters in the same sandbox. Code in one context sees only what earlier runs in that context defined, as in a separate notebook.

### Create a context

Create a context to give code its own interpreter state, apart from the shared kernel and from other contexts. A new context starts its own kernel, which holds the variables and imports that runs in the context define.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	if err := run(context.Background()); err != nil {
		log.Fatal(err)
	}
}

func run(ctx context.Context) error {
	client, err := daytona.New()
	if err != nil {
		return err
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		return err
	}

	kernel, err := sandbox.Interpreter().CreateContext(ctx, "python", &daytona.CreateInterpreterContextOptions{ // [!code highlight] [!code word:Interpreter().CreateContext:1]
		Env: map[string]string{"STAGE": "dev"}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		return err
	}
	defer kernel.Close(ctx)

	if _, err := kernel.Run(ctx, "value = 'stored in ctx'", nil); err != nil {
		return err
	}
	result, err := sandbox.RunCode(ctx, "print(value)", &daytona.RunCodeOptions{Context: kernel})
	if err != nil {
		return err
	}
	fmt.Println(result.Logs.Stdout)
	return nil
}
```

| **Parameter** | **Description** |
| --- | --- |
| `language` | Sets the language of the context.<br />**Required**<br />**Value:** `python`, `typescript`, or `javascript` |
| `ContextID` | Sets the ID of the context.<br />**Default:** a generated ID<br />**Format:** 1 to 128 ASCII letters, digits, periods, underscores, and hyphens, other than a single or double period |
| `Cwd` | Sets the working directory of the kernel.<br />**Default:** the sandbox's default working directory |
| `Env` | Sets environment variables of the kernel.<br />**Format:** variable names mapped to string values |

> **Notes:**
>
> - **Prerequisites:** A macOS sandbox with [network limits](./network-limits.md) must reach `pypi.org` and `files.pythonhosted.org` for the first Python run, unless the image's Python has ipykernel and the venv module. It must reach `dl.deno.land` for the first TypeScript or JavaScript run, unless `deno` is on the image's PATH. A Linux sandbox with network limits must reach `pypi.org` and `files.pythonhosted.org` only for a Python other than a standard build of CPython 3.9 to 3.14 on glibc, or 3.11 to 3.13 on musl.
> - **Compatibility:** Python code runs only on an image that includes Python. TypeScript and JavaScript on a musl-based image, such as Alpine, need a `deno` built for musl in the image, because the Deno that Daytona provides needs glibc. Runs in the context cannot set env, so set every variable that the context needs when you create it.
> - **Effects:** The kernel of the context uses memory even while idle, so delete the context when you no longer need it.

### List contexts

List contexts to see which interpreter states a sandbox holds. A listing is a snapshot of the interpreters of a sandbox at one moment.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	_, err = sandbox.Interpreter().CreateContext(ctx, "python", &daytona.CreateInterpreterContextOptions{ContextID: "my-context"})
	if err != nil {
		log.Fatal(err)
	}

	kernels, err := sandbox.Interpreter().ListContexts(ctx) // [!code highlight] [!code word:Interpreter().ListContexts:1]
	if err != nil {
		log.Fatal(err)
	}
	for _, kernel := range kernels {
		fmt.Printf("Context: %s, Language: %s\n", kernel.ID(), kernel.Language())
	}
}
```

> **Notes:**
>
> - **Effects:** The listing also holds the shared kernel of each language that ran code without a context, with the ID `code-python`, `code-typescript`, or `code-javascript`.

### Reconnect to a context

Reconnect to a context to run code in it from another worker or process. A context is addressed by its identifier, so its state does not depend on the client that created it.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Worker A: create a context with a known ID
	kernel, err := sandbox.Interpreter().CreateContext(ctx, "python", &daytona.CreateInterpreterContextOptions{ContextID: "my-context"}) // [!code highlight] [!code word:ContextID:1]
	if err != nil {
		log.Fatal(err)
	}
	if _, err := kernel.Run(ctx, "x = 42", nil); err != nil {
		log.Fatal(err)
	}

	// Worker B: reconnect to the context by ID
	connected, err := sandbox.Interpreter().ConnectContext("my-context", "python") // [!code highlight] [!code word:Interpreter().ConnectContext:1]
	if err != nil {
		log.Fatal(err)
	}
	response, err := connected.Run(ctx, "print(x)", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(response.Logs.Stdout) // 42

	// Or persist the context in worker A and reconnect from the saved identity, which carries the language
	saved := kernel.Identity() // {SandboxID: "...", ContextID: "my-context", Language: "python"} // [!code highlight] [!code word:Identity:1]
	restored, err := sandbox.Interpreter().ConnectContextJSON(saved) // [!code highlight] [!code word:Interpreter().ConnectContextJSON:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(restored.ID())
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Selects the context to reconnect to.<br />**Required**<br />**Format:** a context ID |
| `language` | Sets the language of the context.<br />**Required**<br />**Value:** `python`, `typescript`, or `javascript` |
| `identity` | Selects a saved context to reconnect to with ConnectContextJSON.<br />**Required**<br />**Format:** the Identity() of a context in the same sandbox |

> **Notes:**
>
> - **Effects:** The call sends no request, so it does not check that the context still exists.
> - **Recovery:** When the kernel of the context exits, every later run in the context fails, so delete the context and create it again.

### Delete a context

Delete a context to end its interpreter state and stop its kernel. A delete frees the memory that the kernel held, and the variables and imports that the context defined are lost.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	if err := run(context.Background()); err != nil {
		log.Fatal(err)
	}
}

func run(ctx context.Context) error {
	client, err := daytona.New()
	if err != nil {
		return err
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		return err
	}

	kernel, err := sandbox.Interpreter().CreateContext(ctx, "python", nil)
	if err != nil {
		return err
	}
	defer sandbox.Interpreter().DeleteContext(ctx, kernel.ID()) // [!code highlight] [!code word:Interpreter().DeleteContext:1]

	_, err = kernel.Run(ctx, "data = list(range(10_000_000))", nil)
	return err
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Selects the context to delete.<br />**Required**<br />**Format:** a context ID |

> **Notes:**
>
> - **Effects:** The request also stops a run in progress in the context and removes the logs of its runs.

## Permissions

Code execution runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                               |
| --------------------- | ---------------------------------------- |
| **`write:sandboxes`** | Run code and manage interpreter contexts |
