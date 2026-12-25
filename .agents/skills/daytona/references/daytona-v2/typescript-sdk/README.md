# TypeScript SDK

Install, configure, and use the TypeScript SDK to manage sandboxes from TypeScript.

The TypeScript SDK is a TypeScript and JavaScript library for managing sandboxes from code. It lets a program or agent in Node.js or a browser control the lifecycle of a sandbox without writing HTTP requests.

Daytona provides the TypeScript SDK as one asynchronous root client. The root client reaches the platform through a version namespace, one for the v2 platform and one for the v0 platform, and builds every namespace client itself. The client holds one credential for both namespaces. It keeps its network connections open until the program closes it.

Use the TypeScript SDK from a trusted application, not a public browser bundle that exposes your project API key. Send new operations through the v2 namespace. Use the v0 namespace only for legacy code. For supported outbound HTTPS credentials used inside a sandbox, [attach project secrets](./secrets.md#use-a-secret-in-a-sandbox).

## Contents

- [Install the TypeScript SDK](#install-the-typescript-sdk)
- [Configure the client](#configure-the-client)
- [Create a sandbox](#create-a-sandbox)
- [Reference](#reference)

## Install the TypeScript SDK

Install the TypeScript SDK to call sandboxes from a Node.js or browser program. An installation downloads a package and its dependencies into a project.

**CLI:**

```bash
# npm
npm install @daytona/sdk@2

# yarn
yarn add @daytona/sdk@2
```

## Configure the client

Configure the client to choose its credential and how it connects to the platform. A configuration is the set of values that a program starts with instead of values written into its code.

**TypeScript:**

```typescript
import { Daytona } from '@daytona/sdk'

// Using environment variables (DAYTONA_API_KEY)
const daytona = new Daytona()

// Using explicit configuration
const daytonaWithConfig = new Daytona({ // [!code highlight]
  apiKey: 'YOUR_API_KEY', // [!code highlight] [!code word:apiKey:1]
  requestTimeoutSeconds: 30, // [!code highlight] [!code word:requestTimeoutSeconds:1]
}) // [!code highlight]
const sandbox = await daytonaWithConfig.v2.create({ region: 'us' })
await daytonaWithConfig.v2.delete(sandbox)
```

| **Parameter**           | **Description**                                                                                                  |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `apiKey`                | Sets the project API key.<br />**Default:** the value of DAYTONA_API_KEY                                         |
| `jwtToken`              | Sets the JWT of a signed-in user, which the client exchanges for a short-lived project token.<br />**Default:** the value of DAYTONA_JWT_TOKEN |
| `projectId`             | Scopes the JWT to a project for daytona.v2.<br />**Default:** the value of DAYTONA_PROJECT_ID                    |
| `organizationId`        | Scopes the JWT to an organization for daytona.v0.<br />**Default:** the value of DAYTONA_ORGANIZATION_ID          |
| `requestTimeoutSeconds` | Sets the total time of one daytona.v2 request, in seconds.<br />**Default:** `60`<br />**Value:** `0` for no limit |
| `connectionPoolMaxsize` | Sets the keep-alive socket pool size for daytona.v2 requests in Node.js.                                         |
| `otelEnabled`           | Runs each SDK HTTP request in a client span.<br />**Default:** the value of DAYTONA_OTEL_ENABLED                  |
| `target`                | Sets the default region of daytona.v0, and is deprecated.                                                        |

## Create a sandbox

Create a sandbox to run code in an isolated virtual machine. Creation provisions a resource and returns a handle to it once the resource is ready.

**TypeScript:**

```typescript
import { Daytona } from '@daytona/sdk'

async function main() {
  // Initialize the SDK (reads DAYTONA_API_KEY from the environment)
  const daytona = new Daytona()

  // Create a new sandbox
  const sandbox = await daytona.v2.create({ waitSeconds: 60 }) // [!code highlight] [!code word:create:1]

  // Execute a command
  const result = await sandbox.exec('echo "Hello, World!"')
  console.log(result.output)

  await daytona.v2.delete(sandbox)
}

main().catch(console.error)
```

| **Parameter** | **Description**                                                                   |
| ------------- | --------------------------------------------------------------------------------- |
| `waitSeconds` | Sets how long the create waits for the sandbox to start, in seconds.<br />**Default:** `60` |

## Reference

A library reference is the documentation of every class, method, and type that a library exposes. It is generated from the source code of the library, so it matches the released package.

The reference of the TypeScript SDK has one page for each part of the client, from the root client to its error types.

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
- [Registries](./reference/registries.md)
- [SandboxMcp](./reference/sandbox-mcp.md)
- [Types](./reference/types.md)
- [Shared errors](./reference/shared-errors.md)
- [Errors](./reference/errors.md)
