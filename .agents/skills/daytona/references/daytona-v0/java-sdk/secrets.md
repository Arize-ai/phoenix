## Contents

- Choose secrets or configuration
- How secrets work
- Host allowlist
- Create a secret
- Use a secret in a sandbox
- Verify substitution
- Update secrets in a sandbox
- List secrets
- Get a secret
- Update a secret
- Delete a secret
- HTTP Basic Auth
- Permissions
- See Also




Secrets store credentials for services that authenticate through outbound HTTPS request headers. They let sandbox code use API keys, tokens, and HTTP Basic credentials without putting their plaintext in source code, snapshots, or sandbox environment variables.

This page covers Daytona v0 organization Secrets. Daytona v2 uses [project Secrets](https://www.daytona.com/docs/secrets) with a different attachment API.

Secrets are organization-scoped, encrypted credentials. When you mount a named secret, the sandbox receives an opaque placeholder token. An outbound proxy replaces that placeholder in HTTPS request headers sent to the secret's allowed hosts.

Sandbox code can use the credential against an allowed service. The host allowlist limits where Daytona substitutes the value; it does not limit actions the credential authorizes at that service. Use provider-side permissions to restrict those actions.

## Choose secrets or configuration

| **Value or use** | **Recommended path** |
| ---------------- | -------------------- |
| Non-sensitive configuration, such as log levels, model names, or service URLs | Use sandbox environment variables (`env_vars` in Python, `envVars` in TypeScript). |
| Credentials sent in HTTPS request headers, including HTTP Basic authentication | Store a named secret with exact allowed hosts, then mount it when creating the sandbox. |
| Credentials in request bodies or query strings; native database protocols, raw TCP, SSH, WebSocket messages, or local signing | Placeholders are not substituted there. Use a supported HTTPS authentication flow or keep credential-dependent operations in a trusted application. |
| The Daytona API key used to create sandboxes or provision secrets | Keep it in your trusted application's environment or credential store. Sandbox Secrets cannot bootstrap the client that creates them. |
| Credentials used to verify inbound requests or authenticate local users | Keep verification in a trusted application that holds the real value. The outbound proxy cannot resolve placeholders for local verification. |

For example, a database's HTTPS API can use a secret if authentication uses a header. A native SQL connection password cannot.

## How secrets work

Mounting a secret puts a placeholder in the sandbox environment instead of the stored value. Daytona's outbound proxy substitutes that placeholder at request time:

1. You store a secret in your organization. Daytona encrypts the value at rest and assigns it an opaque placeholder token, for example **`dtn_secret_<random_string>`**.
2. When you create a sandbox, you map an environment variable to a secret by name. Daytona sets that environment variable to the placeholder, not to the real value.
3. When the sandbox makes an outbound HTTPS request, the proxy inspects it. If a request header carries a placeholder and the destination host matches the secret's allowlist, the proxy replaces the placeholder with the decrypted value before the request reaches its destination.
4. For other destinations, the proxy does not substitute the value. A secret without an allowlist is substituted for every host.

Do not rely on a request containing an unresolved placeholder succeeding; the proxy can reject it.

A secret has the following fields:

| **Field**         | **Description**                                                                                         |
| ----------------- | ------------------------------------------------------------------------------------------------------- |
| **`name`**        | Unique name within the organization. Used to reference the secret when creating a sandbox.              |
| **`value`**       | The plaintext value. Encrypted at rest and never returned by the API after creation.                    |
| **`description`** | Optional human-readable description.                                                                    |
| **`hosts`**       | Allowlist of hosts the secret may be sent to. Supports exact hosts and `*.` wildcards. When omitted, the secret is unrestricted. |
| **`placeholder`** | Opaque token Daytona generates for the secret. This is the value injected into the sandbox environment. |

### Substitution scope

The proxy substitutes placeholders in HTTPS request headers only. Send the secret in a request header such as `Authorization` or `X-Api-Key` over HTTPS. Placeholders anywhere else are not substituted:

- **Plain HTTP requests** are never substituted. Substituting them would send the real value across the network in cleartext. The proxy refuses a plain HTTP request that carries a placeholder in a header or the URL: the explicit proxy returns HTTP 502, and the transparent proxy drops the connection.
- **Request bodies** (including JSON) are not substituted. The literal placeholder passes through unchanged.
- **URL query parameters** are not substituted. The proxy refuses an HTTPS request with a placeholder remaining in the URL or query string and returns HTTP 502.
- **Hosts outside the allowlist** do not receive the secret. The proxy refuses an HTTPS request with a header placeholder for a secret that is not allowed at the destination host and returns HTTP 502. See [Host allowlist](#host-allowlist).
- **Other protocols and local operations** do not resolve placeholders. This includes native SQL, raw TCP, SSH, WebSocket messages, and signing requests locally. WebSocket frames pass the literal placeholder through unchanged.
- **Transformed placeholders** are not substituted. Substitution is a literal replacement, so a header must carry the placeholder unmodified. A prefix such as `Bearer ` is preserved and does not prevent substitution. HTTP Basic credentials are the exception: the proxy decodes them before substituting. See [HTTP Basic Auth](#http-basic-auth).

A placeholder does not have the provider's key format. Before running sandbox code, replace key-prefix or key-format startup validation with a check that the mounted variable is present. Keep validation of the real credential in the trusted provisioning flow.

If a service only accepts credentials in the body or query string, secrets cannot authenticate to it. Use header-based authentication.

### Proxy environment variables

The sandbox provides `HTTP_PROXY` and `HTTPS_PROXY` for clients that use environment-based proxy configuration. Some network policies also route web traffic transparently. Do not assume that ignoring these variables always bypasses the proxy. Clients still need compatible TLS trust and proxy configuration.

- **`curl` and Python libraries** such as `requests` and `httpx` read the variables by default.
- **Node.js versions with environment-proxy support** use `NODE_USE_ENV_PROXY=1` or `--use-env-proxy` for built-in `fetch` and `https.globalAgent`.
- **Libraries that create their own `https.Agent`** may ignore that setting. Give them `https.globalAgent`, or use an agent with explicit proxy support.

If a request bypasses substitution, the service receives a placeholder rather than the real value and authentication fails.

For an example with OpenTelemetry exporters, see [agent tracing credentials](../platform/agent-tracing.md#credentials).

### Response scrubbing

The proxy replaces matching literal secret values in response status lines, headers, bodies, and trailers with placeholders. Do not rely on scrubbing to remove encoded reflections of a credential.

Do not treat response scrubbing as a blanket credential-exfiltration guarantee. Arbitrary transformations, values retrieved in pieces across separate responses, and unsupported encodings can evade these patterns.

An echo of the literal value cannot confirm substitution because the proxy rewrites it. Instead, make an authenticated call to the real service and check the status code. See [Verify substitution](#verify-substitution).

## Host allowlist

The host allowlist is the set of hosts a secret may be sent to. Set your allowed hosts using the `hosts` array when [creating a secret](#create-a-secret) or [updating a secret](#update-a-secret). The proxy replaces the placeholder only when the destination host matches an entry in that allowlist.

Omitting `hosts` leaves the secret unrestricted: the proxy replaces the placeholder for requests to any host. Code running in a sandbox that mounts an unrestricted secret can therefore send its value to a host it controls. Set exact allowed hosts for every secret in the recommended workflow. Mounting requires only `write:sandboxes`; a secret name is not a permission boundary. See [Permissions](#permissions).

- **Hosts only**: use hostnames; omit protocols, paths, ports, or query strings
- **Wildcards supported**: prefix a host with `*.` to allow the base domain and its subdomains
- **Case-insensitive**: host matching ignores letter case
- **Scope tightly**: list only the hosts the secret requires

The following examples are valid:

- **Single host**: `["api.example.com"]`
- **Wildcard host**: `["*.example.com"]`
- **Multiple hosts**: `["api.example.com", "*.example.org", "service.example.net"]`

## Create a secret

Provision secrets once from a trusted application or the dashboard, before creating a sandbox that mounts them. Provisioning requires `manage:secrets`. Do not run provisioning code or pass the real value inside the sandbox.

To use the dashboard:

1. Open [Daytona Secrets ↗](https://app.daytona.io/dashboard/secrets) in the organization that will own the sandbox.
2. Click **Create Secret** and enter a **Name** and **Value**.
3. Set **Allowed Hosts** to exact service hosts, such as `api.github.com`, before clicking **Create**.

Alternatively, run the following SDK or REST example on your trusted host. Supply `SERVICE_API_KEY` through that host's credential store or environment. The examples create `my-secret` for `api.example.com`; replace that host with your service's authentication host. The REST example uses Python's standard library so neither credential appears in process arguments.

```java
import io.daytona.sdk.Daytona;
import io.daytona.sdk.model.CreateSecretParams;
import io.daytona.sdk.model.Secret;

import java.util.List;

public class App {
    public static void main(String[] args) {
        try (Daytona daytona = new Daytona()) {
            CreateSecretParams params = new CreateSecretParams();
            params.setName("my-secret");
            params.setValue(System.getenv("SERVICE_API_KEY"));
            params.setDescription("Optional description");
            params.setHosts(List.of("api.example.com"));

            Secret secret = daytona.secret().create(params);
        }
    }
}
```

## Use a secret in a sandbox

Mount an existing named secret when creating a sandbox. The secret must already exist in the same organization with the required hosts allowed. Mounting requires `write:sandboxes`, not `manage:secrets`; the application does not need the real value.

1. When creating the sandbox, pass **`secrets`** as a map of environment variable name to secret name.
2. Daytona sets that environment variable to the secret's placeholder, not to the real value.
3. Your code reads the environment variable as usual and sends it in a request header of an outbound HTTPS request, for example `Authorization` or `X-Api-Key`.
4. The outbound proxy substitutes the real value into request headers sent to the secret's allowed hosts. It does not substitute that value for other hosts. See [Substitution scope](#substitution-scope) for supported authentication flows.

The map's keys are sandbox environment variable names; its values are stored secret names, not credential values. The names can differ, so the same stored secret can be mounted under different variable names.

The SDKs accept this map directly. The REST API accepts `secrets` as an array of single-entry maps, as shown in its tab below.


```java
import io.daytona.sdk.Daytona;
import io.daytona.sdk.Sandbox;
import io.daytona.sdk.model.CreateSandboxFromSnapshotParams;

import java.util.Map;

public class App {
    public static void main(String[] args) {
        try (Daytona daytona = new Daytona()) {
            CreateSandboxFromSnapshotParams params = new CreateSandboxFromSnapshotParams();
            params.setLanguage("python");
            params.setSecrets(Map.of("MY_API_KEY", "my-secret"));

            Sandbox sandbox = daytona.create(params);
        }
    }
}
```

## Verify substitution

Do not use echo services to test substitution. [Response scrubbing](#response-scrubbing) rewrites literal secret values back to placeholders, so a literal echo cannot show whether substitution worked.

To verify substitution, call the real service and check the status code. For example, store a GitHub personal access token as a secret allowed for `api.github.com`, then call `https://api.github.com/user` from the sandbox. A `200` response confirms successful authentication.

Run these examples on your trusted host. They provision the secret before creating the sandbox, so the host needs `manage:secrets` and `write:sandboxes`. Only the placeholder-bearing `curl` command runs inside the sandbox.

```java
import io.daytona.sdk.Daytona;
import io.daytona.sdk.Sandbox;
import io.daytona.sdk.model.CreateSandboxFromSnapshotParams;
import io.daytona.sdk.model.CreateSecretParams;
import io.daytona.sdk.model.ExecuteResponse;

import java.util.List;
import java.util.Map;

public class App {
    public static void main(String[] args) {
        try (Daytona daytona = new Daytona()) {
            CreateSecretParams secretParams = new CreateSecretParams();
            secretParams.setName("github-token");
            secretParams.setValue("ghp_your_real_token");
            secretParams.setHosts(List.of("api.github.com"));
            daytona.secret().create(secretParams);

            CreateSandboxFromSnapshotParams params = new CreateSandboxFromSnapshotParams();
            params.setSecrets(Map.of("GITHUB_TOKEN", "github-token"));
            Sandbox sandbox = daytona.create(params);

            ExecuteResponse response = sandbox.getProcess().executeCommand(
                "curl -s -o /dev/null -w \"%{http_code}\" -H \"Authorization: Bearer $GITHUB_TOKEN\" https://api.github.com/user");
            System.out.println(response.getResult()); // 200 proves substitution works
        }
    }
}
```

## Update secrets in a sandbox

Daytona provides methods to update secrets mounted in a sandbox without recreating it.

Pass `secrets` as a map of environment variable name to secret name, the same format used when [creating the sandbox](#use-a-secret-in-a-sandbox). The map replaces the previously mounted set: new entries are attached, entries no longer present are detached, and an empty map detaches all secrets.

For sandboxes already configured for secrets, attached, detached, and rotated secrets normally take effect for eligible outbound requests within seconds. Live environment updates are best-effort. If the runner cannot apply an update, restart the sandbox to apply the persisted changes. New environment variables are visible only to processes spawned after a successful live update or restart; already-running processes keep their environment. A sandbox created without any secrets must be restarted before newly attached secrets work.

```java
import java.util.Map;

sandbox.updateSecrets(Map.of("MY_API_KEY", "my-secret"));

// Detach all secrets
sandbox.updateSecrets(Map.of());
```

## List secrets

Daytona provides methods to list secrets.

List operations use cursor-based pagination (`GET /secret/paginated`) and return one page at a time: the page's secrets in `items`, the `total` count, and a cursor for the next page (unset when there are no more pages). Pass the cursor from a previous response to fetch the next page. List operations return metadata only. Secret values are never returned after creation.

```java
import io.daytona.sdk.model.ListSecretsResponse;
import io.daytona.sdk.model.Secret;

ListSecretsResponse page = daytona.secret().list();
for (Secret secret : page.getItems()) {
    System.out.println(secret.getName());
}
```

## Get a secret

Daytona provides methods to get a single secret by its ID.

Get operations return metadata only. Secret values are never returned after creation.

```java
Secret secret = daytona.secret().get(secretId);
```

## Update a secret

Daytona provides methods to update a secret's value, description, or host allowlist.

Updating the value rotates the credential. The placeholder stays the same, so existing sandboxes that reference the secret pick up the new value on subsequent requests without recreation. The change takes effect in all sandboxes that use the secret within 30 seconds. Send only the fields you want to change. Omitting a field leaves it unchanged.

```java
import io.daytona.sdk.model.UpdateSecretParams;

import java.util.List;

UpdateSecretParams params = new UpdateSecretParams();
params.setValue("new-secret-value");
params.setHosts(List.of("api.example.com", "*.example.com"));

Secret secret = daytona.secret().update(secretId, params);
```

## Delete a secret

Daytona provides methods to delete a secret.

Deleted secrets cannot be recovered. Proxy caches can delay the effect on sandboxes that reference them. Deleting a Daytona Secret does not revoke the credential at its provider; revoke it there when access must end.

```java
daytona.secret().delete(secretId);
```

## HTTP Basic Auth

Standard Basic Auth helpers such as `curl --user` and Python's `requests.auth.HTTPBasicAuth` work with a secret that holds a raw password. These helpers Base64-encode the credential inside the sandbox, so the outbound `Authorization` header carries `Basic Base64(username:placeholder)`. For requests to the secret's allowed hosts, the proxy decodes the credential, replaces the placeholder with the real value, and encodes the credential again. The secret can also hold the username, for services that accept an API key as the Basic Auth username.

Provision the password from the dashboard or a trusted host, never from the sandbox:

1. Store the raw password as `basic-auth-password`, allowing only the service's exact HTTPS host, such as `api.example.com`.
2. Mount that name as `BASIC_AUTH_PASSWORD` when creating the sandbox.
3. In the sandbox, pass the mounted variable to a Basic Auth helper: **`curl --user "username:$BASIC_AUTH_PASSWORD"`**.

Run the following SDK examples on your trusted host. Supply `SERVICE_PASSWORD` through that host's credential store or environment. They run only the `curl` command inside the sandbox, where `BASIC_AUTH_PASSWORD` holds a placeholder.

```java
import io.daytona.sdk.Daytona;
import io.daytona.sdk.Sandbox;
import io.daytona.sdk.model.CreateSandboxFromSnapshotParams;
import io.daytona.sdk.model.CreateSecretParams;
import io.daytona.sdk.model.ExecuteResponse;

import java.util.List;
import java.util.Map;

public class App {
    public static void main(String[] args) {
        try (Daytona daytona = new Daytona()) {
            CreateSecretParams secretParams = new CreateSecretParams();
            secretParams.setName("basic-auth-password");
            secretParams.setValue(System.getenv("SERVICE_PASSWORD"));
            secretParams.setHosts(List.of("api.example.com"));
            daytona.secret().create(secretParams);

            CreateSandboxFromSnapshotParams params = new CreateSandboxFromSnapshotParams();
            params.setSecrets(Map.of("BASIC_AUTH_PASSWORD", "basic-auth-password"));
            Sandbox sandbox = daytona.create(params);

            ExecuteResponse response = sandbox.getProcess().executeCommand(
                "curl -s -o /dev/null -w \"%{http_code}\" --user \"username:$BASIC_AUTH_PASSWORD\" https://api.example.com/protected");
            System.out.println(response.getResult());
        }
    }
}
```

Pre-encoded credentials also work. Store the Base64-encoded `username:password` pair as the secret and send `Authorization: Basic $MY_SECRET`, or store the complete header value `Basic Base64(username:password)` and send `Authorization: $MY_SECRET`. In both forms the placeholder appears unmodified in the header, so the proxy replaces it directly.

## Permissions

Secrets are scoped to an organization. Managing them requires the `manage:secrets` permission, which you can grant to an [organization role](../platform/organizations.md) or an [API key](../platform/api-keys.md). [Updating the secrets mounted in a sandbox](#update-secrets-in-a-sandbox) is a sandbox operation and requires the `write:sandboxes` permission instead.

Mounting a secret into a sandbox, when creating, forking or updating it, requires `write:sandboxes` and not `manage:secrets`. A role or API key with `write:sandboxes` can mount any secret in the organization, including secrets it cannot list or manage. For a secret without a [host allowlist](#host-allowlist), that role or key can obtain the secret's value. Set a host allowlist on every secret.

The host allowlist does not restrict holders of `manage:secrets`. A role or API key with `manage:secrets` can change a secret's allowlist without re-entering its value, and the stored value is then sent to the new hosts. Grant `manage:secrets` only to principals you trust with the values of every secret in the organization.

Create, update, and delete operations are recorded in the [audit logs](../platform/audit-logs.md). Secret values are masked in audit entries.

## See Also
- [Python SDK - secrets](../python-sdk/secrets.md)
- [TypeScript SDK - secrets](../typescript-sdk/secrets.md)
