# Migrate from Daytona v0

Review what moved from Daytona v0 and import archived Daytona v0 sandboxes as persistent sandboxes.

Migration from Daytona v0 is the move of an organization's resources from Daytona v0 to Daytona v2. It carries the credentials and images of an organization over to the new platform, so work there starts from what already exists.

Daytona brings each Daytona v0 snapshot over as a named image, and each imported sandbox as a copy that boots from the last backup of its Daytona v0 sandbox. The imported sandbox keeps the settings that Daytona v2 supports, and the original keeps working on Daytona v0.

Use migration from Daytona v0 when an organization moves its work to Daytona v2. Import each archived sandbox that you still need, and upgrade the code that calls the platform. Every migration request acts on the default project of the organization and is refused for any other project.

| **Resource**             | **Migration**                                                                                                         |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| **API keys**             | Synced into the default project. A key synced from Daytona v0 works on both platforms unchanged.                      |
| **Container registries** | Synced into the default project.                                                                                      |
| **Snapshots**            | Synced into the default project as named images in an older format. Each image converts on first use or on request. |
| **Sandboxes**            | Not synced. Archived container sandboxes are imported one at a time as persistent sandboxes.                          |

## Contents

- [Get the migration summary](#get-the-migration-summary)
- [List Daytona v0 sandboxes](#list-daytona-v0-sandboxes)
- [Import a Daytona v0 sandbox](#import-a-daytona-v0-sandbox)
- [Upgrade code to SDK 2.x](#upgrade-code-to-sdk-2x)
- [Permissions](#permissions)

## Get the migration summary

Get the migration summary to see what a migration from Daytona v0 brought into the default project of an organization. A summary counts the resources of each kind that the migration carried over, instead of listing them one by one.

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

## List Daytona v0 sandboxes

List Daytona v0 sandboxes to find the archived ones that an organization can import. Each entry reads the current state of its sandbox from Daytona v0 and says whether the sandbox can be imported now.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the project in the header
3. Select the default project
4. Select **Daytona v0**

The version toggle appears only for an organization migrated from Daytona v0.

**API:**

```bash
curl 'https://api.daytona.com/migration/v0/sandboxes?limit=100' \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Pass next_cursor from the previous page to get the next one
curl 'https://api.daytona.com/migration/v0/sandboxes?limit=100&cursor={nextCursor}' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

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

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

## Import a Daytona v0 sandbox

Import a Daytona v0 sandbox to keep working on it on Daytona v2. An import creates a new persistent sandbox from the last backup of an archived sandbox and leaves the original working on Daytona v0.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the project in the header
3. Select the default project
4. Select **Daytona v0**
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

| **Field** | **Description** |
| --- | --- |
| `force` | Creates another sandbox even when a live import of the sandbox exists.<br />**Default:** `false` |

The import carries the following settings from the Daytona v0 sandbox to the new sandbox, and reports every dropped setting in the import warnings:

| **Setting**                                         | **Import behavior**                                                                                                                                                 |
| --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Name**                                            | Kept when it is a valid sandbox name; otherwise the sandbox gets a generated name.                                                                                 |
| **Environment variables**                           | Kept, except reserved or invalid names, values over 64 KiB, and values that contain a NUL byte. Variables backed by a Daytona v0 sandbox secret are not carried. |
| **Labels**                                          | Kept, except labels Daytona v2 refuses and labels beyond the per-sandbox label limit. The `daytona.io/migrated-to` label is not copied.                          |
| **CPU, memory, and disk**                           | Kept, rounded up to whole units. CPU above the default CPU limit, and memory and disk above the per-sandbox limit, are lowered to that limit.                     |
| **OS user**                                         | Kept when it is a valid user name; otherwise the sandbox runs as the image's default user.                                                                         |
| **Auto-stop interval**                              | Becomes an [idle timeout](../python-sdk/lifecycle.md#timeouts) that stops the sandbox. An auto-stop interval of `0` disables the idle timeout.                                                            |
| **Network restrictions**                            | Become a [network policy](../python-sdk/network-limits.md) that blocks all egress except the allowed CIDRs and domains. A CIDR with host bits set becomes its network address. Refused entries and entries over the limit are dropped. |
| **Auto-archive and auto-delete intervals**          | Not carried. Daytona v2 has no archive state and no delete-after-stop timer.                                                                                       |
| **Outbound proxy**                                  | Not carried. Set an outbound proxy on the imported sandbox's network policy.                                                                                        |
| **Volumes, sandbox ID, preview URLs, memory state** | Not carried.                                                                                                                                                        |

## Upgrade code to SDK 2.x

Upgrade code to SDK 2.x to move a project in TypeScript and JavaScript or in Python from the Daytona v0 SDK to the current one. A code migration tool rewrites the imports, calls, and dependencies of a project, instead of a person editing each file.

**CLI:**

```bash
# Show the diff without writing anything
daytona upgrade ./my-project --dry

# Rewrite the project
daytona upgrade ./my-project
```

| **Flag** | **Description** |
| --- | --- |
| `--dry` | Shows the diff and writes nothing, without the Git check. |
| `--force` | Runs on a Git tree with uncommitted changes. |
| `--strict` | Exits with 1 when items remain that must be changed by hand. |
| `--suggest-v2` | Writes suggestion comments instead of changing code or dependencies. |

## Permissions

Migration uses the sandbox permissions of the organization's default project, which you can grant either to an [organization role](../python-sdk/organizations.md#roles) or to an [API key](../python-sdk/api-keys.md).

An import requires an API key for the default project.

| **Permission**        | **Grants**                                              |
| --------------------- | ------------------------------------------------------- |
| **`read:sandboxes`**  | Get the migration summary and list Daytona v0 sandboxes |
| **`write:sandboxes`** | Import Daytona v0 sandboxes                             |
