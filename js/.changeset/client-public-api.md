---
"@arizeai/phoenix-client": minor
"@arizeai/phoenix-cli": patch
---

Limit the public API of `@arizeai/phoenix-client` to user-facing exports. The following were undocumented internals and are no longer exported:

- The `@arizeai/phoenix-client/utils/*` subpath, including `assertUnreachable`, `Channel`, `CLOSED`, `ChannelError`, `isClosed`, `ensureString`, `formatPromptMessages`, `getPromptBySelector`, `isHttpError`, `isHttpErrorWithStatus`, `isObject`, `noopLogger`, `pluralize`, `promisifyResult`, `resolvePromptIdentifier`, `resolvePromptVersionId`, `safelyParseJSON`, `safelyStringifyJSON`, `schemaMatches`, `toObjectHeaders`, `getDatasetUrl`, `getDatasetExperimentsUrl` and `getExperimentUrl`.
- From `@arizeai/phoenix-client`: `capabilityLabel`, `formatApiError`, `formatVersion`, `parseSemanticVersion`, `satisfiesMinVersion`, `getMergedOptions`, `readProblemDetail` and `PHOENIX_SERVER_VERSION_HEADER`.
- From `@arizeai/phoenix-client/experiments`: `fromPhoenixLLMEvaluator`.
- From `@arizeai/phoenix-client/prompts`: `PROVIDER_TO_SDK`.
- From `@arizeai/phoenix-client/vitest/reporter`: `formatSuiteSummary` and `printSuiteSummaries`.
- The type-only exports of the functions `resolveDatasetIdentifier` (`@arizeai/phoenix-client/evaluators` and `@arizeai/phoenix-client/types/evaluators`), `resolveProjectIdentifier` (`@arizeai/phoenix-client/types/projects`), `resolveAnnotationConfigIdentifier` (`@arizeai/phoenix-client/types/annotationConfigs`), and `isPromptToolRaw` and `isPromptToolFunction` (`@arizeai/phoenix-client/types/prompts`). The `./types/*` subpath resolves to declaration files only, so these functions could not be called through it.

To migrate:

- Instead of `getMergedOptions`, read the resolved options from `createClient(...).config`.
- Instead of `parseSemanticVersion` and `satisfiesMinVersion`, call `client.getServerVersion()` and `ensureServerCapability()`, which stay exported.
- Instead of `HttpError` checks with `isHttpError`, use `error instanceof HttpError`. The parsed problem details are on `error.problem`, so `readProblemDetail` is not needed.
- Pass `@arizeai/phoenix-evals` evaluators to `runExperiment()` or `evaluateExperiment()` directly instead of converting them with `fromPhoenixLLMEvaluator`.
- Use `toSDK()` instead of `PROVIDER_TO_SDK`.

The other removed exports have no replacement. `@arizeai/phoenix-cli` now uses its own copies of the helpers it imported from these exports, with no change in behavior.
