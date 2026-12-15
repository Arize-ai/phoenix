---
"@arizeai/phoenix-client": patch
"@arizeai/phoenix-testing": patch
---

Add generated types for the experimental webhook events in the OpenAPI schema's `webhooks` section, such as `ProjectEvent`, `PromptVersionTagEvent` and `WebhookTestEvent`. Each event has `id`, `type`, `resource_type`, `action`, `timestamp`, an optional `actor` and `data`. `data` holds the object that changed under the key named by `resource_type`, using the same type as the matching REST API response, and references to its parents beside it.
