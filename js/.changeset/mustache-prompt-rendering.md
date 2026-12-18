---
"@arizeai/phoenix-client": minor
---

Render `MUSTACHE` prompts with the `mustache` library so they match the Phoenix server. Dotted names such as `{{ input.query }}` now read nested values, so pass `{ input: { query: "hello" } }` instead of a flat `{ "input.query": "hello" }` key. Sections, inverted sections, and comments now render, a value that contains `{{...}}` is no longer rendered as a template, and partials render as empty strings. `{{{ name }}}` and `\{{ name }}` are now Mustache tags, not literal text. When a top-level variable that the template reads is missing from `variables`, or a section is unclosed, `toSDK` throws `PromptTemplateFormatError` instead of leaving the tag in the text.
