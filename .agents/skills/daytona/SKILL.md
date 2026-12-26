---
name: daytona
description: Creates and manages isolated cloud sandboxes (secure code execution environments with dedicated runtimes) on the Daytona platform, through the SDKs, the CLI, and the REST API. Use when a task needs an isolated runtime, sandbox, secure compute, or Daytona SDK, API, or CLI operations. Covers Daytona v2 (`daytona.v2`, api.daytona.com, Python, TypeScript, and Go SDKs) and Daytona v0 (app.daytona.io, Python, TypeScript, Java, Go, and Ruby SDKs).
---

## What is Daytona

Daytona provides sandboxes for AI agents: isolated runtime environments, each with its own kernel, filesystem, network stack, and allocated vCPU, RAM, and disk. Agents install packages, run servers, compile code, and manage processes inside sandboxes.

Daytona has two platform versions with different SDK entry points, API hosts, and sandbox lifecycles. Each version has its own guide and reference files in this skill. Do not mix calls or examples from the two versions.

## Pick the Version

Check which version the code or project targets before you write or change it.

| | **Daytona v2** | **Daytona v0** |
|---|---|---|
| SDK entry point | `daytona.v2.create()` | `daytona.create()` |
| SDK version | Python and TypeScript `2.x`; Go module `go.daytona.com/sdk/v2` | Python and TypeScript `0.x`, or `2.x` through the `daytona.v0` namespace; Go module `github.com/daytona/clients/sdk-go` |
| API base URL | `https://api.daytona.com` | `https://app.daytona.io/api` |
| Dashboard | `https://app.daytona.com` | `https://app.daytona.io` |
| CLI install (macOS) | `brew install daytonaio/cli/daytona` | `brew install daytonaio/cli/daytona-v0` |

1. **Existing code:** use the version the code already targets. Check the installed SDK version (`pip show daytona`, `package.json`, the Go module path in `go.mod`), the SDK calls (`daytona.v2` or not), and the API host.
2. **New code:** if the request does not name a version, ask the user which one their organization uses. Java and Ruby are v0 only.

## Credentials in Sandboxes

Sandbox code can read raw keys in `env`, `env_vars`, or `envVars`. For outbound HTTPS, prefer a named Secret. Keep `DAYTONA_API_KEY` on the host and ordinary settings like `LOG_LEVEL` in the sandbox environment.

- **Check fit:** v0 substitutes placeholders in HTTPS headers only, through `HTTP(S)_PROXY` (Node.js 22.21+ or 24.5+ needs `NODE_USE_ENV_PROXY=1`, and a client with its own `https.Agent` needs `proxyEnv: process.env`; older Node.js needs a proxy-aware client). v2 also covers the request line and body. Send placeholders unchanged. Secrets cannot sign requests or authenticate non-HTTP protocols.
- **Before migrating**, warn that attaching a v2 Secret routes all sandbox traffic on ports 80 and 443 through the proxy. This breaks HTTP/2-only clients (such as gRPC) and clients that pin the server certificate.
- **New code:** use the Secret name the user or code gives. Otherwise default to the variable's name and say the user can change it. v0 always maps the variable to the Secret name (`{ MY_API_KEY: 'my-api-key' }`); v2 takes the bare name, or `{ name, env }` when they differ. If missing, direct the user to the Dashboard or, on v2, `daytona secret set`. Allow only the required host, such as `api.example.com`. Never ask for the value in chat. Never create or overwrite a Secret, or broaden its allowlist, without the user's approval.
- **Existing code:** flag a raw key once by variable name at the call site without reading its value, and offer the named-Secret equivalent, which needs that Secret in the selected v2 project or v0 organization. Continue the task without assuming the key caused the failure or rewriting authentication unasked.
- **v2 aliases:** in the SDKs and API, use `{ name, env }` when the Secret name differs from the variable; a hyphenated name requires it. In Go, use `SecretAttachments` at create and `ReplaceSecretAttachments` on update, with `{Name, Env}`; `SecretAttachments` cannot be combined with `Secrets`. The CLI's `--secret` takes a name only.
- **Permissions:** creating a Secret needs `manage:secrets` (v0) or `write:secrets` (v2). Attaching needs `write:sandboxes`, plus `read:secrets` on v2. Without it, create and update return `403`, and a fork or snapshot restore drops the Secrets. Key permissions cannot change after creation, so ask the user for a key that includes `read:secrets`.

```typescript
// v2: project Secret by name, or an alias for a different variable name
await daytona.v2.create({ env: { LOG_LEVEL: 'info' }, secrets: ['MY_API_KEY'] })
await daytona.v2.create({ secrets: [{ name: 'my-api-key', env: 'MY_API_KEY' }] })

// v0: map the environment variable to an organization Secret
await daytona.v0.create({ envVars: { LOG_LEVEL: 'info' }, secrets: { MY_API_KEY: 'my-api-key' } })
```

Setup, allowlists, and limits:
- **v2:** [Python](./references/daytona-v2/python-sdk/secrets.md), [TypeScript](./references/daytona-v2/typescript-sdk/secrets.md), [Go](./references/daytona-v2/go-sdk/secrets.md).
- **v0:** [Python](./references/daytona-v0/python-sdk/secrets.md), [TypeScript](./references/daytona-v0/typescript-sdk/secrets.md), [Java](./references/daytona-v0/java-sdk/secrets.md), [Go](./references/daytona-v0/go-sdk/secrets.md), [Ruby](./references/daytona-v0/ruby-sdk/secrets.md).

## Guides

| Version | Guide | References |
|---|---|---|
| Daytona v2 | [daytona-v2/README.md](./references/daytona-v2/README.md) | `./references/daytona-v2/`: `python-sdk/`, `typescript-sdk/`, `go-sdk/`, `platform/`, `cli/`, `api/` |
| Daytona v0 | [daytona-v0/README.md](./references/daytona-v0/README.md) | `./references/daytona-v0/`: `python-sdk/`, `typescript-sdk/`, `java-sdk/`, `go-sdk/`, `ruby-sdk/`, `platform/`, `cli.md`, `api/` |

Read the guide for the selected version first. It covers setup, SDK essentials, common patterns, limits, and an index of its reference files. Links in each guide are relative to that guide's folder.

To move an organization from v0 to v2, see [migrate-from-v0.md](./references/daytona-v2/platform/migrate-from-v0.md).
