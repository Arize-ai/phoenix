---
"@arizeai/phoenix-evals": patch
---

Accept the `ai` 7 and `@ai-sdk/otel` 1 releases in a range instead of pinning one release each. A model from a current `@ai-sdk/*` provider, such as `anthropic("claude-sonnet-4-6")` from `@ai-sdk/anthropic`, now type-checks as an evaluator's `model`. The pinned `ai` 7.0.152 typed models against an older provider spec, so passing such a model was a type error.
