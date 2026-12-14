---
"@arizeai/phoenix-client": patch
"@arizeai/phoenix-testing": patch
---

Add generated types for the webhook events in the OpenAPI schema's `webhooks` section, such as `ProjectEvent` and `PromptVersionTagEvent`. Each event's `data` uses the same type as the matching REST API response.
