# Linux Virtualization (TypeScript SDK)

The virtual machine monitor that runs Linux sandboxes.

Virtualization is the running of virtual machines directly on server processors, which include instructions for it. A virtual machine monitor uses these instructions to give each guest its own virtual processors, memory, and devices.

Daytona runs each Linux sandbox as a virtual machine of its own, apart from every other sandbox on its host. Code inside the sandbox sees a whole machine of its own.

Use Linux virtualization to run untrusted code under its own kernel, in a virtual machine that keeps it apart from the kernel of the host. For Windows software, which Linux sandboxes cannot run, use [Windows sandboxes](../../platform/windows-sandboxes.md) instead.

| **Linux** | **Value** |
| --- | --- |
| **Host** | Linux with KVM |
| **Runtime** | Firecracker microVM |
| **Network** | Its own network namespace |

## Nested virtualization

Nested virtualization is the running of virtual machines inside a sandbox, such as an Android emulator. It passes the virtualization instructions of the processor on to the sandbox, so a hypervisor in the sandbox runs its own guests.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ kvm: true }) // [!code highlight] [!code word:kvm:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `kvm` | Enables nested virtualization, which boots the sandbox with /dev/kvm.<br />**Default:** `false` |

> **Notes:**
>
> - **Compatibility:** Nested virtualization works only on a sandbox that is not persistent and has no volumes, secrets, desktop, or network policy. A sandbox with nested virtualization does not support image capture or snapshots.
