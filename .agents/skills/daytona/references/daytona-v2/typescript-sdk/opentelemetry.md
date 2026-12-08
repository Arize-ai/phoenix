# OpenTelemetry (TypeScript SDK)

Export logs, traces, and metrics from sandboxes and from the Daytona SDKs over OpenTelemetry.

OpenTelemetry is an open standard for the telemetry that sandboxes and the programs in them produce, such as traces and metrics. It lets a team send that telemetry to the observability tools it already uses, and follow a request from an application into a sandbox.

Daytona collects the telemetry that every sandbox reports about its own requests and processes, with no setup inside the sandbox. Programs in a sandbox see a telemetry endpoint, and what they send to it joins the telemetry of the sandbox. Forwarding belongs to the organization and covers every sandbox in it.

Use OpenTelemetry to see sandbox telemetry in your own collector, next to the traces of the application that drives the sandboxes. To read the logs and metrics of one sandbox without a collector, see [operations](./operations.md#logs).

## Contents

- [Send telemetry from a program](#send-telemetry-from-a-program)
- [Forward sandbox telemetry](#forward-sandbox-telemetry)
- [Trace SDK requests](#trace-sdk-requests)
- [Permissions](#permissions)

## Send telemetry from a program

Send telemetry from a program to collect it together with the telemetry of the sandbox. An OpenTelemetry exporter in a program sends its signals to the collector address that the standard exporter environment variables name.

```typescript
import { Daytona } from '@daytona/sdk'

const daytona = new Daytona()
const sandbox = await daytona.v2.create()

const response = await sandbox.process.run(
  'OTEL_EXPORTER_OTLP_ENDPOINT=$DAYTONA_OTEL_ENDPOINT ' +
    'OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf ' +
    'node app.js',
)
```

## Forward sandbox telemetry

Forward sandbox telemetry to send it to an OpenTelemetry collector that the organization runs. A collector receives telemetry over a standard protocol and passes it on to the tools that store and show it.

### Get the configuration

Get the forwarding configuration to check where the telemetry of an organization goes. A get reads one resource by its identifier and changes nothing on the server.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Navigate to the **OpenTelemetry** section

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/otel-config' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "endpoint": "https://otel.example.com",
  "header_names": ["Authorization"],
  "created_at": "2026-09-10T12:00:00Z",
  "updated_at": "2026-09-10T12:00:00Z"
}
```

### Set the configuration

Set the forwarding configuration to choose the collector that receives the telemetry of an organization. A set replaces the whole stored configuration, so a setting that the new one leaves out is removed.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Click **Configure** in the **OpenTelemetry** section
3. Enter the endpoint
4. Optionally, click **Add header**
5. Optionally, enter the header name
6. Optionally, enter the header value
7. Click **Save**

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/otel-config' \
  --request PUT \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
  "endpoint": "https://otel.example.com",
  "headers": { "Authorization": "Bearer YOUR_COLLECTOR_TOKEN" }
}'
```

| **Field** | **Description** |
| --- | --- |
| `endpoint` | Sets the OTLP/HTTP endpoint that sandbox telemetry is forwarded to.<br />**Required**<br />**Maximum:** 2048 bytes<br />**Format:** an https URL without user info, query, or fragment, whose host is a public IP address or a name with at least one dot, other than localhost or a local name, that resolves only to public IP addresses |
| `headers` | Sets the request headers sent to the endpoint.<br />**Default:** no headers<br />**Maximum:** 16 headers and 16 KiB of names and values<br />**Format:** a map of HTTP token header names of 1 to 128 bytes, other than transport headers, User-Agent, and names that start with Proxy-, to values of 1 to 4096 bytes of visible ASCII, space, or tab<br />**Value:** `"********"` for the stored value of the header |

### Delete the configuration

Delete the forwarding configuration to stop sending sandbox telemetry to the collector. Deletion removes a resource permanently, together with the data stored only in it.

1. Go to [Daytona Settings ↗](https://app.daytona.com/dashboard/settings)
2. Click **Disable** in the **OpenTelemetry** section

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/otel-config' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

## Trace SDK requests

Trace SDK requests to see each call that an application makes to the platform as a span in its trace. A span records one operation with its start and end, and trace context headers link it to the spans of the services that it calls.

```bash
npm install @daytona/sdk@2 @opentelemetry/sdk-node @opentelemetry/exporter-trace-otlp-proto
```

```typescript
import { OTLPTraceExporter } from '@opentelemetry/exporter-trace-otlp-proto'
import { NodeSDK } from '@opentelemetry/sdk-node'
import { Daytona } from '@daytona/sdk'

const otel = new NodeSDK({ traceExporter: new OTLPTraceExporter() })
otel.start()

const daytona = new Daytona({ otelEnabled: true })
const sandbox = await daytona.v2.create()

// Export the buffered spans before the process exits
await otel.shutdown()
```

| **Parameter** | **Description** |
| --- | --- |
| `otelApi` | Passes the @opentelemetry/api module of the application.<br />**Default:** the @opentelemetry/api module that the SDK loads in Node.js |
| `otelEnabled` | Emits a client span for each SDK request.<br />**Default:** `false`, or `true` when DAYTONA_OTEL_ENABLED is `1` or `true` |

Each span has the following attributes:

| **Attribute**               | **Description**                                                       |
| --------------------------- | --------------------------------------------------------------------- |
| `http.request.method`       | HTTP method of the request                                            |
| `url.template`              | Route template of the request, such as `/sandboxes/{id}`               |
| `server.address`            | Host name of the server the request goes to, such as the Daytona API or the toolbox |
| `daytona.sandbox_id`        | ID of the sandbox the request targets, when the request has one       |
| `http.response.status_code` | HTTP status code of the response. A status of 400 or higher marks the span as an error. |

## Permissions

Telemetry forwarding is configured per organization and is governed by organization permissions, which you can grant through an [organization role](./organizations.md#roles). Sending telemetry from a program and SDK tracing require no permissions beyond those of the requests they run. The [audit logs](./audit-logs.md) record changes to the forwarding configuration.

| **Permission**           | **Grants**                                      |
| ------------------------ | ----------------------------------------------- |
| **`read:organization`**  | Get the telemetry forwarding configuration      |
| **`write:organization`** | Set and delete the telemetry forwarding configuration |
