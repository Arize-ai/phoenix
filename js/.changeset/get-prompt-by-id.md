---
"@arizeai/phoenix-client": patch
---

Fix `getPrompt` returning null for a `{ promptId }` selector. It now fetches `GET /v1/prompts/{prompt_identifier}/latest` with the prompt id, as it already did for a name.
