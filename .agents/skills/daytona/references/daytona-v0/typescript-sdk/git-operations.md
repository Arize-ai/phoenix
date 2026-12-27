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

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v0.create({
  secrets: { GH_TOKEN: 'github-token' },
})

const response = await sandbox.process.executeCommand(
  'sudo apt-get update -qq && sudo apt-get install -y -qq gh ' +
    '&& gh auth setup-git ' +
    '&& git clone https://github.com/OWNER/REPO.git workspace/repo',
  undefined,
  undefined,
  120
)
console.log(response.result)
```

`GH_TOKEN` contains a placeholder, not the real token. Git sends it through HTTPS Basic authentication; Daytona substitutes it at the allowed host. Subsequent `git pull` and `git push` commands use the same helper. This does not support SSH, and it does not restrict which GitHub actions the token authorizes. See [HTTP Basic Auth](./secrets.md#http-basic-auth) and the [Flue example](https://www.daytona.io/docs/en/guides/flue/flue-autonomous-bug-fix-agent).

The SDK Git methods below are separate API operations. Passing a raw token as their `password` sends that value into sandbox Git tooling; it does not mount or resolve a named Secret. Their credential parameters are not a substitute for the mounted-placeholder workflow above.

## Basic operations

Daytona provides methods to clone, check status, and manage Git repositories in sandboxes.

Git operations assume you are operating in the sandbox user's home directory (e.g. `workspace` implies `/home/[username]/workspace`). Use a leading `/` when providing absolute paths.

### Clone repositories

Clone a Git repository into a sandbox by providing the URL and path to clone it to. You can clone public or private repositories, specific branches or commits. The authentication examples below show the credential-exposing API alternative; prefer the [Secrets workflow](#use-secrets-for-private-github-repositories) for private repositories.

```typescript
// Basic clone
await sandbox.git.clone(
    "https://github.com/user/repo.git",
    "workspace/repo"
);

// Clone with authentication
await sandbox.git.clone(
    "https://github.com/user/repo.git",
    "workspace/repo",
    undefined,
    undefined,
    "git",
    "personal_access_token"
);

// Clone specific branch
await sandbox.git.clone(
    "https://github.com/user/repo.git",
    "workspace/repo",
    "develop"
);

// Clone a specific commit (detached HEAD)
await sandbox.git.clone(
    "https://github.com/user/repo.git",
    "workspace/repo-old",
    undefined,
    "abc123def456"
);

// Clone from a self-signed internal Git server (insecure)
await sandbox.git.clone(
    "https://internal-git.example.com/org/repo.git",
    "workspace/repo",
    undefined,
    undefined,
    undefined,
    undefined,
    true
);
```

### Get repository status

Get the status of a Git repository by providing the path to the repository.

You can get the current branch, modified files, and the number of commits ahead and behind the upstream tracking branch. When no upstream is configured, `ahead` and `behind` are zero and `branch_published` is false. The response also includes `upstream` (for example `origin/main`) and `detached` when HEAD is not on a branch.

```typescript
// Get repository status
const status = await sandbox.git.status("workspace/repo");
console.log(`Current branch: ${status.currentBranch}`);
console.log(`Upstream: ${status.upstream}`);
console.log(`Detached HEAD: ${status.detached}`);
console.log(`Commits ahead: ${status.ahead}`);
console.log(`Commits behind: ${status.behind}`);
status.fileStatus.forEach(file => {
    console.log(`File: ${file.name}`);
});

// List branches
const response = await sandbox.git.branches("workspace/repo");
console.log(`Checked out branch: ${response.current}`);
response.branches.forEach(branch => {
    console.log(`Branch: ${branch}`);
});
```

## Branch operations

Daytona provides methods to manage branches in Git repositories. You can create, switch, and delete branches. Checkout accepts a branch name or a commit SHA.

### Create branches

Create a new branch by providing the path to the repository and the name of the new branch.

```typescript
// Create new branch
await sandbox.git.createBranch('workspace/repo', 'new-feature');
```

### Checkout branches or commits

Checkout a branch or commit by providing the path to the repository and the name of the branch or commit SHA. Pass a commit SHA to enter detached HEAD state.

```typescript
// Checkout a branch
await sandbox.git.checkoutBranch('workspace/repo', 'feature-branch');

// Checkout a commit (detached HEAD)
await sandbox.git.checkoutBranch('workspace/repo', 'abc123def456');
```

### Delete branches

Delete a branch by providing the path to the repository and the name of the branch.

```typescript
// Delete a branch
await sandbox.git.deleteBranch('workspace/repo', 'old-feature');
```

## Stage changes

Stage specific files, all changes, or the whole repository by providing the path to the repository and the files to stage.

```typescript
// Stage a single file
await sandbox.git.add('workspace/repo', ['file.txt']);

// Stage multiple files
await sandbox.git.add('workspace/repo', [
  'src/main.ts',
  'tests/main.test.ts',
  'README.md',
]);

// Stage whole repository
await sandbox.git.add('workspace/repo', ['.']);
```

## Commit changes

Commit changes by providing the path to the repository, the message, author, and email.

```typescript
// Stage and commit changes
await sandbox.git.add('workspace/repo', ['README.md']);
await sandbox.git.commit(
  'workspace/repo',
  'Update documentation',
  'John Doe',
  'john@example.com',
  true
);
```

## Remote operations

Daytona provides methods to work with remote repositories in Git. You can push and pull changes from remote repositories.

### Push changes

Push changes to a remote repository by providing its path. For named Secrets, run `git push` inside the sandbox after configuring the [HTTPS credential helper](#use-secrets-for-private-github-repositories). The API authentication examples below pass the supplied credential into sandbox Git tooling.

```typescript
// Push using existing authentication; no credentials supplied in this call
await sandbox.git.push('workspace/repo');

// Push to a private repository
await sandbox.git.push(
  'workspace/repo',
  'user',
  'token'
);
```

### Pull changes

Pull changes from a remote repository by providing its path. For named Secrets, run `git pull` inside the sandbox after configuring the [HTTPS credential helper](#use-secrets-for-private-github-repositories). The API authentication examples below pass the supplied credential into sandbox Git tooling.

```typescript
// Pull from a public repository
await sandbox.git.pull('workspace/repo');

// Pull from a private repository
await sandbox.git.pull(
  'workspace/repo',
  'user',
  'token'
);
```

## Advanced operations

Daytona provides additional Git operations to initialize repositories, reset and restore changes, manage remotes, configure Git, and persist credentials. Commit history is available through the [Toolbox API](../api/README.md#daytona-toolbox) only.

### Initialize a repository

Initialize a new Git repository by providing the path to the repository and the name of the first branch. When no initial branch is provided, the Git default applies. Set `bare` to create a repository without a working tree.

```typescript
// Initialize a repository
await sandbox.git.init('workspace/repo');

// Initialize a repository with an initial branch
await sandbox.git.init('workspace/repo', false, 'main');

// Initialize a bare repository
await sandbox.git.init('workspace/repo.git', true);
```

### Reset changes

Reset the current HEAD to the specified state by providing the path to the repository, the mode and the target revision to reset to. Pass `files` to constrain the reset to specific paths.

- **Mode**: **`soft`**, **`mixed`** (default), **`hard`**, **`merge`**, or **`keep`**
- **Target**: any revision; defaults to **`HEAD`**

```typescript
// Unstage all changes (mixed reset to HEAD)
await sandbox.git.reset('workspace/repo');

// Hard reset to the previous commit
await sandbox.git.reset('workspace/repo', 'hard', 'HEAD~1');

// Unstage specific files
await sandbox.git.reset('workspace/repo', undefined, undefined, ['src/main.ts']);
```

### Restore files

Restore working tree files or unstage changes by providing the path to the repository, the files to restore, the source revision, and whether to restore from the staged index or working tree. When neither `staged` nor `worktree` is set, the working tree is restored, which discards local changes to the files.

```typescript
// Discard working tree changes
await sandbox.git.restore('workspace/repo', ['file.txt']);

// Unstage changes
await sandbox.git.restore('workspace/repo', ['file.txt'], true);

// Restore file contents from a previous commit
await sandbox.git.restore('workspace/repo', ['file.txt'], undefined, undefined, 'HEAD~1');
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

```typescript
// Add a remote
await sandbox.git.remoteAdd('workspace/repo', 'origin', 'https://github.com/user/repo.git');

// Add a remote, fetch from it, and replace an existing remote with the same name
await sandbox.git.remoteAdd(
  'workspace/repo',
  'upstream',
  'https://github.com/other/repo.git',
  true,
  true
);

// Get the URL of a remote (undefined when it does not exist)
const url = await sandbox.git.remoteGet('workspace/repo', 'origin');

// List remotes
const response = await sandbox.git.remotes('workspace/repo');
response.remotes.forEach(remote => {
    console.log(`${remote.name}: ${remote.url}`);
});
```

### Configure Git

Read or write Git config values by providing the key and the value. Set **`scope`** to **`local`** together with the repository **`path`** to configure a single repository.

- **Scope**: **`global`** (default), **`local`**, or **`system`**

```typescript
// Set a config value at the global scope
await sandbox.git.setConfig('core.editor', 'vim');

// Set a config value for a single repository
await sandbox.git.setConfig('core.editor', 'vim', 'local', 'workspace/repo');

// Get a config value (undefined when unset)
const editor = await sandbox.git.getConfig('core.editor');
```

### Configure user

Configure the Git user name and email by providing the `name` and `email` values. Set `scope` to `local` together with the repository `path` to configure the user for a single repository.

- **Scope**: **`global`** (default), **`local`**

```typescript
// Configure the global Git user
await sandbox.git.configureUser('John Doe', 'john@example.com');

// Configure the user for a single repository
await sandbox.git.configureUser(
  'John Doe',
  'john@example.com',
  'local',
  'workspace/repo'
);
```

### Authenticate credentials

The `dangerously_authenticate` / `dangerouslyAuthenticate` methods persist the supplied credential globally through Git's credential store. Credentials are written in plaintext on disk. Do not use these methods to store raw third-party tokens in a sandbox or snapshot.

For GitHub, use the [named Secrets workflow](#use-secrets-for-private-github-repositories) instead. Its GitHub CLI credential helper reads the mounted placeholder without storing the real token.

- **Host**: defaults to **`github.com`**
- **Protocol**: defaults to **`https`**

## See Also
- [Python SDK - git-operations](../python-sdk/git-operations.md)
