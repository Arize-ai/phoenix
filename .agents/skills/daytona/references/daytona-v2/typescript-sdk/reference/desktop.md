# Desktop (TypeScript SDK reference)

## DesktopConfig

A desktop for a Linux sandbox created from an image (`create()`,
`createFromBuild()`).

`environment` is `'xfce'` or `'gnome'` and `resolution` one of 1024x768,
1280x720 or 1920x1080; an omitted member uses the server's default (XFCE,
1280x720), so `{}` asks for XFCE at 1280x720. A `null` member is omitted,
as Python's `None` is. Unknown keys, wrong types, a blank environment and a
resolution without both `width` and `height` throw `BadRequestError`
before any request.

Desktop creates are available only where the deployment enables them;
elsewhere the create rejects with `FeatureNotEnabledError` (403
`FEATURE_NOT_ENABLED`). The server rejects with `BadRequestError` (400) an
unsupported environment or resolution, and limits below the desktop's
floor: `resources.cpuMax` / `resources.memoryMaxMib` (or their defaults) of at
least 1 core and 2048 MiB for XFCE, 2 cores and 8192 MiB for GNOME. Snapshot,
macOS and fork creates take no desktop.

These are create-time settings. Computer use has its own vocabulary for the
running desktop: `ComputerUseResolution` and `ComputerUseDesktopEnvironment`,
which `computerUse.start()` / `restart()` take and its status reports. The
two describe the same sizes and environments, so a `ComputerUseResolution`
is accepted here as the `resolution`.

**Properties**:

- `environment?` _Exclude\<DesktopEnvironment, 'unknown'\> \| null_
- `resolution?` _DesktopResolution \| null_

***

## DesktopEnvironment

```ts
type DesktopEnvironment = (typeof DESKTOP_ENVIRONMENTS)[number] | 'unknown'
```

A Linux desktop environment; `'unknown'` is one this SDK does not know (see `DesktopSettings.rawEnvironment`).

***

## DesktopSettings

The desktop settings a sandbox was created with: for a sandbox created with
`desktop`, the request with the server's defaults filled in; for one
restored from a snapshot or forked, the settings captured from its source.
This is not live state: a desktop restart can change the settings the
sandbox runs with, and `sandbox.computerUse.display.info()` reports the live
display size. An environment this SDK does not know is
`'unknown'`, with the server's value in `rawEnvironment`.

**Properties**:

- `environment` _DesktopEnvironment_
- `rawEnvironment` _string_
- `resolution` _DesktopResolution_

***

## DesktopResolution

Desktop dimensions in pixels. Supported sizes: 1024x768, 1280x720, 1920x1080.

**Properties**:

- `width` _number_
- `height` _number_
