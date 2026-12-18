---
"@arizeai/phoenix-client": minor
---

Render `MUSTACHE` prompts with the `mustache` library so they match the Phoenix server. Dotted names such as `{{ input.query }}` now read nested values, so pass `{ input: { query: "hello" } }` instead of a flat `{ "input.query": "hello" }` key. Sections, inverted sections, and comments now render, a value that contains `{{...}}` is no longer rendered as a template, and partials render as empty strings. Formatting now throws if a top-level variable in the template is missing from `variables`, instead of leaving the tag in the text.
