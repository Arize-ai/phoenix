# Docker (Go SDK)

Run Docker Engine inside Daytona sandboxes.

Docker is the container platform that builds images and runs containers inside a sandbox. Each sandbox gets its own Docker daemon instead of a daemon on a shared host, so the containers of one sandbox stay apart from those of every other.

Daytona runs Docker Engine inside a sandbox as a full daemon, so the sandbox builds images and runs containers as a regular Linux server does. Its containers are part of that sandbox, and they share its CPU and memory with the other processes in it.

Use Docker in a sandbox to run multi-container applications, or to let agents run containers without access to a Docker daemon on your own servers. The containers then run next to the code that uses them, inside the same sandbox.

## Contents

- [Use cases](#use-cases)
- [Start Docker](#start-docker)
- [Get Docker status](#get-docker-status)
- [Wait for Docker](#wait-for-docker)
- [Docker logs](#docker-logs)
- [Docker storage](#docker-storage)
- [Permissions](#permissions)

## Use cases

Docker is used when a sandbox already runs containers or builds container images.

- **Multi-container applications.** An application with a database, a cache, and its services runs in one sandbox. Docker Engine runs inside the sandbox as on a regular Linux server.

- **Image builds.** CI jobs and agents build container images and test them before a push.

- **Integration tests.** Tests start databases and other dependencies as containers and remove them after the run.

- **Agents that run containers.** An agent pulls and runs containers inside the sandbox, with no access to a Docker daemon on your own servers. The containers share the CPU and memory of the sandbox with the agent.

- **Prepared environments.** Images and containers pulled once are kept by a captured image or a snapshot. The next sandbox does not pull them again.

## Start Docker

Start Docker to build images and run containers inside a sandbox. Docker Engine runs as a background daemon, and Docker commands send their requests to it over a local socket.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select the image in **Source**
4. Click **Create Sandbox**

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"time"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	// Register the official Docker-in-Docker image, which ships Docker Engine
	_, err = client.Images().Pull(ctx, "docker:dind", &daytona.PullImageOptions{ // [!code highlight] [!code word:Images().Pull:1]
		BuildImageOptions: daytona.BuildImageOptions{Name: "docker-dind"}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	sandbox, err := client.Create(ctx, "docker-dind", nil) // [!code highlight] [!code word:Create:1]
	if err != nil {
		log.Fatal(err)
	}

	// Block until Docker Engine answers, up to 120 seconds
	_, err = sandbox.Docker().WaitUntilReady(ctx, &daytona.DockerWaitOptions{Timeout: 2 * time.Minute}) // [!code highlight] [!code word:Docker().WaitUntilReady:1]
	if err != nil {
		log.Fatal(err)
	}

	response, err := sandbox.Exec(ctx, "docker run --rm hello-world", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(response.Stdout)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `ref` | Sets the registry reference that Pull() registers.<br />**Required**<br />**Format:** an OCI image reference |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |
| `Name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, not the names cache or search, and unique among the image and snapshot names of the project |
| `Timeout` | Sets how long the wait for Docker lasts.<br />**Default:** `time.Minute`<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no deadline |

> **Notes:**
>
> - **Prerequisites:** The image must ship Docker Engine, because Daytona does not install it.
> - **Compatibility:** The image cannot hold files or a symbolic link at `/var/lib/docker` or `/var/lib/containerd`, because Docker storage is then not prepared.
> - **Effects:** `Pull()` returns once the image is ready. Docker starts in the background after the sandbox is running, so [wait for Docker](#wait-for-docker) before you run Docker commands.

### Start modes

A start mode is the rule that decides which program starts a service when a sandbox boots, and which program only waits for it. A container image can start Docker from its own entrypoint, or leave the start of Docker to the sandbox that runs the image.

| **Item**                  | **Value**                                                                                                 |
| ------------------------- | --------------------------------------------------------------------------------------------------------- |
| **Recognized entrypoint** | `dockerd` with any arguments.                                                                             |
| **Recognized entrypoint** | `dockerd-entrypoint.sh` with no arguments, a flag as the first argument, or `dockerd` as the first argument. |
| **Recognized entrypoint** | `docker-entrypoint.sh` with `dockerd` or `dockerd-entrypoint.sh` as the first argument.                   |
| **Daemon search path**    | `/usr/local/bin`, `/usr/bin`, `/usr/sbin`, `/bin`, and `/sbin`.                                           |
| **Sandbox `PATH`**        | Not searched for the daemon.                                                                              |

| **Value**            | **Behavior**                                                                                                                                                                                                                 |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `auto` (default) | A recognized Docker entrypoint starts Docker, and the sandbox only waits for it. Otherwise, when the image has `dockerd` in the daemon search path, the sandbox starts it as root and waits for it before the image entrypoint starts. |
| `entrypoint`     | The image entrypoint starts Docker. The sandbox only waits for the socket and never starts `dockerd` itself.                                                                                                                 |
| `off`            | The sandbox neither starts nor waits for Docker, and the state is `disabled`. The image entrypoint still runs, so a recognized Docker entrypoint still starts Docker; the state is then `unmanaged` with owner `entrypoint`. |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select the image in **Source**
4. Click **Add variable**
5. Enter `DAYTONA_DOCKER_START` as the name
6. Enter the start mode as the value
7. Click **Create Sandbox**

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

	_, err = client.Create(ctx, "docker-dind", &daytona.CreateOptions{ // [!code highlight]
		Env: map[string]string{"DAYTONA_DOCKER_START": "entrypoint"}, // [!code highlight] [!code word:DAYTONA_DOCKER_START:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Env` | Sets environment variables inside the sandbox.<br />**Format:** names of 1 to 256 letters, digits, and underscores that do not start with a digit, RLP_, or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START, and values of at most 64 KiB |
| `Env.DAYTONA_DOCKER_START` | Sets how the sandbox starts Docker.<br />**Default:** `auto`<br />**Format:** case-insensitive<br />**Value:** `auto`, `entrypoint`, or `off`, or an empty or unknown value for `auto` |
| `image` | Sets the registered image that the sandbox starts from.<br />**Default:** the platform image whose default field is true in the [image list](./images.md#list-images)<br />**Format:** an image name or ID |

> **Notes:**
>
> - **Compatibility:** The `auto` mode cannot recognize an entrypoint that starts `dockerd` another way, such as a shell command or a process supervisor. Set `entrypoint` for these images.
> - **Effects:** The sandbox reads the start mode once per boot.

## Get Docker status

Get the Docker status to learn whether Docker is ready to run commands. A service status reports where a service is in its startup and, when the service is not ready, the reason.

| **Field**                                | **Description**                                                                             |
| ---------------------------------------- | ------------------------------------------------------------------------------------------- |
| `state` (`State` in Go) | Where Docker is in its startup. See the table below. |
| `owner` (`Owner` in Go) | Who starts Docker: `daemon` (the sandbox), `entrypoint` (the image), or `none`. |
| `reason` (`Reason` in Go) | Why the state is what it is, such as a failure cause; `null`, or empty in Go, when there is nothing to add. |
| `processId` (`process_id` in Python, `ProcessID` in Go) | The process with Docker's output, or `null`, or empty in Go. |

| **State**             | **Meaning**                                                                                                                                                              |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **`ready`**           | The Docker socket answers. Docker commands work.                                                                                                                         |
| **`starting`**        | Docker is being started or waited for.                                                                                                                                   |
| **`deferred`**        | Docker startup has not run yet in this boot (reason `gate-closed`), or it is skipped for the whole boot (reason `function-ready-template`).                              |
| **`failed`**          | Docker did not come up (start failure, early exit, or the 30-second timeout), or it exited later (reason `exited`). The sandbox stays usable.                             |
| **`not_present`**     | The image has no `dockerd`. The reason is `cli-only` when the image has only the `docker` CLI.                                                                           |
| **`disabled`**        | `DAYTONA_DOCKER_START` is `off`.                                                                                                                                         |
| **`unmanaged`**       | `DOCKER_HOST` points to a non-local engine, or `DAYTONA_DOCKER_START` is `off` and a recognized Docker entrypoint starts Docker. The sandbox does not check that engine. |
| **`unsupported`**     | Docker storage could not be prepared, for example because the image ships a non-empty `/var/lib/docker`, or the sandbox type has no Docker support.                    |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Read **Engine** under **Docker**

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	sandbox, err := client.Create(ctx, "docker-dind", nil)
	if err != nil {
		log.Fatal(err)
	}

	status, err := sandbox.Docker().Status(ctx) // [!code highlight] [!code word:Docker().Status:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(status.State, status.Owner, status.Reason, status.ProcessID)
}
```

> **Notes:**
>
> - **Effects:** The request returns at once and never starts or restarts Docker. A `ready` state carries a reason when the default user of the sandbox cannot open the Docker socket.

## Wait for Docker

Wait for Docker to block until it is ready to accept commands. A program that depends on a service checks the service until it answers, or gives up after a time limit.

**main.go:**

```go
package main

import (
	"context"
	"errors"
	"fmt"
	"log"
	"time"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "docker-dind", nil)
	if err != nil {
		log.Fatal(err)
	}

	_, err = sandbox.Docker().WaitUntilReady(ctx, &daytona.DockerWaitOptions{Timeout: 2 * time.Minute}) // [!code highlight] [!code word:Docker().WaitUntilReady:1]
	var notReady *daytona.DockerNotReadyError
	var timeout *daytona.DockerWaitTimeoutError
	switch {
	case errors.As(err, &notReady):
		fmt.Println("Docker cannot start:", notReady.Status.State, notReady.Status.Reason)
	case errors.As(err, &timeout):
		fmt.Println("Docker is still starting:", timeout.Status)
	case err != nil:
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Timeout` | Sets how long the wait lasts.<br />**Default:** `time.Minute`<br />**Format:** a time.Duration<br />**Value:** `daytona.WaitForever` for no deadline |

> **Notes:**
>
> - **Effects:** The wait ends at once when Docker is `failed`, `not_present`, `disabled`, `unmanaged`, or `unsupported`, because these states do not become `ready` in the current boot. Docker deferred with reason `function-ready-template` stays deferred for the whole boot, so the wait runs until its timeout.
> - **Recovery:** If Docker is `failed`, read the [Docker logs](#docker-logs) to find the cause.

## Docker logs

Docker logs are the output that the Docker daemon writes while it starts and runs, including the errors that stop it from starting or that make it exit later. A daemon runs in the background with no terminal, so its logs are the main record of what it did and why it failed.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Click **View Docker logs**

**main.go:**

```go
package main

import (
	"context"
	"fmt"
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

	sandbox, err := client.Create(ctx, "docker-dind", nil)
	if err != nil {
		log.Fatal(err)
	}

	status, err := sandbox.Docker().Status(ctx) // [!code highlight] [!code word:Docker().Status:1]
	if err != nil {
		log.Fatal(err)
	}
	if status.ProcessID != "" {
		handle, err := sandbox.Process().Connect(status.ProcessID) // [!code highlight] [!code word:Process().Connect:1]
		if err != nil {
			log.Fatal(err)
		}
		page, err := handle.LogPage(ctx, nil) // [!code highlight] [!code word:LogPage:1]
		if err != nil {
			log.Fatal(err)
		}
		for _, frame := range page.Items {
			fmt.Printf("[%s]: %s\n", frame.Channel, frame.Data)
		}
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `id` | Sets the process whose logs to read.<br />**Required**<br />**Format:** a process ID or alias |

> **Notes:**
>
> - **Effects:** When the Docker status owner is `entrypoint`, the process ID names the image entrypoint, so the logs hold its output as well as Docker's.

## Docker storage

Docker storage is the directory tree where Docker keeps image layers, containers, and volumes. Rootful Docker keeps it at standard paths on the disk of the machine it runs on.

The Docker storage of a sandbox is the part of its disk that holds its Docker data. Images and containers take space on the same disk as the other files of the sandbox.

Plan the disk of a sandbox for its Docker data as well as its other files. To learn how disk is sized, see [storage](./linux-sandboxes/storage.md). Builds and containers then have room to run without crowding out the rest of the sandbox.

| **Path**                  | **Contents**                                                    |
| ------------------------- | --------------------------------------------------------------- |
| **`/var/lib/docker`**     | Docker's image layers, containers, and local volumes.           |
| **`/var/lib/containerd`** | containerd's image content, used by Docker Engine 29 and later. |

### Persistence

Persistence is whether data outlives the process that wrote it. Data held in memory ends with its process, while data written to disk stays until something deletes it or the disk is lost.

The Docker data of a sandbox is part of its disk, so it follows the [persistence](./persistence.md) of the sandbox. Images, containers, and Docker volumes are files on that disk, like the other files of the sandbox.

Start new sandboxes from a captured image or a snapshot to have Docker data in place. The next sandbox then starts with its images already pulled and its containers already created.

| **Operation**                 | **Docker data**                                                                                                                                                                      |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Images and snapshots**      | Each sandbox created from a [captured image](./images.md#capture-images) or a [snapshot](./snapshots.md#create-sandboxes-from-snapshots) gets its own copy of the source's Docker images, containers, and volumes, and can create new ones. A captured image boots as a reboot, so running containers come back stopped and follow their restart policy, while a snapshot resumes them intact. |

## Permissions

Docker access runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                      |
| --------------------- | ----------------------------------------------- |
| **`write:sandboxes`** | Start Docker, get its status, and read its logs |
