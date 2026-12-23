# Desktop (Python SDK reference)

## Contents

- [DesktopResolutionConfig](#desktopresolutionconfig)
- [DesktopConfig](#desktopconfig)
- [DesktopResolution](#desktopresolution)
- [DesktopSettings](#desktopsettings)
- [DesktopResolutionJSON](#desktopresolutionjson)
- [DesktopSettingsJSON](#desktopsettingsjson)
- [DesktopEnvironment](#desktopenvironment)

## DesktopResolutionConfig

```python
class DesktopResolutionConfig(TypedDict)
```

Display dimensions; supported pairs are 1024x768, 1280x720 and 1920x1080.

**Attributes**:

- `width` _int_
- `height` _int_

## DesktopConfig

```python
class DesktopConfig(TypedDict, total=False)
```

A desktop for a Linux sandbox created from an image (`create()`,
`create_from_build()`).

`environment` is `"xfce"` or `"gnome"` and `resolution` one of
1024x768, 1280x720 or 1920x1080; an omitted member uses the server's
default (XFCE, 1280x720), so `{}` asks for XFCE at 1280x720. A `None`
member is omitted. `resolution` may also be the
`DesktopResolution` a sandbox reports (`sandbox.desktop.resolution`)
or a `ComputerUseResolution`. Unknown fields, wrong types, a blank
environment and a resolution without both `width` and `height` raise
`BadRequestError` before any request.

A dict matching this type (`DesktopConfig` and
`DesktopResolutionConfig`) is the type-checked input, as for the
other dict-shaped create options. Other mappings with the same keys, such
as a `MappingProxyType`, are accepted at run time too, but type checkers
refuse them.

Desktop creates are available only where the deployment enables them;
elsewhere the create raises `FeatureNotEnabledError` (403
`FEATURE_NOT_ENABLED`). The server raises `BadRequestError` (400)
for an unsupported environment or resolution, and when the sandbox's
limits are below the desktop's floor: `Resources.cpu_max` /
`memory_max_mib` (or their defaults) of at least 1 core and 2048 MiB for XFCE,
2 cores and 8192 MiB for GNOME. Snapshot, macOS and fork creates take no
desktop.

These are create-time settings. Computer use has its own vocabulary for
the running desktop: `ComputerUseResolution` and
`ComputerUseDesktopEnvironment`, which `computer_use.start()` /
`restart()` take and its status reports. The environments are the same
strings, and a `ComputerUseResolution` is accepted as
`resolution`.

**Attributes**:

- `environment` _Optional\[Literal\['xfce', 'gnome'\]\]_
- `resolution` _Optional\[Union\[DesktopResolutionConfig, DesktopResolution, ComputerUseResolution\]\]_

## DesktopResolution

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class DesktopResolution()
```

Desktop dimensions in pixels.

**Attributes**:

- `width` _int_
- `height` _int_

## DesktopSettings

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class DesktopSettings()
```

The desktop settings a sandbox was created with.

For a sandbox created with `desktop`, the request with the server's
defaults filled in; for one restored from a snapshot or forked, the
settings captured from its source. This is not live state: a desktop
restart can change the settings the sandbox runs with, and
`sandbox.computer_use.display.info()` reports the live display size. An environment this SDK does not know is
`"unknown"`, with the server's value in `raw_environment`.

**Attributes**:

- `environment` _DesktopEnvironment_
- `raw_environment` _str_
- `resolution` _DesktopResolution_

## DesktopResolutionJSON

```python
class DesktopResolutionJSON(TypedDict)
```

Resolved geometry in a serialized sandbox handle.

**Attributes**:

- `width` _int_
- `height` _int_

## DesktopSettingsJSON

```python
class DesktopSettingsJSON(TypedDict)
```

`DesktopSettings` in a serialized sandbox handle: the settings the
sandbox was created with, or for a restored or forked sandbox the ones
captured from its source.

**Attributes**:

- `environment` _DesktopEnvironment_
- `rawEnvironment` _str_
- `resolution` _DesktopResolutionJSON_

## DesktopEnvironment

```python
DesktopEnvironment = Literal['xfce', 'gnome', 'unknown']
```
