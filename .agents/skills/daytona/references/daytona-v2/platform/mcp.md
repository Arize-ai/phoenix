# MCP Server

Give AI agents tools for sandboxes through the Model Context Protocol.

An MCP server is a program that gives an AI agent tools for sandboxes through the Model Context Protocol, an open standard for connecting agents to outside systems. An agent connected to it creates and uses sandboxes through tool calls in its conversation, with no code written for the platform.

Daytona runs its MCP server as a local process next to the agent, where the server acts on the sandboxes of one project, or on a single sandbox. The agent reads tool results as data, and the sandboxes it creates are deleted once they stay idle or reach the end of their lifetime.

Use the MCP server to give a coding agent or a chat assistant its own sandboxes for running and testing code. Install the [Daytona CLI](../cli/README.md), sign in, and add the server to the MCP client of the agent. The server stops when the client closes, but the sandboxes it created keep running until they are deleted.

## Contents

- [Use cases](#use-cases)
- [Connect an MCP client](#connect-an-mcp-client)
- [Tools](#tools)
- [Limit the server to one sandbox](#limit-the-server-to-one-sandbox)
- [Allow API writes](#allow-api-writes)
- [Serve the MCP server over HTTP](#serve-the-mcp-server-over-http)

## Use cases

The MCP server fits agents that run code and need a place for it other than your computer.

- **Coding agents.** A coding agent installs packages and runs tests in a sandbox instead of on your computer. A command that is still running when the call returns keeps running, and the agent reads the rest of its output later.

- **Chat assistants.** An assistant in a chat app runs the code that it writes and reads the result from the sandbox. Files move through upload and download links, so large or binary files never pass through the conversation.

- **Web app previews.** An agent starts a web server in a sandbox and returns a link to it. Anyone holding the link can open the app until the link expires.

- **Work in one sandbox.** An agent scoped to one sandbox works in an environment that you prepared and cannot create or delete sandboxes. The server checks the sandbox when the client connects.

## Connect an MCP client

Connect an MCP client to give its agent the tools of the server. A local MCP server runs as a process that the client starts, and the two exchange messages over the standard input and output of that process.

**Claude Code:**

```bash
claude mcp add daytona -- daytona mcp
```

**Codex:**

```bash
codex mcp add daytona -- daytona mcp
```

**Other clients:**

```json
{
  "mcpServers": {
    "daytona": {
      "command": "daytona",
      "args": ["mcp"]
    }
  }
}
```

## Tools

Tools are actions that an MCP server publishes for an agent, each with a name, a description, and a schema of its inputs. An agent picks a tool from the descriptions and calls it with arguments that match the schema.

The tools of the MCP server are actions on sandboxes and on what runs inside them, together with links to apps and files. Each tool carries hints that mark it as read-only or destructive, and a client reads them to decide which calls need approval.

Review the tools before you connect an agent, and set the client to ask before it runs the tools that change a sandbox. Hints alone do not make a client ask for approval.

| **Tool**                | **ID**                 | **Description**                                                                                                  |
| ----------------------- | ---------------------- | ---------------------------------------------------------------------------------------------------------------- |
| **Create a sandbox**    | `sandbox_create`       | Creates a Linux sandbox that is deleted after 30 idle minutes, and at most 4 hours after it starts.               |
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
| **Write to the API**    | `daytona_api_write`    | Sends a request that changes a resource, only on a server that allows API writes.                                |

## Limit the server to one sandbox

Limit the server to one sandbox to keep an agent inside an environment that you prepared. A server scoped to one sandbox has no tools that manage sandboxes or call the API.

**CLI:**

```bash
# Register the server with Claude Code, scoped to one sandbox
claude mcp add daytona -- daytona mcp --sandbox {sandboxId}
```

| **Flag** | **Description** |
| --- | --- |
| `--sandbox` | Limits the tools to one sandbox.<br />**Format:** a sandbox ID |

## Allow API writes

Allow API writes to let an agent change the resources that the sandbox tools do not cover, such as images and volumes. An API write is a request that creates, changes, or deletes a resource.

**CLI:**

```bash
# Register the server with Claude Code, with the tool that changes resources through the API
claude mcp add daytona -- daytona mcp --api-writes
```

| **Flag** | **Description** |
| --- | --- |
| `--api-writes` | Adds the tool that sends API requests that change resources.<br />**Default:** `false` |

## Serve the MCP server over HTTP

Serve the MCP server over HTTP to share one server between several clients or to run it next to other services. Each request carries its own API key as a bearer token, and the server never uses a saved sign-in.

**CLI:**

```bash
# Clients connect to http://127.0.0.1:8080/mcp with an API key as the bearer token
daytona mcp serve
```

| **Flag** | **Description** |
| --- | --- |
| `--allowed-origin` | Adds a browser origin that the server accepts on a local listener.<br />**Format:** repeatable |
| `--listen` | Sets the address that the server listens on.<br />**Default:** `127.0.0.1:8080`<br />**Format:** a host and a port |
| `--public-url` | Sets the public URL of the server.<br />**Default:** the URL of the listen address<br />**Format:** a URL that ends in /mcp |
