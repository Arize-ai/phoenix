# @arizeai/phoenix-otel

## 3.1.3

### Patch Changes

- 52596b1: Raise the `@arizeai/openinference-vercel` dependency floor to 3.3.8.

## 3.1.2

### Patch Changes

- ab46816: Remove the roadmap link from the README.

## 3.1.1

### Patch Changes

- 02ed180: Remove Slack community links from the package README
- Updated dependencies [02ed180]
  - @arizeai/phoenix-config@0.5.2

## 3.1.0

### Minor Changes

- f35755b: `register()` accepts `sampler` and `spanLimits`, and `AlwaysOnSampler`, `AlwaysOffSampler`, `ParentBasedSampler`, and `TraceIdRatioBasedSampler` are re-exported. When `OTEL_TRACES_SAMPLER`, `OTEL_TRACES_SAMPLER_ARG`, `OTEL_SPAN_*`, `OTEL_ATTRIBUTE_*`, or `OTEL_BSP_*` is set and the matching setting is not configured in code, `register()` (or, for `OTEL_BSP_*` with custom processors, the re-exported `BatchSpanProcessor`) logs one warning per variable, since OpenTelemetry JS 3 ignores them. The re-exported `BatchSpanProcessor` and `SimpleSpanProcessor` throw a `TypeError` when given an exporter positionally instead of `{ exporter }`, rather than dropping every span.

## 3.0.0

### Major Changes

- 80bac51: Move `@arizeai/phoenix-otel` to OpenTelemetry JS 3 (`@opentelemetry/sdk-trace` 3.x, `@opentelemetry/api` 1.10) so spans created by apps on OpenTelemetry JS 3 are recorded after `register()`. `register()` now returns the `@opentelemetry/sdk-trace` `TracerProvider` (still exported as the `NodeTracerProvider` type), which no longer has a `register()` method. Custom `spanProcessors` must come from `@opentelemetry/sdk-trace` and take an options object, e.g. `new BatchSpanProcessor({ exporter })`; `BatchSpanProcessor` and `SimpleSpanProcessor` are now re-exported from `@arizeai/phoenix-otel`. See the package's `MIGRATION.md`. A `tracerProvider` passed to `@arizeai/phoenix-client` `evaluateExperiment()` must now be an `@opentelemetry/sdk-trace` 3.x `TracerProvider`. `register()` no longer applies the `OTEL_TRACES_SAMPLER`, `OTEL_SPAN_*`, `OTEL_ATTRIBUTE_*`, or `OTEL_BSP_*` environment variables. Node.js 22.15 or newer is now required.

## 2.3.0

### Minor Changes

- 188ce28: feat(phoenix-otel): Upgrade openinference-vercel tracing dependency to support decision model tracing

### Patch Changes

- Updated dependencies [67cc379]
  - @arizeai/phoenix-config@0.5.1

## 2.2.0

### Minor Changes

- 5420522: `register()` now resolves where traces are exported from a ranked chain instead of `PHOENIX_COLLECTOR_ENDPOINT` alone: an explicit `url`, then `PHOENIX_COLLECTOR_ENDPOINT`, then the OpenTelemetry-standard `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` (used verbatim, per the specification) and `OTEL_EXPORTER_OTLP_ENDPOINT` (a base URL the OTLP traces path is appended to), then `PHOENIX_ENDPOINT`, then `http://localhost:6006`.

  Configurations that set `PHOENIX_COLLECTOR_ENDPOINT` are unchanged. What changes is the case that previously lost every span: setting only `PHOENIX_ENDPOINT` or only the OpenTelemetry variables exported to localhost, where nothing was listening. Those spans now reach the server that was named. When trace export resolves below `PHOENIX_COLLECTOR_ENDPOINT`, an informational line states which variable supplied the destination, so the resolution is visible rather than assumed.

  `PHOENIX_COLLECTOR_ENDPOINT` accepts either a base URL or a full OTLP traces URL: the `/v1/traces` path is appended when missing and left alone when present, and a doubled separator or trailing slash on that path is canonicalized so exporters reach the route directly. Empty and whitespace-only values count as unset and fall through to the next variable.

### Patch Changes

- Updated dependencies [d04f0fc]
  - @arizeai/phoenix-config@0.5.0

## 2.1.0

### Minor Changes

- dc451a6: Re-export `OTLPTraceExporter` from the package root and add the ESM-only `@arizeai/phoenix-otel/vercel` subpath re-exporting `@arizeai/openinference-vercel` (span processors, `isOpenInferenceSpan`, and types). Custom span-processor setups — e.g. filtering Vercel AI SDK / Eve traces via `register()`'s `spanProcessors` option — can now import everything from `@arizeai/phoenix-otel` without installing the underlying packages.

## 2.0.0

### Major Changes

- 30f0827: Upgrade `@arizeai/openinference-vercel` to v3, which translates AI SDK v7 (`@ai-sdk/otel`) spans to OpenInference. AI SDK telemetry remains explicitly application-configured because its registry is process-global. The package retains its Node.js 18 minimum and ESM/CommonJS entry points: because `@arizeai/openinference-vercel` v3 is ESM-only, the OpenInference span processors are loaded lazily via dynamic import (spans recorded before the load completes are buffered and replayed), and `LazyOpenInferenceSpanProcessor` is exported for custom provider setups. AI SDK v6 spans are no longer translated; stay on 1.x for AI SDK v6.

## 1.2.0

### Minor Changes

- f94067b: Add px setup script for agent onboarding

### Patch Changes

- Updated dependencies [f94067b]
  - @arizeai/phoenix-config@0.4.0

## 1.1.1

### Patch Changes

- c0ab6a9: Add `.env.phoenix` file discovery as a fallback source for Phoenix configuration. When a setting is not present in the process environment, `@arizeai/phoenix-config` walks up from the current working directory to the nearest `.env.phoenix` file and reads `PHOENIX_`-prefixed keys from it (dotenv format). Process environment values take precedence, and related settings (credentials, OTel endpoint/port) are resolved as a group from a single source. Files not owned by the current user are ignored, with one-time warnings for skipped files, for files accessible to other users, and for endpoints paired with credentials from a different source. Set `PHOENIX_DISCOVER_CONFIG=false` to disable discovery; call `clearEnvFileCache()` to refresh cached results. Browser builds use a Node-free implementation selected through a conditional package export. `@arizeai/phoenix-cli` ranks discovered values below configured profiles; `@arizeai/phoenix-mcp` and `@arizeai/phoenix-otel` read `.env.phoenix` values through the shared resolution.
- Updated dependencies [c0ab6a9]
  - @arizeai/phoenix-config@0.3.0

## 1.1.0

### Minor Changes

- 1e7d9fc: Unify the project-name environment variable across the TypeScript packages: every surface now reads both `PHOENIX_PROJECT` (canonical) and `PHOENIX_PROJECT_NAME` (supported alias), with `PHOENIX_PROJECT` taking precedence and explicit args/flags still winning over both. When both are set to conflicting values, the canonical value is used and a one-time warning naming both values is emitted. `@arizeai/phoenix-config` is the single home for this resolution: it exposes the shared `getProjectFromEnvironment()` resolver and includes the resolved project in `getEnvironmentConfig()`. `@arizeai/phoenix-cli`, `@arizeai/phoenix-mcp`, and `@arizeai/phoenix-otel` all consume it — `@arizeai/phoenix-otel` now depends on `@arizeai/phoenix-config` and its `register()` falls back to these variables (via the shared resolver) when no `projectName` is passed, rather than duplicating the logic.

### Patch Changes

- Updated dependencies [1e7d9fc]
  - @arizeai/phoenix-config@0.2.0

## 1.0.2

### Patch Changes

- 559acf8: Document `hideLLMTools` / `OPENINFERENCE_HIDE_LLM_TOOLS` trace config option in README

## 1.0.1

### Patch Changes

- 5d14f23: Add LinkedIn link to the Community section of the README.

## 1.0.0

### Major Changes

- 1449f3d: Re-export openinference semantic conventions from phoenix-otel and update phoenix-client to import them from phoenix-otel instead of depending on @arizeai/openinference-semantic-conventions directly.

## 0.4.3

### Patch Changes

- 1028be5: Bundle curated package docs and examples into npm packages under `docs/`.

## 0.4.2

### Patch Changes

- 03b10a8: Align OpenTelemetry dependencies in `@arizeai/phoenix-otel` to a compatible v2 set.

## 0.4.1

### Patch Changes

- 7456462: Re-export `DiagLogLevel` as a runtime value so consumers can import it directly from `@arizeai/phoenix-otel`.

## 0.4.0

### Minor Changes

- a8896db: feat: Enhance compatibility with ai-sdk v6 telemetry

## 0.3.4

### Patch Changes

- 4208604: trigger changeset publish

## 0.3.3

### Patch Changes

- c96475c: trigger changeset publish

## 0.3.2

### Patch Changes

- 857b617: add links to packages

## 0.3.1

### Patch Changes

- ce5febf: normalize urls with no trailing slashes

## 0.3.0

### Minor Changes

- 419ea76: feat: Upgrade @arizeai/openinference-vercel for improved ai sdk support

## 0.2.1

### Patch Changes

- 8bbff3a: readme examples

## 0.2.0

### Minor Changes

- de6f111: refactor to use phoenix-otel across the client

## 0.1.0

### Minor Changes

- 08c7419: add support for passing instrumentation to register"

## 0.0.1

### Patch Changes

- c9a35c3: initial release of phoenix-otel
