# Secrets (TypeScript SDK)

Sensitive values stored apart from the sandboxes that use them.

Secrets are sensitive values, such as API keys and passwords, that are stored apart from the sandboxes whose code uses them. They let code in a sandbox authenticate to external services without writing a credential into its code or its image.

Daytona keeps the plaintext of a secret outside the sandbox, which holds an opaque placeholder in its place. A secret is an encrypted credential of one project, and its real value reaches only the services that the secret allows.

Use secrets for model-provider keys and other supported outbound HTTPS credentials instead of copying their values into sandbox files or environment variables. Limit the allowed hosts and provider permissions. Sandbox code can still use the credential on an approved host.

## Contents

- [Use cases](#use-cases)
- [Substitution scope](#substitution-scope)
- [Certificate trust](#certificate-trust)
- [Host allowlist](#host-allowlist)
- [Create a secret](#create-a-secret)
- [Use a secret in a sandbox](#use-a-secret-in-a-sandbox)
- [Get sandbox secrets](#get-sandbox-secrets)
- [Update secrets in a sandbox](#update-secrets-in-a-sandbox)
- [Verify substitution](#verify-substitution)
- [HTTP Basic Auth](#http-basic-auth)
- [Operations](#operations)
- [Permissions](#permissions)

## Use cases

Secrets let sandbox code authenticate to an HTTPS service without receiving the credential as an ordinary environment variable.

- **Model provider keys for agents.** An agent calls a model API using a placeholder instead of the plaintext key. Substitution occurs only for allowed hosts. Response scrubbing covers the forms described below.

- **Third-party HTTPS APIs.** A sandbox calls source-control or payment APIs with a placeholder credential. The proxy substitutes it in eligible HTTPS request lines, header values, and bodies, subject to the limits below.

- **Untrusted code.** Code from users or agents uses a credential, and the host allowlist limits where the value can go. A request to any other host carries only the placeholder.

- **Credentials outside images and snapshots.** The sandbox holds only a placeholder, so source code, images, and snapshots carry no plaintext.

- **Shared credentials without shared values.** A member needs both the secrets read permission and the sandbox write permission to attach a secret. The API returns metadata, never the stored value.

## Substitution scope

Substitution scope is the part of the outbound traffic of a sandbox in which the placeholder of a secret is replaced with its real value. Any request outside the scope leaves the sandbox with the placeholder in place of the real value of the secret.

The substitution scope of a secret in a sandbox is the whole of each HTTPS request that the sandbox sends to an allowed host. A substituted value reaches only the real destination host, whatever the code in the sandbox claims about the destination.

Send the placeholder over HTTPS wherever the destination service expects the credential, in a header or in the body. For a service that expects a username and password, follow [HTTP Basic Auth](#http-basic-auth). The code then authenticates as if it held the real value.

| **Case**                             | **Behavior**                                                                                                                                                  |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Request parts**                    | Placeholders are replaced in the request line and query string, in every header, and in the body. Substitution is a literal replacement, so send the placeholder unmodified. |
| **Cleartext HTTP**                   | A plain `http://` destination cannot be authenticated, so the placeholder is forwarded intact, even to an allowed host.                                       |
| **Bodies over 1 MiB**                | The entire request body passes through without substitution, including placeholders within its first 1 MiB. Request-line and header substitution still apply. |
| **Transformed placeholders**         | A placeholder that a tool encodes before sending is not replaced. The exception is the Base64 credentials of a Basic `Authorization` or `Proxy-Authorization` header, which the proxy decodes before it replaces placeholders, as in [HTTP Basic Auth](#http-basic-auth). |
| **Hosts outside the allowlist**      | Once a sandbox has a secret attached, its traffic on ports 80 and 443 to every host passes through the proxy, not only traffic to the allowed hosts of its secrets. Interception starts with the first attached secret, stops when the last one is detached, and cannot be limited to the allowed hosts. A [network policy](./network-limits.md) with a domain allow list routes the same traffic through the proxy without secrets. |
| **Requests to an allowed host**     | The allowlist limits where the value goes, not what the code sends to an allowed host. The code can put the placeholder in any header, including one that the host logs, and can send other credentials to that host. |
| **Other ports**                      | Traffic on any port other than 80 and 443, such as 8443, does not pass through the proxy and carries the placeholder as-is.                                    |
| **Responses**                        | For allowed hosts, the proxy replaces literal values and recognized URL-encoded or JSON-escaped forms with placeholders in HTTP status, headers, bodies, and trailers. Recognized Base64 and hex forms are redacted. Body matching of these encodings requires a value of at least 16 bytes. Unsupported body content encodings return `502`. |
| **Response scrubbing limits**        | Scrubbing does not cover arbitrary transformations or values split across separate responses. Git smart HTTP response bodies pass through unscrubbed when the request carried no substituted secret. An allowed service can still disclose a credential in a form the scrubber does not recognize. |
| **HTTP/2**                           | The proxy speaks HTTP/1.1 and does not offer `h2` during ALPN, so a client that offers HTTP/1.1 and HTTP/2 negotiates HTTP/1.1, and a client that offers only HTTP/2, such as a gRPC client, fails the handshake. Set such a client to HTTP/1.1, or run it in a sandbox that has neither secrets nor a domain allow list. |
| **Certificate-pinned clients**       | A client that pins a different certificate or public key rejects the leaf of the proxy, so the handshake fails and the request does not reach the destination. Run such a client in a sandbox that has neither secrets nor a domain allow list. |
| **Encrypted Client Hello**           | A client that uses Encrypted Client Hello is not supported, and its request does not reach the destination.                                                   |
| **HTTP/3**                           | A sandbox with secrets blocks UDP port 443, so HTTP/3 clients fall back to TLS over TCP and are substituted normally. A client that requires HTTP/3 works only in a sandbox that has neither secrets nor a domain allow list. |
| **Another host on a TLS connection** | A request for a host other than the SNI host of its TLS connection returns `403`.                                                                             |
| **Headers the code does not send**   | The proxy replaces placeholders only in the request the code sends and never adds a header, so the code sets the header that carries the secret. |
| **WebSockets**                       | Substitution and response scrubbing cover the HTTP upgrade handshake, not the WebSocket frames that follow it. |
| **Local signing and other protocols** | Native database protocols, SSH, and local HMAC or JWT signing cannot use placeholder substitution. Keep credentials for these operations on a trusted backend. |

## Certificate trust

Certificate trust is the set of certificate authorities that the TLS clients in a sandbox accept when they verify the certificate of a server. A client that does not trust the authority behind a certificate fails its TLS handshake with that server.

The certificate trust of a sandbox with secrets includes the certificate authority of its outbound proxy, so its TLS clients see a certificate from that authority for each HTTPS destination. Clients that read the trust store of the sandbox accept those certificates without any change.

Rely on the certificate trust of the sandbox in every TLS client that sends a secret, and keep certificate verification on. For a client that reads only its own trust store, use the files and variables below. Each request then reaches its service over a verified connection.

| **File**                     | **Contents**                                       |
| ---------------------------- | -------------------------------------------------- |
| **`/etc/rlp/ca.pem`**        | The proxy CA certificate.                          |
| **`/etc/rlp/ca-bundle.pem`** | The system root bundle with the proxy CA appended. |

| **Variable**            | **Value**                 | **Read by**              |
| ----------------------- | ------------------------- | ------------------------ |
| **`SSL_CERT_FILE`**     | `/etc/rlp/ca-bundle.pem`  | OpenSSL-based clients    |
| **`REQUESTS_CA_BUNDLE`**| `/etc/rlp/ca-bundle.pem`  | Python `requests`, `httpx` |
| **`CURL_CA_BUNDLE`**    | `/etc/rlp/ca-bundle.pem`  | `curl`                   |
| **`NODE_EXTRA_CA_CERTS`**| `/etc/rlp/ca.pem`        | Node.js                  |
| **`GIT_SSL_CAINFO`**    | `/etc/rlp/ca-bundle.pem`  | `git` over HTTPS         |
| **`DENO_CERT`**         | `/etc/rlp/ca-bundle.pem`  | Deno                     |

## Host allowlist

A host allowlist is the set of hosts that a credential may be sent to. A request to any other host goes out without the credential, so code that sends it to an unlisted host learns nothing.

The host allowlist of a secret is part of every secret, and it applies in each sandbox that the secret is attached to. It decides only whether the placeholder is replaced and blocks no traffic, so a request to any other host still leaves the sandbox.

List only the hosts that a secret requires when you [create a secret](#create-a-secret) or [update a secret](#update-a-secret). To restrict which hosts a sandbox can reach at all, set a [network policy](./network-limits.md) instead. A credential then reaches only the services that need it.

| **Rule**                | **Description**                                                                                                                                                                       |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Hosts only**          | Use hostnames of up to 253 characters made of letters, digits, dots, and hyphens, with at least two labels, such as `example.com`; entries with a scheme, path, port, whitespace, a leading dot, or an empty label, single-label hosts such as `localhost`, and IP addresses are rejected with `400`. |
| **Wildcards supported** | Prefix a host with `*.` to allow its subdomains. The base domain itself does not match, and the part after `*.` cannot be a public suffix such as `com` or `co.uk`.                 |
| **Any host alone**      | `*` must be the only entry. A list that combines `*` with other entries is rejected with `400`.                                                                                     |
| **Normalization**       | Entries are stored in lowercase, one trailing dot is removed, and duplicates are removed in input order. Host matching ignores letter case and one trailing dot. |
| **Scope tightly**       | List only the hosts the secret requires. A wildcard that allows every host also allows a host that code in the sandbox controls.                                                                                                                                             |
| **Provider permissions** | An allowed host does not restrict API operations or charges. Set the provider's credential scopes and spending limits separately. |

| **Valid example**  | **Value**                                                     |
| ------------------ | ------------------------------------------------------------- |
| **Single host**    | `["api.example.com"]`                                         |
| **Wildcard host**  | `["*.example.com"]`                                           |
| **Multiple hosts** | `["api.example.com", "*.example.org", "service.example.net"]` |

## Create a secret

Create a secret to store a credential that sandboxes can use without reading it. Creation stores a named credential apart from the code and the images that use it.

1. Go to [Daytona Secrets ↗](https://app.daytona.com/dashboard/secrets)
2. Click **Create Secret**
3. Enter the name
4. Enter the value
5. Enter the allowed domains
6. Click **Create**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

await daytona.v2.secrets.set('MY_API_KEY', 'secret-value', { // [!code highlight] [!code word:secrets.set:1]
  description: 'Example API key', // [!code highlight]
  allowedDomains: ['api.example.com'], // [!code highlight]
  ifNotExists: true, // [!code highlight]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the secret name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** a letter or underscore, followed by letters, digits, underscores, and hyphens |
| `value` | Sets the secret value.<br />**Required**<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB |
| `allowedDomains` | Sets the hosts that the secret may be sent to.<br />**Required**<br />**Minimum:** 1 host<br />**Maximum:** 50 hosts<br />**Format:** hostnames, or an asterisk and a period followed by a hostname to match its subdomains<br />**Value:** `['*']` for any verified host |
| `description` | Sets the description.<br />**Default:** the stored description<br />**Maximum:** 1 KiB<br />**Value:** `''` for no description |
| `ifNotExists` | Makes the write create-only.<br />**Default:** `false` |

> **Notes:**
>
> - **Compatibility:** A key that signs requests instead of being sent in them, such as an AWS secret access key, cannot work as a value, because the client signs with the placeholder. Store an AWS access key pair as an `aws` secret through the [API](#create-a-secret), or mount an S3 bucket as an [external bucket volume](./volumes.md#external-bucket-volumes).
> - **Effects:** The response holds the metadata of the secret and never its value, and no later request returns the value.

## Use a secret in a sandbox

Use a secret in a sandbox to let its code authenticate with a placeholder instead of the stored value. Each attachment names a secret in the same project and can select the environment variable that holds its placeholder.

| **Case**                                         | **Attached secrets**                                                                                                     |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| **Snapshot restore or fork**                     | The secrets the source had at memory capture, under the same placeholders.                                              |
| **Secret deleted since capture**                 | The deleted secret is not attached, and the copy reports a partial capture.                                             |
| **Caller without the secrets read permission**   | No secrets are attached, and the copy reports a partial capture.                                                        |
| **Snapshot taken before secrets were recorded**  | No secrets are attached, and the [capture status](#get-sandbox-secrets) of the copy reports this case.                  |

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Open the **Environment** section
4. Select the secret
5. Click **Create Sandbox**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const sandbox = await daytona.v2.create({ // [!code highlight]
  secrets: ['MY_API_KEY'], // [!code highlight] [!code word:secrets:1]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `secrets` | Attaches project secrets by name at sandbox create.<br />**Maximum:** 64 secrets<br />**Format:** secret names, or objects with a name and an optional env, the environment variable that the secret is injected under, which defaults to the name<br />**Only with:** an env for each name that holds a hyphen, or that starts with RLP_ or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START |

> **Notes:**
>
> - **Effects:** Each secret appears in the sandbox as an environment variable that holds a placeholder, named after the secret unless the request names another variable, so the code sends that variable unmodified where the service expects the credential.

## Get sandbox secrets

Get sandbox secrets to see which secrets are attached to a sandbox and whether the sandbox has applied them. A get reads the current state of a resource and changes nothing on the server.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ secrets: ['MY_API_KEY'] })

const info = await sandbox.getSecrets() // [!code highlight] [!code word:getSecrets:1]
console.log(info.secrets, info.status, info.etag)
```

> **Notes:**
>
> - **Effects:** The result holds the revision tag that the next update of the sandbox secrets requires. Its status stays `pending` until the sandbox applies the latest change.

## Update secrets in a sandbox

Update secrets in a sandbox to attach or detach secrets after the sandbox is created. A full update replaces the whole set with the one in the request, so an item left out is removed.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ secrets: ['MY_API_KEY'] })

const current = await sandbox.getSecrets() // [!code highlight] [!code word:getSecrets:1]
const updated = await sandbox.replaceSecrets( // [!code highlight] [!code word:replaceSecrets:1]
  ['MY_API_KEY', 'GITHUB_TOKEN'], // [!code highlight]
  { ifMatch: current.etag }, // [!code highlight]
) // [!code highlight]
console.log(updated.status) // pending until the sandbox applies the change
```

| **Parameter** | **Description** |
| --- | --- |
| `secrets` | Sets the full list of project secrets attached to the sandbox.<br />**Required**<br />**Maximum:** 64 secrets<br />**Format:** secret names without duplicates, or objects with a name and an optional env, the environment variable that the secret is injected under, which keeps an existing alias or defaults to the name, and only the current alias for a secret that is already attached<br />**Value:** `[]` for no secrets<br />**Only with:** an env for each newly attached name that holds a hyphen, or that starts with RLP_ or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START |
| `ifMatch` | Sets the revision tag from the last read.<br />**Required**<br />**Format:** the etag of the last getSecrets() or replaceSecrets() result |

> **Notes:**
>
> - **Effects:** The sandbox applies the change in the background, so wait until the status is `applied` before you rely on it. Running processes keep their environment, and only processes started afterward see a newly attached secret.
> - **Recovery:** If the revision tag is stale, get the sandbox secrets again and retry with the new tag.

## Verify substitution

Verify substitution to confirm that a secret reaches an allowed host in the requests from a sandbox. A verification calls the real service with the secret and checks whether the service accepts or rejects the request.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

await daytona.v2.secrets.set('GITHUB_TOKEN', 'ghp_your_real_token', { // [!code highlight] [!code word:secrets.set:1]
  allowedDomains: ['api.github.com'], // [!code highlight]
}) // [!code highlight]

const sandbox = await daytona.v2.create({ // [!code highlight]
  secrets: ['GITHUB_TOKEN'], // [!code highlight] [!code word:secrets:1]
}) // [!code highlight]

const response = await sandbox.process.run( // [!code highlight] [!code word:process.run:1]
  'curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $GITHUB_TOKEN" https://api.github.com/user' // [!code highlight]
) // [!code highlight]
console.log(response.output) // 200 proves substitution works
```

| **Parameter** | **Description** |
| --- | --- |
| `allowedDomains` | Sets the hosts that the secret may be sent to.<br />**Required**<br />**Minimum:** 1 host<br />**Maximum:** 50 hosts<br />**Format:** hostnames, or an asterisk and a period followed by a hostname to match its subdomains<br />**Value:** `['*']` for any verified host |
| `secrets` | Attaches project secrets by name at sandbox create.<br />**Maximum:** 64 secrets<br />**Format:** secret names, or objects with a name and an optional env, the environment variable that the secret is injected under, which defaults to the name<br />**Only with:** an env for each name that holds a hyphen, or that starts with RLP_ or DAYTONA_, other than DAYTONA_API_URL, DAYTONA_OTEL_ENDPOINT, and DAYTONA_DOCKER_START |

> **Notes:**
>
> - **Effects:** The service response holds the placeholder in place of the value, so the status code, not the body, shows whether substitution worked.

## HTTP Basic Auth

HTTP Basic Auth carries a Base64-encoded username and password in an Authorization header. Daytona decodes Basic credentials in Authorization and Proxy-Authorization, substitutes allowed placeholders, and re-encodes them. The examples store an entire pre-encoded credential as another supported option.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const payload = Buffer.from('username:password').toString('base64') // [!code highlight] [!code word:toString('base64'):1]

await daytona.v2.secrets.set('BASIC_AUTH', payload, { // [!code highlight] [!code word:secrets.set:1]
  allowedDomains: ['api.example.com'], // [!code highlight]
}) // [!code highlight]

const sandbox = await daytona.v2.create({ // [!code highlight]
  secrets: ['BASIC_AUTH'], // [!code highlight] [!code word:secrets:1]
}) // [!code highlight]

const response = await sandbox.process.run( // [!code highlight] [!code word:process.run:1]
  'curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Basic $BASIC_AUTH" https://api.example.com/protected' // [!code highlight]
) // [!code highlight]
console.log(response.output)
```

### Git over HTTPS

Git over HTTPS authenticates each request to a remote repository with HTTP Basic Auth: a username and a token, Base64-encoded in the Authorization header. Hosts such as GitHub accept a personal access token as the password.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const payload = Buffer.from('x-access-token:YOUR_GITHUB_TOKEN').toString('base64') // [!code highlight] [!code word:toString('base64'):1]

await daytona.v2.secrets.set('GIT_AUTH', payload, { // [!code highlight] [!code word:secrets.set:1]
  allowedDomains: ['github.com'], // [!code highlight]
}) // [!code highlight]

const sandbox = await daytona.v2.create({ // [!code highlight]
  secrets: ['GIT_AUTH'], // [!code highlight] [!code word:secrets:1]
}) // [!code highlight]

const response = await sandbox.process.run( // [!code highlight] [!code word:process.run:1]
  'git -c http.extraHeader="Authorization: Basic $GIT_AUTH" clone https://github.com/your-org/private-repo.git' // [!code highlight]
) // [!code highlight]
console.log(response.output)
```

## Operations

Operations on secrets act on secrets that already exist in a project. They read the metadata of stored secrets and change or remove the ones a project no longer needs.

### List secrets

List secrets to find the secrets of a project by name. A paginated list returns a large collection in pages, and each page continues where the previous one ended.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const secrets = await daytona.v2.secrets.list() // [!code highlight] [!code word:secrets.list:1]
secrets.items.forEach((secret) => console.log(secret.name))
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

> **Notes:**
>
> - **Effects:** Results can lag briefly behind a change, so get a secret by name when you need its current state.

##### Iterate over all secrets

Iterate over all secrets to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

for await (const secret of daytona.v2.secrets.iter()) { // [!code highlight] [!code word:secrets.iter:1]
  console.log(secret.name, secret.allowedDomains)
}
```

> **Notes:**
>
> - **Effects:** Results can lag briefly behind a change, so get a secret by name when you need its current state.

### Search secrets

Search secrets to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

1. Go to [Daytona Secrets ↗](https://app.daytona.com/dashboard/secrets)
2. Enter the query in the search field

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const page = await daytona.v2.secrets.search({ q: 'openai', sort: 'updated_at', order: 'desc' }) // [!code highlight] [!code word:secrets.search:1]
for (const secret of page.items) {
  console.log(secret.name, secret.allowedDomains)
}
```

| **Parameter** | **Description** |
| --- | --- |
| `allowedDomain` | Matches the secrets that allow this host exactly. |
| `cursor` | Continues from a previous page.<br />**Format:** the nextCursor of a previous page with the same filters and sort |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |
| `name` | Matches one secret name exactly. |
| `namePrefix` | Matches the names that start with this prefix, with letter case. |
| `order` | Sets the sort order.<br />**Default:** `'asc'`<br />**Value:** `asc` or `desc` |
| `q` | Matches free text against any part of the name or the description, ignoring letter case. |
| `sort` | Sets the sort field.<br />**Default:** `'name'`<br />**Value:** `name`, `created_at`, or `updated_at` |

> **Notes:**
>
> - **Effects:** Results can lag briefly behind a change, so get a secret by name when you need its current state.

### Get a secret

Get a secret to read its details by name. A get reads one resource by its identifier and changes nothing on the server.

1. Go to [Daytona Secrets ↗](https://app.daytona.com/dashboard/secrets)
2. Enter the name in the search field

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const secret = await daytona.v2.secrets.get('MY_API_KEY') // [!code highlight] [!code word:secrets.get:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the secret to get by name.<br />**Required** |

### Update a secret

Update a secret to change its value or the hosts it may be sent to. An update overwrites the stored fields of an existing resource and keeps its identifier.

1. Go to [Daytona Secrets ↗](https://app.daytona.com/dashboard/secrets)
2. Click **⋯** next to the secret
3. Click **Edit**
4. Enter the new value in **New Value**
5. Enter the allowed domains in **Allowed Domains**
6. Click **Save**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

await daytona.v2.secrets.set('MY_API_KEY', 'new-secret-value', { // [!code highlight] [!code word:secrets.set:1]
  allowedDomains: ['api.example.com', '*.example.com'], // [!code highlight]
}) // [!code highlight]
```

| **Parameter** | **Description** |
| --- | --- |
| `value` | Sets the new secret value.<br />**Required**<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB |
| `allowedDomains` | Sets the hosts that the secret may be sent to.<br />**Required**<br />**Minimum:** 1 host<br />**Maximum:** 50 hosts<br />**Format:** hostnames, or an asterisk and a period followed by a hostname to match its subdomains<br />**Value:** `['*']` for any verified host |
| `description` | Sets the description.<br />**Default:** the stored description<br />**Maximum:** 1 KiB<br />**Value:** `''` for no description |

> **Notes:**
>
> - **Effects:** Running sandboxes that have the secret attached use the new value and hosts without a restart. A running sandbox that uses the secret for its [proxy credentials](./network-limits.md#proxy-with-credentials) keeps the previous value until its next start, resume, or network policy update.

##### Update part of a secret

Update part of a secret to change only some of its fields and keep the rest. A partial update sends only the fields it changes, and the stored values of the other fields stay as they are.

**API:**

```bash
# Without value or aws, every host must already be allowed by the stored hosts
curl 'https://api.daytona.com/secrets/MY_API_KEY' \
  --request PATCH \
  --header 'Authorization: Bearer YOUR_API_KEY' \
  --header 'Content-Type: application/json' \
  --data '{
  "allowed_domains": ["api.example.com"],
  "description": "Example API key"
}'
```

| **Field** | **Description** |
| --- | --- |
| `allowed_domains` | Sets the hosts that the secret may be sent to.<br />**Default:** the stored hosts<br />**Minimum:** 1 host<br />**Maximum:** 50 hosts<br />**Format:** hostnames, or an asterisk and a period followed by a hostname to match its subdomains<br />**Value:** `["*"]` for any verified host |
| `description` | Sets the description.<br />**Default:** the stored description<br />**Maximum:** 1 KiB<br />**Value:** `null` for no description |
| `value` | Sets the new secret value.<br />**Default:** the stored value<br />**Maximum:** 64 KiB<br />**Only with:** a `value` secret |

> **Notes:**
>
> - **Effects:** Running sandboxes that have the secret attached use the new value and hosts without a restart. A running sandbox that uses the secret for its [proxy credentials](./network-limits.md#proxy-with-credentials) keeps the previous value until its next start, resume, or network policy update.

### Delete a secret

Delete a secret to remove a credential that the project no longer needs. Deletion removes a resource permanently, together with the data stored only in it.

1. Go to [Daytona Secrets ↗](https://app.daytona.com/dashboard/secrets)
2. Click **⋯** next to the secret
3. Click **Delete**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

await daytona.v2.secrets.delete('MY_API_KEY') // [!code highlight] [!code word:secrets.delete:1]
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the secret to delete by name.<br />**Required** |

> **Notes:**
>
> - **Prerequisites:** The secret must be detached from every sandbox and bucket volume.
> - **Recovery:** If the request is refused just after the last sandbox that used the secret is deleted, retry it after a minute.

## Permissions

Secrets are scoped to a project. A secret needed by two projects must be stored in each. Access is governed by three permissions, which you can grant to an [organization role](./organizations.md) or an [API key](./api-keys.md).

Attaching a secret when creating a sandbox requires the secrets read permission in addition to the sandbox write permission, and getting the secrets of a sandbox requires the sandbox read permission as well. The dashboard enforces the same project-scoped permissions as the API: a member whose role lacks the secrets write permission does not see the create and edit actions, and one without the secrets delete permission does not see the delete action.

The [audit logs](./audit-logs.md) record creates, updates, and deletes by secret name, never value.

| **Permission**      | **Grants**                                       |
| ------------------- | ------------------------------------------------ |
| **`read:secrets`**  | List and get secret metadata, never values       |
| **`write:secrets`** | Create and update secrets                        |
| **`delete:secrets`** | Delete secrets                                   |
