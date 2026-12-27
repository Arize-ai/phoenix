# File System Operations (Go SDK)

File and directory management for agents and programs.

File system operations are the actions that read and change files and directories in a sandbox. An application or an agent uses them to put inputs into a sandbox and take results out.

Daytona runs file system operations on the filesystem of a sandbox, so code in the sandbox sees each change as soon as the operation completes. Each operation acts on one sandbox, and what it writes stays in the filesystem of that sandbox.

Use file system operations to upload inputs before code runs and download results after it. To work on files with shell commands instead, run them with [process execution](./process-execution.md). Code in the sandbox then finds its inputs on its own filesystem, and your application gets its results back.

## Contents

- [Use cases](#use-cases)
- [Directories](#directories)
- [List files and directories](#list-files-and-directories)
- [Get directory or file information](#get-directory-or-file-information)
- [Create directories](#create-directories)
- [Upload files](#upload-files)
- [Download files](#download-files)
- [Delete files](#delete-files)
- [File permissions](#file-permissions)
- [Search files by pattern](#search-files-by-pattern)
- [Find and replace text in files](#find-and-replace-text-in-files)
- [Move or rename directory or file](#move-or-rename-directory-or-file)
- [Watch for file changes](#watch-for-file-changes)
- [Presigned URLs](#presigned-urls)
- [Permissions](#permissions)

## Use cases

File system operations let an application move or inspect files in a sandbox without a shell.

- **Input files.** An application uploads source code, datasets, or configuration before code runs. Several files upload in one request.

- **Results and artifacts.** Generated files, reports, and build outputs are downloaded after a run. Several files download in one request.

- **Agent file tools.** An agent lists, reads, searches, and edits files through the API as tools. The agent needs no shell commands inside the sandbox to do this.

- **Large transfers.** Large files stream between local disk and the sandbox without being held in the application's memory.

- **Direct transfers for other clients.** A presigned URL lets a browser or another service upload or download one file without an API key.

## Directories

Directories of a filesystem layout are the standard paths that an operating system and its programs use, each for one kind of file. Programs find their configuration and their libraries by these paths, so the layout is the same on every system of one kind.

The filesystem of a sandbox comes from its image, with the disk of the sandbox on top of it. Code in the sandbox sees the files of the image and the files it writes as one directory tree.

Keep work files in the home or temporary directory, and leave the directories of the sandbox daemon as they are. Your work files then stay apart from the files of the system and the daemon, so they are easy to find and download.

```text
/
├── bin              # Link to /usr/bin
├── boot/
├── dev/             # Devices, with shared memory in /dev/shm
├── etc/             # System configuration, with users in /etc/passwd and groups in /etc/group
├── home/            # Empty, until a create request names a default user
├── lib              # Link to /usr/lib
├── lib64            # Link to /usr/lib64
├── media/
├── mnt/
├── opt/
│   └── rlp/         # Files of the sandbox daemon
├── proc/            # Processes, from the Linux kernel
├── root/            # Home and working directory of root, the default user
│   ├── .bashrc
│   └── .profile
├── run/             # Runtime files in memory, cleared when the sandbox boots
│   └── rlp/         # Runtime files of the sandbox daemon
├── sbin             # Link to /usr/sbin
├── srv/
├── sys/             # Kernel settings, from the Linux kernel
├── tmp/             # Temporary files that every user can write, on the sandbox disk
│   └── rlp-daemon/  # State of the sandbox daemon
├── usr/             # Programs and libraries of the operating system
│   └── local/
│       └── bin/     # Python, pip, and daytona, the program of the sandbox daemon
└── var/             # Logs, caches, and package data
```

## List files and directories

List files and directories to see what a directory of a sandbox holds. A directory listing returns one entry for each file or subdirectory, with the metadata that describes it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click the directory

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
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/hello.txt", "hello", nil)
	if err != nil {
		log.Fatal(err)
	}

	// List files in a directory
	files, err := sandbox.FS().List(ctx, "/home/daytona/workspace", nil) // [!code highlight] [!code word:FS().List:1]
	if err != nil {
		log.Fatal(err)
	}

	for _, file := range files.Items {
		fmt.Printf("Name: %s\n", file.Name)
		fmt.Printf("Is directory: %t\n", file.IsDir)
		fmt.Printf("Size: %d\n", file.Size)
		fmt.Printf("Modified: %s\n", file.ModifiedAt)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory to list.<br />**Required**<br />**Format:** an absolute path |
| `Depth` | Sets how many directory levels to list.<br />**Default:** `1`<br />**Minimum:** `1`<br />**Maximum:** `32` |

> **Notes:**
>
> - **Limits:** A listing deeper than one level holds at most 10,000 entries.
> - **Effects:** The listing does not descend into symbolic links. Entries come in no fixed order.

## Get directory or file information

Get directory or file information to read the metadata of one entry. File metadata describes a file or directory without its content, such as who owns it and when it last changed.

| **Field**               | **Format**                                                                         |
| ----------------------- | ---------------------------------------------------------------------------------- |
| **Mode**                | Symbolic, such as `-rw-r--r--`, with `d` first for a directory and `L` for a link. |
| **Permissions**         | The four-digit octal form, such as `0644`.                                         |
| **Owner** and **group** | Numeric user and group IDs as strings, such as `1000`, not names.                  |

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
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/data/file.txt", "hello", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Get file metadata
	info, err := sandbox.FS().Stat(ctx, "/home/daytona/workspace/data/file.txt") // [!code highlight] [!code word:FS().Stat:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("Size: %d bytes\n", info.Size)
	fmt.Printf("Modified: %s\n", info.ModifiedAt)
	fmt.Printf("Mode: %s\n", info.Mode)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file or directory to describe.<br />**Required**<br />**Format:** an absolute path |

> **Notes:**
>
> - **Effects:** For a symbolic link, the response describes the link, not its target.

## Create directories

Create directories to give files a place in the sandbox before they are written. A directory is a file system entry that holds files and other directories, with an owner and a permission mode.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click **⋯** next to the parent directory
5. Click **Create Folder**
6. Enter the folder name
7. Click **Create**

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

	err = sandbox.FS().Mkdir(ctx, "/home/daytona/workspace/new-dir", nil) // [!code highlight] [!code word:FS().Mkdir:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory to create.<br />**Required**<br />**Format:** an absolute path |
| `Mode` | Sets the permission mode of the new directory.<br />**Default:** `"0755"`<br />**Format:** an octal string |

> **Notes:**
>
> - **Effects:** The request creates missing parent directories. On an existing directory, the request succeeds and sets its mode again.

## Upload files

Upload files to copy data from a local computer into a sandbox. An upload writes bytes to a path in the destination file system, as a new file or over an existing one.

### Upload a single file

Upload a single file to place one file at a path in the sandbox. A single upload carries the whole content of one file in one request.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click the destination directory
5. Click the **Click to upload or drop files** area
6. Select the file

**main.go:**

```go
package main

import (
	"context"
	"log"
	"os"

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

	data, err := os.ReadFile("local_file.txt")
	if err != nil {
		log.Fatal(err)
	}
	err = sandbox.FS().WriteFile(ctx, "/home/daytona/remote_file.txt", data, nil) // [!code highlight] [!code word:FS().WriteFile:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the destination path in the sandbox.<br />**Required**<br />**Format:** an absolute path |
| `data` | Sets the bytes to write.<br />**Required** |
| `Atomic` | Writes through a temporary file in the destination directory, then renames it into place.<br />**Default:** `false`<br />**Only with:** a path outside a volume mount |

> **Notes:**
>
> - **Effects:** The request creates missing parent directories and replaces an existing file at the path.
> - **Recovery:** If an upload without atomic fails, upload the file again, because the destination can be left partly written.

### Upload multiple files

Upload multiple files to write several files to the sandbox in one request. A batch upload sends each file as a separate part of the request, each with its own destination path.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click the destination directory
5. Click the **Click to upload or drop files** area
6. Select the files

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

	result, err := sandbox.FS().WriteMany(ctx, map[string][]byte{ // [!code highlight] [!code word:FS().WriteMany:1]
		"/home/daytona/data/file1.txt": []byte("Content of file 1"), // [!code highlight]
		"/home/daytona/data/file2.txt": []byte("Content of file 2"), // [!code highlight]
	}, nil) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// Partial success is reported in the result, not returned as an error
	for _, message := range result.Errors {
		fmt.Printf("Error: %s\n", message)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `files` | Sets the files to write.<br />**Required**<br />**Format:** absolute sandbox paths mapped to bytes |
| `Atomic` | Writes through a temporary file in the destination directory, then renames it into place.<br />**Default:** `false`<br />**Only with:** a path outside a volume mount |
| `Timeout` | Sets how long the upload can go without moving data.<br />**Default:** the client's request timeout<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |

> **Notes:**
>
> - **Effects:** The request creates missing parent directories and replaces existing files at the paths.

### Upload large files

Upload large files to send files from local disk that are too large to hold in memory. A streamed upload reads the file in chunks and sends each chunk as it is read.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"os"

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

	err = sandbox.FS().UploadFile(ctx, "large_dataset.csv", "/home/daytona/workspace/dataset.csv", &daytona.UploadOptions{ // [!code highlight] [!code word:FS().UploadFile:1]
		OnProgress: func(progress daytona.TransferProgress) { // [!code highlight]
			fmt.Printf("Uploaded %d of %d bytes\n", progress.Bytes, *progress.Total) // [!code highlight]
		}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// Stream from any io.Reader, such as an open file or a pipe
	file, err := os.Open("large_dataset.csv")
	if err != nil {
		log.Fatal(err)
	}
	defer file.Close()
	if err = sandbox.FS().Upload(ctx, "/home/daytona/workspace/dataset-copy.csv", file, nil); err != nil { // [!code highlight] [!code word:FS().Upload:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `localPath` | Sets the local file to upload.<br />**Required**<br />**Format:** a path to a regular file |
| `remotePath` | Sets the destination path in the sandbox.<br />**Required**<br />**Format:** an absolute path |
| `r` | Sets the reader that Upload streams into the remote file.<br />**Required**<br />**Format:** an io.Reader, closed when the request ends if it is an io.ReadCloser |
| `Atomic` | Writes through a temporary file in the destination directory, then renames it into place.<br />**Default:** `false`<br />**Only with:** a path outside a volume mount |
| `OnProgress` | Reports upload progress.<br />**Format:** a function that takes a TransferProgress with the bytes sent so far and the total size in bytes |
| `Timeout` | Sets how long the upload can go without moving data.<br />**Default:** the client's request timeout<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |

> **Notes:**
>
> - **Limits:** An upload has no request size limit, so free sandbox disk space bounds the file size.
> - **Recovery:** If an upload without atomic fails, upload the file again, because the destination can be left partly written.

## Download files

Download files to copy data from a sandbox to a local computer. A download reads a file at a path in the sandbox and returns its bytes to the caller.

### Download a single file

Download a single file to read its content in a program. A single download returns the whole content of one file in one response.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click **⋯** next to the file
5. Click **Download**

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
	err = sandbox.FS().WriteText(ctx, "/home/daytona/file1.txt", "Content of file 1", nil)
	if err != nil {
		log.Fatal(err)
	}

	content, err := sandbox.FS().ReadFile(ctx, "/home/daytona/file1.txt", nil) // [!code highlight] [!code word:FS().ReadFile:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(string(content))
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file to download.<br />**Required**<br />**Format:** an absolute path to a regular file |
| `MaxResponseBytes` | Sets the largest response body the call accepts, in bytes.<br />**Default:** the client's cap, 1 GiB unless the client sets another<br />**Value:** `daytona.NoLimit` for no limit |

##### Download a text file

Download a text file to read its content as a string. Text is stored as bytes in a character encoding such as UTF-8, and decoding turns the bytes back into characters.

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
	err = sandbox.FS().WriteText(ctx, "/home/daytona/file1.txt", "Content of file 1", nil)
	if err != nil {
		log.Fatal(err)
	}

	content, err := sandbox.FS().ReadText(ctx, "/home/daytona/file1.txt", nil) // [!code highlight] [!code word:FS().ReadText:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(content)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file to download.<br />**Required**<br />**Format:** an absolute path |
| `MaxResponseBytes` | Sets the largest response body the call accepts, in bytes.<br />**Default:** the client's cap, 1 GiB unless the client sets another<br />**Value:** `daytona.NoLimit` for no limit |

> **Notes:**
>
> - **Compatibility:** The call accepts only valid UTF-8 content, and keeps a leading byte-order mark.

### Download multiple files

Download multiple files to read several files from the sandbox in one request. A batch download returns all the files in one response, each with its path.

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
	_, err = sandbox.FS().WriteMany(ctx, map[string][]byte{
		"/home/daytona/data/file1.txt": []byte("Content of file 1"),
		"/home/daytona/data/file2.txt": []byte("Content of file 2"),
	}, nil)
	if err != nil {
		log.Fatal(err)
	}

	result, err := sandbox.FS().ReadMany(ctx, []string{"/home/daytona/data/file1.txt", "/home/daytona/data/file2.txt"}, nil) // [!code highlight] [!code word:FS().ReadMany:1]
	if err != nil {
		log.Fatal(err)
	}

	for path, content := range result.Files {
		fmt.Printf("Downloaded %s (%d bytes)\n", path, len(content))
	}

	// Partial success is reported in the result, not returned as an error
	for _, failure := range result.Errors {
		fmt.Printf("Error downloading %s: %s\n", failure.Path, failure.Message)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `paths` | Sets the files to download.<br />**Required**<br />**Format:** a list of absolute paths |
| `MaxResponseBytes` | Sets the largest response body the call accepts, in bytes.<br />**Default:** the client's cap, 1 GiB unless the client sets another<br />**Value:** `daytona.NoLimit` for no limit |

> **Notes:**
>
> - **Compatibility:** The request downloads regular files only, and a directory in the list rejects the whole request.
> - **Effects:** The call holds every downloaded file in memory before it returns. The result holds each path once, in `Files` or in `Errors`, under the path as you passed it.

### Download large files

Download large files to save files from the sandbox to local disk without holding them in memory. A streamed download writes the file to disk in chunks as the data arrives.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"os"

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
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/large-file.bin", "hello", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.FS().DownloadFile(ctx, "/home/daytona/workspace/large-file.bin", "local_copy.bin", &daytona.DownloadOptions{ // [!code highlight] [!code word:FS().DownloadFile:1]
		OnProgress: func(progress daytona.TransferProgress) { // [!code highlight]
			if progress.Total != nil { // [!code highlight]
				fmt.Printf("Downloaded %d of %d bytes\n", progress.Bytes, *progress.Total) // [!code highlight]
			} // [!code highlight]
		}, // [!code highlight]
	}) // [!code highlight]
	if err != nil {
		log.Fatal(err)
	}

	// Stream into any io.Writer, such as an open file or a hash
	out, err := os.Create("streamed_copy.bin")
	if err != nil {
		log.Fatal(err)
	}
	defer out.Close()
	if err = sandbox.FS().Download(ctx, "/home/daytona/workspace/large-file.bin", out, nil); err != nil { // [!code highlight] [!code word:FS().Download:1]
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `remotePath` | Sets the file to download from the sandbox.<br />**Required**<br />**Format:** an absolute path |
| `localPath` | Sets the local destination.<br />**Required**<br />**Format:** a local file path, not a directory |
| `w` | Sets the writer that Download streams the remote file into. Download does not close it.<br />**Required**<br />**Format:** an io.Writer |
| `OnProgress` | Reports download progress.<br />**Format:** a function that takes a TransferProgress with the bytes received so far and the total size in bytes, or nil when the total is unknown |

> **Notes:**
>
> - **Effects:** A failed or cancelled `DownloadFile()` leaves an existing local file unchanged.
> - **Recovery:** If `Download()` fails, discard what the writer holds, because it can hold part of the file.

## Delete files

Delete files to remove files and directories from the sandbox. A deleted entry is gone from the file system, and a deleted directory takes everything in it along.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click **⋯** next to the file or directory
5. Click **Delete**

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
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/file.txt", "hello", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.FS().Remove(ctx, "/home/daytona/workspace/file.txt", nil) // [!code highlight] [!code word:FS().Remove:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file or directory to delete.<br />**Required**<br />**Format:** an absolute path |
| `Recursive` | Deletes a directory and everything in it.<br />**Default:** `false` |

> **Notes:**
>
> - **Effects:** Deleting a symbolic link removes the link, not its target.

## File permissions

File permissions decide which users can access a file or directory and in which ways. Each entry belongs to an owner and a group, and its permission mode sets the access of each class of user.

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
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/file.txt", "hello", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.FS().Chmod(ctx, "/home/daytona/workspace/file.txt", &daytona.FilePermissionsOptions{Mode: "644"}) // [!code highlight] [!code word:FS().Chmod:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file or directory to change.<br />**Required**<br />**Format:** an absolute path |
| `Group` | Sets the group.<br />**Format:** a numeric group ID or a group name |
| `Mode` | Sets the permission mode.<br />**Format:** an octal string |
| `Owner` | Sets the owner.<br />**Format:** a numeric user ID or a user name |
| `Timeout` | Sets how long the call can take.<br />**Default:** the client's request timeout<br />**Format:** a time.Duration<br />**Value:** `daytona.NoTimeout` for no limit |

> **Notes:**
>
> - **Compatibility:** Set at least one of Group, Mode, or Owner.
> - **Effects:** For a symbolic link, the request changes the target, not the link. The request changes only the named entry, not the contents of a directory.

## Search files by pattern

Search files by pattern to find files by name. A name pattern describes a set of file names in one expression, so one search finds every file that fits it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click **Search files**
5. Enter the file name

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
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/main.py", "print('hello')", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Recursive; the pattern is matched against file names with * and ? wildcards
	result, err := sandbox.FS().Glob(ctx, "/home/daytona/workspace", "*.py") // [!code highlight] [!code word:FS().Glob:1]
	if err != nil {
		log.Fatal(err)
	}
	for _, file := range result.Items {
		fmt.Println(file)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory to search.<br />**Required**<br />**Format:** an absolute path |
| `pattern` | Sets the file name pattern to match.<br />**Required**<br />**Format:** a file name pattern with asterisk and question mark wildcards |

> **Notes:**
>
> - **Limits:** The skipped list holds at most 1000 paths that the search could not read.
> - **Effects:** The search does not follow symbolic links. It matches directories, including the searched directory, as well as files.

## Find and replace text in files

Find and replace text in files to locate text and change it. A find reports where a piece of text occurs, and a replace puts new text in its place.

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
	for path, text := range map[string]string{
		"/home/daytona/workspace/src/app.py": "text-of-interest",
		"/home/daytona/workspace/file1.txt":  "old_text",
		"/home/daytona/workspace/file2.txt":  "old_text",
	} {
		if err := sandbox.FS().WriteText(ctx, path, text, nil); err != nil {
			log.Fatal(err)
		}
	}

	// Search for text in files; the pattern is a literal substring, not a regular expression.
	// If a directory is given, the search is recursive.
	results, err := sandbox.FS().Grep(ctx, "/home/daytona/workspace/src", "text-of-interest") // [!code highlight] [!code word:FS().Grep:1]
	if err != nil {
		log.Fatal(err)
	}
	for _, match := range results.Items {
		fmt.Printf("%s:%d: %s\n", match.File, match.Line, match.Content)
	}

	// Replace every occurrence of a literal substring in each listed file
	result, err := sandbox.FS().Replace(ctx, []string{"/home/daytona/workspace/file1.txt", "/home/daytona/workspace/file2.txt"}, "old_text", "new_text") // [!code highlight] [!code word:FS().Replace:1]
	if err != nil {
		log.Fatal(err)
	}

	// Most per-file failures are reported in the result, not returned as an error
	for _, item := range result.Items {
		if !item.Success && item.Error != nil {
			fmt.Printf("Failed to update %s: %s\n", item.File, *item.Error)
		}
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file or directory to search.<br />**Required**<br />**Format:** an absolute path |
| `pattern` | Sets the literal text to find or replace.<br />**Required** |
| `files` | Sets the files to rewrite.<br />**Required**<br />**Format:** a list of absolute file paths |
| `replacement` | Sets the replacement text.<br />**Required** |

> **Notes:**
>
> - **Compatibility:** The search and the replace read only UTF-8 text files: the search skips other files, and the replace reports them as failed.
> - **Limits:** The skipped list holds at most 1000 paths that the search could not read.
> - **Effects:** The search does not follow symbolic links. The replace rewrites each file in place, so its owner and mode stay the same.

## Move or rename directory or file

Move or rename a directory or file to change its path. A rename changes the name of an entry, and a move changes the directory that holds the entry.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click **⋯** next to the file or directory
5. Click **Rename**
6. Enter the new name
7. Click **Rename**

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
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/data/file.txt", "hello", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Missing parent directories are created; an existing destination is rejected with ErrConflict
	err = sandbox.FS().Move(ctx, "/home/daytona/workspace/data/file.txt", "/home/daytona/workspace/archive/file.txt") // [!code highlight] [!code word:FS().Move:1]
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `source` | Sets the file or directory to move.<br />**Required**<br />**Format:** an absolute path |
| `destination` | Sets the new path.<br />**Required**<br />**Format:** an absolute path, outside source when source is a directory |

> **Notes:**
>
> - **Effects:** A move to another file system copies the entry, which can take longer than a rename.
> - **Recovery:** If the call times out, check the destination before you move again, because the move can still finish in the sandbox.

## Watch for file changes

Watch for file changes to react to changes in a directory as they happen. A file watch is a stream of events, one for each change to an entry in the watched directory.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"time"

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
	err = sandbox.FS().Mkdir(ctx, "/home/daytona/workspace/src", nil)
	if err != nil {
		log.Fatal(err)
	}

	handle, err := sandbox.FS().Watch(ctx, "/home/daytona/workspace/src", nil) // [!code highlight] [!code word:FS().Watch:1]
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/src/new.py", "print('hello')", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Events arrive after the write returns; Stop drops events not yet delivered
	time.AfterFunc(time.Second, handle.Stop)
	for event, err := range handle.Events(ctx) { // [!code highlight] [!code word:Events:1]
		if err != nil {
			log.Fatal(err)
		}
		fmt.Printf("%s: %s\n", event.Type, event.Name)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory to watch.<br />**Required**<br />**Format:** an absolute path |
| `OnExit` | Runs once when the watch ends.<br />**Format:** a function that takes the error that ended the watch, or nil after Stop |
| `Recursive` | Watches subdirectories of the directory, including ones created later.<br />**Default:** `false` |

> **Notes:**
>
> - **Limits:** A sandbox runs at most 128 watches at a time. A watch covers at most 4096 directories.
> - **Effects:** The event stream also yields overflow notifications, where Overflow is true.
> - **Recovery:** On an overflow, list the directory again, because the watch dropped events.

### Wait for the watch to end

Wait for the watch to end to keep a program running while events arrive. A wait holds the caller until the thing it waits for ends, and then reports how it ended.

**main.go:**

```go
package main

import (
	"context"
	"fmt"
	"log"
	"time"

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
	err = sandbox.FS().Mkdir(ctx, "/home/daytona/workspace/src", nil)
	if err != nil {
		log.Fatal(err)
	}

	handle, err := sandbox.FS().Watch(ctx, "/home/daytona/workspace/src", nil)
	if err != nil {
		log.Fatal(err)
	}
	go func() {
		for event, err := range handle.Events(ctx) {
			if err == nil {
				fmt.Printf("%s: %s\n", event.Type, event.Name)
			}
		}
	}()

	// Nothing ends a healthy watch on its own: stop it from elsewhere,
	// or the stream ends when the sandbox stops or is deleted
	time.AfterFunc(60*time.Second, handle.Stop)

	// Blocks until the watch is stopped or the stream ends
	if err := handle.Wait(ctx); err != nil { // [!code highlight] [!code word:Wait:1]
		fmt.Printf("Watch ended: %v\n", err)
	}
}
```

## Presigned URLs

Presigned URLs are URLs that carry their own authorization as a signature and an expiry time. Any HTTP client that has the URL can use it, without other credentials, until it expires or is revoked.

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

	// Download link, valid for 1 hour (default)
	downloadURL, err := sandbox.FS().PresignedDownloadURL(ctx, "/home/daytona/workspace/report.pdf", nil) // [!code highlight] [!code word:FS().PresignedDownloadURL:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(downloadURL)

	// Upload link, valid for 1 hour (default)
	uploadURL, err := sandbox.FS().PresignedUploadURL(ctx, "/home/daytona/workspace/incoming/data.bin", nil) // [!code highlight] [!code word:FS().PresignedUploadURL:1]
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(uploadURL)

	// Invalidate every outstanding presigned URL for this sandbox; old URLs can still work for up to 30 seconds
	err = sandbox.RotateSigningKey(ctx)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the sandbox file that the URL downloads or uploads.<br />**Required**<br />**Format:** an absolute path |
| `ExpiresIn` | Sets the lifetime of the URL.<br />**Default:** `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `7*24*time.Hour`<br />**Format:** whole seconds |

> **Notes:**
>
> - **Effects:** A URL works only for its own path and method. Any client that holds it can use it any number of times until it expires or the signing key is rotated.

## Permissions

File system access runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:fs operation grants the toolbox file operations of a single sandbox, without an API key, but cannot sign presigned URLs or rotate the signing key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                                                                |
| --------------------- | ----------------------------------------------------------------------------------------- |
| **`write:sandboxes`** | Every file system operation, including signing presigned URLs and rotating the signing key |
