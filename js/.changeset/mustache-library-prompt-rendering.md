---
"@arizeai/phoenix-client": minor
---

Render `MUSTACHE` prompt templates with the `mustache` library (with HTML escaping disabled) so `formatPromptMessages`, `toSDK`, `toOpenAI`, `toAnthropic`, and `toAI` match Phoenix server rendering.

- Resolves dotted placeholders such as `{{ input.query }}` against nested objects (`{ input: { query: "hello" } }`) and supports full Mustache syntax (sections, inverted sections, comments, and delimiter changes).
- Preserves literal `{{...}}` sequences inside supplied variable values instead of re-substituting them.
- Widens `Variables` to `Record<string, unknown>` to accept nested objects and arrays.

**Migration:** Callers that previously supplied flat dotted keys (such as `{ "input.query": "hello" }`) for `{{ input.query }}` must pass nested objects (`{ input: { query: "hello" } }`) instead, because Mustache dotted-name lookup traverses nested properties and renders flat dotted keys as empty strings.
