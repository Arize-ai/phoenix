# Mcp (Python SDK reference)

## McpEndpoint

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class McpEndpoint()
```

Connection details containing a short-lived bearer; do not share headers.

Call `sandbox.mcp.endpoint()` again before `expires_at` for a longer run.
Configure the agent framework's tool-approval policy and use
`recommended_timeout_seconds` as its client timeout.

**Attributes**:

- `url` _str = field(repr=False)_
- `headers` _Mapping\[str, str\] = field(repr=False)_
- `expires_at` _datetime_
- `recommended_timeout_seconds` _int = 660_
