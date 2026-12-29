# Billing

Overview of your organization's billing, wallet, and usage details.

Billing is the charging of an organization for the resources that its sandboxes use. Pay-as-you-go billing charges for measured usage instead of a fixed fee, so cost follows the work that the sandboxes do.

Daytona bills each organization for the usage that its sandboxes and stored resources accrue. Its wallet holds the credits that usage draws on, and billing belongs to the organization as a whole rather than to one of its projects.

Use billing to fund the wallet of an organization and to track what each project spends. For the size and rate limits of sandboxes, see [limits](../python-sdk/limits.md). Costs then stay tied to the projects and the work that caused them.

## Contents

- [Sandbox billing](#sandbox-billing)
- [Plan](#plan)
- [Wallet](#wallet)
- [Spending](#spending)
- [Suspension](#suspension)
- [Permissions](#permissions)

## Sandbox billing

| **Rate** | **Unit** | **Billed for** |
| --- | --- | --- |
| **Compute** | Core per hour | The CPU guarantee or the CPU the sandbox uses, whichever is higher, at the price of its CPU type and at a higher price on Windows |
| **Memory** | GiB per hour | The memory guarantee, or the memory the sandbox uses when it uses more |
| **Ephemeral disk** | GiB per hour | Nothing, since the local NVMe SSD disk of an ephemeral sandbox is free |
| [**Persistent disk**](../python-sdk/persistence.md#filesystem-persistence) | GiB per hour | The data on the disk of a persistent sandbox beyond its image while it runs, stops, or pauses, and the saved memory of a paused one |
| [**Snapshots**](../python-sdk/snapshots.md) | GiB per hour | The memory and disk of each full snapshot, and nothing for checkpoints |
| [**Images**](../python-sdk/images.md) | GiB per hour | The size of each image in the project, including the captured disk of an image captured from a sandbox, and nothing for platform images |
| [**Image builds**](../python-sdk/images.md#build-images) | Core per hour and GiB per hour | The CPU and memory of the builder, at the compute and memory prices of a sandbox |
| [**Volumes**](../python-sdk/volumes.md) | GiB per hour, GiB, and 1,000 requests | The data stored in a volume, the data uploaded to and downloaded from a bucket volume, and the requests to it, and nothing for a bucket you bring |
| [**GPU**](../python-sdk/gpu-sandboxes.md) | GPU per hour | Each GPU attached to the sandbox, on top of its compute and memory, or the whole host for a DGX Spark, with its compute and memory included |
| [**Mac reservation**](../python-sdk/macos-sandboxes/reservations.md#reserve-a-mac) | Mac per hour | Each reserved Mac at the price of its model, paid in advance for every 24-hour period that a purchase or renewal buys, with no further charge for the macOS sandboxes on it |
| [**BYOC runner**](../python-sdk/bring-your-own-compute.md) | Core per hour | Each core of a runner in a BYOC region while it is enrolled, with no further charge for the sandboxes on it or their storage |

| **Factor** | **Effect on the bill** |
| --- | --- |
| **Running** | Measured per second and priced per hour for every rate except volume transfers and requests, and Mac reservations |
| **Stopped or paused** | Not billed for compute, memory, or GPUs, while its persistent disk and the saved memory of a paused sandbox stay billed |
| **Deleted** | Not billed, while its snapshots and the images captured from it stay billed |
| [**Preemptible**](../python-sdk/preemption.md#spot-sandboxes) | A lower price than on demand for compute, memory, persistent disk, and GPUs |
| [**CPU type**](../python-sdk/linux-sandboxes/cpu-types.md) | One of three compute price tiers, set by the CPU type the create requests, and the lowest tier for a sandbox created without a CPU type |
| [**Region**](../python-sdk/regions.md#list-region-price-multipliers) | Set by the price multiplier of the region you request, for compute, memory, persistent disk, and image builds |
| [**CPU core**](./sandboxes.md#cpu-cores) | The unit that CPU is sized and billed in |
| [**Free credits**](#credit-balances) | Used after the monthly Team credit and before paid credits, for every rate except GPUs |

## Plan

A plan is the tier of service that an account subscribes to, which sets its limits and the features it can use.

### Get the plan

Get the plan to see which plan an organization is on and what it allows. A get reads the current state of a resource and changes nothing on the server.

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

Change the plan to move an organization to a plan with other limits and fees. A plan change switches the subscription of an account from one tier of service to another.

1. Go to [Daytona Plan & Limits ↗](https://app.daytona.com/dashboard/limits)
2. Click **Change plan**
3. Click **Upgrade to Team**

**CLI:**

```bash
# starter or team
daytona billing plan set team --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `<starter\|team\|enterprise>` | Sets the plan.<br />**Required**<br />**Value:** `starter` or `team` |

> **Notes:**
>
> - **Prerequisites:** A pre-paid organization must have a payment method on file to move to a plan with a monthly fee. An upgrade first charges the missed invoices of the organization, and is refused while one stays unpaid.
> - **Compatibility:** An organization on the `enterprise` plan cannot change its plan with this request.
> - **Effects:** A move off the Team plan is scheduled for the end of the billing period, and every other move applies at once, so get the plan to see when a scheduled change takes effect. A pre-paid Team organization with a failed charge or a past-due invoice for more than 24 hours moves to Starter at once, until it pays the missed invoices.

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
| `plan` | Sets the plan.<br />**Required**<br />**Value:** `starter` or `team` |

> **Notes:**
>
> - **Prerequisites:** A pre-paid organization must have a payment method on file to move to a plan with a monthly fee. An upgrade first charges the missed invoices of the organization, and is refused while one stays unpaid.
> - **Compatibility:** An organization on the `enterprise` plan cannot change its plan with this request.
> - **Effects:** A move off the Team plan is scheduled for the end of the billing period, and every other move applies at once, so get the plan to see when a scheduled change takes effect. A pre-paid Team organization with a failed charge or a past-due invoice for more than 24 hours moves to Starter at once, until it pays the missed invoices.

## Wallet

A wallet is the store of credit that an account draws its usage charges from, together with the payment methods that fund it.

### Redeem coupon

Redeem a coupon to add free credits to the wallet of an organization. A coupon is a code that grants credit once, and the credit it grants can expire.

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

> **Notes:**
>
> - **Limits:** An organization can redeem each coupon once.
> - **Effects:** The response holds the granted credit and the date it expires, if it expires.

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

> **Notes:**
>
> - **Limits:** An organization can redeem each coupon once.
> - **Effects:** The response holds the granted credit and the date it expires, if it expires.

### Balance

Balance is the amount of credit that an account holds for future charges. Usage draws it down, and top-ups and grants raise it.

| **Field**                 | **Description**                                                           |
| ------------------------- | ------------------------------------------------------------------------- |
| **Total balance**         | The sum of free and paid credits.                                         |
| **Free credits**          | The amount of granted credits, such as coupons or card-connected credits. |
| **Paid credits**          | The amount of purchased credits.                                          |
| **Spent this month**      | Usage charged in the current billing period.                              |
| **Total amount due**      | The open amount of the current invoice, shown only when non-zero.         |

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
  "currency": "usd",
  "billing_type": "pre-paid",
  "total_spent_this_month_cents": 4321,
  "total_amount_due_this_month_cents": 0,
  "automatic_top_up": { "enabled": true, "threshold_cents": 2000, "target_cents": 10000, "currency": "usd" }
}
```

| **Response field** | **Description** |
| --- | --- |
| `balance_cents` | The available balance, in cents. |
| `free_credits_balance_cents` | The balance of free credits, in cents. |
| `paid_credits_balance_cents` | The balance of paid credits, in cents. |
| `currency` | The currency of the amounts.<br />**Format:** a lowercase ISO 4217 code |
| `billing_type` | The billing arrangement of the organization.<br />**Value:** `pre-paid`, `post-paid` |
| `total_spent_this_month_cents` | The usage charged this month, in cents. |
| `total_amount_due_this_month_cents` | The amount due this month, in cents. |
| `automatic_top_up.enabled` | The on or off state of automatic top-up. |
| `automatic_top_up.threshold_cents` | The balance that starts a top-up, in cents.<br />**Optional**<br />**Value:** `null` for no amount set |
| `automatic_top_up.target_cents` | The balance that a top-up reaches, in cents.<br />**Optional**<br />**Value:** `null` for no amount set |
| `automatic_top_up.currency` | The currency of the amounts.<br />**Format:** a lowercase ISO 4217 code |

### Credit balances

Credit balances are the separate grants and purchases of credit that together make up a balance, each with its own amount and expiry.

| **Field**      | **Description**                      |
| -------------- | ------------------------------------ |
| **Name**       | The grant or top-up.                 |
| **Type**       | Free or paid.                        |
| **Remaining**  | The unspent amount.                  |
| **Used**       | The spent amount.                    |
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
| `--cursor` | Continues from a previous page.<br />**Format:** the cursor that the previous page prints |
| `--limit` | Sets the page size.<br />**Default:** `25`<br />**Minimum:** `1`<br />**Maximum:** `100` |

**API:**

```bash
# Paginated; follow next_cursor for more rows
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/balances?limit=25' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `25`<br />**Minimum:** `1`<br />**Maximum:** `100` |

### Balance notification

Balance notification is an email that a billing system sends when the balance of an account drops below a threshold. It warns the account before its credit runs out.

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
| `--threshold-cents` | Sets the balance in cents below which the notification is sent.<br />**Required**<br />**Minimum:** `500`<br />**Maximum:** `5000000` |
| `--email` | Sets the billing contact email for notifications and receipts. |

> **Notes:**
>
> - **Effects:** An organization whose balance is already below the threshold gets the email right after the request.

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
| `threshold_cents` | Sets the balance in cents below which the notification is sent.<br />**Required**<br />**Minimum:** `500`<br />**Maximum:** `5000000` |
| `email` | Sets the billing contact email for notifications and receipts.<br />**Value:** `null` for the default contact |

> **Notes:**
>
> - **Effects:** An organization whose balance is already below the threshold gets the email right after the request.

### Billing information

Billing information is the name and contact details of an account that its invoices and receipts carry.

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

A payment method is a card or another means of payment on file that funds a balance and pays invoices.

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Overview** tab
3. Click **Add payment method** or **Edit**
4. Enter the card details in the billing portal

**CLI:**

```bash
daytona billing payment-methods --org ORGANIZATION_ID

# Hosted checkout URL for adding a payment method, opened in the browser
daytona billing payment-method-session --org ORGANIZATION_ID --open

# Hosted billing portal URL for managing payment methods and billing details
daytona billing portal-session --org ORGANIZATION_ID
```

| **Flag** | **Description** |
| --- | --- |
| `--open` | Opens the returned URL in the browser.<br />**Default:** `false` |

> **Notes:**
>
> - **Effects:** The session requests return the URL of a hosted page, and the URL can expire, so open it right after the request.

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

> **Notes:**
>
> - **Effects:** The session requests return the URL of a hosted page, and the URL can expire, so open it right after the request.

### Automatic top-up

Automatic top-up is a rule that buys credit whenever a balance drops below a threshold. It keeps a balance from running out between manual payments.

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
| `--threshold-cents` | Sets the balance in cents that triggers a top-up.<br />**Required**<br />**Minimum:** `1000`<br />**Maximum:** `99998999` |
| `--target-cents` | Sets the balance in cents that a top-up brings the wallet to.<br />**Required**<br />**Minimum:** the threshold plus `1000`<br />**Maximum:** `99999999` |

> **Notes:**
>
> - **Compatibility:** Automatic top-up works only for pre-paid organizations.
> - **Effects:** Each top-up charges the payment method on file for the amount that brings the balance to the target.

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
| `threshold_cents` | Sets the balance in cents that triggers a top-up.<br />**Required**<br />**Minimum:** `1000`<br />**Maximum:** `99998999` |
| `target_cents` | Sets the balance in cents that a top-up brings the wallet to.<br />**Required**<br />**Minimum:** threshold_cents plus `1000`<br />**Maximum:** `99999999` |

> **Notes:**
>
> - **Compatibility:** Automatic top-up works only for pre-paid organizations.
> - **Effects:** Each top-up charges the payment method on file for the amount that brings the balance to the target.

### One time top-up

One time top-up is a single purchase of credit, made by hand rather than by a rule.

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
| `[amount-cents]` | Sets the top-up amount in cents.<br />**Minimum:** `1000`<br />**Maximum:** `99999999` |

> **Notes:**
>
> - **Effects:** The credit reaches the wallet only after the payment on the checkout page completes. The checkout URL can expire, so open it right after the request.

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
| `amount_cents` | Sets the top-up amount in cents.<br />**Required**<br />**Minimum:** `1000`<br />**Maximum:** `99999999` |

> **Notes:**
>
> - **Effects:** The credit reaches the wallet only after the payment on the checkout page completes. The checkout URL can expire, so open it right after the request.

### Invoices

Invoices are statements of the amount that an account owes for a billing period or a single purchase, each with a due date.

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
| `<id>` | Sets the invoice to download or pay.<br />**Required**<br />**Format:** an invoice ID |
| `--out` | Writes the PDF to a file in place of standard output. |
| `--unpaid` | Lists only unpaid invoices. |

> **Notes:**
>
> - **Compatibility:** A PDF exists only for a finalized or draft invoice, and a payment URL only for an open invoice that can be paid online.
> - **Effects:** The payment URL can expire, so open it right after the request.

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
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `unpaid` | Lists only unpaid invoices.<br />**Default:** `false` |

> **Notes:**
>
> - **Compatibility:** A PDF exists only for a finalized or draft invoice, and a payment URL only for an open invoice that can be paid online.
> - **Effects:** The payment URL can expire, so open it right after the request.

### Charges

Charges are the attempts to collect a payment from a payment method, whether they succeed or fail. A successful charge has a receipt.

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

> **Notes:**
>
> - **Compatibility:** A receipt exists only for a succeeded charge.

### Enterprise contract

An enterprise contract is an agreement in which a customer commits to an amount of usage over a term. Each commit is one such amount, with its own start and an optional end.

| **Field** | **ID** | **Description** |
| --- | --- | --- |
| **Type** | `type` | Whether the commit is paid in advance (`prepaid`) or billed as it is used, with any unused amount invoiced when the commit expires (`postpaid`). |
| **Status** | `status` | Whether the commit is `upcoming`, `active`, or `expired`. |
| **Committed** | `scheduled_cents` | The whole amount of the commit, across every installment. |
| **Released** | `committed_cents` | The amount released so far, which is lower than the whole amount when the commit is released in installments. |
| **Used** | `used_cents` | The amount already used. |
| **Remaining** | `remaining_cents` | The released amount that is not yet used. |
| **Starts** | `starts_at` | The start of the commit. |
| **Expires** | `expires_at` | The end of the commit, or `null` when it does not expire. |

1. Go to [Daytona Wallet ↗](https://app.daytona.com/dashboard/billing/wallet)
2. Open the **Enterprise contract** tab

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/billing/msa' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

> **Notes:**
>
> - **Compatibility:** The dashboard shows the tab only for an organization that has a commit. For any other organization, the response holds an empty list of commits.

## Spending

Spending is the cost and usage that resources accrue over time, estimated at list price before any credit applies.

### Spending summary

A spending summary is the total cost and usage of a project over a date range, split by resource.

1. Go to [Daytona Spending ↗](https://app.daytona.com/dashboard/spending)
2. Open the **Overview** tab

**API:**

```bash
curl 'https://analytics.api.daytona.com/usage/spending/summary?from=2026-09-01T00:00:00Z&to=2026-10-01T00:00:00Z' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `from` | Sets the inclusive start of the range.<br />**Required**<br />**Format:** an RFC 3339 timestamp |
| `to` | Sets the exclusive end of the range.<br />**Required**<br />**Maximum:** 366 days after from<br />**Format:** an RFC 3339 timestamp |

**Response:**

```json
{
  "from": "2026-09-01T00:00:00Z",
  "to": "2026-10-01T00:00:00Z",
  "sandboxes": 2252,
  "windows": 3034,
  "unpriced_windows": 0,
  "usage": {
    "duration_seconds": 220760.027,
    "cpu_core_seconds": 2444.3145,
    "mem_gib_seconds": 70249.6148,
    "disk_gib_seconds": 8681.3404,
    "billable_cpu_core_seconds": 115474.6457,
    "billable_mem_gib_seconds": 244032.014,
    "bucket_rx_bytes": 1052071,
    "bucket_tx_bytes": 36481,
    "bucket_requests": 197,
    "gpu_seconds": 0,
    "storage_gib_seconds": 600117058.1618,
    "storage_sandbox_gib_seconds": 536728660.8515,
    "storage_image_gib_seconds": 63361646.8344,
    "storage_snapshot_gib_seconds": 26750.4759,
    "byoc_runner_core_seconds": 0,
    "image_build_cpu_core_seconds": 0,
    "image_build_memory_gib_seconds": 0,
    "mac_reservation_seconds": 0,
    "gpu_reservation_seconds": 0
  },
  "list_cents": {
    "cpu": 347.7219,
    "mem": 113.2523,
    "disk": 0.0313,
    "bucket": 0.1076,
    "gpu": 0,
    "storage": 1800.3971,
    "storage_sandbox": 1610.2319,
    "storage_image": 190.0849,
    "storage_snapshot": 0.0803,
    "byoc_runners": 0,
    "image_builds": 0,
    "mac_reservations": 0,
    "gpu_reservations": 0,
    "total": 2261.5103
  },
  "storage": [
    {
      "kind": "sandbox_stopped",
      "storage_gib_seconds": 533493561.7464,
      "list_cents": 1600.5242
    },
    {
      "kind": "sandbox_paused",
      "storage_gib_seconds": 3235099.1051,
      "list_cents": 9.7077
    },
    {
      "kind": "image",
      "storage_gib_seconds": 63361646.8344,
      "list_cents": 190.0849
    },
    {
      "kind": "snapshot",
      "storage_gib_seconds": 26750.4759,
      "list_cents": 0.0803
    }
  ],
  "byoc_runners": [],
  "image_builds": []
}
```

| **Response field** | **Description** |
| --- | --- |
| `from` | The inclusive start of the range.<br />**Format:** an RFC 3339 timestamp |
| `to` | The exclusive end of the range.<br />**Format:** an RFC 3339 timestamp |
| `sandboxes` | The number of sandboxes. |
| `windows` | The number of five-minute usage windows. |
| `unpriced_windows` | The number of usage windows without a price. |
| `usage.duration_seconds` | The running time, in seconds. |
| `usage.cpu_core_seconds` | The CPU used, in core-seconds. |
| `usage.mem_gib_seconds` | The memory used, in GiB-seconds. |
| `usage.disk_gib_seconds` | The disk used, in GiB-seconds. |
| `usage.billable_cpu_core_seconds` | The CPU billed, in core-seconds. |
| `usage.billable_mem_gib_seconds` | The memory billed, in GiB-seconds. |
| `usage.bucket_rx_bytes` | The bucket volume traffic received, in bytes. |
| `usage.bucket_tx_bytes` | The bucket volume traffic sent, in bytes. |
| `usage.bucket_requests` | The number of bucket volume requests. |
| `usage.gpu_seconds` | The GPUs reserved, in GPU-seconds. |
| `usage.storage_gib_seconds` | The storage of stopped and paused sandboxes, images, and snapshots, in GiB-seconds. |
| `usage.storage_sandbox_gib_seconds` | The storage of stopped and paused sandboxes, in GiB-seconds. |
| `usage.storage_image_gib_seconds` | The storage of images, in GiB-seconds. |
| `usage.storage_snapshot_gib_seconds` | The storage of snapshots, in GiB-seconds. |
| `usage.byoc_runner_core_seconds` | The BYOC runner cores billed, in core-seconds. |
| `usage.image_build_cpu_core_seconds` | The CPU of image builds, in core-seconds. |
| `usage.image_build_memory_gib_seconds` | The memory of image builds, in GiB-seconds. |
| `usage.mac_reservation_seconds` | The Mac reservations billed, in Mac-seconds. |
| `usage.gpu_reservation_seconds` | The GPU reservations billed, in GPU-seconds. |
| `list_cents.cpu` | The estimated cost of CPU, in cents. |
| `list_cents.mem` | The estimated cost of memory, in cents. |
| `list_cents.disk` | The estimated cost of disk, in cents. |
| `list_cents.bucket` | The estimated cost of bucket volume traffic and requests, in cents. |
| `list_cents.gpu` | The estimated cost of GPUs, in cents. |
| `list_cents.storage` | The estimated cost of storage, in cents. |
| `list_cents.storage_sandbox` | The estimated cost of the storage of stopped and paused sandboxes, in cents. |
| `list_cents.storage_image` | The estimated cost of the storage of images, in cents. |
| `list_cents.storage_snapshot` | The estimated cost of the storage of snapshots, in cents. |
| `list_cents.byoc_runners` | The estimated cost of BYOC runners, in cents. |
| `list_cents.image_builds` | The estimated cost of image builds, in cents. |
| `list_cents.mac_reservations` | The estimated cost of Mac reservations, in cents. |
| `list_cents.gpu_reservations` | The estimated cost of GPU reservations, in cents. |
| `list_cents.total` | The estimated total cost, in cents. |
| `storage[].kind` | The storage kind.<br />**Value:** `sandbox_stopped`, `sandbox_paused`, `image`, `snapshot` |
| `storage[].storage_gib_seconds` | The storage of the kind, in GiB-seconds. |
| `storage[].list_cents` | The estimated cost of the storage of the kind, in cents. |
| `byoc_runners` | The estimated cost and usage of each BYOC runner. |
| `image_builds` | The estimated cost and usage of each image build. |

> **Notes:**
>
> - **Prerequisites:** The credential must be a project API key.
> - **Effects:** The figures trail usage by about seven minutes, so the newest interval is partial.

### Spending over time

Spending over time is the cost or usage of a project in a series of equal intervals. It shows when spend rises or falls.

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
| `from` | Sets the inclusive start of the range.<br />**Required**<br />**Format:** an RFC 3339 timestamp |
| `to` | Sets the exclusive end of the range.<br />**Required**<br />**Maximum:** 3 days after from for `5m`, 92 days for `h`, and 366 days for `d`<br />**Format:** an RFC 3339 timestamp |
| `resolution` | Sets the interval that each point covers.<br />**Default:** `h`<br />**Value:** `5m`, `h`, or `d` |

**Response:**

```json
{
  "from": "2026-09-01T00:00:00Z",
  "to": "2026-09-08T00:00:00Z",
  "resolution": "d",
  "points": [
    {
      "start": "2026-09-01T00:00:00Z",
      "sandboxes": 7,
      "windows": 0,
      "unpriced_windows": 0,
      "usage": {
        "duration_seconds": 0,
        "cpu_core_seconds": 0,
        "mem_gib_seconds": 0,
        "disk_gib_seconds": 0,
        "billable_cpu_core_seconds": 0,
        "billable_mem_gib_seconds": 0,
        "bucket_rx_bytes": 0,
        "bucket_tx_bytes": 0,
        "bucket_requests": 0,
        "gpu_seconds": 0,
        "storage_gib_seconds": 49717860.6445,
        "storage_sandbox_gib_seconds": 44821350,
        "storage_image_gib_seconds": 4896510.6445,
        "storage_snapshot_gib_seconds": 0,
        "byoc_runner_core_seconds": 0,
        "image_build_cpu_core_seconds": 0,
        "image_build_memory_gib_seconds": 0,
        "mac_reservation_seconds": 0,
        "gpu_reservation_seconds": 0
      },
      "list_cents": {
        "cpu": 0,
        "mem": 0,
        "disk": 0,
        "bucket": 0,
        "gpu": 0,
        "storage": 149.1536,
        "storage_sandbox": 134.464,
        "storage_image": 14.6895,
        "storage_snapshot": 0,
        "byoc_runners": 0,
        "image_builds": 0,
        "mac_reservations": 0,
        "gpu_reservations": 0,
        "total": 149.1536
      }
    }
  ]
}
```

| **Response field** | **Description** |
| --- | --- |
| `from` | The inclusive start of the range.<br />**Format:** an RFC 3339 timestamp |
| `to` | The exclusive end of the range.<br />**Format:** an RFC 3339 timestamp |
| `resolution` | The interval that each point covers.<br />**Value:** `5m`, `h`, `d` |
| `points[].start` | The start of the interval.<br />**Format:** an RFC 3339 timestamp |
| `points[].sandboxes` | The number of sandboxes. |
| `points[].windows` | The number of five-minute usage windows. |
| `points[].unpriced_windows` | The number of usage windows without a price. |
| `points[].usage.duration_seconds` | The running time, in seconds. |
| `points[].usage.cpu_core_seconds` | The CPU used, in core-seconds. |
| `points[].usage.mem_gib_seconds` | The memory used, in GiB-seconds. |
| `points[].usage.disk_gib_seconds` | The disk used, in GiB-seconds. |
| `points[].usage.billable_cpu_core_seconds` | The CPU billed, in core-seconds. |
| `points[].usage.billable_mem_gib_seconds` | The memory billed, in GiB-seconds. |
| `points[].usage.bucket_rx_bytes` | The bucket volume traffic received, in bytes. |
| `points[].usage.bucket_tx_bytes` | The bucket volume traffic sent, in bytes. |
| `points[].usage.bucket_requests` | The number of bucket volume requests. |
| `points[].usage.gpu_seconds` | The GPUs reserved, in GPU-seconds. |
| `points[].usage.storage_gib_seconds` | The storage of stopped and paused sandboxes, images, and snapshots, in GiB-seconds. |
| `points[].usage.storage_sandbox_gib_seconds` | The storage of stopped and paused sandboxes, in GiB-seconds. |
| `points[].usage.storage_image_gib_seconds` | The storage of images, in GiB-seconds. |
| `points[].usage.storage_snapshot_gib_seconds` | The storage of snapshots, in GiB-seconds. |
| `points[].usage.byoc_runner_core_seconds` | The BYOC runner cores billed, in core-seconds. |
| `points[].usage.image_build_cpu_core_seconds` | The CPU of image builds, in core-seconds. |
| `points[].usage.image_build_memory_gib_seconds` | The memory of image builds, in GiB-seconds. |
| `points[].usage.mac_reservation_seconds` | The Mac reservations billed, in Mac-seconds. |
| `points[].usage.gpu_reservation_seconds` | The GPU reservations billed, in GPU-seconds. |
| `points[].list_cents.cpu` | The estimated cost of CPU, in cents. |
| `points[].list_cents.mem` | The estimated cost of memory, in cents. |
| `points[].list_cents.disk` | The estimated cost of disk, in cents. |
| `points[].list_cents.bucket` | The estimated cost of bucket volume traffic and requests, in cents. |
| `points[].list_cents.gpu` | The estimated cost of GPUs, in cents. |
| `points[].list_cents.storage` | The estimated cost of storage, in cents. |
| `points[].list_cents.storage_sandbox` | The estimated cost of the storage of stopped and paused sandboxes, in cents. |
| `points[].list_cents.storage_image` | The estimated cost of the storage of images, in cents. |
| `points[].list_cents.storage_snapshot` | The estimated cost of the storage of snapshots, in cents. |
| `points[].list_cents.byoc_runners` | The estimated cost of BYOC runners, in cents. |
| `points[].list_cents.image_builds` | The estimated cost of image builds, in cents. |
| `points[].list_cents.mac_reservations` | The estimated cost of Mac reservations, in cents. |
| `points[].list_cents.gpu_reservations` | The estimated cost of GPU reservations, in cents. |
| `points[].list_cents.total` | The estimated total cost, in cents. |

> **Notes:**
>
> - **Prerequisites:** The credential must be a project API key.
> - **Effects:** The figures trail usage by about seven minutes, so the newest interval is partial.

### Spending breakdown

A spending breakdown is the cost and usage of a set of resources over a period, split into groups that share one attribute, such as their location or a tag. It shows which groups account for the most cost, so spending can be traced to the team or location behind it.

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
| `by` | Sets the dimension that groups the cost and usage.<br />**Required**<br />**Minimum:** 1 byte for a label key<br />**Maximum:** 512 bytes for a label key<br />**Format:** a dimension name, or label: followed by a label key<br />**Value:** `region`, `sandbox_class`, `storage_kind`, or `label:` and a key |
| `from` | Sets the inclusive start of the range.<br />**Required**<br />**Format:** an RFC 3339 timestamp |
| `to` | Sets the exclusive end of the range.<br />**Required**<br />**Maximum:** 366 days after from<br />**Format:** an RFC 3339 timestamp |

**Response:**

```json
{
  "from": "2026-09-01T00:00:00Z",
  "to": "2026-10-01T00:00:00Z",
  "by": "region",
  "groups": [
    {
      "key": "us-east-ash-1",
      "sandboxes": 2131,
      "windows": 2873,
      "unpriced_windows": 0,
      "usage": {
        "duration_seconds": 213345.026,
        "cpu_core_seconds": 2374.882,
        "mem_gib_seconds": 69557.8465,
        "disk_gib_seconds": 8501.4584,
        "billable_cpu_core_seconds": 111436.6452,
        "billable_mem_gib_seconds": 236288.3859,
        "bucket_rx_bytes": 1052071,
        "bucket_tx_bytes": 36481,
        "bucket_requests": 197,
        "gpu_seconds": 0,
        "storage_gib_seconds": 600034537.555,
        "storage_sandbox_gib_seconds": 536728649.2585,
        "storage_image_gib_seconds": 63279137.8206,
        "storage_snapshot_gib_seconds": 26750.4759,
        "byoc_runner_core_seconds": 0,
        "image_build_cpu_core_seconds": 0,
        "image_build_memory_gib_seconds": 0,
        "mac_reservation_seconds": 0,
        "gpu_reservation_seconds": 0
      },
      "list_cents": {
        "cpu": 328.6919,
        "mem": 107.3475,
        "disk": 0.0306,
        "bucket": 0.1076,
        "gpu": 0,
        "storage": 1800.1495,
        "storage_sandbox": 1610.2319,
        "storage_image": 189.8374,
        "storage_snapshot": 0.0803,
        "byoc_runners": 0,
        "image_builds": 0,
        "mac_reservations": 0,
        "gpu_reservations": 0,
        "total": 2236.3272
      }
    }
  ]
}
```

**Response:**

```json
{
  "from": "2026-09-01T00:00:00Z",
  "to": "2026-10-01T00:00:00Z",
  "by": "label:team",
  "groups": [
    {
      "key": "research",
      "sandboxes": 34,
      "windows": 44,
      "unpriced_windows": 0,
      "usage": {
        "duration_seconds": 2786.002,
        "cpu_core_seconds": 5.857,
        "mem_gib_seconds": 267.5343,
        "disk_gib_seconds": 0,
        "billable_cpu_core_seconds": 1274.1542,
        "billable_mem_gib_seconds": 2555.2334,
        "bucket_rx_bytes": 0,
        "bucket_tx_bytes": 0,
        "bucket_requests": 0,
        "gpu_seconds": 0,
        "storage_gib_seconds": 0,
        "storage_sandbox_gib_seconds": 0,
        "storage_image_gib_seconds": 0,
        "storage_snapshot_gib_seconds": 0,
        "byoc_runner_core_seconds": 0,
        "image_build_cpu_core_seconds": 0,
        "image_build_memory_gib_seconds": 0,
        "mac_reservation_seconds": 0,
        "gpu_reservation_seconds": 0
      },
      "list_cents": {
        "cpu": 3.5707,
        "mem": 1.1538,
        "disk": 0,
        "bucket": 0,
        "gpu": 0,
        "storage": 0,
        "storage_sandbox": 0,
        "storage_image": 0,
        "storage_snapshot": 0,
        "byoc_runners": 0,
        "image_builds": 0,
        "mac_reservations": 0,
        "gpu_reservations": 0,
        "total": 4.7244
      }
    }
  ]
}
```

| **Response field** | **Description** |
| --- | --- |
| `from` | The inclusive start of the range.<br />**Format:** an RFC 3339 timestamp |
| `to` | The exclusive end of the range.<br />**Format:** an RFC 3339 timestamp |
| `by` | The dimension that groups the cost and usage.<br />**Value:** `region`, `sandbox_class`, `storage_kind`, or `label:` and a key |
| `groups[].key` | The value of the dimension that the group shares.<br />**Optional**<br />**Value:** `null` for the usage without the label, `""` for the usage with an empty label value |
| `groups[].sandboxes` | The number of sandboxes. |
| `groups[].windows` | The number of five-minute usage windows. |
| `groups[].unpriced_windows` | The number of usage windows without a price. |
| `groups[].usage.duration_seconds` | The running time, in seconds. |
| `groups[].usage.cpu_core_seconds` | The CPU used, in core-seconds. |
| `groups[].usage.mem_gib_seconds` | The memory used, in GiB-seconds. |
| `groups[].usage.disk_gib_seconds` | The disk used, in GiB-seconds. |
| `groups[].usage.billable_cpu_core_seconds` | The CPU billed, in core-seconds. |
| `groups[].usage.billable_mem_gib_seconds` | The memory billed, in GiB-seconds. |
| `groups[].usage.bucket_rx_bytes` | The bucket volume traffic received, in bytes. |
| `groups[].usage.bucket_tx_bytes` | The bucket volume traffic sent, in bytes. |
| `groups[].usage.bucket_requests` | The number of bucket volume requests. |
| `groups[].usage.gpu_seconds` | The GPUs reserved, in GPU-seconds. |
| `groups[].usage.storage_gib_seconds` | The storage of stopped and paused sandboxes, images, and snapshots, in GiB-seconds. |
| `groups[].usage.storage_sandbox_gib_seconds` | The storage of stopped and paused sandboxes, in GiB-seconds. |
| `groups[].usage.storage_image_gib_seconds` | The storage of images, in GiB-seconds. |
| `groups[].usage.storage_snapshot_gib_seconds` | The storage of snapshots, in GiB-seconds. |
| `groups[].usage.byoc_runner_core_seconds` | The BYOC runner cores billed, in core-seconds. |
| `groups[].usage.image_build_cpu_core_seconds` | The CPU of image builds, in core-seconds. |
| `groups[].usage.image_build_memory_gib_seconds` | The memory of image builds, in GiB-seconds. |
| `groups[].usage.mac_reservation_seconds` | The Mac reservations billed, in Mac-seconds. |
| `groups[].usage.gpu_reservation_seconds` | The GPU reservations billed, in GPU-seconds. |
| `groups[].list_cents.cpu` | The estimated cost of CPU, in cents. |
| `groups[].list_cents.mem` | The estimated cost of memory, in cents. |
| `groups[].list_cents.disk` | The estimated cost of disk, in cents. |
| `groups[].list_cents.bucket` | The estimated cost of bucket volume traffic and requests, in cents. |
| `groups[].list_cents.gpu` | The estimated cost of GPUs, in cents. |
| `groups[].list_cents.storage` | The estimated cost of storage, in cents. |
| `groups[].list_cents.storage_sandbox` | The estimated cost of the storage of stopped and paused sandboxes, in cents. |
| `groups[].list_cents.storage_image` | The estimated cost of the storage of images, in cents. |
| `groups[].list_cents.storage_snapshot` | The estimated cost of the storage of snapshots, in cents. |
| `groups[].list_cents.byoc_runners` | The estimated cost of BYOC runners, in cents. |
| `groups[].list_cents.image_builds` | The estimated cost of image builds, in cents. |
| `groups[].list_cents.mac_reservations` | The estimated cost of Mac reservations, in cents. |
| `groups[].list_cents.gpu_reservations` | The estimated cost of GPU reservations, in cents. |
| `groups[].list_cents.total` | The estimated total cost, in cents. |

> **Notes:**
>
> - **Prerequisites:** The credential must be a project API key.
> - **Limits:** The response holds at most 1,000 groups, the ones with the highest estimated cost.
> - **Effects:** The storage of a stopped or paused sandbox counts under the latest label value of the sandbox.

### Per-sandbox usage

Per-sandbox usage is the usage and estimated cost of one sandbox, measured window by window over its life. To read the CPU, memory, and disk of a sandbox over time, see [metrics over time](../python-sdk/operations.md#metrics-over-time).

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click the sandbox
3. Open the **Usage** tab
4. Click the range menu
5. Select **Last 7 days**

**API:**

```bash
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
| `from` | Sets the inclusive start of the range.<br />**Required**<br />**Format:** an RFC 3339 timestamp<br />**Only with:** the window request or the ranking request |
| `to` | Sets the exclusive end of the range.<br />**Required**<br />**Maximum:** 31 days after from for the window request, and 366 days for the ranking<br />**Format:** an RFC 3339 timestamp<br />**Only with:** the window request or the ranking request |
| `cursor` | Sets the page of the ranking to read.<br />**Format:** an opaque string<br />**Only with:** the ranking request, with the same range as the previous page |
| `limit` | Sets the page size of the ranking.<br />**Default:** `50`<br />**Minimum:** `1`<br />**Maximum:** `250` |

**Response:**

```json
{
  "sandbox_id": "SANDBOX_ID",
  "from": "2026-09-01T00:00:00Z",
  "to": "2026-09-08T00:00:00Z",
  "labels": {},
  "windows": [
    {
      "window_start": "2026-09-01T23:05:00Z",
      "window_end": "2026-09-01T23:10:00Z",
      "corrections": 0,
      "priced": true,
      "rate_fingerprints": [
        "RATE_CARD_ID"
      ],
      "runner_id": "RUNNER_ID",
      "region": "us-east-ash-1",
      "usage": {
        "duration_seconds": 163.001,
        "cpu_core_seconds": 0.3861,
        "mem_gib_seconds": 31.831,
        "disk_gib_seconds": 95.9889,
        "billable_cpu_core_seconds": 81.5005,
        "billable_mem_gib_seconds": 163.001,
        "bucket_rx_bytes": 0,
        "bucket_tx_bytes": 0,
        "bucket_requests": 0,
        "gpu_seconds": 0,
        "storage_gib_seconds": 0,
        "storage_sandbox_gib_seconds": 0,
        "storage_image_gib_seconds": 0,
        "storage_snapshot_gib_seconds": 0,
        "byoc_runner_core_seconds": 0,
        "image_build_cpu_core_seconds": 0,
        "image_build_memory_gib_seconds": 0,
        "mac_reservation_seconds": 0,
        "gpu_reservation_seconds": 0
      },
      "list_cents": {
        "cpu": 0.2282,
        "mem": 0.0734,
        "disk": 0.0003,
        "bucket": 0,
        "gpu": 0,
        "storage": 0,
        "storage_sandbox": 0,
        "storage_image": 0,
        "storage_snapshot": 0,
        "byoc_runners": 0,
        "image_builds": 0,
        "mac_reservations": 0,
        "gpu_reservations": 0,
        "total": 0.3018
      }
    }
  ],
  "storage_periods": [
    {
      "period_start": "2026-09-01T23:00:00Z",
      "kind": "sandbox_paused",
      "storage_gib_seconds": 121.0775,
      "list_cents": 0.0004
    }
  ]
}
```

| **Response field** | **Description** |
| --- | --- |
| `sandbox_id` | The ID of the sandbox. |
| `from` | The inclusive start of the range.<br />**Format:** an RFC 3339 timestamp |
| `to` | The exclusive end of the range.<br />**Format:** an RFC 3339 timestamp |
| `labels` | The latest labels of the sandbox. |
| `windows[].window_start` | The start of the window.<br />**Format:** an RFC 3339 timestamp |
| `windows[].window_end` | The end of the window.<br />**Format:** an RFC 3339 timestamp |
| `windows[].corrections` | The number of corrections to the window. |
| `windows[].priced` | The priced state of the window.<br />**Value:** `false` for a window without a price |
| `windows[].rate_fingerprints` | The fingerprints of the rate cards that priced the window. |
| `windows[].runner_id` | The ID of the runner that ran the sandbox. |
| `windows[].region` | The region of the sandbox. |
| `windows[].usage.duration_seconds` | The running time, in seconds. |
| `windows[].usage.cpu_core_seconds` | The CPU used, in core-seconds. |
| `windows[].usage.mem_gib_seconds` | The memory used, in GiB-seconds. |
| `windows[].usage.disk_gib_seconds` | The disk used, in GiB-seconds. |
| `windows[].usage.billable_cpu_core_seconds` | The CPU billed, in core-seconds. |
| `windows[].usage.billable_mem_gib_seconds` | The memory billed, in GiB-seconds. |
| `windows[].usage.bucket_rx_bytes` | The bucket volume traffic received, in bytes. |
| `windows[].usage.bucket_tx_bytes` | The bucket volume traffic sent, in bytes. |
| `windows[].usage.bucket_requests` | The number of bucket volume requests. |
| `windows[].usage.gpu_seconds` | The GPUs reserved, in GPU-seconds. |
| `windows[].usage.storage_gib_seconds` | The storage of stopped and paused sandboxes, images, and snapshots, in GiB-seconds. |
| `windows[].usage.storage_sandbox_gib_seconds` | The storage of stopped and paused sandboxes, in GiB-seconds. |
| `windows[].usage.storage_image_gib_seconds` | The storage of images, in GiB-seconds. |
| `windows[].usage.storage_snapshot_gib_seconds` | The storage of snapshots, in GiB-seconds. |
| `windows[].usage.byoc_runner_core_seconds` | The BYOC runner cores billed, in core-seconds. |
| `windows[].usage.image_build_cpu_core_seconds` | The CPU of image builds, in core-seconds. |
| `windows[].usage.image_build_memory_gib_seconds` | The memory of image builds, in GiB-seconds. |
| `windows[].usage.mac_reservation_seconds` | The Mac reservations billed, in Mac-seconds. |
| `windows[].usage.gpu_reservation_seconds` | The GPU reservations billed, in GPU-seconds. |
| `windows[].list_cents.cpu` | The estimated cost of CPU, in cents. |
| `windows[].list_cents.mem` | The estimated cost of memory, in cents. |
| `windows[].list_cents.disk` | The estimated cost of disk, in cents. |
| `windows[].list_cents.bucket` | The estimated cost of bucket volume traffic and requests, in cents. |
| `windows[].list_cents.gpu` | The estimated cost of GPUs, in cents. |
| `windows[].list_cents.storage` | The estimated cost of storage, in cents. |
| `windows[].list_cents.storage_sandbox` | The estimated cost of the storage of stopped and paused sandboxes, in cents. |
| `windows[].list_cents.storage_image` | The estimated cost of the storage of images, in cents. |
| `windows[].list_cents.storage_snapshot` | The estimated cost of the storage of snapshots, in cents. |
| `windows[].list_cents.byoc_runners` | The estimated cost of BYOC runners, in cents. |
| `windows[].list_cents.image_builds` | The estimated cost of image builds, in cents. |
| `windows[].list_cents.mac_reservations` | The estimated cost of Mac reservations, in cents. |
| `windows[].list_cents.gpu_reservations` | The estimated cost of GPU reservations, in cents. |
| `windows[].list_cents.total` | The estimated total cost, in cents. |
| `storage_periods[].period_start` | The start of the storage period.<br />**Format:** an RFC 3339 timestamp |
| `storage_periods[].kind` | The storage kind.<br />**Value:** `sandbox_stopped`, `sandbox_paused` |
| `storage_periods[].storage_gib_seconds` | The storage of the period, in GiB-seconds. |
| `storage_periods[].list_cents` | The estimated cost of the storage of the period, in cents. |

**Response:**

```json
{
  "sandbox_id": "SANDBOX_ID",
  "first_event_at": "2026-09-01T23:00:00Z",
  "last_event_at": "2026-09-14T12:00:00Z",
  "last_exported_at": "2026-09-14T13:10:54.181Z",
  "windows": 2,
  "unpriced_windows": 0,
  "storage_periods": 303,
  "usage": {
    "duration_seconds": 361.001,
    "cpu_core_seconds": 0.9555,
    "mem_gib_seconds": 71.5613,
    "disk_gib_seconds": 213.7506,
    "billable_cpu_core_seconds": 177,
    "billable_mem_gib_seconds": 354,
    "bucket_rx_bytes": 0,
    "bucket_tx_bytes": 0,
    "bucket_requests": 0,
    "gpu_seconds": 0,
    "storage_gib_seconds": 278080188.7119,
    "storage_sandbox_gib_seconds": 278080188.7119,
    "storage_image_gib_seconds": 0,
    "storage_snapshot_gib_seconds": 0,
    "byoc_runner_core_seconds": 0,
    "image_build_cpu_core_seconds": 0,
    "image_build_memory_gib_seconds": 0,
    "mac_reservation_seconds": 0,
    "gpu_reservation_seconds": 0
  },
  "list_cents": {
    "cpu": 0.4956,
    "mem": 0.1593,
    "disk": 0.0006,
    "bucket": 0,
    "gpu": 0,
    "storage": 834.2406,
    "storage_sandbox": 834.2406,
    "storage_image": 0,
    "storage_snapshot": 0,
    "byoc_runners": 0,
    "image_builds": 0,
    "mac_reservations": 0,
    "gpu_reservations": 0,
    "total": 834.8961
  }
}
```

| **Response field** | **Description** |
| --- | --- |
| `sandbox_id` | The ID of the sandbox. |
| `first_event_at` | The time of the first exported usage.<br />**Optional**<br />**Format:** an RFC 3339 timestamp |
| `last_event_at` | The time of the last exported usage.<br />**Optional**<br />**Format:** an RFC 3339 timestamp |
| `last_exported_at` | The time of the latest export.<br />**Optional**<br />**Format:** an RFC 3339 timestamp |
| `windows` | The number of five-minute usage windows. |
| `unpriced_windows` | The number of usage windows without a price. |
| `storage_periods` | The number of storage periods. |
| `usage.duration_seconds` | The running time, in seconds. |
| `usage.cpu_core_seconds` | The CPU used, in core-seconds. |
| `usage.mem_gib_seconds` | The memory used, in GiB-seconds. |
| `usage.disk_gib_seconds` | The disk used, in GiB-seconds. |
| `usage.billable_cpu_core_seconds` | The CPU billed, in core-seconds. |
| `usage.billable_mem_gib_seconds` | The memory billed, in GiB-seconds. |
| `usage.bucket_rx_bytes` | The bucket volume traffic received, in bytes. |
| `usage.bucket_tx_bytes` | The bucket volume traffic sent, in bytes. |
| `usage.bucket_requests` | The number of bucket volume requests. |
| `usage.gpu_seconds` | The GPUs reserved, in GPU-seconds. |
| `usage.storage_gib_seconds` | The storage of stopped and paused sandboxes, images, and snapshots, in GiB-seconds. |
| `usage.storage_sandbox_gib_seconds` | The storage of stopped and paused sandboxes, in GiB-seconds. |
| `usage.storage_image_gib_seconds` | The storage of images, in GiB-seconds. |
| `usage.storage_snapshot_gib_seconds` | The storage of snapshots, in GiB-seconds. |
| `usage.byoc_runner_core_seconds` | The BYOC runner cores billed, in core-seconds. |
| `usage.image_build_cpu_core_seconds` | The CPU of image builds, in core-seconds. |
| `usage.image_build_memory_gib_seconds` | The memory of image builds, in GiB-seconds. |
| `usage.mac_reservation_seconds` | The Mac reservations billed, in Mac-seconds. |
| `usage.gpu_reservation_seconds` | The GPU reservations billed, in GPU-seconds. |
| `list_cents.cpu` | The estimated cost of CPU, in cents. |
| `list_cents.mem` | The estimated cost of memory, in cents. |
| `list_cents.disk` | The estimated cost of disk, in cents. |
| `list_cents.bucket` | The estimated cost of bucket volume traffic and requests, in cents. |
| `list_cents.gpu` | The estimated cost of GPUs, in cents. |
| `list_cents.storage` | The estimated cost of storage, in cents. |
| `list_cents.storage_sandbox` | The estimated cost of the storage of stopped and paused sandboxes, in cents. |
| `list_cents.storage_image` | The estimated cost of the storage of images, in cents. |
| `list_cents.storage_snapshot` | The estimated cost of the storage of snapshots, in cents. |
| `list_cents.byoc_runners` | The estimated cost of BYOC runners, in cents. |
| `list_cents.image_builds` | The estimated cost of image builds, in cents. |
| `list_cents.mac_reservations` | The estimated cost of Mac reservations, in cents. |
| `list_cents.gpu_reservations` | The estimated cost of GPU reservations, in cents. |
| `list_cents.total` | The estimated total cost, in cents. |

**Response:**

```json
{
  "from": "2026-09-01T00:00:00Z",
  "to": "2026-10-01T00:00:00Z",
  "total": 2252,
  "limit": 50,
  "offset": 0,
  "next_cursor": "NEXT_CURSOR",
  "items": [
    {
      "sandbox_id": "SANDBOX_ID",
      "project_id": "PROJECT_ID",
      "sandbox_class": "linux-vm",
      "region": "us-east-ash-1",
      "labels": {},
      "first_window": "2026-09-01T23:05:00Z",
      "last_window": "2026-09-01T23:10:00Z",
      "windows": 2,
      "unpriced_windows": 0,
      "usage": {
        "duration_seconds": 361.001,
        "cpu_core_seconds": 0.9555,
        "mem_gib_seconds": 71.5613,
        "disk_gib_seconds": 213.7506,
        "billable_cpu_core_seconds": 177,
        "billable_mem_gib_seconds": 354,
        "bucket_rx_bytes": 0,
        "bucket_tx_bytes": 0,
        "bucket_requests": 0,
        "gpu_seconds": 0,
        "storage_gib_seconds": 278080188.7119,
        "storage_sandbox_gib_seconds": 278080188.7119,
        "storage_image_gib_seconds": 0,
        "storage_snapshot_gib_seconds": 0,
        "byoc_runner_core_seconds": 0,
        "image_build_cpu_core_seconds": 0,
        "image_build_memory_gib_seconds": 0,
        "mac_reservation_seconds": 0,
        "gpu_reservation_seconds": 0
      },
      "list_cents": {
        "cpu": 0.4956,
        "mem": 0.1593,
        "disk": 0.0006,
        "bucket": 0,
        "gpu": 0,
        "storage": 834.2406,
        "storage_sandbox": 834.2406,
        "storage_image": 0,
        "storage_snapshot": 0,
        "byoc_runners": 0,
        "image_builds": 0,
        "mac_reservations": 0,
        "gpu_reservations": 0,
        "total": 834.8961
      }
    }
  ]
}
```

| **Response field** | **Description** |
| --- | --- |
| `from` | The inclusive start of the range.<br />**Format:** an RFC 3339 timestamp |
| `to` | The exclusive end of the range.<br />**Format:** an RFC 3339 timestamp |
| `total` | The number of sandboxes across all pages. |
| `limit` | The page size. |
| `offset` | The position of the page.<br />**Value:** `0` for a page read through a cursor |
| `next_cursor` | The cursor of the next page.<br />**Optional**<br />**Format:** an opaque string |
| `items[].sandbox_id` | The ID of the sandbox.<br />**Format:** a UUID |
| `items[].project_id` | The ID of the project. |
| `items[].sandbox_class` | The class of the sandbox. |
| `items[].region` | The region of the sandbox. |
| `items[].labels` | The latest labels of the sandbox. |
| `items[].first_window` | The start of the first window.<br />**Format:** an RFC 3339 timestamp |
| `items[].last_window` | The start of the last window.<br />**Format:** an RFC 3339 timestamp |
| `items[].windows` | The number of five-minute usage windows. |
| `items[].unpriced_windows` | The number of usage windows without a price. |
| `items[].usage.duration_seconds` | The running time, in seconds. |
| `items[].usage.cpu_core_seconds` | The CPU used, in core-seconds. |
| `items[].usage.mem_gib_seconds` | The memory used, in GiB-seconds. |
| `items[].usage.disk_gib_seconds` | The disk used, in GiB-seconds. |
| `items[].usage.billable_cpu_core_seconds` | The CPU billed, in core-seconds. |
| `items[].usage.billable_mem_gib_seconds` | The memory billed, in GiB-seconds. |
| `items[].usage.bucket_rx_bytes` | The bucket volume traffic received, in bytes. |
| `items[].usage.bucket_tx_bytes` | The bucket volume traffic sent, in bytes. |
| `items[].usage.bucket_requests` | The number of bucket volume requests. |
| `items[].usage.gpu_seconds` | The GPUs reserved, in GPU-seconds. |
| `items[].usage.storage_gib_seconds` | The storage of stopped and paused sandboxes, images, and snapshots, in GiB-seconds. |
| `items[].usage.storage_sandbox_gib_seconds` | The storage of stopped and paused sandboxes, in GiB-seconds. |
| `items[].usage.storage_image_gib_seconds` | The storage of images, in GiB-seconds. |
| `items[].usage.storage_snapshot_gib_seconds` | The storage of snapshots, in GiB-seconds. |
| `items[].usage.byoc_runner_core_seconds` | The BYOC runner cores billed, in core-seconds. |
| `items[].usage.image_build_cpu_core_seconds` | The CPU of image builds, in core-seconds. |
| `items[].usage.image_build_memory_gib_seconds` | The memory of image builds, in GiB-seconds. |
| `items[].usage.mac_reservation_seconds` | The Mac reservations billed, in Mac-seconds. |
| `items[].usage.gpu_reservation_seconds` | The GPU reservations billed, in GPU-seconds. |
| `items[].list_cents.cpu` | The estimated cost of CPU, in cents. |
| `items[].list_cents.mem` | The estimated cost of memory, in cents. |
| `items[].list_cents.disk` | The estimated cost of disk, in cents. |
| `items[].list_cents.bucket` | The estimated cost of bucket volume traffic and requests, in cents. |
| `items[].list_cents.gpu` | The estimated cost of GPUs, in cents. |
| `items[].list_cents.storage` | The estimated cost of storage, in cents. |
| `items[].list_cents.storage_sandbox` | The estimated cost of the storage of stopped and paused sandboxes, in cents. |
| `items[].list_cents.storage_image` | The estimated cost of the storage of images, in cents. |
| `items[].list_cents.storage_snapshot` | The estimated cost of the storage of snapshots, in cents. |
| `items[].list_cents.byoc_runners` | The estimated cost of BYOC runners, in cents. |
| `items[].list_cents.image_builds` | The estimated cost of image builds, in cents. |
| `items[].list_cents.mac_reservations` | The estimated cost of Mac reservations, in cents. |
| `items[].list_cents.gpu_reservations` | The estimated cost of GPU reservations, in cents. |
| `items[].list_cents.total` | The estimated total cost, in cents. |

> **Notes:**
>
> - **Prerequisites:** The credential must be a project API key.
> - **Effects:** The figures trail usage by about seven minutes, so the newest interval is partial.

### Per-object storage

Per-object storage is the storage usage and estimated cost of each stored object over a period. It shows which images, snapshots, and stopped or paused sandboxes account for the most storage cost.

**API:**

```bash
# Stored objects ranked by estimated cost, highest first
curl 'https://analytics.api.daytona.com/usage/spending/storage-objects?from=2026-09-01T00:00:00Z&to=2026-10-01T00:00:00Z&storage_kind=image&limit=50' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `from` | Sets the inclusive start of the range.<br />**Required**<br />**Format:** an RFC 3339 timestamp |
| `to` | Sets the exclusive end of the range.<br />**Required**<br />**Maximum:** 366 days after from<br />**Format:** an RFC 3339 timestamp |
| `cursor` | Sets the page to read.<br />**Format:** an opaque string<br />**Only with:** the same range as the previous page, and no offset |
| `limit` | Sets the number of items per page.<br />**Default:** `50`<br />**Minimum:** `1`<br />**Maximum:** `250` |
| `storage_kind` | Keeps the objects of one kind.<br />**Default:** every kind<br />**Value:** `sandbox_stopped`, `sandbox_paused`, `image`, or `snapshot` |

**Response:**

```json
{
  "from": "2026-09-01T00:00:00Z",
  "to": "2026-10-01T00:00:00Z",
  "total": 1,
  "limit": 50,
  "offset": 0,
  "next_cursor": null,
  "items": [
    {
      "object_id": "IMAGE_ID",
      "kind": "image",
      "project_id": "PROJECT_ID",
      "region": "us-east-ash-1",
      "first_period": "2026-09-01T00:00:00Z",
      "last_period": "2026-09-30T23:00:00Z",
      "periods": 720,
      "unpriced_periods": 0,
      "storage_gib_seconds": 5184000,
      "list_cents": 15.552
    }
  ]
}
```

| **Response field** | **Description** |
| --- | --- |
| `from` | The inclusive start of the range.<br />**Format:** an RFC 3339 timestamp |
| `to` | The exclusive end of the range.<br />**Format:** an RFC 3339 timestamp |
| `total` | The number of objects across all pages. |
| `limit` | The page size. |
| `offset` | The position of the page.<br />**Value:** `0` for a page read through a cursor |
| `next_cursor` | The cursor of the next page.<br />**Optional**<br />**Format:** an opaque string |
| `items[].object_id` | The ID of the image, the snapshot, or the sandbox. |
| `items[].kind` | The kind of the object.<br />**Value:** `sandbox_stopped`, `sandbox_paused`, `image`, or `snapshot` |
| `items[].project_id` | The ID of the project. |
| `items[].region` | The region of the object. |
| `items[].first_period` | The start of the first storage period.<br />**Format:** an RFC 3339 timestamp |
| `items[].last_period` | The start of the last storage period.<br />**Format:** an RFC 3339 timestamp |
| `items[].periods` | The number of storage periods. |
| `items[].unpriced_periods` | The number of storage periods without a price. |
| `items[].storage_gib_seconds` | The storage of the object, in GiB-seconds. |
| `items[].list_cents` | The estimated cost of the storage, in cents. |

> **Notes:**
>
> - **Prerequisites:** The credential of the analytics requests must be a project API key.

### Billing period

A billing period is the span of time that one invoice covers, at the end of which the amount owed is settled.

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

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `12`<br />**Minimum:** `1`<br />**Maximum:** `60` |

**Response:**

```json
{
  "usage_periods": [
    {
      "start_at": "2026-09-01T00:00:00Z",
      "end_at": "2026-10-01T00:00:00Z",
      "issued_at": "2026-10-01T00:00:00Z",
      "status": "open",
      "amount_cents": 12345,
      "total_amount_cents": 12400,
      "taxes_amount_cents": 0,
      "currency": "usd",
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

| **Response field** | **Description** |
| --- | --- |
| `usage_periods[].start_at` | The inclusive start of the billing period.<br />**Format:** an RFC 3339 timestamp |
| `usage_periods[].end_at` | The exclusive end of the billing period.<br />**Format:** an RFC 3339 timestamp |
| `usage_periods[].issued_at` | The issue time of the usage statement.<br />**Format:** an RFC 3339 timestamp |
| `usage_periods[].status` | The status of the billing period.<br />**Value:** `open`, `closed` |
| `usage_periods[].amount_cents` | The amount before tax, in cents. |
| `usage_periods[].total_amount_cents` | The amount with tax, in cents. |
| `usage_periods[].taxes_amount_cents` | The tax, in cents. |
| `usage_periods[].currency` | The currency of the amounts.<br />**Format:** a lowercase ISO 4217 code |
| `usage_periods[].charges[].name` | The name of the charge. |
| `usage_periods[].charges[].quantity` | The billed quantity. |
| `usage_periods[].charges[].total_cents` | The amount of the charge, in cents. |
| `usage_periods[].charges[].units` | The billed quantity, rounded to two decimals.<br />**Format:** a decimal string |
| `usage_periods[].charges[].events_count` | The number of usage events.<br />**Value:** `0` |
| `usage_periods[].charges[].billable_metric` | The billing metric of the charge.<br />**Value:** `byoc_runner_usage`, `persistent_disk_usage`, `image_build_usage`, `storage_usage`, `cpu_usage`, `gpu_usage`, `ram_usage`, `disk_usage`, `unknown` |
| `next_cursor` | The cursor of the next page.<br />**Optional**<br />**Format:** an opaque string |

## Suspension

Suspension is a hold that a platform puts on an account that cannot pay for new usage. It stops that usage from growing while payment is missing, and lifts once the cause is fixed.

The suspension of an organization is a hold on the organization as a whole, placed when its usage can no longer be paid for. While it lasts, no project of the organization can bring up a sandbox.

Fund the [wallet](#wallet) or pay the open [invoice](#invoices) to lift a suspension, whichever of them caused it. The wallet page of the dashboard shows the suspension and its reason. The suspension then lifts on its own, and the organization can bring up sandboxes again.

## Permissions

Billing is scoped to the organization. Access is governed by two organization permissions, which you can grant through an [organization role](../python-sdk/organizations.md#roles), and spending reads use the spending permission. Billing requests require a signed-in user token. An [organization API key](../python-sdk/api-keys.md#organization-api-keys) can hold the billing permissions, but they only authorize it to list the [region price multipliers](../python-sdk/regions.md#list-region-price-multipliers).

| **Permission**      | **Grants**                                                                                             |
| ------------------- | ------------------------------------------------------------------------------------------------------ |
| **`read:billing`**  | Get the plan, wallet, balances, invoices, charges, payment methods, and billing settings               |
| **`write:billing`** | Change the plan, redeem coupons, top up, pay invoices, and change payment methods and billing settings |
| **`read:spending`** | Read the estimated cost and usage of the project, and its budget                                       |
