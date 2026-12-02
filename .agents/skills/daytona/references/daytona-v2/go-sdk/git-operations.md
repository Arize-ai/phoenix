# Git Operations (Go SDK)

Interact with Git repositories in your sandboxes.

Git operations are the version control actions that an AI agent or a program runs on a Git repository inside a sandbox. They let an agent work on code from a remote repository and share it as a branch for review. Each change is recorded as a commit, so the work of an agent can be reviewed and reverted.

Daytona runs Git operations on repositories inside a sandbox, without shell commands in the sandbox. Each operation acts on one repository at a path in the sandbox, and the repository stays in the sandbox filesystem between operations. Public and private repositories work the same way, and differ only in the credentials that a call passes.

Use Git operations when an agent works on code from a repository in a sandbox and shares its changes. Run them through the SDKs or the API, or run Git commands in a shell with [process execution](./process-execution.md). An operation that reaches a remote runs for at most 31 minutes in the sandbox.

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

Clone a repository to copy it, with its history, into a directory of a sandbox. A clone is a new local repository that holds the commits and branches of a remote repository and remembers that remote as its source. A shallow clone fetches only the most recent commits.

A clone in a sandbox writes a new repository into a directory of the sandbox filesystem. Git runs inside the sandbox until the clone finishes, whether or not the caller still waits for it.

Clone a repository before any other Git operation on its code, or [initialize a repository](#initialize-a-repository) to start one without a remote. The sandbox stops a clone that runs longer than 31 minutes and removes the partly cloned directory, unless it existed before the call.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `url` | Sets the repository to clone.<br />**Required**<br />**Format:** a repository URL or a local path<br />**Example:** `"https://github.com/octocat/Spoon-Knife.git"` |
| `path` | Sets the destination directory in the sandbox.<br />**Required**<br />**Format:** an absolute path, or a path relative to the WORKDIR of the image on Linux (the home directory of root when the image sets none or `/`) or to `/Users/lume` on macOS<br />**Example:** `"/home/daytona/workspace/repo"` |
| `Branch` | Sets the branch to check out after the clone.<br />**Default:** the default branch of the remote<br />**Rules:** ignored with CommitID<br />**Example:** `"feature-branch"` |
| `CommitID` | Sets the commit to check out on a detached HEAD after the clone.<br />**Format:** a full commit hash<br />**Rules:** overrides Branch<br />**Example:** `"d0dd1f61b33d64e29d8bc1372a94ef6a2fee76a9"` |
| `Depth` | Sets the number of commits to fetch for a shallow clone.<br />**Minimum:** `1`<br />**Maximum:** `2147483647`<br />**Example:** `1` |
| `InsecureSkipTLS` | Skips TLS certificate verification for this clone.<br />**Default:** `false` |
| `Password` | Sets the password or personal access token for the remote.<br />**Rules:** only with Username |
| `Timeout` | Sets how long the SDK waits for the call.<br />**Default:** `30*time.Minute`<br />**Value:** `daytona.NoTimeout` for no limit<br />**Example:** `10*time.Minute` |
| `Username` | Sets the username for the remote.<br />**Rules:** only with Password<br />**Example:** `"git"` |

> **Notes:**
>
> - **Timeouts:** When the call stops waiting, the clone keeps running in the sandbox, so another clone into the same destination fails because the directory is not empty.

## Get repository status

Get the status of a repository to see what changed since the last commit. The status of a Git repository compares the working tree and the index with the current commit, and compares the current branch with its upstream branch on a remote.

The status of a repository in a sandbox is a snapshot taken at the moment of the call. It names the current branch and every file that is changed or untracked since the last commit.

Use the status to check an agent's changes before a [commit](#commit-changes), or to see whether a branch needs a push. Each changed file carries its state in the index and in the working tree. The commit counts against the upstream are zero when the current branch has no upstream.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}

	status, err := sandbox.Git().Status(ctx, "/home/daytona/workspace/repo")
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Current branch: %s\n", status.CurrentBranch) // "HEAD" when detached
	fmt.Printf("Commits ahead: %d, behind: %d\n", status.Ahead, status.Behind)

	// Staging and Worktree hold the porcelain status codes
	// (M, A, D, R, ?, ...) or a space when the file is unchanged there.
	for _, file := range status.FileStatus {
		fmt.Printf("%s%s %s\n", file.Staging, file.Worktree, file.Name)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |

> **Notes:**
>
> - **Results:** The Extra field of a renamed file holds its original path, and it is empty for every other file.

## Branch operations

Branch operations are the actions that manage the branches of a repository. A branch is a movable pointer to one commit, and it moves forward each time a commit lands on it. Branches keep separate lines of work apart in one repository.

A branch of a repository in a sandbox is a local branch of that repository. One branch is checked out at a time, and the working tree holds the files of that branch.

Use branches to keep work apart from the main line. [List branches](#list-branches) to see which exist, [create a branch](#create-branches), [check it out](#check-out-branches) to switch to it, and [delete it](#delete-branches) when the work is merged or no longer needed.

### List branches

List branches to see which lines of work a repository holds. A Git repository holds local branches, which commits land on, and remote-tracking branches, which mirror the branches of a remote.

The branch list of a repository in a sandbox holds the names of its local branches and nothing else. Remote-tracking branches are not part of it.

List branches before you [create](#create-branches) or [check out](#check-out-branches) a branch, to check whether it exists. To see which branch is checked out, [get the repository status](#get-repository-status) instead.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}

	response, err := sandbox.Git().ListBranches(ctx, "/home/daytona/workspace/repo")
	if err != nil {
		log.Fatal(err)
	}
	for _, branch := range response.Items {
		fmt.Println(branch)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |

### Create branches

Create a branch to start a separate line of work. A new branch points to the same commit as the branch it starts from, and the two move apart as commits land on each.

A new branch in a sandbox repository starts at the current commit. A create does not switch the repository, which stays on the branch that it was on.

Create a branch for each separate piece of work, such as one task of an agent, then [check it out](#check-out-branches) to switch to it. A create fails when a local branch with the same name already exists.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Create a new branch
	err = sandbox.Git().CreateBranch(ctx, "/home/daytona/workspace/repo", "new-feature")
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `name` | Sets the name of the new branch.<br />**Required**<br />**Example:** `"new-feature"` |

### Check out branches

Check out a branch to switch the working tree to it. A checkout replaces the files of the working tree with the files of the branch and makes it the current branch, so the next commit lands on it.

A checkout in a sandbox repository switches the working tree to a local branch. When no local branch has the name but exactly one remote has a branch with that name, the checkout creates a local branch that tracks the branch of that remote.

Check out a branch before you commit to it or pull into it. A checkout of any other missing branch fails. To start a new branch, [create it](#create-branches) first, then check it out.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}
	err = sandbox.Git().CreateBranch(ctx, "/home/daytona/workspace/repo", "feature-branch")
	if err != nil {
		log.Fatal(err)
	}

	// Checkout a branch
	err = sandbox.Git().CheckoutBranch(ctx, "/home/daytona/workspace/repo", "feature-branch")
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `branch` | Sets the branch to check out.<br />**Required**<br />**Example:** `"feature-branch"` |

### Delete branches

Delete a branch to remove a line of work that is merged or no longer needed. Deleting a branch removes the pointer, not the commits that other branches also hold.

A deletion in a sandbox repository is safe by default, so a branch with commits that are not merged is kept. The branch that is checked out cannot be deleted, forced or not.

Delete a branch after its work is merged. A safe deletion of a branch with unmerged commits fails with a conflict. Force the deletion to remove the branch together with its unmerged commits.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}
	err = sandbox.Git().CreateBranch(ctx, "/home/daytona/workspace/repo", "old-feature")
	if err != nil {
		log.Fatal(err)
	}

	// Delete a branch
	err = sandbox.Git().DeleteBranch(ctx, "/home/daytona/workspace/repo", "old-feature", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `name` | Sets the branch to delete.<br />**Required**<br />**Example:** `"old-feature"` |
| `Force` | Deletes the branch even when it has unmerged commits.<br />**Default:** `false` |

## Stage changes

Stage changes to choose which of them the next commit records. Git keeps staged changes in the index, an area between the working tree and the commit history.

The index of a repository in a sandbox is part of the repository, stored with it in the sandbox filesystem. It holds the staged changes until a commit records them, or until a reset or a restore unstages them.

Stage the files that the next commit must record, then [commit the changes](#commit-changes) to record them on the current branch. To unstage a file again, [restore it](#restore-files) in the index.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/repo/README.md", "# Updated\n", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Add(ctx, "/home/daytona/workspace/repo", []string{"README.md"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `files` | Sets the files to stage.<br />**Required**<br />**Format:** paths relative to the repository path<br />**Example:** `[]string{"README.md"}` |

## Commit changes

Commit changes to record the staged changes as a new commit on the current branch. A commit stores the state of the tracked files, its author, a message, and a link to its parent.

A commit in a sandbox repository records the staged changes under the author that the commit itself names. Repository hooks do not run for it, or for any other Git operation on this page.

Commit after you [stage changes](#stage-changes). Every commit requires its own author name and email. They apply to that commit only and are not written to the repository configuration, so the author identity set with [configure user](#configure-user) does not replace them.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/repo/README.md", "# Updated\n", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Stage and commit changes
	err = sandbox.Git().Add(ctx, "/home/daytona/workspace/repo", []string{"README.md"})
	if err != nil {
		log.Fatal(err)
	}
	commit, err := sandbox.Git().Commit(ctx, "/home/daytona/workspace/repo", "Update documentation", &daytona.GitCommitOptions{
		Author: "John Doe",
		Email:  "john@example.com",
	})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Commit hash: %s\n", commit.Hash)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `message` | Sets the commit message.<br />**Required**<br />**Example:** `"Update documentation"` |
| `Author` | Sets the author name of the commit.<br />**Required**<br />**Example:** `"John Doe"` |
| `Email` | Sets the author email of the commit.<br />**Required**<br />**Example:** `"john@example.com"` |
| `AllowEmpty` | Allows a commit with nothing staged.<br />**Default:** `false` |

## Remote operations

Remote operations are the actions that exchange commits between a repository and a remote, another copy of the repository that usually lives on a Git host. A push sends commits to the remote, and a pull brings commits from it.

A remote operation on a sandbox repository runs Git inside the sandbox, so the sandbox connects to the remote. Credentials that a call passes apply to that call only.

Use remote operations to share the commits of a sandbox for review and to bring in other commits. [Push changes](#push-changes) after a commit, and [pull changes](#pull-changes) to update the current branch. For private repositories, [authenticate credentials](#authenticate-credentials).

### Push changes

Push changes to send local commits to a remote branch. A push adds the commits to the remote branch and moves that branch forward to the latest of them.

A push from a sandbox repository sends a local branch to the same-named branch on the remote. A new local branch does not need an upstream configured first.

Push after a [commit](#commit-changes) to share the work, for example as a branch for review. A push fails when the remote branch has commits that the local branch lacks, so [pull changes](#pull-changes) first.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/YOUR_ORG/YOUR_REPO.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/repo/README.md", "# Updated\n", nil)
	if err != nil {
		log.Fatal(err)
	}
	err = sandbox.Git().Add(ctx, "/home/daytona/workspace/repo", []string{"README.md"})
	if err != nil {
		log.Fatal(err)
	}
	_, err = sandbox.Git().Commit(ctx, "/home/daytona/workspace/repo", "Update documentation", &daytona.GitCommitOptions{
		Author: "John Doe",
		Email:  "john@example.com",
	})
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Push(ctx, "/home/daytona/workspace/repo", &daytona.GitPushOptions{
		GitCredentialOptions: daytona.GitCredentialOptions{
			Username: "git",
			Password: "YOUR_GITHUB_TOKEN",
		},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `Branch` | Sets the local branch to push.<br />**Default:** the current branch<br />**Rules:** required on a detached HEAD<br />**Example:** `"new-feature"` |
| `Password` | Sets the password or personal access token for the remote.<br />**Rules:** only with Username |
| `Remote` | Sets the remote to push to.<br />**Default:** `origin`<br />**Format:** the name of a configured remote<br />**Example:** `"upstream"` |
| `SetUpstream` | Sets the pushed branch as the upstream of the local branch.<br />**Default:** `false` |
| `Timeout` | Sets how long the SDK waits for the call.<br />**Default:** `30*time.Minute`<br />**Value:** `daytona.NoTimeout` for no limit<br />**Example:** `10*time.Minute` |
| `Username` | Sets the username for the remote.<br />**Rules:** only with Password<br />**Example:** `"git"` |

> **Notes:**
>
> - **Placeholders:** YOUR_ORG/YOUR_REPO is a GitHub repository that you can push to. YOUR_GITHUB_TOKEN is a GitHub personal access token with write access to the repository.
> - **Limits:** The sandbox stops a push that runs longer than 31 minutes.

### Pull changes

Pull changes to bring the commits of a remote branch into a local branch. A pull fetches the new commits and adds them to the local branch, by moving the branch forward or by merging two diverged lines of work.

A pull into a sandbox repository updates the current branch and only fast-forwards it. It never creates a merge commit, so the branch keeps a straight line of commits.

Pull before you push when the remote branch has commits that the local branch lacks. When the local and remote branches have diverged, pull fails with a conflict instead of a merge commit. For private repositories, see [authenticate credentials](#authenticate-credentials).

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Pull(ctx, "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `Branch` | Sets the branch to pull.<br />**Rules:** the checked-out branch only<br />**Example:** `"main"` |
| `Password` | Sets the password or personal access token for the remote.<br />**Rules:** only with Username |
| `Remote` | Sets the remote to pull from.<br />**Default:** the upstream remote of the current branch, or `origin` when Branch is set<br />**Format:** the name of a configured remote<br />**Example:** `"upstream"` |
| `Timeout` | Sets how long the SDK waits for the call.<br />**Default:** `30*time.Minute`<br />**Value:** `daytona.NoTimeout` for no limit<br />**Example:** `10*time.Minute` |
| `Username` | Sets the username for the remote.<br />**Rules:** only with Password<br />**Example:** `"git"` |

> **Notes:**
>
> - **Prerequisites:** The current branch must have an upstream branch, unless the call sets a remote or a branch.
> - **Limits:** The sandbox stops a pull that runs longer than 31 minutes.

## Initialize a repository

Initialize a repository to start an empty one in a directory. A new repository has no commits, and no remote until one is added. A bare repository has no working tree and holds only the history.

A new repository in a sandbox lives in a directory of the sandbox filesystem. It starts on its initial branch, which has no commits until the first commit lands on it.

Initialize a repository when the code does not come from a remote, then [add a remote](#manage-remotes) to push it. [Commit](#commit-changes) at least once before the first push, because a branch without commits has nothing to push.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Init(ctx, "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory of the new repository.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `Bare` | Creates a bare repository without a working tree.<br />**Default:** `false` |
| `InitialBranch` | Sets the name of the initial branch.<br />**Default:** the init.defaultBranch setting of Git<br />**Example:** `"main"` |

## Reset changes

Reset changes to move the current branch to a commit. A reset moves the branch pointer, and depending on its mode it also makes the index and the working tree match that commit.

A reset in a sandbox repository acts on the current branch. Its mode decides whether the index and the working tree follow the branch to the target commit.

Reset to a known commit to discard a failed attempt, or reset files to unstage them. To discard changes in single files without moving the branch, [restore files](#restore-files).

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Reset HEAD and the index to the previous commit, keep the working tree
	err = sandbox.Git().Reset(ctx, "/home/daytona/workspace/repo", &daytona.GitResetOptions{Target: "HEAD~1"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `Files` | Sets the files to reset.<br />**Format:** paths relative to the repository path<br />**Rules:** only with Mode `daytona.GitResetModeMixed`<br />**Example:** `[]string{"README.md"}` |
| `Mode` | Sets the reset mode.<br />**Default:** `daytona.GitResetModeMixed`<br />**Value:** `daytona.GitResetModeMixed`, `daytona.GitResetModeSoft`, `daytona.GitResetModeHard`, `daytona.GitResetModeMerge`, or `daytona.GitResetModeKeep`<br />**Example:** `daytona.GitResetModeHard` |
| `Target` | Sets the commit to reset to.<br />**Default:** `HEAD`<br />**Example:** `"HEAD~1"` |

## Restore files

Restore files to return them to an earlier state. Restoring a file in the working tree replaces its content, and restoring it in the index replaces its staged version.

A restore in a sandbox repository changes only the named files, and the branch stays where it is. Changes that a restore discards from the working tree are not kept anywhere.

Restore files to discard their uncommitted changes in the working tree, or to unstage them in the index. To move the branch instead, [reset changes](#reset-changes).

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/repo/README.md", "# Updated\n", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Restore a file in the working tree
	err = sandbox.Git().Restore(ctx, "/home/daytona/workspace/repo", []string{"README.md"}, nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `files` | Sets the files to restore.<br />**Required**<br />**Format:** paths relative to the repository path<br />**Example:** `[]string{"README.md"}` |
| `Source` | Sets the commit, branch, or tag to restore from.<br />**Default:** the index for the working tree, and `HEAD` for the index<br />**Example:** `"HEAD~1"` |
| `Staged` | Restores the index entry of each file.<br />**Default:** `false`<br />**Rules:** at least one of Staged or Worktree |
| `Worktree` | Restores the working tree copy of each file.<br />**Default:** `true`, or `false` when Staged is `true`<br />**Rules:** at least one of Staged or Worktree |

> **Notes:**
>
> - **Clients:** In Go, Staged and Worktree are pointers, so set them to the address of a bool variable.

## Get commit history

Get commit history to see the commits that led to the current state of a repository. The history of a branch is every commit reachable from its latest commit through parent links.

The commit history of a sandbox repository covers the current branch. It holds every commit reachable from the current commit, ordered from the newest to the oldest.

Get the history to show what an agent committed, or to find a commit to [reset](#reset-changes) to. The whole history comes in one response, without paging.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Commits are returned newest first
	history, err := sandbox.Git().History(ctx, "/home/daytona/workspace/repo")
	if err != nil {
		log.Fatal(err)
	}
	for _, commit := range history.Items {
		fmt.Printf("%s: %s\n", commit.Hash, commit.Message)
		fmt.Printf("  %s <%s> at %s\n", commit.Author, commit.Email, commit.Timestamp)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |

> **Notes:**
>
> - **Results:** Each entry holds the full hash, the subject of the message, the author name and email, and the author timestamp. The subject is the first paragraph of the message, with its lines joined by spaces. The timestamp is a time.Time value that keeps the UTC offset that the commit records.

## Manage remotes

Manage remotes to set where a repository pushes to and pulls from. A remote is a name for the URL of another copy of the repository, and a clone names its source origin.

The remotes of a sandbox repository are stored in its configuration, each as a name and a URL. Git commands that run in the sandbox see the same remotes.

Add a remote after you [initialize a repository](#initialize-a-repository), or to [push](#push-changes) to another copy of the repository. List the remotes to check where a repository pushes to. A listed URL masks any credentials embedded in it.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Init(ctx, "/home/daytona/workspace/repo", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Add a remote
	err = sandbox.Git().AddRemote(ctx, "/home/daytona/workspace/repo", "origin", "https://github.com/octocat/Spoon-Knife.git")
	if err != nil {
		log.Fatal(err)
	}

	// List remotes
	remotes, err := sandbox.Git().ListRemotes(ctx, "/home/daytona/workspace/repo")
	if err != nil {
		log.Fatal(err)
	}
	for _, remote := range remotes.Items {
		fmt.Printf("%s: %s\n", remote.Name, remote.URL)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `name` | Sets the name of the new remote.<br />**Required**<br />**Example:** `"origin"` |
| `url` | Sets the URL of the new remote.<br />**Required**<br />**Example:** `"https://github.com/octocat/Spoon-Knife.git"` |

## Configure Git

Configure Git to change how it behaves, such as which editor it opens. Git reads its configuration as keys and values, from a global file for a user and from a local file in each repository.

The Git configuration of a sandbox is stored in files of the sandbox filesystem. Global configuration applies to every repository of the user that Git runs as: the sandbox default user, or root when no default user is set. Local configuration applies to one repository.

Set configuration values to change how Git behaves in the sandbox, and get them to check the current value. Getting a key that is not set returns no value instead of an error.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Set a config value at the global scope
	err = sandbox.Git().SetConfig(ctx, "core.editor", "vim", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Get a config value (nil when unset)
	editor, err := sandbox.Git().GetConfig(ctx, "core.editor", nil)
	if err != nil {
		log.Fatal(err)
	}
	if editor != nil {
		fmt.Println(*editor)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `key` | Sets the configuration key.<br />**Required**<br />**Format:** a section and a name separated by a period<br />**Example:** `"core.editor"` |
| `value` | Sets the configuration value.<br />**Required**<br />**Example:** `"vim"` |
| `Path` | Sets the path of the repository for the local scope.<br />**Rules:** required when Scope is `daytona.GitConfigScopeLocal`<br />**Example:** `"/home/daytona/workspace/repo"` |
| `Scope` | Sets the configuration scope.<br />**Default:** `daytona.GitConfigScopeGlobal`<br />**Value:** `daytona.GitConfigScopeGlobal` or `daytona.GitConfigScopeLocal`<br />**Example:** `daytona.GitConfigScopeLocal` |

> **Notes:**
>
> - **Prerequisites:** Setting a value with a [sandbox access token](./sandboxes.md#create-an-access-token) also requires the `toolbox:exec` operation.

## Configure user

Configure the user to set the name and email that Git records as the author of new commits. Git reads both from its configuration, and every commit carries them.

The Git user of a sandbox applies to commits made with Git commands inside the sandbox, such as commits from processes that run there. Commits made through the Git operations on this page carry the author name and email of each call instead.

Configure the user before processes in the sandbox run Git commands that commit. The name and the email are configuration values, set globally or per repository, as [configure Git](#configure-git) describes.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Configure the global Git user
	err = sandbox.Git().SetConfig(ctx, "user.name", "John Doe", nil)
	if err != nil {
		log.Fatal(err)
	}
	err = sandbox.Git().SetConfig(ctx, "user.email", "john@example.com", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `key` | Sets the configuration key.<br />**Required**<br />**Format:** a section and a name separated by a period<br />**Example:** `"user.name"` |
| `value` | Sets the configuration value.<br />**Required**<br />**Example:** `"John Doe"` |
| `Path` | Sets the path of the repository for the local scope.<br />**Rules:** required when Scope is `daytona.GitConfigScopeLocal`<br />**Example:** `"/home/daytona/workspace/repo"` |
| `Scope` | Sets the configuration scope.<br />**Default:** `daytona.GitConfigScopeGlobal`<br />**Value:** `daytona.GitConfigScopeGlobal` or `daytona.GitConfigScopeLocal`<br />**Example:** `daytona.GitConfigScopeLocal` |

> **Notes:**
>
> - **Prerequisites:** Setting a value with a [sandbox access token](./sandboxes.md#create-an-access-token) also requires the `toolbox:exec` operation.

## Authenticate credentials

Authenticate credentials to give Git access to private remote repositories. A Git host checks a username and a password or a personal access token before it lets a client read or write one.

Credentials in a sandbox apply only to the call that passes them. They are not written to the repository configuration or the remote URL, and they do not appear on the Git command line.

Authenticate each operation that reaches a private repository with a username and a personal access token. Git hosts such as GitHub also require credentials for every push to a public repository. Without both values, Git does not prompt for them, so the operation fails.

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	sandbox, err := client.Create(ctx, "", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Clone(ctx, "https://github.com/YOUR_ORG/YOUR_REPO.git", "/home/daytona/workspace/repo", &daytona.GitCloneOptions{
		Username: "git",
		Password: "YOUR_GITHUB_TOKEN",
	})
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Push(ctx, "/home/daytona/workspace/repo", &daytona.GitPushOptions{
		GitCredentialOptions: daytona.GitCredentialOptions{
			Username: "git",
			Password: "YOUR_GITHUB_TOKEN",
		},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `url` | Sets the repository to clone.<br />**Required**<br />**Format:** a repository URL or a local path<br />**Example:** `"https://github.com/YOUR_ORG/YOUR_REPO.git"` |
| `path` | Sets the path of the repository in the sandbox.<br />**Required**<br />**Example:** `"/home/daytona/workspace/repo"` |
| `Password` | Sets the password or personal access token for the remote.<br />**Rules:** only with Username |
| `Username` | Sets the username for the remote.<br />**Rules:** only with Password<br />**Example:** `"git"` |

> **Notes:**
>
> - **Placeholders:** YOUR_ORG/YOUR_REPO is a GitHub repository that you can push to. YOUR_GITHUB_TOKEN is a GitHub personal access token with write access to the repository.

## Permissions

Git access runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./sandboxes.md#create-an-access-token) with the toolbox:git operation grants the same access to a single sandbox, without an API key, and setting a Git configuration value also needs the toolbox:exec operation. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                                                          |
| --------------------- | ----------------------------------------------------------------------------------- |
| **`write:sandboxes`** | Clone, initialize, inspect, branch, commit, reset, push, pull, and configure repositories |
