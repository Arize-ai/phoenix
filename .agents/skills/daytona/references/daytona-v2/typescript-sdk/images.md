# Images (TypeScript SDK)

Register, build, and capture the images that sandboxes boot from.

Images are packaged filesystems that hold the operating system and files a sandbox starts with, together with the configuration that its first program needs. An image is built once and read many times, so every sandbox started from it begins in the same state.

Daytona keeps images in a project, each as the filesystem that a sandbox boots from and the configuration that its first process starts with, with no running processes or memory. A named image stays in the project until it is deleted, and an anonymous image is deleted after a period with no sandbox created from it.

Use images to preinstall software once for many sandboxes, or to turn a configured sandbox into a template. To start sandboxes with processes already running, use a [snapshot](./snapshots.md) instead. A change that a sandbox makes to its files stays in that sandbox and never reaches the image.

## Contents

- [Use cases](#use-cases)
- [Create sandboxes from images](#create-sandboxes-from-images)
- [Pull images](#pull-images)
- [Build images](#build-images)
- [Capture images](#capture-images)
- [Operations](#operations)
- [Permissions](#permissions)

## Use cases

Images are used when many sandboxes need the same software, files, or configuration.

- **Preinstalled dependencies.** Packages, language runtimes, and tools are installed once in a Dockerfile build, and every sandbox from the image starts with them. A repeat build of the same Dockerfile and build context reuses the earlier build instead of running a new one. A Dockerfile that copies local files needs a build context of at most 1 GiB.

- **Configured sandboxes as templates.** A sandbox set up by hand or by an agent is captured, and new sandboxes start from its filesystem. The source sandbox keeps running during the capture. A named capture stays until you delete it.

- **Registry images.** Images that a CI pipeline pushes to a registry are pulled into the project and boot in sandboxes. Pulling the same reference again under the same name, region, and CPU architecture returns the existing image, unless that pull failed. The API call returns once the pull is queued, and the SDKs and the CLI wait by default until the image is ready.

- **Environments written by agents.** An agent writes a Dockerfile, builds it, and boots sandboxes from the result, without access to your build infrastructure. The SDKs build the image and create the sandbox in one call. A failed build creates no sandbox.

- **Evaluation and reinforcement learning (RL).** Each test case or episode starts in a new sandbox from the same image, so results do not depend on another run. An image holds no running processes or memory, so each run boots from the same files.

## Create sandboxes from images

Create a sandbox from an image to give it the image's filesystem and start it with the image's configuration. Every sandbox booted from the same image starts in the same state every time.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select the image in **Source**
4. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Register python:3.12-slim under the name python-3.12
let image = await daytona.v2.images.pull('python:3.12-slim', { name: 'python-3.12' })

// Each wait returns after 30 seconds at most; a create from an image that is not ready fails
while (image.status !== 'ready' && image.status !== 'failed') {
  image = await daytona.v2.images.get(image.id, { wait: 'ready' })
}
if (image.status === 'failed') throw new Error(image.error ?? 'image build failed')

const sandbox = await daytona.v2.create('python-3.12')
```

| **Parameter** | **Description** |
| --- | --- |
| `ref` | Sets the registry reference that pull() registers.<br />**Required**<br />**Format:** an OCI image reference |
| `image` | Sets the image that create() boots the new sandbox from.<br />**Format:** an image name or ID |
| `name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the names cache or search |
| `timeoutSeconds` | Sets how many seconds get() waits in total for the image to be ready or failed.<br />**Default:** one wait of at most 30 seconds<br />**Value:** `0` for one wait of at most 30 seconds |
| `wait` | Holds the get() request until the image is ready or failed.<br />**Value:** `'ready'` |

### Inline Dockerfile

An inline Dockerfile is Dockerfile text sent with a request instead of read from a file. No other files come with it, so its instructions that copy local files have nothing to copy.

```typescript
import { Daytona } from '@daytona/sdk'
import { ImageBuilder } from '@daytona/sdk/v2'

const daytona = new Daytona()

// Builds an anonymous image from the Dockerfile, then creates the sandbox from it
const sandbox = await daytona.v2.createFromBuild(
  ImageBuilder.fromDockerfile('FROM python:3.12-slim\nRUN pip install requests\n'),
)
```

| **Parameter** | **Description** |
| --- | --- |
| `builder` | Sets the Dockerfile or the steps to build.<br />**Required**<br />**Format:** an ImageBuilder |
| `buildTimeoutSeconds` | Sets how many seconds createFromBuild() waits for the build.<br />**Default:** no limit<br />**Value:** `0` for no limit |
| `cpuArch` | Sets the CPU architecture of the build and the sandbox.<br />**Default:** the region's default architecture, or `amd64` if the region sets none<br />**Value:** `amd64` or `arm64` |
| `idleExpirySeconds` | Sets how many seconds the anonymous image can go without a sandbox create before deletion. The window starts when the image is created, so a window shorter than the build deletes the image before it is ready.<br />**Default:** the server maximum of 7 days<br />**Minimum:** `1`<br />**Maximum:** the server maximum<br />**Value:** `-1` for the maximum |
| `region` | Sets the region of the build and the sandbox.<br />**Default:** the project's default region, then the organization's, then the platform's<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, or `eu-central-fra-1` |
| `waitSeconds` | Sets how many seconds the create waits for the sandbox to start.<br />**Default:** `60`<br />**Value:** `0` for no wait |

### Linux base image

A Linux base image is a general-purpose image that combines a language runtime with the command-line tools that agents and scripts call most often. One shared base saves each team from building the same image, and gives every sandbox the same tools.

| **Tool**                 | **Package**                | **Commands**                                  |
| ------------------------ | -------------------------- | --------------------------------------------- |
| **Process tools**        | `procps`                   | `ps`, `free`, `top`, `pgrep`, `pkill`, `kill` |
| **HTTP clients**         | `curl`, `wget`             | `curl`, `wget`                                |
| **JSON processor**       | `jq`                       | `jq`                                          |
| **Text search**          | `ripgrep`                  | `rg`                                          |
| **Pager**                | `less`                     | `less`                                        |
| **Terminal multiplexer** | `tmux`                     | `tmux`                                        |
| **File type detection**  | `file`                     | `file`                                        |
| **Archives**             | `unzip`, `zip`, `xz-utils` | `unzip`, `zip`, `xz`                          |
| **Privilege escalation** | `sudo`                     | `sudo`                                        |

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// Boots from the Linux base image, the default when a create names no image
const sandbox = await daytona.v2.create('daytona-base')
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Sets the image that create() boots the new sandbox from.<br />**Default:** the platform image whose default field is true in the [image list](#list-images)<br />**Format:** an image name or ID |

### Windows images

Windows images are images that hold a Windows operating system together with its tools and files. A virtual machine booted from one starts in that operating system.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **Windows**
4. Enter the image name in **Windows image**
5. Click **Create Sandbox**

**API:**

```bash
curl 'https://api.daytona.com/sandboxes/windows' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --header 'Content-Type: application/json' \
  --data '{ "image": "win2022" }'
```

| **Field** | **Description** |
| --- | --- |
| `image` | Sets the Windows image that the sandbox starts from.<br />**Format:** an image name or ID |

### macOS images

macOS images are images that hold a macOS operating system together with its tools and files. A Mac booted from one starts in that operating system.

| **Property**         | **Value**                                                                                                                       |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **Image**            | `base-macos`                                                                                                                    |
| **Operating system** | macOS 26.6.2                                                                                                                    |
| **Tools**            | Xcode 26.6 and its iPhone simulator, Homebrew (with git, Node.js 24, Ruby, CocoaPods, fastlane, gh and jq) and Python 3.14     |
| **User**             | `lume`, with home `/Users/lume`                                                                                                 |
| **Password**         | `lume`                                                                                                                          |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select **macOS**
4. Select the image under **macOS image**
5. Click **Create Sandbox**

## Pull images

Pull an image to download it from a registry by its reference. A public image can be pulled by any client, and a private image only with credentials.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Click **Create Image**
3. Enter the name in **Image Name**
4. Enter the image reference in **Registry Reference**
5. Click **Create**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const image = await daytona.v2.images.pull('node:22-slim', { name: 'my-awesome-image' })
```

| **Parameter** | **Description** |
| --- | --- |
| `ref` | Sets the registry reference to pull.<br />**Required**<br />**Format:** an OCI image reference |
| `cpuArch` | Sets the CPU architecture of the image.<br />**Default:** the region's default architecture, or `amd64` if the region sets none<br />**Value:** `amd64` or `arm64` |
| `idleExpirySeconds` | Sets how many seconds an anonymous image can go without a sandbox create before deletion.<br />**Default:** the server maximum<br />**Minimum:** `1`<br />**Maximum:** the server maximum<br />**Value:** `-1` for the maximum |
| `name` | Sets the image name. A repeat pull under the name returns the existing image only if it shares the region and CPU architecture and did not fail; after a failed pull, the name starts a new pull.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the names cache or search |
| `region` | Sets the home region of the image.<br />**Default:** the project's default region, then the organization's, then the platform's<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization, or `'local'` for the default region |
| `timeoutSeconds` | Sets how many seconds pull() waits in total.<br />**Default:** no limit<br />**Value:** `0` for no limit |
| `wait` | Waits until the image is ready or failed.<br />**Default:** `true` |

## Build images

Build an image to run the instructions of a Dockerfile, such as installing packages and copying files, and save the result as a filesystem. Each instruction that changes files adds a layer on top of the ones before it, and the layers together form the image.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Click **Create Image**
3. Open the **Dockerfile** tab
4. Enter the name in **Image Name**
5. Enter the Dockerfile in **Dockerfile**
6. Click **Build**

```typescript
import { Daytona } from '@daytona/sdk'
import { ImageBuilder } from '@daytona/sdk/v2'

const daytona = new Daytona()

const image = await daytona.v2.images.build(
  ImageBuilder.fromDockerfile('FROM python:3.12-slim\nRUN pip install requests'),
  { name: 'my-built-image' },
)
```

| **Parameter** | **Description** |
| --- | --- |
| `builder` | Sets the Dockerfile or the steps to build.<br />**Required**<br />**Format:** an ImageBuilder |
| `cpuArch` | Sets the CPU architecture of the image.<br />**Default:** the region's default architecture, or `amd64` if the region sets none<br />**Value:** `amd64` or `arm64` |
| `idleExpirySeconds` | Sets how many seconds an anonymous image can go without a sandbox create before deletion.<br />**Default:** the server maximum<br />**Minimum:** `1`<br />**Maximum:** the server maximum<br />**Value:** `-1` for the maximum |
| `name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the names cache or search |
| `region` | Sets the home region of the image.<br />**Default:** the project's default region, then the organization's, then the platform's<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, `eu-central-fra-1`, or `'local'` for the default region |

### Build context

A build context is a set of files sent along with a Dockerfile. The instructions in the Dockerfile that copy local files read those files from the build context.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Click **Create Image**
3. Open the **Dockerfile** tab
4. Enter the name in **Image Name**
5. Choose the tar archive in **Context tar (optional)**
6. Click **Build**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

// context.tar is a tar archive with the Dockerfile at its root, created from
// the my-app directory with: tar -cf context.tar -C my-app .
const image = await daytona.v2.images.buildFromContext('context.tar', { name: 'my-context-image' })
```

| **Parameter** | **Description** |
| --- | --- |
| `context` | Sets the build context that holds the Dockerfile.<br />**Required**<br />**Minimum:** 1 byte<br />**Maximum:** 1 GiB<br />**Format:** the bytes of a tar archive as an ArrayBuffer, a view, or a Blob, or in Node.js the path of a .tar file or a directory |
| `dockerfile` | Sets the path of the Dockerfile inside the context.<br />**Default:** `'Dockerfile'` |
| `idleExpirySeconds` | Sets how many seconds an anonymous image can go without a sandbox create before deletion.<br />**Default:** the server maximum<br />**Minimum:** `1`<br />**Maximum:** the server maximum<br />**Value:** `-1` for the maximum |
| `name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the names cache or search |
| `timeoutSeconds` | Sets how many seconds the build request after the upload can take.<br />**Default:** the client's request timeout<br />**Value:** `0` for no limit |

### Large build contexts

Large build contexts are tar archives too large to send together with the build request in a single upload. A multipart upload sends such an archive in parts, and each part is uploaded on its own.

**API:**

```bash
# Size in bytes and SHA-256 of the archive (on macOS use: shasum -a 256 context.tar)
wc -c < context.tar
sha256sum context.tar

# Declare the upload: replace 10240 with the size from wc and {sha256} with the hash from sha256sum
curl 'https://api.daytona.com/build-contexts' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --header 'Content-Type: application/json' \
  --data '{
  "bytes": 10240,
  "sha256": "{sha256}"
}'

# When the response has state ready, the archive is already stored: skip to the build
# Otherwise, split the archive into parts of part_size bytes: part 1 is part-aa, part 2 is part-ab, and so on
split -b {partSize} context.tar part-

# Upload each part to its url, without an Authorization header
curl '{partUrl}' --upload-file part-aa

# Verify the uploaded archive
curl 'https://api.daytona.com/build-contexts/{uploadId}/complete' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --header 'Content-Type: application/json' \
  --data '{
  "region_id": "{regionId}"
}'

# Build from the verified upload
curl 'https://api.daytona.com/images' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --header 'Content-Type: application/json' \
  --data '{
  "name": "my-context-image",
  "context_upload_id": "{uploadId}"
}'
```

| **Field** | **Description** |
| --- | --- |
| `bytes` | Sets the size of the archive in bytes.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `1073741824` |
| `sha256` | Sets the SHA-256 of the archive.<br />**Required**<br />**Format:** 64 lowercase hexadecimal characters |
| `tree_hash` | Sets the canonical tree hash of the build context, which the stored archive must match.<br />**Format:** 64 lowercase hexadecimal characters |
| `context_upload_id` | Sets the verified upload that the build uses.<br />**Format:** the upload ID that the declare request returned |
| `dockerfile` | Sets the path of the Dockerfile inside the context, in the declare request.<br />**Default:** `"Dockerfile"` |
| `name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the names cache or search |
| `region_id` | Sets the region of the upload in the declare and complete requests.<br />**Required** in the complete request<br />**Default:** in the declare request, the project's default region, then the organization's, then the platform's<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, or `eu-central-fra-1` |

### Build options

Build options are the settings that decide where an image is built and which CPU architecture it targets. A program compiled for one architecture does not run on another.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Click **Create Image**
3. Open the **Dockerfile** tab
4. Enter the name in **Image Name**
5. Enter the Dockerfile in **Dockerfile**
6. Select the region in **Region**
7. Click **Build**

```typescript
import { Daytona } from '@daytona/sdk'
import { ImageBuilder } from '@daytona/sdk/v2'

const daytona = new Daytona()

const image = await daytona.v2.images.build(
  ImageBuilder.fromDockerfile('FROM python:3.12-slim\nRUN pip install requests'),
  { name: 'my-us-east-image', region: 'us-east', cpuArch: 'amd64' },
)
```

| **Parameter** | **Description** |
| --- | --- |
| `cpuArch` | Sets the CPU architecture of the image.<br />**Default:** the region's default architecture, or `amd64` if the region sets none<br />**Value:** `amd64` or `arm64` |
| `region` | Sets the home region of the image.<br />**Default:** the project's default region, then the organization's, then the platform's<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, `eu-central-fra-1`, or `'local'` for the default region |

### Declarative builds

Declarative builds describe an image in code, as a chain of steps, instead of as a Dockerfile. Each step stands for one instruction that the build runs.

```typescript
import { Daytona } from '@daytona/sdk'
import { ImageBuilder } from '@daytona/sdk/v2'

const daytona = new Daytona()

const builder = ImageBuilder.fromRegistry('python:3.12-slim')
  .pipInstall('requests', 'numpy>=1.26')
  .runCommands('useradd --create-home app')
  .env({ LOG_LEVEL: 'debug' })
  .user('app')
  .workdir('/home/app')
  .entrypoint('python')
  .cmd('-m', 'http.server', '8080')

const image = await daytona.v2.images.build(builder, { name: 'my-declared-image' })
```

| **Parameter** | **Description** |
| --- | --- |
| `cmd` | Sets the image command, or the default arguments of the entrypoint, rendered as CMD in exec form. |
| `entrypoint` | Sets the image entrypoint, rendered as ENTRYPOINT in exec form. |
| `env` | Sets environment variables as one ENV step per variable.<br />**Format:** a name and a value, or a record of names to values |
| `fromRegistry` | Starts the image from a registry image, rendered as FROM.<br />**Format:** an OCI image reference |
| `pipInstall` | Adds Python packages as one RUN python -m pip install step.<br />**Format:** one or more pip requirement specifiers |
| `runCommands` | Adds shell commands as one RUN step per command. |
| `user` | Sets the user for the steps that follow and for sandboxes from the image, rendered as USER. |
| `workdir` | Sets the working directory, rendered as WORKDIR. A sandbox from an image that sets none, or sets the root directory, starts in the user's home directory. |

##### Add local files

Add local files to copy files and directories from a local computer into an image. A copy step in a build reads files from the build context and writes them to a path in the image.

```typescript
import { mkdirSync, writeFileSync } from 'node:fs'

import { Daytona } from '@daytona/sdk'
import { ImageBuilder } from '@daytona/sdk/v2'

const daytona = new Daytona()

// The local files to add: a requirements file, a script, and a data directory
writeFileSync('requirements.txt', 'requests\n')
writeFileSync('main.py', 'print("Hello from the image")\n')
mkdirSync('data', { recursive: true })
writeFileSync('data/input.csv', 'id,value\n1,42\n')

const builder = ImageBuilder.debianSlim('3.12')
  .pipInstallFromRequirements('requirements.txt')
  .addLocalFile('main.py', '/app/')
  .addLocalDir('data', '/app/data')

const image = await daytona.v2.images.build(builder, { name: 'my-local-files-image' })
```

| **Parameter** | **Description** |
| --- | --- |
| `addLocalDir` | Copies a local directory to a path in the image, rendered as COPY.<br />**Format:** a local directory path, then a path in the image |
| `addLocalFile` | Copies a local file to a path in the image, rendered as COPY.<br />**Format:** a local file path, then a path in the image that keeps the file name when it ends with `/` |
| `debianSlim` | Starts the image from the slim Debian Python image, with gcc, gfortran, and build-essential installed and pip upgraded.<br />**Default:** `'3.13'`<br />**Value:** `'3.10'`, `'3.11'`, `'3.12'`, `'3.13'`, or `'3.14'` |
| `pipInstallFromRequirements` | Copies a local requirements file into the image and installs it as one RUN python -m pip install -r step.<br />**Format:** the path of a local file |

### Preview the Dockerfile

Preview the Dockerfile of a declarative build to read its instructions before submission. A Dockerfile is a text file of instructions that an image build runs in order.

```typescript
import { ImageBuilder } from '@daytona/sdk/v2'

const builder = ImageBuilder.fromRegistry('python:3.12-slim').pipInstall('requests')

console.log(builder.toDockerfile())
// FROM python:3.12-slim
// RUN python -m pip install requests
```

## Capture images

Capture an image to copy the filesystem of a sandbox with everything installed or changed since it booted. The image holds files and configuration, without processes or memory.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Create Image**
4. Enter the name in **Image name**
5. Click **Create image**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()
await sandbox.process.run('pip install requests')

let image = await sandbox.captureImage({ name: 'my-env' })

// Wait until the capture is ready, then boot new sandboxes from it
while (image.status !== 'ready' && image.status !== 'failed') {
  image = await daytona.v2.images.get(image.id, { wait: 'ready' })
}
if (image.status === 'failed') throw new Error(image.error ?? 'image build failed')
const clone = await daytona.v2.create('my-env')
```

| **Parameter** | **Description** |
| --- | --- |
| `idleExpirySeconds` | Sets how many seconds an anonymous image can go without a sandbox create before deletion.<br />**Default:** the server maximum<br />**Minimum:** `1`<br />**Maximum:** the server maximum<br />**Value:** `-1` for the maximum |
| `image` | Sets the image that create() boots the new sandbox from.<br />**Format:** an image name or ID |
| `name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the names cache or search |
| `wait` | Holds the get() request until the image is ready or failed.<br />**Value:** `'ready'` |

### Capture a macOS sandbox

Capture a macOS sandbox to save its disk as an image that new macOS sandboxes boot from. The image holds the files of the sandbox at one point in time, without its processes or memory.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Snapshot**
4. Enter the **Image name**
5. Click **Capture image**

```typescript
import { Daytona } from '@daytona/sdk'
import { ConflictError } from '@daytona/sdk/v2'

const daytona = new Daytona()
const sandbox = await daytona.v2.createMacos('base-macos', {
  region: 'us-east-bos-1',
  persistent: true,
})
await sandbox.wait({ timeoutSeconds: 600 }) // the create can return before the sandbox runs

await sandbox.stop()
let image
for (let attempt = 0; !image; attempt++) {
  try {
    image = await sandbox.captureImage({ name: 'ios-builder-ready' })
  } catch (error) {
    // The disk of the stopped Mac is still settling
    if (!(error instanceof ConflictError) || error.code !== 'DISK_NOT_READY' || attempt >= 30) throw error
    await new Promise((resolve) => setTimeout(resolve, 10_000))
  }
}

const ready = await daytona.v2.images.get(image.id, { wait: 'ready', timeoutSeconds: 3600 })
if (ready.status !== 'ready') throw new Error(`capture ${ready.status}: ${ready.error}`)
const copy = await daytona.v2.createMacos('ios-builder-ready', {
  region: 'us-east-bos-1',
  persistent: true,
})
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix such as img_ or sbx_ |
| `timeoutSeconds` | Sets how many seconds images.get waits for the image.<br />**Value:** `0` for a single long poll |
| `wait` | Holds the request until the image is ready or failed, so check its status afterwards.<br />**Value:** `'ready'` |

## Operations

Operations on images act on images that are already registered in a project. They change what the project holds and remove what it no longer needs.

### List images

List images to see the images registered in the project and the status of each. A paginated list returns a large collection in pages, and each page continues where the previous one ended.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const page = await daytona.v2.images.list()
for (const image of page.items) {
  console.log(image.name, image.status)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `anonymous` | Lists anonymous images instead of named images.<br />**Default:** `false` |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `name` | Filters by exact image name. |
| `platform` | Selects platform images, which Daytona publishes for every project.<br />**Default:** `'false'`<br />**Value:** `'true'` for platform images only, `'false'` for the project's images only, or `'any'` for both |
| `sandboxId` | Filters by the sandbox that the images were captured from.<br />**Format:** a sandbox ID |

| **Field**         | **Description**                                                                                                                                                                                 |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`              | Image ID (`img_...`), used by the get, promote, convert, build-logs-url, and delete endpoints; returned as `id` when the image is created                                                       |
| `name`            | The name sandboxes reference through `image`                                                                                                                                                    |
| `status`          | `pending`, `building`, `ready`, or `failed`                                                                                                                                                     |
| `error`           | Build failure reason; `null` unless `status` is `failed`                                                                                                                                        |
| `source`          | The build source as submitted: a registry reference, a named image, or a Dockerfile context; `null` for captured images                                                                         |
| `base_image`      | Base image reference of the final stage of the Dockerfile, as written in its `FROM`; `null` for an image not built from a Dockerfile |
| `last_build`      | The newest [build](#list-builds) of the image, with its status and, for a failed build, its cause; `null` for an image not built from a Dockerfile |
| `origin`          | How the image was created, such as `registry`, `dockerfile`, or `capture`                                                                                                                       |
| `class`           | Sandbox class the image supports, such as `linux` or `macos`. The SDKs return it as `sandbox_class` (`sandboxClass` in TypeScript) |
| `anonymous`       | `true` when the image has no name                                                                                                                                                               |
| `retention`       | `permanent` for a named image, `idle` for an anonymous image                                                                                                                                    |
| `expires_at`      | When an anonymous image is deleted unless a sandbox create restarts its idle window; `null` for a permanent image                                                                              |
| `region_id`       | Home region the image was built, pulled, or captured in. The SDKs return it as `region` |
| `region_ids`      | Regions that hold a copy of the image right now; the home region is listed only while its own copy is there. Empty until the build finishes and after every copy is evicted. The SDKs return it as `available_in` (`availableIn` in TypeScript) |
| `platform`        | `true` for a platform image that Daytona publishes for every project                                                                                                                            |
| `default`         | `true` for the image that a sandbox create without an image boots                                                                                                                               |
| `deprecated`      | `true` for a deprecated platform image, which is not listed and cannot be used by name; its ID still resolves                                                                                   |
| `bytes`           | Size of the converted image in bytes; `null` until the build completes                                                                                                                          |
| `layer_count`     | Number of layers in the converted image                                                                                                                                                         |
| `disk_mib`        | Disk size in MiB of a macOS sandbox created from the image without `disk_mib`, and the smallest disk such a create accepts; set for images captured from a macOS sandbox, `null` otherwise      |
| `format_version`  | Storage format of the image: `1` for images registered by the migration from Daytona v0, `2` for the current format                                                                             |
| `format_outdated` | `true` when `format_version` is below the current format; [convert](#convert-images) the image before use outside Linux sandboxes                                                               |
| `imported_from`   | Source platform and resource ID of an image imported by the [migration from Daytona v0](../platform/migrate-from-v0.md), as `{"platform": "v0", "id": "..."}`; absent for an image created on Daytona v2 |
| `created_at`      | Creation timestamp                                                                                                                                                                              |
| `updated_at`      | Timestamp of the last change                                                                                                                                                                    |
| `cursor`          | Token to resume the list immediately after this row; returned by list only                                                                                                                      |

##### Iterate over all images

Iterate over all images to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

for await (const image of daytona.v2.images.iter()) {
  console.log(image.name, image.status)
}
```

### Search images

Search images to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Enter the query in the search field

**API:**

```bash
# Free text over the image name, or an exact image ID
curl 'https://api.daytona.com/images/search?q=my-declared-image' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `anonymous` | Returns anonymous images when `true` and named images when `false`.<br />**Default:** `false` |
| `class` | Filters by the sandbox classes that the image supports.<br />**Format:** a comma-separated list<br />**Value:** `linux`, `windows`, or `macos` |
| `created_end_at` | Filters by creation time, exclusive upper bound.<br />**Format:** an RFC 3339 time |
| `created_start_at` | Filters by creation time, inclusive lower bound.<br />**Format:** an RFC 3339 time |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of a previous page with the same filters and sort |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `name` | Filters by an exact image name. |
| `name_prefix` | Filters by the start of the image name, case-sensitive. |
| `order` | Sets the sort order.<br />**Default:** `desc`<br />**Value:** `asc` or `desc` |
| `origin` | Filters by how the image was created.<br />**Format:** a comma-separated list<br />**Value:** `registry`, `dockerfile`, `capture`, `windows`, or `macos` |
| `platform` | Returns the images of the project, of the platform, or both.<br />**Default:** `false`<br />**Value:** `false` for the project's, `true` for the platform's, or `any` for both |
| `q` | Matches free text against the image name, or one image ID exactly. |
| `region_ids` | Filters by home region, and a broader region such as `earth` matches every region inside it.<br />**Default:** every region<br />**Format:** a comma-separated list of region IDs<br />**Value:** `earth`, `us`, `us-east`, `us-east-ash-1`, `us-east-bos-1`, `us-east-iad-1`, `us-east-iad-2`, `eu`, `eu-central`, `eu-central-fra-1`, or the ID of a [BYOC region](./bring-your-own-compute.md) of the organization |
| `sandbox_id` | Filters by the sandbox that the image was captured from.<br />**Format:** a sandbox ID |
| `sort` | Sets the sort field.<br />**Default:** `created_at`<br />**Value:** `created_at`, `updated_at`, `name`, or `bytes` |
| `status` | Filters by build status.<br />**Format:** a comma-separated list<br />**Value:** `pending`, `building`, `ready`, or `failed` |
| `updated_end_at` | Filters by last-modified time, exclusive upper bound.<br />**Format:** an RFC 3339 time |
| `updated_start_at` | Filters by last-modified time, inclusive lower bound.<br />**Format:** an RFC 3339 time |

### Get an image

Get an image to read the current state of one image in the project. A get reads a single resource by its identifier and changes nothing on the server.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Click the image

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const image = await daytona.v2.images.get('{imageId}')
console.log(image.name, image.status)
```

| **Parameter** | **Description** |
| --- | --- |
| `imageId` | Identifies the image.<br />**Required**<br />**Format:** an image ID or name |

### Promote images

Promote an image to give a temporary, unnamed image a name so that it is kept. Unnamed images are removed once they go unused, and named images stay until they are deleted.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Turn on **Anonymous only**
3. Open the actions menu of the image
4. Click **Promote to named image**
5. Enter the name in **Image Name**
6. Click **Promote**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const image = await daytona.v2.images.promote('{imageId}', 'my-promoted-env')
console.log(image.name)
```

| **Parameter** | **Description** |
| --- | --- |
| `imageId` | Identifies the anonymous image to name.<br />**Required**<br />**Format:** an image ID |
| `name` | Sets the image name.<br />**Required**<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the names cache or search |

### Convert images

Convert an image to change its storage format, not the files it holds. A runtime that reads only a newer format cannot use an image in an older one until it is converted.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Open the actions menu of the image
3. Click **Convert**

**API:**

```bash
curl 'https://api.daytona.com/images/{imageId}/convert' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Returns on ready or failed, or after timeout_ms; repeat while status is pending or building
curl 'https://api.daytona.com/images/{imageId}?wait=ready&timeout_ms=60000' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `id` | Identifies the image to convert, in the path.<br />**Format:** an image ID or name |
| `timeout_ms` | Sets how many milliseconds the wait request holds.<br />**Default:** `30000`<br />**Minimum:** `0`<br />**Maximum:** `60000` |
| `wait` | Holds the wait request until the image reaches this status.<br />**Value:** an image status, such as `ready` |

### Delete images

Delete an image to remove it from the project. Deletion removes a resource permanently, together with the data stored only in it.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Open the actions menu of the image
3. Click **Delete**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

await daytona.v2.images.delete('{imageId}')
```

| **Parameter** | **Description** |
| --- | --- |
| `imageId` | Identifies the image to delete.<br />**Required**<br />**Format:** an image ID or name |

### Build logs

Build logs are the output of an image build, written while the build runs. They record each step of the build and what it printed, so a failed build can be traced to the step that failed.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Open the actions menu of the image
3. Click **Build logs**

```typescript
import { Daytona } from '@daytona/sdk'
import { ImageBuilder } from '@daytona/sdk/v2'

const daytona = new Daytona()

const image = await daytona.v2.images.build(
  ImageBuilder.fromDockerfile('FROM python:3.12-slim\nRUN pip install requests'),
  { name: 'my-built-image' },
)
await daytona.v2.images.followBuildLogs(image.id, { onLogs: (chunk) => { process.stdout.write(chunk) } })
```

| **Parameter** | **Description** |
| --- | --- |
| `imageId` | Identifies the image whose build output to read.<br />**Required**<br />**Format:** an image ID or name |
| `onLogs` | Receives the build output as text.<br />**Required** |
| `cursor` | Continues the follow after the output that a previous follow delivered.<br />**Format:** the cursor of a previous follow |
| `onEvent` | Receives every stream event, including state changes. |
| `timeoutSeconds` | Sets how many seconds the follow runs at most.<br />**Default:** no limit<br />**Value:** `0` for no limit |

##### Build logs of a sandbox

The build logs of a sandbox are the output of the image build that the sandbox is created from. A create from a build starts the sandbox only after the image is built, so the build output explains a slow or failed create.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **Build logs**

```typescript
import { Daytona } from '@daytona/sdk'
import { ImageBuilder } from '@daytona/sdk/v2'

const daytona = new Daytona()

// A sandbox has build logs when its image was built from a Dockerfile
const sandbox = await daytona.v2.createFromBuild(
  ImageBuilder.fromDockerfile('FROM python:3.12-slim\nRUN pip install requests\n'),
)

// Read the build output once
console.log(await sandbox.buildLogs())

// Stream the build output until the build finishes
await sandbox.followBuildLogs({ onLogs: (chunk) => { process.stdout.write(chunk) } })
```

| **Parameter** | **Description** |
| --- | --- |
| `onLogs` | Receives the build output as text.<br />**Required** |
| `cursor` | Continues the follow after the output that a previous follow delivered.<br />**Format:** the cursor of a previous follow |
| `onEvent` | Receives every stream event, including state changes. |
| `timeoutSeconds` | Sets how many seconds the follow runs at most.<br />**Default:** no limit<br />**Value:** `0` for no limit |

### Build status

Build status is the progress of an image build, recorded on the image itself. A build runs for some time after it starts, so a program reads the status to learn when the result can be used.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Click the image

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const image = await daytona.v2.images.get('{imageId}')
console.log(image.id, image.status, image.error)
```

| **Parameter** | **Description** |
| --- | --- |
| `imageId` | Identifies the image.<br />**Required**<br />**Format:** an image ID or name |

### List builds

List builds to see each run of the Dockerfile of an image and how it ended. A build turns a Dockerfile into the layers of an image, so an image built more than once keeps a history of its builds.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const page = await daytona.v2.images.listBuilds('{imageId}', { limit: 20 })
for (const build of page.items) {
  console.log(build.id, build.status, build.cause)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `image` | Identifies the image.<br />**Required**<br />**Format:** an image ID or name |
| `cursor` | Continues the list after the last build of a previous page.<br />**Format:** the nextCursor of a previous page |
| `limit` | Sets how many builds the page holds.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

## Permissions

Images are scoped to a project. Three permissions govern access to images, and you can grant each of them to an [organization role](./organizations.md#roles) or to an [API key](./api-keys.md).

Creating a sandbox from an image requires the permission to create sandboxes, and capturing an image of a sandbox requires the permission to write sandboxes as well as images. The [audit logs](./audit-logs.md) record image builds, captures, promotions, conversions, and deletes.

| **Permission**      | **Grants**                                        |
| ------------------- | ------------------------------------------------- |
| **`read:images`**   | List and get images, and read their builds and build logs |
| **`write:images`**  | Build, pull, capture, promote, and convert images |
| **`delete:images`** | Delete images                                     |
