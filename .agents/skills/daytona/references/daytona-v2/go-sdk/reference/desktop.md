# Desktop (Go SDK reference)

## DesktopConfig

```go
type DesktopConfig struct {
	// Environment is DesktopEnvironmentXFCE or DesktopEnvironmentGNOME; empty
	// (the zero value) uses the server's default (XFCE), and a whitespace-only
	// value returns ErrBadRequest before any request. The Python and
	// TypeScript SDKs refuse an empty environment, since their omitted member
	// is the default.
	Environment DesktopEnvironment
	// Resolution is the desktop size; nil uses the server's default (1280x720).
	// Each axis must be within 0..math.MaxInt32, or the create returns
	// ErrBadRequest before any request.
	Resolution *DesktopResolution
}
```

DesktopConfig provisions a desktop on a Linux sandbox created from an image
(Create, CreateFromBuild). A zero DesktopConfig asks for the server's
default, XFCE at 1280x720.

Desktop creates are available only where the deployment enables them;
elsewhere the create returns ErrFeatureNotEnabled (403 FEATURE_NOT_ENABLED,
Error.Details.Feature "desktop"). The server returns ErrBadRequest for an
unsupported environment or resolution, and for limits below the desktop's
floor: Resources.CPUMax / MemoryMaxMiB (or their defaults) of at least
1 core and 2048 MiB for XFCE, 2 cores and 8192 MiB for GNOME. Snapshot, macOS and
fork creates take no desktop.

These are create-time settings. Computer use has its own types for the
running desktop: ComputerUseResolution and ComputerUseDesktopEnvironment,
which ComputerUse.Start / Restart take and its status reports. They describe
the same sizes and environments; convert with DesktopResolution(r) and
DesktopEnvironment(e).

## DesktopEnvironment

```go
type DesktopEnvironment string
```

DesktopEnvironment is a Linux desktop session.

```go
const (
	// DesktopEnvironmentXFCE is the XFCE desktop, the default.
	DesktopEnvironmentXFCE DesktopEnvironment = "xfce"
	// DesktopEnvironmentGNOME is the GNOME desktop.
	DesktopEnvironmentGNOME DesktopEnvironment = "gnome"
	// DesktopEnvironmentUnknown is an environment this SDK does not know; see
	// DesktopSettings.RawEnvironment.
	DesktopEnvironmentUnknown DesktopEnvironment = "unknown"
)
```

## DesktopResolution

```go
type DesktopResolution struct {
	// Width is the width in pixels.
	Width int
	// Height is the height in pixels.
	Height int
}
```

DesktopResolution is a desktop size in pixels. Supported sizes are
1024x768, 1280x720 and 1920x1080.

## DesktopSettings

```go
type DesktopSettings struct {
	// Environment is the normalized environment, DesktopEnvironmentUnknown for
	// one this SDK does not know.
	Environment DesktopEnvironment
	// RawEnvironment is the server's environment verbatim.
	RawEnvironment string
	// Resolution is the desktop size in pixels.
	Resolution DesktopResolution
}
```

DesktopSettings are the desktop settings a sandbox was created with: for a
sandbox created with a desktop, the request with the server's defaults
filled in; for one restored from a snapshot or forked, the settings captured
from its source. They are not live state: a desktop restart can change the
settings the sandbox runs with, and ComputerUse().Displays().Info reports
the live display size.
