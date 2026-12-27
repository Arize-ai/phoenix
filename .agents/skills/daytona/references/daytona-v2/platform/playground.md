# Playground

A browser editor for sandbox code, with no local setup.

A playground is a browser-based editor for code that creates and controls sandboxes, with no local setup. It lets a person try sandbox code in one place and see what it does before the code moves into an application.

Daytona runs the playground in the dashboard, as an editor whose programs act on real sandboxes rather than on a simulation. A sandbox that a program creates there is like any other sandbox of its project.

Use the playground to try sandbox code and check a sequence of sandbox operations before it goes into an application. To run the same code on your own computer, install the [TypeScript SDK](../typescript-sdk/README.md).

## Use cases

The playground is used to run TypeScript SDK code without a local setup.

- **SDK trials.** SDK calls run in a web worker inside the browser. The playground provides the API key and endpoints, so there is nothing to install or configure.

- **Learning the SDK.** The editor checks types and completes names from the SDK's type definitions. A new user sees the available methods and their parameters while writing the code.

- **Commands and files.** A program runs a shell command in a sandbox, writes and reads files, and prints the results to the console. The Run a command and File operations examples show both tasks.

- **Operation sequences.** A sequence of sandbox operations runs against the Daytona API and is checked before it goes into an application.

- **Starting points.** A curated example runs as it is, then changes, then moves into your own application. The examples cover the sandbox lifecycle, commands, files, images, and snapshots.

## Open the playground

Open the playground to write and run TypeScript programs in the browser. A browser-based code environment runs code without a local toolchain, so it is ready as soon as the page loads.

1. Go to [Daytona Dashboard ↗](https://app.daytona.com/dashboard)
2. Open the profile menu
3. Click **Playground**

## Write a program

Write a program to define the sandbox operations that the playground runs. A program is source code that imports a library and calls it, as it would in an application.

1. Go to [Daytona Playground ↗](https://app.daytona.com/dashboard/playground)
2. Enter the program in the editor

**TypeScript:**

```typescript
import { Daytona } from '@daytona/sdk'

// The playground provides the API key and endpoints
const daytona = new Daytona()

async function main() {
  console.log('Creating a sandbox…')
  const sandbox = await daytona.v2.create() // [!code highlight] [!code word:create:1]
  console.log('Sandbox ready:', sandbox.id, '(', sandbox.state, ')')

  console.log('Cleaning up…')
  await daytona.v2.delete(sandbox) // [!code highlight] [!code word:delete:1]
  console.log('Done.')
}

await main()
```

> **Notes:**
>
> - **Prerequisites:** A project must be selected in the dashboard.
> - **Compatibility:** A program can import only `@daytona/sdk` and `@daytona/sdk/v2`.
> - **Effects:** The program acts on the sandboxes of the selected project. A sandbox that the program creates stays after the run ends or stops, until it is deleted.

## Run a program

Run a program to execute the code in the editor and read its output. A run compiles the source code and executes it, and a console shows what the program prints.

1. Go to [Daytona Playground ↗](https://app.daytona.com/dashboard/playground)
2. Click **Run**
3. Read the output in the console

## Examples

Examples are complete programs that show one task from start to end. They let a reader start from code that runs and change it for their own task, instead of starting from an empty file.

| **Example**                 | **Description**                                                                          |
| --------------------------- | ---------------------------------------------------------------------------------------- |
| **Hello sandbox**           | Create a sandbox, print its ID and state, then delete it.                                |
| **Lifecycle**               | Create, list, and delete sandboxes, and inspect state transitions.                       |
| **Run a command**           | Execute a shell command inside a sandbox and read its output.                            |
| **File operations**         | Write, list, and read files in a sandbox through the toolbox file system API.            |
| **Images**                  | Register a registry image under your own name and launch a sandbox from it.              |
| **Snapshots**               | Create a sandbox snapshot and launch a second sandbox from it.                           |
| **Build from a Dockerfile** | Build an image from an inline Dockerfile, then launch a sandbox from it.                 |

1. Go to [Daytona Playground ↗](https://app.daytona.com/dashboard/playground)
2. Click the example
3. Click **Run**
