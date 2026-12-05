# Registries (Go SDK)

Store credentials for private container registries and pull private images into sandboxes.

Registries are container registries that store the images sandboxes boot from, under a name and a tag. A private registry serves its images only to clients with valid credentials, so a team keeps its images private and still boots sandboxes from them.

Daytona stores a registry credential as the access a project holds to one private registry host: a username and a password or token that belong to the project, not to a person. The secret part is write-only, encrypted at rest and never shown again once stored. Without a credential for a host, the project can pull only the public images of that host.

Use registry credentials to boot sandboxes from private images. Once a credential is stored, [pull the image](./images.md#pull-images) to register it. The credential for the host in an image reference authenticates the import and later pulls of the image for Linux and GPU sandboxes. The base image of a Dockerfile build is pulled with the credential stored for its host.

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

A container registry stores images and serves them to clients that pull them by reference. A private registry asks for a username and a password or token before it serves an image.

A registry credential belongs to one registry host in the project, and every import of an image from that host authenticates with it. Its password or token is write-only: it is encrypted at rest, and reads show the host, username, and other details of the credential, never the secret.

Store a credential for each private registry host that images come from, from the dashboard or programmatically. Storing one for a host that already has a credential replaces it. The sections below list the host, kind, and other values for each provider.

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
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path<br />**Example:** `"ghcr.io"` |
| `Username` | Sets the registry username.<br />**Required**<br />**Rules:** the IAM role ARN for the ecr_role kind |
| `Kind` | Sets the authentication kind.<br />**Required**<br />**Value:** `daytona.RegistryKindBasic`, `daytona.RegistryKindGHCR`, `daytona.RegistryKindGCR`, `daytona.RegistryKindECR`, or `daytona.RegistryKindECRRole`<br />**Example:** `daytona.RegistryKindBasic` |
| `Description` | Sets the description.<br />**Default:** no description<br />**Example:** `new("CI pull credential")` |
| `Password` | Sets the password or token.<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB<br />**Rules:** required for every kind except ecr_role |

| **Field**         | **Description**                                                                                                                                    |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `host`        | Bare `host[:port]`, no scheme or path. One credential per host.                                                                                       |
| `kind`        | `basic` (default), `ghcr`, `gcr`, `ecr`, or `ecr_role`. `ghcr` requires `ghcr.io`; `gcr` requires a `gcr.io`, `*.gcr.io`, or `*-docker.pkg.dev` host; `ecr` requires an `*.dkr.ecr.<region>.amazonaws.com` host; `ecr_role` requires an `*.dkr.ecr.<region>.amazonaws.com` or `public.ecr.aws` host. |
| `username`    | Registry username.                                    |
| `password`    | Password or token, at most 64 KiB. Write-only: encrypted at rest and never returned. |
| `description` | Optional free-form note.                                                                                                                               |

### Docker Hub

Docker Hub is the registry that an image reference without a registry host points to. It serves public images to any client, and private images only to clients that sign in.

A Docker Hub credential covers every host name of Docker Hub, and image references without a registry host use it. It holds a Docker Hub username and a token. Without a stored credential, the project can pull only public images from Docker Hub.

Store a credential for Docker Hub to import private Docker Hub images into the project. Store it with the Docker Hub username, and with a Docker Hub token as the password.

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
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path<br />**Example:** `"docker.io"` |
| `Username` | Sets the registry username.<br />**Required** |
| `Kind` | Sets the authentication kind.<br />**Required**<br />**Value:** `daytona.RegistryKindBasic`, `daytona.RegistryKindGHCR`, `daytona.RegistryKindGCR`, `daytona.RegistryKindECR`, or `daytona.RegistryKindECRRole`<br />**Example:** `daytona.RegistryKindBasic` |
| `Password` | Sets the password or token.<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB<br />**Rules:** required for every kind except ecr_role |

### Google Artifact Registry

Google Artifact Registry is the container registry of Google. It serves private images to clients that present the JSON key of a Google service account.

A Google Artifact Registry credential is accepted only for a host of Google's registries, and each host holds its own credential. It holds a service account JSON key under a fixed username.

Store a credential for Google Artifact Registry to import private images. In the dashboard, choose the **Google Container Registry** kind. The JSON key of the service account is the password.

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
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path<br />**Rules:** a `gcr.io`, `*.gcr.io`, or `*-docker.pkg.dev` host with the kind `gcr`<br />**Example:** `"us-docker.pkg.dev"` |
| `Username` | Sets the registry username.<br />**Required**<br />**Value:** `"_json_key"` |
| `Kind` | Sets the authentication kind.<br />**Required**<br />**Value:** `daytona.RegistryKindBasic`, `daytona.RegistryKindGHCR`, `daytona.RegistryKindGCR`, `daytona.RegistryKindECR`, or `daytona.RegistryKindECRRole`<br />**Example:** `daytona.RegistryKindGCR` |
| `Password` | Sets the password or token.<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB<br />**Rules:** required for every kind except ecr_role |

### GitHub Container Registry

GitHub Container Registry is the container registry of GitHub, at the host ghcr.io. It serves private images only to clients that sign in with a GitHub account.

A GitHub Container Registry credential is accepted only for the registry host of GitHub, and one credential serves the whole project. It holds a GitHub username and a GitHub personal access token as the password. Images that a CI pipeline pushes there then import with it.

Store a GitHub Container Registry credential once to import private images. To replace a leaked or expired token, store a credential for ghcr.io again. In the dashboard, choose the **GitHub Container Registry** kind. The credential uses the `ghcr` kind, which requires the host `ghcr.io`.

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
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path<br />**Example:** `"ghcr.io"` |
| `Username` | Sets the registry username.<br />**Required** |
| `Kind` | Sets the authentication kind.<br />**Required**<br />**Value:** `daytona.RegistryKindBasic`, `daytona.RegistryKindGHCR`, `daytona.RegistryKindGCR`, `daytona.RegistryKindECR`, or `daytona.RegistryKindECRRole`<br />**Example:** `daytona.RegistryKindGHCR` |
| `Password` | Sets the password or token.<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB<br />**Rules:** required for every kind except ecr_role |

### Amazon ECR

Amazon ECR is the container registry of Amazon Web Services (AWS). Each AWS account has a private registry in each region, and AWS also runs a public registry.

An Amazon ECR credential covers the private registry of one AWS account in one region. It holds an AWS access key ID and its secret access key. A credential can name an IAM role instead and hold no password, and only that form also reaches the public Amazon ECR registry.

Store a credential for Amazon ECR to import its private images. The `ecr` kind takes the AWS access key ID as the username and the secret access key as the password. AWS STS checks the keys when they are stored and refuses keys that AWS rejects or that belong to an AWS account other than the host's. A failed check leaves any existing credential for the host unchanged.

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
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path<br />**Example:** `"123456789012.dkr.ecr.us-east-1.amazonaws.com"` |
| `Username` | Sets the registry username.<br />**Required** |
| `Kind` | Sets the authentication kind.<br />**Required**<br />**Value:** `daytona.RegistryKindBasic`, `daytona.RegistryKindGHCR`, `daytona.RegistryKindGCR`, `daytona.RegistryKindECR`, or `daytona.RegistryKindECRRole`<br />**Example:** `daytona.RegistryKindECR` |
| `Password` | Sets the password or token.<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB<br />**Rules:** required for every kind except ecr_role |

## Private registries

Private registries are container registries that serve their images only to clients with valid credentials. An image in one is pulled like a public one, with the registry credential sent along with the request, and without valid credentials the registry refuses the pull.

A private registry is read by the import into the project, never by a sandbox, and the import authenticates with the credential stored for the host in the image reference. Sandboxes boot from the registered [image](./images.md) that the import has produced inside the project.

Store the credential for the host as in [container registries](#container-registries), import the private image, then create sandboxes from it by name. A Linux or GPU sandbox create takes the registered image name or ID, which must be ready first. Windows and macOS sandboxes ignore stored credentials.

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
| `ref` | Sets the registry reference to pull.<br />**Required**<br />**Format:** an OCI image reference<br />**Example:** `"ghcr.io/acme/private-runtime:latest"` |
| `Name` | Sets the image name.<br />**Format:** 1 to 128 letters, digits, periods, underscores, and hyphens, not starting with a period or a reserved prefix: sbx_, vol_, fn_, img_, snap_, snap-, build-, refs, by-digest, prj-, or glb-, and not the names cache or search<br />**Example:** `"private-runtime"` |

## Operations

Operations on registry credentials act on the credentials already stored in a project. They show which registry hosts the project can authenticate against and remove access it no longer needs.

A registry credential is identified by its host, and a project holds at most one per host. Its username is readable, but its password or token is encrypted at rest and never returned. Without a credential, the project can pull only public images from the host.

Use the operations below to list the credentials of a project, get one by its host, and delete one when the project no longer imports private images from that host. To change a credential, store a new one for the same host, which replaces the old one.

### List registries

List registries to see which registry hosts have a stored credential in a project. A paginated list returns a large collection in pages, and each page continues where the previous one ended.

A list returns the registry credentials of a project one page at a time. Each entry shows the stored details of one credential, but never the password or token, which is encrypted at rest.

Use a list to check which hosts have a credential before you [pull a private image](./images.md#pull-images). To read the stored details of one host, [get the registry](#get-a-registry) instead.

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
| `Cursor` | Continues from a previous page.<br />**Example:** `registries.NextCursor` |
| `Limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

##### Iterate over all registries

Iterate over all registries to read every registry credential of a project without handling page cursors. Iteration over a paginated list reads one page after another until no page remains.

An iteration over registries walks the list page by page, fetching a page only when the previous one runs out. A reader sees one sequence of registry credentials, not pages.

Use the iterator when a script needs every registry credential of the project rather than one page of the list. To read one page at a time, [list registries](#list-registries) instead.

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

A get names the credential by its registry host and returns its kind, username, description, creation time, and last update time. The password or token is write-only: it is encrypted at rest and never returned by a get.

Use a get to check a credential's kind and username after you store it. To change a value, store one for the host again to replace it. A get reports not found even for a stored credential until the API serves this read, so [list registries](#list-registries) to find one instead.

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
| `host` | Sets the registry host.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path<br />**Example:** `"ghcr.io"` |

### Delete a registry

Delete a registry credential to stop imports from authenticating against its registry host. Deletion removes a resource permanently, together with the data stored only in it.

A registry credential is the only credential for its host in the project, so after a delete, later pulls from that host can reach only the images that the host serves publicly.

Delete a credential when the project no longer imports private images from its host. To replace a leaked or expired token, store a new credential instead. The [audit logs](./audit-logs.md) record credential deletes.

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
| `host` | Sets the registry host to delete.<br />**Required**<br />**Format:** a bare host with an optional port, without scheme or path<br />**Example:** `"ghcr.io"` |

## Permissions

Registry credentials are scoped to a project. Three permissions govern access to them, which you can grant to an [organization role](./organizations.md#roles) or to an [API key](./api-keys.md).

Pulling a private image and creating a sandbox from it also require the permissions to write images and sandboxes. The [audit logs](./audit-logs.md) record credential stores, updates, and deletes.

| **Permission**          | **Grants**                            |
| ----------------------- | ------------------------------------- |
| **`read:registries`**   | List and get registry credentials     |
| **`write:registries`**  | Store and update registry credentials |
| **`delete:registries`** | Delete registry credentials           |
