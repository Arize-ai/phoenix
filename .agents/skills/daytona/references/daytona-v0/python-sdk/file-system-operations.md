

File system operations are available through the `fs` module of a sandbox. Each sandbox has its own isolated filesystem, and operations run through the Daytona API, so your application manages files in a sandbox directly, without executing shell commands inside it.

The `fs` module covers listing directories, reading file metadata, creating directories, uploading and downloading files, setting permissions, searching file contents, and moving, renaming, or deleting files. Uploads and downloads can stream to and from local paths, so large files transfer without being loaded into memory.

## Basic operations

Daytona provides methods to interact with the file system in sandboxes. You can perform various operations like listing files, creating directories, reading and writing files, and more.

File operations assume you are operating in the sandbox user's home directory (e.g. `workspace` implies `/home/[username]/workspace`). Use a leading `/` when providing absolute paths.

### List files and directories

List files and directories in a sandbox by providing the path to the directory.

```python
# List files in a directory
files = sandbox.fs.list_files("workspace")

for file in files:
    print(f"Name: {file.name}")
    print(f"Is directory: {file.is_dir}")
    print(f"Size: {file.size}")
    print(f"Modified: {file.mod_time}")
```

### Get directory or file information

Get directory or file information by providing the path to the directory or file.

```python
# Get file metadata
info = sandbox.fs.get_file_info("workspace/data/file.txt")
print(f"Size: {info.size} bytes")
print(f"Modified: {info.mod_time}")
print(f"Mode: {info.mode}")

# Check if path is a directory
info = sandbox.fs.get_file_info("workspace/data")
if info.is_dir:
    print("Path is a directory")
```

### Create directories

Create a directory by providing the path and permissions to set on the directory.

```python
# Create with specific permissions
sandbox.fs.create_folder("workspace/new-dir", "755")
```

### Upload files

Daytona provides methods to upload a single or multiple files in sandboxes.

Do not upload raw third-party API keys in `.env`, JSON configuration, or credential files. File permissions do not hide values from code running as the same sandbox user.

For credentials sent in HTTPS headers, [provision a named Secret with exact allowed hosts](./secrets.md#create-a-secret), then mount its name when [creating the sandbox](./sandboxes.md#environment-variables). Provisioning requires `manage:secrets`; mounting an existing name requires `write:sandboxes`, not `manage:secrets`. Ordinary configuration can remain in files or environment variables. Secrets do not substitute credentials in native database connections or local signing; see [supported uses](./secrets.md#choose-secrets-or-configuration).

#### Upload a single file

Upload a single file by providing the content to upload and the path to the file to upload it to.

```python
# Upload from memory (small files)
content = b"Hello, World!"
sandbox.fs.upload_file(content, "remote_file.txt")

# Upload from a local file path (streams large files)
sandbox.fs.upload_file("local_file.txt", "remote_file.txt")
```

#### Upload multiple files

Upload multiple files by providing the content to upload and their destination paths.

```python
from daytona.v0 import FileUpload

# Upload multiple files at once
files_to_upload = []

with open("file1.txt", "rb") as f1:
    files_to_upload.append(FileUpload(
        source=f1.read(),
        destination="data/file1.txt",
    ))

with open("file2.txt", "rb") as f2:
    files_to_upload.append(FileUpload(
        source=f2.read(),
        destination="data/file2.txt",
    ))

with open("settings.json", "rb") as f3:
    files_to_upload.append(FileUpload(
        source=f3.read(),
        destination="config/settings.json",
    ))

sandbox.fs.upload_files(files_to_upload)
```

#### Stream uploads

For large files, use streaming upload methods to avoid loading the entire file into memory.

```python
with open("large_dataset.csv", "rb") as f:
    sandbox.fs.upload_file_stream(f, "workspace/dataset.csv")
```

### Download files

Daytona provides methods to download files from sandboxes.

#### Download a single file

Download a single file by providing the path to the file to download.

```python
from daytona.v0 import DaytonaNotFoundError

try:
    content = sandbox.fs.download_file("file1.txt")
except DaytonaNotFoundError as error:
    print(f"Missing file: {error}")
else:
    with open("local_file.txt", "wb") as f:
        f.write(content)

    print(content.decode("utf-8"))

# Stream a large file to disk without loading it into memory
sandbox.fs.download_file("workspace/large-file.bin", "local_copy.bin")
```

#### Download multiple files

Download multiple files by providing the paths to the files to download.

```python
from daytona.v0 import FileDownloadRequest

# Download multiple files at once
files_to_download = [
    FileDownloadRequest(source="data/file1.txt"), # No destination - download to memory
    FileDownloadRequest(source="data/file2.txt", destination="local_file2.txt"), # Download to local file
]

results = sandbox.fs.download_files(files_to_download)

for result in results:
    if result.error:
        print(f"Error downloading {result.source}: {result.error}")
        if result.error_details:
            print(
                f"  status={result.error_details.status_code} "
                f"code={result.error_details.error_code}"
            )
    elif isinstance(result.result, bytes):
        print(f"Downloaded {result.source} to memory ({len(result.result)} bytes)")
    elif result.result:
        print(f"Downloaded {result.source} to {result.result}")
```

#### Stream downloads

For large files, use streaming download methods to avoid loading the entire file into memory.

```python
with open("local_copy.bin", "wb") as f:
    for chunk in sandbox.fs.download_file_stream("workspace/large-file.bin"):
        f.write(chunk)
```

### Delete files

Delete a file or directory by providing the path to the file or directory to delete.

Pass `recursive: true` to delete a directory recursively.

```python
sandbox.fs.delete_file("workspace/file.txt")

# Delete a directory recursively
sandbox.fs.delete_file("workspace/old_dir", recursive=True)
```

### Pre-signed file URLs

Daytona provides pre-signed URLs for downloading and uploading a single file without sending authentication headers. Use a pre-signed URL to give a browser, a script, or another service access to one file path in a sandbox without sharing an API key.

A pre-signed URL is valid for 3600 seconds (1 hour) by default. A value of zero or less creates a URL that does not expire. The sandbox must be running when the URL is used.

#### Create a download URL

Create a pre-signed URL for downloading a file by providing the path to the file. The URL stays valid across sandbox restarts until it expires.

```python
# Valid for 1 hour (default)
url = sandbox.download_url("workspace/report.pdf")

# Valid for 10 minutes
url = sandbox.download_url("workspace/report.pdf", ttl_seconds=600)
```

Download the file with any HTTP client:

```bash
curl "$url" --output report.pdf
```

#### Create an upload URL

Create a pre-signed URL for uploading a file by providing the destination path in the sandbox.

```python
# Valid for 1 hour (default)
url = sandbox.upload_url("workspace/data.bin")

# Valid for 10 minutes
url = sandbox.upload_url("workspace/data.bin", ttl_seconds=600)
```

Upload the file by sending a `POST` request with the file as `multipart/form-data`:

```bash
curl "$url" \
  --request POST \
  --form 'file=@data.bin'
```

#### Rotate the signing key

Rotate the signing key of a sandbox to invalidate all pre-signed URLs created before the rotation. Each SDK client caches the signing key for up to 15 seconds, so a client that did not rotate the key can create URLs that are rejected until its cache refreshes.

```python
sandbox.rotate_signing_key()
```

## Advanced operations

Daytona provides advanced file system operations such as file permissions, search by file name, content search and replace, and move files.

### File permissions

Set file permissions, ownership, and group for a file or directory by providing the path to the file or directory and the permissions to set.

```python
# Set file permissions
sandbox.fs.set_file_permissions("workspace/file.txt", "644")

# Get file permissions
file_info = sandbox.fs.get_file_info("workspace/file.txt")
print(f"Permissions: {file_info.permissions}")
```

### Search files by pattern

Search for files and directories by name using glob patterns (for example `*.py`). This is distinct from `find_files` / `findFiles`, which searches file contents.

```python
result = sandbox.fs.search_files("workspace", "*.py")
for file in result.files:
    print(file)
```

### Find and replace text in files

Find and replace text in files by providing the path to the directory to search in and the pattern to search for.

```python
# Search for text in files by providing the path to the directory to search in and the pattern to search for
results = sandbox.fs.find_files(
    path="workspace/src",
    pattern="text-of-interest"
)
for match in results:
    print(f"Absolute file path: {match.file}")
    print(f"Line number: {match.line}")
    print(f"Line content: {match.content}")
    print("\n")

# Replace text in files
sandbox.fs.replace_in_files(
    files=["workspace/file1.txt", "workspace/file2.txt"],
    pattern="old_text",
    new_value="new_text"
)
```

### Move or rename directory or file

Move or rename a directory or file by providing the path to the file or directory (source) and the new path to the file or directory (destination).

```python
# Rename a file
sandbox.fs.move_files(
    "workspace/data/old_name.txt",
    "workspace/data/new_name.txt"
)

# Move a file to a different directory
sandbox.fs.move_files(
    "workspace/data/file.txt",
    "workspace/archive/file.txt"
)

# Move a directory
sandbox.fs.move_files(
    "workspace/old_dir",
    "workspace/new_dir"
)
```
