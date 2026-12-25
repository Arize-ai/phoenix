## Contents

- Use Secrets for private GitHub repositories
- Basic operations
- Branch operations
- Stage changes
- Commit changes
- Remote operations
- Advanced operations
- See Also




Git operations are available through the `git` module of a sandbox. Operations run through the Daytona API, so your application works with repositories in a sandbox directly, without installing Git clients or executing shell commands inside it.

The `git` module covers cloning repositories, checking status, managing branches, staging and committing changes, pushing and pulling with authentication, and inspecting commit history. For private GitHub repositories, prefer [named Secrets with Git over HTTPS](#use-secrets-for-private-github-repositories) instead of passing raw tokens to Git operations.

## Use Secrets for private GitHub repositories

Before creating the sandbox, [provision `github-token`](./secrets.md#create-a-secret) in the same organization. Set exact allowed hosts to `github.com` for Git and `api.github.com` for the GitHub CLI. Provisioning requires `manage:secrets`; mounting an existing name requires `write:sandboxes`, not `manage:secrets`.

The following example mounts the secret as `GH_TOKEN`, installs the GitHub CLI, and configures its Git credential helper. Replace `OWNER/REPO` with a repository the token can access. Use a repository-scoped token with only the GitHub permissions your workflow requires.


`GH_TOKEN` contains a placeholder, not the real token. Git sends it through HTTPS Basic authentication; Daytona substitutes it at the allowed host. Subsequent `git pull` and `git push` commands use the same helper. This does not support SSH, and it does not restrict which GitHub actions the token authorizes. See [HTTP Basic Auth](./secrets.md#http-basic-auth) and the [Flue example](https://www.daytona.io/docs/en/guides/flue/flue-autonomous-bug-fix-agent).

The SDK Git methods below are separate API operations. Passing a raw token as their `password` sends that value into sandbox Git tooling; it does not mount or resolve a named Secret. Their credential parameters are not a substitute for the mounted-placeholder workflow above.

## Basic operations

Daytona provides methods to clone, check status, and manage Git repositories in sandboxes.

Git operations assume you are operating in the sandbox user's home directory (e.g. `workspace` implies `/home/[username]/workspace`). Use a leading `/` when providing absolute paths.

### Clone repositories

Clone a Git repository into a sandbox by providing the URL and path to clone it to. You can clone public or private repositories, specific branches or commits. The authentication examples below show the credential-exposing API alternative; prefer the [Secrets workflow](#use-secrets-for-private-github-repositories) for private repositories.

```java
// Basic clone
sandbox.git.clone("https://github.com/user/repo.git", "workspace/repo");

// Clone with authentication
sandbox.git.clone(
    "https://github.com/user/repo.git",
    "workspace/repo",
    null,
    null,
    "git",
    "personal_access_token"
);

// Clone specific branch
sandbox.git.clone(
    "https://github.com/user/repo.git",
    "workspace/repo",
    "develop",
    null,
    null,
    null
);

// Clone a specific commit (detached HEAD)
sandbox.git.clone(
    "https://github.com/user/repo.git",
    "workspace/repo-old",
    null,
    "abc123def456",
    null,
    null
);

// Clone from a self-signed internal Git server (insecure)
sandbox.git.clone(
    "https://internal-git.example.com/org/repo.git",
    "workspace/repo",
    null,
    null,
    null,
    null,
    true
);
```

### Get repository status

Get the status of a Git repository by providing the path to the repository.

You can get the current branch, modified files, and the number of commits ahead and behind the upstream tracking branch. When no upstream is configured, `ahead` and `behind` are zero and `branch_published` is false. The response also includes `upstream` (for example `origin/main`) and `detached` when HEAD is not on a branch.

```java
import io.daytona.sdk.model.GitStatus;
import java.util.List;

// Get repository status
GitStatus status = sandbox.git.status("workspace/repo");
System.out.println("Current branch: " + status.getCurrentBranch());
System.out.println("Commits ahead: " + status.getAhead());
System.out.println("Commits behind: " + status.getBehind());
for (GitStatus.FileStatus file : status.getFileStatus()) {
    System.out.println("File: " + file.getPath());
}

// List branches
Object rawBranches = sandbox.git.branches("workspace/repo").get("branches");
if (rawBranches instanceof List<?> branchList) {
    for (Object branch : branchList) {
        System.out.println("Branch: " + branch);
    }
}
```

## Branch operations

Daytona provides methods to manage branches in Git repositories. You can create, switch, and delete branches. Checkout accepts a branch name or a commit SHA.

### Create branches

Create a new branch by providing the path to the repository and the name of the new branch.

```java
// Create a new branch
sandbox.git.createBranch("workspace/repo", "new-feature");
```

### Checkout branches or commits

Checkout a branch or commit by providing the path to the repository and the name of the branch or commit SHA. Pass a commit SHA to enter detached HEAD state.

```java
// Checkout a branch
sandbox.git.checkoutBranch("workspace/repo", "feature-branch");

// Checkout a commit (detached HEAD)
sandbox.git.checkoutBranch("workspace/repo", "abc123def456");
```

### Delete branches

Delete a branch by providing the path to the repository and the name of the branch.

```java
// Delete a branch
sandbox.git.deleteBranch("workspace/repo", "old-feature");
```

## Stage changes

Stage specific files, all changes, or the whole repository by providing the path to the repository and the files to stage.

```java
import java.util.List;

// Stage a single file
sandbox.git.add("workspace/repo", List.of("file.txt"));

// Stage multiple files
sandbox.git.add(
    "workspace/repo",
    List.of("src/main.py", "tests/test_main.py", "README.md")
);

// Stage whole repository
sandbox.git.add("workspace/repo", List.of("."));
```

## Commit changes

Commit changes by providing the path to the repository, the message, author, and email.

```java
import io.daytona.sdk.model.GitCommitResponse;
import java.util.List;

// Stage and commit changes
sandbox.git.add("workspace/repo", List.of("README.md"));
GitCommitResponse response = sandbox.git.commit(
    "workspace/repo",
    "Update documentation",
    "John Doe",
    "john@example.com"
);
System.out.println("Commit hash: " + response.getHash());
```

## Remote operations

Daytona provides methods to work with remote repositories in Git. You can push and pull changes from remote repositories.

### Push changes

Push changes to a remote repository by providing its path. For named Secrets, run `git push` inside the sandbox after configuring the [HTTPS credential helper](#use-secrets-for-private-github-repositories). The API authentication examples below pass the supplied credential into sandbox Git tooling.

```java
// Push using existing authentication; no credentials supplied in this call
sandbox.git.push("workspace/repo");
```

### Pull changes

Pull changes from a remote repository by providing its path. For named Secrets, run `git pull` inside the sandbox after configuring the [HTTPS credential helper](#use-secrets-for-private-github-repositories). The API authentication examples below pass the supplied credential into sandbox Git tooling.

```java
// Pull without authentication
sandbox.git.pull("workspace/repo");
```

## Advanced operations

Daytona provides additional Git operations to initialize repositories, reset and restore changes, manage remotes, configure Git, and persist credentials. Commit history is available through the [Toolbox API](../api/README.md#daytona-toolbox) only.

### Initialize a repository

Initialize a new Git repository by providing the path to the repository and the name of the first branch. When no initial branch is provided, the Git default applies. Set `bare` to create a repository without a working tree.

```java
// Initialize a repository
sandbox.git.init("workspace/repo");

// Initialize a repository with an initial branch
sandbox.git.init("workspace/repo", false, "main");

// Initialize a bare repository
sandbox.git.init("workspace/repo.git", true, null);
```

### Reset changes

Reset the current HEAD to the specified state by providing the path to the repository, the mode and the target revision to reset to. Pass `files` to constrain the reset to specific paths.

- **Mode**: **`soft`**, **`mixed`** (default), **`hard`**, **`merge`**, or **`keep`**
- **Target**: any revision; defaults to **`HEAD`**

```java
import java.util.List;

// Unstage all changes (mixed reset to HEAD)
sandbox.git.reset("workspace/repo");

// Hard reset to the previous commit
sandbox.git.reset("workspace/repo", "hard", "HEAD~1", null);

// Unstage specific files
sandbox.git.reset("workspace/repo", null, null, List.of("src/Main.java"));
```

### Restore files

Restore working tree files or unstage changes by providing the path to the repository, the files to restore, the source revision, and whether to restore from the staged index or working tree. When neither `staged` nor `worktree` is set, the working tree is restored, which discards local changes to the files.

```java
import java.util.List;

// Discard working tree changes
sandbox.git.restore("workspace/repo", List.of("file.txt"));

// Unstage changes
sandbox.git.restore("workspace/repo", List.of("file.txt"), true, null, null);

// Restore file contents from a previous commit
sandbox.git.restore("workspace/repo", List.of("file.txt"), null, null, "HEAD~1");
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

```java
// Add a remote
sandbox.git.remoteAdd("workspace/repo", "origin", "https://github.com/user/repo.git");

// Add a remote, fetch from it, and replace an existing remote with the same name
sandbox.git.remoteAdd(
    "workspace/repo",
    "upstream",
    "https://github.com/other/repo.git",
    true,
    true
);

// Get the URL of a remote (null when it does not exist)
String url = sandbox.git.remoteGet("workspace/repo", "origin");

// List remotes
var remotes = sandbox.git.remotes("workspace/repo");
```

### Configure Git

Read or write Git config values by providing the key and the value. Set **`scope`** to **`local`** together with the repository **`path`** to configure a single repository.

- **Scope**: **`global`** (default), **`local`**, or **`system`**

```java
// Set a config value at the global scope
sandbox.git.setConfig("core.editor", "vim");

// Set a config value for a single repository
sandbox.git.setConfig("core.editor", "vim", "local", "workspace/repo");

// Get a config value (null when unset)
String editor = sandbox.git.getConfig("core.editor");
```

### Configure user

Configure the Git user name and email by providing the `name` and `email` values. Set `scope` to `local` together with the repository `path` to configure the user for a single repository.

- **Scope**: **`global`** (default), **`local`**

```java
// Configure the global Git user
sandbox.git.configureUser("John Doe", "john@example.com");

// Configure the user for a single repository
sandbox.git.configureUser(
    "John Doe",
    "john@example.com",
    "local",
    "workspace/repo"
);
```

### Authenticate credentials

The `dangerously_authenticate` / `dangerouslyAuthenticate` methods persist the supplied credential globally through Git's credential store. Credentials are written in plaintext on disk. Do not use these methods to store raw third-party tokens in a sandbox or snapshot.

For GitHub, use the [named Secrets workflow](#use-secrets-for-private-github-repositories) instead. Its GitHub CLI credential helper reads the mounted placeholder without storing the real token.

- **Host**: defaults to **`github.com`**
- **Protocol**: defaults to **`https`**

## See Also
- [Python SDK - git-operations](../python-sdk/git-operations.md)
- [TypeScript SDK - git-operations](../typescript-sdk/git-operations.md)
