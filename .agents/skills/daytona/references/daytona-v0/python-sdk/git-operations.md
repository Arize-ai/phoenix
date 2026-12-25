## Contents

- Use Secrets for private GitHub repositories
- Basic operations
- Branch operations
- Stage changes
- Commit changes
- Remote operations
- Advanced operations




Git operations are available through the `git` module of a sandbox. Operations run through the Daytona API, so your application works with repositories in a sandbox directly, without installing Git clients or executing shell commands inside it.

The `git` module covers cloning repositories, checking status, managing branches, staging and committing changes, pushing and pulling with authentication, and inspecting commit history. For private GitHub repositories, prefer [named Secrets with Git over HTTPS](#use-secrets-for-private-github-repositories) instead of passing raw tokens to Git operations.

## Use Secrets for private GitHub repositories

Before creating the sandbox, [provision `github-token`](./secrets.md#create-a-secret) in the same organization. Set exact allowed hosts to `github.com` for Git and `api.github.com` for the GitHub CLI. Provisioning requires `manage:secrets`; mounting an existing name requires `write:sandboxes`, not `manage:secrets`.

The following example mounts the secret as `GH_TOKEN`, installs the GitHub CLI, and configures its Git credential helper. Replace `OWNER/REPO` with a repository the token can access. Use a repository-scoped token with only the GitHub permissions your workflow requires.

```python
from daytona import Daytona
from daytona.v0 import CreateSandboxFromSnapshotParams

daytona = Daytona()
sandbox = daytona.v0.create(CreateSandboxFromSnapshotParams(
    secrets={"GH_TOKEN": "github-token"},
))

response = sandbox.process.exec(
    "sudo apt-get update -qq && sudo apt-get install -y -qq gh "
    "&& gh auth setup-git "
    "&& git clone https://github.com/OWNER/REPO.git workspace/repo",
    timeout=120,
)
print(response.result)
```

`GH_TOKEN` contains a placeholder, not the real token. Git sends it through HTTPS Basic authentication; Daytona substitutes it at the allowed host. Subsequent `git pull` and `git push` commands use the same helper. This does not support SSH, and it does not restrict which GitHub actions the token authorizes. See [HTTP Basic Auth](./secrets.md#http-basic-auth) and the [Flue example](https://www.daytona.io/docs/en/guides/flue/flue-autonomous-bug-fix-agent).

The SDK Git methods below are separate API operations. Passing a raw token as their `password` sends that value into sandbox Git tooling; it does not mount or resolve a named Secret. Their credential parameters are not a substitute for the mounted-placeholder workflow above.

## Basic operations

Daytona provides methods to clone, check status, and manage Git repositories in sandboxes.

Git operations assume you are operating in the sandbox user's home directory (e.g. `workspace` implies `/home/[username]/workspace`). Use a leading `/` when providing absolute paths.

### Clone repositories

Clone a Git repository into a sandbox by providing the URL and path to clone it to. You can clone public or private repositories, specific branches or commits. The authentication examples below show the credential-exposing API alternative; prefer the [Secrets workflow](#use-secrets-for-private-github-repositories) for private repositories.

```python
# Basic clone
sandbox.git.clone(
    url="https://github.com/user/repo.git",
    path="workspace/repo"
)

# Clone with authentication
sandbox.git.clone(
    url="https://github.com/user/repo.git",
    path="workspace/repo",
    username="git",
    password="personal_access_token"
)

# Clone specific branch
sandbox.git.clone(
    url="https://github.com/user/repo.git",
    path="workspace/repo",
    branch="develop"
)

# Clone a specific commit (detached HEAD)
sandbox.git.clone(
    url="https://github.com/user/repo.git",
    path="workspace/repo-old",
    commit_id="abc123def456"
)

# Clone from a self-signed internal Git server (insecure)
sandbox.git.clone(
    url="https://internal-git.example.com/org/repo.git",
    path="workspace/repo",
    insecure_skip_tls=True
)
```

### Get repository status

Get the status of a Git repository by providing the path to the repository.

You can get the current branch, modified files, and the number of commits ahead and behind the upstream tracking branch. When no upstream is configured, `ahead` and `behind` are zero and `branch_published` is false. The response also includes `upstream` (for example `origin/main`) and `detached` when HEAD is not on a branch.

```python
# Get repository status
status = sandbox.git.status("workspace/repo")
print(f"Current branch: {status.current_branch}")
print(f"Upstream: {status.upstream}")
print(f"Detached HEAD: {status.detached}")
print(f"Commits ahead: {status.ahead}")
print(f"Commits behind: {status.behind}")
for file in status.file_status:
    print(f"File: {file.name}")

# List branches
response = sandbox.git.branches("workspace/repo")
print(f"Checked out branch: {response.current}")
for branch in response.branches:
    print(f"Branch: {branch}")
```

## Branch operations

Daytona provides methods to manage branches in Git repositories. You can create, switch, and delete branches. Checkout accepts a branch name or a commit SHA.

### Create branches

Create a new branch by providing the path to the repository and the name of the new branch.

```python
# Create a new branch
sandbox.git.create_branch("workspace/repo", "new-feature")
```

### Checkout branches or commits

Checkout a branch or commit by providing the path to the repository and the name of the branch or commit SHA. Pass a commit SHA to enter detached HEAD state.

```python
# Checkout a branch
sandbox.git.checkout_branch("workspace/repo", "feature-branch")

# Checkout a commit (detached HEAD)
sandbox.git.checkout_branch("workspace/repo", "abc123def456")
```

### Delete branches

Delete a branch by providing the path to the repository and the name of the branch.

```python
# Delete a branch
sandbox.git.delete_branch("workspace/repo", "old-feature")
```

## Stage changes

Stage specific files, all changes, or the whole repository by providing the path to the repository and the files to stage.

```python
# Stage a single file
sandbox.git.add("workspace/repo", ["file.txt"])

# Stage multiple files
sandbox.git.add("workspace/repo", [
    "src/main.py",
    "tests/test_main.py",
    "README.md"
])
```

## Commit changes

Commit changes by providing the path to the repository, the message, author, and email.

```python
# Stage and commit changes
sandbox.git.add("workspace/repo", ["README.md"])
sandbox.git.commit(
    path="workspace/repo",
    message="Update documentation",
    author="John Doe",
    email="john@example.com",
    allow_empty=True
)
```

## Remote operations

Daytona provides methods to work with remote repositories in Git. You can push and pull changes from remote repositories.

### Push changes

Push changes to a remote repository by providing its path. For named Secrets, run `git push` inside the sandbox after configuring the [HTTPS credential helper](#use-secrets-for-private-github-repositories). The API authentication examples below pass the supplied credential into sandbox Git tooling.

```python
# Push using existing authentication; no credentials supplied in this call
sandbox.git.push("workspace/repo")

# Push with authentication
sandbox.git.push(
    path="workspace/repo",
    username="user",
    password="github_token"
)
```

### Pull changes

Pull changes from a remote repository by providing its path. For named Secrets, run `git pull` inside the sandbox after configuring the [HTTPS credential helper](#use-secrets-for-private-github-repositories). The API authentication examples below pass the supplied credential into sandbox Git tooling.

```python
# Pull without authentication
sandbox.git.pull("workspace/repo")

# Pull with authentication
sandbox.git.pull(
    path="workspace/repo",
    username="user",
    password="github_token"
)
```

## Advanced operations

Daytona provides additional Git operations to initialize repositories, reset and restore changes, manage remotes, configure Git, and persist credentials. Commit history is available through the [Toolbox API](../api/README.md#daytona-toolbox) only.

### Initialize a repository

Initialize a new Git repository by providing the path to the repository and the name of the first branch. When no initial branch is provided, the Git default applies. Set `bare` to create a repository without a working tree.

```python
# Initialize a repository
sandbox.git.init("workspace/repo")

# Initialize a repository with an initial branch
sandbox.git.init("workspace/repo", initial_branch="main")

# Initialize a bare repository
sandbox.git.init("workspace/repo.git", bare=True)
```

### Reset changes

Reset the current HEAD to the specified state by providing the path to the repository, the mode and the target revision to reset to. Pass `files` to constrain the reset to specific paths.

- **Mode**: **`soft`**, **`mixed`** (default), **`hard`**, **`merge`**, or **`keep`**
- **Target**: any revision; defaults to **`HEAD`**

```python
# Unstage all changes (mixed reset to HEAD)
sandbox.git.reset("workspace/repo")

# Hard reset to the previous commit
sandbox.git.reset("workspace/repo", mode="hard", target="HEAD~1")

# Unstage specific files
sandbox.git.reset("workspace/repo", files=["src/main.py"])
```

### Restore files

Restore working tree files or unstage changes by providing the path to the repository, the files to restore, the source revision, and whether to restore from the staged index or working tree. When neither `staged` nor `worktree` is set, the working tree is restored, which discards local changes to the files.

```python
# Discard working tree changes
sandbox.git.restore("workspace/repo", ["file.txt"])

# Unstage changes
sandbox.git.restore("workspace/repo", ["file.txt"], staged=True)

# Restore file contents from a previous commit
sandbox.git.restore("workspace/repo", ["file.txt"], source="HEAD~1")
```

### Get commit history

Return the commit log for a repository.

**API:**

```bash
curl 'https://proxy.app.daytona.io/toolbox/{sandboxId}/git/history?path=workspace/repo'
```

### Manage remotes

List remotes, add a remote, or get the URL of a remote by providing the path to the repository, the name of the remote, and the URL of the remote. Listing returns the name and URL of each remote configured in the repository.

1. Set **`fetch`** to **`true`** to fetch from the remote immediately after adding it
2. Set **`overwrite`** to **`true`** to replace an existing remote with the same name

```python
# Add a remote
sandbox.git.remote_add("workspace/repo", "origin", "https://github.com/user/repo.git")

# Add a remote, fetch from it, and replace an existing remote with the same name
sandbox.git.remote_add(
    path="workspace/repo",
    name="upstream",
    url="https://github.com/other/repo.git",
    fetch=True,
    overwrite=True
)

# Get the URL of a remote (None when it does not exist)
url = sandbox.git.remote_get("workspace/repo", "origin")

# List remotes
response = sandbox.git.remotes("workspace/repo")
for remote in response.remotes:
    print(f"{remote.name}: {remote.url}")
```

### Configure Git

Read or write Git config values by providing the key and the value. Set **`scope`** to **`local`** together with the repository **`path`** to configure a single repository.

- **Scope**: **`global`** (default), **`local`**, or **`system`**

```python
# Set a config value at the global scope
sandbox.git.set_config("core.editor", "vim")

# Set a config value for a single repository
sandbox.git.set_config(
    key="core.editor",
    value="vim",
    scope="local",
    path="workspace/repo"
)

# Get a config value (None when unset)
editor = sandbox.git.get_config("core.editor")
```

### Configure user

Configure the Git user name and email by providing the `name` and `email` values. Set `scope` to `local` together with the repository `path` to configure the user for a single repository.

- **Scope**: **`global`** (default), **`local`**

```python
# Configure the global Git user
sandbox.git.configure_user("John Doe", "john@example.com")

# Configure the user for a single repository
sandbox.git.configure_user(
    name="John Doe",
    email="john@example.com",
    scope="local",
    path="workspace/repo"
)
```

### Authenticate credentials

The `dangerously_authenticate` / `dangerouslyAuthenticate` methods persist the supplied credential globally through Git's credential store. Credentials are written in plaintext on disk. Do not use these methods to store raw third-party tokens in a sandbox or snapshot.

For GitHub, use the [named Secrets workflow](#use-secrets-for-private-github-repositories) instead. Its GitHub CLI credential helper reads the mounted placeholder without storing the real token.

- **Host**: defaults to **`github.com`**
- **Protocol**: defaults to **`https`**
