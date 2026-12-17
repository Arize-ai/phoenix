---
"@arizeai/phoenix-client": minor
---

Render `MUSTACHE` prompt templates with the `mustache` library (with HTML escaping disabled) so `formatPromptMessages`, `toSDK`, `toOpenAI`, `toAnthropic`, and `toAI` align dotted-name lookup and Mustache syntax with the Phoenix server.

- Resolves dotted placeholders such as `{{ input.query }}` against nested objects (`{ input: { query: "hello" } }`) and supports full Mustache syntax (sections, inverted sections, comments, and delimiter changes).
- Preserves literal `{{...}}` sequences inside supplied variable values instead of re-substituting them.
- Widens `Variables` to `Record<string, unknown>` to accept nested objects and arrays.
- Unlike the Phoenix server and Python SDK (which raise `TemplateFormatterError` when a root variable is missing, including section roots such as `{{^items}}`), the TypeScript SDK follows `mustache.js` and renders missing variables as empty (for example, `{{^items}}none{{/items}}` with `{}` renders `none`).

**Migration:**
- **Flat dotted keys:** Callers that previously supplied flat dotted keys (such as `{ "input.query": "hello" }`) for `{{ input.query }}` must pass nested objects (`{ input: { query: "hello" } }`) instead, because Mustache dotted-name lookup traverses nested properties and renders flat dotted keys as empty strings.
- **Literal double braces:** Text such as `{{"a": 1}}` is now parsed as a Mustache tag and rendered empty instead of staying literal. Use Mustache set-delimiter tags (for example, `{{=<% %>=}}`) or switch to `NONE` template format when braces are literal.
- **Triple-brace tags:** Tags such as `{{{x}}}` are now rendered as unescaped Mustache tags instead of kept literally as written.
- **Unclosed or mismatched tags:** Malformed Mustache tags (such as `{{#section}}` without a matching `{{/section}}`) now throw parse errors instead of passing through unchanged.
