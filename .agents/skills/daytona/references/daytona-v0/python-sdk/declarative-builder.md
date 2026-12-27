## Contents

- Build declarative images
- Create pre-built snapshots
- Image configuration




Declarative Builder provides a powerful, code-first approach to defining dependencies for Daytona sandboxes. Instead of importing images from a container registry, you can programmatically define them using the Daytona SDK.

The declarative builder system supports two primary workflows:

- [**Declarative images**](#build-declarative-images): build images on demand when creating sandboxes
- [**Pre-built snapshots**](#create-pre-built-snapshots): create and register ready-to-use [snapshots](./snapshots.md)
> **Note:**
> Declarative image and Dockerfile builds are supported for container and GPU sandboxes only. [VM snapshots](./snapshots.md#vm-snapshots) (Linux VM and Windows) cannot be built from a Dockerfile. For a custom Linux VM image, push the image to a public or [private registry](./snapshots.md#snapshots-from-private-registries) and create the snapshot from the image reference, or [create a snapshot from a sandbox](./snapshots.md#create-snapshot-from-sandbox).

## Build declarative images

Create a declarative image by defining the dependencies for the sandbox.

Declarative images are cached for 24 hours, and are automatically reused when running the same script. Thus, subsequent runs on the same runner will be almost instantaneous.

Keep runtime credentials out of builder `env()`, Dockerfile `ENV` and `ARG`, build commands, and copied files. These can become part of image layers or build logs. Use builder environment variables only for non-sensitive configuration.

For runtime HTTPS header authentication, [provision a named Secret with exact allowed hosts](./secrets.md#create-a-secret), then mount it when [creating the sandbox](./sandboxes.md#environment-variables). Provisioning requires `manage:secrets`; mounting an existing name requires `write:sandboxes`. Runtime Secrets do not provide credentials to image builds or private registry pulls. Configure [private registry authentication](./snapshots.md#snapshots-from-private-registries) separately.

**Container:**

Create a container sandbox from a declarative image.

```python
from daytona.v0 import Image, CreateSandboxFromImageParams

# Define a declarative image with python packages
declarative_image = (
  Image.debian_slim("3.12")
  .pip_install(["requests", "pytest"])
  .workdir("/home/daytona")
)

# Create a new sandbox with the declarative image and stream the build logs
sandbox = daytona.v0.create(
  CreateSandboxFromImageParams(image=declarative_image),
  timeout=0,
  on_snapshot_create_logs=print,
)
```

**GPU:**

Create a GPU sandbox from a declarative image.

```python
from daytona.v0 import Image, CreateSandboxFromImageParams, Resources

# Define a declarative image with python packages
declarative_image = (
  Image.debian_slim("3.12")
  .pip_install(["requests", "pytest"])
  .workdir("/home/daytona")
)

# Create a GPU sandbox with the declarative image and stream the build logs
sandbox = daytona.v0.create(
  CreateSandboxFromImageParams(
    image=declarative_image,
    auto_delete_interval=0,
    resources=Resources(gpu=1),
  ),
  timeout=0,
  on_snapshot_create_logs=print,
)
```

## Create pre-built snapshots

Create a pre-built snapshot by building a declarative image and registering it as a [snapshot](./snapshots.md).

**Container:**

1. Create a container snapshot from a declarative image
2. Create a sandbox from that snapshot

```python
from daytona.v0 import Image, CreateSnapshotParams, CreateSandboxFromSnapshotParams

# Define the declarative image for the snapshot
image = (
  Image.debian_slim("3.12")
  .pip_install(["numpy", "pandas"])
  .workdir("/home/daytona")
)

# Create and register the snapshot, streaming the build logs
daytona.v0.snapshot.create(
  CreateSnapshotParams(name="my-snapshot", image=image),
  on_logs=print,
)

# Create a new sandbox from the pre-built snapshot
sandbox = daytona.v0.create(CreateSandboxFromSnapshotParams(snapshot="my-snapshot"))
```

**GPU:**

1. Create a GPU snapshot from a declarative image
2. Create a sandbox from that snapshot

```python
from daytona.v0 import Image, CreateSnapshotParams, CreateSandboxFromSnapshotParams, Resources

# Define the declarative image for the GPU snapshot
image = (
  Image.debian_slim("3.12")
  .pip_install(["numpy", "pandas"])
  .workdir("/home/daytona")
)

# Create and register the GPU snapshot, streaming the build logs
daytona.v0.snapshot.create(
  CreateSnapshotParams(
    name="my-gpu-snapshot",
    image=image,
    resources=Resources(gpu=1),
  ),
  on_logs=print,
)

# Create a new GPU sandbox from the pre-built snapshot
sandbox = daytona.v0.create(
  CreateSandboxFromSnapshotParams(
    snapshot="my-gpu-snapshot",
    auto_delete_interval=0,
  )
)
```

## Image configuration

Daytona provides an option to define images programmatically. Chain the methods below to build a complete image definition in a single fluent call.

1. **Select a base image**

    Start from any registry image with `Image.base()`, or use `Image.debian_slim()` for a Python-ready Debian image.

2. **Install Python packages**

    Add packages with `pip_install()`, or install from `requirements.txt` or `pyproject.toml` using `pip_install_from_requirements()` and `pip_install_from_pyproject()`.

3. **Add files and directories**

    Copy local files into the image with `add_local_file()` and `add_local_dir()`.

4. **Configure environment**

    Set non-sensitive environment variables and the working directory with `env()` and `workdir()`. Mount runtime credentials through [Secrets](./secrets.md), not builder environment variables.

5. **Install system packages**

    Use `run_commands()` to install OS-level CLI tools and libraries not available through `pip`. Chain `apt-get update`, install, and cache cleanup with `&&` in a single command to minimize Docker layers.

6. **Add additional runtimes**

    Install secondary language runtimes in a single chained `RUN` instruction. The example below adds Node.js 20 alongside Python.

7. **Set up a non-root user**

    Run all installation steps as `root` first, then create the user, fix ownership of the working directory, and switch with the `USER` directive. Commands that write to system locations after switching users will fail with permission errors.

8. **Configure startup**

    Set the container entrypoint and default command with `entrypoint()` and `cmd()`.

```python
from daytona.v0 import Image

image = (
  # 1. Base image
  Image.debian_slim("3.12")
  # 2. Python packages
  .pip_install(["requests", "pandas"])
  # 3. Local files
  .add_local_file("package.json", "/home/daytona/package.json")
  .add_local_dir("src", "/home/daytona/src")
  # 4. Environment
  .env({"PROJECT_ROOT": "/home/daytona"})
  .workdir("/home/daytona")
  # 5. System packages
  .run_commands(
    "apt-get update "
    "&& apt-get install -y --no-install-recommends git curl ffmpeg jq "
    "&& rm -rf /var/lib/apt/lists/*"
  )
  # 6. Additional runtime
  .run_commands(
    "apt-get update "
    "&& apt-get install -y --no-install-recommends curl ca-certificates "
    "&& curl -fsSL https://deb.nodesource.com/setup_20.x | bash - "
    "&& apt-get install -y nodejs "
    "&& rm -rf /var/lib/apt/lists/*"
  )
  # 7. Non-root user
  .run_commands(
    "groupadd -r daytona && useradd -r -g daytona -m -d /home/daytona daytona",
    "chown -R daytona:daytona /home/daytona",
  )
  .dockerfile_commands(["USER daytona"])
  # 8. Startup
  .entrypoint(["/bin/bash"])
  .cmd(["/bin/bash"])
)
```

### Dependency files

Install Python packages from a `requirements.txt` or `pyproject.toml` file on your machine. For a `pyproject.toml` file, Daytona installs the dependencies of the `[project]` section and the optional dependency groups you select.

```python
from daytona.v0 import Image

# Install from a requirements.txt file
image = Image.debian_slim("3.12").pip_install_from_requirements("requirements.txt")

# Install from a pyproject.toml file, including the "dev" optional dependencies
image = Image.debian_slim("3.12").pip_install_from_pyproject(
    "pyproject.toml", optional_dependencies=["dev"]
)
```

### Dockerfile integration

Integrate Dockerfiles and custom Dockerfile commands.

```python
from daytona.v0 import Image

# Add custom Dockerfile commands
image = Image.debian_slim("3.12").dockerfile_commands(["RUN echo 'Hello, world!'"])

# Use an existing Dockerfile
image = Image.from_dockerfile("Dockerfile")

# Extend an existing Dockerfile
image = Image.from_dockerfile("app/Dockerfile").pip_install(["numpy"])
```

### Generated Dockerfile

Get the Dockerfile that Daytona generates from an image definition. Use it to review the build instructions before you create a snapshot or a sandbox from the image.

```python
from daytona.v0 import Image

image = Image.debian_slim("3.12").pip_install(["requests"])
print(image.dockerfile())
```
