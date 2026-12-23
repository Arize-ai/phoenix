# GPU Storage (Python SDK)

The disk guarantee and limit of GPU sandboxes.

Storage is the disk space that a virtual machine reads and writes, on a disk of its host or on network storage. A host disk belongs to one virtual machine, while network storage can outlive it and be shared between virtual machines.

Daytona gives each GPU sandbox a writable disk of its own, which holds the files of its programs while it runs. Code inside the sandbox sees that disk as the storage of its machine.

Use GPU storage to hold the datasets and checkpoints of a GPU job while it runs. To keep files after the sandbox is deleted, use [volumes](../volumes.md). Enough disk space keeps a long job from running out of room for its output.

| **GPU** | **Default** | **Minimum** | **Maximum** |
| --- | --- | --- | --- |
| **Disk guarantee** | 512 GiB | 10 GiB | The disk limit |
| **Disk limit** | 1 TiB per GPU | 0.5 GiB | 1 TiB per GPU |

## Disk guarantee

A disk guarantee is the disk space reserved for a virtual machine, which it always gets whatever other machines on its host use.

```python
from daytona import Daytona
from daytona.v2 import Resources

daytona = Daytona()
sandbox = daytona.v2.create_gpu("{imageId}", resources=Resources(disk_mib=102400))  # [!code highlight] [!code word:disk_mib:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `resources.disk_mib` | Sets the guaranteed writable disk in MiB.<br />**Default:** `524288`, or the [Linux default](../linux-sandboxes/storage.md) with gb10<br />**Minimum:** `10240`<br />**Maximum:** the disk limit |

## Disk limit

A disk limit is the most disk space that a virtual machine can use, even when its host has space to spare.

```python
from daytona import Daytona
from daytona.v2 import Resources

daytona = Daytona()
sandbox = daytona.v2.create_gpu("{imageId}", resources=Resources(disk_max_mib=204800))  # [!code highlight] [!code word:disk_max_mib:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `resources.disk_max_mib` | Sets the writable disk limit in MiB.<br />**Default:** `1048576` per GPU, or the [Linux default](../linux-sandboxes/storage.md) with gb10, or the captured disk size with an image [captured](../images.md#capture-images) from a sandbox<br />**Minimum:** `512`, or `10240` with resources.disk_mib, or the captured disk size with an image [captured](../images.md#capture-images) from a sandbox<br />**Maximum:** `1048576` per GPU, or the [sandbox limit](../limits.md#sandbox-limits) with gb10, or the captured disk size with an image [captured](../images.md#capture-images) from a sandbox |

## Fixed disk

A fixed disk is a disk whose guarantee and limit are equal, so a virtual machine always has a disk of the same size.

```python
from daytona import Daytona
from daytona.v2 import Resources

daytona = Daytona()
# [!code word:disk_max_mib:1]
sandbox = daytona.v2.create_gpu("{imageId}", resources=Resources(disk_mib=102400, disk_max_mib=102400))  # [!code highlight] [!code word:disk_mib:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the registered image that the sandbox starts from.<br />**Required**<br />**Format:** an image name or ID |
| `resources` | Sets the guaranteed and maximum CPU, memory, and disk of the sandbox. |
| `resources.disk_mib` | Sets the guaranteed writable disk in MiB.<br />**Default:** `524288`, or the [Linux default](../linux-sandboxes/storage.md) with gb10<br />**Minimum:** `10240`<br />**Maximum:** the disk limit |
| `resources.disk_max_mib` | Sets the writable disk limit in MiB.<br />**Default:** `1048576` per GPU, or the [Linux default](../linux-sandboxes/storage.md) with gb10, or the captured disk size with an image [captured](../images.md#capture-images) from a sandbox<br />**Minimum:** `512`, or `10240` with resources.disk_mib, or the captured disk size with an image [captured](../images.md#capture-images) from a sandbox<br />**Maximum:** `1048576` per GPU, or the [sandbox limit](../limits.md#sandbox-limits) with gb10, or the captured disk size with an image [captured](../images.md#capture-images) from a sandbox |
