# macOS Storage (Python SDK)

The disk of macOS sandboxes.

Storage is the disk space that a sandbox reads and writes, on a disk of its host or on network storage. A host disk belongs to one sandbox, while network storage can outlive it and be shared between sandboxes.

Daytona gives each macOS sandbox a disk of its own, which holds macOS and the files of the sandbox. Code inside the sandbox sees that disk as the startup disk of its Mac.

Use macOS storage to make room for Xcode and the output of large builds. For the disk space that each Mac has to share, see [Mac models](./mac-models.md). A disk with room to spare keeps the caches of earlier builds for the next one.

| **Mac model** | **ID** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- | --- |
| **Apple M4** | `m4-10c-16g` | 80 GiB, or the disk size of a captured image | 80 GiB | 80 GiB |
| **Apple M4** | `m4-10c-24g` | 151 GiB, or the disk size of a captured image | 80 GiB | 335 GiB |
| **Apple M4 Pro** | `m4pro-12c-24g` | 122 GiB, or the disk size of a captured image | 80 GiB | 276 GiB |
| **Apple M4 Pro** | `m4pro-12c-48g` | 102 GiB, or the disk size of a captured image | 80 GiB | 236 GiB |
| **Apple M5 Pro** | `m5pro-15c-24g` | 127 GiB, or the disk size of a captured image | 80 GiB | 287 GiB |
| **Apple M5 Pro** | `m5pro-15c-48g` | 102 GiB, or the disk size of a captured image | 80 GiB | 236 GiB |
| **Apple M5 Pro** | `m5pro-18c-48g-512g` | 102 GiB, or the disk size of a captured image | 80 GiB | 236 GiB |
| **Apple M6** | `m6-12c-32g` | 110 GiB, or the disk size of a captured image | 80 GiB | 252 GiB |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Enter the **Disk**
5. Click **Create Sandbox**

```python
from daytona import Daytona
from daytona.v2 import MacosResources

daytona = Daytona()
sandbox = daytona.v2.create_macos(  # [!code highlight]
    "base-macos",  # [!code highlight]
    region="us-east-bos-1",  # [!code highlight]
    resources=MacosResources(disk_mib=102400),  # [!code highlight] [!code word:disk_mib:1]
)  # [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `resources` | Sets the CPU cores, memory, and disk of the sandbox.<br />**Default:** the default resources of the Mac model |
| `resources.disk_mib` | Sets the whole guest disk in MiB, macOS included.<br />**Default:** the default resources of the Mac model, or the disk size of a captured image<br />**Minimum:** `81920`, or for a captured image its disk size or a smaller [prepared size](../images.md#prepare-image-disk-sizes) that is `ready`<br />**Maximum:** the sandbox disk space of the [Mac model](./mac-models.md) |

> **Notes:**
>
> - **Limits:** The disks and disk volumes of the sandboxes on one Mac hold at most the sandbox disk space of its Mac model together, including the disks of stopped sandboxes that the Mac still holds.
> - **Effects:** The disk stays fixed for the life of the sandbox.
