# Preview URLs (TypeScript SDK)

Access services running in your sandboxes through preview URLs.

Preview URLs are addresses that route HTTP requests from outside a sandbox to a service that listens on a port inside it. A preview URL makes a web server or an API in the sandbox reachable from a browser or another service.

Daytona assigns a preview URL to each exposed port of a sandbox, under the preview domain of the sandbox's region. The process that listens for HTTP traffic on that port answers requests to the URL. The URL stays the same across stops and starts of the sandbox, until the port is unexposed or the sandbox is deleted.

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

- **Web application previews.** A web server that an agent or a developer starts in the sandbox opens in a browser. Members of the organization sign in through the browser to reach a private port. Any process that listens for HTTP traffic on a port from 1 to 65535, other than the sandbox daemon ports 2280, 2281, and 22220, can be previewed once its port is exposed.

- **Shareable links.** A signed preview URL carries its token, so anyone with the link reaches the service without headers. Each link is valid for one port and expires at a set time. Revoking signed links revokes every signed link of the sandbox, on every port, and links created afterwards work. The expiry ranges from 1 second to 7 days, with a default of 60 seconds.

- **API and webhook tests.** An HTTP API in the sandbox receives requests from external clients and services. A public port accepts requests from services that cannot send a credential. Clients that control their HTTP headers use the standard preview URL and send the token in a header.

- **Real-time applications.** WebSocket connections and streaming responses pass through preview URLs. Authenticated streams count as activity and reset the idle timeout. A browser WebSocket client cannot set headers, so it passes a sandbox access token as the daytona_token query parameter.

- **Custom domains.** A proxy you run in front of preview URLs serves them on your own domain, with your own authentication and error pages. The proxy forwards each request to the standard preview URL with a credential, even for public ports, so the traffic counts as activity. Daytona strips the credential headers before the request reaches the sandbox.

## Expose ports

Expose ports to make a service in a sandbox reachable from outside it. Exposing a port gives a service in a sandbox an outside address that routes requests to the port.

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
const endpoint = await sandbox.ports.expose(3000, { public: true });
console.log(endpoint.url);

// Change visibility of an already exposed port
await sandbox.ports.expose(3000, { public: false });
```

| **Parameter** | **Description** |
| --- | --- |
| `port` | Sets the sandbox port to expose.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535`<br />**Format:** a TCP port other than the sandbox daemon ports 2280, 2281, and 22220 |
| `public` | Makes the endpoint public.<br />**Default:** `false` |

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

const previewInfo = await sandbox.ports.previewLink(3000);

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

### Browser sign-in

Browser sign-in is a login flow in which a page that needs a credential redirects the browser to a sign-in page and back. The browser then keeps a session cookie for later requests.

A browser sign-in to a sandbox preview is a session of one user, kept in a cookie scoped to that preview hostname. The session is bound to one sandbox and one port, so it does not carry over to other ports or sandboxes.

Open a private preview URL in a browser without a credential to sign in with your account. To share a preview with people who have no account, [create a signed preview URL](#create-signed-preview-urls) instead. Removing a member revokes the session only when its session token is next refreshed.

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
const signedLink = await sandbox.ports.signedPreviewLink(3000, { expiresInSeconds: 3600 });

console.log(`URL: ${signedLink.url}`);  // Token is embedded in the URL
console.log(`Token: ${signedLink.token}`);
console.log(`Expires at: ${signedLink.expiresAt}`);

// Use directly, no headers needed
const response = await fetch(signedLink.url);

// Revoke every signed URL of the sandbox, on every port, before expiry if needed
await sandbox.ports.expireSignedPreviewLinks();
```

| **Parameter** | **Description** |
| --- | --- |
| `port` | Sets the sandbox port the signed URL opens.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535`<br />**Format:** a TCP port other than the sandbox daemon ports 2280, 2281, and 22220 |
| `expiresInSeconds` | Sets the lifetime of the signed URL in seconds.<br />**Default:** `60`<br />**Minimum:** `1`<br />**Maximum:** the deployment cap, `604800` by default |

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
  const page = await sandbox.ports.listEndpoints({ limit: 50, cursor });
  for (const endpoint of page.items) {
    console.log(endpoint.port, endpoint.public, endpoint.url, endpoint.createdAt);
  }
  cursor = page.nextCursor; // undefined on the last page
} while (cursor);

// Or iterate over every endpoint without handling page cursors
for await (const endpoint of sandbox.ports.iterEndpoints()) {
  console.log(endpoint.port, endpoint.public, endpoint.url);
}
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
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

await sandbox.ports.unexpose(3000);
```

| **Parameter** | **Description** |
| --- | --- |
| `port` | Sets the exposed port to remove.<br />**Required**<br />**Minimum:** `1`<br />**Maximum:** `65535` |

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
const ports = await sandbox.ports.list()
console.log(ports.items)

// Check one port (3000 to 9999)
if (await sandbox.ports.isInUse(3000)) {
  const link = await sandbox.ports.previewLink(3000)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `port` | Sets the port that isInUse() checks for a listener.<br />**Required**<br />**Minimum:** `3000`<br />**Maximum:** `9999` |

## Sandbox activity

Sandbox activity is the traffic that marks a sandbox as in use and resets its idle timer. An idle timer stops unused resources: each sign of use restarts it, and it acts when it runs out. Platforms use idle timers so that forgotten resources stop consuming compute, while resources that are still in use keep running.

The activity of a sandbox is the authenticated preview traffic that reaches it, and each request of that traffic resets the idle timer of the sandbox. An HTTP request counts for as long as it stays open, while a WebSocket counts only while its client sends data.

Authenticate preview requests and streams, including WebSockets, to reset the [idle timeout](./lifecycle.md#timeouts) of their sandbox. Send any [credential](#authenticate-requests) that preview URLs accept, such as the token of a signed preview URL or a [browser sign-in](#browser-sign-in) session. An authenticated request wakes a sandbox that is not running when possible, but fails while it starts or when it cannot be woken.

## Use your own proxy

Use your own proxy to serve previews on a custom domain with your own authentication and error pages. A reverse proxy accepts requests on its own domain and forwards each one to the backend server that it selects from the incoming request.

A proxy in front of sandbox previews is a reverse proxy that runs outside the platform, on a domain of its owner. It resolves the sandbox and port of each request on that domain and forwards the request to their standard preview URL.

Place your own proxy in front of preview URLs when previews must appear under your own domain. Send a credential with every forwarded request, even to public endpoints, so that proxy traffic counts as [sandbox activity](#sandbox-activity). Credentials are stripped before the request reaches the sandbox.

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
