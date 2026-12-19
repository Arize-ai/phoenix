# Ports (Python SDK reference)

## Contents

- [PortsService](#portsservice)
- [AsyncPortsService](#asyncportsservice)
- [PortMapping](#portmapping)
- [PREVIEW\_WARNING\_SKIP\_HEADER](#previewwarningskipheader)
- [PREVIEW\_WARNING\_SKIP\_HEADER\_VALUE](#previewwarningskipheadervalue)

## PortsService

```python
class PortsService()
```

Ports listening in a sandbox, and the preview URLs that reach them.

Choosing a preview helper:

* A URL that opens **without any credential** (anyone who has it can open
  it, until the port is made private again, `unexpose` removes it,
  or the sandbox is deleted): `expose` with `public=True`, then
  use the endpoint's `url`.
* A private URL plus a token your own code sends in the
  `X-Daytona-Preview-Token` header: `preview_link`.
* A private URL that **carries a token in its hostname** and expires (60 s
  by default), for a browser or tool that cannot set headers:
  `signed_preview_link`. It is not credential-free: whoever holds the
  URL holds the token, until it expires or
  `expire_signed_preview_links` is called.

Example::

    endpoint = sandbox.ports.expose(8080, public=True)
    print(endpoint.url)  # opens without any credential

    link = sandbox.ports.signed_preview_link(8080, expires_in_seconds=3600)
    print(link.url)  # private: the URL carries a token, valid until link.expires_at

#### PortsService.\_\_init\_\_

```python
def __init__() -> None
```

#### PortsService.expire\_signed\_preview\_links

```python
def expire_signed_preview_links() -> None
```

Expire every signed preview link of the sandbox before its natural expiry.

Every signed preview link the sandbox has, on every port, stops working.
Links created afterwards work. Unlike minting, expiring still works
while the sandbox is being deleted.

Example::

    sandbox.ports.expire_signed_preview_links()

#### PortsService.expose

```python
def expose(port: int, /, *, public: bool = False) -> PreviewEndpoint
```

Register a sandbox port as a preview endpoint, privately or publicly.

`expose(port, public=True)` is the way to get a URL that opens
**without any credential**: anyone who has `endpoint.url` can open
it, until the port is made private again, `unexpose` removes
it, or the sandbox is deleted. Ports are private by default
(`public=False`).

If the port is already exposed, returns the existing endpoint (updating
its visibility if `public` differs from the current value; the change
takes effect immediately on event delivery, at most 30 s if an event is
missed). Access to a private endpoint needs the token from
`preview_link` (see `daytona.v2.types.PreviewLink`) or a
`signed_preview_link` URL, which carries a token.
Browsers may first see a preview warning page (unless the organization
turned it off); scripts and headless browsers skip it by sending
`PREVIEW_WARNING_SKIP_HEADER: PREVIEW_WARNING_SKIP_HEADER_VALUE`.
A sandbox that is deleted or being deleted raises
`daytona.v2.errors.ConflictError` (`CONFLICT`).

:param port: TCP port inside the sandbox (1–65535, except the sandbox
    daemon's reserved ports 2280, 2281 and 22220).
:param public: When `True` the endpoint is publicly accessible
    without any credential.
:returns: `daytona.v2.types.PreviewEndpoint` with the URL.

Example::

    endpoint = sandbox.ports.expose(8080, public=True)
    print(endpoint.url)  # opens without any credential

#### PortsService.is\_in\_use

```python
def is_in_use(port: int, /) -> bool
```

Whether `port` currently has a listener.

A port outside 1–65535 is refused with
`daytona.v2.errors.BadRequestError` before
any request. The sandbox answers only for ports 3000–9999 and refuses
any other with `BAD_REQUEST`, so a port such as 80 raises rather than
returning a `False` that reads like "nothing is listening there".

#### PortsService.iter\_endpoints

```python
def iter_endpoints(*,
                   cursor: Optional[str] = None,
                   limit: Optional[int] = None) -> Iterator[PreviewEndpoint]
```

#### PortsService.list

```python
def list() -> ListResult[int]
```

#### PortsService.list\_endpoints

```python
def list_endpoints(*,
                   cursor: Optional[str] = None,
                   limit: Optional[int] = None) -> ListResult[PreviewEndpoint]
```

One page of the sandbox's preview endpoints.

A sandbox that is deleted or being deleted raises
`daytona.v2.errors.ConflictError` (`CONFLICT`).

#### PortsService.preview\_link

```python
def preview_link(port: int, /) -> PreviewLink
```

Preview URL plus access token for one sandbox port.

Callers send the token in the `X-Daytona-Preview-Token` header.
Public endpoints need no token (`token == ""`), but this call does not
make a port public: for a URL that opens without any credential, use
`expose(port, public=True)`. The
returned `daytona.v2.types.PreviewLink` also carries
`expires_at` when the token's expiry is known. For private
endpoints, a handle permitted to mint gets a short-lived sandbox
access token scoped to exactly this port, minted in place of the
preview-url route's token. Otherwise, or if minting fails, the
preview-url token is passed through unchanged.
Token contents are not used to infer access permissions.

A port that is not exposed yet is exposed first (privately, as
`expose` does): this call registers a preview endpoint. The
sandbox daemon's ports 2280, 2281 and 22220 are never preview ports:
they are refused with `daytona.v2.errors.BadRequestError`
before any request, as by `expose` and
`signed_preview_link`. A sandbox that is deleted or being
deleted raises `daytona.v2.errors.ConflictError`
(`CONFLICT`).

#### PortsService.signed\_preview\_link

```python
def signed_preview_link(port: int,
                        /,
                        *,
                        expires_in_seconds: Optional[int] = None) -> SignedPreviewLink
```

Return a private, time-limited URL that carries its own token.

The token is embedded in the hostname, so the URL works without
request headers: the right choice for handing a private port to a
browser, a tool, or any client that cannot set them. The URL is not
credential-free: it *is* the credential, and anyone who holds it can
open the port until it expires. For a URL that needs no credential at
all, use `expose(port, public=True)`.

The default lifetime is 60 seconds. Pass a longer `expires_in_seconds`
for multi-step use (the deployment caps the maximum, typically 7 days).
Expire it early with `expire_signed_preview_links`, which expires
every signed preview link of the sandbox.
A sandbox that is deleted, being deleted, failed, lost, or stopped
without being persistent raises
`daytona.v2.errors.ConflictError` (`CONFLICT`).

:param port: TCP port inside the sandbox (1–65535, except the sandbox
    daemon's reserved ports 2280, 2281 and 22220).
:param expires_in_seconds: Requested token lifetime in seconds (positive
    integer). Omit for the server default (60 s).
:returns: `daytona.v2.types.SignedPreviewLink` with `url`,
    `token`, and `expires_at`.

Example::

    link = sandbox.ports.signed_preview_link(8080, expires_in_seconds=300)
    # link.url carries a token: no headers needed until link.expires_at.

#### PortsService.unexpose

```python
def unexpose(port: int, /) -> None
```

Remove a port's preview endpoint; this still works while the sandbox is being deleted.

## AsyncPortsService

```python
class AsyncPortsService()
```

Ports listening in a sandbox, and the preview URLs that reach them.

Choosing a preview helper:

* A URL that opens **without any credential** (anyone who has it can open
  it, until the port is made private again, `unexpose` removes it,
  or the sandbox is deleted): `expose` with `public=True`, then
  use the endpoint's `url`.
* A private URL plus a token your own code sends in the
  `X-Daytona-Preview-Token` header: `preview_link`.
* A private URL that **carries a token in its hostname** and expires (60 s
  by default), for a browser or tool that cannot set headers:
  `signed_preview_link`. It is not credential-free: whoever holds the
  URL holds the token, until it expires or
  `expire_signed_preview_links` is called.

Example::

    endpoint = await sandbox.ports.expose(8080, public=True)
    print(endpoint.url)  # opens without any credential

    link = await sandbox.ports.signed_preview_link(8080, expires_in_seconds=3600)
    print(link.url)  # private: the URL carries a token, valid until link.expires_at

#### AsyncPortsService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncPortsService.list

```python
async def list() -> ListResult[int]
```

#### AsyncPortsService.is\_in\_use

```python
async def is_in_use(port: int, /) -> bool
```

Whether `port` currently has a listener.

A port outside 1–65535 is refused with
`daytona.v2.errors.BadRequestError` before
any request. The sandbox answers only for ports 3000–9999 and refuses
any other with `BAD_REQUEST`, so a port such as 80 raises rather than
returning a `False` that reads like "nothing is listening there".

#### AsyncPortsService.list\_endpoints

```python
async def list_endpoints(*,
                         cursor: Optional[str] = None,
                         limit: Optional[int] = None) -> ListResult[PreviewEndpoint]
```

One page of the sandbox's preview endpoints.

A sandbox that is deleted or being deleted raises
`daytona.v2.errors.ConflictError` (`CONFLICT`).

#### AsyncPortsService.iter\_endpoints

```python
async def iter_endpoints(*,
                         cursor: Optional[str] = None,
                         limit: Optional[int] = None) -> AsyncIterator[PreviewEndpoint]
```

#### AsyncPortsService.expose

```python
async def expose(port: int, /, *, public: bool = False) -> PreviewEndpoint
```

Register a sandbox port as a preview endpoint, privately or publicly.

`expose(port, public=True)` is the way to get a URL that opens
**without any credential**: anyone who has `endpoint.url` can open
it, until the port is made private again, `unexpose` removes
it, or the sandbox is deleted. Ports are private by default
(`public=False`).

If the port is already exposed, returns the existing endpoint (updating
its visibility if `public` differs from the current value; the change
takes effect immediately on event delivery, at most 30 s if an event is
missed). Access to a private endpoint needs the token from
`preview_link` (see `daytona.v2.types.PreviewLink`) or a
`signed_preview_link` URL, which carries a token.
Browsers may first see a preview warning page (unless the organization
turned it off); scripts and headless browsers skip it by sending
`PREVIEW_WARNING_SKIP_HEADER: PREVIEW_WARNING_SKIP_HEADER_VALUE`.
A sandbox that is deleted or being deleted raises
`daytona.v2.errors.ConflictError` (`CONFLICT`).

:param port: TCP port inside the sandbox (1–65535, except the sandbox
    daemon's reserved ports 2280, 2281 and 22220).
:param public: When `True` the endpoint is publicly accessible
    without any credential.
:returns: `daytona.v2.types.PreviewEndpoint` with the URL.

Example::

    endpoint = await sandbox.ports.expose(8080, public=True)
    print(endpoint.url)  # opens without any credential

#### AsyncPortsService.preview\_link

```python
async def preview_link(port: int, /) -> PreviewLink
```

Preview URL plus access token for one sandbox port.

Callers send the token in the `X-Daytona-Preview-Token` header.
Public endpoints need no token (`token == ""`), but this call does not
make a port public: for a URL that opens without any credential, use
`expose(port, public=True)`. The
returned `daytona.v2.types.PreviewLink` also carries
`expires_at` when the token's expiry is known. For private
endpoints, a handle permitted to mint gets a short-lived sandbox
access token scoped to exactly this port, minted in place of the
preview-url route's token. Otherwise, or if minting fails, the
preview-url token is passed through unchanged.
Token contents are not used to infer access permissions.

A port that is not exposed yet is exposed first (privately, as
`expose` does): this call registers a preview endpoint. The
sandbox daemon's ports 2280, 2281 and 22220 are never preview ports:
they are refused with `daytona.v2.errors.BadRequestError`
before any request, as by `expose` and
`signed_preview_link`. A sandbox that is deleted or being
deleted raises `daytona.v2.errors.ConflictError`
(`CONFLICT`).

#### AsyncPortsService.signed\_preview\_link

```python
async def signed_preview_link(port: int,
                              /,
                              *,
                              expires_in_seconds: Optional[int] = None) -> SignedPreviewLink
```

Return a private, time-limited URL that carries its own token.

The token is embedded in the hostname, so the URL works without
request headers: the right choice for handing a private port to a
browser, a tool, or any client that cannot set them. The URL is not
credential-free: it *is* the credential, and anyone who holds it can
open the port until it expires. For a URL that needs no credential at
all, use `expose(port, public=True)`.

The default lifetime is 60 seconds. Pass a longer `expires_in_seconds`
for multi-step use (the deployment caps the maximum, typically 7 days).
Expire it early with `expire_signed_preview_links`, which expires
every signed preview link of the sandbox.
A sandbox that is deleted, being deleted, failed, lost, or stopped
without being persistent raises
`daytona.v2.errors.ConflictError` (`CONFLICT`).

:param port: TCP port inside the sandbox (1–65535, except the sandbox
    daemon's reserved ports 2280, 2281 and 22220).
:param expires_in_seconds: Requested token lifetime in seconds (positive
    integer). Omit for the server default (60 s).
:returns: `daytona.v2.types.SignedPreviewLink` with `url`,
    `token`, and `expires_at`.

Example::

    link = await sandbox.ports.signed_preview_link(8080, expires_in_seconds=300)
    # link.url carries a token: no headers needed until link.expires_at.

#### AsyncPortsService.expire\_signed\_preview\_links

```python
async def expire_signed_preview_links() -> None
```

Expire every signed preview link of the sandbox before its natural expiry.

Every signed preview link the sandbox has, on every port, stops working.
Links created afterwards work. Unlike minting, expiring still works
while the sandbox is being deleted.

Example::

    await sandbox.ports.expire_signed_preview_links()

#### AsyncPortsService.unexpose

```python
async def unexpose(port: int, /) -> None
```

Remove a port's preview endpoint; this still works while the sandbox is being deleted.

## PortMapping

```python
@dataclass(frozen=True, kw_only=True)
class PortMapping()
```

**Attributes**:

- `port` _int_
- `proto` _str = 'tcp'_

## PREVIEW\_WARNING\_SKIP\_HEADER

```python
PREVIEW_WARNING_SKIP_HEADER = 'X-Daytona-Skip-Preview-Warning'
```

## PREVIEW\_WARNING\_SKIP\_HEADER\_VALUE

```python
PREVIEW_WARNING_SKIP_HEADER_VALUE = 'true'
```
