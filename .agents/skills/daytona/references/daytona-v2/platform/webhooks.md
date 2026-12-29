# Webhooks

Notifications of changes to sandboxes and other resources, sent as HTTP requests to your endpoints.

Webhooks are HTTP requests that a platform sends to a registered address when a sandbox or a related resource changes. They let a program react to a change as it happens, instead of polling for the state of each sandbox.

Daytona sends webhooks per organization, and events from every project of the organization go to the same endpoints. Each delivery reports one change to a sandbox or a related resource, and every endpoint subscribed to its event type receives its own copy.

Use webhooks to start work when a sandbox is ready, or to react before the wallet runs out. Turn them on and manage the endpoints in the dashboard. Work then starts as soon as the change that it waits for happens.

## Contents

- [Use cases](#use-cases)
- [Enable webhooks](#enable-webhooks)
- [Endpoints](#endpoints)
- [Events](#events)
- [Payloads](#payloads)
- [Verify deliveries](#verify-deliveries)
- [Permissions](#permissions)

## Use cases

Webhooks are used when a program must act on a change in the organization as soon as it happens.

- **Sandbox readiness.** A program that creates sandboxes waits for each one to boot before it sends work. The sandbox status change event fires when the sandbox reaches the running status, and carries the status it left.

- **Image builds.** A build pipeline waits for an image to finish building before it creates sandboxes from it. The image status change event reports the build as ready or failed, and a failed image carries its error.

- **Balance alerts.** Automation pauses noncritical work before the organization is suspended. The low balance event is sent at the same time as the low balance email, with the threshold and the wallet balances.

- **Resource inventory.** An external system mirrors the sandboxes, volumes, images, and snapshots of an organization. The created, status change, and deleted events keep the copy current. The labels of each sandbox map it to an owner.

## Enable webhooks

Enable webhooks to start sending the events of an organization to its endpoints. Webhooks are HTTP requests that a platform sends to a registered address when a sandbox or a related resource changes.

1. Go to [Daytona Webhooks ↗](https://app.daytona.com/dashboard/webhooks)
2. Click **Enable webhooks**

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/webhooks/initialize' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "organization_id": "ORGANIZATION_ID",
  "initialized": true,
  "svix_application_id": "SVIX_APPLICATION_ID",
  "has_endpoints": false,
  "last_error": null,
  "created_at": "2026-09-10T12:00:00Z",
  "updated_at": "2026-09-10T12:00:00Z"
}
```

| **Response field** | **Description** |
| --- | --- |
| `organization_id` | ID of the organization.<br />**Format:** a UUID |
| `initialized` | Flag that is `true` when webhooks are enabled for the organization.<br />**Value:** `true` for an organization that set up webhooks in Daytona v0 |
| `svix_application_id` | ID of the webhook application at the webhook provider.<br />**Optional** |
| `has_endpoints` | Flag that is `true` when the organization had at least one endpoint at the last endpoint check. |
| `last_error` | Summary of the error of the last failed enable.<br />**Optional** |
| `created_at` | Time when the webhook state of the organization was first recorded.<br />**Optional**<br />**Format:** an RFC 3339 timestamp |
| `updated_at` | Time of the last change to the webhook state of the organization.<br />**Optional**<br />**Format:** an RFC 3339 timestamp |

> **Notes:**
>
> - **Prerequisites:** The request must use a signed-in user token, not an API key.
> - **Effects:** On an organization that already has webhooks, the request returns the current status and changes nothing, so it is safe to repeat.
> - **Recovery:** On a failed enable, send the same request again, because a success clears the last_error value of the status.

### Get the webhook status

Get the webhook status to see whether webhooks are on for the organization and whether it has an endpoint. A status is a report of the state of a service at the moment of the request.

1. Go to [Daytona Webhooks ↗](https://app.daytona.com/dashboard/webhooks)

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/webhooks' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "organization_id": "ORGANIZATION_ID",
  "initialized": true,
  "svix_application_id": "SVIX_APPLICATION_ID",
  "has_endpoints": true,
  "last_error": null,
  "created_at": "2026-09-10T12:00:00Z",
  "updated_at": "2026-09-10T12:05:00Z"
}
```

| **Response field** | **Description** |
| --- | --- |
| `organization_id` | ID of the organization.<br />**Format:** a UUID |
| `initialized` | Flag that is `true` when webhooks are enabled for the organization.<br />**Value:** `true` for an organization that set up webhooks in Daytona v0 |
| `svix_application_id` | ID of the webhook application at the webhook provider.<br />**Optional** |
| `has_endpoints` | Flag that is `true` when the organization had at least one endpoint at the last endpoint check. |
| `last_error` | Summary of the error of the last failed enable.<br />**Optional** |
| `created_at` | Time when the webhook state of the organization was first recorded.<br />**Optional**<br />**Format:** an RFC 3339 timestamp |
| `updated_at` | Time of the last change to the webhook state of the organization.<br />**Optional**<br />**Format:** an RFC 3339 timestamp |

> **Notes:**
>
> - **Prerequisites:** The request must use a signed-in user token, not an API key.
> - **Effects:** The has_endpoints value holds the result of the last endpoint check, so [check for new endpoints](#check-for-new-endpoints) after you add one.

## Endpoints

Endpoints are the URLs that receive webhook deliveries. Each endpoint subscribes to a set of event types and has its own signing secret, so a receiver can check that a request came from the sender.

1. Go to [Daytona Webhooks ↗](https://app.daytona.com/dashboard/webhooks)
2. Click **Create Endpoint**
3. Enter the endpoint URL in **URL**
4. Select the event types under **Events**
5. Click **Create Endpoint**

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/webhooks/portal-access' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "token": "PORTAL_TOKEN",
  "url": "PORTAL_URL"
}
```

| **Response field** | **Description** |
| --- | --- |
| `token` | Session token for the endpoint manager. |
| `url` | URL of the endpoint manager, with the session token in it. |

> **Notes:**
>
> - **Prerequisites:** The request must use a signed-in user token, not an API key. [Enable webhooks](#enable-webhooks) must come first for the organization.
> - **Limits:** The portal URL and token expire after one hour.
> - **Effects:** The response holds a link to the endpoint manager, so open the URL in a browser to add, change, and remove endpoints.

### Check for new endpoints

Check for new endpoints to send events to an endpoint as soon as it is added. A sender that looks for new endpoints only at intervals misses the events between an add and its next check.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/webhooks/refresh-endpoints' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Prerequisites:** The request must use a signed-in user token, not an API key. [Enable webhooks](#enable-webhooks) must come first for the organization.
> - **Effects:** The request updates the has_endpoints value of the [webhook status](#get-the-webhook-status) and returns no body.

## Events

Events are the changes on a platform that trigger a webhook, each named by an event type. A type names the resource and the change, such as a creation or a change of status.

The event types on this page are versioned: every type starts with its version, and a payload keeps its fields within that version. A breaking change to a payload ships under a new version, beside the current one, while new types and statuses can appear within a version.

Subscribe an endpoint to the event types of the resources it tracks, and leave out the types it does not act on. Read the [payloads](#payloads) for the fields each event carries. The endpoint then receives only the deliveries that its program acts on.

| **Event**                   | **ID**                       | **Description**                                                                                                                       |
| --------------------------- | ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| **Sandbox created**         | `v2.sandbox.created`         | A sandbox was created.                                                                                                                |
| **Sandbox status changed**  | `v2.sandbox.status_changed`  | A sandbox changed status.                                                                                                             |
| **Sandbox start timed out** | `v2.sandbox.start_timed_out` | A start, resume, or restart of a sandbox was not placed on a host before its deadline, and the sandbox returned to rest.             |
| **Volume created**          | `v2.volume.created`          | A volume was created.                                                                                                                 |
| **Volume status changed**   | `v2.volume.status_changed`   | A volume changed status, including the change to `deleted` when it is deleted.                                                        |
| **Image created**           | `v2.image.created`           | An image was created, or an anonymous image was promoted.                                                                             |
| **Image status changed**    | `v2.image.status_changed`    | An image changed status.                                                                                                              |
| **Image deleted**           | `v2.image.deleted`           | An image was deleted.                                                                                                                 |
| **Snapshot created**        | `v2.snapshot.created`        | A snapshot was created.                                                                                                               |
| **Snapshot status changed** | `v2.snapshot.status_changed` | A snapshot changed status.                                                                                                            |
| **Snapshot deleted**        | `v2.snapshot.deleted`        | A snapshot was deleted.                                                                                                               |
| **Wallet low balance**      | `v2.wallet.low_balance`      | The wallet balance is at or below the [balance notification](./billing.md#balance-notification) threshold, sent with the low balance email. |
| **Wallet depleted**         | `v2.wallet.depleted`         | The wallet balance ran out and the organization is being [suspended](./billing.md#suspension), sent with the depleted balance email. |

## Payloads

A webhook payload is the body of a delivery, usually a JSON object that the receiver parses. It describes one event: what changed, when it changed, and the state of the resource after the change.

The payload of an event is an envelope around the resource it is about, with the same field names and values as a read of that resource. A status change also holds the previous status, and a deletion holds the resource as it was when it was deleted.

Read the resource from the payload instead of fetching it again, because the payload holds its state at the change. Order the events of one resource by the time each one occurred, not by the time it was sent, because deliveries arrive in no fixed order.

| **Envelope field**             | **Description**                                                                                                  |
| --------------------- | ---------------------------------------------------------------------------------------------------------------- |
| **`type`**            | The [event type](#events).                                                                                        |
| **`timestamp`**       | When the delivery was sent, as an RFC 3339 timestamp in UTC.                                                     |
| **`organization_id`** | The ID of the organization that owns the resource.                                                               |
| **`project_id`**      | The ID of the project that owns the resource, in every event except the wallet events.                           |
| **`occurred_at`**     | When the event occurred, as an RFC 3339 timestamp in UTC with microsecond precision.                             |
| **`from_status`**     | The status before the change, in the status changed events only.                                                 |
| **`sandbox`**         | The sandbox, in the sandbox events. In the sandbox start timed out event, it holds only `id`, `status`, and `last_error`. |
| **`volume`**          | The volume, in the volume events.                                                                     |
| **`image`**           | The image, in the image events.                                                                        |
| **`snapshot`**        | The snapshot, in the snapshot events.                                                               |
| **`wallet`**          | The wallet, in the wallet events.                                                                     |
| **`threshold_cents`** | The balance notification threshold in cents, in the wallet low balance event only.                               |
| **`currency`**        | The lowercase ISO 4217 currency code of the threshold, `usd`, in the wallet low balance event only.             |

| **Sandbox field**        | **Description**                                                                                                                                              |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **`id`**         | The sandbox ID.                                                                                                                                              |
| **`name`**       | The sandbox name.                                                                                                                                            |
| **`status`**     | The sandbox status: `queued`, `pending`, `assigned`, `booting`, `running`, `pausing`, `paused`, `stopping`, `stopped`, `deleting`, `deleted`, `failed`, or `lost`. |
| **`class`**      | The sandbox class: `linux`, `gpu`, or `macos`.                                                                                                                     |
| **`region_id`**  | The region the sandbox runs in.                                                                                                                              |
| **`labels`**     | The labels of the sandbox, as an object of string keys and values.                                                                                           |
| **`created_at`** | When the sandbox was created, as an RFC 3339 timestamp in UTC.                                                                                               |
| **`error`**      | The failure detail, or `null` when no failure is recorded.                                                                                                   |
| **`last_error`** | Why the start, resume, or restart ended without running the sandbox, `QUEUE_TIMEOUT`, in the sandbox start timed out event only.                           |

| **Volume field**        | **Description**                                                         |
| ---------------- | ----------------------------------------------------------------------- |
| **`id`**         | The volume ID.                                                          |
| **`name`**       | The volume name, unique in the project.                                 |
| **`type`**       | The volume type: `disk` or `bucket`.                                    |
| **`status`**     | The volume status: `ready`, `deleting`, `deleted`, or `error`.          |
| **`size_gib`**   | The size of a disk volume in GiB, or `null` for a bucket volume.        |
| **`created_at`** | When the volume was created, as an RFC 3339 timestamp in UTC.           |
| **`error`**      | The failure detail, or `null` when no failure is recorded.              |

| **Image field**        | **Description**                                                                                  |
| ---------------- | ------------------------------------------------------------------------------------------------ |
| **`id`**         | The image ID.                                                                                    |
| **`name`**       | The image name.                                                                                  |
| **`status`**     | The build status: `queued`, `pending`, `building`, `ready`, or `failed`.                         |
| **`origin`**     | How the image was created: `registry`, `dockerfile`, `capture`, `windows`, or `macos`.           |
| **`class`**      | The sandbox class that the image supports.                                                       |
| **`region_id`**  | The home region of the image.                                                                    |
| **`created_at`** | When the image was created, as an RFC 3339 timestamp in UTC.                                     |
| **`error`**      | The build failure reason, or `null` when no failure is recorded.                                 |

| **Snapshot field**        | **Description**                                                                                 |
| ---------------- | ----------------------------------------------------------------------------------------------- |
| **`id`**         | The snapshot ID.                                                                                |
| **`name`**       | The snapshot name, unique in the project.                                                       |
| **`status`**     | The snapshot status: `pending`, `building`, `ready`, or `failed`.                               |
| **`kind`**       | The snapshot kind, `full` for a capture of memory and disk.                                     |
| **`class`**      | The sandbox class, `linux`.                                                                     |
| **`sandbox_id`** | The ID of the sandbox the snapshot was captured from, or `null` when that sandbox no longer exists. |
| **`region_id`**  | The home region of the snapshot.                                                                |
| **`created_at`** | When the snapshot was created, as an RFC 3339 timestamp in UTC.                                 |
| **`error`**      | The failure detail, or `null` when the capture has not failed.                                  |

| **Wallet field**                        | **Description**                                                                                                                                               |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`balance_cents`**              | The total available balance in cents, which leaves out the unbilled usage of the current month and can be above the threshold.                                |
| **`free_credits_balance_cents`** | The promotional credit balance in cents, after the unbilled usage of the current month.                                                                       |
| **`paid_credits_balance_cents`** | The purchased credit balance in cents, after the unbilled usage of the current month.                                                                         |
| **`currency`**                   | The lowercase ISO 4217 currency code, `usd`.                                                                                                                  |

## Verify deliveries

Verify deliveries to confirm that each request came from the sender and was not changed or replayed. A signature is a hash of the request body and its timestamp, made with a secret that only the sender and the receiver hold.

A verification of a delivery checks its signature against the raw request body, before any parsing, and the signing secret of the endpoint. A delivery passes only when both match what the sender signed.

Verify every delivery before acting on it, so a forged or altered request never starts work. Check each one with a webhook verification library and the signing secret of the endpoint from the dashboard. A receiver then acts only on deliveries that the platform sent.

| **Header**           | **Description**                                                                         |
| -------------------- | --------------------------------------------------------------------------------------- |
| **`svix-id`**        | The message ID, which stays the same when a delivery is retried. A delivery is retried until the endpoint acknowledges it, so a receiver can get the same message more than once. |
| **`svix-timestamp`** | The send time, in seconds since the Unix epoch. A Svix verification library rejects a delivery whose send time is more than 5 minutes from its current time. |
| **`svix-signature`** | The signature, made with the signing secret of the endpoint, which starts with `whsec_`. |

## Permissions

Webhooks are scoped to the organization and governed by two organization permissions, which you can grant through an [organization role](../python-sdk/organizations.md#roles). Webhook requests require a signed-in user token, and an [organization API key](../python-sdk/api-keys.md#organization-api-keys) cannot manage webhooks.

The [audit logs](../python-sdk/audit-logs.md) record enabling webhooks and opening the endpoint manager.

| **Permission**           | **Grants**                                                                                                   |
| ------------------------ | ------------------------------------------------------------------------------------------------------------ |
| **`read:organization`**  | Get the webhook status of the organization                                                                    |
| **`write:organization`** | Enable webhooks, open the endpoint manager to add, change, and remove endpoints, and check for new endpoints |
