# Linux CPU Architectures (Go SDK)

The CPU architectures that Linux sandboxes run on.

CPU architectures are the instruction sets that processors run. A program compiled for one architecture runs on another only through emulation or translation, and CPU types of one architecture can still differ in optional instructions. A sandbox has the architecture of the processor of its host.

| **CPU architecture** | **ID**  |
| -------------------- | ------- |
| **amd64 (x86-64)**   | `amd64` |
| **arm64 (AArch64)**  | `arm64` |

## amd64

amd64 is the architecture of 64-bit x86 processors from AMD and Intel.

**main.go:**

```go
package main

import (
	"context"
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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUArch: daytona.CPUArchAMD64}) // [!code highlight] [!code word:CPUArchAMD64:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUArch` | Sets the CPU architecture.<br />**Default:** the region's default architecture, or `"amd64"` if the region sets none<br />**Value:** `daytona.CPUArchAMD64`<br />**Only with:** CPUType unset or of the same CPU architecture |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture.

## arm64

arm64 is the architecture of 64-bit Arm processors, such as the Graviton family.

**main.go:**

```go
package main

import (
	"context"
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

	_, err = client.Create(ctx, "", &daytona.CreateOptions{CPUArch: daytona.CPUArchARM64}) // [!code highlight] [!code word:CPUArchARM64:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `CPUArch` | Sets the CPU architecture.<br />**Default:** the region's default architecture, or `"amd64"` if the region sets none<br />**Value:** `daytona.CPUArchARM64`<br />**Only with:** CPUType unset or of the same CPU architecture |

> **Notes:**
>
> - **Compatibility:** An image captured from a sandbox, or registered for one CPU architecture, boots only on that architecture.
