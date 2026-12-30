## Contents

- Authentication
- Standard preview URL
- Signed preview URL
- WebSockets
- Warning page
- See Also



Daytona provides preview URLs for accessing services running in your sandboxes. Any process listening for HTTP traffic on ports `1` - `65535` can be previewed through a generated URL.

Daytona supports two types of preview URLs, each with a different authentication mechanism:

- [Standard preview URL](#standard-preview-url) uses the sandbox ID in the URL and requires a separate token for authentication. That token is sandbox-wide and cannot be revoked — use it for your own programmatic access, not for sharing
- [Signed preview URL](#signed-preview-url) embeds the authentication token directly in the URL, requiring no headers. The token is bound to a single port, expires, and can be revoked — use it when sharing access with someone else

## Authentication

If a sandbox has its `public` property set to `true`, preview links are publicly accessible without authentication. Otherwise, authentication is required. The authentication mechanism depends on the preview URL type.

> **Note:**
> Standard and signed preview tokens are not interchangeable. The token from `get_preview_link()` is used as a preview access token (sent via the `x-daytona-preview-token` header). The token from `create_signed_preview_url()` is embedded in the URL itself: it cannot be used as a standard preview token, and vice versa.

### Public previews

Change whether the preview links of an existing sandbox are public. When a sandbox is public, its preview links open without a preview token or an API key. When a sandbox is private, every preview request must authenticate.

```go
// Make preview links public
err := sandbox.SetPublic(ctx, true)
if err != nil {
    log.Fatal(err)
}

// Require authentication again
err = sandbox.SetPublic(ctx, false)
if err != nil {
    log.Fatal(err)
}
```

## Standard preview URL

The standard preview URL includes your sandbox ID in the URL and provides a separate token for authentication.

URL structure: `https://{port}-{sandboxId}.{previewDomain}`

Use standard preview URLs for programmatic access and API integrations where you control the HTTP headers.

> **Caution: The standard preview token is a sandbox-wide credential**
> The token returned by `get_preview_link()` is not restricted to the port you requested it for. It authenticates any port of that sandbox, including the ports that control the sandbox itself: the web terminal on `22222`, the toolbox API on `2280`, and the screen recordings dashboard on `33333`. Anyone holding it can run commands in the sandbox and read or write its filesystem.
>
> The same token is also the credential the sandbox uses to send its logs, traces and metrics to Daytona's managed telemetry collector. Anyone holding it can submit telemetry for that sandbox. Daytona attributes every record to the sandbox the token belongs to, so the token cannot write telemetry for any other sandbox or organization.
>
> Treat it like the sandbox's own credential rather than a per-port viewing token, and do not share it. To give someone access to a single port, use a [signed preview URL](#signed-preview-url), which is bound to one port, expires, and can be revoked.

A sandbox that is **stopped and started again** gets a new token, and tokens issued before that stop no longer work — call `get_preview_link()` again to obtain a fresh one. A sandbox **resumed from a paused state keeps its existing token**, and there is no way to revoke a standard preview token. Once issued, assume it stays valid for as long as the sandbox runs.

```go
preview, err := sandbox.GetPreviewLink(ctx, 3000)
if err != nil {
    log.Fatal(err)
}
fmt.Printf("URL: %s\n", preview.URL)
fmt.Printf("Token: %s\n", preview.Token)
```

### Authentication

Authenticate by sending the token in the `x-daytona-preview-token` header:

```bash
curl -H "x-daytona-preview-token: vg5c0ylmcimr8b_v1ne0u6mdnvit6gc0" \
  https://3000-sandbox-123456.{previewDomain}
```

## Signed preview URL

The signed preview URL embeds the authentication token directly in the URL, eliminating the need for separate headers. The token persists across sandbox restarts until it expires, or is revoked manually before expiry. Set a custom expiry time for the token:

- Default: `60` seconds
- Minimum: `1` second
- Maximum: `86,400` seconds (24 hours)
- Recommended: `3600` seconds (1 hour)

> **Tip:**
> Always set the `expires_in_seconds` parameter explicitly. The default of 60 seconds is short due to security considerations. Most use cases should use at least 3600 (1 hour).

URL structure: `https://{port}-{token}.{previewDomain}`

Use signed preview URLs when sharing links with users who cannot set custom headers, embedding previews in iframes or emails, or creating time-limited shareable links.

```go
// Create a signed preview URL that expires in 3600 seconds (1 hour)
signedPreview, err := sandbox.GetSignedPreviewLink(ctx, 3000, 3600)
if err != nil {
    log.Fatal(err)
}

fmt.Printf("URL: %s\n", signedPreview.URL)   // Token is embedded in the URL
fmt.Printf("Token: %s\n", signedPreview.Token) // Can be used to revoke access

// Revoke the token before expiry if needed
if err := sandbox.ExpireSignedPreviewLink(ctx, 3000, signedPreview.Token); err != nil {
    log.Fatal(err)
}
```

### Authentication

The token is embedded in the URL itself, so no additional headers are required:

```bash
curl https://3000-<value>.{previewDomain}
```

> **Tip:**
> Port `22222` is used by the [web terminal](../platform/web-terminal.md) to access the terminal using preview URLs.

## WebSockets

Preview URLs support WebSocket connections. Daytona detects WebSocket upgrade requests and proxies them for both standard and signed preview URLs. WebSocket connections skip the [warning page](#warning-page).

| **Preview URL** | **WebSocket URL**                              | **Authentication**                         |
| --------------- | ---------------------------------------------- | ------------------------------------------ |
| Standard        | **`wss://{port}-{sandboxId}.{previewDomain}`** | **`x-daytona-preview-token`** header  |
| Signed          | **`wss://{port}-{token}.{previewDomain}`**     | None. The token is embedded in the URL |

```python
import asyncio
import websockets

async def main():
    # Standard preview URL: send the token in a header
    async with websockets.connect(
        "wss://3000-sandbox-123456.{previewDomain}",
        additional_headers={"x-daytona-preview-token": "vg5c0ylmcimr8b_v1ne0u6mdnvit6gc0"},
    ) as ws:
        await ws.send("hello")

    # Signed preview URL: no header required
    async with websockets.connect("wss://3000-<value>.{previewDomain}") as ws:
        await ws.send("hello")

asyncio.run(main())
```

## Warning page

When opening a preview link in a browser for the first time, Daytona displays a warning page. This warning informs users about potential risks of visiting the preview URL and only appears when loading the link in a browser.

To skip the warning page:

- Send the `X-Daytona-Skip-Preview-Warning: true` header
- Upgrade to [Tier 3](../platform/limits.md)
- Deploy a [custom preview proxy](../platform/custom-preview-proxy.md)

## See Also
- [Python SDK - preview](../python-sdk/preview.md)
- [TypeScript SDK - preview](../typescript-sdk/preview.md)
- [Java SDK - preview](../java-sdk/preview.md)
