# GPU Sandboxes

GPU-accelerated sandboxes and their capabilities.

> **Note:**
>
> GPU sandboxes for Daytona v2 are coming soon.

GPU sandboxes are **Linux sandboxes with one or more dedicated GPUs** attached for GPU acceleration. They let an agent or a program train and run models without owning or managing a GPU server.

Daytona gives each GPU sandbox its own GPUs on one host, and no other sandbox uses them while it runs. The sandbox is ephemeral, so deleting it discards its filesystem.

Use GPU sandboxes to train and fine-tune models, or to run inference on them. Save a checkpoint of the running state of a sandbox, GPU memory included, to resume its work in a new GPU sandbox.
