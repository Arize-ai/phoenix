
## Secret

Organization-scoped Secret metadata. Sandbox environment variables hold opaque placeholders,
not the plaintext value. Substitution applies only to HTTPS request headers to allowed hosts.
Send the literal placeholder. For HTTP Basic authentication, Base64-encode `username:password`
with the literal placeholder in either field, then send `Authorization: Basic <encoded credentials>`.
The proxy substitutes placeholders in the decoded credentials before forwarding the HTTPS request.

Secrets created with omitted or empty `hosts` permit any HTTPS destination. Set a narrow
list of exact provider hostnames for every Secret. Allowed hosts do not limit API actions or charges.

On connections the egress proxy terminates, it returns HTTP 502 for placeholders remaining in
URL/query strings. This also applies to headers containing placeholders for Secrets disallowed
at the destination. Plain HTTP requests with header or URL placeholders are refused: HTTP 502
with an explicit proxy, dropped connections with the transparent proxy.

Request bodies and WebSocket frames pass through with literal placeholders unchanged.
Substitution does not support SSH, native database or raw TCP traffic, local signing, or inbound verification.

### Constructors

#### new Secret()

```ruby
def initialize(secret_dto)

```

Initialize secret from DTO

The plaintext value is write-only and is never returned by the API, so it is not exposed here.

**Parameters**:

- `secret_dto` _DaytonaApiClient:Secret_ -

**Returns**:

- `Secret` - a new instance of Secret

### Methods

#### id()

```ruby
def id()

```

**Returns**:

- `String`

#### name()

```ruby
def name()

```

**Returns**:

- `String`

#### description()

```ruby
def description()

```

**Returns**:

- `String, nil`

#### placeholder()

```ruby
def placeholder()

```

**Returns**:

- `String` - Opaque placeholder token injected as the env var value in Sandboxes. The
placeholder is substituted only in HTTPS request headers to the secret's allowed hosts.
Secrets created with omitted or empty `hosts` permit any HTTPS destination; set a narrow
list of exact provider hostnames.

#### hosts()

```ruby
def hosts()

```

**Returns**:

- `Array\<String\>` - Allowed hosts this secret may be sent to. Accepts exact hostnames
and `*.` wildcards (no ports); `*` permits any host. An empty list is unrestricted.

#### created_at()

```ruby
def created_at()

```

**Returns**:

- `String`

#### updated_at()

```ruby
def updated_at()

```

**Returns**:

- `String`

## See Also
- [Python SDK - secret](../python-sdk/sync/secret.md)
- [TypeScript SDK - secret](../typescript-sdk/secret.md)
