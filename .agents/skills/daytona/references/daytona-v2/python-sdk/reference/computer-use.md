# ComputerUse (Python SDK reference)

## Contents

- [ComputerUseService](#computeruseservice)
- [AsyncComputerUseService](#asynccomputeruseservice)
- [A11yService](#a11yservice)
- [AsyncA11yService](#asynca11yservice)
- [AddonProcessesService](#addonprocessesservice)
- [AsyncAddonProcessesService](#asyncaddonprocessesservice)
- [DisplayService](#displayservice)
- [AsyncDisplayService](#asyncdisplayservice)
- [KeyboardService](#keyboardservice)
- [AsyncKeyboardService](#asynckeyboardservice)
- [MouseService](#mouseservice)
- [AsyncMouseService](#asyncmouseservice)
- [RecordingService](#recordingservice)
- [AsyncRecordingService](#asyncrecordingservice)
- [ScreenService](#screenservice)
- [AsyncScreenService](#asyncscreenservice)
- [ComputerUseDesktopFailure](#computerusedesktopfailure)
- [ComputerUseNotStartedStatus](#computerusenotstartedstatus)
- [ComputerUseStartingStatus](#computerusestartingstatus)
- [ComputerUseReadyStatus](#computerusereadystatus)
- [ComputerUseFailedStatus](#computerusefailedstatus)
- [ComputerUseUnknownStatus](#computeruseunknownstatus)
- [ComputerUseRestartResponse](#computeruserestartresponse)
- [ComputerUseProcessStatus](#computeruseprocessstatus)
- [ComputerUseProcessRunningStatus](#computeruseprocessrunningstatus)
- [ComputerUsePoint](#computerusepoint)
- [ComputerUseRegion](#computeruseregion)
- [ComputerUseDisplay](#computerusedisplay)
- [ComputerUseWindow](#computerusewindow)
- [ComputerUseAccessibilityBounds](#computeruseaccessibilitybounds)
- [ComputerUseAccessibilityNode](#computeruseaccessibilitynode)
- [ComputerUseRecording](#computeruserecording)
- [ComputerUseResolution](#computeruseresolution)
- [ComputerUseMouseButton](#computerusemousebutton)
- [ComputerUseScrollDirection](#computerusescrolldirection)
- [ComputerUseScreenshotFormat](#computerusescreenshotformat)
- [ComputerUseKeyboardModifier](#computerusekeyboardmodifier)
- [ComputerUseA11yScope](#computerusea11yscope)
- [ComputerUseA11yNameMatch](#computerusea11ynamematch)
- [ComputerUseActivityStatus](#computeruseactivitystatus)
- [ComputerUseDesktopState](#computerusedesktopstate)
- [ComputerUseDesktopEnvironment](#computerusedesktopenvironment)
- [ComputerUseDesktopFailureCode](#computerusedesktopfailurecode)
- [ComputerUseStatusResponse](#computerusestatusresponse)
- [ComputerUseLifecycleResponse](#computeruselifecycleresponse)
- [ComputerUseProcessRestartResponse](#computeruseprocessrestartresponse)
- [ComputerUseProcessLogsResponse](#computeruseprocesslogsresponse)
- [ComputerUseProcessErrorsResponse](#computeruseprocesserrorsresponse)
- [ComputerUseScreenshotResponse](#computerusescreenshotresponse)
- [ComputerUseScrollResponse](#computerusescrollresponse)
- [ComputerUseDisplayInfoResponse](#computerusedisplayinforesponse)
- [ComputerUseDisplayWindowsResponse](#computerusedisplaywindowsresponse)
- [ComputerUseA11yTreeResponse](#computerusea11ytreeresponse)
- [ComputerUseA11yFindResponse](#computerusea11yfindresponse)
- [ComputerUseRecordingsResponse](#computeruserecordingsresponse)

## ComputerUseService

```python
class ComputerUseService()
```

Synchronous ComputerUseService.

#### ComputerUseService.\_\_init\_\_

```python
def __init__() -> None
```

#### ComputerUseService.service

```python
@property
def service() -> AddonProcessesService
```

#### ComputerUseService.mouse

```python
@property
def mouse() -> MouseService
```

#### ComputerUseService.keyboard

```python
@property
def keyboard() -> KeyboardService
```

#### ComputerUseService.screen

```python
@property
def screen() -> ScreenService
```

#### ComputerUseService.display

```python
@property
def display() -> DisplayService
```

#### ComputerUseService.a11y

```python
@property
def a11y() -> A11yService
```

#### ComputerUseService.recording

```python
@property
def recording() -> RecordingService
```

#### ComputerUseService.restart

```python
def restart(*,
            resolution: ComputerUseResolution | None = None,
            environment: Literal['xfce', 'gnome'] | None = None) -> ComputerUseRestartResponse
```

Restart the desktop and return once it is ready.

`resolution` and `environment` work as in `start` and are kept for
later starts; an omitted setting keeps the current selection. Use this to
change a running desktop's settings. A concurrent restart with different
settings raises `ConflictError`. With either setting, the SDK confirms
it with one status read, as `start` does.

#### ComputerUseService.start

```python
def start(*,
          resolution: ComputerUseResolution | None = None,
          environment: Literal['xfce', 'gnome'] | None = None) -> ComputerUseLifecycleResponse
```

Start the desktop.

`resolution` selects its size (1024x768, 1280x720 or 1920x1080) and
`environment` its Linux desktop environment (`xfce` or `gnome`);
both are kept for later starts and restarts. An omitted setting reuses
the last selection, or 1280x720 (1024x768 on Windows) and xfce if none
was made. GNOME needs a system layer with GNOME (otherwise
`UnsupportedOperationError`), at least 4 vCPUs and 8192 MiB
(otherwise `BadRequestError`) and a successful preflight. Starting a
running desktop with different settings raises `ConflictError`; call
`restart` instead. macOS refuses both settings and Windows refuses
`environment`, with `UnsupportedOperationError`, as does a Windows
console that cannot change its resolution.

With either setting, the SDK then reads the status once and raises
`UnsupportedOperationError` when the desktop does not run the
requested settings, since a guest that predates resolution selection
accepts the request and ignores it. A status without a resolution is
checked against the first display, and one without an environment
means xfce, the only environment of guests that predate the selection.
A guest with resolution selection but not environment selection refuses
`environment` with `UnprocessableEntityError`. If the read fails,
its error is raised although the start took effect; starting again with
the same settings changes nothing.

#### ComputerUseService.status

```python
def status() -> ComputerUseStatusResponse
```

Read the desktop state and its settings.

`resolution` and, on Linux, `environment` are the running desktop's
settings, otherwise the ones the next start uses. `resolution` is
absent on macOS, and on Windows until the console is known to support
resolution changes; `environment` on Windows and macOS; and both from
guests that predate them. An environment this SDK does not know reads
as `"unknown"`, with the reported value in `raw_environment`.

#### ComputerUseService.stop

```python
def stop() -> ComputerUseLifecycleResponse
```

## AsyncComputerUseService

```python
class AsyncComputerUseService()
```

#### AsyncComputerUseService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncComputerUseService.status

```python
async def status() -> ComputerUseStatusResponse
```

Read the desktop state and its settings.

`resolution` and, on Linux, `environment` are the running desktop's
settings, otherwise the ones the next start uses. `resolution` is
absent on macOS, and on Windows until the console is known to support
resolution changes; `environment` on Windows and macOS; and both from
guests that predate them. An environment this SDK does not know reads
as `"unknown"`, with the reported value in `raw_environment`.

#### AsyncComputerUseService.start

```python
async def start(*,
                resolution: ComputerUseResolution | None = None,
                environment: Literal['xfce', 'gnome'] | None = None) -> ComputerUseLifecycleResponse
```

Start the desktop.

`resolution` selects its size (1024x768, 1280x720 or 1920x1080) and
`environment` its Linux desktop environment (`xfce` or `gnome`);
both are kept for later starts and restarts. An omitted setting reuses
the last selection, or 1280x720 (1024x768 on Windows) and xfce if none
was made. GNOME needs a system layer with GNOME (otherwise
`UnsupportedOperationError`), at least 4 vCPUs and 8192 MiB
(otherwise `BadRequestError`) and a successful preflight. Starting a
running desktop with different settings raises `ConflictError`; call
`restart` instead. macOS refuses both settings and Windows refuses
`environment`, with `UnsupportedOperationError`, as does a Windows
console that cannot change its resolution.

With either setting, the SDK then reads the status once and raises
`UnsupportedOperationError` when the desktop does not run the
requested settings, since a guest that predates resolution selection
accepts the request and ignores it. A status without a resolution is
checked against the first display, and one without an environment
means xfce, the only environment of guests that predate the selection.
A guest with resolution selection but not environment selection refuses
`environment` with `UnprocessableEntityError`. If the read fails,
its error is raised although the start took effect; starting again with
the same settings changes nothing.

#### AsyncComputerUseService.stop

```python
async def stop() -> ComputerUseLifecycleResponse
```

#### AsyncComputerUseService.restart

```python
async def restart(*,
                  resolution: ComputerUseResolution | None = None,
                  environment: Literal['xfce', 'gnome'] | None = None) -> ComputerUseRestartResponse
```

Restart the desktop and return once it is ready.

`resolution` and `environment` work as in `start` and are kept for
later starts; an omitted setting keeps the current selection. Use this to
change a running desktop's settings. A concurrent restart with different
settings raises `ConflictError`. With either setting, the SDK confirms
it with one status read, as `start` does.

## A11yService

```python
class A11yService()
```

Synchronous A11yService.

#### A11yService.\_\_init\_\_

```python
def __init__() -> None
```

#### A11yService.find

```python
def find(*,
         scope: ComputerUseA11yScope,
         pid: int | None = None,
         role: str | None = None,
         name: str | None = None,
         name_match: ComputerUseA11yNameMatch | None = None,
         states: Sequence[str] | None = None,
         limit: int | None = None) -> ComputerUseA11yFindResponse
```

#### A11yService.focus

```python
def focus(*, id: str) -> None
```

#### A11yService.invoke

```python
def invoke(*, id: str, action: str | None = None) -> None
```

#### A11yService.set\_value

```python
def set_value(*, id: str, value: str) -> None
```

#### A11yService.tree

```python
def tree(*,
         scope: ComputerUseA11yScope,
         pid: int | None = None,
         max_depth: int | None = None) -> ComputerUseA11yTreeResponse
```

Read the accessibility tree, at most 256 levels below the root.

`max_depth` is how many levels below the root to return: an integer
from 0 to 256 (the SDK's cap), default 256. A deeper UI comes back cut
at that depth with `truncated` set; `-1` (unbounded) is refused.

## AsyncA11yService

```python
class AsyncA11yService()
```

#### AsyncA11yService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncA11yService.tree

```python
async def tree(*,
               scope: ComputerUseA11yScope,
               pid: int | None = None,
               max_depth: int | None = None) -> ComputerUseA11yTreeResponse
```

Read the accessibility tree, at most 256 levels below the root.

`max_depth` is how many levels below the root to return: an integer
from 0 to 256 (the SDK's cap), default 256. A deeper UI comes back cut
at that depth with `truncated` set; `-1` (unbounded) is refused.

#### AsyncA11yService.find

```python
async def find(*,
               scope: ComputerUseA11yScope,
               pid: int | None = None,
               role: str | None = None,
               name: str | None = None,
               name_match: ComputerUseA11yNameMatch | None = None,
               states: Sequence[str] | None = None,
               limit: int | None = None) -> ComputerUseA11yFindResponse
```

#### AsyncA11yService.focus

```python
async def focus(*, id: str) -> None
```

#### AsyncA11yService.invoke

```python
async def invoke(*, id: str, action: str | None = None) -> None
```

#### AsyncA11yService.set\_value

```python
async def set_value(*, id: str, value: str) -> None
```

## AddonProcessesService

```python
class AddonProcessesService()
```

Synchronous AddonProcessesService.

#### AddonProcessesService.\_\_init\_\_

```python
def __init__() -> None
```

#### AddonProcessesService.errors

```python
def errors(name: str, /) -> ComputerUseProcessErrorsResponse
```

#### AddonProcessesService.logs

```python
def logs(name: str, /) -> ComputerUseProcessLogsResponse
```

#### AddonProcessesService.restart

```python
def restart(name: str, /) -> ComputerUseProcessRestartResponse
```

#### AddonProcessesService.status

```python
@overload
def status() -> dict[str, ComputerUseProcessStatus]
```

#### AddonProcessesService.status

```python
@overload
def status(name: str, /) -> ComputerUseProcessRunningStatus
```

## AsyncAddonProcessesService

```python
class AsyncAddonProcessesService()
```

#### AsyncAddonProcessesService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncAddonProcessesService.status

```python
@overload
async def status() -> dict[str, ComputerUseProcessStatus]
```

#### AsyncAddonProcessesService.status

```python
@overload
async def status(name: str, /) -> ComputerUseProcessRunningStatus
```

#### AsyncAddonProcessesService.restart

```python
async def restart(name: str, /) -> ComputerUseProcessRestartResponse
```

#### AsyncAddonProcessesService.logs

```python
async def logs(name: str, /) -> ComputerUseProcessLogsResponse
```

#### AsyncAddonProcessesService.errors

```python
async def errors(name: str, /) -> ComputerUseProcessErrorsResponse
```

## DisplayService

```python
class DisplayService()
```

Synchronous DisplayService.

#### DisplayService.\_\_init\_\_

```python
def __init__() -> None
```

#### DisplayService.info

```python
def info() -> ComputerUseDisplayInfoResponse
```

#### DisplayService.windows

```python
def windows() -> ComputerUseDisplayWindowsResponse
```

## AsyncDisplayService

```python
class AsyncDisplayService()
```

#### AsyncDisplayService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncDisplayService.info

```python
async def info() -> ComputerUseDisplayInfoResponse
```

#### AsyncDisplayService.windows

```python
async def windows() -> ComputerUseDisplayWindowsResponse
```

## KeyboardService

```python
class KeyboardService()
```

Synchronous KeyboardService.

#### KeyboardService.\_\_init\_\_

```python
def __init__() -> None
```

#### KeyboardService.down

```python
def down(*, key: str) -> None
```

Press `key` (a modifier included) and hold it until `up`, or until the
desktop stops or restarts. Pressing a key that is already held does nothing.

#### KeyboardService.hotkey

```python
def hotkey(*, keys: str) -> None
```

#### KeyboardService.key

```python
def key(*,
        key: str,
        modifiers: Sequence[ComputerUseKeyboardModifier] | None = None) -> None
```

#### KeyboardService.type

```python
def type(*, text: str, delay: float | None = None) -> None
```

Type `text`; `delay` is the pause between key presses in seconds.

#### KeyboardService.up

```python
def up(*, key: str) -> None
```

Release a `key` held by `down`; releasing one that is not held does nothing.

## AsyncKeyboardService

```python
class AsyncKeyboardService()
```

#### AsyncKeyboardService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncKeyboardService.type

```python
async def type(*, text: str, delay: float | None = None) -> None
```

Type `text`; `delay` is the pause between key presses in seconds.

#### AsyncKeyboardService.key

```python
async def key(*,
              key: str,
              modifiers: Sequence[ComputerUseKeyboardModifier] | None = None) -> None
```

#### AsyncKeyboardService.down

```python
async def down(*, key: str) -> None
```

Press `key` (a modifier included) and hold it until `up`, or until the
desktop stops or restarts. Pressing a key that is already held does nothing.

#### AsyncKeyboardService.up

```python
async def up(*, key: str) -> None
```

Release a `key` held by `down`; releasing one that is not held does nothing.

#### AsyncKeyboardService.hotkey

```python
async def hotkey(*, keys: str) -> None
```

## MouseService

```python
class MouseService()
```

Synchronous MouseService.

#### MouseService.\_\_init\_\_

```python
def __init__() -> None
```

#### MouseService.click

```python
def click(*,
          x: int,
          y: int,
          button: ComputerUseMouseButton | None = None,
          double: bool | None = None,
          clicks: int | None = None,
          modifiers: Sequence[ComputerUseKeyboardModifier] | None = None) -> ComputerUsePoint
```

Click at `x`, `y`.

`clicks` (1 to 10) wins over `double`; `modifiers` are held for the
clicks and released afterwards, except one already held by `keyboard.down()`.

#### MouseService.down

```python
def down(*,
         x: int | None = None,
         y: int | None = None,
         button: ComputerUseMouseButton | None = None) -> ComputerUsePoint
```

Press `button` and hold it until `up`, or until the desktop stops or restarts.

With `x` and `y` (both or neither), the pointer moves there first. Pressing a
button that is already held does nothing.

#### MouseService.drag

```python
def drag(*,
         start_x: int,
         start_y: int,
         end_x: int,
         end_y: int,
         button: ComputerUseMouseButton | None = None,
         modifiers: Sequence[ComputerUseKeyboardModifier] | None = None) -> ComputerUsePoint
```

Drag from the start point to the end point; `modifiers` are held for the drag
and released afterwards, except one already held by `keyboard.down()`.

#### MouseService.move

```python
def move(*, x: int, y: int) -> ComputerUsePoint
```

#### MouseService.position

```python
def position() -> ComputerUsePoint
```

#### MouseService.scroll

```python
def scroll(*,
           x: int,
           y: int,
           direction: ComputerUseScrollDirection,
           amount: int | None = None,
           modifiers: Sequence[ComputerUseKeyboardModifier] | None = None) -> ComputerUseScrollResponse
```

Scroll at `x`, `y`: `up` / `down`, or `left` / `right` horizontally.

`modifiers` are held for the scroll and released afterwards, except one already
held by `keyboard.down()`.

#### MouseService.up

```python
def up(*,
       x: int | None = None,
       y: int | None = None,
       button: ComputerUseMouseButton | None = None) -> ComputerUsePoint
```

Release a `button` held by `down`; releasing one that is not held does nothing.

With `x` and `y` (both or neither), the pointer moves there first.

## AsyncMouseService

```python
class AsyncMouseService()
```

#### AsyncMouseService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncMouseService.position

```python
async def position() -> ComputerUsePoint
```

#### AsyncMouseService.move

```python
async def move(*, x: int, y: int) -> ComputerUsePoint
```

#### AsyncMouseService.click

```python
async def click(*,
                x: int,
                y: int,
                button: ComputerUseMouseButton | None = None,
                double: bool | None = None,
                clicks: int | None = None,
                modifiers: Sequence[ComputerUseKeyboardModifier] | None = None) -> ComputerUsePoint
```

Click at `x`, `y`.

`clicks` (1 to 10) wins over `double`; `modifiers` are held for the
clicks and released afterwards, except one already held by `keyboard.down()`.

#### AsyncMouseService.down

```python
async def down(*,
               x: int | None = None,
               y: int | None = None,
               button: ComputerUseMouseButton | None = None) -> ComputerUsePoint
```

Press `button` and hold it until `up`, or until the desktop stops or restarts.

With `x` and `y` (both or neither), the pointer moves there first. Pressing a
button that is already held does nothing.

#### AsyncMouseService.up

```python
async def up(*,
             x: int | None = None,
             y: int | None = None,
             button: ComputerUseMouseButton | None = None) -> ComputerUsePoint
```

Release a `button` held by `down`; releasing one that is not held does nothing.

With `x` and `y` (both or neither), the pointer moves there first.

#### AsyncMouseService.drag

```python
async def drag(*,
               start_x: int,
               start_y: int,
               end_x: int,
               end_y: int,
               button: ComputerUseMouseButton | None = None,
               modifiers: Sequence[ComputerUseKeyboardModifier] | None = None) -> ComputerUsePoint
```

Drag from the start point to the end point; `modifiers` are held for the drag
and released afterwards, except one already held by `keyboard.down()`.

#### AsyncMouseService.scroll

```python
async def scroll(*,
                 x: int,
                 y: int,
                 direction: ComputerUseScrollDirection,
                 amount: int | None = None,
                 modifiers: Sequence[ComputerUseKeyboardModifier] | None = None) -> ComputerUseScrollResponse
```

Scroll at `x`, `y`: `up` / `down`, or `left` / `right` horizontally.

`modifiers` are held for the scroll and released afterwards, except one already
held by `keyboard.down()`.

## RecordingService

```python
class RecordingService()
```

Synchronous RecordingService.

#### RecordingService.\_\_init\_\_

```python
def __init__() -> None
```

#### RecordingService.delete

```python
def delete(id: str, /) -> None
```

#### RecordingService.download

```python
def download(id: str, /, *, max_response_bytes: Optional[int] = None) -> bytes
```

Download a recording, holding the whole file in memory.

No total deadline (it fails only when no bytes move for the client's
`request_timeout`; with a `request_timeout` of `0`, nothing
bounds it). `max_response_bytes` replaces the client's cap
on the body for this call (`None` keeps the client's cap, `0` means
no limit, and any other value (negative, fractional, boolean, string,
above 2**53 - 1) is a `BadRequestError`); a larger recording raises
`PayloadTooLargeError` before it is read in full. For a large
recording, or one from a sandbox you do not trust, download its
`file_path` with `sandbox.fs.download_file()`, which streams to disk
with progress and cancellation.

#### RecordingService.get

```python
def get(id: str, /) -> ComputerUseRecording
```

Read one recording, a live one included.

While `end_time` is unset the recording is live, and its `status`
is `recording`, `stopping`, `duration_limit_reached` or
`size_limit_reached` (a limit was hit and the file is still being
finalized), so do not use its file yet. A recording whose capture
failed is still returned, with `status` `failed`; check a final
recording's `status` as described on `stop()` before using its
file.

#### RecordingService.list

```python
def list() -> ComputerUseRecordingsResponse
```

List the live and retained recordings (one response, not paginated).

Failed recordings stay in the list with `status` `failed`. A
recording without `end_time` is still live, whatever its `status`
(`duration_limit_reached` and `size_limit_reached` are also
reported while a limit-ended recording is being finalized); check a
final recording's `status` as described on `stop()`.

#### RecordingService.start

```python
def start(*, label: str | None = None) -> ComputerUseRecording
```

Start recording the desktop and return the new recording (`status` `recording`).

Raises `DesktopNotReadyError` (409, `DESKTOP_NOT_READY`) while the
desktop is not ready, `AddonUnavailableError` (503,
`ADDON_UNAVAILABLE`) when the sandbox cannot record, and
`BadRequestError` when the recording limits are reached. A recording
whose capture fails after it started is reported with `status`
`failed` by `stop()`, `get()` and `list()`.

#### RecordingService.stop

```python
def stop(*, id: str) -> ComputerUseRecording
```

Stop a recording and return its final metadata (`end_time` set).

A successful return does not mean the file is usable: check
`status` first. A recording is final once `end_time` is set, and
only a final `completed`, `duration_limit_reached` or
`size_limit_reached` recording has a usable file at `file_path`.
`failed` (the capture ended on its own or produced no usable output)
has none, and `interrupted` (the encoder had to be killed) may leave
a partial or unplayable file. The vocabulary is open: treat any other
value as not usable.

Example::

    rec = sandbox.computer_use.recording.start(label="demo")
    # ... drive the desktop ...
    rec = sandbox.computer_use.recording.stop(id=rec.id)
    if rec.status in ("completed", "duration_limit_reached", "size_limit_reached"):
        data = sandbox.computer_use.recording.download(rec.id)
    else:
        print(f"recording \{rec.id\} ended \{rec.status\}")

## AsyncRecordingService

```python
class AsyncRecordingService()
```

#### AsyncRecordingService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncRecordingService.start

```python
async def start(*, label: str | None = None) -> ComputerUseRecording
```

Start recording the desktop and return the new recording (`status` `recording`).

Raises `DesktopNotReadyError` (409, `DESKTOP_NOT_READY`) while the
desktop is not ready, `AddonUnavailableError` (503,
`ADDON_UNAVAILABLE`) when the sandbox cannot record, and
`BadRequestError` when the recording limits are reached. A recording
whose capture fails after it started is reported with `status`
`failed` by `stop()`, `get()` and `list()`.

#### AsyncRecordingService.stop

```python
async def stop(*, id: str) -> ComputerUseRecording
```

Stop a recording and return its final metadata (`end_time` set).

A successful return does not mean the file is usable: check
`status` first. A recording is final once `end_time` is set, and
only a final `completed`, `duration_limit_reached` or
`size_limit_reached` recording has a usable file at `file_path`.
`failed` (the capture ended on its own or produced no usable output)
has none, and `interrupted` (the encoder had to be killed) may leave
a partial or unplayable file. The vocabulary is open: treat any other
value as not usable.

Example::

    rec = await sandbox.computer_use.recording.start(label="demo")
    # ... drive the desktop ...
    rec = await sandbox.computer_use.recording.stop(id=rec.id)
    if rec.status in ("completed", "duration_limit_reached", "size_limit_reached"):
        data = await sandbox.computer_use.recording.download(rec.id)
    else:
        print(f"recording \{rec.id\} ended \{rec.status\}")

#### AsyncRecordingService.list

```python
async def list() -> ComputerUseRecordingsResponse
```

List the live and retained recordings (one response, not paginated).

Failed recordings stay in the list with `status` `failed`. A
recording without `end_time` is still live, whatever its `status`
(`duration_limit_reached` and `size_limit_reached` are also
reported while a limit-ended recording is being finalized); check a
final recording's `status` as described on `stop()`.

#### AsyncRecordingService.get

```python
async def get(id: str, /) -> ComputerUseRecording
```

Read one recording, a live one included.

While `end_time` is unset the recording is live, and its `status`
is `recording`, `stopping`, `duration_limit_reached` or
`size_limit_reached` (a limit was hit and the file is still being
finalized), so do not use its file yet. A recording whose capture
failed is still returned, with `status` `failed`; check a final
recording's `status` as described on `stop()` before using its
file.

#### AsyncRecordingService.download

```python
async def download(id: str, /, *, max_response_bytes: Optional[int] = None) -> bytes
```

Download a recording, holding the whole file in memory.

No total deadline (it fails only when no bytes move for the client's
`request_timeout`; with a `request_timeout` of `0`, nothing
bounds it). `max_response_bytes` replaces the client's cap
on the body for this call (`None` keeps the client's cap, `0` means
no limit, and any other value (negative, fractional, boolean, string,
above 2**53 - 1) is a `BadRequestError`); a larger recording raises
`PayloadTooLargeError` before it is read in full. For a large
recording, or one from a sandbox you do not trust, download its
`file_path` with `sandbox.fs.download_file()`, which streams to disk
with progress and cancellation.

#### AsyncRecordingService.delete

```python
async def delete(id: str, /) -> None
```

## ScreenService

```python
class ScreenService()
```

Synchronous ScreenService.

#### ScreenService.\_\_init\_\_

```python
def __init__() -> None
```

#### ScreenService.screenshot

```python
def screenshot(*,
               region: ComputerUseRegion | None = None,
               format: ComputerUseScreenshotFormat | None = None,
               quality: int | None = None,
               scale: float | None = None,
               show_cursor: bool | None = None) -> ComputerUseScreenshotResponse
```

Capture the screen, or `region` of it.

Setting any of `format`, `quality` or `scale` returns a compressed image.

## AsyncScreenService

```python
class AsyncScreenService()
```

#### AsyncScreenService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncScreenService.screenshot

```python
async def screenshot(*,
                     region: ComputerUseRegion | None = None,
                     format: ComputerUseScreenshotFormat | None = None,
                     quality: int | None = None,
                     scale: float | None = None,
                     show_cursor: bool | None = None) -> ComputerUseScreenshotResponse
```

Capture the screen, or `region` of it.

Setting any of `format`, `quality` or `scale` returns a compressed image.

## ComputerUseDesktopFailure

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseDesktopFailure()
```

**Attributes**:

- `code` _ComputerUseDesktopFailureCode_
- `raw_code` _str_
- `message` _str_
- `extra_fields` _Optional\[Dict\[str, JsonValue\]\] = None_

## ComputerUseNotStartedStatus

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseNotStartedStatus()
```

**Attributes**:

- `status` _Literal\['inactive'\] = 'inactive'_
- `desktop` _Literal\['not_started'\] = 'not_started'_
- `cause` _None = None_
- `resolution` _Optional\[ComputerUseResolution\] = None_
- `environment` _Optional\[ComputerUseDesktopEnvironment\] = None_
- `raw_environment` _Optional\[str\] = None_
- `extra_fields` _Optional\[Dict\[str, JsonValue\]\] = None_

## ComputerUseStartingStatus

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseStartingStatus()
```

**Attributes**:

- `status` _Literal\['inactive'\] = 'inactive'_
- `desktop` _Literal\['starting'\] = 'starting'_
- `cause` _None = None_
- `resolution` _Optional\[ComputerUseResolution\] = None_
- `environment` _Optional\[ComputerUseDesktopEnvironment\] = None_
- `raw_environment` _Optional\[str\] = None_
- `extra_fields` _Optional\[Dict\[str, JsonValue\]\] = None_

## ComputerUseReadyStatus

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseReadyStatus()
```

**Attributes**:

- `status` _Literal\['active'\] = 'active'_
- `desktop` _Literal\['ready'\] = 'ready'_
- `cause` _None = None_
- `resolution` _Optional\[ComputerUseResolution\] = None_
- `environment` _Optional\[ComputerUseDesktopEnvironment\] = None_
- `raw_environment` _Optional\[str\] = None_
- `extra_fields` _Optional\[Dict\[str, JsonValue\]\] = None_

## ComputerUseFailedStatus

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseFailedStatus()
```

**Attributes**:

- `cause` _ComputerUseDesktopFailure_
- `status` _Literal\['inactive'\] = 'inactive'_
- `desktop` _Literal\['failed'\] = 'failed'_
- `resolution` _Optional\[ComputerUseResolution\] = None_
- `environment` _Optional\[ComputerUseDesktopEnvironment\] = None_
- `raw_environment` _Optional\[str\] = None_
- `extra_fields` _Optional\[Dict\[str, JsonValue\]\] = None_

## ComputerUseUnknownStatus

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseUnknownStatus()
```

A (status, desktop) pair this SDK release does not recognize.
raw_status / raw_desktop carry the API values or combination;
the recognized variants need no raw sibling, since
their typed values are the wire values. cause is the failure the API
attached to the unrecognized state, when it sent one.

**Attributes**:

- `raw_status` _str_
- `raw_desktop` _str_
- `status` _Literal\['unknown'\] = 'unknown'_
- `desktop` _Literal\['unknown'\] = 'unknown'_
- `cause` _Optional\[ComputerUseDesktopFailure\] = None_
- `resolution` _Optional\[ComputerUseResolution\] = None_
- `environment` _Optional\[ComputerUseDesktopEnvironment\] = None_
- `raw_environment` _Optional\[str\] = None_
- `extra_fields` _Optional\[Dict\[str, JsonValue\]\] = None_

## ComputerUseRestartResponse

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseRestartResponse()
```

**Attributes**:

- `message` _str_
- `status` _Literal\['active'\] = 'active'_
- `desktop` _Literal\['ready'\] = 'ready'_
- `extra_fields` _Optional\[Dict\[str, JsonValue\]\] = None_

## ComputerUseProcessStatus

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseProcessStatus()
```

**Attributes**:

- `running` _bool_
- `priority` _int_
- `auto_restart` _bool_
- `failed` _bool_
- `restart_attempts` _int_
- `restart_backoff` _float_ - The current restart backoff, in seconds.
- `status` _str_
- `pid` _Optional\[int\] = None_
- `extra_fields` _Optional\[Dict\[str, JsonValue\]\] = None_

## ComputerUseProcessRunningStatus

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseProcessRunningStatus()
```

**Attributes**:

- `process_name` _str_
- `running` _bool_

## ComputerUsePoint

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUsePoint()
```

**Attributes**:

- `x` _int_
- `y` _int_

## ComputerUseRegion

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseRegion()
```

A screen rectangle for `screen.screenshot(region=...)`.

**Attributes**:

- `x` _int_
- `y` _int_
- `width` _int_
- `height` _int_

## ComputerUseDisplay

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseDisplay()
```

**Attributes**:

- `id` _int_
- `x` _int_
- `y` _int_
- `width` _int_
- `height` _int_
- `is_active` _bool_

## ComputerUseWindow

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseWindow()
```

**Attributes**:

- `id` _int_
- `title` _str_
- `x` _int_
- `y` _int_
- `width` _int_
- `height` _int_
- `is_active` _bool_

## ComputerUseAccessibilityBounds

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseAccessibilityBounds()
```

**Attributes**:

- `x` _int_
- `y` _int_
- `width` _int_
- `height` _int_

## ComputerUseAccessibilityNode

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseAccessibilityNode()
```

**Attributes**:

- `id` _str_
- `role` _str_
- `name` _str_
- `bounds` _ComputerUseAccessibilityBounds_
- `states` _tuple\[str, ...\]_
- `description` _Optional\[str\] = None_
- `actions` _Optional\[tuple\[str, ...\]\] = None_
- `children` _Optional\[tuple\[ComputerUseAccessibilityNode, ...\]\] = None_
- `value` _Optional\[str\] = None_
- `value_truncated` _bool = False_

## ComputerUseRecording

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseRecording()
```

**Attributes**:

- `id` _str_
- `file_name` _str_
- `file_path` _str_
- `start_time` _datetime_
- `status` _str_
- `end_time` _Optional\[datetime\] = None_
- `duration_seconds` _Optional\[float\] = None_
- `size_bytes` _Optional\[int\] = None_

## ComputerUseResolution

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ComputerUseResolution()
```

A desktop resolution in pixels: 1024x768, 1280x720 or 1920x1080.

The running desktop's size, which `computer_use.start()` / `restart()`
take; the settings a sandbox is created with are `DesktopConfig` /
`DesktopResolution`. `DesktopConfig` also takes it as its
`resolution`.

**Attributes**:

- `width` _int_
- `height` _int_

#### parse\_computer\_use\_status

```python
def parse_computer_use_status(body: object) -> ComputerUseStatusResponse
```

Decode a computer-use status response body exactly as `sandbox.computer_use.status()` does.

For apps that reach the toolbox through their own transport: `body` is the
decoded JSON value of the toolbox's `GET /computeruse/status` response
(`json.loads(text)`, a mapping), not the response bytes or text, which
are refused as not an object. An unrecognized status/desktop pair comes
back as `ComputerUseUnknownStatus` with the raw values; a body that
breaks the contract raises `BadRequestError` (400, `BAD_REQUEST`,
source `SDK`) naming the field.

## ComputerUseMouseButton

```python
ComputerUseMouseButton = Literal['left', 'right', 'middle']
```

## ComputerUseScrollDirection

```python
ComputerUseScrollDirection = Literal['up', 'down', 'left', 'right']
```

## ComputerUseScreenshotFormat

```python
ComputerUseScreenshotFormat = Literal['png', 'jpeg']
```

## ComputerUseKeyboardModifier

```python
ComputerUseKeyboardModifier = Literal['ctrl', 'alt', 'shift', 'cmd']
```

## ComputerUseA11yScope

```python
ComputerUseA11yScope = Literal['focused', 'pid', 'all']
```

## ComputerUseA11yNameMatch

```python
ComputerUseA11yNameMatch = Literal['exact', 'substring', 'regex']
```

## ComputerUseActivityStatus

```python
ComputerUseActivityStatus = Literal['active', 'inactive', 'unknown']
```

## ComputerUseDesktopState

```python
ComputerUseDesktopState = Literal['not_started', 'starting', 'ready', 'failed', 'unknown']
```

## ComputerUseDesktopEnvironment

```python
ComputerUseDesktopEnvironment = Literal['xfce', 'gnome', 'unknown']
```

## ComputerUseDesktopFailureCode

```python
ComputerUseDesktopFailureCode = Literal['desktop_exited', 'addon_crashed', 'start_failed', 'start_interrupted', 'session_ended', 'session_replaced', 'state_corrupt', 'state_persistence_failed', 'unknown']
```

## ComputerUseStatusResponse

```python
ComputerUseStatusResponse = Union[ComputerUseNotStartedStatus, ComputerUseStartingStatus, ComputerUseReadyStatus, ComputerUseFailedStatus, ComputerUseUnknownStatus]
```

## ComputerUseLifecycleResponse

```python
ComputerUseLifecycleResponse = ComputerUseLifecycleResult
```

## ComputerUseProcessRestartResponse

```python
ComputerUseProcessRestartResponse = ComputerUseProcessRestartResult
```

## ComputerUseProcessLogsResponse

```python
ComputerUseProcessLogsResponse = ComputerUseProcessLogs
```

## ComputerUseProcessErrorsResponse

```python
ComputerUseProcessErrorsResponse = ComputerUseProcessErrors
```

## ComputerUseScreenshotResponse

```python
ComputerUseScreenshotResponse = ComputerUseScreenshot
```

## ComputerUseScrollResponse

```python
ComputerUseScrollResponse = ComputerUseScrollResult
```

## ComputerUseDisplayInfoResponse

```python
ComputerUseDisplayInfoResponse = ComputerUseDisplayInfo
```

## ComputerUseDisplayWindowsResponse

```python
ComputerUseDisplayWindowsResponse = ComputerUseDisplayWindows
```

## ComputerUseA11yTreeResponse

```python
ComputerUseA11yTreeResponse = ComputerUseA11yTree
```

## ComputerUseA11yFindResponse

```python
ComputerUseA11yFindResponse = ComputerUseA11yFindResult
```

## ComputerUseRecordingsResponse

```python
ComputerUseRecordingsResponse = ComputerUseRecordingList
```
