# Webhooks

This document records current thinking about webhooks, not settled rules. Where it and the code
differ, the code is right.

## Terminology

| Term | Meaning | Same name in |
| --- | --- | --- |
| Event | A change to a resource. Its event type is `{resource}.{action}`, such as `prompt_version_tag.updated`. | Stripe, Standard Webhooks |
| Event log | The table of events. An event is written in the same transaction as its change. | Transactional outbox |
| Destination | Where events are sent, and which event types it receives. v1 has one destination type, `webhook`. | Stripe event destinations |
| Webhook | A destination that receives signed HTTP POST requests at a URL. | GitHub, Stripe, Shopify |
| Delivery | One event sent to one destination. It is pending until it is delivered or failed. | GitHub, Stripe, Shopify |
| Delivery attempt | One try at sending a delivery. | Stripe |
| Receiver | The user's server at the webhook URL. | Standard Webhooks |

Don't call a webhook a "subscription" or an "endpoint", because GraphQL and REST use those words.
Don't call a delivery a "notification", because MCP uses that word.

## Webhook URLs are not secret

A webhook's URL is stored as plain text and shown to admins, so they can see where a webhook that
isn't arriving was sent. Receivers should verify the signature, not rely on a token in the URL. A
destination type whose URL is itself the credential, such as a Slack incoming webhook, keeps the URL
in the encrypted `secret` column.
