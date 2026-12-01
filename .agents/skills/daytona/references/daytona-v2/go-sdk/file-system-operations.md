# File System Operations (Go SDK)

Interact with the file system in your sandboxes.

File system operations are the actions that read and change files and directories in a sandbox. An application or an agent uses them to put inputs into a sandbox and take results out.

Daytona runs file system operations on the isolated filesystem of each sandbox, without shell commands inside the sandbox. Each operation acts on one sandbox, and every path it takes is an absolute path in the filesystem of that sandbox.

Use file system operations to upload inputs before code runs and download results after it. The SDKs provide them in the sandbox's file system module, and each one runs through the API.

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

- **Input files.** An application uploads source code, datasets, or configuration before code runs. Several files upload in one request, and most failures of one file do not stop the others. Missing parent directories are created, and an existing file at the destination is overwritten.

- **Results and artifacts.** Generated files, reports, and build outputs are downloaded after a run. Several files download in one request, and a missing file does not stop the others. The SDK methods hold every downloaded file in memory before they return.

- **Agent file tools.** An agent lists, reads, searches, and edits files through the API as tools. The agent needs no shell commands inside the sandbox to do this.

- **Large transfers.** Large files stream between local disk and the sandbox without being held in the application's memory. Uploads have no request size limit, so free sandbox disk space bounds the upload size. A failed or cancelled SDK download leaves an existing destination file unchanged.

- **Direct transfers for other clients.** A presigned URL lets a browser or another service upload or download one file without an API key. A URL is valid for at most 7 days. Rotating the sandbox signing key revokes every outstanding URL within 30 seconds.

## Directories

A filesystem layout is the set of standard directories that an operating system and its programs use, each for one kind of file. Programs find their configuration and their libraries by these paths, so the layout is the same on every system of one kind.

The filesystem of a Linux sandbox comes from its image, with the sandbox disk on top of it. Files that the image ships are read from the image, and files that the sandbox writes go to its disk, except in /run, which is in memory. The sandbox daemon adds its own directories to every image.

Keep work files in the home directory or the temporary directory, where the default user can write. Leave the directories of the daemon unchanged, because the toolbox depends on them. Other Linux images keep this layout and can add programs and a non-root user, while Windows and macOS sandboxes keep the layout of their own system.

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
│       └── bin/     # Python, pip, Git, and daytona, the program of the sandbox daemon
└── var/             # Logs, caches, and package data
```

## List files and directories

List files and directories to see what a directory of a sandbox holds. A directory listing returns one entry for each file or subdirectory, with the metadata that describes it.

A listing in a sandbox covers one directory and, on request, the directories nested below it. Symbolic links appear as entries of their own, and the listing does not follow them.

Use a listing to find the files that a later step reads or changes. To read the metadata of a single entry, [get directory or file information](#get-directory-or-file-information). A listing of a large directory tree can fail, so list fewer levels at a time.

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
	files, err := sandbox.FS().List(ctx, "/home/daytona/workspace", nil)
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
| `path` | Sets the directory to list.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace"` |
| `Depth` | Sets how many directory levels to list.<br />**Default:** `1`<br />**Minimum:** `1`<br />**Maximum:** `32` |

> **Notes:**
>
> - **Prerequisites:** The directory must exist in the sandbox.
> - **Limits:** A listing more than one level deep holds at most 10,000 entries.

## Get directory or file information

Get directory or file information to read the metadata of one entry. File metadata describes a file or directory without its content, such as who owns it and when it last changed.

The information of a sandbox entry describes the entry at the path itself. For a symbolic link, the information describes the link rather than the target of the link.

Get the information of an entry before a step that depends on its type or permissions. To read a whole directory, [list files and directories](#list-files-and-directories). The file or directory must exist in the sandbox.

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
	info, err := sandbox.FS().Stat(ctx, "/home/daytona/workspace/data/file.txt")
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
| `path` | Sets the file or directory to describe.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/data/file.txt"` |

> **Notes:**
>
> - **Prerequisites:** The file or directory must exist in the sandbox.

## Create directories

Create directories to give files a place in the sandbox before they are written. A directory is a file system entry that holds files and other directories, with an owner and a permission mode.

A new directory in a sandbox is created with every missing parent directory on its path. One request therefore creates a whole path of directories, however many levels are missing.

Create a directory before a step that writes into it, and change its mode later with [file permissions](#file-permissions). Uploads create missing parent directories themselves, as [upload a single file](#upload-a-single-file) describes. A path that already exists as a file fails the request.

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

	err = sandbox.FS().Mkdir(ctx, "/home/daytona/workspace/new-dir", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory to create.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/new-dir"` |
| `Mode` | Sets the permission mode of the new directory.<br />**Default:** `"0755"`<br />**Format:** an octal string<br />**Example:** `"750"` |

## Upload files

Upload files to copy data from a local computer into a sandbox. An upload writes bytes to a path in the destination file system, as a new file or over an existing one.

An uploaded file in a sandbox is an ordinary file on the disk of the sandbox. Code that runs in the sandbox reads it like any other file on that disk.

Upload [a single file](#upload-a-single-file), [several files](#upload-multiple-files) in one request, or [a large file](#upload-large-files) streamed from local disk. Every upload creates missing parent directories and overwrites an existing file at the destination.

### Upload a single file

Upload a single file to place one file at a path in the sandbox. The upload sends the whole content of the file in a single request to the sandbox.

A single-file upload in a sandbox writes one file at the destination path. Code in the sandbox can read the whole file once the upload returns.

Upload a single file when its content is already in memory. For many files, [upload multiple files](#upload-multiple-files), and for files too large to hold in memory, [upload large files](#upload-large-files).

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
	err = sandbox.FS().WriteFile(ctx, "/home/daytona/remote_file.txt", data, nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the destination path in the sandbox.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/remote_file.txt"` |
| `data` | Sets the bytes to write.<br />**Required**<br />**Example:** `data` |
| `Atomic` | Writes through a temporary file in the destination directory, then renames it into place.<br />**Default:** `false` |

> **Notes:**
>
> - **Compatibility:** An atomic upload cannot write to a volume mount.

### Upload multiple files

Upload multiple files to write several files to the sandbox in one request. A batch upload sends each file as a separate part of the request, each with its own destination path.

A batch upload in a sandbox writes each file on its own, so most failures of one file do not stop the others. A failure that stops the batch keeps the files written before it.

Upload multiple files to load inputs before code runs, when several files are ready at once. Check the errors in the result, because most failed files raise no error.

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

	result, err := sandbox.FS().WriteMany(ctx, map[string][]byte{
		"/home/daytona/data/file1.txt": []byte("Content of file 1"),
		"/home/daytona/data/file2.txt": []byte("Content of file 2"),
	}, nil)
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
| `files` | Sets the files to write.<br />**Required**<br />**Format:** absolute sandbox paths mapped to bytes<br />**Example:** `map[string][]byte{"/home/daytona/data/file1.txt": []byte("hello")}` |
| `Atomic` | Writes through a temporary file in the destination directory, then renames it into place.<br />**Default:** `false` |

> **Notes:**
>
> - **Compatibility:** An atomic upload cannot write to a volume mount.
> - **Effects:** A destination that is not a regular file, or a denied permission, fails the whole request, and the files written before it stay.
> - **Results:** The result lists each file written with its byte count, and an error message for each failed file, so check the errors.

### Upload large files

Upload large files to send files from local disk that are too large to hold in memory. A streamed upload reads the file in chunks and sends each chunk as it is read.

A large upload in a sandbox is written to disk as it arrives, with no request size limit. Free disk space in the sandbox bounds the size of the upload.

Upload large files for datasets and other files that do not fit in memory. For a file that already sits in memory, [upload a single file](#upload-a-single-file).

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

	err = sandbox.FS().UploadFile(ctx, "large_dataset.csv", "/home/daytona/workspace/dataset.csv", &daytona.UploadOptions{
		OnProgress: func(progress daytona.TransferProgress) {
			fmt.Printf("Uploaded %d of %d bytes\n", progress.Bytes, *progress.Total)
		},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `localPath` | Sets the local file to upload.<br />**Required**<br />**Format:** a path to a regular file<br />**Example:** `"large_dataset.csv"` |
| `remotePath` | Sets the destination path in the sandbox.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/dataset.csv"` |
| `Atomic` | Writes through a temporary file in the destination directory, then renames it into place.<br />**Default:** `false` |
| `OnProgress` | Reports upload progress.<br />**Format:** a function that takes a TransferProgress with the bytes sent so far and the total size in bytes<br />**Example:** `func(p daytona.TransferProgress) { fmt.Println(p.Bytes) }` |

> **Notes:**
>
> - **Compatibility:** An atomic upload cannot write to a volume mount.
> - **Effects:** Without Atomic, a stopped upload leaves the bytes sent so far at the destination.
> - **Clients:** In Go, cancel the context passed to UploadFile to stop the upload.

## Download files

Download files to copy data from a sandbox to a local computer. A download reads a file at a path in the sandbox and returns its bytes to the caller.

A download from a sandbox reads a file without changing it, so the file stays in the sandbox. The bytes arrive as they are on the disk of the sandbox, with no conversion.

Download results and artifacts after code runs. Download [a single file](#download-a-single-file), [several files](#download-multiple-files) in one request, or [a large file](#download-large-files) streamed to a file on local disk.

### Download a single file

Download a single file to read its content in a program. The download returns the whole file in one response, which the client holds in memory.

A single-file download from a sandbox reads one file at its path. A path that names a directory or another special file is refused, because only regular files download.

Download a single file when its content fits in memory. To read the content as a string, [download a text file](#download-a-text-file). For files too large for memory, [download large files](#download-large-files).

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

	content, err := sandbox.FS().ReadFile(ctx, "/home/daytona/file1.txt", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(string(content))
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file to download.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/file1.txt"` |
| `MaxResponseBytes` | Sets the largest response body the call accepts, in bytes.<br />**Default:** the cap of the client<br />**Value:** `daytona.NoLimit` for no limit<br />**Example:** `10485760` |

> **Notes:**
>
> - **Prerequisites:** The file must exist in the sandbox.

##### Download a text file

Download a text file to read its content as a string. Text is stored as bytes in a character encoding such as UTF-8, and decoding turns the bytes back into characters.

A text download from a sandbox reads one file and decodes its content as UTF-8. The decoding happens in the client, so the sandbox returns the same bytes as for any other download.

Download a text file when code needs a string. To keep the raw bytes, [download a single file](#download-a-single-file). The file must be valid UTF-8 text.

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

	content, err := sandbox.FS().ReadText(ctx, "/home/daytona/file1.txt", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(content)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file to download.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/file1.txt"` |
| `MaxResponseBytes` | Sets the largest response body the call accepts, in bytes.<br />**Default:** the cap of the client<br />**Value:** `daytona.NoLimit` for no limit<br />**Example:** `10485760` |

> **Notes:**
>
> - **Prerequisites:** The file must exist in the sandbox. The file must be valid UTF-8.

### Download multiple files

Download multiple files to read several files from the sandbox in one request. A batch download returns all the files in one response, each with its path.

A batch download from a sandbox checks every path before it sends a file. A missing file, or a read that fails while the files stream, does not stop the others and is reported as an error for its path.

Download multiple files to collect results and artifacts after a run. Check the errors in the result, because a missing file does not raise an error. For files too large to hold in memory, [download large files](#download-large-files).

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

	result, err := sandbox.FS().ReadMany(ctx, []string{"/home/daytona/data/file1.txt", "/home/daytona/data/file2.txt"}, nil)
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
| `paths` | Sets the files to download.<br />**Required**<br />**Format:** a list of absolute paths<br />**Example:** `[]string{"/home/daytona/data/file1.txt"}` |
| `MaxResponseBytes` | Sets the largest response body the call accepts, in bytes.<br />**Default:** the cap of the client<br />**Value:** `daytona.NoLimit` for no limit<br />**Example:** `10485760` |

> **Notes:**
>
> - **Prerequisites:** Each path that exists must name a regular file that the sandbox user can read, otherwise the whole request fails before any file is sent.
> - **Results:** The call holds every downloaded file in memory before it returns.

### Download large files

Download large files to save files from the sandbox to local disk without holding them in memory. A streamed download writes the file to disk in chunks as the data arrives.

A large download from a sandbox reaches local disk as a temporary file next to the destination. The temporary file replaces the destination only after the whole file arrives, so a failed download leaves an existing file unchanged.

Download large files for datasets and other files that do not fit in the memory of the application. For a file that fits in memory, [download a single file](#download-a-single-file).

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
	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/large-file.bin", "hello", nil)
	if err != nil {
		log.Fatal(err)
	}

	err = sandbox.FS().DownloadFile(ctx, "/home/daytona/workspace/large-file.bin", "local_copy.bin", &daytona.DownloadOptions{
		OnProgress: func(progress daytona.TransferProgress) {
			if progress.Total != nil {
				fmt.Printf("Downloaded %d of %d bytes\n", progress.Bytes, *progress.Total)
			}
		},
	})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `remotePath` | Sets the file to download from the sandbox.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/large-file.bin"` |
| `localPath` | Sets the local destination.<br />**Required**<br />**Example:** `"local_copy.bin"` |
| `OnProgress` | Reports download progress.<br />**Format:** a function that takes a TransferProgress with the bytes received so far and the total size in bytes, or nil when the total is unknown<br />**Example:** `func(p daytona.TransferProgress) { fmt.Println(p.Bytes) }` |

> **Notes:**
>
> - **Prerequisites:** The parent directory of the local destination must exist.
> - **Effects:** A replaced destination file keeps its permission bits. A new destination file gets mode 0600.
> - **Clients:** In Go, cancel the context passed to DownloadFile to stop the download.

## Delete files

Delete files to remove files and directories from the sandbox. A deleted entry is gone from the file system, and a deleted directory takes everything in it along.

A delete in a sandbox removes the entry at the path itself. A symbolic link is deleted as a link, and the file or directory that the link points to stays in place.

Delete a file or directory when the sandbox no longer needs it. A directory is deleted, with everything in it, only when the recursive option is set. Without it, deleting a directory fails.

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

	err = sandbox.FS().Remove(ctx, "/home/daytona/workspace/file.txt", nil)
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file or directory to delete.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/file.txt"` |
| `Recursive` | Deletes a directory and everything in it.<br />**Default:** `false` |

> **Notes:**
>
> - **Prerequisites:** The file or directory must exist in the sandbox.

## File permissions

File permissions decide which users can access a file or directory and in which ways. Each entry belongs to an owner and a group, and its permission mode sets the access of each class of user.

File permissions in a sandbox refer to the users and groups of that sandbox. The sandbox resolves a user or group name from its own user and group lists, so a name means the same user to code that runs in it.

Change the permissions of an entry before code that runs as another user needs to read or run it. To read the current permissions, [get directory or file information](#get-directory-or-file-information). A change on a symbolic link applies to the file or directory it points to.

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

	err = sandbox.FS().Chmod(ctx, "/home/daytona/workspace/file.txt", &daytona.FilePermissionsOptions{Mode: "644"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file or directory to change.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/file.txt"` |
| `Group` | Sets the group.<br />**Format:** a numeric group ID or a group name<br />**Rules:** at least one of Group, Mode, or Owner<br />**Example:** `"1000"` |
| `Mode` | Sets the permission mode.<br />**Format:** an octal string<br />**Rules:** at least one of Group, Mode, or Owner<br />**Example:** `"644"` |
| `Owner` | Sets the owner.<br />**Format:** a numeric user ID or a user name<br />**Rules:** at least one of Group, Mode, or Owner<br />**Example:** `"1000"` |

> **Notes:**
>
> - **Prerequisites:** The file or directory must exist in the sandbox.
> - **Compatibility:** Windows sandboxes cannot change the owner or group.

## Search files by pattern

Search files by pattern to find files by name. A name pattern matches file names with wildcards, where an asterisk matches any run of characters and a question mark matches one character.

A search in a sandbox walks the directory tree below its path, without following symbolic links, and matches the name of every entry. Directories with a matching name are returned too.

Search by name to find files of one type, such as every Python file in a project. To find text inside files, [find and replace text in files](#find-and-replace-text-in-files). Directories that the sandbox user cannot read are skipped without an error.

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
	result, err := sandbox.FS().Glob(ctx, "/home/daytona/workspace", "*.py")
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
| `path` | Sets the directory to search.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace"` |
| `pattern` | Sets the file name pattern to match.<br />**Required**<br />**Format:** a file name pattern with asterisk and question mark wildcards<br />**Example:** `"*.py"` |

> **Notes:**
>
> - **Prerequisites:** The search path must exist in the sandbox, and the sandbox user must be able to read it.

## Find and replace text in files

Find and replace text in files to locate text and change it. A text search reads files line by line and reports each line that contains the text, and a replace rewrites files with new text in its place.

A find or replace in a sandbox matches the text literally, not as a regular expression. A find reads only files that are valid UTF-8 text, and a replace rewrites each listed file in full.

Find text to see where it occurs, then replace it where needed. Find searches a directory recursively, while replace takes a list of files and changes every occurrence in each one. A find path that does not exist fails the request.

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
	results, err := sandbox.FS().Grep(ctx, "/home/daytona/workspace/src", "text-of-interest")
	if err != nil {
		log.Fatal(err)
	}
	for _, match := range results.Items {
		fmt.Printf("%s:%d: %s\n", match.File, match.Line, match.Content)
	}

	// Replace every occurrence of a literal substring in each listed file
	result, err := sandbox.FS().Replace(ctx, []string{"/home/daytona/workspace/file1.txt", "/home/daytona/workspace/file2.txt"}, "old_text", "new_text")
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
| `path` | Sets the file or directory to search.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/src"` |
| `pattern` | Sets the literal text to find or replace.<br />**Required**<br />**Example:** `"old_text"` |
| `files` | Sets the files to rewrite.<br />**Required**<br />**Format:** a list of absolute file paths<br />**Example:** `[]string{"/home/daytona/workspace/file1.txt"}` |
| `replacement` | Sets the replacement text.<br />**Required**<br />**Example:** `"new_text"` |

> **Notes:**
>
> - **Effects:** A file the sandbox user cannot write fails the whole request, and the files already rewritten stay rewritten.
> - **Results:** Each find match holds the file, the line number counted from 1, and the full line.

## Move or rename directory or file

Move or rename a directory or file to change its path. A rename changes the name of an entry, and a move changes the directory that holds the entry.

A move in a sandbox never replaces or merges into an entry at the destination. Across filesystems, the sandbox copies the entry and removes the source only after the copy succeeds.

Move or rename an entry when a later step needs it at another path. The move creates missing parent directories. A move across filesystems keeps the owner and mode of each copied entry.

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
	err = sandbox.FS().Move(ctx, "/home/daytona/workspace/data/file.txt", "/home/daytona/workspace/archive/file.txt")
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `source` | Sets the file or directory to move.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/data/file.txt"` |
| `destination` | Sets the new path.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/archive/file.txt"` |

> **Notes:**
>
> - **Prerequisites:** The source file or directory must exist in the sandbox.
> - **Effects:** Missing parent directories of the destination are created.

## Watch for file changes

Watch for file changes to react to changes in a directory as they happen. A file watch is a stream of events, one for each change to an entry in the watched directory.

A watch on a sandbox directory reports changes from the moment it starts, and it does not replay earlier changes. Event paths are relative to the watched directory.

Watch a directory to react to files that sandbox code creates or changes. To block until the watch ends, [wait for the watch to end](#wait-for-the-watch-to-end).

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

	err = sandbox.FS().WriteText(ctx, "/home/daytona/workspace/src/new.py", "print('hello')", nil)
	if err != nil {
		log.Fatal(err)
	}

	// Events arrive after the write returns; Stop drops events not yet delivered
	time.AfterFunc(time.Second, handle.Stop)
	for event, err := range handle.Events(ctx) {
		if err != nil {
			log.Fatal(err)
		}
		fmt.Printf("%s: %s\n", event.Type, event.Name)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory to watch.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/src"` |
| `OnExit` | Runs once when the watch ends.<br />**Format:** a function that takes the error that ended the watch, or nil after Stop |
| `Recursive` | Watches subdirectories of the directory, including ones created later.<br />**Default:** `false` |

> **Notes:**
>
> - **Prerequisites:** The directory must exist in the sandbox.
> - **Limits:** A recursive watch covers at most 4096 directories. A sandbox runs at most 128 watches at a time.
> - **Results:** Events yields file changes and overflow notifications in order, so check Overflow on each event to tell when the watch dropped events. Each event is a create, write, remove, rename, or permission change.
> - **Clients:** In Go, call Stop when done, even if Events is never read. Leaving the Events loop or canceling its context also stops the watch.

### Wait for the watch to end

Wait for the watch to end to keep a program running while events arrive. The wait blocks until the watch stops, and returns the error that ended it, if there is one.

A healthy watch on a sandbox directory does not end on its own. It ends when it is stopped, or when its stream ends because the sandbox stops or is deleted.

Wait for the watch to end in a program that does nothing else while it watches. Stop the watch from another thread or a timer to end the wait. After a stop, the wait returns no error.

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
	if err := handle.Wait(ctx); err != nil {
		fmt.Printf("Watch ended: %v\n", err)
	}
}
```

## Presigned URLs

Presigned URLs are URLs that carry their own authorization as a signature and an expiry time. Any HTTP client that has the URL can use it, without other credentials, until it expires or is revoked.

A presigned URL of a sandbox downloads or uploads one file of that sandbox without an API key. Each URL is signed with the signing key of its sandbox, and a rotation of that key invalidates all the outstanding URLs that were signed with the old key.

Create a presigned URL to let a browser or another service transfer a file without an API key. To revoke every outstanding URL, rotate the signing key. A URL is valid for at most 7 days.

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
	downloadURL, err := sandbox.FS().PresignedDownloadURL(ctx, "/home/daytona/workspace/report.pdf", nil)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(downloadURL)

	// Upload link, valid for 1 hour (default)
	uploadURL, err := sandbox.FS().PresignedUploadURL(ctx, "/home/daytona/workspace/incoming/data.bin", nil)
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
| `path` | Sets the sandbox file that the URL downloads or uploads.<br />**Required**<br />**Format:** an absolute path<br />**Example:** `"/home/daytona/workspace/report.pdf"` |
| `ExpiresIn` | Sets the lifetime of the URL.<br />**Default:** `time.Hour`<br />**Minimum:** `time.Second`<br />**Maximum:** `7*24*time.Hour`<br />**Format:** whole seconds |

> **Notes:**
>
> - **Compatibility:** Windows sandboxes cannot have presigned URLs.
> - **Lifetime:** The expiry is the current whole second plus the lifetime, so a URL can expire up to 1 second early. A URL stops working when its sandbox stops, unless the sandbox is persistent, and when the sandbox fails or is deleted. Old URLs can still work for up to 30 seconds after the signing key is rotated.

## Permissions

File system access runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./sandboxes.md#create-an-access-token) with the toolbox:fs operation grants the toolbox file operations of a single sandbox, without an API key, but cannot sign presigned URLs or rotate the signing key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                                                                |
| --------------------- | ----------------------------------------------------------------------------------------- |
| **`write:sandboxes`** | Every file system operation, including signing presigned URLs and rotating the signing key |
