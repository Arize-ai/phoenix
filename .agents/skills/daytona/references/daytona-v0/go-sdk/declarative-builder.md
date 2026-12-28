## Contents

- Build declarative images
- Create pre-built snapshots
- Image configuration
- See Also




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

```go
// Define a declarative image with python packages
version := "3.12"
declarativeImage := daytona.DebianSlim(&version).
  PipInstall([]string{"requests", "pytest"}).
  Workdir("/home/daytona")

// Create a new sandbox with the declarative image and stream the build logs
logChan := make(chan string)
go func() {
  for log := range logChan {
    fmt.Print(log)
  }
}()

sandbox, err := client.Create(ctx, types.ImageParams{
  Image: declarativeImage,
}, options.WithTimeout(0), options.WithLogChannel(logChan))
if err != nil {
  // handle error
}
```

**GPU:**

Create a GPU sandbox from a declarative image.

```go
// Define a declarative image with python packages
version := "3.12"
declarativeImage := daytona.DebianSlim(&version).
  PipInstall([]string{"requests", "pytest"}).
  Workdir("/home/daytona")

// Create a GPU sandbox with the declarative image and stream the build logs
autoDelete := 0
logChan := make(chan string)
go func() {
  for log := range logChan {
    fmt.Print(log)
  }
}()

sandbox, err := client.Create(ctx, types.ImageParams{
  Image: declarativeImage,
  SandboxBaseParams: types.SandboxBaseParams{
    AutoDeleteInterval: &autoDelete,
  },
  Resources: &types.Resources{
    GPU: 1,
  },
}, options.WithTimeout(0), options.WithLogChannel(logChan))
if err != nil {
  // handle error
}
```

## Create pre-built snapshots

Create a pre-built snapshot by building a declarative image and registering it as a [snapshot](./snapshots.md).

**Container:**

1. Create a container snapshot from a declarative image
2. Create a sandbox from that snapshot

```go
// Define the declarative image for the snapshot
version := "3.12"
image := daytona.DebianSlim(&version).
  PipInstall([]string{"numpy", "pandas"}).
  Workdir("/home/daytona")

// Create and register the snapshot, streaming the build logs
snapshot, logChan, err := client.Snapshot.Create(ctx, &types.CreateSnapshotParams{
  Name:  "my-snapshot",
  Image: image,
})
if err != nil {
  // handle error
}
for log := range logChan {
  fmt.Print(log)
}

// Create a new sandbox from the pre-built snapshot
sandbox, err := client.Create(ctx, types.SnapshotParams{
  Snapshot: snapshot.Name,
})
if err != nil {
  // handle error
}
```

**GPU:**

1. Create a GPU snapshot from a declarative image
2. Create a sandbox from that snapshot

```go
// Define the declarative image for the GPU snapshot
version := "3.12"
image := daytona.DebianSlim(&version).
  PipInstall([]string{"numpy", "pandas"}).
  Workdir("/home/daytona")

// Create and register the GPU snapshot, streaming the build logs
snapshot, logChan, err := client.Snapshot.Create(ctx, &types.CreateSnapshotParams{
  Name:  "my-gpu-snapshot",
  Image: image,
  Resources: &types.Resources{
    GPU: 1,
  },
})
if err != nil {
  // handle error
}
for log := range logChan {
  fmt.Print(log)
}

// Create a new GPU sandbox from the pre-built snapshot
autoDelete := 0
sandbox, err := client.Create(ctx, types.SnapshotParams{
  Snapshot: snapshot.Name,
  SandboxBaseParams: types.SandboxBaseParams{
    AutoDeleteInterval: &autoDelete,
  },
})
if err != nil {
  // handle error
}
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

```go
version := "3.12"
// 1. Base image
image := daytona.DebianSlim(&version).
  // 2. Python packages
  PipInstall([]string{"requests", "pandas"}).
  // 3. Local files
  AddLocalFile("package.json", "/home/daytona/package.json").
  AddLocalDir("src", "/home/daytona/src").
  // 4. Environment
  Env("PROJECT_ROOT", "/home/daytona").
  Workdir("/home/daytona").
  // 5. System packages
  AptGet([]string{"git", "curl", "ffmpeg", "jq"}).
  // 6. Additional runtime
  Run("apt-get update " +
    "&& apt-get install -y --no-install-recommends curl ca-certificates " +
    "&& curl -fsSL https://deb.nodesource.com/setup_20.x | bash - " +
    "&& apt-get install -y nodejs " +
    "&& rm -rf /var/lib/apt/lists/*").
  // 7. Non-root user
  Run("groupadd -r daytona && useradd -r -g daytona -m -d /home/daytona daytona").
  Run("chown -R daytona:daytona /home/daytona").
  User("daytona").
  // 8. Startup
  Entrypoint([]string{"/bin/bash"}).
  Cmd([]string{"/bin/bash"})
```

### Dependency files

Install Python packages from a `requirements.txt` or `pyproject.toml` file on your machine. For a `pyproject.toml` file, Daytona installs the dependencies of the `[project]` section and the optional dependency groups you select.


### Dockerfile integration

Integrate Dockerfiles and custom Dockerfile commands.

```go
// Note: In Go, FromDockerfile takes the Dockerfile content as a string
content, err := os.ReadFile("Dockerfile")
if err != nil {
  // handle error
}
image := daytona.FromDockerfile(string(content))

// Extend an existing Dockerfile with additional commands
content, err = os.ReadFile("app/Dockerfile")
if err != nil {
  // handle error
}
image = daytona.FromDockerfile(string(content)).
  PipInstall([]string{"numpy"})

// Add LABEL, EXPOSE, VOLUME, and ADD instructions
image = daytona.Base("python:3.12").
  Label("maintainer", "team@example.com").
  Expose([]int{8080}).
  Volume([]string{"/data"}).
  Add("https://example.com/app.tar.gz", "/app/")
```

### Generated Dockerfile

Get the Dockerfile that Daytona generates from an image definition. Use it to review the build instructions before you create a snapshot or a sandbox from the image.

```go
version := "3.12"
image := daytona.DebianSlim(&version).PipInstall([]string{"requests"})
fmt.Println(image.Dockerfile())
```

## See Also
- [Python SDK - declarative-builder](../python-sdk/declarative-builder.md)
- [TypeScript SDK - declarative-builder](../typescript-sdk/declarative-builder.md)
- [Java SDK - declarative-builder](../java-sdk/declarative-builder.md)
