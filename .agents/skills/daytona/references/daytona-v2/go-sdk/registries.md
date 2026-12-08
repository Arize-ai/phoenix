# Registries (Go SDK)

Store credentials for private container registries and pull private images into sandboxes.

Registries are container registries that store the images sandboxes boot from, under a name and a tag. A private registry keeps its images out of public view, so a team can boot sandboxes from images that only clients with its credentials can pull.

Daytona stores a registry credential as the access of a project to one private registry host, with a username and a secret that belong to the project. The credential opens the private images of that host to the project, which otherwise reaches only its public images. Its secret is never shown again after it is stored.

Use registry credentials to boot sandboxes from private images. Once a credential is stored, [pull the image](./images.md#pull-images) to register it. A Dockerfile build also pulls its base image with the credential stored for the host of that image.

## Contents

- [Use cases](#use-cases)
- [Container registries](#container-registries)
- [Private registries](#private-registries)
- [Operations](#operations)
- [Permissions](#permissions)

## Use cases

Registry credentials are used when the images that sandboxes boot from are not public.

- **Private application images.** Images that a CI pipeline builds and pushes to a private registry are imported and boot in sandboxes. The import authenticates with the credential stored for the host in the image reference. No opt-in is needed on individual requests.

- **Images in a cloud provider's registry.** Images stored in Amazon ECR or Google Artifact Registry are pulled with that provider's access keys, such as an AWS access key or a service account JSON key. For Amazon ECR, Daytona checks the keys with AWS STS when you store them. It refuses keys that AWS rejects or that belong to another account.

- **Self-hosted registries.** Any registry that accepts HTTP Basic authentication works with a `basic` credential for its host. The host is a bare `host[:port]`, with no scheme or path. Without a stored credential, the project can pull only public images from the host.

- **Credential rotation.** A leaked or expired token is replaced in place, and the next pull uses the new one with no change to images or sandboxes. To rotate, store a credential for the same host again with the new password or token. The API replaces the whole credential on each request, so an omitted kind resets to `basic`.

- **Team access without shared tokens.** A credential is stored once per host for the whole project, and its token is encrypted and never returned. Team members import private images without holding the token. Reads return only the host, kind, username, description, creation time, and last update time.

## Container registries

Container registries are servers that store images and serve them to clients. A client pulls an image by its reference, which names the registry host and the image.

1. Go to [Daytona Registries ↗](https://app.daytona.com/dashboard/registries)
2. Click **Add Registry**
3. Enter the host in **Host**
4. Select the kind in **Kind**
5. Enter the username in **Username**
6. Enter the password or token in **Password / Token**
7. Enter the description in **Description**
8. Click **Add**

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

	_, err = client.Registries().Set(ctx, "YOUR_REGISTRY_HOST", &daytona.SetRegistryOptions{
		Username:    "YOUR_REGISTRY_USERNAME",
		Kind:        daytona.RegistryKindBasic,
		Password:    "YOUR_REGISTRY_PASSWORD",
		Description: new("CI pull credential"),
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path |
| `Username` | Sets the registry username.<br />**Required** |
| `Kind` | Sets the authentication kind.<br />**Required**<br />**Value:** `daytona.RegistryKindBasic`, `daytona.RegistryKindGHCR`, `daytona.RegistryKindGCR`, `daytona.RegistryKindECR`, or `daytona.RegistryKindECRRole` |
| `Description` | Sets the description.<br />**Default:** no description |
| `Password` | Sets the password or token.<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB |

| **Field**         | **Description**                                                                                                                                    |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `host`        | Bare `host[:port]`, no scheme or path. One credential per host.                                                                                       |
| `kind`        | `basic` (default), `ghcr`, `gcr`, `ecr`, or `ecr_role`. `ghcr` requires `ghcr.io`; `gcr` requires a `gcr.io`, `*.gcr.io`, or `*-docker.pkg.dev` host; `ecr` requires an `*.dkr.ecr.<region>.amazonaws.com` host; `ecr_role` requires an `*.dkr.ecr.<region>.amazonaws.com` or `public.ecr.aws` host. |
| `username`    | Registry username.                                    |
| `password`    | Password or token, at most 64 KiB. Write-only: encrypted at rest and never returned. |
| `description` | Optional free-form note.                                                                                                                               |

### Docker Hub

Docker Hub is the registry that an image reference without a registry host points to. It serves public images to any client, and private images only to clients that sign in.

1. Go to [Daytona Registries ↗](https://app.daytona.com/dashboard/registries)
2. Click **Add Registry**
3. Enter `docker.io` in **Host**
4. Select **Basic (username + password)** in **Kind**
5. Enter the Docker Hub username in **Username**
6. Enter the token in **Password / Token**
7. Click **Add**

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

	_, err = client.Registries().Set(ctx, "docker.io", &daytona.SetRegistryOptions{
		Username: "YOUR_DOCKERHUB_USERNAME",
		Kind:     daytona.RegistryKindBasic,
		Password: "YOUR_DOCKERHUB_TOKEN",
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path |
| `Username` | Sets the registry username.<br />**Required** |
| `Kind` | Sets the authentication kind.<br />**Required**<br />**Value:** `daytona.RegistryKindBasic`, `daytona.RegistryKindGHCR`, `daytona.RegistryKindGCR`, `daytona.RegistryKindECR`, or `daytona.RegistryKindECRRole` |
| `Password` | Sets the password or token.<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB |

### Google Artifact Registry

Google Artifact Registry is the container registry of Google. It serves private images to clients that present the JSON key of a Google service account.

1. Go to [Daytona Registries ↗](https://app.daytona.com/dashboard/registries)
2. Click **Add Registry**
3. Enter the registry host in **Host**
4. Select **Google Container Registry** in **Kind**
5. Enter `_json_key` in **Username**
6. Enter the service account JSON key in **Password / Token**
7. Click **Add**

**main.go:**

```go
package main

import (
	"context"
	"log"
	"os"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	// The password is the service account JSON key
	key, err := os.ReadFile("service-account-key.json")
	if err != nil {
		log.Fatal(err)
	}

	_, err = client.Registries().Set(ctx, "us-docker.pkg.dev", &daytona.SetRegistryOptions{
		Username: "_json_key",
		Kind:     daytona.RegistryKindGCR,
		Password: string(key),
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path |
| `Username` | Sets the registry username.<br />**Required**<br />**Value:** `"_json_key"` |
| `Kind` | Sets the authentication kind.<br />**Required**<br />**Value:** `daytona.RegistryKindBasic`, `daytona.RegistryKindGHCR`, `daytona.RegistryKindGCR`, `daytona.RegistryKindECR`, or `daytona.RegistryKindECRRole` |
| `Password` | Sets the password or token.<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB |

### GitHub Container Registry

GitHub Container Registry is the container registry of GitHub, at the host ghcr.io. It serves private images only to clients that sign in with a GitHub account.

1. Go to [Daytona Registries ↗](https://app.daytona.com/dashboard/registries)
2. Click **Add Registry**
3. Enter `ghcr.io` in **Host**
4. Select **GitHub Container Registry** in **Kind**
5. Enter the GitHub username in **Username**
6. Enter the personal access token in **Password / Token**
7. Click **Add**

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

	_, err = client.Registries().Set(ctx, "ghcr.io", &daytona.SetRegistryOptions{
		Username: "YOUR_GITHUB_USERNAME",
		Kind:     daytona.RegistryKindGHCR,
		Password: "YOUR_GITHUB_PAT",
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path |
| `Username` | Sets the registry username.<br />**Required** |
| `Kind` | Sets the authentication kind.<br />**Required**<br />**Value:** `daytona.RegistryKindBasic`, `daytona.RegistryKindGHCR`, `daytona.RegistryKindGCR`, `daytona.RegistryKindECR`, or `daytona.RegistryKindECRRole` |
| `Password` | Sets the password or token.<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB |

### Amazon ECR

Amazon ECR is the container registry of Amazon Web Services (AWS). Each AWS account has a private registry in each region, and AWS also runs a public registry.

1. Go to [Daytona Registries ↗](https://app.daytona.com/dashboard/registries)
2. Click **Add Registry**
3. Enter the registry host in **Host**
4. Select **Amazon ECR (access keys)** in **Kind**
5. Enter the AWS access key ID in **Username**
6. Enter the secret access key in **Password / Token**
7. Click **Add**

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

	_, err = client.Registries().Set(ctx, "AWS_ACCOUNT_ID.dkr.ecr.AWS_REGION.amazonaws.com", &daytona.SetRegistryOptions{
		Username: "YOUR_AWS_ACCESS_KEY_ID",
		Kind:     daytona.RegistryKindECR,
		Password: "YOUR_AWS_SECRET_ACCESS_KEY",
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path |
| `Username` | Sets the registry username.<br />**Required** |
| `Kind` | Sets the authentication kind.<br />**Required**<br />**Value:** `daytona.RegistryKindBasic`, `daytona.RegistryKindGHCR`, `daytona.RegistryKindGCR`, `daytona.RegistryKindECR`, or `daytona.RegistryKindECRRole` |
| `Password` | Sets the password or token.<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB |

## Private registries

Private registries are container registries that serve their images only to clients with valid credentials. An image in one is pulled like a public one, with the registry credential sent along with the request, and without valid credentials the registry refuses the pull.

1. Go to [Daytona Images ↗](https://app.daytona.com/dashboard/images)
2. Click **Create Image**
3. Enter the name in **Image Name**
4. Enter the image reference in **Registry Reference**
5. Click **Create**
6. Wait until the image shows **Ready**
7. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
8. Click **Create**
9. Select the image in **Source**
10. Click **Create Sandbox**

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

	// The pull authenticates with the credential stored for ghcr.io and waits until
	// the image is ready; a failed import returns ImageBuildFailedError
	_, err = client.Images().Pull(ctx, "ghcr.io/acme/private-runtime:latest", &daytona.PullImageOptions{
		BuildImageOptions: daytona.BuildImageOptions{Name: "private-runtime"},
	})
	if err != nil {
		log.Fatal(err)
	}

	_, err = client.Create(ctx, "private-runtime", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `ref` | Sets the registry reference to pull.<br />**Required**<br />**Format:** an OCI image reference |
| `Name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the names cache or search |

## Operations

Operations on registry credentials act on the credentials already stored in a project. They show which registry hosts the project can authenticate against and remove access it no longer needs.

### List registries

List registries to see which registry hosts have a stored credential in a project. A paginated list returns a large collection in pages, and each page continues where the previous one ended.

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

	registries, err := client.Registries().List(ctx, nil)
	if err != nil {
		log.Fatal(err)
	}
	for _, registry := range registries.Items {
		fmt.Println(registry.Host, registry.Kind)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Cursor` | Continues from a previous page. |
| `Limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

##### Iterate over all registries

Iterate over all registries to read every registry credential of a project without handling page cursors. Iteration over a paginated list reads one page after another until no page remains.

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

	for registry, err := range client.Registries().ListAll(ctx, nil) {
		if err != nil {
			log.Fatal(err)
		}
		fmt.Println(registry.Host, registry.Kind)
	}
}
```

### Get a registry

Get a registry credential to read the stored values for one registry host. A get reads one resource by its identifier and changes nothing on the server.

1. Go to [Daytona Registries ↗](https://app.daytona.com/dashboard/registries)
2. Click the registry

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

	registry, err := client.Registries().Get(ctx, "ghcr.io")
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(registry.Kind, registry.Username)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path |

### Delete a registry

Delete a registry credential to stop imports from authenticating against its registry host. Deletion removes a resource permanently, together with the data stored only in it.

1. Go to [Daytona Registries ↗](https://app.daytona.com/dashboard/registries)
2. Open the actions menu of the registry
3. Click **Delete**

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

	err = client.Registries().Delete(ctx, "ghcr.io")
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `host` | Sets the registry host to delete.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path |

## Permissions

Registry credentials are scoped to a project. Three permissions govern access to them, which you can grant to an [organization role](./organizations.md#roles) or to an [API key](./api-keys.md).

Pulling a private image and creating a sandbox from it also require the permissions to write images and sandboxes. The [audit logs](./audit-logs.md) record credential stores, updates, and deletes.

| **Permission**          | **Grants**                            |
| ----------------------- | ------------------------------------- |
| **`read:registries`**   | List and get registry credentials     |
| **`write:registries`**  | Store and update registry credentials |
| **`delete:registries`** | Delete registry credentials           |
