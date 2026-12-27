# Migrate from Daytona v0

Review what moved from Daytona v0 and import archived Daytona v0 sandboxes as persistent sandboxes.

Migration from Daytona v0 is the move of an organization's resources from Daytona v0 to Daytona v2. It carries the credentials and images of an organization over to the new platform, so work there starts from what already exists.

Daytona brings each Daytona v0 snapshot over as a named image, and each imported sandbox as a copy that boots from the last backup of its Daytona v0 sandbox. The originals stay on Daytona v0, so a migration copies resources rather than moving them.

Use migration from Daytona v0 when an organization moves its work to Daytona v2. Import each archived sandbox that you still need, and upgrade the code that calls the platform.

| **Resource**             | **Migration**                                                                                                         |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| **API keys**             | Synced into the default project. A synced key works on both platforms with the same token, and its [permissions are translated](#api-key-permissions). |
| **Container registries** | Synced into the default project.                                                                                      |
| **Snapshots**            | Synced into the default project as named images in an older format. Each image converts on first use or on request. |
| **Sandboxes**            | Not synced. Archived container sandboxes are imported one at a time as persistent sandboxes.                          |

## Contents

- [Get the migration summary](#get-the-migration-summary)
- [List Daytona v0 sandboxes](#list-daytona-v0-sandboxes)
- [Import a Daytona v0 sandbox](#import-a-daytona-v0-sandbox)
- [Upgrade code to SDK 2.x](#upgrade-code-to-sdk-2x)
- [API key permissions](#api-key-permissions)
- [Permissions](#permissions)

## Get the migration summary

Get the migration summary to see what a migration from Daytona v0 brought into the default project of an organization. A summary counts the resources of each kind that the migration carried over, instead of listing them one by one.

1. Go to [Daytona Dashboard ↗](https://app.daytona.com/dashboard)
2. Open the profile menu
3. Click **About the new Daytona**
4. Click **Get started**

**API:**

```bash
curl 'https://api.daytona.com/migration/v0/summary' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

**Response:**

```json
{
  "from_v0": true,
  "api_keys": 3,
  "registries": 1,
  "images_to_convert": 4,
  "images_converted": 2,
  "sandboxes_imported": 5,
  "personal": false
}
```

| **Response field** | **Description** |
| --- | --- |
| `from_v0` | Flag that is `true` when the organization was migrated from Daytona v0. |
| `api_keys` | Number of live API keys in the default project. |
| `registries` | Number of container registries in the default project. |
| `images_to_convert` | Number of images from Daytona v0 snapshots that are not converted yet. |
| `images_converted` | Number of images from Daytona v0 snapshots that are converted. |
| `sandboxes_imported` | Number of Daytona v0 sandboxes imported into the default project. |
| `personal` | Flag that is `true` when the organization is a personal organization. |

> **Notes:**
>
> - **Prerequisites:** The API key must be for the default project of the organization.

## List Daytona v0 sandboxes

List Daytona v0 sandboxes to find the archived ones that an organization can import. A list returns the stored records of one kind of resource, one page at a time.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the project in the header
3. Select the default project
4. Click **Import archived sandboxes**

The notice appears only for an organization migrated from Daytona v0 that still has sandboxes to import.

**API:**

```bash
curl 'https://api.daytona.com/migration/v0/sandboxes?limit=100' \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Pass next_cursor from the previous page to get the next one
curl 'https://api.daytona.com/migration/v0/sandboxes?limit=100&cursor={nextCursor}' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

**Response:**

```json
{
  "sandboxes": [
    {
      "v0_id": "0b6c5c43-7a52-4c1f-9a42-3f0c3d7f2a11",
      "name": "data-pipeline",
      "status": "archived",
      "class": "container",
      "importable": true,
      "last_backup_at": "2026-10-14T09:21:07Z",
      "labels": { "team": "data" },
      "cpu": 2,
      "memory_gib": 4,
      "disk_gib": 10
    }
  ],
  "next_cursor": null
}
```

| **Response field** | **Description** |
| --- | --- |
| `sandboxes[].v0_id` | ID of the sandbox on Daytona v0. |
| `sandboxes[].name` | Name of the sandbox. |
| `sandboxes[].status` | State of the sandbox on Daytona v0. |
| `sandboxes[].class` | Class of the sandbox on Daytona v0. |
| `sandboxes[].importable` | Flag that is `true` when the sandbox can be imported now. |
| `sandboxes[].last_backup_at` | Time of the last completed backup of the sandbox on Daytona v0.<br />**Optional**<br />**Format:** an RFC 3339 timestamp |
| `sandboxes[].labels` | Labels of the sandbox.<br />**Format:** a map of label keys to values |
| `sandboxes[].cpu` | CPU cores of the sandbox on Daytona v0, rounded up to whole cores. |
| `sandboxes[].memory_gib` | Memory of the sandbox on Daytona v0, in GiB, rounded up to whole GiB. |
| `sandboxes[].disk_gib` | Disk storage of the sandbox on Daytona v0, in GiB, rounded up to whole GiB. |
| `next_cursor` | Cursor for the next page.<br />**Optional**<br />**Value:** `null` on the last page |

> **Notes:**
>
> - **Prerequisites:** The API key must be for the default project of the organization.
> - **Effects:** A page can hold fewer entries than limit without being the last, so keep paging until next_cursor is `null`.

## Import a Daytona v0 sandbox

Import a Daytona v0 sandbox to keep working on it on Daytona v2. An import creates a new resource from a copy of an existing one and leaves the original in place.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the project in the header
3. Select the default project
4. Click **Import archived sandboxes**
5. Click **Import** on the row of the sandbox

**API:**

```bash
curl 'https://api.daytona.com/migration/v0/sandboxes/{v0Id}/import' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY'

# force creates another sandbox even when a live import exists
curl 'https://api.daytona.com/migration/v0/sandboxes/{v0Id}/import' \
  --request POST \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --header 'Content-Type: application/json' \
  --data '{
  "force": true
}'
```

| **Field** | **Description** |
| --- | --- |
| `force` | Creates another sandbox even when a live import of the sandbox exists.<br />**Default:** `false` |

**Response:**

```json
{
  "sandbox_id": "sbx_4kQm9TzVb2LxWp7R",
  "image_id": "img_7fJk2mQpXv9dLc3RtY",
  "status": "queued",
  "existing": false,
  "v0_labeled": true,
  "warnings": [
    "env vars not carried (sandbox secrets on Daytona v0; set them on the imported sandbox): OPENAI_API_KEY"
  ],
  "secret_env_vars": ["OPENAI_API_KEY"]
}
```

| **Response field** | **Description** |
| --- | --- |
| `sandbox_id` | ID of the imported sandbox. |
| `image_id` | ID of the image of the imported sandbox. |
| `status` | Status of the imported sandbox. |
| `existing` | Flag that is `true` when the request returned an earlier import instead of creating a sandbox. |
| `v0_labeled` | Flag that is `true` when Daytona v0 confirmed the daytona.io/migrated-to label on the original sandbox. |
| `warnings` | Settings and values of the Daytona v0 sandbox that were not imported.<br />**Format:** a list of messages |
| `secret_env_vars` | Names of the environment variables backed by Daytona v0 sandbox secrets.<br />**Format:** a list of names |

> **Notes:**
>
> - **Prerequisites:** The API key must be for the default project of the organization. The Daytona v0 sandbox must be archived, with importable `true` in its list entry.
> - **Compatibility:** A Daytona v0 sandbox with a GPU cannot be imported.
> - **Effects:** The new sandbox stays `queued` until its image is converted, then starts. Only the response that creates the sandbox names the environment variables backed by Daytona v0 sandbox secrets, so set them on the new sandbox from that response.

The import carries the following settings from the Daytona v0 sandbox to the new sandbox, and reports every dropped setting in the import warnings:

| **Setting**                                         | **Import behavior**                                                                                                                                                 |
| --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Name**                                            | Kept when it is a valid sandbox name; otherwise the sandbox gets a generated name.                                                                                 |
| **Environment variables**                           | Kept, except reserved or invalid names, values over 64 KiB, and values that contain a NUL byte. Variables backed by a Daytona v0 sandbox secret are not carried. |
| **Labels**                                          | Kept, except labels Daytona v2 refuses and labels beyond the per-sandbox label limit. The `daytona.io/migrated-to` label is not copied.                          |
| **CPU, memory, and disk**                           | Kept, rounded up to whole units. CPU above the default CPU limit, and memory and disk above the per-sandbox limit, are lowered to that limit.                     |
| **OS user**                                         | Kept when it is a valid user name; otherwise the sandbox runs as the image's default user.                                                                         |
| **Auto-stop interval**                              | Becomes an [idle timeout](../python-sdk/lifecycle.md#idle-timeout) that stops the sandbox. An auto-stop interval of `0` disables the idle timeout.                                                            |
| **Network restrictions**                            | Become a [network policy](../python-sdk/network-limits.md) that blocks all egress except the allowed CIDRs and domains. A CIDR with host bits set becomes its network address. Refused entries and entries over the limit are dropped. |
| **Auto-archive and auto-delete intervals**          | Not carried. Daytona v2 has no archive state and no delete-after-stop timer. An [idle timeout](../python-sdk/lifecycle.md#idle-timeout) that deletes the sandbox replaces an auto-delete interval. |
| **Outbound proxy**                                  | Not carried. Set an outbound proxy on the imported sandbox's network policy.                                                                                        |
| **Volumes, sandbox ID, preview URLs, memory state** | Not carried.                                                                                                                                                        |

## Upgrade code to SDK 2.x

Upgrade code to SDK 2.x to move a project from the Daytona v0 SDK to the current one. V0 secret attachments map environment variables to organization secret names. V2 attachments use project secret names or objects with a name and an optional env alias. Follow the [v2 secrets examples](../python-sdk/secrets.md#use-a-secret-in-a-sandbox), not the v0 mapping.

**CLI:**

```bash
# Show the diff without writing anything
daytona upgrade ./my-project --dry

# Rewrite the project
daytona upgrade ./my-project
```

| **Flag** | **Description** |
| --- | --- |
| `[path]` | Sets the project to upgrade.<br />**Default:** the current directory<br />**Format:** a directory path |
| `--dry` | Shows the diff and writes nothing, without the Git check. |
| `--force` | Runs on a Git tree with uncommitted changes. |
| `--strict` | Exits with 1 when items remain that must be changed by hand. |
| `--suggest-v2` | Writes suggestion comments instead of changing code or dependencies. |

> **Notes:**
>
> - **Prerequisites:** npx from Node.js 20 or newer must be on the PATH for TypeScript and JavaScript projects, and uvx from uv for Python projects.
> - **Compatibility:** The command does not accept the global flags of the CLI, except --yes.
> - **Effects:** A project with both TypeScript and Python code runs the TypeScript tool, then the Python tool. The command runs on your computer and sends no request to the Daytona API.

## API key permissions

API key permissions are the actions that a key may perform on the resources of a project. A key synced from Daytona v0 keeps its token, and its permissions are translated to those of Daytona v2. A Daytona v0 snapshot is an image on Daytona v2, so a snapshot permission becomes an image permission.

| **Daytona v0 permission** | **Daytona v2 permission** | **Translation** |
| --- | --- | --- |
| **`write:snapshots`**, **`delete:snapshots`** | `write:images`, `delete:images` | Renamed, because the snapshot permissions of Daytona v2 apply to [sandbox snapshots](../python-sdk/snapshots.md). |
| **`manage:secrets`** | `read:secrets`, `write:secrets`, `delete:secrets` | Split into one permission per action. |
| **`write:sandboxes`**, **`delete:sandboxes`** | `write:sandboxes`, `delete:sandboxes` | Kept. |
| **`write:registries`**, **`delete:registries`** | `write:registries`, `delete:registries` | Kept. |
| **`read:volumes`**, **`write:volumes`**, **`delete:volumes`** | `read:volumes`, `write:volumes`, `delete:volumes` | Kept, and a write or delete permission adds `read:volumes`. |
| **`read:limits`** | `read:limits` | Kept. |
| **No permission needed** | `read:sandboxes`, `read:images`, `read:registries` | Added, because every Daytona v0 key can read sandboxes, snapshots, and registries. |
| **`manage:api_keys`**, **`read:billing`**, **`manage:billing`**, **`manage:sso`**, **`read:audit_logs`**, **`write:regions`**, **`delete:regions`**, **`read:runners`**, **`write:runners`**, **`delete:runners`** | None | Dropped, because a project API key has no equivalent permission. |
| **Any permission whose translation the key owner does not hold on Daytona v2** | None | Dropped, and a key left with no permission is not synced. |

## Permissions

Migration uses the sandbox permissions of the organization's default project, which you can grant either to an [organization role](../python-sdk/organizations.md#roles) or to an [API key](../python-sdk/api-keys.md).

An import requires an API key for the default project.

| **Permission**        | **Grants**                                              |
| --------------------- | ------------------------------------------------------- |
| **`read:sandboxes`**  | Get the migration summary and list Daytona v0 sandboxes |
| **`write:sandboxes`** | Import Daytona v0 sandboxes                             |
