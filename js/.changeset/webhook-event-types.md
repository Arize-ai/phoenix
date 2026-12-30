---
"@arizeai/phoenix-client": patch
"@arizeai/phoenix-testing": patch
---

Add generated types for the experimental webhook events in the OpenAPI schema's `webhooks` section, such as `ProjectEvent`, `PromptVersionTagEvent` and `DestinationTestEvent`. Each event has `id`, `type`, `resource_type`, `action`, `timestamp`, an optional `actor` and `data`. In `DestinationTestEvent`, `data` is empty; in the other events it holds the object that changed under the key named by `resource_type`, using the same type as the matching REST API response, and references to its parents beside it.

The `LocalUser` type no longer has a `password` field. The REST API never returned one, and now no response or webhook payload can carry a password.
