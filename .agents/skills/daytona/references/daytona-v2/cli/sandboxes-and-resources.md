# Sandboxes and resources

Reference for the daytona cpu-type, image, mac-model, region, reservation, sandbox, snapshot, and volume commands.

## Contents

- [Commands](#commands)
- [daytona cpu-type](#daytona-cpu-type)
- [daytona image](#daytona-image)
- [daytona mac-model](#daytona-mac-model)
- [daytona region](#daytona-region)
- [daytona reservation](#daytona-reservation)
- [daytona sandbox](#daytona-sandbox)
- [daytona snapshot](#daytona-snapshot)
- [daytona volume](#daytona-volume)

## Commands

This page documents the following commands. Global flags that apply to every command are listed under [`daytona`](./README.md#daytona).

| Command | Description |
| :------ | :---------- |
| [`daytona cpu-type`](#daytona-cpu-type) | Inspect the CPU type catalog |
| [`daytona image`](#daytona-image) | Manage images |
| [`daytona mac-model`](#daytona-mac-model) | Inspect the Mac model catalog |
| [`daytona region`](#daytona-region) | Inspect regions |
| [`daytona reservation`](#daytona-reservation) | Reserve dedicated Macs for macOS sandboxes |
| [`daytona sandbox`](#daytona-sandbox) | Create and operate sandboxes |
| [`daytona snapshot`](#daytona-snapshot) | Manage snapshots |
| [`daytona volume`](#daytona-volume) | Manage volumes |

## daytona cpu-type

Inspect the CPU type catalog

```shell
daytona cpu-type
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona cpu-type list`](#daytona-cpu-type-list) | List CPU types |

### daytona cpu-type list

List CPU types

List CPU types from the CPU catalog.

With --region, also show which types are available in that region:
AVAILABLE is "exact" when the requested type is available, "fallback" when a
higher tier of the same architecture serves it, and "-" when nothing does.

Under the table, each covered region's default architecture and type for a create
that names no CPU type; JSON and YAML carry the catalog's regions and arches next to items.

```shell
daytona cpu-type list [flags]
```

__Examples__

```shell
daytona cpu-type list
daytona cpu-type list --region region-a
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--region` |  | `REGION` |  | region slug: show availability from GET /cpu-catalog |

## daytona image

Manage images

```shell
daytona image
```

__Examples__

```shell
daytona image create my-base --ref python:3.12
daytona image list --all
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona image build`](#daytona-image-build) | Build an image from a Dockerfile context |
| [`daytona image builds`](#daytona-image-builds) | List an image's builds |
| [`daytona image capture`](#daytona-image-capture) | Capture a sandbox filesystem as an image |
| [`daytona image create`](#daytona-image-create) | Import an image from a registry ref |
| [`daytona image delete`](#daytona-image-delete) | Delete an image |
| [`daytona image get`](#daytona-image-get) | Get one image |
| [`daytona image list`](#daytona-image-list) | List images |
| [`daytona image logs`](#daytona-image-logs) | Read image build logs |
| [`daytona image promote`](#daytona-image-promote) | Name an anonymous image, making it permanent |

### daytona image build

Build an image from a Dockerfile context

Build an image from a Dockerfile context: a directory, or a tar file uploaded as is.
A directory is uploaded without what its ignore file excludes, with Docker's rules: \<Dockerfile\>.dockerignore
next to the Dockerfile when it exists, else .dockerignore at the context root. The Dockerfile and the
ignore file are always sent. The 1 GiB context limit counts what is uploaded.
A name may not start with a resource id prefix (img_, snap_, sbx_, vol_, fn_): 400 IMAGE_NAME_RESERVED.

```shell
daytona image build <name> [flags]
```

__Examples__

```shell
daytona image build my-base --dockerfile Dockerfile --context .
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--context` |  | `string` |  | path to the build context tar or directory |
| `--create-timeout` |  | `DURATION` |  | how long the build may wait for a builder (Go duration; max = the deployment's maximum); server default one day, capped by the deployment. When it passes the image ends failed with queue_timed_out (exit code 8); once a builder starts, the build's own limits apply |
| `--dockerfile` |  | `string` |  | path to the Dockerfile inside the context (default Dockerfile) |
| `--file` | `-f` | `PATH` |  | JSON object \{"name", "region_id", "cpu_arch", "dockerfile", "context"\} (strings) from a file (or - for stdin); explicit flags override its fields |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--region` |  | `REGION` |  | region to build the image in (default: the project's, then the organization's, then the platform's) |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona image builds

List an image's builds

List an image's builds by its img_… id or its name, newest first (GET /images/\{id\}/builds).
Each build is one run of the image's Dockerfile on a dedicated builder; an image that was not built from a Dockerfile has no builds.
CAUSE says who caused a failed build: build_command, build_deadline or image_too_large (the Dockerfile or the image), or platform (not charged); CHARGE is where the build's charge stands.

```shell
daytona image builds <id-or-name> [flags]
```

__Examples__

```shell
daytona image builds my-app
daytona image builds img_123 --all -o json
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona image capture

Capture a sandbox filesystem as an image

Capture only a sandbox disk as an image. For memory capture, use `daytona snapshot create`.
A macOS sandbox must be persistent and stopped; the capture answers DISK_NOT_READY while its disk is not ready yet (retry later).
A Linux or Windows sandbox still starting, or a macOS sandbox still stopping, is retried for up to 30 seconds before capture is accepted.
Requires write:images and write:sandboxes.
A name may not start with a resource id prefix (img_, snap_, sbx_, vol_, fn_): 400 IMAGE_NAME_RESERVED.
A --name that already exists answers 409 IMAGE_NAME_TAKEN.

```shell
daytona image capture <sandbox> [flags]
```

__Examples__

```shell
daytona image capture <sandbox> --name saved-image
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--idle-expiry` |  | `DURATION` |  | idle retention of an anonymous image (Go duration in whole seconds, or max): it is deleted once that long passes without a sandbox created from it; omitted or max uses the longest the platform allows (7 days by default). Not with a name: a named image is permanent |
| `--name` |  | `string` |  | image name (omitted: an anonymous image, kept for --idle-expiry) |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona image create

Import an image from a registry ref

A name may not start with a resource id prefix (img_, snap_, sbx_, vol_, fn_): 400 IMAGE_NAME_RESERVED.
A name that already exists for different content or import options (ref, region, CPU architecture) answers
409 IMAGE_NAME_TAKEN and changes nothing; repeating an identical import returns the existing image.
Without a name (here or in --file) the image is anonymous: it is kept for --idle-expiry after its last use
(omitted, the longest the platform allows: 7 days by default);
`daytona image promote` names it and makes it permanent.

```shell
daytona image create [name] [flags]
```

__Examples__

```shell
daytona image create my-base --ref python:3.12
daytona image create --ref python:3.12 --idle-expiry 24h
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--create-timeout` |  | `DURATION` |  | how long the build may wait for a builder (Go duration; max = the deployment's maximum); server default one day, capped by the deployment. When it passes the image ends failed with queue_timed_out (exit code 8); once a builder starts, the build's own limits apply |
| `--file` | `-f` | `PATH` |  | JSON request body from a file (or - for stdin); explicit flags override its fields |
| `--idle-expiry` |  | `DURATION` |  | idle retention of an anonymous image (Go duration in whole seconds, or max): it is deleted once that long passes without a sandbox created from it; omitted or max uses the longest the platform allows (7 days by default). Not with a name: a named image is permanent |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--ref` |  | `string` |  | registry ref to import |
| `--region` |  | `REGION` |  | region to create the image in (default: the project's, then the organization's, then the platform's) |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona image delete

Delete an image

Delete an image by id or name; the acknowledgement repeats the reference as given.
A 409 SANDBOX_TRANSITION_IN_PROGRESS (the only sandboxes still using it are being deleted) is retried for up to 30 seconds; a plain 409 CONFLICT fails at once.

```shell
daytona image delete <id-or-name>
```

__Examples__

```shell
daytona image delete <id-or-name> --yes
```

### daytona image get

Get one image

Get one image by its img_… id or its name. The name search is reserved for the search route: read an image named search by its id.

```shell
daytona image get <id-or-name>
```

__Examples__

```shell
daytona image get img_123
daytona image get py312
```

### daytona image list

List images

--platform true lists the platform images every project can boot; --platform any adds them to the project's own.

```shell
daytona image list [flags]
```

__Examples__

```shell
daytona image list --limit 20
daytona image list --platform true
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--anonymous` |  | `string` |  | true lists only anonymous images, false only named ones (the default) |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |
| `--name` |  | `string` |  | filter by exact image name (an explicit empty name is sent as name=, as the Python and TypeScript SDKs send it) |
| `--platform` |  | `string` |  | platform images: true (only platform images)\|false (only the project's, the default)\|any (both) |
| `--region` |  | `REGION` |  | list only the images available in this region or a region inside it (region_id or region_ids; default: every region); a page can then hold fewer than --limit items |
| `--sandbox` |  | `string` |  | filter captures by source sandbox id |

### daytona image logs

Read image build logs

Read image build logs by name or id. With --follow, table output streams the log text as it arrives;
-o json streams NDJSON, one \{"data": "..."\} object per chunk; -o yaml is not supported.

```shell
daytona image logs <id-or-name> [flags]
```

__Examples__

```shell
daytona image logs <id-or-name> --follow
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--follow` |  | `bool` |  | follow until the build finishes |
| `--timeout` |  | `DURATION` | `10m` | with --follow, how long to follow the log (Go duration); the build keeps running after it |

### daytona image promote

Name an anonymous image, making it permanent

Name an anonymous image, making it permanent (PATCH /images/\{id\}).
Promotion only: an image that already has a name answers 409 — renaming a named image is not offered.
A name may not start with a resource id prefix (img_, snap_, sbx_, vol_, fn_): 400 IMAGE_NAME_RESERVED.
A name that already exists answers 409 IMAGE_NAME_TAKEN.

```shell
daytona image promote <image> <name>
```

__Examples__

```shell
daytona image promote img_abc123 saved-image
```

## daytona mac-model

Inspect the Mac model catalog

```shell
daytona mac-model
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona mac-model list`](#daytona-mac-model-list) | List registered Mac models |

### daytona mac-model list

List registered Mac models

Find regions with daytona region list (GET /regions).
With --region, also show availability and prices per model and the maximum reservation periods per request.

```shell
daytona mac-model list [flags]
```

__Examples__

```shell
daytona mac-model list
daytona mac-model list --region '<region>'
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--region` |  | `REGION` |  | region slug: also show availability, prices and the reservation period limit |

## daytona region

Inspect regions

```shell
daytona region
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona region list`](#daytona-region-list) | List regions |

### daytona region list

List regions

List your regions, indenting each region under its parent.
Columns are NAME, ID, PRICE MULTIPLIER and AVAILABLE.
When the project or organization sets a default region, a create that names no region goes there and the table marks it (default); otherwise such a create is placed in a region that accepts automatic placement and no row is marked. JSON and YAML carry default_region_id (null when that region is not listed) and default_region_pinned (whether creates that name no region go to it).
AVAILABLE says whether a create can name the region; a create can still fail for lack of capacity.
PRICE MULTIPLIER is the region's rate relative to the base price. It needs a login with read:billing in the selected organization, and shows - otherwise (null in JSON and YAML).

```shell
daytona region list
```

__Examples__

```shell
daytona region list
```

## daytona reservation

Reserve dedicated Macs for macOS sandboxes

A reservation is one physical Mac of a named model, paid per 24-hour period. Set sandbox sizes when creating each sandbox.
Find regions with daytona region list (GET /regions), and models and prices with daytona mac-model list --region '\<region\>'.

```shell
daytona reservation
```

__Examples__

```shell
daytona mac-model list
daytona reservation create --region '<region>' --model '<model>' --idempotency-key nightly-mac
daytona reservation create --region '<region>' --count 3
daytona reservation get RESERVATION_ID
daytona reservation list
daytona reservation renew RESERVATION_ID
daytona reservation update RESERVATION_ID --auto-renew=false
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona reservation create`](#daytona-reservation-create) | Reserve a Mac |
| [`daytona reservation get`](#daytona-reservation-get) | Get one Mac reservation |
| [`daytona reservation list`](#daytona-reservation-list) | List Mac reservations |
| [`daytona reservation renew`](#daytona-reservation-renew) | Charge and renew a Mac reservation |
| [`daytona reservation update`](#daytona-reservation-update) | Change a Mac reservation's renewal settings |

### daytona reservation create

Reserve a Mac

Reserve a Mac of one model in a region (POST /reservations). The SDK twin is reservations.create(…).
Find regions with daytona region list (GET /regions), and models and prices with daytona mac-model list --region '\<region\>'.
With --count, reserve several Macs of one model in one request (POST /reservations/bulk). The SDK twin is reservations.createBulk(…).
Without --model the region's default model is reserved; an unavailable model is never upgraded to another one.
--term-days buys one term per Mac instead of periods, 1 (24 hours) or 30 (30 days), as priced by mac-model list --region; automatic renewal then adds one term of the same length.
Without --idempotency-key the CLI sends a fresh key; pass your own to retry without buying a second Mac.
Purchases require confirmation; use --yes to consent without a prompt. --dry-run reserves nothing and needs no confirmation.

```shell
daytona reservation create [flags]
```

__Examples__

```shell
daytona reservation create --region '<region>' --model '<model>' --idempotency-key nightly-mac
daytona reservation create --region '<region>' --model '<model>' --count 3 --idempotency-key nightly-macs
daytona reservation create --region '<region>' --count 5 --min-count 2
daytona reservation create --region '<region>' --model '<model>' --count 3 --dry-run
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--auto-renew` |  | `bool` |  | renew while a sandbox is active |
| `--auto-renew-when-empty` |  | `bool` |  | with auto-renew on, also renew when no sandbox uses the Mac |
| `--count` |  | `N` |  | how many Macs to reserve, 1 to 100 (calls POST /reservations/bulk; default: one Mac through POST /reservations) |
| `--dry-run` |  | `bool` |  | print the price and the free Macs from GET /mac-catalog and reserve nothing |
| `--file` | `-f` | `PATH` |  | JSON request body from a file (or - for stdin); explicit flags override its fields |
| `--idempotency-key` |  | `KEY` |  | a retry with the same key returns the first reservation instead of buying another (default: a fresh key per invocation) |
| `--min-count` |  | `M` |  | the fewest Macs to accept when fewer than --count are free or fit under the organization's Mac reservation limit (default: --count, all or nothing) |
| `--model` |  | `MODEL` |  | Mac model slug from mac-model list (default: the region's default model; no upgrade) |
| `--periods` |  | `N` | `1` | how many periods to buy per Mac, up to the region's limit (default: one) |
| `--region` |  | `REGION` |  | region whose Macs to reserve (required unless region_id is in --file) |
| `--term-days` |  | `DAYS` |  | buy one term per Mac instead of periods: 1 (24 hours) or 30 (30 days) |

### daytona reservation get

Get one Mac reservation

Get one Mac reservation (GET /reservations/\{id\}).

```shell
daytona reservation get ID
```

__Examples__

```shell
daytona reservation get RESERVATION_ID
```

### daytona reservation list

List Mac reservations

List a page of the organization's Mac reservations (GET /reservations).

```shell
daytona reservation list [flags]
```

__Examples__

```shell
daytona reservation list --limit 25
daytona reservation list --all
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona reservation renew

Charge and renew a Mac reservation

Add paid periods to an active reservation (POST /reservations/\{id\}/renew). Without --periods, add one period.
Asks for confirmation at a terminal; off a terminal pass --yes (or set DAYTONA_YES=1).
Without --idempotency-key the CLI sends a fresh key; retry with the same key and period count to avoid paying twice.

```shell
daytona reservation renew ID [flags]
```

__Examples__

```shell
daytona reservation renew RESERVATION_ID --idempotency-key renew-RESERVATION_ID-2 --yes
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--idempotency-key` |  | `KEY` |  | retry with the same key and period count to avoid paying twice (default: a fresh key per invocation) |
| `--periods` |  | `N` | `1` | how many periods to add, up to the region's limit (default: one) |

### daytona reservation update

Change a Mac reservation's renewal settings

Change one or both renewal settings (PATCH /reservations/\{id\}). Omitted settings stay unchanged. Auto-renew adds a period near period_end while a sandbox is in use or paused on the reservation. With --auto-renew-when-empty, it can also renew when no sandbox uses the Mac. With auto-renew off, the reservation ends at period_end, and its paused sandboxes are stopped with their disks before then.
Enabling either setting can commit future charges: asks for confirmation at a terminal; off a terminal pass --yes (or set DAYTONA_YES=1). Disabling either setting needs no confirmation.

```shell
daytona reservation update ID [flags]
```

__Examples__

```shell
daytona reservation update RESERVATION_ID --auto-renew=false
daytona reservation update RESERVATION_ID --auto-renew=true
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--auto-renew` |  | `bool` |  | renew near period_end; false lets the reservation end at period_end |
| `--auto-renew-when-empty` |  | `bool` |  | with auto-renew on, also renew when no sandbox uses the Mac |

## daytona sandbox

Create and operate sandboxes

Create sandboxes, inspect their lifecycle, and run commands inside them.

```shell
daytona sandbox
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona sandbox access-token`](#daytona-sandbox-access-token) | Mint a scoped, short-lived access token for one sandbox |
| [`daytona sandbox cp`](#daytona-sandbox-cp) | Copy files to or from a sandbox |
| [`daytona sandbox create`](#daytona-sandbox-create) | Create a sandbox from an image |
| [`daytona sandbox create-from-snapshot`](#daytona-sandbox-create-from-snapshot) | Create a sandbox from a snapshot |
| [`daytona sandbox create-gpu`](#daytona-sandbox-create-gpu) | Create a GPU sandbox from an image |
| [`daytona sandbox create-macos`](#daytona-sandbox-create-macos) | Create a macOS sandbox on a reserved Mac |
| [`daytona sandbox delete`](#daytona-sandbox-delete) | Delete a sandbox |
| [`daytona sandbox docker`](#daytona-sandbox-docker) | Inspect Docker Engine inside a sandbox |
| [`daytona sandbox exec`](#daytona-sandbox-exec) | Run a command inside a sandbox |
| [`daytona sandbox fork`](#daytona-sandbox-fork) | Fork a sandbox |
| [`daytona sandbox get`](#daytona-sandbox-get) | Get one sandbox |
| [`daytona sandbox list`](#daytona-sandbox-list) | List sandboxes |
| [`daytona sandbox logs`](#daytona-sandbox-logs) | Read sandbox logs |
| [`daytona sandbox network-policy`](#daytona-sandbox-network-policy) | Read, replace and reset a sandbox's egress network policy |
| [`daytona sandbox pause`](#daytona-sandbox-pause) | Pause a sandbox |
| [`daytona sandbox port`](#daytona-sandbox-port) | Inspect sandbox ports, expose them and mint preview URLs |
| [`daytona sandbox process`](#daytona-sandbox-process) | Inspect and control sandbox processes |
| [`daytona sandbox restart`](#daytona-sandbox-restart) | Restart a sandbox |
| [`daytona sandbox resume`](#daytona-sandbox-resume) | Resume a sandbox |
| [`daytona sandbox search`](#daytona-sandbox-search) | Search sandboxes across regions |
| [`daytona sandbox secrets`](#daytona-sandbox-secrets) | Read and replace the project secrets attached to a sandbox |
| [`daytona sandbox session`](#daytona-sandbox-session) | Run commands in persistent shell sessions |
| [`daytona sandbox ssh`](#daytona-sandbox-ssh) | Open SSH through the sandbox gateway |
| [`daytona sandbox start`](#daytona-sandbox-start) | Start a sandbox |
| [`daytona sandbox stop`](#daytona-sandbox-stop) | Stop a sandbox |
| [`daytona sandbox update`](#daytona-sandbox-update) | Update sandbox labels or lifecycle |
| [`daytona sandbox usage`](#daytona-sandbox-usage) | Deprecated: read sandbox usage |
| [`daytona sandbox wait`](#daytona-sandbox-wait) | Wait for a sandbox status |

### daytona sandbox access-token

Mint a scoped, short-lived access token for one sandbox

Mint an access token for one sandbox (POST /sandboxes/\{id\}/access-token) and print it. The token authorizes
the sandbox's services (toolbox, SSH, desktop, private previews) and its self-service routes for exactly the
granted operations and ports: hand it to a collaborator, a CI job or a browser instead of an API key. It cannot
be refreshed and cannot mint other credentials. The output carries the token: treat it as a secret.
--operations takes the sandbox-operation vocabulary (toolbox, toolbox:exec, toolbox:fs, toolbox:git, desktop,
ssh, sandbox:stop, sandbox:pause, sandbox:delete); omitted grants everything the caller may grant, and none
grants no operation (a ports-only token). --ports names the private-preview ports the token reaches; omitted
grants every port, none grants no port. Requires write:sandboxes.

```shell
daytona sandbox access-token <sandbox> [flags]
```

__Examples__

```shell
daytona sandbox access-token <sandbox> --operations ssh --ports none --ttl 10m
daytona sandbox access-token <sandbox> --operations none --ports 3000,8080
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--operations` |  | `string` |  | operations to grant, comma-separated, or none (default: everything the caller may grant) |
| `--ports` |  | `string` |  | private-preview ports the token may reach, comma-separated, or none (default: every port) |
| `--ttl` |  | `DURATION` |  | token lifetime (Go duration in whole seconds; default: the platform's, 1h unless configured; the platform caps it) |

### daytona sandbox cp

Copy files to or from a sandbox

Copies one file over a pre-signed toolbox URL minted by the API (POST /sandboxes/\{id\}/files/sign). A file copied onto an existing sandbox directory lands inside it, as with POSIX cp; a local directory needs -r. With -r, destination handling matches POSIX cp -r: if the destination ends with / (or is an existing local directory on download), the source directory is copied into it as \<dest\>/\<basename(src)\>; otherwise the destination path is the new directory itself. A -r upload whose source is a symbolic link (or, on Windows, a junction) to a directory copies that directory's content (only the source link itself is followed; links inside it are copied as links, and one with an absolute, volume-qualified or parent-relative target fails the upload). A -r download sets the recorded permissions on the directories it creates inside the copied directory and leaves the mode of local directories that already exist unchanged; the copied directory itself keeps its mode, or gets the default mode when the copy creates it. A file upload creates the missing parent directories of its remote destination, where the sandbox user may create them. A download into a local directory names the copy after the sandbox file or directory, which must then be one plain local file name (not . or ..; on Windows also without \\ : \* ? " \< \> |, not only dots and spaces, and not a device name such as CON); otherwise name the local destination.
A local endpoint of - is stdin (upload) or stdout (download), for one file; a local file named - is ./-. An upload from stdin needs a remote file path, not a directory.
In JSON or YAML output (the default when stdout is not a terminal, or -o json|yaml) a finished copy prints \{source, destination, bytes\}, or \{source, destination, recursive\} for -r, where destination is where the file or directory landed (the local path for a download, \<sandbox-id\>:\<remote path\> for an upload); a download to stdout prints only the file. Table output (-o table, or the default at a terminal) prints no acknowledgement.

```shell
daytona sandbox cp <src> <dst> [flags]
```

__Examples__

```shell
daytona sandbox cp ./app.py <sandbox-id>:/home/daytona/app.py
daytona sandbox cp <sandbox-id>:/var/log/app.log - | tail
tar -cf - src | daytona sandbox cp - <sandbox-id>:/tmp/src.tar
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--recursive` | `-r` | `bool` |  | copy a directory by uploading one tar archive, then extracting it remotely |

### daytona sandbox create

Create a sandbox from an image

Create a Linux sandbox from an image (POST /sandboxes). The SDK twin is create(\[image\], …).
Without --image the sandbox boots the platform default image, where the deployment has one: otherwise the create fails with DEFAULT_IMAGE_NOT_CONFIGURED, so register an image first (daytona image create NAME --ref REGISTRY_REF) and pass --image.
Use --persistent for stop/start, pause/resume and fork: disk survives stop/start; memory and processes survive pause/resume. Attached volumes prevent pause and fork, not persistent creation. Unless a per-create policy or project lifecycle default overrides it, the platform lifecycle pauses a persistent sandbox after 300s instead of deleting it.
Use --kvm for nested virtualization (/dev/kvm inside the sandbox, for an Android emulator or a nested hypervisor); the organization needs kvm sandboxes enabled (otherwise 403 FEATURE_NOT_ENABLED), and a kvm sandbox cannot be persistent or have volumes, project secrets, a desktop or a network policy.

```shell
daytona sandbox create [flags]
```

__Examples__

```shell
daytona sandbox create
daytona sandbox create --persistent
daytona sandbox create --kvm
daytona sandbox create --image py312 --name example-user --server-wait 60s --create-timeout 1h
daytona sandbox create --image py312 --lifecycle-timeout 2h --on-lifecycle-timeout delete
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--allow-cidr` |  | `stringArray` |  | network policy: allowed IPv4 address or CIDR, any port (repeatable; needs --block-all or --allow-domain) |
| `--allow-domain` |  | `stringArray` |  | network policy: allowed hostname or \*.wildcard (repeatable; implies --block-all) |
| `--block-all` |  | `bool` |  | network policy: deny all egress not explicitly allowed |
| `--cpu` |  | `float` |  | guaranteed CPU in cores (1 core = 2 vCPUs) |
| `--cpu-arch` |  | `string` |  | CPU architecture constraint |
| `--cpu-max` |  | `float` |  | CPU limit in cores, a multiple of 0.5 (boot shape and CPU ceiling); equal to --cpu for a fixed shape |
| `--cpu-type` |  | `string` |  | CPU type constraint |
| `--create-timeout` |  | `DURATION` |  | how long the sandbox may take to be placed and reach running before the create ends failed (Go duration; max = the deployment's maximum); server default the organization's default queue timeout when one is set, otherwise one day. A short value (for example 30s) is the fail-fast opt-out: a create not placed in time fails with queue_timed_out (exit code 8) |
| `--disk` |  | `int32` |  | scratch disk in MiB |
| `--disk-max` |  | `int32` |  | scratch disk limit in MiB; equal to --disk for a fixed shape |
| `--env` |  | `stringArray` |  | environment variable KEY=VALUE (repeatable); any code in the sandbox can read it, so pass HTTPS API credentials with --secret |
| `--file` | `-f` | `PATH` |  | JSON request body from a file (or - for stdin); explicit flags override its fields |
| `--idempotency-key` |  | `string` |  | idempotency key |
| `--idle-timeout` |  | `DURATION` |  | idle time (Go duration, at least 1m) until --on-idle-timeout fires |
| `--image` |  | `string` |  | image name or img_… id (default: the platform default image, where the deployment has one) |
| `--kvm` |  | `bool` |  | nested virtualization: the sandbox boots with /dev/kvm and can run virtual machines (needs kvm sandboxes enabled for the organization; not with --persistent, --volume, --secret, a desktop or a network policy) |
| `--label` |  | `stringArray` |  | label KEY=VALUE (repeatable) |
| `--lifecycle-timeout` |  | `DURATION` |  | wall-clock lifetime (Go duration, e.g. 2h) until --on-lifecycle-timeout fires; re-arms on every start |
| `--memory` |  | `int32` |  | memory in MiB |
| `--memory-max` |  | `int32` |  | memory limit in MiB; equal to --memory for a fixed shape |
| `--name` |  | `string` |  | sandbox name |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--on-idle-timeout` |  | `ACTION` |  | action when --idle-timeout elapses: delete, or stop/pause on persistent Linux |
| `--on-lifecycle-timeout` |  | `ACTION` |  | action when --lifecycle-timeout elapses: delete, or stop/pause on persistent Linux |
| `--outbound-proxy` |  | `string` |  | network policy: send web egress through this http:// or https:// forward proxy |
| `--outbound-proxy-credentials-secret` |  | `string` |  | network policy: project secret holding the proxy's username:password (needs an https --outbound-proxy) |
| `--passthrough-domain` |  | `stringArray` |  | network policy: an --allow-domain entry whose HTTPS (TCP 443) connections are relayed without TLS termination: no HTTP inspection and no secret substitution on them (repeatable) |
| `--persistent` |  | `bool` |  | keep disk across stop/start and memory/processes across pause/resume; required for Linux stop/start, pause/resume and fork; volumes prevent pause and fork; platform lifecycle pauses after 300s unless a per-create policy or project lifecycle default overrides it |
| `--port` |  | `stringArray` |  | platform port mapping as PORT or PORT/PROTO (repeatable); not a preview URL (see: daytona sandbox port expose) |
| `--region` |  | `REGION` |  | region to create the sandbox in (default: the project's, then the organization's, then earth) |
| `--secret` |  | `stringArray` |  | secret name to attach (repeatable) |
| `--server-wait` |  | `DURATION` |  | how long the server holds the create response for the sandbox to reach running (Go duration; 0s answers at once; server default 3s); the CLI still waits for running unless --no-wait |
| `--spot` |  | `bool` |  | use the spot tier |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |
| `--user` |  | `string` |  | default sandbox OS user |
| `--volume` |  | `stringArray` |  | volume mount VOLUME:MOUNT_PATH\[:SUBPATH\]\[:ro\] (repeatable; a trailing :ro asks for a read-only mount, which only bucket volumes support). A third segment ro is always read as the read-only flag, never a subpath; a subpath named ro needs VOLUME:MOUNT_PATH:ro:ro, or --file for read-write. There is no :rw |
| `--wake-on-request` |  | `bool` |  | start or resume on authenticated toolbox, SSH and private-preview requests (persistent Linux only; snapshots inherit persistence) |

### daytona sandbox create-from-snapshot

Create a sandbox from a snapshot

Create a Linux sandbox from a snapshot (POST /sandboxes/from-snapshot). The SDK twin is create_from_snapshot(snapshot, …).
Resources come from the snapshot; only name, labels, ports, lifecycle, server-wait and create-timeout apply.

```shell
daytona sandbox create-from-snapshot <snapshot-name-or-snap_id> [flags]
```

__Examples__

```shell
daytona sandbox create-from-snapshot after-setup --name resumed
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--create-timeout` |  | `DURATION` |  | how long the sandbox may take to be placed and reach running before the create ends failed (Go duration; max = the deployment's maximum); server default the organization's default queue timeout when one is set, otherwise one day. A short value (for example 30s) is the fail-fast opt-out: a create not placed in time fails with queue_timed_out (exit code 8) |
| `--file` | `-f` | `PATH` |  | JSON request body from a file (or - for stdin); explicit flags override its fields |
| `--idempotency-key` |  | `string` |  | idempotency key |
| `--idle-timeout` |  | `DURATION` |  | idle time (Go duration, at least 1m) until --on-idle-timeout fires |
| `--label` |  | `stringArray` |  | label KEY=VALUE (repeatable) |
| `--lifecycle-timeout` |  | `DURATION` |  | wall-clock lifetime (Go duration, e.g. 2h) until --on-lifecycle-timeout fires; re-arms on every start |
| `--name` |  | `string` |  | sandbox name |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--on-idle-timeout` |  | `ACTION` |  | action when --idle-timeout elapses: delete, or stop/pause on persistent Linux |
| `--on-lifecycle-timeout` |  | `ACTION` |  | action when --lifecycle-timeout elapses: delete, or stop/pause on persistent Linux |
| `--port` |  | `stringArray` |  | platform port mapping as PORT or PORT/PROTO (repeatable); not a preview URL (see: daytona sandbox port expose) |
| `--region` |  | `REGION` |  | region to create the sandbox in (default: the project's, then the organization's, then earth) |
| `--server-wait` |  | `DURATION` |  | how long the server holds the create response for the sandbox to reach running (Go duration; 0s answers at once; server default 3s); the CLI still waits for running unless --no-wait |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |
| `--wake-on-request` |  | `bool` |  | start or resume on authenticated toolbox, SSH and private-preview requests (persistent Linux only; snapshots inherit persistence) |

### daytona sandbox create-gpu

Create a GPU sandbox from an image

Create a sandbox with GPUs passed through, from a registered image name or img_… id (POST /sandboxes/gpu). The SDK twin is create_gpu(image, …).
GPU sandboxes must be enabled for the organization (otherwise the API answers 403 FEATURE_NOT_ENABLED, exit 4). They are never persistent: stop, start, pause and resume do not apply, the only lifecycle action is delete, and a GPU sandbox cannot be forked. Delete it when you are done with it.
--gpu-type lists the GPU types in order of preference: gb10 (a whole NVIDIA DGX Spark), h100, rtx-pro-6000, or any other type name, sent as given; without it the platform picks its default type. The API validates the types and the count, and names the valid values when it refuses one.
A gb10 create takes --gpu-count 1, an image imported from a registry, and no other type beside gb10, and takes no --env, --secret, --user, --port or --volume yet. A DGX Spark runs one sandbox at a time: when every Spark in the region holds one, the create is refused with 503 SERVICE_UNAVAILABLE; retry after one is deleted.
The sandbox detail shows the class the platform reports (gpu, or linux for a DGX Spark sandbox), gpu_count and gpu_type (the type the sandbox was placed on, such as h100 or gb10).

```shell
daytona sandbox create-gpu <image> [flags]
```

__Examples__

```shell
daytona sandbox create-gpu cuda-image --gpu-type h100 --gpu-count 2
daytona sandbox create-gpu cuda-image --gpu-type gb10
daytona sandbox create-gpu cuda-image --gpu-type h100 --lifecycle-timeout 2h --on-lifecycle-timeout delete
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--allow-cidr` |  | `stringArray` |  | network policy: allowed IPv4 address or CIDR, any port (repeatable; needs --block-all or --allow-domain) |
| `--allow-domain` |  | `stringArray` |  | network policy: allowed hostname or \*.wildcard (repeatable; implies --block-all) |
| `--block-all` |  | `bool` |  | network policy: deny all egress not explicitly allowed |
| `--cpu` |  | `float` |  | guaranteed CPU in cores (1 core = 2 vCPUs) |
| `--cpu-max` |  | `float` |  | CPU limit in cores, a multiple of 0.5 (boot shape and CPU ceiling); equal to --cpu for a fixed shape |
| `--create-timeout` |  | `DURATION` |  | how long the sandbox may take to be placed and reach running before the create ends failed (Go duration; max = the deployment's maximum); server default the organization's default queue timeout when one is set, otherwise one day. A short value (for example 30s) is the fail-fast opt-out: a create not placed in time fails with queue_timed_out (exit code 8) |
| `--disk` |  | `int32` |  | scratch disk in MiB |
| `--disk-max` |  | `int32` |  | scratch disk limit in MiB; equal to --disk for a fixed shape |
| `--env` |  | `stringArray` |  | environment variable KEY=VALUE (repeatable); any code in the sandbox can read it, so pass HTTPS API credentials with --secret (--gpu-type gb10 takes neither yet) |
| `--file` | `-f` | `PATH` |  | JSON request body from a file (or - for stdin); explicit flags override its fields |
| `--gpu-count` |  | `N` | `1` | number of GPUs, each a whole card no other sandbox uses (gb10 takes 1) |
| `--gpu-type` |  | `TYPE` |  | GPU type, or several in order of preference (repeatable or comma-separated): gb10 (a whole NVIDIA DGX Spark), h100, rtx-pro-6000, or any other type name (default: the platform's default type) |
| `--idempotency-key` |  | `string` |  | idempotency key |
| `--idle-timeout` |  | `DURATION` |  | idle time (Go duration, at least 1m) until --on-idle-timeout fires |
| `--label` |  | `stringArray` |  | label KEY=VALUE (repeatable) |
| `--lifecycle-timeout` |  | `DURATION` |  | wall-clock lifetime (Go duration, e.g. 2h) until --on-lifecycle-timeout fires; re-arms on every start |
| `--memory` |  | `int32` |  | memory in MiB |
| `--memory-max` |  | `int32` |  | memory limit in MiB; equal to --memory for a fixed shape |
| `--name` |  | `string` |  | sandbox name |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--on-idle-timeout` |  | `ACTION` |  | action when --idle-timeout elapses: delete (a GPU sandbox is never persistent) |
| `--on-lifecycle-timeout` |  | `ACTION` |  | action when --lifecycle-timeout elapses: delete (a GPU sandbox is never persistent) |
| `--outbound-proxy` |  | `string` |  | network policy: send web egress through this http:// or https:// forward proxy |
| `--outbound-proxy-credentials-secret` |  | `string` |  | network policy: project secret holding the proxy's username:password (needs an https --outbound-proxy) |
| `--passthrough-domain` |  | `stringArray` |  | network policy: an --allow-domain entry whose HTTPS (TCP 443) connections are relayed without TLS termination: no HTTP inspection and no secret substitution on them (repeatable) |
| `--port` |  | `stringArray` |  | platform port mapping as PORT or PORT/PROTO (repeatable); not a preview URL (see: daytona sandbox port expose) |
| `--region` |  | `REGION` |  | region to create the sandbox in (default: the project's, then the organization's, then earth) |
| `--secret` |  | `stringArray` |  | secret name to attach (repeatable) |
| `--server-wait` |  | `DURATION` |  | how long the server holds the create response for the sandbox to reach running (Go duration; 0s answers at once; server default 3s); the CLI still waits for running unless --no-wait |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |
| `--user` |  | `string` |  | default sandbox OS user |
| `--volume` |  | `stringArray` |  | bucket volume mount VOLUME:MOUNT_PATH\[:SUBPATH\]\[:ro\] (repeatable; a GPU sandbox mounts bucket volumes only). A third segment ro is always read as the read-only flag, never a subpath |

### daytona sandbox create-macos

Create a macOS sandbox on a reserved Mac

Create a macOS sandbox on a reserved Mac (POST /sandboxes/macos). The SDK twin is create_macos(image, …).
Each omitted size uses the Mac model's default size (DEFAULT_SIZE in mac-model list); a create from a captured image without --disk gets the image's disk size.
Stop and pause need --persistent. A start can run on any Mac of the organization; after a start on a different Mac, iCloud asks the user to sign in again. Delete erases the disk. A reservation end or a Mac failure stops a persistent sandbox that has started and never deletes it; a Mac failure can lose its most recent writes.

```shell
daytona sandbox create-macos [flags]
```

__Examples__

```shell
daytona sandbox create-macos --image base-macos
daytona sandbox create-macos --image base-macos --reservation RESERVATION_ID --cores 10 --memory 16384 --disk 163840 --persistent
daytona sandbox create-macos --image base-macos --block-all --allow-domain example.com
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--allow-cidr` |  | `stringArray` |  | network policy: allowed IPv4 address or CIDR, any port (repeatable; needs --block-all or --allow-domain) |
| `--allow-domain` |  | `stringArray` |  | network policy: allowed hostname or \*.wildcard (repeatable; implies --block-all) |
| `--auto-renew` |  | `bool` |  | renew while a sandbox is active; only with --reservation new |
| `--block-all` |  | `bool` |  | network policy: deny all egress not explicitly allowed |
| `--ca-certificate` |  | `FILE` |  | PEM file of a CA certificate the sandbox's processes and egress proxy trust for TLS (repeatable, at most 4; apps that use the macOS system trust store do not trust it) |
| `--cores` |  | `N` |  | CPU cores, minimum 4; a Mac core is one CPU of the Mac (default: the Mac model's default size) |
| `--create-timeout` |  | `DURATION` |  | how long the sandbox may take to be placed and reach running before the create ends failed (Go duration; max = the deployment's maximum); server default the organization's default queue timeout when one is set, otherwise one day. A short value (for example 30s) is the fail-fast opt-out: a create not placed in time fails with queue_timed_out (exit code 8) |
| `--disk` |  | `MIB` |  | whole sandbox disk in MiB, macOS included, minimum 81920 (default: the Mac model's default size, or the image's disk size for a captured image) |
| `--env` |  | `stringArray` |  | environment variable KEY=VALUE (repeatable); any code in the sandbox can read it, so pass HTTPS API credentials with --secret |
| `--file` | `-f` | `PATH` |  | JSON request body from a file (or - for stdin); explicit flags override its fields |
| `--idempotency-key` |  | `string` |  | idempotency key |
| `--idle-timeout` |  | `DURATION` |  | idle time (Go duration, at least 1m) until --on-idle-timeout fires |
| `--image` |  | `string` |  | image name or img_… id (required) |
| `--label` |  | `stringArray` |  | label KEY=VALUE (repeatable) |
| `--lifecycle-timeout` |  | `DURATION` |  | wall-clock lifetime (Go duration, e.g. 2h) until --on-lifecycle-timeout fires; re-arms on every start |
| `--memory` |  | `MIB` |  | memory in MiB, minimum 4096 (default: the Mac model's default size) |
| `--model` |  | `MODEL` |  | Mac model to buy, from mac-model list; only with --reservation new (default: the cheapest available model that fits) |
| `--name` |  | `string` |  | sandbox name |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--on-idle-timeout` |  | `ACTION` |  | action when --idle-timeout elapses: delete, or stop with --persistent |
| `--on-lifecycle-timeout` |  | `ACTION` |  | action when --lifecycle-timeout elapses: delete, or stop with --persistent |
| `--outbound-proxy` |  | `string` |  | network policy: send web egress through this http:// or https:// forward proxy |
| `--outbound-proxy-credentials-secret` |  | `string` |  | network policy: project secret holding the proxy's username:password (needs an https --outbound-proxy) |
| `--passthrough-domain` |  | `stringArray` |  | network policy: an --allow-domain entry whose HTTPS (TCP 443) connections are relayed without TLS termination: no HTTP inspection and no secret substitution on them (repeatable) |
| `--persistent` |  | `bool` |  | keep the disk and machine across stop/start on any Mac of the organization, and memory across pause/resume; delete erases the disk. A reservation end or a Mac failure stops a persistent sandbox that has started and never deletes it, though a Mac failure can lose its most recent writes; an ephemeral sandbox ends with its reservation or a failed Mac. |
| `--port` |  | `stringArray` |  | platform port mapping as PORT or PORT/PROTO (repeatable); not a preview URL (see: daytona sandbox port expose) |
| `--region` |  | `REGION` |  | region to create the sandbox in (default: the project's, then the organization's, then earth) |
| `--reservation` |  | `ID\|new` |  | target an existing reservation by ID; new buys the cheapest fitting model; omitted may buy if none fits (confirmation required unless --yes) |
| `--secret` |  | `stringArray` |  | secret name to attach (repeatable) |
| `--server-wait` |  | `DURATION` |  | how long the server holds the create response for the sandbox to reach running (Go duration; 0s answers at once; server default 3s); the CLI still waits for running unless --no-wait |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |
| `--volume` |  | `stringArray` |  | disk volume mount VOLUME:MOUNT_PATH\[:SUBPATH\] (repeatable; read-write, a macOS sandbox cannot mount a volume read-only) |

### daytona sandbox delete

Delete a sandbox

Delete also cancels a queued or booting create, and deletes the sandbox and its data even while a start or resume is pending; use `sandbox stop` to cancel only the pending start.

```shell
daytona sandbox delete <id> [flags]
```

__Examples__

```shell
daytona sandbox delete <id>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona sandbox docker

Inspect Docker Engine inside a sandbox

```shell
daytona sandbox docker
```

__Examples__

```shell
daytona sandbox docker status <id>
daytona sandbox docker status <id> --wait
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona sandbox docker status`](#daytona-sandbox-docker-status) | Read Docker Engine status inside a sandbox |

### daytona sandbox docker status

Read Docker Engine status inside a sandbox

--wait polls until Docker is ready; if --timeout is not set, the command uses the SDK default wait budget of 60s.

```shell
daytona sandbox docker status <sandbox-id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--timeout` |  | `DURATION` | `60s` | with --wait, how long to wait for Docker (Go duration) |
| `--wait` |  | `bool` |  | wait until Docker reaches ready |

### daytona sandbox exec

Run a command inside a sandbox

Starts a sandbox process, streams its bytes, and exits with the process exit code (127 if the command cannot start). Interrupting the CLI signals the process with INT, escalating to KILL after 1s. --timeout only limits the client wait; --execution-timeout limits remote execution.

Without --shell the words after -- are the program and its arguments, run directly with no shell. With --shell they are
joined with spaces into one shell command line, as session run does (nothing is quoted or escaped), and the sandbox's
shell (bash, else sh) runs it, so pipes, redirects, globs and $VARIABLES work; quote a word once more to keep it
from that shell. --login (only with --shell) runs it in a login shell, which reads the login profile first.

```shell
daytona sandbox exec <sandbox-id> -- <command> [args...] [flags]
```

__Examples__

```shell
daytona sandbox exec sbx-123 -- python -V
printf hi | daytona sandbox exec sbx-123 -- cat
daytona sandbox exec sbx-123 --tty -- bash
daytona sandbox exec sbx-123 --shell -- 'ls /work | wc -l'
daytona sandbox exec sbx-123 --shell --login -- 'echo $PATH'
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--cwd` |  | `string` |  | working directory inside the sandbox |
| `--env` |  | `stringArray` |  | environment variable to set (KEY=VALUE, repeatable); the command and everything it starts can read it, so attach HTTPS API credentials to the sandbox as project secrets |
| `--execution-timeout` |  | `duration` |  | server-side execution deadline (positive Go duration, rounded up to milliseconds) |
| `--login` |  | `bool` |  | with --shell: run the command line in a login shell |
| `--name` |  | `string` |  | live name of the process while it runs (\[A-Za-z0-9._-\], 1-128 characters, not . or ..); other process commands accept it in place of the id |
| `--shell` |  | `bool` |  | run the words after -- as one shell command line, joined with spaces as session run does, in the sandbox's shell (bash, else sh) |
| `--tag` |  | `string` |  | tag the process (\[A-Za-z0-9._-\], 1-128 characters) so 'sandbox process list --tag' finds it and 'sandbox process kill-all --tag' kills it with everything it started |
| `--timeout` |  | `DURATION` | `10m` | how long the command may run before the CLI stops waiting (Go duration; exit 8) |
| `--tty` |  | `bool` |  | run the command in a PTY sized to this terminal and attach interactively (1-65535 columns and rows; a Windows sandbox refuses more than 32767) |
| `--user` |  | `string` |  | sandbox OS user to run the command as |

### daytona sandbox fork

Fork a sandbox

A sandbox still starting, stopping or pausing is retried for up to 30 seconds before the fork is accepted.
Retry with the same source, options and --idempotency-key to get the same fork. By default, each invocation uses a fresh key.
Only a persistent sandbox can stop, start again, pause, resume or fork (its class decides which of these it supports); on one that is not, the API answers 409 (exit code 6).
Create a persistent sandbox with `sandbox create --persistent` or `sandbox create-macos --persistent`.
A sandbox with attached volumes cannot fork (409).

```shell
daytona sandbox fork <id> [flags]
```

__Examples__

```shell
daytona sandbox fork <id>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--create-timeout` |  | `DURATION` |  | how long the fork may take to be placed and reach running (Go duration; max = the deployment's maximum); server default the organization's default queue timeout when one is set, otherwise one day. When it passes, the fork is removed or ends failed with queue_timed_out (exit code 8) |
| `--idempotency-key` |  | `string` |  | idempotency key |
| `--memory` |  | `bool` |  | include the source's memory, so the fork continues its running processes (the default on Linux); --memory=false copies only the disk and does not pause the source; a macOS fork is always disk only |
| `--name` |  | `string` |  | fork name |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona sandbox get

Get one sandbox

Get one sandbox by id.

```shell
daytona sandbox get <id>
```

__Examples__

```shell
daytona sandbox get <id>
```

### daytona sandbox list

List sandboxes

List sandboxes across regions.
The command lists Daytona v2 sandboxes; Daytona v0 sandboxes are listed with the 0.x CLI (`daytona-v0 sandbox list`).
When the list is empty, it also checks for Daytona v0 sandboxes, which works only with a credential of the organization's default project.

```shell
daytona sandbox list [flags]
```

__Examples__

```shell
daytona sandbox list
daytona sandbox list --region region-a --limit 20
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |
| `--region` |  | `REGION` |  | list only the sandboxes in this region or a region inside it (default: every region); a page can then hold fewer than --limit items |

### daytona sandbox logs

Read sandbox logs

```shell
daytona sandbox logs <id> [flags]
```

__Examples__

```shell
daytona sandbox logs <id>
daytona sandbox logs <id> --entrypoint
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--entrypoint` |  | `bool` |  | read entrypoint logs |
| `--follow` |  | `bool` |  | poll for new log bytes until interrupted |

### daytona sandbox network-policy

Read, replace and reset a sandbox's egress network policy

Read, replace and reset the egress network policy of a sandbox. A change applies asynchronously: `get` shows
the desired and the applied rules and their revisions.

```shell
daytona sandbox network-policy
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona sandbox network-policy get`](#daytona-sandbox-network-policy-get) | Show a sandbox's network policy |
| [`daytona sandbox network-policy reset`](#daytona-sandbox-network-policy-reset) | Remove a sandbox's network policy (open network access) |
| [`daytona sandbox network-policy set`](#daytona-sandbox-network-policy-set) | Replace a sandbox's network policy |

### daytona sandbox network-policy get

Show a sandbox's network policy

Show a sandbox's requested and applied network policy (null rules: open network access) and the etag `set` and `reset` take as --if-match. Requires read:sandboxes.

```shell
daytona sandbox network-policy get <sandbox>
```

### daytona sandbox network-policy reset

Remove a sandbox's network policy (open network access)

Remove a sandbox's network policy, returning it to open network access. Requires write:sandboxes.

```shell
daytona sandbox network-policy reset <sandbox> [flags]
```

__Examples__

```shell
daytona sandbox network-policy reset <sandbox>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--if-match` |  | `string` |  | the etag of the policy you read (from 'get'): the update is refused with 412 if it changed since; omitted, the current etag is read just before the write, so the command replaces whatever is current |

### daytona sandbox network-policy set

Replace a sandbox's network policy

Replace a sandbox's whole network policy, with the same flags as `sandbox create`. A domain list implies
--block-all; --allow-cidr needs --block-all or --allow-domain. --outbound-proxy sends web egress through an
HTTP or HTTPS forward proxy where support is enabled. Omitting it removes any existing proxy. If the API
requires a stop before removal on macOS, stop the sandbox, read its policy and ETag, then retry. Because
set replaces all rules, --outbound-proxy needs --allow-domain, --allow-cidr or --block-all (--block-all=false
for open egress through the proxy). `reset` returns the sandbox to open network access. Requires write:sandboxes.

```shell
daytona sandbox network-policy set <sandbox> [flags]
```

__Examples__

```shell
daytona sandbox network-policy set <sandbox> --allow-domain pypi.org --allow-domain '*.github.com'
daytona sandbox network-policy set <sandbox> --block-all --allow-cidr 10.0.0.0/8
daytona sandbox network-policy set <sandbox> --allow-domain pypi.org --allow-domain api.example.com --passthrough-domain api.example.com
daytona sandbox network-policy set <sandbox> --allow-domain pypi.org --outbound-proxy https://proxy.example.com:8443 --outbound-proxy-credentials-secret PROXY_CREDENTIALS
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--allow-cidr` |  | `stringArray` |  | allowed IPv4 address or CIDR, any port (repeatable; needs --block-all or --allow-domain) |
| `--allow-domain` |  | `stringArray` |  | allowed hostname or \*.wildcard (repeatable; implies --block-all) |
| `--block-all` |  | `bool` |  | deny all egress not explicitly allowed |
| `--if-match` |  | `string` |  | the etag of the policy you read (from 'get'): the update is refused with 412 if it changed since; omitted, the current etag is read just before the write, so the command replaces whatever is current |
| `--outbound-proxy` |  | `string` |  | send web egress through this http:// or https:// forward proxy |
| `--outbound-proxy-credentials-secret` |  | `string` |  | project secret holding the proxy's username:password (needs an https --outbound-proxy) |
| `--passthrough-domain` |  | `stringArray` |  | an --allow-domain entry whose HTTPS (TCP 443) connections are relayed without TLS termination: no HTTP inspection and no secret substitution on them (repeatable) |

### daytona sandbox pause

Pause a sandbox

Only a persistent sandbox can stop, start again, pause, resume or fork (its class decides which of these it supports); on one that is not, the API answers 409 (exit code 6).
Create a persistent sandbox with `sandbox create --persistent` or `sandbox create-macos --persistent`.

```shell
daytona sandbox pause <id> [flags]
```

__Examples__

```shell
daytona sandbox pause <id>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona sandbox port

Inspect sandbox ports, expose them and mint preview URLs

```shell
daytona sandbox port
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona sandbox port endpoints`](#daytona-sandbox-port-endpoints) | List a sandbox's exposed ports with their preview URLs and visibility |
| [`daytona sandbox port expose`](#daytona-sandbox-port-expose) | Expose a sandbox port as a preview URL, privately or publicly |
| [`daytona sandbox port in-use`](#daytona-sandbox-port-in-use) | Check whether a port is in use inside a sandbox |
| [`daytona sandbox port list`](#daytona-sandbox-port-list) | List listening ports inside a sandbox |
| [`daytona sandbox port preview-url`](#daytona-sandbox-port-preview-url) | Mint a preview URL for a sandbox port |
| [`daytona sandbox port unexpose`](#daytona-sandbox-port-unexpose) | Remove a sandbox port's preview URL |

### daytona sandbox port endpoints

List a sandbox's exposed ports with their preview URLs and visibility

List a sandbox's exposed ports (GET /sandboxes/\{id\}/ports): each one's preview URL and whether it is public. The SDK twin is sandbox.ports.list_endpoints(). `sandbox port list` instead lists the ports listening inside the sandbox.

```shell
daytona sandbox port endpoints <sandbox-id> [flags]
```

__Examples__

```shell
daytona sandbox port endpoints <sandbox-id>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona sandbox port expose

Expose a sandbox port as a preview URL, privately or publicly

Expose a sandbox port as a preview URL (PUT /sandboxes/\{id\}/ports/\{port\}). The SDK twin is sandbox.ports.expose(port, public=…).
Ports are private by default: a private URL needs the token from `daytona sandbox port preview-url` in the X-Daytona-Preview-Token header, or a short-lived `preview-url --signed` link. With --public the URL needs no credential and anyone who has it can open it, until the port is made private again: exposing an exposed port again sets its visibility, so running it without --public makes a public port private. `daytona sandbox port endpoints <sandbox-id>` shows each exposed port's visibility. The sandbox daemon's ports 2280, 2281 and 22220 are never preview ports and are refused.

```shell
daytona sandbox port expose <sandbox-id> <port> [flags]
```

__Examples__

```shell
daytona sandbox port expose <sandbox-id> 8080 --public
daytona sandbox port expose <sandbox-id> 8080
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--public` |  | `bool` |  | make the preview URL reachable without any credential |

### daytona sandbox port in-use

Check whether a port is in use inside a sandbox

Check whether a TCP port is in use inside a sandbox, for example before starting a server on it. The sandbox decides which ports it checks (currently 3000 to 9999) and answers BAD_REQUEST for the others.

```shell
daytona sandbox port in-use <sandbox-id> <port>
```

__Examples__

```shell
daytona sandbox port in-use <sandbox-id> 3000
```

### daytona sandbox port list

List listening ports inside a sandbox

```shell
daytona sandbox port list <sandbox-id>
```

### daytona sandbox port preview-url

Mint a preview URL for a sandbox port

Without --signed, a URL for a private port needs the printed token in the X-Daytona-Preview-Token header, which a browser cannot send. For a URL that opens in a browser: --signed gives a short-lived, revocable link with the token in its hostname, and `daytona sandbox port expose <sandbox-id> <port> --public` makes the port reachable by anyone with no credential until it is made private again. The sandbox daemon's ports 2280, 2281 and 22220 are never preview ports and are refused.

```shell
daytona sandbox port preview-url <sandbox-id> <port> [flags]
```

__Examples__

```shell
daytona sandbox port preview-url <sandbox-id> 8080
daytona sandbox port preview-url <sandbox-id> 8080 --signed --ttl 5m
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--signed` |  | `bool` |  | mint a short-lived signed preview URL |
| `--ttl` |  | `DURATION` | `60s` | lifetime of a --signed preview URL (Go duration) |

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona sandbox port preview-url expire`](#daytona-sandbox-port-preview-url-expire) | Expire every signed preview URL of a sandbox |

### daytona sandbox port preview-url expire

Expire every signed preview URL of a sandbox

Expire every signed preview URL of a sandbox, on every port. Signed preview URLs created afterwards work.

```shell
daytona sandbox port preview-url expire <sandbox-id>
```

__Examples__

```shell
daytona sandbox port preview-url expire <sandbox-id>
```

### daytona sandbox port unexpose

Remove a sandbox port's preview URL

Remove a sandbox port's preview URL (DELETE /sandboxes/\{id\}/ports/\{port\}); it also works while the sandbox is being deleted. The SDK twin is sandbox.ports.unexpose(port).

```shell
daytona sandbox port unexpose <sandbox-id> <port>
```

__Examples__

```shell
daytona sandbox port unexpose <sandbox-id> 8080
```

### daytona sandbox process

Inspect and control sandbox processes

Lists, gets, waits for, signals, kills, logs, and attaches to sandbox processes; kill-all kills every process started with a tag.

```shell
daytona sandbox process
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona sandbox process attach`](#daytona-sandbox-process-attach) | Attach to a process websocket stream |
| [`daytona sandbox process get`](#daytona-sandbox-process-get) | Fetch one process |
| [`daytona sandbox process kill`](#daytona-sandbox-process-kill) | Send SIGKILL to a process |
| [`daytona sandbox process kill-all`](#daytona-sandbox-process-kill-all) | Kill every process started with a tag |
| [`daytona sandbox process list`](#daytona-sandbox-process-list) | List processes in a sandbox |
| [`daytona sandbox process logs`](#daytona-sandbox-process-logs) | Read process logs |
| [`daytona sandbox process signal`](#daytona-sandbox-process-signal) | Send a signal to a process |
| [`daytona sandbox process wait`](#daytona-sandbox-process-wait) | Wait for a process to exit |

### daytona sandbox process attach

Attach to a process websocket stream

```shell
daytona sandbox process attach <sandbox-id> <process-id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--cursor` |  | `string` |  | replay from this cursor before the live stream |

### daytona sandbox process get

Fetch one process

```shell
daytona sandbox process get <sandbox-id> <process-id>
```

### daytona sandbox process kill

Send SIGKILL to a process

```shell
daytona sandbox process kill <sandbox-id> <process-id>
```

### daytona sandbox process kill-all

Kill every process started with a tag

Kill every process started with --tag (sandbox exec --tag), and everything those processes started, then
print the ids of the tagged processes that were still running. It returns once none of them runs; records and
logs are kept, and the tag can be used again right away. Processes whose records expired are killed too but
not listed, so an empty list does not mean nothing was stopped. A sandbox that cannot contain its processes
(macOS, or a Linux guest without the kernel support) answers UNSUPPORTED_OPERATION; a kill that did not finish
within --timeout answers PROCESS_KILL_INCOMPLETE (run it again). Without --timeout the sandbox waits 10s.

```shell
daytona sandbox process kill-all <sandbox-id> [flags]
```

__Examples__

```shell
daytona sandbox process kill-all <sandbox-id> --tag build
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--tag` |  | `string` |  | the tag whose processes to kill (required) |
| `--timeout` |  | `DURATION` |  | how long the sandbox waits for the killed processes to exit (Go duration, at most 1m; default 10s) |

### daytona sandbox process list

List processes in a sandbox

```shell
daytona sandbox process list <sandbox-id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--kind` |  | `string` |  | filter by exec\|pty\|code\|session |
| `--name` |  | `string` |  | filter by live name |
| `--pid` |  | `int` |  | filter by OS pid |
| `--session-id` |  | `string` |  | filter by session id |
| `--state` |  | `string` |  | filter by running\|terminal\|all |
| `--tag` |  | `string` |  | filter by the tag the processes were started with |

### daytona sandbox process logs

Read process logs

```shell
daytona sandbox process logs <sandbox-id> <process-id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--cursor` |  | `string` |  | resume from this cursor |
| `--encoding` |  | `string` | `text` | log encoding: text\|base64 |
| `--follow` |  | `bool` |  | follow the log stream with SSE |
| `--limit` |  | `int` |  | max frames to return |
| `--timeout` |  | `DURATION` | `10m` | with --follow, how long to follow the log (Go duration) |

### daytona sandbox process signal

Send a signal to a process

```shell
daytona sandbox process signal <sandbox-id> <process-id> <signal> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--escalate-after` |  | `DURATION` |  | escalate after this duration (Go duration, e.g. 5s) |
| `--escalate-to` |  | `string` |  | signal to escalate to, e.g. KILL |

### daytona sandbox process wait

Wait for a process to exit

```shell
daytona sandbox process wait <sandbox-id> <process-id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the process to exit (Go duration) |

### daytona sandbox restart

Restart a sandbox

A persistent Linux or Windows sandbox stops, keeping its disk, then starts again; the wait ends when it is running again after it was seen leaving running.
A GPU sandbox that runs in a virtual machine reboots in place instead, keeping its GPUs, address and disk; it stays running, and the wait ends once its toolbox answers again (its own setup may still be finishing for a moment).
Either way running processes and memory are not kept. On any other sandbox, or one that is not running or already restarting, the API answers 409 (exit code 6).
A suspended organization or a project at its monthly budget is refused with 402 (exit code 1).
A 503 (exit code 1) is a restart that could not start or, for a GPU sandbox, one still under way: check the sandbox with `sandbox get` before retrying, since a retry reboots it again.
A restart that finds no capacity waits in the queue for up to --queue-timeout (server default one day, capped by the deployment). If it times out there, the sandbox returns to stopped with its data and the command exits 8. `sandbox stop` cancels a pending restart and keeps the data; Ctrl-C or the end of --timeout only stops waiting (exit code 8 for --timeout), and the restart continues.
Create a persistent sandbox with `sandbox create --persistent`.

```shell
daytona sandbox restart <id> [flags]
```

__Examples__

```shell
daytona sandbox restart <id>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--queue-timeout` |  | `DURATION` |  | how long the restart may wait in the queue for capacity (Go duration; max = the deployment's maximum); server default one day, capped by the deployment. When it passes the sandbox returns to stopped with its data (exit code 8); 'daytona sandbox stop' cancels a pending restart |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona sandbox resume

Resume a sandbox

Only a persistent sandbox can stop, start again, pause, resume or fork (its class decides which of these it supports); on one that is not, the API answers 409 (exit code 6).
Resume restores a paused sandbox's memory and processes. It only accepts a paused sandbox; use `sandbox start` for a cold boot from disk.
A resume that finds no capacity waits in the queue for up to --queue-timeout (server default one day, capped by the deployment). If it times out there, the sandbox returns to paused with its data and the command exits 8. `sandbox stop` cancels a pending resume and keeps the data; Ctrl-C or the end of --timeout only stops waiting (exit code 8 for --timeout), and the resume continues.
API capacity refusals (503, or 429 except LIMIT_EXCEEDED) retry within --timeout; refused attempts and retry pauses reduce the readiness budget; --no-wait submits once.
Create a persistent sandbox with `sandbox create --persistent` or `sandbox create-macos --persistent`.

```shell
daytona sandbox resume <id> [flags]
```

__Examples__

```shell
daytona sandbox resume <id>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--queue-timeout` |  | `DURATION` |  | how long the resume may wait in the queue for capacity (Go duration; max = the deployment's maximum); server default one day, capped by the deployment. When it passes the sandbox returns to paused with its data (exit code 8); 'daytona sandbox stop' cancels a pending resume |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona sandbox search

Search sandboxes across regions

The query is optional: filters alone select a set.
The query is matched word by word: a sandbox matches when any word of it is a word of the sandbox name or image reference (whole words, no prefix matching: use --name-prefix or --image-ref-prefix); a query shaped like a sandbox ID also matches that sandbox. Results follow --sort and --order (newest first by default), not relevance.
Search is eventually consistent: a sandbox just created may not appear yet, and one just changed or deleted can show its old state, for a few seconds.
--status takes the API's statuses (running, stopped, ...), not the SDKs' sandbox states (started, destroyed, ...).
The platform currently leaves deleted sandboxes out of search results, so --status deleted returns none.

```shell
daytona sandbox search [query] [flags]
```

__Examples__

```shell
daytona sandbox search python
daytona sandbox search worker --status running --class linux --region region-a
daytona sandbox search --status running
daytona sandbox search sandbox-example
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--class` |  | `strings` |  | filter by class (repeatable or comma-separated) |
| `--created-end-at` |  | `string` |  | exclusive creation-time upper bound (RFC3339) |
| `--created-start-at` |  | `string` |  | inclusive creation-time lower bound (RFC3339) |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--forked-from` |  | `string` |  | filter by source sandbox id |
| `--id-prefix` |  | `string` |  | filter by sandbox id prefix |
| `--image-ref` |  | `string` |  | filter by the image the sandbox was created from, as search records it (the project image name, or the snapshot name for a sandbox created from a snapshot; not the registry reference the image was pulled or built from); exact match |
| `--image-ref-prefix` |  | `string` |  | filter by a prefix of that image reference (see --image-ref) |
| `--label` |  | `stringArray` |  | filter by KEY=VALUE label (repeatable; commas preserved; merged with --labels, conflicting values refused) |
| `--labels` |  | `string` |  | filter by labels JSON object |
| `--last-activity-end-at` |  | `string` |  | exclusive activity-time upper bound (RFC3339) |
| `--last-activity-start-at` |  | `string` |  | inclusive activity-time lower bound (RFC3339) |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |
| `--max-cores` |  | `float` |  | maximum CPU limit in cores (1 core = 2 vCPUs; a macOS core is one Mac CPU) |
| `--max-disk` |  | `int` |  | maximum disk in MiB |
| `--max-memory` |  | `int` |  | maximum memory in MiB |
| `--min-cores` |  | `float` |  | minimum CPU limit in cores (1 core = 2 vCPUs; a macOS core is one Mac CPU) |
| `--min-disk` |  | `int` |  | minimum disk in MiB |
| `--min-memory` |  | `int` |  | minimum memory in MiB |
| `--name-prefix` |  | `string` |  | filter by sandbox name prefix |
| `--order` |  | `string` |  | sort order |
| `--persistent` |  | `bool` |  | filter by persistence: --persistent for persistent sandboxes, --persistent=false for the others |
| `--region` |  | `REGION` |  | search this region and its child regions (validated against the region catalog) |
| `--sort` |  | `string` |  | sort field |
| `--spot` |  | `bool` |  | filter by spot tier: --spot for spot sandboxes, --spot=false for on-demand ones |
| `--status` |  | `strings` |  | filter by API status (queued\|pending\|assigned\|booting\|running\|pausing\|paused\|stopping\|stopped\|deleting\|deleted\|failed\|lost; repeatable or comma-separated; deleted sandboxes are currently left out of results) |
| `--updated-end-at` |  | `string` |  | exclusive update-time upper bound (RFC3339) |
| `--updated-start-at` |  | `string` |  | inclusive update-time lower bound (RFC3339) |

### daytona sandbox secrets

Read and replace the project secrets attached to a sandbox

Read and replace the project secrets attached to a running sandbox, by name; values are never sent or printed.
A change applies asynchronously: `get` shows status pending until the sandbox has applied desired_revision.
Running processes keep their environment; processes started afterwards see the new set.

```shell
daytona sandbox secrets
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona sandbox secrets get`](#daytona-sandbox-secrets-get) | Show the secrets attached to a sandbox and whether they are applied |
| [`daytona sandbox secrets set`](#daytona-sandbox-secrets-set) | Replace the set of secrets attached to a sandbox |

### daytona sandbox secrets get

Show the secrets attached to a sandbox and whether they are applied

Show the names of the project secrets attached to a sandbox, the environment variable each is injected under
(bindings, as name:variable), how far the sandbox has applied them, and the etag `set --if-match` takes.
Requires read:sandboxes and read:secrets.

```shell
daytona sandbox secrets get <sandbox>
```

### daytona sandbox secrets set

Replace the set of secrets attached to a sandbox

Replace the whole set of project secrets attached to a sandbox: names left out are detached, --clear detaches
every one. Unchanged names stay attached. Requires write:sandboxes and read:secrets.

```shell
daytona sandbox secrets set <sandbox> [flags]
```

__Examples__

```shell
daytona sandbox secrets set <sandbox> --secret GITHUB_TOKEN --secret NPM_TOKEN
daytona sandbox secrets set <sandbox> --clear --if-match <etag>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--clear` |  | `bool` |  | detach every secret |
| `--if-match` |  | `string` |  | the etag of the secrets you read (from 'get'): the update is refused with 412 if it changed since; omitted, the current etag is read just before the write, so the command replaces whatever is current |
| `--secret` |  | `stringArray` |  | project secret name to attach (repeatable); the list replaces the current one |

### daytona sandbox session

Run commands in persistent shell sessions

A shell session is one persistent shell in the sandbox. Its commands run one at a time, in order, and the
working directory, exported variables and shell functions carry over between them. The session's --cwd
and --env apply to every command. Sessions do not survive a sandbox stop or start.

```shell
daytona sandbox session
```

__Examples__

```shell
daytona sandbox session create sbx-123 --cwd /workspace
daytona sandbox session run sbx-123 <session-id> -- 'cd app && export MODE=dev'
daytona sandbox session run sbx-123 <session-id> -- 'echo $MODE in $PWD'
daytona sandbox session delete sbx-123 <session-id>
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona sandbox session commands`](#daytona-sandbox-session-commands) | List the commands run in a shell session |
| [`daytona sandbox session create`](#daytona-sandbox-session-create) | Start a shell session |
| [`daytona sandbox session delete`](#daytona-sandbox-session-delete) | End a shell session and delete it |
| [`daytona sandbox session get`](#daytona-sandbox-session-get) | Fetch a shell session |
| [`daytona sandbox session list`](#daytona-sandbox-session-list) | List shell sessions in a sandbox |
| [`daytona sandbox session run`](#daytona-sandbox-session-run) | Run a command in a shell session |
| [`daytona sandbox session start`](#daytona-sandbox-session-start) | Queue a command in a shell session without waiting |

### daytona sandbox session commands

List the commands run in a shell session

Lists the commands of one session, oldest first (sandbox process list --session-id with the session's id). A command's logs are kept for a while after it exits.

```shell
daytona sandbox session commands <sandbox-id> <session-id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--state` |  | `string` |  | filter by running\|terminal\|all |

### daytona sandbox session create

Start a shell session

Starts one persistent shell and prints its process record; its id is the session id the other session
commands take (a --name works in its place while the session runs). --cwd and --env apply to every
command run in the session. --shell must be a POSIX shell (bash, sh, dash, zsh, ksh) on Linux and macOS.

```shell
daytona sandbox session create <sandbox-id> [flags]
```

__Examples__

```shell
daytona sandbox session create sbx-123 --cwd /workspace --env MODE=dev
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--cwd` |  | `string` |  | working directory of the shell, for every command in the session |
| `--env` |  | `stringArray` |  | environment variable for every command in the session (KEY=VALUE, repeatable); those commands and everything they start can read it, so attach HTTPS API credentials to the sandbox as project secrets |
| `--login` |  | `bool` |  | start a login shell |
| `--name` |  | `string` |  | live name of the session while it runs (\[A-Za-z0-9._-\], 1-128 characters, not . or ..); usable in place of its id |
| `--shell` |  | `string` |  | shell to run, a path or a name (a POSIX shell on Linux and macOS; default: the sandbox's) |
| `--tag` |  | `string` |  | tag the session (\[A-Za-z0-9._-\], 1-128 characters, not . or ..); its commands carry the same tag |

### daytona sandbox session delete

End a shell session and delete it

Ends the session's shell, including a command still running in it, and deletes the session with every
command record and log. Prints \{"id", "deleted": true\}. A process that is not a session is refused.
It asks for confirmation at a terminal; off a terminal it needs --yes (or DAYTONA_YES=1).

```shell
daytona sandbox session delete <sandbox-id> <session-id>
```

__Examples__

```shell
daytona sandbox session delete sbx-123 <session-id> --yes
```

### daytona sandbox session get

Fetch a shell session

Prints the session's process record, including the shell's current working directory.

```shell
daytona sandbox session get <sandbox-id> <session-id>
```

### daytona sandbox session list

List shell sessions in a sandbox

Lists the sandbox's shell sessions (sandbox process list --kind session).

```shell
daytona sandbox session list <sandbox-id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--state` |  | `string` |  | filter by running\|terminal\|all |

### daytona sandbox session run

Run a command in a shell session

Runs a command in the session's shell, streams its output, and exits with its exit code, like sandbox exec.
The words after -- are joined with spaces into one shell command (quote it to keep it as written), and
the command waits for any command queued ahead of it. A piped stdin is the command's input. The command runs
inside the session's shell, so `exit` ends the session; use `return N` to end only the command. --timeout only
limits the client wait; --execution-timeout stops the command (its clock starts when the command starts);
the session survives unless the command is still running 5s after the deadline, which ends the session.
Interrupting the CLI signals the command with INT, escalating to KILL after 1s;
the session survives.

```shell
daytona sandbox session run <sandbox-id> <session-id> -- <command> [args...] [flags]
```

__Examples__

```shell
daytona sandbox session run sbx-123 <session-id> -- 'cd /tmp && export X=1'
daytona sandbox session run sbx-123 <session-id> -- echo '$X' in '$PWD'
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--execution-timeout` |  | `duration` |  | server-side execution deadline (positive Go duration, rounded up to milliseconds); a command still running 5s after it ends the session |
| `--name` |  | `string` |  | live name of the command while it runs (\[A-Za-z0-9._-\], 1-128 characters, not . or ..) |
| `--timeout` |  | `DURATION` | `10m` | how long the command may run before the CLI stops waiting (Go duration; exit 8); the command keeps running |

### daytona sandbox session start

Queue a command in a shell session without waiting

Queues a command in the session's shell and prints its process record without waiting for it. Read its
output with sandbox process logs, wait for it with sandbox process wait, and interrupt it with sandbox
process signal \<sandbox-id\> \<process-id\> INT (the session survives). The words after -- are joined with
spaces into one shell command. Its logs are kept for a while after it exits.

```shell
daytona sandbox session start <sandbox-id> <session-id> -- <command> [args...] [flags]
```

__Examples__

```shell
daytona sandbox session start sbx-123 <session-id> -- 'npm run build > build.log 2>&1'
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--execution-timeout` |  | `duration` |  | server-side execution deadline (positive Go duration, rounded up to milliseconds); a command still running 5s after it ends the session |
| `--name` |  | `string` |  | live name of the command while it runs (\[A-Za-z0-9._-\], 1-128 characters, not . or ..) |

### daytona sandbox ssh

Open SSH through the sandbox gateway

Execs the system ssh binary against the sandbox SSH gateway. CLI flags go before the sandbox id; everything after it is passed to ssh. Extra SSH flags are forwarded before the destination; any remaining arguments become the remote command.

```shell
daytona sandbox ssh [flags] <sandbox-id> [ssh-args...] [command]
```

### daytona sandbox start

Start a sandbox

Only a persistent sandbox can stop, start again, pause, resume or fork (its class decides which of these it supports); on one that is not, the API answers 409 (exit code 6).
Start cold boots a stopped or paused sandbox from its disk, discarding saved memory and running processes; use `sandbox resume` to preserve memory and processes.
Start always submits a request after resolving the sandbox and confirming any Mac purchase. The API decides whether it is allowed, including conflicts for running or transitioning sandboxes (exit code 6); there is no local no-op or joining an existing start.
A start that finds no capacity waits in the queue for up to --queue-timeout (server default one day, capped by the deployment). If it times out there, the sandbox returns to stopped with its data and the command exits 8. `sandbox stop` cancels a pending start and keeps the data; Ctrl-C or the end of --timeout only stops waiting (exit code 8 for --timeout), and the start continues.
API capacity refusals (503, or 429 except LIMIT_EXCEEDED) retry within --timeout; refused attempts and retry pauses reduce the readiness budget; --no-wait submits once.
Create a persistent sandbox with `sandbox create --persistent` or `sandbox create-macos --persistent`.

```shell
daytona sandbox start <id> [flags]
```

__Examples__

```shell
daytona sandbox start <id>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--queue-timeout` |  | `DURATION` |  | how long the start may wait in the queue for capacity (Go duration; max = the deployment's maximum); server default one day, capped by the deployment. When it passes the sandbox returns to stopped with its data (exit code 8); 'daytona sandbox stop' cancels a pending start |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona sandbox stop

Stop a sandbox

Only a persistent sandbox can stop, start again, pause, resume or fork (its class decides which of these it supports); on one that is not, the API answers 409 (exit code 6).
Stop also cancels a pending start, resume or restart: the sandbox returns to stopped (paused for a pending resume) and keeps its data.
Create a persistent sandbox with `sandbox create --persistent` or `sandbox create-macos --persistent`.

```shell
daytona sandbox stop <id> [flags]
```

__Examples__

```shell
daytona sandbox stop <id>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona sandbox update

Update sandbox labels or lifecycle

Update sandbox labels or lifecycle policy. Labels are replaced, not merged, except the name label:
labels.name (stamped by a named create) is kept unless the new set names it, and then it must match the sandbox name.
--file takes \{"labels": \{...\}, "lifecycle_policy": \{...\}\}; any other top-level key is rejected.

```shell
daytona sandbox update <id> [flags]
```

__Examples__

```shell
daytona sandbox update <id> --label env=dev
daytona sandbox update <id> --idle-timeout 30m --on-idle-timeout delete
daytona sandbox update <id> --idle-timeout off
daytona sandbox update <id> --wake-on-request=false
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--clear-labels` |  | `bool` |  | remove every label except the name label |
| `--file` | `-f` | `PATH` |  | JSON body \{"labels": \{...\}, "lifecycle_policy": \{...\}\} from a file (or - for stdin); explicit flags override its fields |
| `--idle-timeout` |  | `DURATION` |  | idle time (Go duration, at least 1m) until --on-idle-timeout fires; off clears the idle expiry |
| `--label` |  | `stringArray` |  | replacement label KEY=VALUE (repeatable) |
| `--lifecycle-timeout` |  | `DURATION` |  | wall-clock lifetime (Go duration, e.g. 2h) until --on-lifecycle-timeout fires; restarts the countdown from now |
| `--on-idle-timeout` |  | `ACTION` |  | action when --idle-timeout elapses: delete, stop on persistent non-GPU, or pause on persistent Linux |
| `--on-lifecycle-timeout` |  | `ACTION` |  | action when --lifecycle-timeout elapses: delete, stop on persistent non-GPU, or pause on persistent Linux |
| `--wake-on-request` |  | `bool` |  | start or resume on authenticated toolbox, SSH and private-preview requests (persistent Linux only); use =false to turn off |

### daytona sandbox usage

Deprecated: read sandbox usage

Deprecated: the API has retired this endpoint and answers 410 GONE, with a message naming the analytics API routes that return a sandbox's resource readings and billed usage. The command is removed in 3.0.

```shell
daytona sandbox usage <id>
```

__Examples__

```shell
daytona sandbox usage <id>
```

### daytona sandbox wait

Wait for a sandbox status

Wait for a sandbox to reach a settled status: running, stopped, paused or deleted.
The SDK state names started (running) and destroyed (deleted) are accepted too.

```shell
daytona sandbox wait <id> [flags]
```

__Examples__

```shell
daytona sandbox wait <id> --for running
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--for` |  | `STATUS` | `running` | status to wait for: running, stopped, paused or deleted (or the SDK names started, destroyed) |
| `--timeout` |  | `DURATION` | `10m` | how long to wait (Go duration) |

## daytona snapshot

Manage snapshots

```shell
daytona snapshot
```

__Examples__

```shell
daytona snapshot create <sandbox> --name before-upgrade
daytona snapshot list --all
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona snapshot create`](#daytona-snapshot-create) | Create a snapshot |
| [`daytona snapshot delete`](#daytona-snapshot-delete) | Delete a snapshot |
| [`daytona snapshot get`](#daytona-snapshot-get) | Get one snapshot |
| [`daytona snapshot list`](#daytona-snapshot-list) | List snapshots |

### daytona snapshot create

Create a snapshot

Create a Linux memory snapshot with memory and disk. For disk-only capture, use `daytona image capture`.
A sandbox still starting is retried for up to 30 seconds before the snapshot is accepted.
Requires write:snapshots and write:sandboxes.

```shell
daytona snapshot create <sandbox> [flags]
```

__Examples__

```shell
daytona snapshot create <sandbox> --name before-upgrade
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--file` | `-f` | `PATH` |  | JSON request body from a file (or - for stdin); explicit flags override its fields |
| `--name` |  | `string` |  | snapshot name |
| `--no-wait` |  | `bool` |  | return once the server accepts the operation instead of waiting for it to finish |
| `--timeout` |  | `DURATION` | `10m` | how long to wait for the operation to finish (Go duration); the server keeps working after it |

### daytona snapshot delete

Delete a snapshot

Delete a snapshot by id or name; the acknowledgement repeats the reference as given.
A 409 SANDBOX_TRANSITION_IN_PROGRESS (the only sandboxes still using it are being deleted) is retried for up to 30 seconds; a plain 409 CONFLICT fails at once.

```shell
daytona snapshot delete <id-or-name>
```

__Examples__

```shell
daytona snapshot delete <id-or-name> --yes
```

### daytona snapshot get

Get one snapshot

Get one snapshot by its id or its name. The name search is reserved for the search route: read a snapshot named search by its id.

```shell
daytona snapshot get <id-or-name>
```

__Examples__

```shell
daytona snapshot get <id>
daytona snapshot get saved-state
```

### daytona snapshot list

List snapshots

```shell
daytona snapshot list [flags]
```

__Examples__

```shell
daytona snapshot list --limit 20
daytona snapshot list --sandbox <sandbox-id>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |
| `--name` |  | `string` |  | filter by exact snapshot name (an explicit empty name is sent as name=, as the Python and TypeScript SDKs send it) |
| `--sandbox` |  | `string` |  | filter by source sandbox id |

## daytona volume

Manage volumes

```shell
daytona volume
```

__Examples__

```shell
daytona volume create data
daytona volume list
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona volume create`](#daytona-volume-create) | Create a volume |
| [`daytona volume delete`](#daytona-volume-delete) | Delete a volume |
| [`daytona volume get`](#daytona-volume-get) | Get one volume |
| [`daytona volume list`](#daytona-volume-list) | List volumes |

### daytona volume create

Create a volume

Without --type the server chooses the volume's type.
The positional \<name\> is required even with --file, and it replaces any name in the file.

```shell
daytona volume create <name> [flags]
```

__Examples__

```shell
daytona volume create data
daytona volume create data --type disk --size-gib 200
daytona volume create data --type bucket
daytona volume create data --type bucket --bucket corp-data --bucket-region us-east-1 --access-key-secret AWS_KEY --secret-key-secret AWS_SECRET
daytona volume create data --type bucket --bucket corp-data --bucket-region us-east-1 --role-arn arn:aws:iam::123456789012:role/daytona-bucket
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--access-key-secret` |  | `string` |  | project secret name holding the bucket access key |
| `--bucket` |  | `string` |  | customer bucket name; on --type bucket, omitting this creates a platform-owned bucket volume |
| `--bucket-region` |  | `string` |  | region of a customer bucket (the S3 region, not a Daytona region) |
| `--endpoint` |  | `string` |  | S3 endpoint URL for a customer bucket |
| `--file` | `-f` | `PATH` |  | JSON request body from a file (or - for stdin); explicit flags override its fields |
| `--path-style` |  | `bool` |  | use path-style S3 addressing for a customer bucket |
| `--prefix` |  | `string` |  | bucket prefix |
| `--role-arn` |  | `string` |  | IAM role Daytona assumes to reach an AWS bucket, with your organization ID as the external ID (instead of the secret flags) |
| `--secret-key-secret` |  | `string` |  | project secret name holding the bucket secret key |
| `--size-gib` |  | `int32` |  | volume size in GiB (disk volumes only; default: the server's) |
| `--type` |  | `string` |  | volume type: disk\|bucket (default: chosen by the server) |

### daytona volume delete

Delete a volume

Delete a volume by id or name. It prints the accepted deletion, or an acknowledgement repeating the reference as given when the API answers with no operation.

```shell
daytona volume delete <id-or-name>
```

__Examples__

```shell
daytona volume delete <id-or-name> --yes
```

### daytona volume get

Get one volume

Get one volume by its vol_… id or its name.

```shell
daytona volume get <id-or-name>
```

__Examples__

```shell
daytona volume get vol_123
daytona volume get data
```

### daytona volume list

List volumes

```shell
daytona volume list [flags]
```

__Examples__

```shell
daytona volume list --limit 50
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |
