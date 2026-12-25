# macOS Permissions

The permissions that macOS sandboxes and Mac reservations require.

macOS sandboxes and Mac reservations use the sandbox permissions of their project, which you can grant to an [organization role](../../python-sdk/organizations.md#roles) or an [API key](../../python-sdk/api-keys.md). The macOS settings of the organization, which hold the auto-reserve settings, use organization permissions instead of sandbox permissions.

The [audit logs](../../python-sdk/audit-logs.md) record sandbox creates and deletes, and Mac reservations and renewals.

| **Permission**           | **Grants**                                                                                                                       |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| **`read:sandboxes`**     | Get sandboxes, and list and get Mac reservations                                                                                 |
| **`write:sandboxes`**    | Create, stop, start, pause, resume, resize, and fork sandboxes, use the toolbox and SSH, and reserve, renew, and update Mac reservations |
| **`delete:sandboxes`**   | Delete sandboxes                                                                                                                 |
| **`read:images`**        | List the images that sandboxes start from                                                                                        |
| **`write:images`**       | Capture filesystem snapshots as images, together with `write:sandboxes`                                                          |
| **`read:secrets`**       | Attach secrets when creating sandboxes, together with `write:sandboxes`, and read secret metadata, never values |
| **`read:organization`**  | Get the macOS settings, such as auto-reserve                                                                                     |
| **`write:organization`** | Change the macOS settings, such as auto-reserve                                                                                  |
