# File System Operations (Python SDK)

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

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_text("/home/daytona/workspace/hello.txt", "hello")

# List files in a directory
files = sandbox.fs.list("/home/daytona/workspace")  # [!code highlight] [!code word:fs.list:1]

for file in files.items:
    print(f"Name: {file.name}")
    print(f"Is directory: {file.is_dir}")
    print(f"Size: {file.size}")
    print(f"Modified: {file.modified_at}")
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory to list.<br />**Required**<br />**Format:** an absolute path |
| `depth` | Sets how many directory levels to list.<br />**Default:** `1`<br />**Minimum:** `1`<br />**Maximum:** `32` |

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

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_text("/home/daytona/workspace/data/file.txt", "hello")

# Get file metadata
info = sandbox.fs.stat("/home/daytona/workspace/data/file.txt")  # [!code highlight] [!code word:fs.stat:1]
print(f"Size: {info.size} bytes")
print(f"Modified: {info.modified_at}")
print(f"Mode: {info.mode}")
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

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

sandbox.fs.mkdir("/home/daytona/workspace/new-dir")  # [!code highlight] [!code word:fs.mkdir:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory to create.<br />**Required**<br />**Format:** an absolute path |
| `mode` | Sets the permission mode of the new directory.<br />**Default:** `"0755"`<br />**Format:** an octal string |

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

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

with open("local_file.txt", "rb") as f:
    sandbox.fs.write_bytes("/home/daytona/remote_file.txt", f.read())  # [!code highlight] [!code word:fs.write_bytes:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the destination path in the sandbox.<br />**Required**<br />**Format:** an absolute path |
| `content` | Sets the bytes to write.<br />**Required** |
| `atomic` | Writes through a temporary file in the destination directory, then renames it into place.<br />**Default:** `False`<br />**Only with:** a path outside a volume mount |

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

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

result = sandbox.fs.write_many({  # [!code highlight] [!code word:fs.write_many:1]
    "/home/daytona/data/file1.txt": b"Content of file 1",  # [!code highlight]
    "/home/daytona/data/file2.txt": b"Content of file 2",  # [!code highlight]
})  # [!code highlight]

# Partial success is reported in the result, not raised
for error in result.errors:
    print(f"Error: {error}")
```

| **Parameter** | **Description** |
| --- | --- |
| `files` | Sets the files to write.<br />**Required**<br />**Format:** absolute sandbox paths mapped to bytes |
| `atomic` | Writes through a temporary file in the destination directory, then renames it into place.<br />**Default:** `False`<br />**Only with:** a path outside a volume mount |

> **Notes:**
>
> - **Effects:** The request creates missing parent directories and replaces existing files at the paths.

### Upload large files

Upload large files to send files from local disk that are too large to hold in memory. A streamed upload reads the file in chunks and sends each chunk as it is read.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

def on_progress(sent: int, total: int | None) -> None:
    print(f"Uploaded {sent} of {total} bytes")

sandbox.fs.upload_file("large_dataset.csv", "/home/daytona/workspace/dataset.csv", on_progress=on_progress)  # [!code highlight] [!code word:fs.upload_file:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `local_path` | Sets the local file to upload.<br />**Required**<br />**Format:** a path to a regular file |
| `remote_path` | Sets the destination path in the sandbox.<br />**Required**<br />**Format:** an absolute path |
| `atomic` | Writes through a temporary file in the destination directory, then renames it into place.<br />**Default:** `False`<br />**Only with:** a path outside a volume mount |
| `cancel` | Stops the upload when the event is set.<br />**Format:** a threading.Event or an asyncio.Event |
| `on_progress` | Reports upload progress.<br />**Format:** a callback that takes the bytes sent so far and the total size in bytes |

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

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_text("/home/daytona/file1.txt", "Content of file 1")

content = sandbox.fs.read_bytes("/home/daytona/file1.txt")  # [!code highlight] [!code word:fs.read_bytes:1]
print(content.decode("utf-8"))
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file to download.<br />**Required**<br />**Format:** an absolute path to a regular file |
| `max_response_bytes` | Sets the largest response body the call accepts, in bytes.<br />**Default:** the client's cap, 1 GiB unless the client sets another<br />**Value:** `0` for no limit |

##### Download a text file

Download a text file to read its content as a string. Text is stored as bytes in a character encoding such as UTF-8, and decoding turns the bytes back into characters.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_text("/home/daytona/file1.txt", "Content of file 1")

content = sandbox.fs.read_text("/home/daytona/file1.txt")  # [!code highlight] [!code word:fs.read_text:1]
print(content)
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file to download.<br />**Required**<br />**Format:** an absolute path |
| `max_response_bytes` | Sets the largest response body the call accepts, in bytes.<br />**Default:** the client's cap, 1 GiB unless the client sets another<br />**Value:** `0` for no limit |

> **Notes:**
>
> - **Compatibility:** The call accepts only valid UTF-8 content, and keeps a leading byte-order mark.

### Download multiple files

Download multiple files to read several files from the sandbox in one request. A batch download returns all the files in one response, each with its path.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_many({
    "/home/daytona/data/file1.txt": b"Content of file 1",
    "/home/daytona/data/file2.txt": b"Content of file 2",
})

result = sandbox.fs.read_many(["/home/daytona/data/file1.txt", "/home/daytona/data/file2.txt"])  # [!code highlight] [!code word:fs.read_many:1]

for path, content in result.files.items():
    print(f"Downloaded {path} ({len(content)} bytes)")

# Partial success is reported in the result, not raised
for error in result.errors:
    print(f"Error downloading {error.path}: {error.message}")
```

| **Parameter** | **Description** |
| --- | --- |
| `paths` | Sets the files to download.<br />**Required**<br />**Format:** a list of absolute paths |
| `max_response_bytes` | Sets the largest response body the call accepts, in bytes.<br />**Default:** the client's cap, 1 GiB unless the client sets another<br />**Value:** `0` for no limit |

> **Notes:**
>
> - **Compatibility:** The request downloads regular files only, and a directory in the list rejects the whole request.
> - **Effects:** The call holds every downloaded file in memory before it returns. The result holds each path once, in `files` or in `errors`, under the path as you passed it.

### Download large files

Download large files to save files from the sandbox to local disk without holding them in memory. A streamed download writes the file to disk in chunks as the data arrives.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_text("/home/daytona/workspace/large-file.bin", "hello")

def on_progress(received: int, total: int | None) -> None:
    print(f"Downloaded {received} of {total} bytes")

sandbox.fs.download_file("/home/daytona/workspace/large-file.bin", "local_copy.bin", on_progress=on_progress)  # [!code highlight] [!code word:fs.download_file:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `remote_path` | Sets the file to download from the sandbox.<br />**Required**<br />**Format:** an absolute path |
| `local_path` | Sets the local destination.<br />**Required**<br />**Format:** a local file path, not a directory |
| `cancel` | Stops the download when the event is set.<br />**Format:** a threading.Event or an asyncio.Event |
| `on_progress` | Reports download progress.<br />**Format:** a callback that takes the bytes received so far and the total size in bytes, or None when the total is unknown |

> **Notes:**
>
> - **Effects:** A failed or cancelled download leaves an existing local file unchanged.

## Delete files

Delete files to remove files and directories from the sandbox. A deleted entry is gone from the file system, and a deleted directory takes everything in it along.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click **⋯** next to the file or directory
5. Click **Delete**

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_text("/home/daytona/workspace/file.txt", "hello")

sandbox.fs.remove("/home/daytona/workspace/file.txt")  # [!code highlight] [!code word:fs.remove:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file or directory to delete.<br />**Required**<br />**Format:** an absolute path |
| `recursive` | Deletes a directory and everything in it.<br />**Default:** `False` |

> **Notes:**
>
> - **Effects:** Deleting a symbolic link removes the link, not its target.

## File permissions

File permissions decide which users can access a file or directory and in which ways. Each entry belongs to an owner and a group, and its permission mode sets the access of each class of user.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_text("/home/daytona/workspace/file.txt", "hello")

sandbox.fs.chmod("/home/daytona/workspace/file.txt", mode="644")  # [!code highlight] [!code word:fs.chmod:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file or directory to change.<br />**Required**<br />**Format:** an absolute path |
| `group` | Sets the group.<br />**Format:** a numeric group ID or a group name |
| `mode` | Sets the permission mode.<br />**Format:** an octal string |
| `owner` | Sets the owner.<br />**Format:** a numeric user ID or a user name |
| `timeout` | Sets how many seconds the call can take.<br />**Default:** the client's request timeout<br />**Value:** `0` for no limit |

> **Notes:**
>
> - **Compatibility:** Set at least one of group, mode, or owner.
> - **Effects:** For a symbolic link, the request changes the target, not the link. The request changes only the named entry, not the contents of a directory.

## Search files by pattern

Search files by pattern to find files by name. A name pattern describes a set of file names in one expression, so one search finds every file that fits it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Files** tab
4. Click **Search files**
5. Enter the file name

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_text("/home/daytona/workspace/main.py", "print('hello')")

# Recursive; the pattern is matched against file names with * and ? wildcards
result = sandbox.fs.glob("/home/daytona/workspace", "*.py")  # [!code highlight] [!code word:fs.glob:1]
for file in result.items:
    print(file)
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

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_text("/home/daytona/workspace/src/app.py", "text-of-interest")
sandbox.fs.write_text("/home/daytona/workspace/file1.txt", "old_text")
sandbox.fs.write_text("/home/daytona/workspace/file2.txt", "old_text")

# Search for text in files; the pattern is a literal substring, not a regular expression.
# If a directory is given, the search is recursive.
results = sandbox.fs.grep("/home/daytona/workspace/src", "text-of-interest")  # [!code highlight] [!code word:fs.grep:1]
for match in results.items:
    print(f"{match.file}:{match.line}: {match.content}")

# Replace every occurrence of a literal substring in each listed file
result = sandbox.fs.replace(["/home/daytona/workspace/file1.txt", "/home/daytona/workspace/file2.txt"], "old_text", "new_text")  # [!code highlight] [!code word:fs.replace:1]

# Most per-file failures are reported in the result, not raised
for item in result.items:
    if not item.success:
        print(f"Failed to update {item.file}: {item.error}")
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the file or directory to search.<br />**Required**<br />**Format:** an absolute path |
| `pattern` | Sets the literal text to find or replace.<br />**Required** |
| `files` | Sets the files to rewrite.<br />**Required**<br />**Format:** a list of absolute file paths |
| `new_value` | Sets the replacement text.<br />**Required** |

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

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.write_text("/home/daytona/workspace/data/file.txt", "hello")

# Missing parent directories are created; an existing destination is rejected with ConflictError
sandbox.fs.move("/home/daytona/workspace/data/file.txt", "/home/daytona/workspace/archive/file.txt")  # [!code highlight] [!code word:fs.move:1]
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

```python
import time

from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.mkdir("/home/daytona/workspace/src")

handle = sandbox.fs.watch_dir(  # [!code highlight] [!code word:fs.watch_dir:1]
    "/home/daytona/workspace/src",  # [!code highlight]
    lambda event: print(f"{event.type}: {event.name}"),  # [!code highlight]
)  # [!code highlight]

sandbox.fs.write_text("/home/daytona/workspace/src/new.py", "print('hello')")

# Events arrive after the write returns; stop() drops events not yet delivered
time.sleep(1)
handle.stop()
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the directory to watch.<br />**Required**<br />**Format:** an absolute path |
| `on_event` | Receives each event.<br />**Required**<br />**Format:** a function or coroutine function that takes one event |
| `on_exit` | Runs once when the watch ends.<br />**Format:** a function or coroutine function that takes the error that ended the watch, or None after stop() |
| `on_overflow` | Runs when the watch drops events.<br />**Format:** a function or coroutine function without arguments |
| `recursive` | Watches subdirectories of the directory, including ones created later.<br />**Default:** `False` |

> **Notes:**
>
> - **Limits:** A sandbox runs at most 128 watches at a time. A watch covers at most 4096 directories.
> - **Recovery:** On an overflow, list the directory again, because the watch dropped events.

### Wait for the watch to end

Wait for the watch to end to keep a program running while events arrive. A wait holds the caller until the thing it waits for ends, and then reports how it ended.

```python
import threading

from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
sandbox.fs.mkdir("/home/daytona/workspace/src")

handle = sandbox.fs.watch_dir(
    "/home/daytona/workspace/src",
    lambda event: print(f"{event.type}: {event.name}"),
)

# Nothing ends a healthy watch on its own: stop it from another thread,
# or the stream ends when the sandbox stops or is deleted
threading.Timer(60, handle.stop).start()

# Blocks until the watch is stopped or the stream ends
error = handle.wait_for_exit()  # [!code highlight] [!code word:wait_for_exit:1]
if error is not None:
    print(f"Watch ended: {error}")
```

## Presigned URLs

Presigned URLs are URLs that carry their own authorization as a signature and an expiry time. Any HTTP client that has the URL can use it, without other credentials, until it expires or is revoked.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

# Download link, valid for 1 hour (default)
download_url = sandbox.fs.presigned_download_url("/home/daytona/workspace/report.pdf")  # [!code highlight] [!code word:fs.presigned_download_url:1]

# Upload link, valid for 1 hour (default)
upload_url = sandbox.fs.presigned_upload_url("/home/daytona/workspace/incoming/data.bin")  # [!code highlight] [!code word:fs.presigned_upload_url:1]

# Invalidate every outstanding presigned URL for this sandbox; old URLs can still work for up to 30 seconds
sandbox.rotate_signing_key()
```

| **Parameter** | **Description** |
| --- | --- |
| `path` | Sets the sandbox file that the URL downloads or uploads.<br />**Required**<br />**Format:** an absolute path |
| `expires_in_seconds` | Sets the lifetime of the URL in seconds.<br />**Default:** `3600`<br />**Minimum:** `1`<br />**Maximum:** `604800` |

> **Notes:**
>
> - **Effects:** A URL works only for its own path and method. Any client that holds it can use it any number of times until it expires or the signing key is rotated.

## Permissions

File system access runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:fs operation grants the toolbox file operations of a single sandbox, without an API key, but cannot sign presigned URLs or rotate the signing key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                                                                                |
| --------------------- | ----------------------------------------------------------------------------------------- |
| **`write:sandboxes`** | Every file system operation, including signing presigned URLs and rotating the signing key |
