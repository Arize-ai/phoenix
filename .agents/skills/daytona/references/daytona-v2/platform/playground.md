# Playground

Write and run TypeScript against the Daytona SDK in your browser.

A playground is a browser-based editor for code that creates and controls sandboxes, with no local setup. It lets a person try sandbox code in one place and see what it does before the code moves into an application.

Daytona runs the playground in the dashboard, as a TypeScript editor whose programs run in the browser and act on real sandboxes. A sandbox that a program creates is like any other sandbox, and it stays after the run ends or stops, until it is deleted.

Use the playground to try sandbox code and check a sequence of sandbox operations before it goes into an application. To run the same code on your own computer, install the [TypeScript SDK](../typescript-sdk/README.md).

## Use cases

The playground is used to run TypeScript SDK code without a local setup.

- **SDK trials.** SDK calls run in a web worker inside the browser. The playground provides the API key and endpoints, so there is nothing to install or configure. The Run button compiles the program in the editor and executes it in that web worker.

- **Learning the SDK.** The editor checks types and completes names from the SDK's type definitions. A new user sees the available methods and their parameters while writing the code. Programs are plain TypeScript that import the Daytona SDK, and top-level await is supported.

- **Commands and files.** A program runs a shell command in a sandbox, writes and reads files, and prints the results to the console. The Run a command and File operations examples show both tasks. File reads and writes go through the toolbox file system API.

- **Operation sequences.** A sequence of sandbox operations runs against the Daytona API and is checked before it goes into an application. A stopped run does not clean up the sandboxes it already created. Any sandbox created mid-run can still exist after the stop, and a delete removes it.

- **Starting points.** A curated example runs as it is, then changes, then moves into your own application. The examples cover the sandbox lifecycle, commands, files, images, and snapshots. A Snapshots example creates a sandbox snapshot and launches a second sandbox from it.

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
  const sandbox = await daytona.v2.create()
  console.log('Sandbox ready:', sandbox.id, '(', sandbox.state, ')')

  console.log('Cleaning up…')
  await daytona.v2.delete(sandbox)
  console.log('Done.')
}

await main()
```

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
