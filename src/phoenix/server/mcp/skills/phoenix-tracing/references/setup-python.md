# Phoenix Tracing: Python Setup

**Setup Phoenix tracing in Python with `arize-phoenix-otel`.**

## Metadata

| Attribute  | Value                               |
| ---------- | ----------------------------------- |
| Priority   | Critical - required for all tracing |
| Setup Time | <5 min                              |

## Quick Start (3 lines)

```python
from phoenix.otel import register
register(project_name="my-app", auto_instrument=True)
```

**Connects to `http://localhost:6006`, auto-instruments all supported libraries.**

## Installation

```bash
pip install arize-phoenix-otel
```

**Supported:** Python 3.10-3.13

## Configuration

### Environment Variables (Recommended)

```bash
export PHOENIX_API_KEY="your-api-key"  # Required for Phoenix Cloud
export PHOENIX_COLLECTOR_ENDPOINT="http://localhost:6006"  # Or Cloud URL
export PHOENIX_PROJECT="my-app"  # Optional; PHOENIX_PROJECT_NAME is a supported alias
```

`PHOENIX_PROJECT` is the canonical project-name variable and takes precedence;
`PHOENIX_PROJECT_NAME` is a supported alias. If both are set to different
values, `PHOENIX_PROJECT` wins and a one-time warning naming both is logged.

### Credential File Discovery (`.env.phoenix`)

When a setting is not passed as an argument or set in the process environment,
`register()` looks for a `.env.phoenix` file in the current working directory —
walking up toward the filesystem root and stopping at the first match — and
reads `PHOENIX_`-prefixed keys from it (dotenv format):

```bash
# .env.phoenix
PHOENIX_COLLECTOR_ENDPOINT=http://localhost:6006
PHOENIX_API_KEY=your-api-key
```

Explicit arguments and environment variables always win — the file never
overrides anything already set. An environment variable that is empty after
trimming counts as unset, so `export PHOENIX_API_KEY=` doesn't hide the file's
value. When `api_key` or `headers` is passed to `register()` without `endpoint`
and the endpoint comes from the file, those credentials go to the file's endpoint,
and a one-time warning naming the file is logged; pass `endpoint` to pin it.
`api_key` adds an `authorization` header on top of `PHOENIX_CLIENT_HEADERS`, so
the other environment headers are still sent. Set `PHOENIX_DISCOVER_CONFIG=false` to disable
discovery. Discovery is cached per working directory for the process lifetime;
long-running processes (e.g. notebooks) can call
`phoenix.otel.settings.clear_env_file_cache()` after creating or changing the
file.

### Python Code

```python
from phoenix.otel import register

tracer_provider = register(
    project_name="my-app",                        # Project name
    endpoint="http://localhost:6006/v1/traces",   # Phoenix OTLP/HTTP endpoint
    auto_instrument=True,                         # Auto-instrument supported libs
    batch=True,                                   # Batch processing (default: True)
)
```

**Parameters:**

- `project_name`: Project name (overrides `PHOENIX_PROJECT` / `PHOENIX_PROJECT_NAME`)
- `endpoint`: Collector URL (overrides `PHOENIX_COLLECTOR_ENDPOINT`)
- `auto_instrument`: Enable auto-instrumentation (default: False)
- `batch`: Use BatchSpanProcessor (default: True, production-recommended)
- `protocol`: `"http/protobuf"` or `"grpc"`; inferred from the endpoint when omitted

### Protocol Selection (gRPC vs HTTP)

`register()` picks the transport once, from the endpoint as written:

- **`protocol` passed** — it always wins.
- **Endpoint has a path, or is a Phoenix Cloud URL** — OTLP/HTTP.
- **Endpoint is a bare origin** (no path, e.g. `http://localhost:6006`) — OTLP/gRPC.

How the final URL is built depends on where the endpoint came from:

| Endpoint source | Transport | Exported to |
| --- | --- | --- |
| `PHOENIX_COLLECTOR_ENDPOINT=http://localhost:6006` | gRPC | `localhost:4317` (same host, `PHOENIX_GRPC_PORT`) |
| `PHOENIX_COLLECTOR_ENDPOINT=http://host/prefix` | HTTP | `http://host/prefix/v1/traces` (`/v1/traces` appended, prefix kept, never doubled) |
| `endpoint="http://localhost:6006/v1/traces"` | HTTP | the URL as given |
| `endpoint="http://localhost:4317"` | gRPC | `localhost:4317` as given |

When the gRPC port is not reachable — behind a reverse proxy, ingress, or a
platform that only exposes port 6006 — pass `protocol="http/protobuf"`:

```python
register(project_name="my-app", protocol="http/protobuf")
```

## Auto-Instrumentation

Install instrumentors for your frameworks:

```bash
pip install openinference-instrumentation-openai      # OpenAI SDK
pip install openinference-instrumentation-langchain   # LangChain
pip install openinference-instrumentation-llama-index # LlamaIndex
# ... install others as needed
```

Then enable auto-instrumentation:

```python
register(project_name="my-app", auto_instrument=True)
```

Phoenix discovers and instruments all installed OpenInference packages automatically.

## Batch Processing (Production)

Enabled by default. Configure via environment variables:

```bash
export OTEL_BSP_SCHEDULE_DELAY=5000           # Batch every 5s
export OTEL_BSP_MAX_QUEUE_SIZE=2048           # Queue 2048 spans
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512     # Send 512 spans/batch
```

To set them in code, add a `phoenix.otel` `BatchSpanProcessor` with keyword options.
It replaces the processor `register()` created. Without `endpoint=`, it reads the
endpoint from the environment, like `register()` does:

```python
from phoenix.otel import BatchSpanProcessor, register

tracer_provider = register(project_name="my-app")
tracer_provider.add_span_processor(
    BatchSpanProcessor(
        schedule_delay_millis=1000,
        max_queue_size=4096,
        max_export_batch_size=512,
        export_timeout_millis=30000,
    )
)
```

**Link:** https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/

## Verification

1. Open Phoenix UI: `http://localhost:6006`
2. Navigate to your project
3. Run your application
4. Check for traces (appear within batch delay)

## Troubleshooting

**No traces:**

- Verify `PHOENIX_COLLECTOR_ENDPOINT` matches Phoenix server
- A bare-origin endpoint exports over gRPC to port 4317; if that port is not
  exposed, pass `protocol="http/protobuf"` (see Protocol Selection)
- Set `PHOENIX_API_KEY` for Phoenix Cloud
- Confirm instrumentors installed

**Missing attributes:**

- Check span kind (see references/ directory)
- Verify attribute names (see references/ directory)

## Example

```python
from phoenix.otel import register
from openai import OpenAI

# Enable tracing with auto-instrumentation
register(project_name="my-chatbot", auto_instrument=True)

# OpenAI automatically instrumented
client = OpenAI()
response = client.chat.completions.create(
    model="gpt-4",
    messages=[{"role": "user", "content": "Hello!"}]
)
```

## API Reference

- [Python OTEL API Docs](https://arize-phoenix.readthedocs.io/projects/otel/)
- [Python Client API Docs](https://arize-phoenix.readthedocs.io/projects/client/)
