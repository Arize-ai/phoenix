# macOS Environment Variables (TypeScript SDK)

Set the environment variables of macOS sandboxes.

Environment variables are named values that a process inherits from the process that starts it, and programs read them for settings such as paths and log levels. They change how a program runs without a change to its code or its image.

Daytona gives each macOS sandbox environment variables of its own, which every process that starts inside it inherits. They belong to that one sandbox, and other sandboxes of the project keep their own.

Use macOS environment variables to pass settings such as paths and endpoints to the builds and apps that run in a sandbox. For an API key or a password, attach a [secret](../secrets.md) instead.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Open the **Environment** section
5. Click **Add variable**
6. Enter the variable name
7. Enter the variable value
8. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.createMacos('base-macos', { env: { LOG_LEVEL: 'debug' } }) // [!code highlight] [!code word:env:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `env` | Sets environment variables inside the sandbox.<br />**Format:** names of 1 to 256 letters, digits, and underscores that do not start with a digit, RLP_, or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START, and values of at most 64 KiB |

> **Notes:**
>
> - **Compatibility:** A secret attached under the same name replaces the variable.
> - **Effects:** Sandbox reads do not return the variables. To change them for new processes later, [update the environment](../process-execution.md#update-the-environment).
