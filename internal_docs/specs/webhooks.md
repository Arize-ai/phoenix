# Webhooks

This document records current thinking about webhooks, not settled rules. Where it and the code
differ, the code is right.

## Terminology

| Term | Meaning | Same name in |
| --- | --- | --- |
| Event | A change to a resource. Its event type is `{resource}.{action}`, such as `prompt_version_tag.updated`. | Stripe, Standard Webhooks |
| Event log | The table of events. An event is written in the same transaction as its change. | Transactional outbox |
| Destination | Where events are sent. v1 has one destination type, `webhook`. | Stripe event destinations |
| Webhook | A destination that receives signed HTTP POST requests at a URL. | GitHub, Stripe, Shopify |
| Event route | Sends one event type to one destination. | Alertmanager routes, EventBridge rules |
| Delivery | One event sent to one destination. It is pending until it is delivered or failed. | GitHub, Stripe, Shopify |
| Delivery attempt | One try at sending a delivery. | Stripe |
| Receiver | The user's server at the webhook URL. | Standard Webhooks |

Don't call an event route a "subscription", because GraphQL uses that word. Don't call a webhook an
"endpoint", because REST uses that word. Don't call a delivery a "notification", because MCP uses
that word.

