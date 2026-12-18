# SandboxMcp (TypeScript SDK reference)

## McpEndpoint

Connection details for one sandbox. `headers` carries the bearer: pass it to
the MCP client (JSON serialization keeps it) but never log it; console and
`util.inspect` output redact it. Renew before `expiresAt`.

**Properties**:

- `url` _string_
- `headers` _Readonly\<Record\<string, string\>\>_
- `expiresAt` _string_ - RFC 3339 expiry of the bearer.
- `recommendedTimeoutSeconds` _number_

***

## McpEndpointOptions

**Properties**:

- `ttlSeconds?` _number_ - Positive whole seconds, at most 3600; omitted uses the deployment default.
