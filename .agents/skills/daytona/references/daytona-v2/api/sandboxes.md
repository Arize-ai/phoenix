# Daytona API: sandboxes

Create, inspect, and manage sandboxes.

## Contents

- [Get the sandbox event stream](#get-the-sandbox-event-stream)
- [Mint a sandbox event ticket](#mint-a-sandbox-event-ticket)
- [List sandboxes](#list-sandboxes)
- [Create a sandbox](#create-a-sandbox)
- [Wait for sandboxes](#wait-for-sandboxes)
- [Create a sandbox from a snapshot](#create-a-sandbox-from-a-snapshot)
- [Create a GPU sandbox](#create-a-gpu-sandbox)
- [Create a macOS sandbox](#create-a-macos-sandbox)
- [Search sandboxes](#search-sandboxes)
- [Get a sandbox](#get-a-sandbox)
- [Delete a sandbox](#delete-a-sandbox)
- [Mint a sandbox access token](#mint-a-sandbox-access-token)
- [Sign a sandbox access URL](#sign-a-sandbox-access-url)
- [Get a sandbox's build logs URL](#get-a-sandboxs-build-logs-url)
- [Get sandbox console logs](#get-sandbox-console-logs)
- [Sign a sandbox file URL](#sign-a-sandbox-file-url)
- [Fork a sandbox](#fork-a-sandbox)
- [Get the sandbox identity tokens](#get-the-sandbox-identity-tokens)
- [Set the sandbox identity tokens](#set-the-sandbox-identity-tokens)
- [Set sandbox labels](#set-sandbox-labels)
- [Update a sandbox lifecycle policy](#update-a-sandbox-lifecycle-policy)
- [Get sandbox logs](#get-sandbox-logs)
- [Get the sandbox network policy](#get-the-sandbox-network-policy)
- [Set a sandbox network policy](#set-a-sandbox-network-policy)
- [Pause a sandbox](#pause-a-sandbox)
- [Get the sandbox process exit action](#get-the-sandbox-process-exit-action)
- [Create a sandbox process exit action](#create-a-sandbox-process-exit-action)
- [Delete the sandbox process exit action](#delete-the-sandbox-process-exit-action)
- [Reset a sandbox idle timer](#reset-a-sandbox-idle-timer)
- [Resize a sandbox](#resize-a-sandbox)
- [Restart a sandbox](#restart-a-sandbox)
- [Resume a sandbox](#resume-a-sandbox)
- [Get the sandbox secrets](#get-the-sandbox-secrets)
- [Set the sandbox secrets](#set-the-sandbox-secrets)
- [Rotate a sandbox signing key](#rotate-a-sandbox-signing-key)
- [Start a sandbox](#start-a-sandbox)
- [Stop a sandbox](#stop-a-sandbox)

## Get the sandbox event stream

`GET /events/{region}`

Opens a WebSocket that streams sandbox state changes. Mint a ticket with `POST /events/{region}/ticket` at the same base URL and request the subprotocols `daytona.events.v1, daytona.ticket.<ticket>` in the `Sec-WebSocket-Protocol` header; the server answers 101 with `daytona.events.v1`, and a missing, expired or already used ticket answers 401. Then send `{"type":"subscribe","ids":[{"id":"<sandbox ID>"}]}` text frames: each ID is answered with a `snapshot` frame carrying its current `status` and `version`, or an `error` frame, and then with an `event` frame for each change.

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `region` | path | string | Yes | The region ID of the sandboxes to stream, as listed by `GET /regions` (a region-tagged sandbox ID ends with it), or `_` when sandbox IDs carry no region |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 101 | The sandbox event stream |  |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Region not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The sandbox event stream is temporarily unavailable (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Mint a sandbox event ticket

`POST /events/{region}/ticket`

Returns a single-use ticket that opens the sandbox event stream at `GET /events/{region}`, valid for `expires_in_ms` after it is minted. Send both requests to the same base URL: the `api_base_url` that `GET /regions` lists for the region. Present the ticket in the `Sec-WebSocket-Protocol` header as `daytona.events.v1, daytona.ticket.<ticket>`; it is not accepted as a bearer token or a query parameter.

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `region` | path | string | Yes | The region ID of the sandboxes to stream, as listed by `GET /regions` (a region-tagged sandbox ID ends with it), or `_` when sandbox IDs carry no region |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox event ticket | [SandboxEventTicket](./schemas.md#sandboxeventticket) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Region not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The sandbox event ticket is temporarily unavailable (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## List sandboxes

`GET /sandboxes`

Deprecated: use `GET /sandboxes/search` to list the project's sandboxes.

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `limit` | query | integer (int64) | No | Maximum number of items to return, 1–200 (default 100). A value below 1 is treated as 1, and a value above 200 as 200. |
| `cursor` | query | string | No | Opaque continuation token returned as `next_cursor` by a previous request |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The page of sandboxes | [SandboxPage](./schemas.md#sandboxpage) (`application/json`) |
| 400 | The cursor is invalid (`BAD_REQUEST`). The limit or cursor is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 410 | This deployment serves sandbox lists from search; use the search route named in the error's replacement field (`GONE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Create a sandbox

`POST /sandboxes`

Creates a Linux sandbox when Linux sandboxes are available to the organization.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Request Body

`application/json`: [CreateSandboxRequest](./schemas.md#createsandboxrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `cores_max` | number (double) \| null | No | Maximum CPU, in cores (1 core = 2 vCPUs): the size the sandbox boots at. A positive multiple of 0.5, up to 64 cores and your organization's plan limit. Defaults to 16 cores, or to `cpu` rounded up to a multiple of 0.5 when that is larger, within the same limits. |
| `cpu` | number (double) \| null | No | Reserved CPU, in cores (1 core = 2 vCPUs). |
| `cpu_arch` | string \| null | No | The CPU architecture the sandbox requires. Omit it to use the region default — unless the image was imported from Daytona v0 and `cpu_type` is omitted too, in which case the architecture that image was imported for is used. |
| `cpu_type` | string \| null | No | Preferred CPU type. |
| `create_timeout_seconds` | integer (int64) \| null | No | Seconds allowed for the sandbox to reach `running`. Defaults to 86400 (one day) where timed-out creates are kept, otherwise 3600 (one hour); `-1` uses the maximum. |
| `desktop` | [DesktopConfig](./schemas.md#desktopconfig) | No | Provision a Linux desktop. An empty object selects XFCE at 1280×720. Requires desktop creates to be enabled. Boot limits must be at least 1 core and 2048 MiB for XFCE, or 2 cores and 8192 MiB for GNOME. |
| `disk_max_mib` | integer (int32) \| null | No | Per-sandbox disk limit in MiB, up to the most disk a sandbox can have and your organization's plan limit. Defaults to 256 GiB (262144 MiB), or to `disk_mib` when that is larger, within the same limits; when restoring a snapshot, it must equal the captured disk size or be absent. |
| `disk_mib` | integer (int32) \| null | No | Writable disk size in MiB. |
| `env` | map of string | No | Sandbox-specific environment variables (real values, verbatim). Names must be POSIX-ish identifiers (`[A-Za-z_][A-Za-z0-9_]*`). Names the platform reserves for its own use, including every `DAYTONA_*` name other than `DAYTONA_API_URL`, `DAYTONA_OTEL_ENDPOINT` and `DAYTONA_DOCKER_START` (so `DAYTONA_SANDBOX_TOKEN` too), fail the create with 400 naming the key. |
| `idempotency_key` | string \| null | No | Key used to replay the same create operation safely. |
| `identity` | null \| [SandboxIdentitySettings](./schemas.md#sandboxidentitysettings) | No | The sandbox's identity token fetch endpoint (`fetch`). Requires permission to read the project's secrets when set. |
| `identity_tokens` | array of [SandboxIdentityToken](./schemas.md#sandboxidentitytoken) | No | Identity token bindings: each puts a placeholder in an environment variable of the sandbox, which a request to one of the binding's `allowed_domains` carries replaced by a short-lived identity token. Requires permission to read the project's secrets. |
| `image` | string \| null | No | Image name or `img_…` id. Omit to boot the platform default image. |
| `kvm` | boolean | No | Whether the sandbox gets nested virtualization: it boots with `/dev/kvm`, so it can run virtual machines of its own. Requires kvm sandboxes to be enabled for the organization. A kvm sandbox cannot be persistent and cannot have volumes, project secrets, a desktop or a network policy. Defaults to `false`. |
| `labels` | map of string | No | User-defined labels. |
| `lifecycle_policy` | null \| [UpdateSandboxLifecyclePolicyRequest](./schemas.md#updatesandboxlifecyclepolicyrequest) | No | Automatic timeout and idle-expiry behavior. |
| `memory_max_mib` | integer (int32) \| null | No | Per-sandbox memory limit in MiB. Defaults to the most memory a sandbox can have. |
| `memory_mib` | integer (int32) \| null | No | Reserved memory in MiB. |
| `name` | string \| null | No | Sandbox name. A name is generated when omitted. |
| `network_policy` | null \| [SetSandboxNetworkPolicyRequest](./schemas.md#setsandboxnetworkpolicyrequest) | No | Outbound network rules applied to the sandbox. |
| `persistent` | boolean | No | Whether the sandbox keeps its disk across stop and start and its memory across pause and resume. Linux stop, start, pause, resume and fork require a persistent sandbox. Defaults to `false`. |
| `ports` | array of [PortMapping](./schemas.md#portmapping) | No | Ports exposed when the sandbox starts. |
| `region_id` | string \| null | No | The region to create the sandbox in. Any listed region, including `earth` (anywhere). When omitted: the project's default region, then the organization's, then `earth`. |
| `secrets` | array of [SandboxSecretAttachment](./schemas.md#sandboxsecretattachment) | No | Project secrets to attach. Each is a secret name, injected under an environment variable of the same name, or an object that names the variable: `{"name": "tenant-a-openai", "env": "OPENAI_API_KEY"}`. |
| `spot` | boolean | No | Whether to use discounted interruptible capacity. Defaults to `false`. |
| `user` | string \| null | No | Default operating-system user. |
| `volumes` | array of [VolumeMount](./schemas.md#volumemount) | No | Volumes mounted in the sandbox. |
| `wait_seconds` | integer (int64) \| null | No | Seconds to wait before returning. Defaults to 3; `0` returns immediately. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox create | [SandboxCreateOperation](./schemas.md#sandboxcreateoperation) (`application/json`) |
| 400 | The body, create timeout, or wait duration is invalid (`BAD_REQUEST`, `CREATE_TTL_OUT_OF_RANGE`, or `DEFAULT_IMAGE_NOT_CONFIGURED` when no image is given and no default image is set) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 402 | The organization is suspended (`ORG_SUSPENDED`), or the project reached its monthly budget (`PROJECT_BUDGET_EXCEEDED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The required permission is missing (`FORBIDDEN`). The requested sandbox configuration is unavailable to the organization (`FEATURE_NOT_ENABLED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Image not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The image or requested sandbox configuration conflicts with the request (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 413 | The request body is too large (`CREATE_BODY_TOO_LARGE`). The request metadata is too large (`PAYLOAD_TOO_LARGE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Sandbox creation is temporarily unavailable (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Wait for sandboxes

`GET /sandboxes/batch-wait`

Timestamps may briefly trail `status` after a status change.

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `ids` | query | string | Yes | Comma-separated sandbox IDs. At most 200 IDs are accepted. |
| `wait` | query | string | No | Block until the resource reaches this status or a terminal status. Omit to return immediately. |
| `wait_exact` | query | string | No | Exact status to wait for. Other terminal states do not satisfy it. |
| `timeout_ms` | query | integer (int64) | No | Maximum time to block, in milliseconds. Default 30000, maximum 60000. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandboxes | [SandboxList](./schemas.md#sandboxlist) (`application/json`) |
| 400 | The ID list is empty or exceeds 200 entries, or the wait target is not a sandbox status (`BAD_REQUEST`). The query string is longer than 12,288 bytes (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Create a sandbox from a snapshot

`POST /sandboxes/from-snapshot`

Creates a Linux sandbox from a snapshot when Linux sandboxes are available to the organization.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Request Body

`application/json`: [CreateSandboxFromSnapshotRequest](./schemas.md#createsandboxfromsnapshotrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `create_timeout_seconds` | integer (int64) \| null | No | Seconds allowed for the sandbox to reach `running`. Defaults to 86400 (one day) where timed-out creates are kept, otherwise 3600 (one hour); `-1` uses the maximum. |
| `idempotency_key` | string \| null | No | Key used to replay the same create operation safely. |
| `labels` | map of string | No | User-defined labels. |
| `lifecycle_policy` | null \| [UpdateSandboxLifecyclePolicyRequest](./schemas.md#updatesandboxlifecyclepolicyrequest) | No | Automatic timeout and idle-expiry behavior. |
| `name` | string \| null | No | Sandbox name. A name is generated when omitted. |
| `ports` | array of [PortMapping](./schemas.md#portmapping) | No | Ports exposed when the sandbox starts. |
| `region_id` | string \| null | No | The region to create the sandbox in. When omitted, the snapshot's region. |
| `snapshot` | string | Yes | Snapshot name or `snap_…` id. Required. |
| `wait_seconds` | integer (int64) \| null | No | Seconds to wait before returning. Defaults to 3; `0` returns immediately. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox create from a snapshot | [SandboxCreateOperation](./schemas.md#sandboxcreateoperation) (`application/json`) |
| 400 | The body, region, create timeout, or wait duration is invalid (`BAD_REQUEST` or `CREATE_TTL_OUT_OF_RANGE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 402 | The organization is suspended (`ORG_SUSPENDED`), or the project reached its monthly budget (`PROJECT_BUDGET_EXCEEDED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The required permission is missing (`FORBIDDEN`). Linux sandboxes are unavailable to the organization (`FEATURE_NOT_ENABLED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Snapshot not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The snapshot is not ready (`SNAPSHOT_NOT_READY`) or conflicts with the request (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 413 | The request body is too large (`CREATE_BODY_TOO_LARGE`). The request metadata is too large (`PAYLOAD_TOO_LARGE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Sandbox creation is temporarily unavailable (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Create a GPU sandbox

`POST /sandboxes/gpu`

Creates a GPU sandbox when GPU sandboxes are available to the organization.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Request Body

`application/json`: [CreateGpuSandboxRequest](./schemas.md#creategpusandboxrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `cores_max` | number (double) \| null | No | Maximum CPU, in cores (1 core = 2 vCPUs): the size the sandbox boots at. A positive multiple of 0.5, at most the per-card bound (8 cores by default) times `gpu`; absent => that maximum. With `gpu_type` `gb10`, the CPU sandbox cap instead. Set equal to `cpu` for a fixed shape. |
| `cpu` | number (double) \| null | No | Reserved CPU, in cores (1 core = 2 vCPUs). Absent => 8 (16 vCPUs); with `gpu_type` `gb10`, the CPU sandbox default. |
| `create_timeout_seconds` | integer (int64) \| null | No | Seconds allowed for the sandbox to reach `running`. Defaults to 86400 (one day) where timed-out creates are kept, otherwise 3600 (one hour); `-1` uses the maximum. |
| `disk_max_mib` | integer (int32) \| null | No | Disk limit in MiB: the writable layer's size, at most the per-card bound (1048576, 1 TiB, by default) times `gpu`; absent => that maximum. With `gpu_type` `gb10`, the CPU sandbox cap instead. When the image is a disk capture, it must equal the captured disk size or be absent. |
| `disk_mib` | integer (int32) \| null | No | Reserved disk in MiB. Absent => 524288 (512 GiB); with `gpu_type` `gb10`, the CPU sandbox default. |
| `env` | map of string | No | Environment variables defined when the sandbox is created. |
| `gpu` | integer (int32) | Yes | Number of GPUs passed through to the sandbox's virtual machine. Each one is a whole card that no other sandbox uses. Must be 1 with `gpu_type` `gb10`, which takes a whole DGX Spark. |
| `gpu_type` | null \| [GpuTypeSelector](./schemas.md#gputypeselector) | No | The GPU type to run on, or several in order of preference. Absent means any type the platform offers by default. An unknown type is a 400 that lists the valid ones. `gb10` takes a whole DGX Spark (one container with its one GPU) and cannot be listed with other types. |
| `idempotency_key` | string \| null | No | Key used to replay the same create operation safely. |
| `identity` | null \| [SandboxIdentitySettings](./schemas.md#sandboxidentitysettings) | No | The sandbox's identity token fetch endpoint (`fetch`). Requires permission to read the project's secrets when set. |
| `identity_tokens` | array of [SandboxIdentityToken](./schemas.md#sandboxidentitytoken) | No | Identity token bindings: each puts a placeholder in an environment variable of the sandbox, which a request to one of the binding's `allowed_domains` carries replaced by a short-lived identity token. Requires permission to read the project's secrets. Not supported with `gpu_type` `gb10`. |
| `image` | string | Yes | Image ID or name. |
| `labels` | map of string | No | User-defined labels. |
| `lifecycle_policy` | null \| [UpdateSandboxLifecyclePolicyRequest](./schemas.md#updatesandboxlifecyclepolicyrequest) | No | Automatic timeout and idle-expiry behavior. |
| `memory_max_mib` | integer (int32) \| null | No | Memory limit in MiB. The guest holds all of its memory from boot, so its limit is `memory_mib`: when given, it must equal an explicit `memory_mib`. |
| `memory_mib` | integer (int32) \| null | No | Reserved memory in MiB: the guest's size, at least 2048 per GPU card by default. Absent => 196608 (192 GiB); with `gpu_type` `gb10`, the CPU sandbox default and no per-card minimum. |
| `name` | string \| null | No | Sandbox name. A name is generated when omitted. |
| `network_policy` | null \| [SetSandboxNetworkPolicyRequest](./schemas.md#setsandboxnetworkpolicyrequest) | No | Outbound network rules applied to the sandbox. |
| `ports` | array of [PortMapping](./schemas.md#portmapping) | No | Ports exposed when the sandbox starts. |
| `region_id` | string \| null | No | The region to create the sandbox in. Any listed region, including `earth` (anywhere). When omitted: the project's own region if it has one, else `earth`. Where region-less GPU creates are not placed across regions, an omitted region is the project's default region, then the organization's, then `earth`. |
| `secrets` | array of [SandboxSecretAttachment](./schemas.md#sandboxsecretattachment) | No | Project secrets to attach. Each is a secret name, injected under an environment variable of the same name, or an object that names the variable: `{"name": "tenant-a-openai", "env": "OPENAI_API_KEY"}`. |
| `user` | string \| null | No | Default operating-system user. |
| `volumes` | array of [VolumeMount](./schemas.md#volumemount) | No | Bucket volumes to mount before the sandbox's entrypoint starts. A disk volume is a 400. |
| `wait_seconds` | integer (int64) \| null | No | Seconds to wait before returning. Defaults to 3; `0` returns immediately. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the GPU sandbox create | [SandboxCreateOperation](./schemas.md#sandboxcreateoperation) (`application/json`) |
| 400 | The body, create timeout, or wait duration is invalid, the GPU type is unknown, the GPU count is above what the type allows, the memory request is below the per-GPU minimum, or no GPU machine in the region could ever hold the request (`BAD_REQUEST` or `CREATE_TTL_OUT_OF_RANGE`), or the network policy's domain rules explicitly disable default deny (`NETWORK_POLICY_DOMAINS_REQUIRE_BLOCK_ALL`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 402 | The organization is suspended (`ORG_SUSPENDED`), the project reached its monthly budget (`PROJECT_BUDGET_EXCEEDED`), or the organization has no paid balance that covers GPU usage (`INSUFFICIENT_BALANCE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The organization does not have GPU sandboxes available (`FEATURE_NOT_ENABLED`), or its GPU access is under review (`GPU_ACCESS_UNDER_REVIEW`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Image not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The image or requested sandbox configuration conflicts with the request (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 413 | The request body is too large (`CREATE_BODY_TOO_LARGE`). The request metadata is too large (`PAYLOAD_TOO_LARGE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | The organization GPU limit could not be verified (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Sandbox creation is temporarily unavailable, or every DGX Spark in the region holds a sandbox: a DGX Spark runs one sandbox at a time, so retry after one is deleted (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Create a macOS sandbox

`POST /sandboxes/macos`

Creates a macOS sandbox on a Mac reservation of the organization. The sizes of the sandboxes on one Mac must fit that Mac. An accepted create can wait for space on a Mac until `create_timeout_seconds`.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Request Body

`application/json`: [CreateMacosSandboxRequest](./schemas.md#createmacossandboxrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `auto_renew` | boolean \| null | No | With `reservation: "new"` only: whether the bought reservation renews itself while a sandbox is active on it. Defaults to the organization's auto-reserve setting. |
| `ca_certificates` | array of string | No | CA certificates to trust for TLS in this sandbox, each one PEM-encoded X.509 certificate. Processes the sandbox's daemon starts trust them through `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`, `GIT_SSL_CAINFO` and `DENO_CERT`, and the platform's egress proxy trusts them for this sandbox's upstream connections. Apps that use the macOS system trust store do not trust them. At most 4. |
| `cores` | integer (int32) \| null | No | CPU cores for this sandbox, at least 4. A Mac core is one CPU of the Mac (Apple Silicon has no SMT). Omitted or null uses the Mac model's default size (`default_size` in `GET /mac-models`). |
| `create_timeout_seconds` | integer (int64) \| null | No | Seconds allowed for the sandbox to reach `running`. Defaults to 86400 (one day) where timed-out creates are kept, otherwise 3600 (one hour); a create from an image that is converted on the Mac first defaults to 86400. `-1` uses the maximum. A reservation that this create bought stays bought and charged after the create times out. |
| `disk_mib` | integer (int32) \| null | No | Disk for this sandbox in MiB, macOS included, at least 81920. Omitted or null uses the Mac model's default size (`default_size` in `GET /mac-models`). For a create from a captured image, omitted or null uses the image's `disk_mib`, and a smaller value returns 400 unless image disk sizes are enabled for the organization and the image's `disk_sizes` lists that size `ready`; a smaller size prepared for the image may be unavailable in a region other than the image's, where the 400 names the image's region. When the organization has image disk sizes and the Mac supports them, a create at a size listed `ready` in the image's `disk_sizes` boots without changing the disk; in a region other than the image's, the first boot at a larger size may still expand the disk. The disk and the disk volumes must fit the disk space of the sandbox's Mac (`sandbox_disk_mib` in `GET /mac-models`). |
| `env` | map of string | No | Sandbox-specific environment variables. Names must be valid environment variable names. |
| `idempotency_key` | string \| null | No | Idempotency key; the `Idempotency-Key` header wins if both are set. It also covers a reservation the create buys: a retry never buys two. |
| `identity` | null \| [SandboxIdentitySettings](./schemas.md#sandboxidentitysettings) | No | The sandbox's identity token fetch endpoint (`fetch`), as on the Linux create. Requires permission to read the project's secrets when set. |
| `identity_tokens` | array of [SandboxIdentityToken](./schemas.md#sandboxidentitytoken) | No | Identity token bindings, as on the Linux create: each puts a placeholder in an environment variable of the sandbox, which a request to one of the binding's `allowed_domains` carries replaced by a short-lived identity token. Requires permission to read the project's secrets. |
| `image` | string | Yes | The name or `img_…` ID of a platform macOS image such as `base-macos`, or a macOS image in this project. You can also use a named project image from another eligible region when regional sharing is enabled. |
| `labels` | map of string | No | User-defined labels. Not visible inside the sandbox. |
| `lifecycle_policy` | null \| [UpdateSandboxLifecyclePolicyRequest](./schemas.md#updatesandboxlifecyclepolicyrequest) | No | Sandbox lifecycle policy: idle stop and delete timeouts and a wall-clock deadline. Use `POST /sandboxes/{id}/pause` to pause a macOS sandbox. Project lifecycle defaults do not apply to macOS: omitted fields use platform defaults. |
| `memory_mib` | integer (int32) \| null | No | Memory for this sandbox in MiB, at least 4096. Omitted or null uses the Mac model's default size (`default_size` in `GET /mac-models`). |
| `model` | string \| null | No | With `reservation: "new"`, the ID of the Mac model to buy from `GET /mac-models`. Case and surrounding spaces are ignored. The sandbox starts on the Mac you buy. The API returns `400` if the sandbox cannot fit and `409 NO_MAC_AVAILABLE` if the model is unavailable. Omit `model` or pass null to buy the cheapest available model that fits. |
| `name` | string \| null | No | Optional sandbox name (defaults to `sandbox-<short-id>`). |
| `network_policy` | null \| [SetSandboxNetworkPolicyRequest](./schemas.md#setsandboxnetworkpolicyrequest) | No | Egress policy, as on the Linux create: enforced from the sandbox's first boot. Change it later with `PUT /sandboxes/{id}/network-policy`. |
| `persistent` | boolean | No | Keep the sandbox's disk and machine across stop and start, and its memory across pause and resume. A start can run on any Mac of the organization. After a start on a different Mac, iCloud asks the user to sign in again. A reservation end or a Mac failure stops a sandbox that has started and never deletes it. |
| `ports` | array of [PortMapping](./schemas.md#portmapping) | No | Ports exposed when the sandbox starts. |
| `region_id` | string \| null | No | The region to create the sandbox in. When omitted: the named reservation's region. Otherwise, when Macs are offered in exactly one region, that region; when they are offered in several, the project's or organization's default region if it is one of them, else `region_id` is required (`400 BAD_REQUEST`). With no Mac region offered, the project's default region, then the organization's, then `earth`. |
| `reservation` | string \| null | No | Pass a reservation ID to use only that Mac. Pass `"new"` to buy a new reservation. If omitted, the API uses a reservation that fits or follows the organization's auto-reserve setting. An accepted create can wait for space until `create_timeout_seconds`. |
| `secrets` | array of [SandboxSecretAttachment](./schemas.md#sandboxsecretattachment) | No | Project secrets to attach. Each is a secret name, injected under an environment variable of the same name, or an object that names the variable: `{"name": "tenant-a-openai", "env": "OPENAI_API_KEY"}`. Secret values are used only for requests to their allowed hosts. |
| `volumes` | array of [VolumeMount](./schemas.md#volumemount) | No | Disk volumes to attach, as on Linux: at most 8, each read-write. Each volume uses its `size_gib` (100 GiB when omitted) of disk space on the sandbox's Mac, beside the sandbox's disk. A sandbox with volumes cannot be persistent. A bucket volume returns 400. |
| `wait_seconds` | integer (int64) \| null | No | Seconds to hold the response until the sandbox is `running`, capped at 3 by default. Omitted uses the cap, `0` returns immediately, and a negative value returns 400. The response carries the status reached when the wait ends. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the macOS sandbox create | [SandboxCreateOperation](./schemas.md#sandboxcreateoperation) (`application/json`) |
| 400 | The request body, size, region or Mac model is invalid (`BAD_REQUEST`). The requested model cannot run this sandbox, or the request needs a region because multiple macOS regions are available without a matching default (`BAD_REQUEST`). | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 402 | The organization is suspended (`ORG_SUSPENDED`). The project reached its monthly budget (`PROJECT_BUDGET_EXCEEDED`). The organization's balance is too low (`INSUFFICIENT_BALANCE`). The charge did not succeed (`CHARGE_FAILED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The required permission is missing (`FORBIDDEN`). macOS sandboxes are unavailable (`FEATURE_NOT_ENABLED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Image or reservation not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The image or the reservation cannot serve this create in the selected region (`CONFLICT`). The Macs of the organization have no space for this size, or its reservation still waits for a replacement Mac (`NO_FREE_SLOT`), or the Mac with space is low on free disk space (`MAC_DISK_FULL`). The Mac of the named reservation isn't starting sandboxes at the moment, and another Mac of the organization can take this create without the reservation (`RESERVATION_UNAVAILABLE`). The organization has no Mac reservation in the region and auto-reserve is off (`NO_ACTIVE_RESERVATION`). Auto-reserve reached the organization's limit of auto-reserved Macs (`AUTO_RESERVE_LIMIT_REACHED`). No suitable Mac is available for auto-reserve or a new reservation (`NO_MAC_AVAILABLE`). The idempotency key was used for a create of another size, region, image or model (`IDEMPOTENCY_KEY_REUSED`). Two eligible regions own an image by that name; use the image ID (`SOURCE_AMBIGUOUS`). The image is not a macOS image (`IMAGE_CLASS_MISMATCH`). The image is still being saved; retry later (`IMAGE_NOT_READY`). | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 413 | The request body is too large (`CREATE_BODY_TOO_LARGE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | The organization's Mac reservation limit could not be verified, or the image could not be looked up in its region (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The sandbox cannot be created now, or the Mac disk storage did not answer in time (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Search sandboxes

`GET /sandboxes/search`

Searches the project's sandboxes using the supplied filters. Results may be briefly stale after a change.

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `q` | query | string | No | Free text over the sandbox `name` and `image_ref`, plus any case-insensitive substring of the name. A value that is a sandbox ID matches that sandbox exactly. |
| `name_prefix` | query | string | No | `name` starts with this string (case-sensitive). |
| `id_prefix` | query | string | No | The sandbox ID starts with this string. |
| `status` | query | array of [SandboxStatus](./schemas.md#sandboxstatus) | No | Comma-separated lifecycle statuses. An unrecognized value answers 400. |
| `class` | query | array of [SandboxClass](./schemas.md#sandboxclass) | No | Comma-separated sandbox classes. |
| `region_ids` | query | string | No | Comma-separated region IDs. A broader region (a geo group, or `earth`) matches every region inside it. An unknown region answers 400. Defaults to every region. |
| `image_ref` | query | string | No | Exact image reference. |
| `image_ref_prefix` | query | string | No | `image_ref` starts with this string. |
| `labels` | query | string | No | Label containment filter: a JSON-encoded object `{"k":"v",...}`; only sandboxes whose labels contain every pair match. A malformed or non-object value answers 400. The whole query string, URL-encoded, may be at most 12,288 bytes; a longer one answers 400. |
| `persistent` | query | boolean | No | Filter by persistence: `true` for persistent sandboxes, `false` for ephemeral sandboxes. |
| `spot` | query | boolean | No | Spot-tier sandboxes only (`true`) or on-demand only (`false`). |
| `forked_from` | query | string | No | Sandboxes forked from this sandbox ID. |
| `reservation_id` | query | string | No | macOS sandboxes that run, or last ran, on this Mac reservation ID. |
| `min_cores` | query | number (double) | No | Inclusive lower bound on `cores_max`, in cores (1 core = 2 vCPUs). |
| `max_cores` | query | number (double) | No | Inclusive upper bound on `cores_max`, in cores (1 core = 2 vCPUs). |
| `min_memory_mib` | query | integer (int64) | No | Inclusive lower bound on `memory_mib`. |
| `max_memory_mib` | query | integer (int64) | No | Inclusive upper bound on `memory_mib`. |
| `min_disk_mib` | query | integer (int64) | No | Inclusive lower bound on `disk_mib`. |
| `max_disk_mib` | query | integer (int64) | No | Inclusive upper bound on `disk_mib`. |
| `created_start_at` | query | string (date-time) | No | Inclusive lower bound on creation time. |
| `created_end_at` | query | string (date-time) | No | Exclusive upper bound on creation time. |
| `updated_start_at` | query | string (date-time) | No | Inclusive lower bound on last-modified time. |
| `updated_end_at` | query | string (date-time) | No | Exclusive upper bound on last-modified time. |
| `last_activity_start_at` | query | string (date-time) | No | Inclusive lower bound on last-activity time. |
| `last_activity_end_at` | query | string (date-time) | No | Exclusive upper bound on last-activity time. |
| `sort` | query | [SandboxSearchSort](./schemas.md#sandboxsearchsort) | No | Sort field. Defaults to `created_at`; ties break on the ID. |
| `order` | query | [SortOrder](./schemas.md#sortorder) | No | Sort order. Defaults to `desc`. |
| `limit` | query | integer (int64) | No | Maximum number of items to return, 1–200 (default 100). A value below 1 is treated as 1, and a value above 200 as 200. |
| `cursor` | query | string | No | Opaque continuation token returned as `next_cursor` by a previous request |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The page of matching sandboxes | [SandboxSearchPage](./schemas.md#sandboxsearchpage) (`application/json`) |
| 400 | A filter, timestamp, ID, or cursor is invalid (`BAD_REQUEST`). The query string is longer than 12,288 bytes (`BAD_REQUEST`). The limit or cursor is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 501 | Sandbox search is not enabled (`SEARCH_NOT_CONFIGURED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Sandbox search is temporarily unavailable (`SEARCH_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get a sandbox

`GET /sandboxes/{sandbox_id}`

Timestamps may briefly trail `status` after a status change.

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |
| `wait` | query | string | No | Block until the resource reaches this status or a terminal status. Omit to return immediately. |
| `wait_exact` | query | string | No | Exact status to wait for. Another terminal status ends the wait without satisfying it. |
| `timeout_ms` | query | integer (int64) | No | Maximum time to block, in milliseconds. Default 30000, maximum 60000. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox | [Sandbox](./schemas.md#sandbox) (`application/json`) |
| 400 | The wait target is not a sandbox status (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Delete a sandbox

`DELETE /sandboxes/{sandbox_id}`

Deletion is asynchronous. The sandbox leaves the list once it completes.

**Auth:** `api_key` (`delete:sandboxes`), `sandbox_token`, `sandbox_token`, `platform_token` (`delete:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox deletion | [AsyncOperation](./schemas.md#asyncoperation) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | A fork of this macOS sandbox is in progress; retry the delete later (`CONFLICT`). | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Mint a sandbox access token

`POST /sandboxes/{sandbox_id}/access-token`

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Request Body

`application/json`: null \| [MintSandboxAccessTokenRequest](./schemas.md#mintsandboxaccesstokenrequest)

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 201 | The created sandbox access token | [SandboxAccessToken](./schemas.md#sandboxaccesstoken) (`application/json`) |
| 400 | An operation, lifetime, or port is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox is in a terminal status (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 413 | The request body is too large (`PAYLOAD_TOO_LARGE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Access tokens are temporarily unavailable (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Sign a sandbox access URL

`POST /sandboxes/{sandbox_id}/access/sign`

Signs a URL that opens one kind of connection to the sandbox, a browser WebSocket to the process attach stream or to the desktop, for clients that cannot send an Authorization header; put `signature` and `expires` in the URL's query parameters of the same names. The signature opens only that operation on this sandbox, can be used more than once, and expires 30 seconds after signing, or sooner when the signing credential expires first. A connection opened before the expiry stays open after it.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Request Body

`application/json`: [SignSandboxAccessUrlRequest](./schemas.md#signsandboxaccessurlrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `operation` | [SandboxAccessOperation](./schemas.md#sandboxaccessoperation) | Yes | The connection the signature authorizes. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The signed access URL query | [SignedSandboxAccessUrl](./schemas.md#signedsandboxaccessurl) (`application/json`) |
| 400 | The operation is missing or invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox is in a terminal status (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 413 | The request body is too large (`PAYLOAD_TOO_LARGE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get a sandbox's build logs URL

`GET /sandboxes/{sandbox_id}/build-logs-url`

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox build logs URL | [BuildLogsUrl](./schemas.md#buildlogsurl) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Build logs are temporarily unavailable (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get sandbox console logs

`GET /sandboxes/{sandbox_id}/console-logs`

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox console log | string (`text/plain`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | Sandbox logs are temporarily unavailable (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Sign a sandbox file URL

`POST /sandboxes/{sandbox_id}/files/sign`

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Request Body

`application/json`: [SignSandboxFileUrlRequest](./schemas.md#signsandboxfileurlrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `expires_at` | string (date-time) | Yes | Absolute expiry. Must lie in the future and at most the deployment's signed-URL ceiling ahead (7 days by default). |
| `method` | string | Yes | `GET` signs a download link (`/files/download`) and `POST` an upload link (`/files/upload`); no other method can be signed. |
| `path` | string | Yes | Sandbox file path the link addresses. The URL's `path` query parameter must match this string exactly. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The signed file URL | [SignedFileUrl](./schemas.md#signedfileurl) (`application/json`) |
| 400 | The method, path, or expiry is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Fork a sandbox

`POST /sandboxes/{sandbox_id}/fork`

Forks a persistent Linux, Windows or macOS sandbox. A Windows fork requires `windows_machine_state` and `windows_sandboxes` for the organization, a running or paused source with a persistent disk and no attached volumes, and, for a running source, memory fork support on the source host. A Windows child of a running source either restores on the source host and goes directly to `running`, or lands `paused` and resumes automatically on a compatible host in the region; a Windows child of a paused source stays `paused` until you resume it.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |
| `Idempotency-Key` | header | string \| null | No | Fork keys are scoped to the project on the regional API that owns the source; the same key on another regional API is a separate operation. Use 1 to 256 printable ASCII characters after trimming. Retry the same source and options with the same key to get the original fork ID and its current status. Omitting an option and sending its default are equivalent. Use a new key for a new fork. A delete request for the fork releases its key. |

### Request Body

Omit the body to use the default name and the memory setting for the source's class.

`application/json`: null \| [ForkSandboxRequest](./schemas.md#forksandboxrequest)

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox fork | [ForkSandboxOperation](./schemas.md#forksandboxoperation) (`application/json`) |
| 400 | The idempotency key is invalid, or the fork cannot be placed with the requested settings (`BAD_REQUEST`). The create timeout is out of range (`CREATE_TTL_OUT_OF_RANGE`). | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 402 | The organization is suspended (`ORG_SUSPENDED`), or the project reached its monthly budget (`PROJECT_BUDGET_EXCEEDED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The required permission is missing (`FORBIDDEN`). The source sandbox is on hold (`SANDBOX_ABUSE_HOLD`). Windows or macOS sandbox creation is not enabled for the organization, or the source or project has zero data retention (`FEATURE_NOT_ENABLED`). | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The class or requested fork mode is unsupported, or Windows memory forks are not enabled for the organization or supported for this source (`NOT_SUPPORTED_FOR_CLASS`). The idempotency key was used for a different fork, the source state or configuration prevents the fork, the source changed state, or another fork is in progress (`CONFLICT`). The sandbox is still starting, stopping or pausing, or its previous fork is still being recorded; retry after the delay in the Retry-After header (`SANDBOX_TRANSITION_IN_PROGRESS`). The source's secrets changed during the fork; retry (`SECRETS_TRANSITION_IN_PROGRESS`). The macOS source disk is not ready; retry later (`DISK_NOT_READY`). | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 410 | The fork created with the idempotency key is no longer available (`GONE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | The organization's Windows sandbox limit could not be verified; retry shortly (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The fork is temporarily unavailable, including when there is no capacity for a child where the Windows source runs, or no host in the region can take a Windows fork right now (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get the sandbox identity tokens

`GET /sandboxes/{sandbox_id}/identity`

**Auth:** `api_key` (`read:sandboxes`, `read:secrets`), `platform_token` (`read:sandboxes`, `read:secrets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox identity tokens | [SandboxIdentity](./schemas.md#sandboxidentity) (`application/json`) |
| 400 | The sandbox does not support identity tokens (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Set the sandbox identity tokens

`PUT /sandboxes/{sandbox_id}/identity`

Replaces the sandbox's identity token bindings and fetch endpoint, which share their revision and `ETag` with the sandbox secrets. Each binding puts a placeholder in an environment variable of the sandbox; a request the sandbox sends over verified TLS to one of the binding's `allowed_domains` carries a short-lived identity token in place of the placeholder. With `fetch`, the sandbox fetches identity tokens for the listed audiences from `http://169.254.255.1:15082`; with `aws_role`, the AWS requests the sandbox signs with the placeholder key in `AWS_ACCESS_KEY_ID` are signed again at egress with temporary credentials of the role.

**Auth:** `api_key` (`write:sandboxes`, `read:secrets`), `platform_token` (`write:sandboxes`, `read:secrets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |
| `If-Match` | header | string | Yes | The `ETag` from the last read or update of these identity tokens or of the sandbox secrets |

### Request Body

Full replacement of the sandbox's identity token bindings and fetch endpoint.

`application/json`: [SetSandboxIdentityRequest](./schemas.md#setsandboxidentityrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `aws_role` | null \| [SandboxIdentityAwsRole](./schemas.md#sandboxidentityawsrole) | No | The IAM role that signs the sandbox's AWS requests. Omit it, or send null, to remove it. A role that stays keeps the placeholder in `AWS_ACCESS_KEY_ID`. |
| `fetch` | null \| [SandboxIdentityFetch](./schemas.md#sandboxidentityfetch) | No | The identity token fetch endpoint. Omit it, or send null, to remove it. |
| `identity_tokens` | array of [SandboxIdentityToken](./schemas.md#sandboxidentitytoken) | Yes | The complete desired set of identity token bindings. A binding that keeps its name keeps its placeholder. Required; send `[]` to remove every binding. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox identity tokens update | [SandboxIdentity](./schemas.md#sandboxidentity) (`application/json`) |
| 400 | The request is invalid, or the sandbox does not support identity tokens (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | A sandbox transition, memory snapshot or fork is in progress (`SECRETS_TRANSITION_IN_PROGRESS`). The sandbox has failed, was deleted or is lost (`CONFLICT`). | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 412 | The desired revision is stale (`STALE_SECRETS_REVISION`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 428 | The If-Match header is missing (`IF_MATCH_REQUIRED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Identity tokens are not available for this sandbox right now (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Set sandbox labels

`PUT /sandboxes/{sandbox_id}/labels`

Replaces the sandbox labels. Adding, removing or changing a label that one of the sandbox's identity tokens carries as a claim also requires permission to read the project's secrets.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Request Body

`application/json`: [SetSandboxLabelsRequest](./schemas.md#setsandboxlabelsrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `labels` | map of string | No | The new label set. It replaces the current one, and `{}` clears all labels. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox labels | [SandboxLabels](./schemas.md#sandboxlabels) (`application/json`) |
| 400 | The labels exceed a count or size limit (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox is deleted or being deleted (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Update a sandbox lifecycle policy

`PATCH /sandboxes/{sandbox_id}/lifecycle-policy`

Updates the supplied lifecycle settings. Omitted settings remain unchanged.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Request Body

`application/json`: [UpdateSandboxLifecyclePolicyRequest](./schemas.md#updatesandboxlifecyclepolicyrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `idle_expiry_seconds` | integer (int64) \| null | No | Idle seconds before the idle action runs. A value below 60 is raised to 60; use `-1` to clear the idle expiry. |
| `on_idle_timeout` | null \| [LifecycleAction](./schemas.md#lifecycleaction) | No | Action to run when the idle expiry elapses. |
| `on_timeout` | null \| [LifecycleAction](./schemas.md#lifecycleaction) | No | Action to run when the timeout expires. |
| `timeout_seconds` | integer (int64) \| null | No | Seconds before the timeout action runs. Supplying a value restarts the countdown. |
| `wake_on_request` | boolean \| null | No | Whether incoming traffic resumes a stopped persistent Linux sandbox. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox lifecycle policy | [SandboxLifecyclePolicy](./schemas.md#sandboxlifecyclepolicy) (`application/json`) |
| 400 | The body, duration, or action is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 402 | The request sets a timeout while the organization is suspended (`ORG_SUSPENDED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox is deleted or being deleted (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get sandbox logs

`GET /sandboxes/{sandbox_id}/logs`

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox log | string (`text/plain`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | Sandbox logs are temporarily unavailable (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get the sandbox network policy

`GET /sandboxes/{sandbox_id}/network-policy`

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox network policy | [NetworkPolicy](./schemas.md#networkpolicy) (`application/json`) |
| 400 | The sandbox class does not support network policies (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Set a sandbox network policy

`PUT /sandboxes/{sandbox_id}/network-policy`

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |
| `If-Match` | header | string | Yes | The `ETag` from the last read or update of this policy |

### Request Body

Full replacement. Send a JSON object to set the policy, or `null` to reset the sandbox to open network access. An empty body is rejected. With a non-null `allow_domains`, `block_all` defaults to `true` and setting it to `false` is rejected (`NETWORK_POLICY_DOMAINS_REQUIRE_BLOCK_ALL`). Optional `passthrough_domains` lists allowed domains whose TCP 443 connections are relayed by SNI without TLS termination; each entry must also appear in `allow_domains`. Passthrough does not inspect HTTP, so domain fronting on a shared TLS endpoint is possible, and secrets are never substituted on those connections: an entry that overlaps the `allowed_domains` of a secret attached to the sandbox is rejected (`400 BAD_REQUEST`), and so is attaching such a secret later. Setting `passthrough_domains` on a sandbox with attached secrets requires permission to read the project's secrets. A policy with `passthrough_domains` is refused while no capacity in the region supports passthrough (`503 SERVICE_UNAVAILABLE`). A non-empty `allow_cidrs` without default deny or a domain gate has no effect and is rejected (`400 BAD_REQUEST`). CIDRs with host bits set are rejected with the canonical network in the message. An `outbound_proxy` is rejected while the feature is not enabled (`503 SERVICE_UNAVAILABLE`), and so is `outbound_proxy.identity` while sandbox identity is not enabled. Setting `outbound_proxy.identity` requires permission to read the project's secrets, unless the current policy already sends the identity token to the same proxy `url`. Adding a proxy on macOS also requires macOS proxy support to be enabled (`400 BAD_REQUEST`). On macOS, intercepted web traffic goes through the proxy even when the destination is in `allow_cidrs`. Removing the proxy from a running or paused macOS sandbox can be refused (`409 MACOS_OUTBOUND_PROXY_REMOVAL_REQUIRES_STOP`); stop the sandbox first.

`application/json`: null \| [SetSandboxNetworkPolicyRequest](./schemas.md#setsandboxnetworkpolicyrequest)

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox network policy update | [NetworkPolicy](./schemas.md#networkpolicy) (`application/json`) |
| 400 | The request is invalid or the sandbox class is unsupported (`BAD_REQUEST`), or domain rules explicitly disable default deny (`NETWORK_POLICY_DOMAINS_REQUIRE_BLOCK_ALL`). On a Windows sandbox, the policy sets an outbound proxy (`BAD_REQUEST`, "bad request: outbound_proxy is not supported on windows sandboxes") or lists TLS passthrough domains (`BAD_REQUEST`, "bad request: passthrough_domains is not supported on windows sandboxes"); while domain policies are not available on Windows sandboxes, the policy has domain rules (`BAD_REQUEST`, "bad request: allow_domains is not supported on windows sandboxes") or the sandbox has secrets (`BAD_REQUEST`, "bad request: network_policy is not supported on windows sandboxes with secrets"). A running persistent Windows sandbox takes domain rules, or any policy other than block-all containment while it has secrets, only after it restarts (`BAD_REQUEST`, "bad request: this sandbox does not support network policies with allow_domains, or any network policy while it has secrets, until it restarts; restart it to use them"), or after it reports that it supports them (`BAD_REQUEST`, "bad request: this sandbox has not reported support for network policies with allow_domains, or any network policy while it has secrets; restart it to use them") | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | A sandbox transition is in progress (`NETWORK_POLICY_TRANSITION_IN_PROGRESS`), or a macOS sandbox must stop before removing the proxy (`MACOS_OUTBOUND_PROXY_REMOVAL_REQUIRES_STOP`). The policy of a paused Windows sandbox cannot change until it resumes (`CONFLICT`, "conflict: the network policy of a paused windows sandbox cannot change; resume it first") | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 412 | The desired revision is stale (`STALE_NETWORK_POLICY_REVISION`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 428 | The If-Match header is missing (`IF_MATCH_REQUIRED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The network policy cannot be applied now (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Pause a sandbox

`POST /sandboxes/{sandbox_id}/pause`

**Auth:** `api_key` (`write:sandboxes`), `sandbox_token`, `sandbox_token`, `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox pause | [AsyncOperation](./schemas.md#asyncoperation) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox class does not support pausing (`NOT_SUPPORTED_FOR_CLASS`); a Windows sandbox can be paused only when the organization has Windows pause enabled. The sandbox has attached volumes, is not running, its configuration does not allow pausing, or its host cannot pause it right now (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get the sandbox process exit action

`GET /sandboxes/{sandbox_id}/process-exit-action`

**Auth:** `api_key` (`read:sandboxes`), `platform_token` (`read:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The process exit action | [SandboxProcessExitAction](./schemas.md#sandboxprocessexitaction) (`application/json`) |
| 400 | The sandbox ID names another kind of resource (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox class does not support process exit actions (`NOT_SUPPORTED_FOR_CLASS`). The sandbox is not running, or does not support process exit actions yet (`CONFLICT`). The sandbox is still starting; retry after the delay in the Retry-After header (`SANDBOX_TRANSITION_IN_PROGRESS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The sandbox did not answer; retry shortly (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Create a sandbox process exit action

`POST /sandboxes/{sandbox_id}/process-exit-action`

Deletes, stops or pauses the sandbox when a process inside it exits. The sandbox must be running, and it holds one process exit action at a time. A `delete` action also needs the permission to delete the sandbox.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Request Body

`application/json`: [CreateSandboxProcessExitActionRequest](./schemas.md#createsandboxprocessexitactionrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `action` | [ProcessExitActionKind](./schemas.md#processexitactionkind) | Yes | What to do with the sandbox once the process exits. |
| `delay_seconds` | integer (int64) | No | Seconds to wait after the process exits before the action runs. |
| `pid` | integer (int32) | Yes | The process to watch, by its id inside the sandbox. It must be running. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 201 | The created process exit action | [SandboxProcessExitAction](./schemas.md#sandboxprocessexitaction) (`application/json`) |
| 400 | The body is invalid, the process is not running in the sandbox, or the sandbox ID names another kind of resource (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The required permission is missing (`FORBIDDEN`). The sandbox has zero data retention, which allows no stop or pause action (`FEATURE_NOT_ENABLED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox class does not support process exit actions, or the action (`NOT_SUPPORTED_FOR_CLASS`). The sandbox is not running, cannot take the action, already has a process exit action, or does not support process exit actions yet (`CONFLICT`). The sandbox is still starting; retry after the delay in the Retry-After header (`SANDBOX_TRANSITION_IN_PROGRESS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The sandbox did not answer; retry shortly (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Delete the sandbox process exit action

`DELETE /sandboxes/{sandbox_id}/process-exit-action`

Cancels the process exit action named by `If-Match`, unless it has already fired. Cancelling a `delete` action, or one whose `created_at` is `null`, also needs the permission to delete the sandbox.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |
| `If-Match` | header | string | Yes | The `id` of the process exit action to cancel |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Process exit action deleted |  |
| 400 | The If-Match header is not a process exit action ID, or the sandbox ID names another kind of resource (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox or process exit action not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox class does not support process exit actions (`NOT_SUPPORTED_FOR_CLASS`). The action has already fired, the sandbox is not running, or it does not support process exit actions yet (`CONFLICT`). The sandbox is still starting; retry after the delay in the Retry-After header (`SANDBOX_TRANSITION_IN_PROGRESS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 412 | Another process exit action is armed, and stays armed (`STALE_PROCESS_EXIT_ACTION`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 428 | The If-Match header is missing (`IF_MATCH_REQUIRED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The sandbox did not answer; retry shortly (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Reset a sandbox idle timer

`POST /sandboxes/{sandbox_id}/reset-idle-timer`

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox lifecycle policy | [SandboxLifecyclePolicy](./schemas.md#sandboxlifecyclepolicy) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox is deleted or being deleted (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Resize a sandbox

`POST /sandboxes/{sandbox_id}/resize`

Changes the CPU and memory of a stopped macOS sandbox, which keeps its ID and
disk. Its next start boots at the new size and checks that the size fits a
Mac of the organization.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Request Body

`application/json`: [ResizeSandboxRequest](./schemas.md#resizesandboxrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `cores` | integer (int32) \| null | No | CPU cores, at least 4 and at most the cores of the largest Mac model. Omitted or null keeps the current cores. |
| `memory_mib` | integer (int32) \| null | No | Memory in MiB, at least 4096 and at most the memory of the largest Mac model. Omitted or null keeps the current memory. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox | [Sandbox](./schemas.md#sandbox) (`application/json`) |
| 400 | The body is malformed, has an unknown field or names no size, or the requested size is invalid (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The required permission is missing (`FORBIDDEN`). macOS sandboxes are unavailable (`FEATURE_NOT_ENABLED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox is not macOS (`NOT_SUPPORTED_FOR_CLASS`). The sandbox is not stopped, is not persistent, has no size yet, has a start in progress, or has its disk on a legacy Mac (`CONFLICT`). The sandbox is still stopping, or its last stop isn't confirmed yet; retry after the delay in the Retry-After header (`SANDBOX_TRANSITION_IN_PROGRESS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Restart a sandbox

`POST /sandboxes/{sandbox_id}/restart`

Restarts a running sandbox: a persistent Linux or Windows sandbox stops and
starts again, and a GPU sandbox that runs in a virtual machine reboots in
place, keeping its GPUs and address. The disk is kept; running processes and
memory are not. Other GPU sandboxes, such as a DGX Spark one (`gpu_type`
`gb10`), cannot be restarted.

**Auth:** `api_key` (`write:sandboxes`), `sandbox_token`, `sandbox_token`, `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Request Body

Optional. A GPU sandbox that reboots in place does not wait for capacity.

`application/json`: null \| [RestartSandboxRequest](./schemas.md#restartsandboxrequest)

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox restart. `status` is the sandbox's status at acceptance: `stopping` for a sandbox that stops and starts again, `running` for a GPU sandbox that reboots in place: its guest has gone down when this answers, and its toolbox answers again once the rebooted guest is up | [SandboxWakeOperation](./schemas.md#sandboxwakeoperation) (`application/json`) |
| 400 | queue_timeout_seconds is not -1 or from 1 to 86400, or is not an integer (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 402 | The organization is suspended (`ORG_SUSPENDED`), or the project reached its monthly budget (`PROJECT_BUDGET_EXCEEDED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox class does not support restarting (`NOT_SUPPORTED_FOR_CLASS`). The sandbox is not persistent, not running, already restarting, or cannot reboot in place (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The restart could not be started; try again. Or a GPU sandbox's restart is still under way (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Resume a sandbox

`POST /sandboxes/{sandbox_id}/resume`

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Request Body

Optional. A Windows or macOS sandbox does not wait for capacity.

`application/json`: null \| [ResumeSandboxRequest](./schemas.md#resumesandboxrequest)

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox resume | [SandboxWakeOperation](./schemas.md#sandboxwakeoperation) (`application/json`) |
| 400 | queue_timeout_seconds is not -1 or from 1 to 86400, or is not an integer (`BAD_REQUEST`). The sandbox has a network policy, which a Windows sandbox cannot enforce (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 402 | The organization is suspended (`ORG_SUSPENDED`), or the project reached its monthly budget (`PROJECT_BUDGET_EXCEEDED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox class does not support resuming (`NOT_SUPPORTED_FOR_CLASS`). The sandbox is not paused, its saved state is unavailable, or its Mac reservation is ending (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The sandbox cannot be resumed now (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Get the sandbox secrets

`GET /sandboxes/{sandbox_id}/secrets`

**Auth:** `api_key` (`read:sandboxes`, `read:secrets`), `platform_token` (`read:sandboxes`, `read:secrets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 200 | The sandbox secrets | [SandboxSecrets](./schemas.md#sandboxsecrets) (`application/json`) |
| 400 | The sandbox class does not support runtime secrets (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Set the sandbox secrets

`PUT /sandboxes/{sandbox_id}/secrets`

On a running macOS sandbox, new processes inherit newly attached placeholders, but existing processes keep their original environment. After the sandbox applies the revision, it stops substituting the detached secret's value even if its placeholder remains in the environment.

**Auth:** `api_key` (`write:sandboxes`, `read:secrets`), `platform_token` (`write:sandboxes`, `read:secrets`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |
| `If-Match` | header | string | Yes | The `ETag` from the last read or update of these secrets |

### Request Body

Full replacement of the secrets attached to the sandbox, by project secret name and optionally the environment variable each is injected under. Values are never sent or returned.

`application/json`: [SetSandboxSecretsRequest](./schemas.md#setsandboxsecretsrequest)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `secrets` | array of [SandboxSecretAttachment](./schemas.md#sandboxsecretattachment) | Yes | The complete desired set of project secrets. Each is a secret name or an object that names the variable. A secret already attached keeps its variable unless the item sets `env`; a newly attached one is injected under its own name unless the item sets `env`. Required; send `[]` to detach every secret. |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox secrets update | [SandboxSecrets](./schemas.md#sandboxsecrets) (`application/json`) |
| 400 | The request is invalid, names an unknown secret, moves an attached secret to another variable, attaches a secret under the variable of an identity token binding, attaches a secret whose allowed domains overlap a passthrough domain of the sandbox's network policy, attaches more than one aws secret or an aws secret with an env other than AWS_ACCESS_KEY_ID, binds another secret or an env variable to AWS_ACCESS_KEY_ID or AWS_SECRET_ACCESS_KEY beside an aws secret or an aws_role, attaches an aws secret to a sandbox with an aws_role or to a macOS sandbox, or the sandbox class is unsupported (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | A sandbox transition, memory snapshot or fork is in progress (`SECRETS_TRANSITION_IN_PROGRESS`). The sandbox has failed, was deleted or is lost (`CONFLICT`). The sandbox is a DGX Spark sandbox, which does not support runtime secrets (`NOT_SUPPORTED_FOR_CLASS`). | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 412 | The desired revision is stale (`STALE_SECRETS_REVISION`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 428 | The If-Match header is missing (`IF_MATCH_REQUIRED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 502 | Secrets are temporarily unavailable; try again (`BAD_GATEWAY`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | Secrets are temporarily unavailable, or the running sandbox cannot sign AWS requests for a newly attached aws secret yet; try again (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Rotate a sandbox signing key

`POST /sandboxes/{sandbox_id}/signing-key/rotate`

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 204 | Sandbox signing key rotated |  |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Start a sandbox

`POST /sandboxes/{sandbox_id}/start`

Cold-boots a paused or stopped persistent sandbox from its disk, discarding
saved memory and processes; use POST /sandboxes/{sandbox_id}/resume to restore
memory from a paused sandbox.

macOS first stops a paused sandbox, then boots its disk on an eligible Mac of
the organization (sign in to iCloud again on a different Mac).
macOS buys a reservation when the organization has none in the region and
auto-reserve is enabled; a legacy disk instead requires its own Mac under its
own active reservation.

**Auth:** `api_key` (`write:sandboxes`), `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Request Body

Optional. A macOS start waits for its Mac within the same budget.

`application/json`: null \| [StartSandboxRequest](./schemas.md#startsandboxrequest)

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox start. A paused macOS sandbox stops before its disk is booted and answers with status `stopping`, as does a repeated start while it is still stopping or its disk is still being saved; other accepted starts answer with status `assigned`. A start refused after the asynchronous stop leaves the sandbox stopped with the reason in its error | [SandboxWakeOperation](./schemas.md#sandboxwakeoperation) (`application/json`) |
| 400 | queue_timeout_seconds is not -1 or from 1 to 86400, or is not an integer (`BAD_REQUEST`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 402 | The organization is suspended (`ORG_SUSPENDED`), or the project reached its monthly budget (`PROJECT_BUDGET_EXCEEDED`). The organization's balance is too low for the Mac reservation auto-reserve buys (`INSUFFICIENT_BALANCE`), or that reservation's charge did not succeed (`CHARGE_FAILED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The required permission is missing (`FORBIDDEN`). macOS sandboxes are unavailable (`FEATURE_NOT_ENABLED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox cannot be started in its current configuration (`CONFLICT`). The sandbox's disk is not ready yet; retry the start later (`DISK_NOT_READY`). The Macs of the organization have no space for this size, or its reservation still waits for a replacement Mac (`NO_FREE_SLOT`), or the Mac with space is low on free disk space (`MAC_DISK_FULL`). The organization has no Mac reservation in the region and auto-reserve is off (`NO_ACTIVE_RESERVATION`). Auto-reserve reached the organization's limit of auto-reserved Macs (`AUTO_RESERVE_LIMIT_REACHED`), or found no Mac to reserve (`NO_MAC_AVAILABLE`). | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 503 | The sandbox cannot be started now (`SERVICE_UNAVAILABLE`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---

## Stop a sandbox

`POST /sandboxes/{sandbox_id}/stop`

Stops a persistent sandbox and keeps its disk. A sandbox that is not
persistent cannot be stopped.

**Auth:** `api_key` (`write:sandboxes`), `sandbox_token`, `sandbox_token`, `platform_token` (`write:sandboxes`)

### Parameters

| Name | In | Type | Required | Description |
|------|----|------|----------|-------------|
| `sandbox_id` | path | string | Yes | The sandbox ID |

### Responses

| Status | Description | Schema |
|--------|-------------|--------|
| 202 | Accepted: the sandbox stop | [AsyncOperation](./schemas.md#asyncoperation) (`application/json`) |
| 401 | Missing or invalid authentication (`UNAUTHORIZED`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 403 | The caller does not have access to this operation (`FORBIDDEN`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 404 | Sandbox not found | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 409 | The sandbox cannot be stopped in its current configuration (`CONFLICT`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |
| 429 | The request was rate limited, the service is overloaded, a limit was reached, or the sandbox is busy (`RATE_LIMITED`, `OVERLOADED`, `LIMIT_EXCEEDED`, `DELETE_LOCK_TIMEOUT`, `TOO_MANY_REQUESTS`) | [ErrorBody](./schemas.md#errorbody) (`application/json`) |

---
