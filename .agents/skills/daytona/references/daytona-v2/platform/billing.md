# Billing

Overview of your organization's billing, wallet, and usage details.

Billing covers your [wallet](#wallet) and [spending](#spending). It is pay-as-you-go: you are charged for the resources your sandboxes use, with the guaranteed resources you reserve as a floor. For information on sandbox resource limits and rate limits, see [limits](../python-sdk/limits.md). Billing is scoped to the organization.

## Contents

- [Sandbox billing](#sandbox-billing)
- [Plan](#plan)
- [Wallet](#wallet)
- [Spending](#spending)
- [Suspension](#suspension)
- [Permissions](#permissions)

## Sandbox billing

Daytona bills the compute, memory, GPUs, and operating system of each running sandbox per second. It bills the persistent disk of a persistent sandbox while it runs and while it is stopped or paused, and storage for the data that volumes, snapshots, and images hold. Each rate is priced per hour, and [pricing](https://www.daytona.com/pricing) lists the prices.

| **Rate** | **Unit** | **Billed for** |
| --- | --- | --- |
| **Compute** | Core per hour | The CPU guarantee, or the CPU the sandbox uses when it uses more, at the price of its CPU type |
| **Memory** | GiB per hour | The memory guarantee, or the memory the sandbox uses when it uses more |
| **Ephemeral disk** | GiB per hour | Nothing, since the local NVMe SSD disk of an ephemeral sandbox is free |
| [**Persistent disk**](../python-sdk/persistence.md#filesystem-persistence) | GiB per hour | The data on the disk of a persistent sandbox beyond its image while it runs, stops, or pauses, and the saved memory of a paused one |
| [**Volumes**](../python-sdk/volumes.md) | GiB per hour | The data stored, at the on-demand price only |
| [**Snapshots**](../python-sdk/snapshots.md) | GiB per hour | The memory and disk each snapshot holds |
| [**Images**](../python-sdk/images.md) | GiB per hour | The size of each image in the project, including the captured disk of an image captured from a sandbox, and nothing for platform images |
| **GPU** | GPU per hour | Each GPU attached to the sandbox |
| **Operating system** | Core per hour | Nothing on Linux, and each core on macOS and Windows |
| [**Mac reservation**](../python-sdk/macos-sandboxes.md#reserve-a-mac) | Mac per 24 hours | Each reserved Mac, paid when each 24-hour period starts |

| **Factor** | **Effect on the bill** |
| --- | --- |
| **Running** | Billed per second for every rate except Mac reservations |
| **Stopped or paused** | Not billed for compute, memory, GPUs, or the operating system, while its volumes, its persistent disk, and the saved memory of a paused sandbox stay billed |
| **Deleted** | Not billed |
| [**Preemptible**](../python-sdk/preemption.md#spot-sandboxes) | A lower price than on demand for every rate except persistent disk, volumes, snapshots, images, and Mac reservations |
| [**CPU type**](../python-sdk/linux-sandboxes.md#cpu-types) | One of three compute price tiers, set by the CPU type the create requests and not by the host the sandbox runs on: AMD Zen 3, AWS Graviton3, AWS Graviton4, Graviton, Intel Ice Lake, Apple M4, and a Linux sandbox created without a CPU type; AMD Zen 4, Intel Emerald Rapids, Intel Granite Rapids, Intel Sapphire Rapids, and Apple M4 Pro; AMD Zen 5, AMD Zen 5c, and Apple M5 Pro |
| [**Region**](../python-sdk/regions.md#list-region-price-multipliers) | Set by the price multiplier of the region you request, for every rate except the storage of snapshots and images |
| [**CPU core**](./sandboxes.md#cpu-cores) | The unit that CPU is sized and billed in |
| [**Free credits**](#credit-balances) | Used before paid credits for every rate except GPUs, with a one-time grant on Starter and a monthly grant on Team that expires at the end of each billing period |

## Plan

### Get the plan

Get the plan: the organization's current plan, its limits and entitlements, and any pending change. The plan catalog lists the plans an organization can choose.

1. Go to [Daytona Plan & Limits ↗](https://app.daytona.com/dashboard/limits)
2. Click **Change plan**

**CLI:**

```bash
daytona billing plan get --org ORGANIZATION_ID

# Plan catalog
daytona billing plan list --org ORGANIZATION_ID
```

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/plan' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

# Plan catalog
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/plans' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

### Change the plan

Change the plan. Self-serve changes switch between the Starter and Team plans; the Enterprise plan is arranged with sales. The Team plan has a monthly fee, billed in advance, and includes monthly credits that expire at the end of the billing period. See [pricing](https://www.daytona.com/pricing) for the amounts. A change to Team applies immediately; a pre-paid organization needs a payment method on file first. A change to Starter takes effect at the end of the billing period and shows as pending until then.

1. Go to [Daytona Plan & Limits ↗](https://app.daytona.com/dashboard/limits)
2. Click **Change plan**
3. Click **Upgrade to Team**
4. Click **Upgrade**

**CLI:**

```bash
# starter or team
daytona billing plan set team --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<plan>` | Sets the plan.<br />**Required**<br />**Value:** `starter` or `team`<br />**Example:** `team` |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/plan' \
  --request PUT \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "plan": "team" }'
```

| **Field** | **Description** |
| --- | --- |
| `plan` | Sets the plan.<br />**Required**<br />**Value:** `starter` or `team`<br />**Example:** `"team"` |

## Wallet

[Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet) is the central hub for managing your organization's wallet, including balances, credit consumption, and payment methods. New organizations are provisioned with the billing provider within a few minutes of creation; until then the wallet shows a provisioning notice.

### Redeem coupon

Redeem a coupon to add free credits to your wallet. Each coupon can be redeemed once per organization. Coupon credits may carry an expiration date, shown in [credit balances](#credit-balances).

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Enter the coupon code
3. Click **Redeem**

**CLI:**

```bash
daytona billing coupon redeem COUPON_CODE --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<code>` | Sets the coupon code.<br />**Required**<br />**Format:** 1 to 64 letters, digits, underscores, and hyphens |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/coupons/redeem' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "code": "COUPON_CODE" }'
```

| **Field** | **Description** |
| --- | --- |
| `code` | Sets the coupon code.<br />**Required**<br />**Format:** 1 to 64 letters, digits, underscores, and hyphens |

### Balance

Balance displays the credit balances available to your organization.

| **Field**                 | **Description**                                                           |
| ------------------------- | ------------------------------------------------------------------------- |
| **Total balance**         | The sum of free and paid credits.                                         |
| **Free credits**          | The amount of granted credits, such as coupons or card-connected credits. |
| **Paid credits**          | The amount of purchased credits.                                          |
| **Spent this month**      | Usage charged in the current billing period.                              |
| **Amount due this month** | The open amount of the current invoice, shown only when non-zero.         |

The balance of an organization is its free credits and its paid credits, and free credits are consumed first. When both are exhausted, the paid balance shows the amount due as a negative number.

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Overview** tab

**CLI:**

```bash
daytona billing wallet --org ORGANIZATION_ID
```

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/wallet' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "balance_cents": 12500,
  "free_credits_balance_cents": 2500,
  "paid_credits_balance_cents": 10000,
  "total_spent_this_month_cents": 4321,
  "total_amount_due_this_month_cents": 0,
  "currency": "usd",
  "billing_type": "pre-paid",
  "automatic_top_up": { "enabled": true, "threshold_cents": 2000, "target_cents": 10000, "currency": "usd" }
}
```

### Credit balances

Credit balances itemizes every credit grant and top-up.

| **Field**      | **Description**                      |
| -------------- | ------------------------------------ |
| **Name**       | The grant or top-up.                 |
| **Type**       | Free or paid.                        |
| **Remaining**  | The unspent amount.                  |
| **Granted**    | The original amount.                 |
| **Expires**    | The expiration date, if any.         |
| **Applies to** | The products the credit can pay for. |

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Overview** tab
3. Click **Breakdown and expiration**

**CLI:**

```bash
# Paginated; pass the returned next_cursor as --cursor for more rows, or --all for every page
daytona billing balances --org ORGANIZATION_ID --limit 25
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Reads every page. |
| `--cursor` | Continues from a previous page. |
| `--limit` | Sets the page size.<br />**Default:** `25`<br />**Minimum:** `1`<br />**Maximum:** `100` |

**API:**

```bash
# Paginated; follow next_cursor for more rows
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/balances?limit=25' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the page size.<br />**Minimum:** `1`<br />**Maximum:** `100`<br />**Example:** `25` |

### Balance notification

Balance notification emails the organization's billing contact when the balance drops below a threshold, or the creator when none is set.

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Overview** tab
3. Turn on **Notify when balance is low**
4. Enter the threshold
5. Click **Save**

**CLI:**

```bash
# Threshold in cents
daytona billing balance-notification set --threshold-cents 1000 --org ORGANIZATION_ID

# Billing contact for notifications and receipts
daytona billing contact set --email finance@example.com --org ORGANIZATION_ID

# Read the current rule
daytona billing balance-notification get --org ORGANIZATION_ID

# Read the billing contact
daytona billing contact get --org ORGANIZATION_ID

# Turn off the notification
daytona billing balance-notification delete --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--threshold-cents` | Sets the balance in cents below which the notification is sent.<br />**Required**<br />**Minimum:** `500`<br />**Maximum:** `5000000`<br />**Example:** `1000` |
| `--email` | Sets the billing contact email for notifications and receipts.<br />**Example:** `finance@example.com` |

**API:**

```bash
# Threshold in cents
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/balance-notification' \
  --request PUT \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "threshold_cents": 1000 }'

# Billing contact for notifications and receipts
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/contact' \
  --request PUT \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "email": "finance@example.com" }'

# Read the current rule: { "enabled": true, "threshold_cents": 1000, "currency": "usd" }
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/balance-notification' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

# Read the billing contact. effective_email is the address mail goes to: email, or the creator's email when unset
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/contact' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

# Turn off the notification
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/balance-notification' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `threshold_cents` | Sets the balance in cents below which the notification is sent.<br />**Required**<br />**Minimum:** `500`<br />**Maximum:** `5000000`<br />**Example:** `1000` |
| `email` | Sets the billing contact email for notifications and receipts.<br />**Value:** `null` for the default contact<br />**Example:** `"finance@example.com"` |

### Billing information

Billing information displays the name, email, phone number, and address on file with the payment provider. It is read-only in the dashboard; edit it through the billing portal.

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Overview** tab
3. Click **Edit** in **Billing info**

**CLI:**

```bash
daytona billing profile --org ORGANIZATION_ID
```

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/profile' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

### Payment method

Payment method connects your wallet to a card, allowing you to add funds to your balance and pay invoices. Payment methods are managed through the hosted billing portal. Personal organizations receive a one-time grant of free credits when the first card is connected, and another when the creator verifies their email address.

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Overview** tab
3. Click **Add payment method** or **Edit**
4. Enter the card details in the billing portal

**CLI:**

```bash
daytona billing payment-methods --org ORGANIZATION_ID

# Hosted checkout URL for adding a payment method
daytona billing payment-method-session --org ORGANIZATION_ID

# Hosted billing portal URL for managing payment methods and billing details
daytona billing portal-session --org ORGANIZATION_ID
```

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/payment-methods' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

# Hosted checkout URL for adding a payment method
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/payment-method-sessions' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

# Hosted billing portal URL for managing payment methods and billing details
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/portal-sessions' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

### Automatic top-up

Automatic top-up adds credits to your wallet when the balance drops below a threshold. Automatic top-up is available for pre-paid organizations and is disabled after a failed payment; update the payment method and enable it again.

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Overview** tab
3. Turn on **Automatic top-up**
4. Enter the **When balance is below** amount
5. Enter the **Bring balance to** amount
6. Click **Save**

**CLI:**

```bash
# Amounts in cents
daytona billing automatic-top-up set --threshold-cents 2000 --target-cents 10000 --org ORGANIZATION_ID

# Read the current rule
daytona billing automatic-top-up get --org ORGANIZATION_ID

# Turn off automatic top-up
daytona billing automatic-top-up delete --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--threshold-cents` | Sets the balance in cents that triggers a top-up.<br />**Required**<br />**Minimum:** `1000`<br />**Maximum:** `99998999`<br />**Example:** `2000` |
| `--target-cents` | Sets the balance in cents that a top-up brings the wallet to.<br />**Required**<br />**Minimum:** the threshold plus `1000`<br />**Maximum:** `99999999`<br />**Example:** `10000` |

**API:**

```bash
# Amounts in cents
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/automatic-top-up' \
  --request PUT \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "threshold_cents": 2000, "target_cents": 10000 }'

# Read the current rule: { "enabled": true, "threshold_cents": 2000, "target_cents": 10000, "currency": "usd" }
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/automatic-top-up' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

# Turn off automatic top-up
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/automatic-top-up' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `threshold_cents` | Sets the balance in cents that triggers a top-up.<br />**Required**<br />**Minimum:** `1000`<br />**Maximum:** `99998999`<br />**Example:** `2000` |
| `target_cents` | Sets the balance in cents that a top-up brings the wallet to.<br />**Required**<br />**Minimum:** threshold_cents plus `1000`<br />**Maximum:** `99999999`<br />**Example:** `10000` |

### One time top-up

One time top-up buys wallet credits by card on a hosted checkout page. A payment method must be on file.

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Click **Top up**
3. Enter the amount in **Custom**
4. Click **Top up**
5. Complete the payment on the checkout page

**CLI:**

```bash
# Amount in cents; returns a checkout URL
daytona billing top-up 5000 --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `[amount-cents]` | Sets the top-up amount in cents.<br />**Minimum:** `1000`<br />**Maximum:** `99999999`<br />**Example:** `5000` |

**API:**

```bash
# Amount in cents; returns a checkout URL
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/top-up-sessions' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{ "amount_cents": 5000 }'
```

| **Field** | **Description** |
| --- | --- |
| `amount_cents` | Sets the top-up amount in cents.<br />**Required**<br />**Minimum:** `1000`<br />**Maximum:** `99999999`<br />**Example:** `5000` |

### Invoices

Invoices are generated per billing period and for each top-up.

| **Field**    | **Description**                  |
| ------------ | -------------------------------- |
| **Number**   | The invoice identifier.          |
| **Date**     | The date the invoice was issued. |
| **Due date** | The date the invoice is due.     |
| **Total**    | The amount of the invoice.       |
| **Status**   | The status of the invoice.       |
| **Type**     | The type of the invoice.         |

An unpaid invoice shows a warning with a **Pay** button. If a pre-paid organization leaves an invoice unpaid past the grace period, the organization is [suspended](#suspension) until it is paid. Post-paid organizations with a contract are never suspended for unpaid invoices.

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Invoices** tab
3. Click **View** or **Pay** on the invoice

**CLI:**

```bash
daytona billing invoices --org ORGANIZATION_ID

daytona billing invoices --unpaid --org ORGANIZATION_ID

daytona billing invoice pdf INVOICE_ID --org ORGANIZATION_ID --out invoice.pdf

# Payment URL for an open invoice
daytona billing invoice payment-session INVOICE_ID --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--out` | Writes the PDF to a file in place of standard output.<br />**Example:** `invoice.pdf` |
| `--unpaid` | Lists only unpaid invoices. |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/invoices' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/invoices?unpaid=true' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/invoices/INVOICE_ID/pdf' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --output invoice.pdf

# Payment URL for an open invoice
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/invoices/INVOICE_ID/payment-sessions' \
  --request POST \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `unpaid` | Lists only unpaid invoices.<br />**Default:** `false` |

### Charges

Charges displays all payment attempts made on your organization, including attempts that failed. A receipt PDF is available for each successful charge.

| **Field**       | **Description**                    |
| --------------- | ---------------------------------- |
| **Date**        | The date the charge was attempted. |
| **Description** | The description of the charge.     |
| **Amount**      | The amount of the charge.          |
| **Status**      | The status of the charge.          |

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Charges** tab

**CLI:**

```bash
daytona billing charges --org ORGANIZATION_ID
```

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/charges' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'

curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/charges/CHARGE_ID/pdf' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --output receipt.pdf
```

## Spending

[Daytona Spending ↗](https://app.daytona.com/dashboard/spending) shows the estimated cost of the selected project at list price before credits, with the usage it is billed for, and the organization's billing periods. A project API key with the spending read [permission](../python-sdk/api-keys.md#scopes) reads the same figures from the spending API on its own host. The key sets the project, so requests take no project ID.

### Spending summary

Spending summary totals the selected project's estimated cost and billed usage over a date range, per resource: CPU, memory, disk, GPUs, storage, and bucket traffic.

1. Go to [Daytona Spending ↗](https://app.daytona.com/dashboard/spending)
2. Open the **Overview** tab

**API:**

```bash
curl 'https://analytics.api.daytona.com/usage/spending/summary?from=2026-09-01T00:00:00Z&to=2026-10-01T00:00:00Z' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `from` | Sets the inclusive start of the range.<br />**Required**<br />**Format:** an RFC 3339 timestamp<br />**Example:** `2026-09-01T00:00:00Z` |
| `to` | Sets the exclusive end of the range.<br />**Required**<br />**Maximum:** 366 days after from<br />**Format:** an RFC 3339 timestamp<br />**Example:** `2026-10-01T00:00:00Z` |

### Spending over time

Spending over time charts the selected project's estimated cost or usage per five minutes, hour, or day.

1. Go to [Daytona Spending ↗](https://app.daytona.com/dashboard/spending)
2. Open the **Overview** tab
3. Click **Cost**

**API:**

```bash
curl 'https://analytics.api.daytona.com/usage/spending/series?from=2026-09-01T00:00:00Z&to=2026-09-08T00:00:00Z&resolution=d' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `from` | Sets the inclusive start of the range.<br />**Required**<br />**Format:** an RFC 3339 timestamp<br />**Example:** `2026-09-01T00:00:00Z` |
| `to` | Sets the exclusive end of the range.<br />**Required**<br />**Maximum:** 3 days after from for `5m`, 92 days for `h`, and 366 days for `d`<br />**Format:** an RFC 3339 timestamp<br />**Example:** `2026-09-08T00:00:00Z` |
| `resolution` | Sets the interval that each point covers.<br />**Default:** `h`<br />**Value:** `5m`, `h`, or `d`<br />**Example:** `d` |

### Spending breakdown

A spending breakdown is the cost and usage of a set of resources over a period, split into groups that share one attribute, such as their location or a tag. It shows which groups account for the most cost, so spending can be traced to the team, workload, or location behind it.

The spending breakdown of a project is its estimated cost and billed usage, split by one attribute of the sandboxes and storage that produced them. It covers one project at a time, and each cost falls in exactly one group.

Use the spending breakdown to find what drives the project's cost, or to charge costs back to the teams that label their sandboxes. Read it in the dashboard, or from the spending API with a project API key. One breakdown covers at most 366 days.

1. Go to [Daytona Spending ↗](https://app.daytona.com/dashboard/spending)
2. Open the **Overview** tab
3. Click **Label**
4. Enter the label key
5. Click **Apply**

**API:**

```bash
# Estimated cost and usage per region
curl 'https://analytics.api.daytona.com/usage/spending/breakdown?by=region&from=2026-09-01T00:00:00Z&to=2026-10-01T00:00:00Z' \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Estimated cost and usage per value of the team label
curl 'https://analytics.api.daytona.com/usage/spending/breakdown?by=label:team&from=2026-09-01T00:00:00Z&to=2026-10-01T00:00:00Z' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `by` | Sets the dimension that groups the cost and usage.<br />**Required**<br />**Minimum:** 1 byte for a label key<br />**Maximum:** 512 bytes for a label key<br />**Format:** a dimension name, or label: followed by a label key<br />**Value:** `region`, `sandbox_class`, `storage_kind`, or `label:` and a key<br />**Example:** `region` |
| `from` | Sets the inclusive start of the range.<br />**Required**<br />**Format:** an RFC 3339 timestamp<br />**Example:** `2026-09-01T00:00:00Z` |
| `to` | Sets the exclusive end of the range.<br />**Required**<br />**Maximum:** 366 days after from<br />**Format:** an RFC 3339 timestamp<br />**Example:** `2026-10-01T00:00:00Z` |

> **Notes:**
>
> - **Prerequisites:** The request requires a project API key.
> - **Limits:** The response holds at most 1,000 groups, the ones with the highest estimated cost.
> - **Results:** The response lists the groups by estimated cost, highest first. Each group holds its key, its sandbox count, the usage in seconds, such as cpu_core_seconds, and the estimated cost in list_cents, in cents before credits. A null key holds the sandboxes without the label, and an empty key holds those with an empty value, or the compute when grouped by `storage_kind`.
> - **Behaviour:** The storage of a stopped or paused sandbox counts under the latest label value of the sandbox, and under `sandbox` when grouped by `storage_kind`.

### Per-sandbox usage

Per-sandbox usage shows the live usage of one sandbox and its estimated cost and billed usage per five-minute window. The windows of the last 30 days are on the sandbox's **Usage** tab, and the total over the whole life of a sandbox stays readable after the sandbox is deleted.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Usage** tab
4. Click the range menu
5. Select **Last 7 days**

**CLI:**

```bash
# Live usage for one sandbox
daytona sandbox usage SANDBOX_ID
```

**API:**

```bash
# Live usage for one sandbox
curl 'https://api.daytona.com/sandboxes/SANDBOX_ID/usage' \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Estimated cost and usage per five-minute window
curl 'https://analytics.api.daytona.com/usage/spending/sandboxes/SANDBOX_ID?from=2026-09-01T00:00:00Z&to=2026-09-08T00:00:00Z' \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Estimated cost and usage over the life of the sandbox
curl 'https://analytics.api.daytona.com/usage/spending/sandboxes/SANDBOX_ID/lifetime' \
  --header 'Authorization: Bearer YOUR_API_KEY'

# Sandboxes ranked by estimated cost, highest first
curl 'https://analytics.api.daytona.com/usage/spending/sandboxes?from=2026-09-01T00:00:00Z&to=2026-10-01T00:00:00Z&limit=50' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `from` | Sets the inclusive start of the range.<br />**Rules:** required for the window and ranking requests, not with the lifetime request<br />**Format:** an RFC 3339 timestamp<br />**Example:** `2026-09-01T00:00:00Z` |
| `to` | Sets the exclusive end of the range.<br />**Maximum:** 31 days after from for the window request, and 366 days for the ranking<br />**Rules:** required for the window and ranking requests, not with the lifetime request<br />**Format:** an RFC 3339 timestamp<br />**Example:** `2026-09-08T00:00:00Z` |
| `cursor` | Sets the page of the ranking to read.<br />**Rules:** only with the ranking, the next_cursor of the previous page with the same range<br />**Format:** an opaque string |
| `limit` | Sets the page size of the ranking.<br />**Default:** `50`<br />**Minimum:** `1`<br />**Maximum:** `250` |

### Billing period

Billing period shows the amount owed per product for the current and past periods.

- **Metric**, **Product**, **Units**, **Cost**: the current period's charges per resource and sandbox class
- **Period**, **Issued**, **Total**: the closed past periods

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Billing periods** tab
3. Click **Show**

**CLI:**

```bash
# Current billing period
daytona billing usage --org ORGANIZATION_ID

# Billing periods, newest first
daytona billing usage-periods --org ORGANIZATION_ID --limit 3
```

| **Flag** | **Description** |
| --- | --- |
| `--limit` | Sets the page size.<br />**Default:** `12`<br />**Minimum:** `1`<br />**Maximum:** `60` |

**API:**

```bash
# Billing periods, newest first; the open period is the current one
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/usage-periods?limit=3' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

**Response:**

```json
{
  "usage_periods": [
    {
      "status": "open",
      "start_at": "2026-09-01T00:00:00Z",
      "end_at": "2026-10-01T00:00:00Z",
      "issued_at": "2026-10-01T00:00:00Z",
      "currency": "usd",
      "amount_cents": 12345,
      "total_amount_cents": 12400,
      "taxes_amount_cents": 0,
      "charges": [
        {
          "name": "CPU · Linux VM",
          "quantity": 342.9,
          "total_cents": 12345,
          "units": "342.90",
          "events_count": 0,
          "billable_metric": "cpu_usage"
        }
      ]
    }
  ],
  "next_cursor": null
}
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the page size.<br />**Minimum:** `1`<br />**Maximum:** `60`<br />**Example:** `3` |

## Suspension

Daytona suspends a pre-paid organization when its balance is depleted or when an invoice stays unpaid past the grace period. While suspended, creating, starting, resuming, restoring, and forking sandboxes fails with HTTP 402 and an organization suspended error; already running sandboxes are not affected. The suspension lifts automatically once its cause is resolved: a top-up or coupon that restores the balance, or payment of the unpaid invoice. The dashboard shows the suspension and its reason on the wallet page.

## Permissions

Billing is scoped to the organization. Access is governed by two organization permissions, which you can grant through an [organization role](../python-sdk/organizations.md#roles), and spending reads use the spending permission. Billing requests require a signed-in user token. An [organization API key](../python-sdk/api-keys.md#organization-api-keys) can hold the billing permissions, but they only authorize it to list the [region price multipliers](../python-sdk/regions.md#list-region-price-multipliers).

Reading the live usage of a single sandbox requires the permission to read sandboxes.

| **Permission**      | **Grants**                                                                                             |
| ------------------- | ------------------------------------------------------------------------------------------------------ |
| **`read:billing`**  | Get the plan, wallet, balances, invoices, charges, payment methods, and billing settings               |
| **`write:billing`** | Change the plan, redeem coupons, top up, pay invoices, and change payment methods and billing settings |
| **`read:spending`** | Read the estimated cost and usage of the project, and its budget                                       |
