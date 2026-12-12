# RegistryModel (Go SDK reference)

## Registry

```go
type Registry struct {
	// Host is the normalized registry host (Docker Hub aliases read index.docker.io).
	Host string
	// Kind is the normalized authentication kind.
	Kind RegistryKind
	// RawKind is the server kind verbatim.
	RawKind string
	// Username is the registry username (the role ARN for ecr_role).
	Username string
	// Description is nil when absent.
	Description *string
	// CreatedAt is the creation timestamp.
	CreatedAt time.Time
	// UpdatedAt is the update timestamp.
	UpdatedAt time.Time
}
```

Registry is caller-owned metadata of a project registry credential. The
password is write-only and never returned.
