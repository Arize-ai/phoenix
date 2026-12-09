# GPU Sandboxes

Isolated virtual machines with GPUs for autonomous agents.

> **Note:**
>
> GPU sandboxes for Daytona v2 are coming soon.

GPU sandboxes are **Linux sandboxes with one or more dedicated GPUs**, each with its own Linux kernel, its own files, and a share of the hardware of its host. They let an agent or a program train and run models on GPUs without owning or managing a GPU server.

Daytona runs each GPU sandbox as a QEMU virtual machine, with dedicated GPUs of its host reserved for that one sandbox while it runs. Code inside it sees those GPUs and nothing of the host or other sandboxes. The sandbox is [ephemeral](../python-sdk/lifecycle.md), so it cannot be stopped or paused.

Use GPU sandboxes to train and fine-tune models, or to run inference on them. For code that needs no GPU, use [Linux sandboxes](../python-sdk/linux-sandboxes.md) instead. Save a checkpoint of the running state of a sandbox, GPU memory included, to resume its work in a new GPU sandbox.

## Use cases

Sandboxes are used wherever code must run in a real environment, but you cannot trust the code or you cannot afford for it to affect anything else. Use GPU sandboxes when the model, job, or task requires a GPU.

- **Self-improvement loops.** An agent trains a model, scores it, and trains it again. The sandbox gets one or more dedicated GPUs, reserved for that one sandbox while it runs. A checkpoint saves a long run together with its GPU memory, and a new GPU sandbox resumes it from that point.

- **Inference and fine-tuning.** A sandbox serves an open model, or fine-tunes one on fresh data. The GPU model decides how fast the sandbox runs and how large a model fits in its memory. NVIDIA models range from the RTX 4090 to the B300, and AMD offers the Instinct MI355X.

- **3D rendering.** Scenes from tools such as Blender render in parallel, one sandbox per shot. A GPU sandbox is ephemeral and cannot stop or pause, so each job creates its sandbox, renders, saves the output, and deletes it. Each attached GPU is billed per hour.

- **World simulation.** Physics and world models run next to the agent that uses them. The simulation runs isolated from the host and from other sandboxes, on GPUs that no other sandbox shares. One sandbox gets up to eight GPUs, depending on the plan of the organization.
