# Linux CPU Architectures (TypeScript SDK)

The CPU architectures that Linux sandboxes run on.

CPU architectures are the instruction sets that processors run. A program compiled for one architecture runs on another only through emulation or translation, and CPU types of one architecture can still differ in optional instructions. A sandbox has the architecture of the processor of its host.

| **CPU architecture** | **ID**  |
| -------------------- | ------- |
| **amd64 (x86-64)**   | `amd64` |
| **arm64 (AArch64)**  | `arm64` |

## amd64

amd64 is the architecture of 64-bit x86 processors from AMD and Intel.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:amd64:1]
const sandbox = await daytona.v2.create({ cpuArch: 'amd64' }) // [!code highlight] [!code word:cpuArch:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `cpuArch` | Sets the CPU architecture.<br />**Default:** the region's default architecture, or `'amd64'` if the region sets none<br />**Value:** `amd64`<br />**Only with:** cpuType unset or of the same CPU architecture |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture.

## arm64

arm64 is the architecture of 64-bit Arm processors, such as the Graviton family.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
// [!code word:arm64:1]
const sandbox = await daytona.v2.create({ cpuArch: 'arm64' }) // [!code highlight] [!code word:cpuArch:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `cpuArch` | Sets the CPU architecture.<br />**Default:** the region's default architecture, or `'amd64'` if the region sets none<br />**Value:** `arm64`<br />**Only with:** cpuType unset or of the same CPU architecture |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture.
