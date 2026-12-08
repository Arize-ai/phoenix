# Secrets (TypeScript SDK)

Inject project secrets into sandbox network traffic without exposing the plaintext to sandbox code.

Secrets are sensitive values, such as API keys and passwords, that are stored apart from the sandboxes whose code uses them. They let code in a sandbox authenticate to external services without writing a credential into its source, its image, or its environment.

Daytona keeps the plaintext of a secret outside the sandbox, which holds an opaque placeholder in its place. A secret is an encrypted credential of one project, and its real value appears only in outbound HTTPS requests to the hosts it allows.

Use secrets to give a sandbox an LLM API key or a database password that the code in it must never read. Attach them when you create the sandbox, or to a running sandbox later. A secret is replaced only in the requests that the code sends, so the code itself places the placeholder where the service expects the credential.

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

Secrets let sandbox code use a credential for an HTTPS service it cannot read.

- **Model provider keys for agents.** An agent calls a model API with a key it cannot read. The proxy substitutes the key only for the provider's host, so the agent cannot send it anywhere else. The proxy puts the placeholder back in the provider's responses, so a provider that echoes the key returns only the placeholder.

- **Third-party HTTPS APIs.** Tokens for source control, payment, or other APIs are substituted in each request. The plaintext stays out of files, environment variables, process arguments, and logs. The proxy replaces placeholders in the request line, every header, and the body, so the token can sit wherever the API expects.

- **Untrusted code.** Code from users or agents uses a credential, and the host allowlist limits where the value can go. A request to any other host carries only the placeholder. The proxy dials the destination itself and validates its certificate, so code that spoofs DNS, SNI, or the Host header cannot redirect the value.

- **Credentials outside images and snapshots.** The sandbox holds only a placeholder, so source code, images, and snapshots carry no plaintext. A snapshot restore attaches the source's secrets again, with the exceptions in use a secret in a sandbox. Forks attach the source's secrets too, under the same placeholders.

- **Shared credentials without shared values.** A member with the secrets read permission attaches a secret to a sandbox but never sees its value. The API does not return a value after creation. The member also needs the sandbox write permission, which an organization role or an API key can grant.

## Substitution scope

Substitution scope is the part of the outbound traffic of a sandbox in which the placeholder of a secret is replaced with its real value. Any request outside the scope leaves the sandbox with the placeholder in place of the real value of the secret.

The substitution scope of a secret in a sandbox is the whole HTTPS request, from the request line and query string through every header to the body. A substituted value reaches only the real destination host, even when the sandbox spoofs its DNS, SNI, or Host header.

Send the placeholder over HTTPS wherever the destination service expects the credential, in a header or in the body. For a service that expects a username and password, follow [HTTP Basic Auth](#http-basic-auth). Send the placeholder unmodified, because substitution is a literal replacement and an encoded placeholder no longer matches.

| **Case**                             | **Behavior**                                                                                                                                                  |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Cleartext HTTP**                   | A plain `http://` destination cannot be authenticated, so the placeholder is forwarded intact, even to an allowed host.                                       |
| **Bodies over 1 MiB**                | The body streams through, and placeholders past the first 1 MiB are not replaced.                                                                             |
| **Transformed placeholders**         | A placeholder that a tool encodes before sending, such as a Basic Auth helper that Base64-encodes credentials, is not replaced, as [HTTP Basic Auth](#http-basic-auth) describes. |
| **Hosts outside the allowlist**      | Once a sandbox has a secret attached, its traffic on ports 80 and 443 to every host passes through the proxy, not only traffic to the allowed hosts of its secrets. Interception starts with the first attached secret, stops when the last one is detached, and cannot be limited to the allowed hosts. A [network policy](./network-limits.md) with a domain allow list routes the same traffic through the proxy without secrets. |
| **Other ports**                      | Traffic on any port other than 80 and 443, such as 8443, does not pass through the proxy and carries the placeholder as-is.                                    |
| **Responses**                        | Responses from an allowed host carry the placeholder in place of the real value, and of its Base64 and hex forms, in the status line, headers, body, and trailers. A response body in a content encoding other than gzip returns `502`. |
| **HTTP/2**                           | The proxy speaks HTTP/1.1 and does not offer `h2` during ALPN, so a client that offers HTTP/1.1 and HTTP/2 negotiates HTTP/1.1, and a client that offers only HTTP/2, such as a gRPC client, fails the handshake. Set such a client to HTTP/1.1, or run it in a sandbox that has neither secrets nor a domain allow list. |
| **Certificate-pinned clients**       | A client that pins a different certificate or public key rejects the leaf of the proxy, so the handshake fails and the request does not reach the destination. Run such a client in a sandbox that has neither secrets nor a domain allow list. |
| **Encrypted Client Hello**           | A client that uses Encrypted Client Hello is not supported, and its request does not reach the destination.                                                   |
| **HTTP/3**                           | A sandbox with secrets blocks UDP port 443, so HTTP/3 clients fall back to TLS over TCP and are substituted normally. A client that requires HTTP/3 works only in a sandbox that has neither secrets nor a domain allow list. |
| **Another host on a TLS connection** | A request for a host other than the SNI host of its TLS connection returns `403`.                                                                             |
| **Headers the code does not send**   | The proxy replaces placeholders only in the request the code sends and never adds a header, so the code sets the header that carries the secret. |

## Certificate trust

Certificate trust is the set of certificate authorities that the TLS clients in a sandbox accept when they verify the certificate of a server. A client that does not trust the authority behind a certificate fails its TLS handshake with that server.

The certificate trust of a sandbox with secrets includes the certificate authority of its outbound proxy, so its TLS clients see a certificate from that authority for each HTTPS destination. The authority is in place before the entrypoint starts, and common clients trust it without configuration.

Point a TLS client that reads only its own trust store at the CA bundle below, or its handshake with the proxy fails. Never disable certificate verification to work around it. Secrets add only the proxy authority, so install any other authority that your clients need in the image.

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

List only the hosts that a secret requires when you [create a secret](#create-a-secret) or [update a secret](#update-a-secret). To restrict which hosts a sandbox can reach at all, set a [network policy](./network-limits.md) instead. A wildcard that allows every host also allows a host that code in the sandbox controls.

| **Rule**                | **Description**                                                                                                                                                                       |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Hosts only**          | Use hostnames of up to 253 characters made of letters, digits, dots, and hyphens, with at least two labels, such as `example.com`; entries with a scheme, path, port, whitespace, a leading dot, or an empty label, single-label hosts such as `localhost`, and IP addresses are rejected with `400`. |
| **Wildcards supported** | Prefix a host with `*.` to allow its subdomains. The base domain itself does not match, and the part after `*.` cannot be a public suffix such as `com` or `co.uk`.                 |
| **Any host alone**      | `*` must be the only entry. A list that combines `*` with other entries is rejected with `400`.                                                                                     |
| **Case-insensitive**    | Entries are stored in lowercase, duplicates are removed, and host matching ignores letter case.                                                                                       |
| **Scope tightly**       | List only the hosts the secret requires.                                                                                                                                              |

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

await daytona.v2.secrets.set('MY_API_KEY', 'secret-value', {
  description: 'Example API key',
  allowedDomains: ['api.example.com'],
  ifNotExists: true,
})
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the secret name.<br />**Required**<br />**Minimum:** 1 character<br />**Maximum:** 256 characters<br />**Format:** a letter or underscore, followed by letters, digits, and underscores |
| `value` | Sets the secret value.<br />**Required**<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB |
| `allowedDomains` | Sets the hosts that the secret may be sent to.<br />**Required**<br />**Minimum:** 1 host<br />**Maximum:** 50 hosts<br />**Format:** hostnames, or an asterisk and a period followed by a hostname to match its subdomains<br />**Value:** `['*']` for any verified host |
| `description` | Sets the description.<br />**Default:** the stored description<br />**Maximum:** 1 KiB<br />**Value:** `''` for no description |
| `ifNotExists` | Makes the write create-only.<br />**Default:** `false` |

## Use a secret in a sandbox

Use a secret in a sandbox to let its code authenticate with the credential without holding the value. Attaching a secret to a sandbox makes the credential available to the code that runs in it.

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

const sandbox = await daytona.v2.create({
  secrets: ['MY_API_KEY'],
})
```

| **Parameter** | **Description** |
| --- | --- |
| `secrets` | Attaches project secrets by name at sandbox create. |

## Get sandbox secrets

Get sandbox secrets to see which secrets are attached to a sandbox and whether the sandbox has applied them. A get reads the current state of a resource and changes nothing on the server.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ secrets: ['MY_API_KEY'] })

const info = await sandbox.getSecrets()
console.log(info.secrets, info.status, info.etag)
```

## Update secrets in a sandbox

Update secrets in a sandbox to attach or detach secrets after the sandbox is created. A full update replaces the whole set with the one in the request, so an item left out is removed.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create({ secrets: ['MY_API_KEY'] })

const current = await sandbox.getSecrets()
const updated = await sandbox.replaceSecrets(
  ['MY_API_KEY', 'GITHUB_TOKEN'],
  { ifMatch: current.etag },
)
console.log(updated.status) // pending until the sandbox applies the change
```

| **Parameter** | **Description** |
| --- | --- |
| `secrets` | Sets the full list of project secret names attached to the sandbox.<br />**Required**<br />**Format:** names without duplicates<br />**Value:** `[]` for no secrets |
| `ifMatch` | Sets the revision tag from the last read.<br />**Required**<br />**Format:** the etag of the last getSecrets() or replaceSecrets() result |

## Verify substitution

Verify substitution to confirm that a secret reaches an allowed host in the requests from a sandbox. A verification calls the real service with the secret and checks whether the service accepts or rejects the request.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

await daytona.v2.secrets.set('GITHUB_TOKEN', 'ghp_your_real_token', {
  allowedDomains: ['api.github.com'],
})

const sandbox = await daytona.v2.create({
  secrets: ['GITHUB_TOKEN'],
})

const response = await sandbox.process.run(
  'curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $GITHUB_TOKEN" https://api.github.com/user'
)
console.log(response.output) // 200 proves substitution works
```

| **Parameter** | **Description** |
| --- | --- |
| `allowedDomains` | Sets the hosts that the secret may be sent to.<br />**Required** |
| `secrets` | Attaches project secrets by name at sandbox create. |

## HTTP Basic Auth

HTTP Basic Auth is an authentication scheme in which a request from a sandbox carries a Base64-encoded username and password in its Authorization header. The server decodes the header to read the credential, so only HTTPS keeps it private.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const payload = Buffer.from('username:password').toString('base64')

await daytona.v2.secrets.set('BASIC_AUTH', payload, {
  allowedDomains: ['api.example.com'],
})

const sandbox = await daytona.v2.create({
  secrets: ['BASIC_AUTH'],
})

const response = await sandbox.process.run(
  'curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Basic $BASIC_AUTH" https://api.example.com/protected'
)
console.log(response.output)
```

### Git over HTTPS

Git over HTTPS authenticates each request to a remote repository with HTTP Basic Auth: a username and a token, Base64-encoded in the Authorization header. Hosts such as GitHub accept a personal access token as the password.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const payload = Buffer.from('x-access-token:YOUR_GITHUB_TOKEN').toString('base64')

await daytona.v2.secrets.set('GIT_AUTH', payload, {
  allowedDomains: ['github.com'],
})

const sandbox = await daytona.v2.create({
  secrets: ['GIT_AUTH'],
})

const response = await sandbox.process.run(
  'git -c http.extraHeader="Authorization: Basic $GIT_AUTH" clone https://github.com/your-org/private-repo.git'
)
console.log(response.output)
```

## Operations

Operations on secrets act on secrets that already exist in a project. They read the metadata of stored secrets and change or remove the ones a project no longer needs.

### List secrets

List secrets to find the secrets of a project by name. A paginated list returns a large collection in pages, and each page continues where the previous one ended.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const secrets = await daytona.v2.secrets.list()
secrets.items.forEach((secret) => console.log(secret.name))
```

| **Parameter** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

##### Iterate over all secrets

Iterate over all secrets to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

for await (const secret of daytona.v2.secrets.iter()) {
  console.log(secret.name, secret.allowedDomains)
}
```

### Search secrets

Search secrets to find the ones that match a text query or a set of filters. A search matches stored resources against the query and filters and returns them sorted, one page at a time.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const page = await daytona.v2.secrets.search({ q: 'openai', sort: 'updated_at', order: 'desc' })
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
| `order` | Sets the sort order.<br />**Default:** `asc`<br />**Value:** `asc` or `desc` |
| `q` | Matches free text against any part of the name or the description, ignoring letter case. |
| `sort` | Sets the sort field.<br />**Default:** `name`<br />**Value:** `name`, `created_at`, or `updated_at` |

### Get a secret

Get a secret to read its details by name. A get reads one resource by its identifier and changes nothing on the server.

1. Go to [Daytona Secrets ↗](https://app.daytona.com/dashboard/secrets)
2. Enter the name in the search field

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

const secret = await daytona.v2.secrets.get('MY_API_KEY')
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

await daytona.v2.secrets.set('MY_API_KEY', 'new-secret-value', {
  allowedDomains: ['api.example.com', '*.example.com'],
})
```

| **Parameter** | **Description** |
| --- | --- |
| `value` | Sets the new secret value.<br />**Required**<br />**Minimum:** 1 byte<br />**Maximum:** 64 KiB |
| `allowedDomains` | Sets the hosts that the secret may be sent to.<br />**Required**<br />**Minimum:** 1 host<br />**Maximum:** 50 hosts<br />**Format:** hostnames, or an asterisk and a period followed by a hostname to match its subdomains<br />**Value:** `['*']` for any verified host |
| `description` | Sets the description.<br />**Default:** the stored description<br />**Maximum:** 1 KiB<br />**Value:** `''` for no description |

##### Update part of a secret

Update part of a secret to change only some of its fields and keep the rest. A partial update sends only the fields it changes, and the stored values of the other fields stay as they are.

**API:**

```bash
# Without value, every host must already be allowed by the stored hosts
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
| `value` | Sets the new secret value.<br />**Default:** the stored value<br />**Maximum:** 64 KiB |

### Delete a secret

Delete a secret to remove a credential that the project no longer needs. Deletion removes a resource permanently, together with the data stored only in it.

1. Go to [Daytona Secrets ↗](https://app.daytona.com/dashboard/secrets)
2. Click **⋯** next to the secret
3. Click **Delete**

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()

await daytona.v2.secrets.delete('MY_API_KEY')
```

| **Parameter** | **Description** |
| --- | --- |
| `name` | Sets the secret to delete by name.<br />**Required** |

## Permissions

Secrets are scoped to a project. A secret needed by two projects must be stored in each. Access is governed by three permissions, which you can grant to an [organization role](./organizations.md) or an [API key](./api-keys.md).

Attaching a secret when creating a sandbox requires the secrets read permission in addition to the sandbox write permission, and getting the secrets of a sandbox requires the sandbox read permission as well. The dashboard enforces the same project-scoped permissions as the API: a member whose role lacks the secrets write permission does not see the create and edit actions, and one without the secrets delete permission does not see the delete action.

The [audit logs](./audit-logs.md) record creates, updates, and deletes by secret name, never value.

| **Permission**      | **Grants**                                       |
| ------------------- | ------------------------------------------------ |
| **`read:secrets`**  | List and get secret metadata, never values       |
| **`write:secrets`** | Create and update secrets                        |
| **`delete:secrets`** | Delete secrets                                   |
