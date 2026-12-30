# Preview URLs (TypeScript SDK)

Access services running in a sandbox from a browser or another service.

Preview URLs are addresses that route HTTP requests from outside a sandbox to a service that listens on a port inside it. A preview URL makes a web server or an API in the sandbox reachable from a browser or another service.

Daytona assigns a preview URL to each exposed port of a sandbox. The process that listens for HTTP traffic on that port answers requests to the URL, and the URL belongs to that one port of that one sandbox.

Use preview URLs to open a web application that an agent or a developer starts in a sandbox, or to share a link with people who have no account. To serve previews on your own domain, with your own authentication and error pages, place your own proxy in front of preview URLs.

## Contents

- [Use cases](#use-cases)
- [Expose ports](#expose-ports)
- [Create standard preview URLs](#create-standard-preview-urls)
- [Create signed preview URLs](#create-signed-preview-urls)
- [Port operations](#port-operations)
- [Sandbox activity](#sandbox-activity)
- [Use your own proxy](#use-your-own-proxy)
- [Permissions](#permissions)

## Use cases

Preview URLs make a service in a sandbox reachable over HTTP from outside the sandbox.

- **Web application previews.** A web server that an agent or a developer starts in the sandbox opens in a browser. Any process that listens for HTTP traffic can be previewed once its port is exposed.

- **Shareable links.** A signed preview URL carries its token, so anyone with the link reaches the service without headers.

- **API and webhook tests.** An HTTP API in the sandbox receives requests from external clients and services. A public port accepts requests from services that cannot send a credential.

- **Real-time applications.** WebSocket connections and streaming responses pass through preview URLs.

- **Custom domains.** A proxy you run in front of preview URLs serves them on your own domain, with your own authentication and error pages.

## Expose ports

Expose ports to make a service in a sandbox reachable from outside it. Anyone who can use an exposed agent UI can exercise its attached credentials. Use a private preview and narrowly scoped provider keys. Outbound [secrets](./secrets.md) do not authenticate incoming preview requests.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Previews** tab
4. Click **Expose port**
5. Enter the port
6. Click **Expose**

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();

// Expose a port publicly
// [!code word:public:1]
const endpoint = await sandbox.ports.expose(3000, { public: true }); // [!code highlight] [!code word:ports.expose:1]
console.log(endpoint.url);

// Change visibility of an already exposed port
// [!code word:public:1]
await sandbox.ports.expose(3000, { public: false }); // [!code highlight] [!code word:ports.expose:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `port` | Sets the sandbox port to expose.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535`<br />**Format:** a TCP port other than the sandbox daemon ports 2280, 2281, and 22220 |
| `public` | Makes the endpoint public.<br />**Default:** `false` |

> **Notes:**
>
> - **Effects:** Requests to the preview URL of a public port do not count as sandbox activity and do not wake the sandbox, with or without a credential, so keep the port private when the traffic must keep the sandbox running. The preview URL of the port stays the same across stops and starts of the sandbox, until the port is unexposed or the sandbox is deleted.

## Create standard preview URLs

Create standard preview URLs to reach a service in a sandbox from code that controls its HTTP headers. A URL that carries no credential relies on a separate token in each request.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Previews** tab
4. Copy the URL of the port

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();

const previewInfo = await sandbox.ports.previewLink(3000); // [!code highlight] [!code word:ports.previewLink:1]

console.log(`URL: ${previewInfo.url}`);
console.log(`Token: ${previewInfo.token}`);

// Use with fetch
const response = await fetch(previewInfo.url, {
  headers: { 'x-daytona-preview-token': previewInfo.token }
});
```

| **Parameter** | **Description** |
| --- | --- |
| `port` | Sets the sandbox port to preview.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535`<br />**Format:** a TCP port other than the sandbox daemon ports 2280, 2281, and 22220 |

> **Notes:**
>
> - **Compatibility:** WebSocket clients connect to the URL with the `wss` scheme and send the token in the same header.
> - **Limits:** The token expires after 1 hour, so create a new preview URL before then.
> - **Effects:** The request exposes the port as private when it is not exposed yet. For a public port, the token is empty.

### Authenticate requests

Authenticate requests to reach a private preview endpoint. An authenticated request carries a credential that the server checks before it forwards the request to the service.

**CLI:**

```bash
# Send the standard preview token in a header
curl -H "x-daytona-preview-token: 2fa41c900320a20409fd42dbc5629d38" \
  'https://3000-{sandboxUuid}.{previewDomain}'

# Pass a sandbox access token in the query string from a client that cannot set headers
curl 'https://3000-{sandboxUuid}.{previewDomain}/?daytona_token=<SANDBOX_ACCESS_TOKEN>'
```

| **Flag** | **Description** |
| --- | --- |
| `daytona_token` | Sets a sandbox access token from a client that cannot set headers. |
| `-H` | Sets a request header. |
| `x-daytona-preview-token` | Sets the standard preview token. |

> **Notes:**
>
> - **Compatibility:** WebSocket clients send the credential the same way, and a browser WebSocket client passes it in daytona_token.
> - **Effects:** The proxy removes the credential before the request reaches the service. Each authenticated request counts as sandbox activity and resets the idle timeout.

### Browser sign-in

Browser sign-in is a login flow in which a page that needs a credential redirects the browser to a sign-in page and back. The browser then keeps a session cookie for later requests.

A browser sign-in to a sandbox preview is a session of one user. The session belongs to one port of one sandbox, so it does not carry over to other ports or sandboxes.

Open a private preview URL in a browser without a credential to sign in with your account. To share a preview with people who have no account, [create a signed preview URL](#create-signed-preview-urls) instead. Members then reach private previews without handling any token.

| **Path**                | **Description**                     |
| ----------------------- | ----------------------------------- |
| `/.daytona-auth/accept` | Completes the sign-in.              |
| `/.daytona-auth/logout` | Ends the session for that hostname. |

| **Request without a credential**                                                                  | **Response**        |
| ------------------------------------------------------------------------------------------------- | ------------------- |
| GET or HEAD request whose Sec-Fetch-Mode header is navigate                                       | Redirect to sign in |
| GET or HEAD request without Sec-Fetch-Mode, with text/html in Accept and no X-Requested-With header | Redirect to sign in |
| Any other request, including API calls, fetch requests, and SDKs                                  | 401                 |

## Create signed preview URLs

Create signed preview URLs to share a link that works without headers. A signed URL embeds its credential in the address, so anyone with the link can use it until it expires or is revoked.

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();

// Create a signed preview URL that expires in 3600 seconds (1 hour)
const signedLink = await sandbox.ports.signedPreviewLink(3000, { expiresInSeconds: 3600 }); // [!code highlight] [!code word:ports.signedPreviewLink:1]

console.log(`URL: ${signedLink.url}`);  // Token is embedded in the URL
console.log(`Token: ${signedLink.token}`);
console.log(`Expires at: ${signedLink.expiresAt}`);

// Use directly, no headers needed
const response = await fetch(signedLink.url);

// Revoke every signed URL of the sandbox, on every port, before expiry if needed
await sandbox.ports.expireSignedPreviewLinks(); // [!code highlight] [!code word:ports.expireSignedPreviewLinks:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `port` | Sets the sandbox port the signed URL opens.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535`<br />**Format:** a TCP port other than the sandbox daemon ports 2280, 2281, and 22220 |
| `expiresInSeconds` | Sets the lifetime of the signed URL in seconds.<br />**Default:** `60`<br />**Minimum:** `1`<br />**Maximum:** the deployment cap, `604800` by default |

> **Notes:**
>
> - **Compatibility:** WebSocket clients connect to the URL with the `wss` scheme and no header.
> - **Effects:** The request exposes the port as private when it is not exposed yet.

### Token validation

Token validation is the check a server runs on a credential before it serves a request. A server that validates on every request rejects a token once it stops being valid.

**CLI:**

```bash
curl 'https://3000-{token}.{previewDomain}'
```

## Port operations

Port operations are the reads and removals that act on the ports of a running sandbox. A port is a number that identifies one service at a network address, so several programs can share it.

### List exposed ports

List exposed ports to see which preview endpoints a sandbox has. A paginated list returns its items one page at a time, with a cursor that points to the next page.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Previews** tab

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.ports.expose(3000);

let cursor: string | undefined;
do {
  const page = await sandbox.ports.listEndpoints({ limit: 50, cursor }); // [!code highlight] [!code word:ports.listEndpoints:1]
  for (const endpoint of page.items) {
    console.log(endpoint.port, endpoint.public, endpoint.url, endpoint.createdAt);
  }
  cursor = page.nextCursor; // undefined on the last page
} while (cursor);

// Or iterate over every endpoint without handling page cursors
for await (const endpoint of sandbox.ports.iterEndpoints()) { // [!code highlight] [!code word:ports.iterEndpoints:1]
  console.log(endpoint.port, endpoint.public, endpoint.url);
}
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

### Unexpose ports

Unexpose ports to remove their preview endpoints. Unexposing a port removes its outside address, so requests from outside no longer reach it.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Previews** tab
4. Click the trash icon of the port
5. Click **Remove**

```typescript
import { Daytona } from '@daytona/sdk';

const daytona = new Daytona();
const sandbox = await daytona.v2.create();
await sandbox.ports.expose(3000);

await sandbox.ports.unexpose(3000); // [!code highlight] [!code word:ports.unexpose:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `port` | Sets the exposed port to remove.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535` |

> **Notes:**
>
> - **Effects:** New requests to the standard and signed preview URLs of the port fail, while open connections, such as WebSockets, stay open. Exposing the port again restores the URLs that have not expired.

### List listening ports

List listening ports to find which ports have a program waiting for connections inside a sandbox. A listening port is a port that a program opened to accept connections.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Previews** tab

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

// Every TCP port with a listener inside the sandbox
const ports = await sandbox.ports.list() // [!code highlight] [!code word:ports.list:1]
console.log(ports.items)

// Check one port (3000 to 9999)
if (await sandbox.ports.isInUse(3000)) { // [!code highlight] [!code word:ports.isInUse:1]
  const link = await sandbox.ports.previewLink(3000)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `port` | Sets the port that isInUse() checks for a listener.<br />**Required**<br />**Minimum:** `3000`<br />**Maximum:** `9999` |

> **Notes:**
>
> - **Effects:** The list holds every TCP port with a listener, including the sandbox daemon ports 2280, 2281, and 22220, which cannot be exposed.

## Sandbox activity

Sandbox activity is the traffic that marks a sandbox as in use and resets its idle timer. An idle timer stops unused resources: each sign of use restarts it, and it acts when it runs out. Platforms use idle timers so that forgotten resources stop consuming compute.

The activity of a sandbox is the authenticated traffic that reaches its private ports and its signed preview URLs, and each request of that traffic resets the idle timer of the sandbox. Traffic to a public port leaves the timer as it is.

Authenticate preview requests and streams to a private port to reset the [idle timeout](./lifecycle.md#idle-timeout) of their sandbox, with any [credential](#authenticate-requests) that preview URLs accept. To bring back a sandbox that has stopped, see [wake on request](./lifecycle.md#wake-on-request). A sandbox then keeps running for as long as people use its previews.

## Use your own proxy

Use your own proxy to serve previews on a custom domain with your own authentication and error pages. A reverse proxy accepts requests on its own domain and forwards each one to the backend server that it selects from the incoming request.

A proxy in front of sandbox previews is a reverse proxy that runs outside the platform, on a domain of its owner. It resolves the sandbox and port of each request on that domain and forwards the request to their standard preview URL.

Place your own proxy in front of preview URLs when previews must appear under your own domain. To keep proxied traffic counted as use, see [sandbox activity](#sandbox-activity). Visitors then see only your domain, with your own sign-in and error pages.

| **Header**                                | **Description**                         |
| ----------------------------------------- | --------------------------------------- |
| `X-Daytona-Preview-Token: {sandboxToken}` | Sends the preview token of the sandbox. |
| `Authorization: Bearer {accessToken}`     | Sends a sandbox access token.           |

## Permissions

Previews use two permissions, the read and write sandbox permissions of the project, and you can grant each of them to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

The [audit logs](./audit-logs.md) record port exposes and unexposes, and preview URL creation and revocation.

| **Permission**        | **Grants**                                                                                                    |
| --------------------- | ------------------------------------------------------------------------------------------------------------- |
| **`read:sandboxes`**  | List and get exposed ports, and open private previews in a signed-in browser                                  |
| **`write:sandboxes`** | Expose and unexpose ports, create standard and signed preview URLs, and open private previews with an API key |
