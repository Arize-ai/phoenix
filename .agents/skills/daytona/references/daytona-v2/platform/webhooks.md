# Webhooks

Signed HTTP requests that notify your endpoints when sandboxes and other resources change.

Webhooks are HTTP requests that a platform sends to a registered address when a sandbox or a related resource changes. They let a program react to a change as it happens, instead of polling for the state of each sandbox.

Daytona sends webhooks per organization, and every endpoint receives them signed with its own secret. Each delivery names a versioned event type and holds the resource with the same field names and values as a read of that resource. Events from every project of the organization go to the same endpoints.

Use webhooks to start work when a sandbox is ready, or to react before the wallet runs out. Turn them on and manage the endpoints in the dashboard. A delivery is retried until the endpoint acknowledges it, so a receiver can get the same event more than once.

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

Enable webhooks to start sending the events of an organization to its endpoints. Enabling sets up the sending side once, so later changes add or remove endpoints without enabling again.

A webhook setup of an organization covers every project in it, and a repeated setup changes nothing. No event is sent until the organization has at least one endpoint that subscribes to its type.

Enable webhooks once per organization, before you add the first endpoint. Use the dashboard, where the Webhooks page opens the endpoint manager once the setup completes. Events that occurred before an endpoint existed are not sent to it.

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

### Get the webhook status

Get the webhook status to see whether webhooks are on for the organization and whether it has an endpoint. An organization that already had webhooks in Daytona v1 shows as enabled.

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

## Endpoints

Endpoints are the URLs that receive webhook deliveries. Each endpoint subscribes to a set of event types and has its own signing secret, so a receiver can check that a request came from the sender.

The endpoints of an organization are its webhook receivers, kept in an endpoint manager that the dashboard embeds. An endpoint without an event type filter receives every event type, including the types added later.

Add an endpoint for each service that reacts to events, and subscribe it only to the event types it handles. Rotate its signing secret and inspect its deliveries in the same manager. A manager session expires after one hour, and the page opens a new one on your return.

1. Go to [Daytona Webhooks ↗](https://app.daytona.com/dashboard/webhooks)
2. Click **Add endpoint**
3. Enter the **Endpoint URL**
4. Select the event types under **Subscribe to events**
5. Click **Create**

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

### Check for new endpoints

Check for new endpoints to send events to an endpoint as soon as it is added. Daytona checks whether an organization has an endpoint at most once a minute, so a first endpoint can miss the events of that minute. The dashboard checks after each endpoint change it makes.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/webhooks/refresh-endpoints' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

## Events

Events are the changes on a platform that trigger a webhook, each named by an event type. A type names the resource and the change, such as a creation or a change of status.

The event types on this page are versioned: every type starts with its version, and a payload keeps its fields within that version. A breaking change to a payload ships under a new version, beside the current one.

Subscribe an endpoint to the event types of the resources it tracks. Accept event types and statuses that the receiver does not recognize, because new values are added within a version. Only named images send events, so an anonymous image sends its first event when you [promote](../python-sdk/images.md#promote-images) it.

| **Event**                   | **ID**                       | **Description**                                                                                                                       |
| --------------------------- | ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| **Sandbox created**         | `v2.sandbox.created`         | A sandbox was created.                                                                                                                |
| **Sandbox status changed**  | `v2.sandbox.status_changed`  | A sandbox changed status.                                                                                                             |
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
| **`sandbox`**         | The sandbox, in the sandbox events.                                                                  |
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
| **`class`**      | The sandbox class: `linux` or `macos`.                                                                                                                       |
| **`region_id`**  | The region the sandbox runs in.                                                                                                                              |
| **`labels`**     | The labels of the sandbox, as an object of string keys and values.                                                                                           |
| **`created_at`** | When the sandbox was created, as an RFC 3339 timestamp in UTC.                                                                                               |
| **`error`**      | The failure detail, or `null` when no failure is recorded.                                                                                                   |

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
| **`status`**     | The build status: `pending`, `building`, `ready`, or `failed`.                                   |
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

A verification of a delivery checks its signature against the raw request body, before any parsing, and the signing secret of the endpoint. The delivery is an HTTP POST with a JSON body, and any response other than a 2xx status makes it retry under the same message ID.

Verify every delivery with a Svix webhook verification library and the signing secret of the endpoint from the dashboard. Reject a delivery whose signature does not match, and deduplicate the rest on the message ID. Reject a timestamp more than five minutes from the current time as a replay.

| **Header**           | **Description**                                                                         |
| -------------------- | --------------------------------------------------------------------------------------- |
| **`svix-id`**        | The message ID, which stays the same when a delivery is retried.                        |
| **`svix-timestamp`** | The send time, in seconds since the Unix epoch.                                         |
| **`svix-signature`** | The signature, made with the signing secret of the endpoint, which starts with `whsec_`. |

## Permissions

Webhooks are scoped to the organization and governed by two organization permissions, which you can grant through an [organization role](../python-sdk/organizations.md#roles). Webhook requests require a signed-in user token, and an [organization API key](../python-sdk/api-keys.md#organization-api-keys) cannot manage webhooks.

The [audit logs](../python-sdk/audit-logs.md) record enabling webhooks and opening the endpoint manager.

| **Permission**           | **Grants**                                                                                                   |
| ------------------------ | ------------------------------------------------------------------------------------------------------------ |
| **`read:organization`**  | Get the webhook status of the organization                                                                    |
| **`write:organization`** | Enable webhooks, open the endpoint manager to add, change, and remove endpoints, and check for new endpoints |
