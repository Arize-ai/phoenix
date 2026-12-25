# Git Operations (Go SDK)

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

	err = sandbox.Git().Clone(ctx, "https://github.com/octocat/Spoon-Knife.git", "/home/daytona/workspace/repo", nil) // [!code highlight] [!code word:Git().Clone:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `url` | Sets the repository to clone.<br />**Required**<br />**Format:** a repository URL or a local path |
| `path` | Sets the destination directory in the sandbox.<br />**Required**<br />**Format:** an absolute path, or a path relative to the WORKDIR of the image (the home directory of root when the image sets none or `/`) |
| `Branch` | Sets the branch to check out after the clone.<br />**Default:** the default branch of the remote<br />**Only with:** no CommitID |
| `CommitID` | Sets the commit to check out on a detached HEAD after the clone.<br />**Format:** a full commit hash |
| `Depth` | Sets the number of commits to fetch for a shallow clone.<br />**Minimum:** `1`<br />**Maximum:** `2147483647` |
| `InsecureSkipTLS` | Skips TLS certificate verification for this clone.<br />**Default:** `false` |
| `Password` | Sets the password or personal access token for the remote.<br />**Only with:** Username |
| `Timeout` | Sets how long the SDK waits for the call.<br />**Default:** `30*time.Minute`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |
| `Username` | Sets the username for the remote.<br />**Only with:** Password |

> **Notes:**
>
> - **Prerequisites:** The destination directory must be empty or not exist.
> - **Effects:** The request does not write the credentials to the repository configuration or the remote URL.

## Get repository status

Get the status of a repository to see what changed since the last commit. The status of a Git repository compares the working tree and the index with the current commit, and compares the current branch with its upstream branch on a remote.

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

	status, err := sandbox.Git().Status(ctx, "/home/daytona/workspace/repo") // [!code highlight] [!code word:Git().Status:1]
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
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |

> **Notes:**
>
> - **Compatibility:** The request cannot read a bare repository.

## Branch operations

Branch operations are the actions that manage the branches of a repository. A branch is a movable pointer to one commit, and it moves forward each time a commit lands on it. Branches keep separate lines of work apart in one repository.

### List branches

List branches to see which lines of work a repository holds. A Git repository holds local branches, which commits land on, and remote-tracking branches, which mirror the branches of a remote.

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

	response, err := sandbox.Git().ListBranches(ctx, "/home/daytona/workspace/repo") // [!code highlight] [!code word:Git().ListBranches:1]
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
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |

### Create branches

Create a branch to start a separate line of work. A new branch points to the same commit as the branch it starts from, and the two move apart as commits land on each.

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
	err = sandbox.Git().CreateBranch(ctx, "/home/daytona/workspace/repo", "new-feature") // [!code highlight] [!code word:Git().CreateBranch:1]
	if err != nil {
		log.Fatal(err)
	}
}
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
	err = sandbox.Git().CheckoutBranch(ctx, "/home/daytona/workspace/repo", "feature-branch") // [!code highlight] [!code word:Git().CheckoutBranch:1]
	if err != nil {
		log.Fatal(err)
	}
}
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
	err = sandbox.Git().DeleteBranch(ctx, "/home/daytona/workspace/repo", "old-feature", nil) // [!code highlight] [!code word:Git().DeleteBranch:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `name` | Sets the branch to delete.<br />**Required**<br />**Format:** a branch name other than the checked-out branch |
| `Force` | Deletes the branch even when it has unmerged commits.<br />**Default:** `false` |

## Stage changes

Stage changes to choose which of them the next commit records. Git keeps staged changes in the index, an area between the working tree and the commit history.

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

	err = sandbox.Git().Add(ctx, "/home/daytona/workspace/repo", []string{"README.md"}) // [!code highlight] [!code word:Git().Add:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `files` | Sets the files to stage.<br />**Required**<br />**Format:** paths relative to the repository path |

## Commit changes

Commit changes to record the staged changes as a new commit on the current branch. A commit stores the state of the tracked files and a link to its parent commit.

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
	commit, err := sandbox.Git().Commit(ctx, "/home/daytona/workspace/repo", "Update documentation", &daytona.GitCommitOptions{ // [!code highlight] [!code word:Git().Commit:1]
		Author: "John Doe", // [!code highlight]
		Email:  "john@example.com", // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Commit hash: %s\n", commit.Hash)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `message` | Sets the commit message.<br />**Required** |
| `Author` | Sets the author name of the commit.<br />**Required** |
| `Email` | Sets the author email of the commit.<br />**Required** |
| `AllowEmpty` | Allows a commit with nothing staged.<br />**Default:** `false` |

> **Notes:**
>
> - **Effects:** The request records the author and email as both the author and the committer of this commit, and does not write them to the Git configuration.

## Remote operations

Remote operations are the actions that exchange commits between a repository and a remote, another copy of the repository that usually lives on a Git host. A push sends commits to the remote, and a pull brings commits from it.

### Push changes

Push changes to send local commits to a remote branch. A push adds the commits to the remote branch and moves that branch forward to the latest of them.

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

	err = sandbox.Git().Push(ctx, "/home/daytona/workspace/repo", &daytona.GitPushOptions{ // [!code highlight] [!code word:Git().Push:1]
		GitCredentialOptions: daytona.GitCredentialOptions{ // [!code highlight]
			Username: "git", // [!code highlight]
			Password: "YOUR_GITHUB_TOKEN", // [!code highlight]
		}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `Branch` | Sets the local branch to push.<br />**Default:** the current branch |
| `Password` | Sets the password or personal access token for the remote.<br />**Only with:** Username |
| `Remote` | Sets the remote to push to.<br />**Default:** `"origin"`<br />**Format:** the name of a configured remote |
| `SetUpstream` | Sets the pushed branch as the upstream of the local branch.<br />**Default:** `false` |
| `Timeout` | Sets how long the SDK waits for the call.<br />**Default:** `30*time.Minute`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |
| `Username` | Sets the username for the remote.<br />**Only with:** Password |

> **Notes:**
>
> - **Compatibility:** On a detached HEAD, Branch is required.
> - **Effects:** The request does not run the Git hooks of the repository.
> - **Recovery:** If the remote branch has commits that the local branch lacks, pull them, then push again. The [pull](#pull-changes) works only when the local branch has no commits that the remote branch lacks.

### Pull changes

Pull changes to bring the commits of a remote branch into a local branch. A pull fetches the new commits and moves the local branch forward to the latest of them.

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

	err = sandbox.Git().Pull(ctx, "/home/daytona/workspace/repo", nil) // [!code highlight] [!code word:Git().Pull:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `Branch` | Sets the branch to pull.<br />**Format:** the name of the checked-out branch |
| `Password` | Sets the password or personal access token for the remote.<br />**Only with:** Username |
| `Remote` | Sets the remote to pull from.<br />**Default:** the upstream remote of the current branch, or `"origin"` when Branch is set<br />**Format:** the name of a configured remote |
| `Timeout` | Sets how long the SDK waits for the call.<br />**Default:** `30*time.Minute`<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |
| `Username` | Sets the username for the remote.<br />**Only with:** Password |

> **Notes:**
>
> - **Limits:** The sandbox ends a pull that runs for more than 31 minutes.
> - **Effects:** The request only moves the current branch forward and never creates a merge commit, so a pull of diverged branches fails.

## Initialize a repository

Initialize a repository to start an empty one in a directory. A new repository has no commits, and no remote until one is added.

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

	err = sandbox.Git().Init(ctx, "/home/daytona/workspace/repo", nil) // [!code highlight] [!code word:Git().Init:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory of the new repository.<br />**Required** |
| `Bare` | Creates a bare repository without a working tree.<br />**Default:** `false` |
| `InitialBranch` | Sets the name of the initial branch.<br />**Default:** the init.defaultBranch setting of Git |

> **Notes:**
>
> - **Effects:** The request creates the directory and any missing parent directories.

## Reset changes

Reset changes to move the current branch to a commit. A reset moves the branch pointer, and depending on its mode it also makes the index and the working tree match that commit.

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
	err = sandbox.Git().Reset(ctx, "/home/daytona/workspace/repo", &daytona.GitResetOptions{Target: "HEAD~1"}) // [!code highlight] [!code word:Git().Reset:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `Files` | Sets the files to reset.<br />**Format:** paths relative to the repository path<br />**Only with:** Mode `daytona.GitResetModeMixed` |
| `Mode` | Sets the reset mode.<br />**Default:** `daytona.GitResetModeMixed`<br />**Value:** `daytona.GitResetModeMixed`, `daytona.GitResetModeSoft`, `daytona.GitResetModeHard`, `daytona.GitResetModeMerge`, or `daytona.GitResetModeKeep` |
| `Target` | Sets the commit to reset to.<br />**Default:** `"HEAD"` |

## Restore files

Restore files to return them to an earlier state. Restoring a file in the working tree replaces its content, and restoring it in the index replaces its staged version.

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
	err = sandbox.Git().Restore(ctx, "/home/daytona/workspace/repo", []string{"README.md"}, nil) // [!code highlight] [!code word:Git().Restore:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `files` | Sets the files to restore.<br />**Required**<br />**Format:** paths relative to the repository path |
| `Source` | Sets the commit, branch, or tag to restore from.<br />**Default:** the index for the working tree, and `"HEAD"` for the index |
| `Staged` | Restores the index entry of each file.<br />**Default:** `false` |
| `Worktree` | Restores the working tree copy of each file.<br />**Default:** `true`, or `false` when Staged is `true` |

> **Notes:**
>
> - **Compatibility:** Set at least one of Staged or Worktree to `true`.

## Get commit history

Get commit history to see the commits that led to the current state of a repository. The history of a branch is every commit reachable from its latest commit through parent links.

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
	history, err := sandbox.Git().History(ctx, "/home/daytona/workspace/repo") // [!code highlight] [!code word:Git().History:1]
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
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |

> **Notes:**
>
> - **Prerequisites:** The repository must have at least one commit.
> - **Effects:** The response holds every commit in one list, with no paging, and only the first line of each commit message.

## Manage remotes

Manage remotes to set where a repository pushes to and pulls from. A remote is a name for the URL of another copy of the repository, and a clone names its source origin.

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
	err = sandbox.Git().AddRemote(ctx, "/home/daytona/workspace/repo", "origin", "https://github.com/octocat/Spoon-Knife.git") // [!code highlight] [!code word:Git().AddRemote:1]
	if err != nil {
		log.Fatal(err)
	}

	// List remotes
	remotes, err := sandbox.Git().ListRemotes(ctx, "/home/daytona/workspace/repo") // [!code highlight] [!code word:Git().ListRemotes:1]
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
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `name` | Sets the name of the new remote.<br />**Required** |
| `url` | Sets the URL of the new remote.<br />**Required** |

> **Notes:**
>
> - **Effects:** The list replaces any username and password in a remote URL with `***`.

## Configure Git

Configure Git to change how it behaves, such as which editor it opens. Git reads its configuration as keys and values, from a global file for a user and from a local file in each repository.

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
	err = sandbox.Git().SetConfig(ctx, "core.editor", "vim", nil) // [!code highlight] [!code word:Git().SetConfig:1]
	if err != nil {
		log.Fatal(err)
	}

	// Get a config value (nil when unset)
	editor, err := sandbox.Git().GetConfig(ctx, "core.editor", nil) // [!code highlight] [!code word:Git().GetConfig:1]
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
| `key` | Sets the configuration key.<br />**Required**<br />**Format:** a section and a name separated by a period |
| `value` | Sets the configuration value.<br />**Required** |
| `Path` | Sets the path of the repository for the local scope.<br />**Required** with Scope `daytona.GitConfigScopeLocal` |
| `Scope` | Sets the configuration scope.<br />**Default:** `daytona.GitConfigScopeGlobal`<br />**Value:** `daytona.GitConfigScopeGlobal` or `daytona.GitConfigScopeLocal` |

## Configure user

Configure the user to set the name and email that Git records as the author of new commits. Git reads both from its configuration, and every commit carries them.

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
	err = sandbox.Git().SetConfig(ctx, "user.name", "John Doe", nil) // [!code highlight] [!code word:Git().SetConfig:1]
	if err != nil {
		log.Fatal(err)
	}
	err = sandbox.Git().SetConfig(ctx, "user.email", "john@example.com", nil) // [!code highlight] [!code word:Git().SetConfig:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `key` | Sets the configuration key.<br />**Required**<br />**Format:** a section and a name separated by a period |
| `value` | Sets the configuration value.<br />**Required** |
| `Path` | Sets the path of the repository for the local scope.<br />**Required** with Scope `daytona.GitConfigScopeLocal` |
| `Scope` | Sets the configuration scope.<br />**Default:** `daytona.GitConfigScopeGlobal`<br />**Value:** `daytona.GitConfigScopeGlobal` or `daytona.GitConfigScopeLocal` |

> **Notes:**
>
> - **Effects:** Commits through the API take their author from the commit request, so the configured user applies to commits made with Git in a shell.

## Authenticate credentials

Authenticate credentials to give Git access to private remote repositories. For HTTPS, prefer an attached [project secret](./secrets.md#http-basic-auth) restricted to the Git host. The username and password arguments below pass a raw credential into the sandbox. Secrets do not replace SSH private keys or local commit-signing keys.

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

	err = sandbox.Git().Clone(ctx, "https://github.com/YOUR_ORG/YOUR_REPO.git", "/home/daytona/workspace/repo", &daytona.GitCloneOptions{ // [!code highlight]
		Username: "git", // [!code highlight] [!code word:Username:1]
		Password: "YOUR_GITHUB_TOKEN", // [!code highlight] [!code word:Password:1]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.Git().Push(ctx, "/home/daytona/workspace/repo", &daytona.GitPushOptions{ // [!code highlight]
		GitCredentialOptions: daytona.GitCredentialOptions{ // [!code highlight]
			Username: "git", // [!code highlight] [!code word:Username:1]
			Password: "YOUR_GITHUB_TOKEN", // [!code highlight] [!code word:Password:1]
		}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `url` | Sets the repository to clone.<br />**Required**<br />**Format:** a repository URL or a local path |
| `path` | Sets the path of the repository in the sandbox.<br />**Required** |
| `Password` | Sets the password or personal access token for the remote.<br />**Only with:** Username |
| `Username` | Sets the username for the remote.<br />**Only with:** Password |

> **Notes:**
>
> - **Effects:** The request does not store the credentials, so send them with each clone, push, or pull.

## Permissions

Git access runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:git operation grants the same access to a single sandbox, without an API key, and setting a Git configuration value also needs the toolbox:exec operation. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                                                          |
| --------------------- | ----------------------------------------------------------------------------------- |
| **`write:sandboxes`** | Clone, initialize, inspect, branch, commit, reset, push, pull, and configure repositories |
