# macOS User and Password

The user and password of macOS sandboxes.

An operating system user is the account that a desktop session and all of its processes run as. Its permissions decide which files those processes can change, and its password protects system settings and the locked screen.

Daytona gives each macOS sandbox a user account of its own, which owns the desktop and the files of its session. Code inside the sandbox sees that account as its current user. The account belongs to that one sandbox.

Use the macOS user and password when macOS asks for them, such as when you allow an app under Privacy & Security or unlock the screen. To run commands from your terminal, use [SSH access](../../python-sdk/ssh-access.md).

| **Property**         | **Value**                                                                                       |
| -------------------- | ----------------------------------------------------------------------------------------------- |
| **User**             | `lume`                                                                                          |
| **Password**         | `lume`                                                                                          |
| **Administrator**    | Yes                                                                                             |
| **`sudo`**           | Does not ask for a password                                                                     |
| **Sign-in at start** | Automatic                                                                                       |
| **Screen lock**      | Only when you lock the screen or the display sleeps, and the sandbox does not sleep on its own. |
