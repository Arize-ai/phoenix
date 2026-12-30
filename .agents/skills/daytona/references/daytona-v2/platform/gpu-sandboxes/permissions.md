# GPU Permissions

The permissions that GPU sandboxes and their snapshots require.

GPU sandboxes use the sandbox permissions of their project, and snapshots use the snapshot permissions. You can grant each to an [organization role](../../python-sdk/organizations.md#roles) or an [API key](../../python-sdk/api-keys.md).

Updating a timeout whose current or new action is delete, and resetting the idle timer of a sandbox whose idle action is delete, also require the permission to delete sandboxes. The [audit logs](../../python-sdk/audit-logs.md) record sandbox creates, lifecycle changes, deletes, and snapshots.

| **Permission**         | **Grants**                                                                        |
| ---------------------- | --------------------------------------------------------------------------------- |
| **`read:sandboxes`**   | Get sandboxes and wait for their state                                            |
| **`write:sandboxes`**  | Create and update sandboxes, and reset their idle timers                          |
| **`delete:sandboxes`** | Delete sandboxes, and update timeouts or reset idle timers whose action is delete |
| **`write:snapshots`**  | Create memory snapshots, together with `write:sandboxes`                          |
| **`read:secrets`**     | Attach secrets when creating sandboxes, together with `write:sandboxes`, and read secret metadata, never values |
