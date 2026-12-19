# Ports (TypeScript SDK reference)

## Contents

- [PortsService](#portsservice)
- [PortMapping](#portmapping)
- [ExposePortOptions](#exposeportoptions)
- [ListEndpointsOptions](#listendpointsoptions)
- [SignedPreviewLinkOptions](#signedpreviewlinkoptions)
- [PREVIEW\_WARNING\_SKIP\_HEADER](#previewwarningskipheader)
- [PREVIEW\_WARNING\_SKIP\_HEADER\_VALUE](#previewwarningskipheadervalue)

## PortsService

Ports listening in a sandbox, and the preview URLs that reach them.

Choosing a preview helper:

- A URL that opens **without any credential** (anyone who has it can open
  it, until the port is made private again, `PortsService.unexpose`
  removes it, or the sandbox is deleted): `PortsService.expose` with
  `{ public: true }`, then use the endpoint's `url`.
- A private URL plus a token your own code sends in the
  `X-Daytona-Preview-Token` header: `PortsService.previewLink`.
- A private URL that **carries a token in its hostname** and expires (60 s by
  default), for a browser or tool that cannot set headers:
  `PortsService.signedPreviewLink`. It is not credential-free: whoever
  holds the URL holds the token, until it expires or
  `PortsService.expireSignedPreviewLinks` is called.

**Example:**

```ts
const endpoint = await sandbox.ports.expose(8080, { public: true })
console.log(endpoint.url) // opens without any credential

const link = await sandbox.ports.signedPreviewLink(8080, { expiresInSeconds: 3600 })
console.log(link.url) // private: the URL carries a token, valid until link.expiresAt
```

### Constructors

#### Constructor

```ts
new PortsService(token: Internal, init: never): PortsService;
```

Built by the SDK: get it from the client or a sandbox.

**Parameters**:

- `token` _Internal_
- `init` _never_

**Returns**:

- `PortsService`

### Methods

#### expireSignedPreviewLinks()

```ts
expireSignedPreviewLinks(): Promise<void>;
```

Expire every signed preview link of the sandbox before its natural expiry.

Every signed preview link the sandbox has, on every port, stops working.
Links created afterwards work. Unlike minting, expiring still works while
the sandbox is being deleted.

**Returns**:

- `Promise<void>`

**Example:**

```ts
await sandbox.ports.expireSignedPreviewLinks()
```

#### expose()

```ts
expose(port: number, options: ExposePortOptions = {}): Promise<PreviewEndpoint>;
```

Register a sandbox port as a preview endpoint, privately or publicly.

`expose(port, { public: true })` is the way to get a URL that opens
**without any credential**: anyone who has `endpoint.url` can open it,
until the port is made private again, `unexpose` removes it, or the
sandbox is deleted. Ports are private by default.

If the port is already exposed, returns the existing endpoint (updating its
visibility when `options.public` differs from the current value; the change
takes effect immediately on event delivery, at most 30 s if an event is
missed). Access to a private endpoint needs the token from
`previewLink` (see `PreviewLink`) or a `signedPreviewLink`
URL, which carries a token.
Browsers may first see a preview warning page (unless the organization
turned it off); scripts and headless browsers skip it by sending
`PREVIEW_WARNING_SKIP_HEADER: PREVIEW_WARNING_SKIP_HEADER_VALUE`.
A sandbox that is deleted or being deleted throws `ConflictError` (`CONFLICT`).

**Parameters**:

- `port` _number_ - TCP port inside the sandbox (1–65535, except the sandbox
  daemon's reserved ports 2280, 2281 and 22220).
- `options` _ExposePortOptions = \{\}_

**Returns**:

- `Promise<PreviewEndpoint>`

**Example:**

```ts
const endpoint = await sandbox.ports.expose(8080, { public: true })
console.log(endpoint.url) // opens without any credential
```

#### isInUse()

```ts
isInUse(port: number): Promise<boolean>;
```

Whether `port` currently has a listener.

A port outside 1-65535 is refused with `BadRequestError` before any
request. The sandbox answers only for ports 3000-9999 and refuses any
other with `BAD_REQUEST`, so a port such as 80 throws rather than
resolving to a `false` that reads like "nothing is listening there".

**Parameters**:

- `port` _number_

**Returns**:

- `Promise<boolean>`

#### iterEndpoints()

```ts
iterEndpoints(options: ListEndpointsOptions = {}): AsyncIterable<PreviewEndpoint>;
```

**Parameters**:

- `options` _ListEndpointsOptions = \{\}_

**Returns**:

- `AsyncIterable<PreviewEndpoint>`

#### list()

```ts
list(): Promise<ListResult<number>>;
```

Every TCP port currently listening in the sandbox.

**Returns**:

- `Promise<ListResult<number>>`

#### listEndpoints()

```ts
listEndpoints(options: ListEndpointsOptions = {}): Promise<ListResult<PreviewEndpoint>>;
```

One page of the sandbox's preview endpoints.

A sandbox that is deleted or being deleted throws `ConflictError` (`CONFLICT`).

**Parameters**:

- `options` _ListEndpointsOptions = \{\}_

**Returns**:

- `Promise<ListResult<PreviewEndpoint>>`

#### previewLink()

```ts
previewLink(port: number): Promise<PreviewLink>;
```

Preview URL plus access token for one sandbox port.

Callers send the token in the `X-Daytona-Preview-Token` header. Public
endpoints need no token (`token === ''`), but this call does not make a
port public: for a URL that opens without any credential, use
`expose(port, { public: true })`. The returned link exposes
`expiresAt` when the token expiry is knowable. A client that can
mint (a project key, no caller-supplied token) gets a short-lived sandbox
access token scoped to exactly this port for private endpoints, minted in
place of the preview-url route's token. Otherwise, or if minting fails,
the preview-url route's token is passed through unchanged.

A port that is not exposed yet is exposed first (privately, as
`expose` does): this call registers a preview endpoint. The sandbox
daemon's ports 2280, 2281 and 22220 are never preview ports: they are
refused with `BadRequestError` before any request, as by `expose`
and `signedPreviewLink`. A sandbox that is deleted or being deleted
throws `ConflictError` (`CONFLICT`).

**Parameters**:

- `port` _number_

**Returns**:

- `Promise<PreviewLink>`

#### signedPreviewLink()

```ts
signedPreviewLink(
   port: number,
   options: SignedPreviewLinkOptions = {}): Promise<SignedPreviewLink>;
```

Return a private, time-limited URL that carries its own token.

The token is embedded in the hostname, so the URL works without request
headers: the right choice for handing a private port to a browser, a tool,
or any client that cannot set them. The URL is not credential-free: it is
the credential, and anyone who holds it can open the port until it
expires. For a URL that needs no credential at all, use
`expose(port, { public: true })`.

The default lifetime is 60 seconds. Pass a longer `expiresInSeconds` for
multi-step use (the deployment caps the maximum, typically 7 days).
Expire it early with `expireSignedPreviewLinks`, which expires every
signed preview link of the sandbox.
A sandbox that is deleted, being deleted, failed, lost, or stopped without
being persistent throws `ConflictError` (`CONFLICT`).

**Parameters**:

- `port` _number_ - TCP port inside the sandbox (1–65535, except the sandbox
  daemon's reserved ports 2280, 2281 and 22220).
- `options` _SignedPreviewLinkOptions = \{\}_

**Returns**:

- `Promise<SignedPreviewLink>`

**Example:**

```ts
const link = await sandbox.ports.signedPreviewLink(8080, { expiresInSeconds: 300 })
// link.url carries a token: no headers needed until link.expiresAt.
```

#### unexpose()

```ts
unexpose(port: number): Promise<void>;
```

Remove a port's preview endpoint; this still works while the sandbox is being deleted.

**Parameters**:

- `port` _number_

**Returns**:

- `Promise<void>`

***

## PortMapping

**Properties**:

- `port` _number_
- `proto?` _'tcp' \| 'udp'_

***

## ExposePortOptions

**Properties**:

- `public?` _boolean_

***

## ListEndpointsOptions

**Properties**:

- `cursor?` _string_
- `limit?` _number_

***

## SignedPreviewLinkOptions

**Properties**:

- `expiresInSeconds?` _number_

***

## PREVIEW\_WARNING\_SKIP\_HEADER

```ts
const PREVIEW_WARNING_SKIP_HEADER = 'X-Daytona-Skip-Preview-Warning'
```

Request header (and its value) that skips the preview warning page. Send it
when a headless browser or another non-interactive client opens a preview URL.

***

## PREVIEW\_WARNING\_SKIP\_HEADER\_VALUE

```ts
const PREVIEW_WARNING_SKIP_HEADER_VALUE = 'true'
```
