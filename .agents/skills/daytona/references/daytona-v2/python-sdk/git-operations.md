# Git Operations (Python SDK)

Git repository management for agents and programs.

Git operations are the version control actions that an AI agent or a program runs on a Git repository inside a sandbox. They let an agent work on code from a remote repository and share it as a branch for review.

Daytona runs Git operations on repositories in the filesystem of a sandbox, where code in the sandbox sees their changes. Each operation acts on one repository at a path in the sandbox. The repository belongs to that sandbox, apart from the remote that it was cloned from.

Use Git operations when an agent works on code from a repository in a sandbox and shares its changes. To run Git commands in a shell instead, use [process execution](./process-execution.md). Every change of the agent then lands as a commit, so a person can review or revert it.

## Contents

- [Use cases](#use-cases)
- [Clone repositories](#clone-repositories)
- [Get repository status](#get-repository-status)
- [Branch operations](#branch-operations)
- [Stage changes](#stage-changes)
- [Commit changes](#commit-changes)
- [Remote operations](#remote-operations)
- [Initialize a repository](#initialize-a-repository)
- [Reset changes](#reset-changes)
- [Restore files](#restore-files)
- [Get commit history](#get-commit-history)
- [Manage remotes](#manage-remotes)
- [Configure Git](#configure-git)
- [Configure user](#configure-user)
- [Authenticate credentials](#authenticate-credentials)
- [Permissions](#permissions)

## Use cases

Git operations are used when a sandbox works on code that lives in a Git repository.

- **Coding agents.** An agent clones a repository, changes code, commits, and pushes a branch for review. Every step runs through the API, with no shell commands in the sandbox.

- **Branch checks.** A sandbox checks out a branch and runs its tests in isolation. Each branch gets its own sandbox, so one run does not affect another.

- **Private repositories.** Prefer [project secrets for Git over HTTPS](./secrets.md#http-basic-auth) instead of passing a raw token into the sandbox. A username and raw token passed to Git remain available inside the sandbox.

- **Change inspection.** Status, branches, and commit history are read without a shell, for example to show an agent's changes before a commit. Status compares the working tree with the last commit, and history shows the commits that led to it.

- **Rollback of failed attempts.** Reset and restore discard uncommitted changes or unstage files. An agent returns the repository to a known commit and tries again.

## Clone repositories

Clone a repository to copy it, with its history, into a directory of a sandbox. A clone is a new local repository that holds the commits and branches of a remote repository and remembers that remote as its source.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")  # [!code highlight] [!code word:git.clone:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `url` | Sets the repository to clone.<br />**Required**<br />**Format:** a repository URL or a local path |
| `path` | Sets the destination directory in the sandbox.<br />**Required**<br />**Format:** an absolute path, or a path relative to the WORKDIR of the image (the home directory of root when the image sets none or `/`) |
| `branch` | Sets the branch to check out after the clone.<br />**Default:** the default branch of the remote<br />**Only with:** no commit_id |
| `commit_id` | Sets the commit to check out on a detached HEAD after the clone.<br />**Format:** a full commit hash |
| `depth` | Sets the number of commits to fetch for a shallow clone.<br />**Minimum:** `1`<br />**Maximum:** `2147483647` |
| `insecure_skip_tls` | Skips TLS certificate verification for this clone.<br />**Default:** `False` |
| `password` | Sets the password or personal access token for the remote.<br />**Only with:** username |
| `timeout` | Sets how long the SDK waits for the call in seconds.<br />**Default:** `1800`<br />**Value:** `0` for no limit |
| `username` | Sets the username for the remote.<br />**Only with:** password |

> **Notes:**
>
> - **Prerequisites:** The destination directory must be empty or not exist.
> - **Effects:** The request does not write the credentials to the repository configuration or the remote URL.

## Get repository status

Get the status of a repository to see what changed since the last commit. The status of a Git repository compares the working tree and the index with the current commit, and compares the current branch with its upstream branch on a remote.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")

status = sandbox.git.status("/home/daytona/workspace/repo")  # [!code highlight] [!code word:git.status:1]
print(f"Current branch: {status.current_branch}")  # "HEAD" when detached
print(f"Commits ahead: {status.ahead}, behind: {status.behind}")

# staging and worktree hold the porcelain status codes
# (M, A, D, R, ?, ...) or a space when the file is unchanged there.
for file in status.file_status or []:
    print(f"{file.staging}{file.worktree} {file.name}")
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |

> **Notes:**
>
> - **Compatibility:** The request cannot read a bare repository.

## Branch operations

Branch operations are the actions that manage the branches of a repository. A branch is a movable pointer to one commit, and it moves forward each time a commit lands on it. Branches keep separate lines of work apart in one repository.

### List branches

List branches to see which lines of work a repository holds. A Git repository holds local branches, which commits land on, and remote-tracking branches, which mirror the branches of a remote.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")

response = sandbox.git.list_branches("/home/daytona/workspace/repo")  # [!code highlight] [!code word:git.list_branches:1]
for branch in response.items:
    print(branch)
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |

### Create branches

Create a branch to start a separate line of work. A new branch points to the same commit as the branch it starts from, and the two move apart as commits land on each.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")

# Create a new branch
sandbox.git.create_branch("/home/daytona/workspace/repo", "new-feature")  # [!code highlight] [!code word:git.create_branch:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `name` | Sets the name of the new branch.<br />**Required** |

> **Notes:**
>
> - **Effects:** The new branch starts at the current commit, and the current branch does not change, so check out the new branch before you commit to it.

### Check out branches

Check out a branch to switch the working tree to it. A checkout replaces the files of the working tree with the files of the branch and makes it the current branch, so the next commit lands on it.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")
sandbox.git.create_branch("/home/daytona/workspace/repo", "feature-branch")

# Checkout a branch
sandbox.git.checkout_branch("/home/daytona/workspace/repo", "feature-branch")  # [!code highlight] [!code word:git.checkout_branch:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `branch` | Sets the branch to check out.<br />**Required**<br />**Format:** a branch name, not a commit or a tag |

> **Notes:**
>
> - **Effects:** When the branch exists only on one remote, the request creates a local branch that tracks it.

### Delete branches

Delete a branch to remove a line of work that is merged or no longer needed. Deleting a branch removes the pointer, not the commits that other branches also hold.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")
sandbox.git.create_branch("/home/daytona/workspace/repo", "old-feature")

# Delete a branch
sandbox.git.delete_branch("/home/daytona/workspace/repo", "old-feature")  # [!code highlight] [!code word:git.delete_branch:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `name` | Sets the branch to delete.<br />**Required**<br />**Format:** a branch name other than the checked-out branch |
| `force` | Deletes the branch even when it has unmerged commits.<br />**Default:** `False` |

## Stage changes

Stage changes to choose which of them the next commit records. Git keeps staged changes in the index, an area between the working tree and the commit history.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")
sandbox.fs.write_text("/home/daytona/workspace/repo/README.md", "# Updated\n")

sandbox.git.add("/home/daytona/workspace/repo", ["README.md"])  # [!code highlight] [!code word:git.add:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `files` | Sets the files to stage.<br />**Required**<br />**Format:** paths relative to the repository path |

## Commit changes

Commit changes to record the staged changes as a new commit on the current branch. A commit stores the state of the tracked files and a link to its parent commit.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")
sandbox.fs.write_text("/home/daytona/workspace/repo/README.md", "# Updated\n")

# Stage and commit changes
sandbox.git.add("/home/daytona/workspace/repo", ["README.md"])
commit = sandbox.git.commit(  # [!code highlight] [!code word:git.commit:1]
    "/home/daytona/workspace/repo",  # [!code highlight]
    "Update documentation",  # [!code highlight]
    author="John Doe",  # [!code highlight]
    email="john@example.com",  # [!code highlight]
)  # [!code highlight]
print(f"Commit hash: {commit.hash}")
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `message` | Sets the commit message.<br />**Required** |
| `author` | Sets the author name of the commit.<br />**Required** |
| `email` | Sets the author email of the commit.<br />**Required** |
| `allow_empty` | Allows a commit with nothing staged.<br />**Default:** `False` |

> **Notes:**
>
> - **Effects:** The request records the author and email as both the author and the committer of this commit, and does not write them to the Git configuration.

## Remote operations

Remote operations are the actions that exchange commits between a repository and a remote, another copy of the repository that usually lives on a Git host. A push sends commits to the remote, and a pull brings commits from it.

### Push changes

Push changes to send local commits to a remote branch. A push adds the commits to the remote branch and moves that branch forward to the latest of them.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/YOUR_ORG/YOUR_REPO.git", "/home/daytona/workspace/repo")
sandbox.fs.write_text("/home/daytona/workspace/repo/README.md", "# Updated\n")
sandbox.git.add("/home/daytona/workspace/repo", ["README.md"])
sandbox.git.commit(
    "/home/daytona/workspace/repo",
    "Update documentation",
    author="John Doe",
    email="john@example.com",
)

sandbox.git.push(  # [!code highlight] [!code word:git.push:1]
    "/home/daytona/workspace/repo",  # [!code highlight]
    username="git",  # [!code highlight]
    password="YOUR_GITHUB_TOKEN",  # [!code highlight]
)  # [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `branch` | Sets the local branch to push.<br />**Default:** the current branch |
| `password` | Sets the password or personal access token for the remote.<br />**Only with:** username |
| `remote` | Sets the remote to push to.<br />**Default:** `"origin"`<br />**Format:** the name of a configured remote |
| `set_upstream` | Sets the pushed branch as the upstream of the local branch.<br />**Default:** `False` |
| `timeout` | Sets how long the SDK waits for the call in seconds.<br />**Default:** `1800`<br />**Value:** `0` for no limit |
| `username` | Sets the username for the remote.<br />**Only with:** password |

> **Notes:**
>
> - **Compatibility:** On a detached HEAD, branch is required.
> - **Effects:** The request does not run the Git hooks of the repository.
> - **Recovery:** If the remote branch has commits that the local branch lacks, pull them, then push again. The [pull](#pull-changes) works only when the local branch has no commits that the remote branch lacks.

### Pull changes

Pull changes to bring the commits of a remote branch into a local branch. A pull fetches the new commits and moves the local branch forward to the latest of them.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")

sandbox.git.pull("/home/daytona/workspace/repo")  # [!code highlight] [!code word:git.pull:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `branch` | Sets the branch to pull.<br />**Format:** the name of the checked-out branch |
| `password` | Sets the password or personal access token for the remote.<br />**Only with:** username |
| `remote` | Sets the remote to pull from.<br />**Default:** the upstream remote of the current branch, or `"origin"` when branch is set<br />**Format:** the name of a configured remote |
| `timeout` | Sets how long the SDK waits for the call in seconds.<br />**Default:** `1800`<br />**Value:** `0` for no limit |
| `username` | Sets the username for the remote.<br />**Only with:** password |

> **Notes:**
>
> - **Limits:** The sandbox ends a pull that runs for more than 31 minutes.
> - **Effects:** The request only moves the current branch forward and never creates a merge commit, so a pull of diverged branches fails.

## Initialize a repository

Initialize a repository to start an empty one in a directory. A new repository has no commits, and no remote until one is added.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

sandbox.git.init("/home/daytona/workspace/repo")  # [!code highlight] [!code word:git.init:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory of the new repository.<br />**Required** |
| `bare` | Creates a bare repository without a working tree.<br />**Default:** `False` |
| `initial_branch` | Sets the name of the initial branch.<br />**Default:** the init.defaultBranch setting of Git |

> **Notes:**
>
> - **Effects:** The request creates the directory and any missing parent directories.

## Reset changes

Reset changes to move the current branch to a commit. A reset moves the branch pointer, and depending on its mode it also makes the index and the working tree match that commit.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")

# Reset HEAD and the index to the previous commit, keep the working tree
sandbox.git.reset("/home/daytona/workspace/repo", target="HEAD~1")  # [!code highlight] [!code word:git.reset:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `files` | Sets the files to reset.<br />**Format:** paths relative to the repository path<br />**Only with:** mode `mixed` |
| `mode` | Sets the reset mode.<br />**Default:** `"mixed"`<br />**Value:** `mixed`, `soft`, `hard`, `merge`, or `keep` |
| `target` | Sets the commit to reset to.<br />**Default:** `"HEAD"` |

## Restore files

Restore files to return them to an earlier state. Restoring a file in the working tree replaces its content, and restoring it in the index replaces its staged version.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")
sandbox.fs.write_text("/home/daytona/workspace/repo/README.md", "# Updated\n")

# Restore a file in the working tree
sandbox.git.restore("/home/daytona/workspace/repo", ["README.md"])  # [!code highlight] [!code word:git.restore:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `files` | Sets the files to restore.<br />**Required**<br />**Format:** paths relative to the repository path |
| `source` | Sets the commit, branch, or tag to restore from.<br />**Default:** the index for the working tree, and `"HEAD"` for the index |
| `staged` | Restores the index entry of each file.<br />**Default:** `False` |
| `worktree` | Restores the working tree copy of each file.<br />**Default:** `True`, or `False` when staged is `True` |

> **Notes:**
>
> - **Compatibility:** Set at least one of staged or worktree to `True`.

## Get commit history

Get commit history to see the commits that led to the current state of a repository. The history of a branch is every commit reachable from its latest commit through parent links.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone("https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo")

# Commits are returned newest first
history = sandbox.git.history("/home/daytona/workspace/repo")  # [!code highlight] [!code word:git.history:1]
for commit in history.items:
    print(f"{commit.hash}: {commit.message}")
    print(f"  {commit.author} <{commit.email}> at {commit.timestamp}")
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |

> **Notes:**
>
> - **Prerequisites:** The repository must have at least one commit.
> - **Effects:** The response holds every commit in one list, with no paging, and only the first line of each commit message.

## Manage remotes

Manage remotes to set where a repository pushes to and pulls from. A remote is a name for the URL of another copy of the repository, and a clone names its source origin.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.init("/home/daytona/workspace/repo")

# Add a remote
sandbox.git.add_remote("/home/daytona/workspace/repo", "origin", "https://github.com/octocat/Spoon-Knife.git")  # [!code highlight] [!code word:git.add_remote:1]

# List remotes
remotes = sandbox.git.list_remotes("/home/daytona/workspace/repo")  # [!code highlight] [!code word:git.list_remotes:1]
for remote in remotes.items:
    print(f"{remote.name}: {remote.url}")
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `name` | Sets the name of the new remote.<br />**Required** |
| `url` | Sets the URL of the new remote.<br />**Required** |

> **Notes:**
>
> - **Effects:** The list replaces any username and password in a remote URL with `***`.

## Configure Git

Configure Git to change how it behaves, such as which editor it opens. Git reads its configuration as keys and values, from a global file for a user and from a local file in each repository.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

# Set a config value at the global scope
sandbox.git.set_config("core.editor", "vim")  # [!code highlight] [!code word:git.set_config:1]

# Get a config value (None when unset)
editor = sandbox.git.get_config("core.editor")  # [!code highlight] [!code word:git.get_config:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `key` | Sets the configuration key.<br />**Required**<br />**Format:** a section and a name separated by a period |
| `value` | Sets the configuration value.<br />**Required** |
| `path` | Sets the path of the repository for the local scope.<br />**Required** with scope `local` |
| `scope` | Sets the configuration scope.<br />**Default:** `"global"`<br />**Value:** `global` or `local` |

## Configure user

Configure the user to set the name and email that Git records as the author of new commits. Git reads both from its configuration, and every commit carries them.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

# Configure the global Git user
sandbox.git.set_config("user.name", "John Doe")  # [!code highlight] [!code word:git.set_config:1]
sandbox.git.set_config("user.email", "john@example.com")  # [!code highlight] [!code word:git.set_config:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `key` | Sets the configuration key.<br />**Required**<br />**Format:** a section and a name separated by a period |
| `value` | Sets the configuration value.<br />**Required** |
| `path` | Sets the path of the repository for the local scope.<br />**Required** with scope `local` |
| `scope` | Sets the configuration scope.<br />**Default:** `"global"`<br />**Value:** `global` or `local` |

> **Notes:**
>
> - **Effects:** Commits through the API take their author from the commit request, so the configured user applies to commits made with Git in a shell.

## Authenticate credentials

Authenticate credentials to give Git access to private remote repositories. For HTTPS, prefer an attached [project secret](./secrets.md#http-basic-auth) restricted to the Git host. The username and password arguments below pass a raw credential into the sandbox. Secrets do not replace SSH private keys or local commit-signing keys.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.git.clone(  # [!code highlight]
    "https://github.com/YOUR_ORG/YOUR_REPO.git",  # [!code highlight]
    "/home/daytona/workspace/repo",  # [!code highlight]
    username="git",  # [!code highlight] [!code word:username:1]
    password="YOUR_GITHUB_TOKEN",  # [!code highlight] [!code word:password:1]
)  # [!code highlight]

sandbox.git.push(  # [!code highlight]
    "/home/daytona/workspace/repo",  # [!code highlight]
    username="git",  # [!code highlight] [!code word:username:1]
    password="YOUR_GITHUB_TOKEN"  # [!code highlight] [!code word:password:1]
)  # [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `url` | Sets the repository to clone.<br />**Required**<br />**Format:** a repository URL or a local path |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `password` | Sets the password or personal access token for the remote.<br />**Only with:** username |
| `username` | Sets the username for the remote.<br />**Only with:** password |

> **Notes:**
>
> - **Effects:** The request does not store the credentials, so send them with each clone, push, or pull.

## Permissions

Git access runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:git operation grants the same access to a single sandbox, without an API key, and setting a Git configuration value also needs the toolbox:exec operation. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                                                          |
| --------------------- | ----------------------------------------------------------------------------------- |
| **`write:sandboxes`** | Clone, initialize, inspect, branch, commit, reset, push, pull, and configure repositories |
