# Quick Start (Go SDK)

Start managing your sandboxes with Daytona.

Daytona is the secure and elastic cloud infrastructure built for autonomous agents.

Daytona provides **computers for agents** — [sandboxes](../platform/sandboxes.md) — virtual machines with hardware isolation, a dedicated kernel, filesystem, network, and allocated CPU cores, RAM, and disk.

Sandboxes are the core component of the Daytona platform and provide compute for agents. A sandbox is a virtual machine that an agent uses to run code, edit files, and use its tools. Built on OCI/Docker compatibility and massive parallelization, sandboxes deliver consistent, predictable runtimes for AI, autonomous agents, and reinforcement learning.

- [Linux](./linux-sandboxes.md)
- [Windows](../platform/windows-sandboxes.md)
- [macOS](./macos-sandboxes.md)
- [GPU](./gpu-sandboxes.md)

## Get started

**Agent Prompt:**

```text
Set up Daytona in this project. Before writing any Daytona code, verify the setup:

1. Install the Daytona agent skill and use it for all Daytona code:

    `npx skills add https://github.com/daytona/skills --skill daytona -y`

    If the skill cannot be installed or does not load in this session, read https://www.daytona.com/SKILL.md instead.

2. Check that the Daytona SDK is installed for the language used in this project. If not, install it.

    Python: `pip install "daytona>=2,<3"`
    TypeScript: `npm install @daytona/sdk@2`
    Go: `go get go.daytona.com/sdk/v2@latest`

3. Check that DAYTONA_API_KEY is set in the shell environment. Do not open environment files. If not set, tell the user they need an API key and point them to https://app.daytona.com/dashboard/keys to create one.

4. Write a script that initializes the Daytona client, creates a sandbox with the v2 API (`daytona.v2.create()` in Python and TypeScript, `client.Create(ctx, "", nil)` in Go), runs a "Hello World" program inside it, captures the output, and deletes the sandbox. Follow the skill and https://www.daytona.com/docs/quickstart.md.

5. Run the script to verify the sandbox works.
```

1. **Create an account** → [app.daytona.com](https://app.daytona.com)
2. **Get an API key** → [app.daytona.com/dashboard/keys](https://app.daytona.com/dashboard/keys)
3. **Save the API key on your trusted host** → **DAYTONA_API_KEY** environment variable or in a **.env** file. Never upload that file into a sandbox. For supported outbound HTTPS credentials used by sandbox code, [attach project secrets](./secrets.md#use-a-secret-in-a-sandbox) instead. Keep local-signing credentials on a trusted backend.

4. **Install the Go SDK**

    ```bash
    go mod init quickstart
    go get go.daytona.com/sdk/v2@latest
    ```

5. **Create a sandbox and run code**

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

    	response, err := sandbox.RunCode(ctx, `print("Hello World")`, nil)
    	if err != nil {
    		log.Fatal(err)
    	}
    	fmt.Println(response.Logs.Stdout)
    }
    ```

## Reference

Daytona provides addresses, credentials, SDKs, APIs, and machine-readable docs for developers and agents that build on the platform.

| **Resource**       | **Reference**                                                                                                                                                                                                                          |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Dashboard**      | [app.daytona.com](https://app.daytona.com)                                                                                                                                                                                             |
| **API**            | [api.daytona.com](https://api.daytona.com), [Platform](../api/README.md#daytona-api) ([OpenAPI](https://www.daytona.com/docs/openapi.json)) |
| **Toolbox**        | [Toolbox](../platform/sandboxes.md#toolbox), [Toolbox API](../api/README.md#toolbox-api) ([OpenAPI](https://www.daytona.com/docs/toolbox-openapi.json))                                                                                                                                                                   |
| **Authentication** | [API keys](./authentication.md#get-an-api-key), [Environment variables](./authentication.md#environment-variables)                                                                                                                                           |
| **Sandboxes**      | [Linux](./linux-sandboxes.md), [Windows](../platform/windows-sandboxes.md), [macOS](./macos-sandboxes.md), [GPU](./gpu-sandboxes.md)                                                                                                         |
| **SDKs**           | [TypeScript](../typescript-sdk/README.md), [Python](../python-sdk/README.md), [Go](./README.md)                                                                                                                                                     |
| **CLI**            | [Mac/Linux/Windows](../cli/README.md)                                                                                                                                                                                                         |
| **Skills**         | [Agent Skills](../platform/agent-skills.md)                                                                                                                                                                                                     |
| **Migration**      | [Migrate from Daytona v0](../platform/migrate-from-v0.md)                                                                                                                                                                                       |
| **LLMs**           | [llms.txt](https://www.daytona.com/llms.txt), [llms-full.txt](https://www.daytona.com/llms-full.txt)                                                                                                                                   |
| **Markdown**       | Suffix any docs page with .md, for example [sandboxes.md](../platform/sandboxes.md)                                                                                                                                                        |
| **Glossary**       | [Definitions](https://www.daytona.com/definitions)                                                                                                                                                                                                      |
