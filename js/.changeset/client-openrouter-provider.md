---
"@arizeai/phoenix-client": patch
---

Add `OPENROUTER` to the built-in model provider enum in the generated REST API types. OpenRouter is now a first-class OpenAI-compatible provider, so the agent chat request body's provider selection accepts `"OPENROUTER"`.
