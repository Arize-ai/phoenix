# GPU Sandboxes

GPU-accelerated sandboxes and their capabilities.

> **Note:**
>
> GPU sandboxes for Daytona v2 are coming soon.

GPU sandboxes are **Linux sandboxes with one or more dedicated GPUs** attached, for training, inference, and other GPU work. The GPUs of a running sandbox are its own.

GPU sandboxes run workloads that require GPU acceleration, such as model inference, training, fine-tuning, and reinforcement learning. A create request asks for a number of GPUs, and Daytona places the sandbox on a host that has enough free GPUs.

A GPU sandbox is ephemeral: deleting it discards its filesystem. Its state can be saved as a checkpoint of its processes, memory, and GPU memory, and resumed in a new GPU sandbox. The available GPU models and GPU sandbox features and limits may change over time.
