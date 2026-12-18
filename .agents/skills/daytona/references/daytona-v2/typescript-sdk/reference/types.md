# Types (TypeScript SDK reference)

## MacosResources

**Properties**:

- `cpu?` _number_
- `memoryMib?` _number_ - Memory in integer MiB, from 4096 to 2147483647.
- `diskMib?` _number_ - Disk in integer MiB, from 81920 to 2147483647 (including macOS).
- `memory?` _number_
- `disk?` _number_

***

## OutboundProxyInput

The HTTP or HTTPS forward proxy a network policy sends web egress through.
`url` is `http://` or `https://`, a host and an optional port.
`credentialsSecret` names a project secret whose value is
`username:password`, sent to the proxy as basic proxy authorization; it
needs an `https` URL, and the secret's `allowedDomains` must include the
proxy host (`['*']` for an IP address host). Omitted, `null` or `''` uses
the proxy without credentials.

**Properties**:

- `url` _string_
- `credentialsSecret?` _string \| null_

***

## OutboundProxy

The forward proxy a policy sends egress through, as the API reports it:
`url` is normalized (`<scheme>://<host>:<port>`), and `credentialsSecret`
is absent when the proxy is used without credentials.

**Properties**:

- `url` _string_
- `credentialsSecret?` _string_
