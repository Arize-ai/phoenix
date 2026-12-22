# Webhooks

This document records current thinking about webhooks, not settled rules. Where it and the code
differ, the code is right. It starts with terminology. Architecture and data model sections follow
as the work on `version-webhooks` lands.

## Terminology

Where a well-known platform already names a concept, Phoenix uses the same name. The last column
gives the source.

### What people see, in the UI, the API and the docs

| Term | Meaning in Phoenix | Used the same way by |
| --- | --- | --- |
| **Event** | A record that a resource changed, such as `prompt_version_tag.updated`. It has an `id`, a `type`, an `actor`, a `timestamp` and `data`. An event is not an OpenTelemetry span event, and not a `DmlEvent`, which is an in-memory signal that refreshes caches. | Stripe, Standard Webhooks |
| **Event type** | `{resource}.{action}`, such as `project.created`. The types are declared in the `webhooks` section of the OpenAPI schema. | Stripe (`customer.created`), Standard Webhooks (`user.created`) |
| **Payload** | The JSON body of an event. `data` holds a snapshot of the resource, in the same shape as the REST API returns it, as the resource was when the event was recorded. | Stripe "snapshot" events |
| **Destination** | Where events are sent. It has a **destination type**. `webhook` is the only type in v1. Later types may include Slack, PagerDuty, Amazon EventBridge and Azure Event Grid. | Stripe event destinations (`type`), Grafana contact points |
| **Webhook** | A destination of type `webhook`: an HTTPS URL and a signing secret. | GitHub, Stripe, Shopify |
| **Event route** | Subscribes a destination to one event type. A route may be limited to a source, such as a project or, later, a monitor. | Alertmanager routes, EventBridge rules |
| **Delivery** | One event sent to one destination. A delivery is pending until it is delivered or failed. "Retrying" is a pending delivery that has failed attempts; it is not a status of its own. | GitHub "Recent deliveries", Stripe "event deliveries", Shopify |
| **Delivery attempt** | One try at sending a delivery. Phoenix records its status code, its duration and, for a failure, its error type. | Stripe "delivery attempt", Svix "message attempt" |
| **Receiver** | The user's server at the webhook URL. | Standard Webhooks "webhook consumers (receivers)" |
| **Signing secret** | The secret, prefixed `whsec_`, that Phoenix uses to sign each request. It is shown once, when the webhook is created. | Standard Webhooks, Stripe |
| **`webhook-id`, `webhook-timestamp`, `webhook-signature`** | The request headers. `webhook-id` is the event `id`, and it stays the same on every retry, so receivers can discard duplicates. | Standard Webhooks |
| **Test event** | An event that Phoenix sends to one destination, so that a receiver can check its signature verification. | GitHub `ping`, Stripe test webhooks |

### In the code and the schema

| Term | Meaning | Used the same way by |
| --- | --- | --- |
| **Event log** | The table of recorded events. A write path adds to it in the same transaction as the change, so a change that rolls back records nothing. | Transactional outbox (microservices.io) |
| **Record** | Writing an event to the event log, inside the write path's transaction. | |
| **Fan-out** | Creating one delivery for each enabled destination with a matching event route. | |
| **Event bus** | The in-process path from a write path to the event log and to other subscribers, such as MCP notifications. | Amazon EventBridge event bus |
| **Delivery worker** | The daemon, run on every replica, that sends pending deliveries and records delivery attempts. | |
| **Error type** | Why an attempt failed, from a short fixed list such as `timeout` or `http_error`. | OpenTelemetry `error.type` |

### Later, not in v1

| Term | Meaning | Used the same way by |
| --- | --- | --- |
| **Monitor** | A user-configured check, such as error rate over a threshold, that records an event when its state changes. A monitor sends to destinations through event routes. | Datadog monitors |
| **Alert** | What a monitor raises. Its event names are not decided yet. | Alertmanager, Grafana |

### Terms we don't use

| Avoid | Use instead | Why |
| --- | --- | --- |
| Subscription | Event route | It collides with GraphQL subscriptions. |
| Endpoint, for the configured object | Webhook or destination | It collides with REST endpoints. |
| Notification | Delivery | MCP and in-app notifications already use the word. |
| Kind | Type (destination type, error type) | Stripe and OpenTelemetry use "type". |
| Route, for an HTTP handler | REST endpoint | It keeps "route" for event routes. |
| Trigger | Monitor | "Trigger" is not used for webhooks. |

Receiver is the one name that differs between platforms. In Standard Webhooks it is the remote
server, as it is here. In Alertmanager a "receiver" is the configured target, which Phoenix calls a
destination.
