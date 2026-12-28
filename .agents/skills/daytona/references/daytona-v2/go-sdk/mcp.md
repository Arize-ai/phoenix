# MCP Server (Go SDK)

Give AI agents tools for sandboxes through the Model Context Protocol.

An MCP server is a program that gives an AI agent tools for sandboxes through the Model Context Protocol, an open standard for connecting agents to outside systems. An agent connected to it creates and uses sandboxes through tool calls in its conversation, with no code written for the platform.

Daytona runs a managed MCP server that acts on the sandboxes of one project, or on a single sandbox. The sandboxes that an agent creates through it are sandboxes of that project like any other.

Use the MCP server to give a coding agent or a chat assistant its own sandboxes for running and testing code. The agent then runs its code in a sandbox instead of on your computer.

## Contents

- [Use cases](#use-cases)
- [Connect an MCP client](#connect-an-mcp-client)
- [Tools](#tools)
- [Use another project](#use-another-project)
- [Limit the server to one sandbox](#limit-the-server-to-one-sandbox)
- [Allow API writes](#allow-api-writes)
- [Leave out the API tools](#leave-out-the-api-tools)
- [Create a sandbox MCP endpoint](#create-a-sandbox-mcp-endpoint)

## Use cases

The MCP server fits agents that run code and need a place for it other than your computer.

- **Coding agents.** A coding agent installs packages and runs tests in a sandbox instead of on your computer.

- **Chat assistants.** An assistant in a chat app runs the code that it writes and reads the result from the sandbox. Files move through upload and download links, so large or binary files never pass through the conversation.

- **Web app previews.** An agent starts a web server in a sandbox and returns a link to it.

- **Work in one sandbox.** An agent scoped to one sandbox works in an environment that you prepared. It has no tools that create or delete sandboxes, or that call the API.

## Connect an MCP client

Connect an MCP client to give its agent the tools of the server. A remote MCP server is reached at a URL, and the client sends each tool call to it as an HTTP request.

**Claude Code:**

```bash
# Then run /mcp in Claude Code to sign in
claude mcp add --transport http daytona https://mcp.daytona.com/mcp
```

> **Notes:**
>
> - **Prerequisites:** The client must sign in, where you pick an organization and allow access, or send an API key as a bearer token.
> - **Effects:** The connection acts only on the sandboxes of one project. Removing the server from the client leaves the sandboxes it created running until they are deleted.

**Codex:**

```bash
# Then run codex mcp login daytona to sign in
codex mcp add daytona --url https://mcp.daytona.com/mcp
```

> **Notes:**
>
> - **Prerequisites:** The client must sign in, where you pick an organization and allow access, or send an API key as a bearer token.
> - **Effects:** The connection acts only on the sandboxes of one project. Removing the server from the client leaves the sandboxes it created running until they are deleted.

**Other clients:**

```json
{
  "mcpServers": {
    "daytona": {
      "url": "https://mcp.daytona.com/mcp"
    }
  }
}
```

> **Notes:**
>
> - **Prerequisites:** The client must sign in, where you pick an organization and allow access, or send an API key as a bearer token.
> - **Effects:** The connection acts only on the sandboxes of one project. Removing the server from the client leaves the sandboxes it created running until they are deleted.

## Tools

Tools are actions that an MCP server publishes for an agent, each with a name, a description, and a schema of its inputs. An agent picks a tool from the descriptions and calls it with arguments that match the schema.

The tools of the MCP server are actions on sandboxes and on what runs inside them, together with links to apps and files. Each tool carries hints that mark it as read-only or destructive, and a client reads them to decide which calls need approval.

Review the tools before you connect an agent, and set the client to ask before it runs the tools that change a sandbox. The agent then changes a sandbox only after you approve the call.

| **Tool**                | **ID**                 | **Description**                                                                                                  |
| ----------------------- | ---------------------- | ---------------------------------------------------------------------------------------------------------------- |
| **Create a sandbox**    | `sandbox_create`       | Creates a sandbox that is deleted after 30 idle minutes, and at most 4 hours after it starts.               |
| **List sandboxes**      | `sandbox_list`         | Finds the sandboxes of the project.                                                                              |
| **Delete a sandbox**    | `sandbox_delete`       | Deletes a sandbox and its contents.                                                                              |
| **Run a command**       | `sandbox_exec`         | Runs a shell command and returns its output, or the ID of the process when the command is still running.         |
| **List processes**      | `sandbox_process_list` | Lists the processes that commands started, including finished ones.                                              |
| **Read process output** | `sandbox_process_logs` | Reads the output of a command, and can wait for the command to exit.                                             |
| **Stop a process**      | `sandbox_process_kill` | Stops a process with TERM, then with KILL after 10 seconds.                                                      |
| **Read a file**         | `sandbox_read_file`    | Reads a text file, or shows an image of up to 5 MiB.                                                             |
| **Write a file**        | `sandbox_write_file`   | Creates or overwrites a UTF-8 text file.                                                                         |
| **Edit a file**         | `sandbox_edit_file`    | Replaces exact text in a UTF-8 file of up to 1 MiB.                                                              |
| **List files**          | `sandbox_list_files`   | Lists up to 500 entries of a directory, including hidden ones.                                                   |
| **Get a preview link**  | `sandbox_preview_url`  | Returns a link to a port of the sandbox that anyone holding it can open until it expires.                        |
| **Get an upload link**  | `sandbox_upload_url`   | Returns a command that uploads one file to the sandbox.                                                          |
| **Get a download link** | `sandbox_download_url` | Returns a command or a browser link that downloads one file from the sandbox.                                    |
| **Search the API**      | `daytona_api_search`   | Finds the operations of the Daytona API that the other tools do not cover, such as images and volumes.           |
| **Read the API**        | `daytona_api_read`     | Sends a read request to an operation that the search found.                                                      |
| **Write to the API**    | `daytona_api_write`    | Sends a request that changes a resource, only on a connection that allows API writes.                            |

## Use another project

Use another project to give an agent the sandboxes of a project other than the default one. A project is a group of sandboxes and the resources and credentials they use, inside an organization.

**API:**

```json
{
  "mcpServers": {
    "daytona": {
      "url": "https://mcp.daytona.com/mcp?project={projectId}"
    }
  }
}
```

| **Field** | **Description** |
| --- | --- |
| `project` | Selects the project that the tools act on.<br />**Default:** the default project of the organization picked at sign-in<br />**Format:** a project ID<br />**Value:** the project of the key, for a connection with an API key |

> **Notes:**
>
> - **Prerequisites:** The project must belong to the organization picked at sign-in.

## Limit the server to one sandbox

Limit the server to one sandbox to keep an agent inside an environment that you prepared. Scoping a connection to one resource narrows the tools of an agent to the work on that resource.

**API:**

```json
{
  "mcpServers": {
    "daytona": {
      "url": "https://mcp.daytona.com/mcp?sandbox={sandboxId}"
    }
  }
}
```

| **Field** | **Description** |
| --- | --- |
| `sandbox` | Limits the tools to one sandbox.<br />**Format:** a sandbox ID |

> **Notes:**
>
> - **Prerequisites:** The sandbox must be in the project of the connection. For a sandbox in [another project](#use-another-project), add project to the URL of a sign-in connection, or connect with an API key of that project.
> - **Compatibility:** sandbox cannot be combined with api or api_writes.
> - **Effects:** The setting limits the tools that the agent gets, not the credential of the client, so the client can still reconnect without it.

## Allow API writes

Allow API writes to let an agent change the resources that the sandbox tools do not cover, such as images and volumes. An API write is a request that creates, changes, or deletes a resource.

**API:**

```json
{
  "mcpServers": {
    "daytona": {
      "url": "https://mcp.daytona.com/mcp?api_writes=1"
    }
  }
}
```

| **Field** | **Description** |
| --- | --- |
| `api_writes` | Adds the tool that sends API requests that change resources.<br />**Default:** `0`<br />**Value:** `0`, `1` |

> **Notes:**
>
> - **Prerequisites:** To start a stopped or paused macOS sandbox with the write tool, the organization must hold a pending or active [Mac reservation](./macos-sandboxes/reservations.md) in the region of the sandbox. A reservation with [automatic renewal](./macos-sandboxes/reservations.md#automatic-renewal) keeps renewing while a macOS sandbox on its Mac is running or paused.
> - **Compatibility:** api_writes cannot be combined with sandbox, or with api set to `0`. The API tools cannot call operations that create credentials, read secret values, or make purchases.
> - **Effects:** The write tool is always marked destructive, so an approval given to the read tool does not cover it. The setting does not change the sandbox tools, which create, change, and delete sandboxes without it.

## Leave out the API tools

Leave out the API tools to give an agent only the tools that act on sandboxes. The API tools are the tools that search the Daytona API and send requests to it.

**API:**

```json
{
  "mcpServers": {
    "daytona": {
      "url": "https://mcp.daytona.com/mcp?api=0"
    }
  }
}
```

| **Field** | **Description** |
| --- | --- |
| `api` | Keeps or removes the tools that search and read the API.<br />**Default:** `1`<br />**Value:** `0`, `1` |

> **Notes:**
>
> - **Compatibility:** api cannot be combined with sandbox, and api set to `0` cannot be combined with api_writes set to `1`.
> - **Effects:** The setting does not change the sandbox tools.

## Create a sandbox MCP endpoint

Create a sandbox MCP endpoint to connect an agent that you run from code to one sandbox. An MCP endpoint is the URL of an MCP server together with the credential that a client sends to it. The credential reaches only that sandbox, so the agent cannot act on any other.

**main.go:**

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

	endpoint, err := sandbox.MCPEndpoint(ctx, &daytona.MCPEndpointOptions{ // [!code highlight] [!code word:sandbox.MCPEndpoint:1]
		TTL: 30 * time.Minute, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// Pass endpoint.URL, endpoint.Headers, and endpoint.RecommendedTimeout to the MCP client of your agent
	fmt.Println(endpoint.URL, endpoint.ExpiresAt)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `TTL` | Sets the lifetime of the credential.<br />**Default:** `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `time.Hour`<br />**Format:** a time.Duration in whole seconds |

> **Notes:**
>
> - **Prerequisites:** The API key must be a project API key with the `write:sandboxes` permission. The sandbox must be running when the agent calls a tool, because the credential cannot start or resume it.
> - **Limits:** The credential cannot be refreshed, so create a new endpoint before it expires.
> - **Effects:** The agent gets only the [tools](#tools) that run commands, manage processes, and work with files. The headers hold the credential, so keep them out of logs.
