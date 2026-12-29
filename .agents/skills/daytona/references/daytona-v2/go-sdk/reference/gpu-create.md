# GpuCreate (Go SDK reference)

## CreateGPUOptions

```go
type CreateGPUOptions struct {
	// GPUType lists the GPU types to run on in order of preference: nil uses
	// the platform's default type, one entry is sent as a single type name,
	// and an empty non-nil slice is sent as []. The API checks the names and
	// answers ErrBadRequest with the valid ones.
	GPUType []GPUType
	// GPUCount is the number of GPUs to attach; zero sends the default 1. The
	// API owns the range.
	GPUCount int
	// Name stamps labels["name"] and derives a stable idempotency key; empty omits it.
	Name string
	// Labels attaches metadata; a conflicting "name" label is rejected.
	Labels map[string]string
	// Ports requests port forwarding; nil omits it and an empty slice sends [].
	Ports []PortMapping
	// LifecyclePolicy selects automatic lifetime and idle actions; Stop and
	// Pause actions are refused, since a GPU sandbox is never persistent.
	LifecyclePolicy *LifecyclePolicyOptions
	// Region selects this create's region; blank or "local" uses the default.
	Region string
	// Wait defaults to 60 seconds; NoWait returns at acceptance, WaitForever is unbounded.
	// Positive durations must be whole seconds, matching the server hold.
	Wait time.Duration
	// CreateTimeout is the server provisioning budget; nil uses its default,
	// zero is sent explicitly, and WaitForever selects the server maximum.
	// The server default is the organization's default queue timeout when one
	// is set, otherwise one day: a create waits that long for capacity
	// before it fails with *QueueTimeoutError. A short budget fails fast.
	CreateTimeout *time.Duration
	// IdempotencyKey identifies a retry with identical options; empty derives
	// a named or random key.
	IdempotencyKey string
	// Volumes attaches volumes.
	Volumes []VolumeMount
	// Env sets environment variables; nil omits it and an empty map sends {}.
	// Any code in the sandbox can read them: pass credentials for HTTPS APIs as
	// Secrets instead, which reach only HTTPS requests to each secret's allowed
	// domains and never enter the sandbox.
	// A GB10 create takes neither Env nor Secrets yet.
	Env map[string]string
	// Resources requests CPU cores and MiB capacity; zero axes use defaults.
	Resources *Resources
	// Secrets lists project secret names; nil omits it and an empty slice sends [].
	// It cannot accompany SecretAttachments.
	Secrets []string
	// SecretAttachments attaches project secrets with optional environment aliases.
	// Nil omits it and an empty slice sends []. It cannot accompany Secrets.
	SecretAttachments []SandboxSecretAttachment
	// User selects the default operating-system user.
	User string
	// NetworkPolicy configures egress policy; nil leaves the policy unspecified.
	NetworkPolicy *NetworkPolicySpec
	// ClearNetworkPolicy sends explicit null. It cannot accompany NetworkPolicy.
	ClearNetworkPolicy bool
}
```

CreateGPUOptions configures a GPU sandbox. Zero fields use platform
defaults, and every field shared with CreateOptions behaves as it does
there. GPU sandboxes are never persistent and run on fixed hardware, so
there is no Persistent, Spot, CPUArch or CPUType, and Stop, Start and Pause
do not apply to the sandbox. An option CreateGPU
validates locally (the image, the wait, the lifecycle policy, resources,
env, volumes, secrets, the network policy, GPU type names that are not
valid UTF-8) returns ErrBadRequest before any request; the GPU types and
count themselves are sent to the API, which validates them.

## GPUType

```go
type GPUType string
```

GPUType names a GPU type for CreateGPU and SandboxInfo.GPUType. The type is
open: any other type name converts to GPUType and is sent unchanged, so a
type the platform adds later works before this SDK lists it, and a sandbox
reports such a type as it is.

```go
const (
	// GPUTypeGB10 is a whole NVIDIA DGX Spark (GB10), one GPU.
	GPUTypeGB10 GPUType = "gb10"
	// GPUTypeH100 is an NVIDIA H100.
	GPUTypeH100 GPUType = "h100"
	// GPUTypeRTXPro6000 is an NVIDIA RTX PRO 6000.
	GPUTypeRTXPro6000 GPUType = "rtx-pro-6000"
)
```
