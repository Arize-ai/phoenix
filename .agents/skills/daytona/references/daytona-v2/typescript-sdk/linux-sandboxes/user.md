# Linux User (TypeScript SDK)

The operating system user that the processes of Linux sandboxes run as.

An operating system user is the account that processes run as, and it owns the files those processes create. Its permissions decide which files and devices those processes can read and change, and a superuser such as root can change them all.

Daytona runs the commands of each Linux sandbox as its default user, the account that every process in the sandbox starts as. Code inside the sandbox sees that account as its current user. The account belongs to that one sandbox.

Use the Linux user to run code without root rights, or as the account that an image expects. To run one command as another user, use [process execution](../process-execution.md). The code then runs with the rights and files that its image was built for.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ user: 'app' }) // [!code highlight] [!code word:user:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `user` | Sets the default OS user inside the sandbox.<br />**Default:** the image's USER, or `'root'` if the image sets none, sets root, sets a numeric user ID, or sets a name outside the format<br />**Format:** a lowercase letter or underscore, followed by up to 31 lowercase letters, digits, underscores, periods, or hyphens |

> **Notes:**
>
> - **Compatibility:** The user cannot change after the sandbox is created, but a single command can run as another user.
> - **Effects:** If the image has no such user, the sandbox creates it with its own home directory, and commands run as this user.
