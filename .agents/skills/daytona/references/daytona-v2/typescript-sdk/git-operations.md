# Git Operations (TypeScript SDK)

Git repository management for agents and programs.

Git operations are the version control actions that an AI agent or a program runs on a Git repository inside a sandbox. They let an agent work on code from a remote repository and share it as a branch for review. Each change is recorded as a commit, so the work of an agent can be reviewed and reverted.

Daytona runs Git operations on repositories in the filesystem of a sandbox, where code in the sandbox sees their changes. Each operation acts on one repository at a path in the sandbox. The repository stays in the sandbox between operations, and commits that are not pushed are deleted with the sandbox.

Use Git operations when an agent works on code from a repository in a sandbox and shares its changes. To run Git commands in a shell instead, use [process execution](./process-execution.md). An operation that reaches a remote runs for at most 31 minutes in the sandbox.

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

- **Coding agents.** An agent clones a repository, changes code, commits, and pushes a branch for review. Every step runs through the API, with no shell commands in the sandbox. In the SDKs, clone, push, and pull accept a timeout for each call, with a default of 30 minutes.

- **Branch checks.** A sandbox checks out a branch and runs its tests in isolation. Each branch gets its own sandbox, so one run does not affect another. A clone can also check out a specific commit, which leaves the repository on a detached HEAD.

- **Private repositories.** A username and a personal access token passed with each clone, push, or pull authenticate against private repositories. The credentials are not written to the repository configuration or the remote URL. Without both a username and a password, Git runs without credentials and does not prompt, so the operation fails.

- **Change inspection.** Status, branches, and commit history are read without a shell, for example to show an agent's changes before a commit. Status reports the current branch, how far it is ahead of and behind its upstream, and the state of each changed file. History lists every commit reachable from the current commit, newest first, with the author and timestamp of each.

- **Rollback of failed attempts.** Reset and restore discard uncommitted changes or unstage files. An agent returns the repository to a known commit and tries again. Restore also accepts a commit, a branch, or a tag as its source.

## Clone repositories

Clone a repository to copy it, with its history, into a directory of a sandbox. A clone is a new local repository that holds the commits and branches of a remote repository and remembers that remote as its source.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();

await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });
```

| **Parameter** | **Description** |
| --- | --- |
| `url` | Sets the repository to clone.<br />**Required**<br />**Format:** a repository URL or a local path |
| `path` | Sets the destination directory in the sandbox.<br />**Required**<br />**Format:** an absolute path, or a path relative to the WORKDIR of the image on Linux (the home directory of root when the image sets none or `/`) or to `/Users/lume` on macOS |
| `branch` | Sets the branch to check out after the clone.<br />**Default:** the default branch of the remote |
| `commitId` | Sets the commit to check out on a detached HEAD after the clone.<br />**Format:** a full commit hash |
| `depth` | Sets the number of commits to fetch for a shallow clone.<br />**Minimum:** `1`<br />**Maximum:** `2147483647` |
| `insecureSkipTls` | Skips TLS certificate verification for this clone.<br />**Default:** `false` |
| `password` | Sets the password or personal access token for the remote. |
| `timeoutSeconds` | Sets how long the SDK waits for the call in seconds.<br />**Default:** `1800`<br />**Value:** `0` for no limit |
| `username` | Sets the username for the remote. |

## Get repository status

Get the status of a repository to see what changed since the last commit. The status of a Git repository compares the working tree and the index with the current commit, and compares the current branch with its upstream branch on a remote.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });

const status = await sandbox.git.status('/home/daytona/workspace/repo');
console.log(`Current branch: ${status.currentBranch}`); // "HEAD" when detached
console.log(`Commits ahead: ${status.ahead}, behind: ${status.behind}`);

// staging and worktree hold the porcelain status codes
// (M, A, D, R, ?, ...) or a space when the file is unchanged there.
status.fileStatus?.forEach(file => {
  console.log(`${file.staging}${file.worktree} ${file.name}`);
});
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |

## Branch operations

Branch operations are the actions that manage the branches of a repository. A branch is a movable pointer to one commit, and it moves forward each time a commit lands on it. Branches keep separate lines of work apart in one repository.

### List branches

List branches to see which lines of work a repository holds. A Git repository holds local branches, which commits land on, and remote-tracking branches, which mirror the branches of a remote.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });

const response = await sandbox.git.listBranches('/home/daytona/workspace/repo');
response.items.forEach(branch => console.log(branch));
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |

### Create branches

Create a branch to start a separate line of work. A new branch points to the same commit as the branch it starts from, and the two move apart as commits land on each.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });

// Create new branch
await sandbox.git.createBranch('/home/daytona/workspace/repo', 'new-feature');
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `name` | Sets the name of the new branch.<br />**Required** |

### Check out branches

Check out a branch to switch the working tree to it. A checkout replaces the files of the working tree with the files of the branch and makes it the current branch, so the next commit lands on it.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });
await sandbox.git.createBranch('/home/daytona/workspace/repo', 'feature-branch');

// Checkout a branch
await sandbox.git.checkoutBranch('/home/daytona/workspace/repo', 'feature-branch');
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `branch` | Sets the branch to check out.<br />**Required** |

### Delete branches

Delete a branch to remove a line of work that is merged or no longer needed. Deleting a branch removes the pointer, not the commits that other branches also hold.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });
await sandbox.git.createBranch('/home/daytona/workspace/repo', 'old-feature');

// Delete a branch
await sandbox.git.deleteBranch('/home/daytona/workspace/repo', 'old-feature');
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `name` | Sets the branch to delete.<br />**Required** |
| `force` | Deletes the branch even when it has unmerged commits.<br />**Default:** `false` |

## Stage changes

Stage changes to choose which of them the next commit records. Git keeps staged changes in the index, an area between the working tree and the commit history.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });
await sandbox.fs.writeText('/home/daytona/workspace/repo/README.md', '# Updated\n');

await sandbox.git.add('/home/daytona/workspace/repo', ['README.md']);
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `files` | Sets the files to stage.<br />**Required**<br />**Format:** paths relative to the repository path |

## Commit changes

Commit changes to record the staged changes as a new commit on the current branch. A commit stores the state of the tracked files and a link to its parent commit.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });
await sandbox.fs.writeText('/home/daytona/workspace/repo/README.md', '# Updated\n');

// Stage and commit changes
await sandbox.git.add('/home/daytona/workspace/repo', ['README.md']);
const commit = await sandbox.git.commit(
  '/home/daytona/workspace/repo',
  'Update documentation',
  { author: 'John Doe', email: 'john@example.com' }
);
console.log(`Commit hash: ${commit.hash}`);
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `message` | Sets the commit message.<br />**Required** |
| `author` | Sets the author name of the commit.<br />**Required** |
| `email` | Sets the author email of the commit.<br />**Required** |
| `allowEmpty` | Allows a commit with nothing staged.<br />**Default:** `false` |

## Remote operations

Remote operations are the actions that exchange commits between a repository and a remote, another copy of the repository that usually lives on a Git host. A push sends commits to the remote, and a pull brings commits from it.

### Push changes

Push changes to send local commits to a remote branch. A push adds the commits to the remote branch and moves that branch forward to the latest of them.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/YOUR_ORG/YOUR_REPO.git', { path: '/home/daytona/workspace/repo' });
await sandbox.fs.writeText('/home/daytona/workspace/repo/README.md', '# Updated\n');
await sandbox.git.add('/home/daytona/workspace/repo', ['README.md']);
await sandbox.git.commit(
  '/home/daytona/workspace/repo',
  'Update documentation',
  { author: 'John Doe', email: 'john@example.com' }
);

await sandbox.git.push('/home/daytona/workspace/repo', {
  username: 'git',
  password: 'YOUR_GITHUB_TOKEN',
});
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `branch` | Sets the local branch to push.<br />**Default:** the current branch |
| `password` | Sets the password or personal access token for the remote. |
| `remote` | Sets the remote to push to.<br />**Default:** `origin`<br />**Format:** the name of a configured remote |
| `setUpstream` | Sets the pushed branch as the upstream of the local branch.<br />**Default:** `false` |
| `timeoutSeconds` | Sets how long the SDK waits for the call in seconds.<br />**Default:** `1800`<br />**Value:** `0` for no limit |
| `username` | Sets the username for the remote. |

### Pull changes

Pull changes to bring the commits of a remote branch into a local branch. A pull fetches the new commits and adds them to the local branch, by moving the branch forward or by merging two diverged lines of work.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });

await sandbox.git.pull('/home/daytona/workspace/repo');
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `branch` | Sets the branch to pull. |
| `password` | Sets the password or personal access token for the remote. |
| `remote` | Sets the remote to pull from.<br />**Default:** the upstream remote of the current branch, or `origin` when branch is set<br />**Format:** the name of a configured remote |
| `timeoutSeconds` | Sets how long the SDK waits for the call in seconds.<br />**Default:** `1800`<br />**Value:** `0` for no limit |
| `username` | Sets the username for the remote. |

## Initialize a repository

Initialize a repository to start an empty one in a directory. A new repository has no commits, and no remote until one is added.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();

await sandbox.git.init('/home/daytona/workspace/repo');
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory of the new repository.<br />**Required** |
| `bare` | Creates a bare repository without a working tree.<br />**Default:** `false` |
| `initialBranch` | Sets the name of the initial branch.<br />**Default:** the init.defaultBranch setting of Git |

## Reset changes

Reset changes to move the current branch to a commit. A reset moves the branch pointer, and depending on its mode it also makes the index and the working tree match that commit.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });

// Reset HEAD and the index to the previous commit, keep the working tree
await sandbox.git.reset('/home/daytona/workspace/repo', { target: 'HEAD~1' });
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `files` | Sets the files to reset.<br />**Format:** paths relative to the repository path |
| `mode` | Sets the reset mode.<br />**Default:** `mixed`<br />**Value:** `mixed`, `soft`, `hard`, `merge`, or `keep` |
| `target` | Sets the commit to reset to.<br />**Default:** `HEAD` |

## Restore files

Restore files to return them to an earlier state. Restoring a file in the working tree replaces its content, and restoring it in the index replaces its staged version.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });
await sandbox.fs.writeText('/home/daytona/workspace/repo/README.md', '# Updated\n');

// Restore a file in the working tree
await sandbox.git.restore('/home/daytona/workspace/repo', ['README.md']);
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `files` | Sets the files to restore.<br />**Required**<br />**Format:** paths relative to the repository path |
| `source` | Sets the commit, branch, or tag to restore from.<br />**Default:** the index for the working tree, and `HEAD` for the index |
| `staged` | Restores the index entry of each file.<br />**Default:** `false` |
| `worktree` | Restores the working tree copy of each file.<br />**Default:** `true`, or `false` when staged is `true` |

## Get commit history

Get commit history to see the commits that led to the current state of a repository. The history of a branch is every commit reachable from its latest commit through parent links.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/octocat/Spoon-Knife.git', { path: '/home/daytona/workspace/repo' });

// Commits are returned newest first
const history = await sandbox.git.history('/home/daytona/workspace/repo');
history.items.forEach(commit => {
  console.log(`${commit.hash}: ${commit.message}`);
  console.log(`  ${commit.author} <${commit.email}> at ${commit.timestamp}`);
});
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |

## Manage remotes

Manage remotes to set where a repository pushes to and pulls from. A remote is a name for the URL of another copy of the repository, and a clone names its source origin.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.init('/home/daytona/workspace/repo');

// Add a remote
await sandbox.git.addRemote('/home/daytona/workspace/repo', 'origin', 'https://github.com/octocat/Spoon-Knife.git');

// List remotes
const remotes = await sandbox.git.listRemotes('/home/daytona/workspace/repo');
remotes.items.forEach(remote => {
  console.log(`${remote.name}: ${remote.url}`);
});
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `name` | Sets the name of the new remote.<br />**Required** |
| `url` | Sets the URL of the new remote.<br />**Required** |

## Configure Git

Configure Git to change how it behaves, such as which editor it opens. Git reads its configuration as keys and values, from a global file for a user and from a local file in each repository.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();

// Set a config value at the global scope
await sandbox.git.setConfig('core.editor', 'vim');

// Get a config value (undefined when unset)
const editor = await sandbox.git.getConfig('core.editor');
```

| **Parameter** | **Description** |
| --- | --- |
| `key` | Sets the configuration key.<br />**Required**<br />**Format:** a section and a name separated by a period |
| `value` | Sets the configuration value.<br />**Required** |
| `path` | Sets the path of the repository for the local scope. |
| `scope` | Sets the configuration scope.<br />**Default:** `global`<br />**Value:** `global` or `local` |

## Configure user

Configure the user to set the name and email that Git records as the author of new commits. Git reads both from its configuration, and every commit carries them.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();

// Configure the global Git user
await sandbox.git.setConfig('user.name', 'John Doe');
await sandbox.git.setConfig('user.email', 'john@example.com');
```

| **Parameter** | **Description** |
| --- | --- |
| `key` | Sets the configuration key.<br />**Required**<br />**Format:** a section and a name separated by a period |
| `value` | Sets the configuration value.<br />**Required** |
| `path` | Sets the path of the repository for the local scope. |
| `scope` | Sets the configuration scope.<br />**Default:** `global`<br />**Value:** `global` or `local` |

## Authenticate credentials

Authenticate credentials to give Git access to private remote repositories. A Git host checks a username and a password or a personal access token before it lets a client read or write one.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.git.clone('https://github.com/YOUR_ORG/YOUR_REPO.git', {
  path: '/home/daytona/workspace/repo',
  username: 'git',
  password: 'YOUR_GITHUB_TOKEN',
});

await sandbox.git.push('/home/daytona/workspace/repo', {
  username: 'git',
  password: 'YOUR_GITHUB_TOKEN'
});
```

| **Parameter** | **Description** |
| --- | --- |
| `url` | Sets the repository to clone.<br />**Required**<br />**Format:** a repository URL or a local path |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `password` | Sets the password or personal access token for the remote. |
| `username` | Sets the username for the remote. |

## Permissions

Git access runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:git operation grants the same access to a single sandbox, without an API key, and setting a Git configuration value also needs the toolbox:exec operation. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                                                          |
| --------------------- | ----------------------------------------------------------------------------------- |
| **`write:sandboxes`** | Clone, initialize, inspect, branch, commit, reset, push, pull, and configure repositories |
