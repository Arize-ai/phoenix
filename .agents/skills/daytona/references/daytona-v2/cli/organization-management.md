# Organization management

Reference for the daytona audit, billing, invite, key, member, org, org-key, project, registry, role, secret, and service-account commands.

## Contents

- [Commands](#commands)
- [daytona audit](#daytona-audit)
- [daytona billing](#daytona-billing)
- [daytona invite](#daytona-invite)
- [daytona key](#daytona-key)
- [daytona member](#daytona-member)
- [daytona org](#daytona-org)
- [daytona org-key](#daytona-org-key)
- [daytona project](#daytona-project)
- [daytona registry](#daytona-registry)
- [daytona role](#daytona-role)
- [daytona secret](#daytona-secret)
- [daytona service-account](#daytona-service-account)

## Commands

This page documents the following commands. Global flags that apply to every command are listed under [`daytona`](./README.md#daytona).

| Command | Description |
| :------ | :---------- |
| [`daytona audit`](#daytona-audit) | Organization audit logs |
| [`daytona billing`](#daytona-billing) | Organization billing: usage, invoices, plans, and payment settings |
| [`daytona invite`](#daytona-invite) | Organization invitations: create, list, revoke, get, accept, decline |
| [`daytona key`](#daytona-key) | Project API keys: mint, list, revoke |
| [`daytona member`](#daytona-member) | Organization members: list, change roles, remove |
| [`daytona org`](#daytona-org) | Organizations: list, select, create, rename, delete, leave, limits, regions |
| [`daytona org-key`](#daytona-org-key) | Organization API keys: mint, list, get, revoke |
| [`daytona project`](#daytona-project) | Projects in the selected organization: list, search, select, create, rename, delete, budget |
| [`daytona registry`](#daytona-registry) | Project registries: set, list, get, delete |
| [`daytona role`](#daytona-role) | Organization roles: list the catalog, manage custom roles |
| [`daytona secret`](#daytona-secret) | Project secrets: set, list, get, delete |
| [`daytona service-account`](#daytona-service-account) | Service accounts: create, list, get, update, delete |

## daytona audit

Organization audit logs

```shell
daytona audit
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona audit list`](#daytona-audit-list) | List audit log entries |

### daytona audit list

List audit log entries

```shell
daytona audit list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--action` |  | `string` |  | filter by action |
| `--action-not-in` |  | `string` |  | exclude comma-separated actions (not_in) |
| `--actor` |  | `string` |  | filter by actor user id or key id |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--end-at` |  | `string` |  | exclusive RFC3339 end of the time range |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |
| `--start-at` |  | `string` |  | inclusive RFC3339 start of the time range |
| `--status` |  | `int` |  | filter by HTTP status |
| `--target-id` |  | `string` |  | filter by target id |
| `--target-type` |  | `string` |  | filter by target type |

## daytona billing

Organization billing: usage, invoices, plans, and payment settings

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona billing automatic-top-up`](#daytona-billing-automatic-top-up) | Manage automatic top-up |
| [`daytona billing balance-notification`](#daytona-billing-balance-notification) | Manage low-balance notifications |
| [`daytona billing balances`](#daytona-billing-balances) | List billing balances |
| [`daytona billing charges`](#daytona-billing-charges) | List billing charges |
| [`daytona billing contact`](#daytona-billing-contact) | Billing contact subcommands |
| [`daytona billing coupon`](#daytona-billing-coupon) | Coupon subcommands |
| [`daytona billing invoice`](#daytona-billing-invoice) | Invoice subcommands |
| [`daytona billing invoices`](#daytona-billing-invoices) | List billing invoices |
| [`daytona billing payment-method-session`](#daytona-billing-payment-method-session) | Create a payment-method setup session |
| [`daytona billing payment-methods`](#daytona-billing-payment-methods) | List payment methods |
| [`daytona billing plan`](#daytona-billing-plan) | Billing plan subcommands |
| [`daytona billing portal-session`](#daytona-billing-portal-session) | Create a billing portal session |
| [`daytona billing profile`](#daytona-billing-profile) | Read billing profile |
| [`daytona billing top-up`](#daytona-billing-top-up) | Create a manual top-up session |
| [`daytona billing usage`](#daytona-billing-usage) | Read current priced usage |
| [`daytona billing usage-periods`](#daytona-billing-usage-periods) | List priced usage periods |
| [`daytona billing wallet`](#daytona-billing-wallet) | Read billing wallet |

### daytona billing automatic-top-up

Manage automatic top-up

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing automatic-top-up
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona billing automatic-top-up delete`](#daytona-billing-automatic-top-up-delete) | Delete automatic top-up |
| [`daytona billing automatic-top-up get`](#daytona-billing-automatic-top-up-get) | Read billing get |
| [`daytona billing automatic-top-up set`](#daytona-billing-automatic-top-up-set) | Set automatic top-up |

### daytona billing automatic-top-up delete

Delete automatic top-up

Asks for confirmation; in non-interactive mode (no terminal, -o json|yaml, or CI) pass --yes or set DAYTONA_YES=1. Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing automatic-top-up delete
```

### daytona billing automatic-top-up get

Read billing get

Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing automatic-top-up get
```

### daytona billing automatic-top-up set

Set automatic top-up

Set automatic top-up using integer-cent thresholds. It charges the organization's payment method, so it asks for confirmation; in non-interactive mode (no terminal, -o json|yaml, or CI) pass --yes or set DAYTONA_YES=1. Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing automatic-top-up set [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--target-cents` |  | `int` |  | balance in cents targeted by a top-up |
| `--threshold-cents` |  | `int` |  | balance in cents that triggers a top-up |

### daytona billing balance-notification

Manage low-balance notifications

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing balance-notification
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona billing balance-notification delete`](#daytona-billing-balance-notification-delete) | Delete the low-balance notification |
| [`daytona billing balance-notification get`](#daytona-billing-balance-notification-get) | Read billing get |
| [`daytona billing balance-notification set`](#daytona-billing-balance-notification-set) | Set the low-balance notification |

### daytona billing balance-notification delete

Delete the low-balance notification

Asks for confirmation; in non-interactive mode (no terminal, -o json|yaml, or CI) pass --yes or set DAYTONA_YES=1. Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing balance-notification delete
```

### daytona billing balance-notification get

Read billing get

Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing balance-notification get
```

### daytona billing balance-notification set

Set the low-balance notification

Set the low-balance notification using an integer-cent threshold. Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing balance-notification set [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--threshold-cents` |  | `int` |  | notification threshold in integer cents |

### daytona billing balances

List billing balances

List itemized billing balances. Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing balances [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `25` | items per page, 1 to 100 |

### daytona billing charges

List billing charges

List charge history. Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing charges [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `25` | items per page, 1 to 100 |

### daytona billing contact

Billing contact subcommands

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing contact
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona billing contact get`](#daytona-billing-contact-get) | Read billing get |
| [`daytona billing contact set`](#daytona-billing-contact-set) | Set or clear the billing contact |

### daytona billing contact get

Read billing get

Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing contact get
```

### daytona billing contact set

Set or clear the billing contact

Set or clear the billing contact email. Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing contact set [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--clear` |  | `bool` |  | restore the default billing contact |
| `--email` |  | `string` |  | billing contact email |

### daytona billing coupon

Coupon subcommands

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing coupon
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona billing coupon redeem`](#daytona-billing-coupon-redeem) | Redeem a billing coupon |

### daytona billing coupon redeem

Redeem a billing coupon

Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing coupon redeem <code>
```

### daytona billing invoice

Invoice subcommands

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing invoice
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona billing invoice payment-session`](#daytona-billing-invoice-payment-session) | Create a payment session for one invoice |
| [`daytona billing invoice pdf`](#daytona-billing-invoice-pdf) | Download one invoice PDF |

### daytona billing invoice payment-session

Create a payment session for one invoice

Create a hosted payment session for one invoice. Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing invoice payment-session <id>
```

### daytona billing invoice pdf

Download one invoice PDF

Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing invoice pdf <id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--out` |  | `string` |  | write the PDF to a file instead of stdout |

### daytona billing invoices

List billing invoices

List invoice history. Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing invoices [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `25` | items per page, 1 to 100 |
| `--unpaid` |  | `bool` |  | return only unpaid invoices |

### daytona billing payment-method-session

Create a payment-method setup session

Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing payment-method-session [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--open` |  | `bool` |  | open the minted URL in your browser |

### daytona billing payment-methods

List payment methods

List saved payment methods. Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing payment-methods [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `20` | items per page, 1 to 100 |

### daytona billing plan

Billing plan subcommands

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing plan
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona billing plan get`](#daytona-billing-plan-get) | Read billing get |
| [`daytona billing plan list`](#daytona-billing-plan-list) | Read billing list |
| [`daytona billing plan set`](#daytona-billing-plan-set) | Set the billing plan |

### daytona billing plan get

Read billing get

Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing plan get
```

### daytona billing plan list

Read billing list

Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing plan list
```

### daytona billing plan set

Set the billing plan

Set the organization's billing plan. It changes what the organization is billed, so it asks for confirmation; in non-interactive mode (no terminal, -o json|yaml, or CI) pass --yes or set DAYTONA_YES=1. Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing plan set <starter|team|enterprise>
```

### daytona billing portal-session

Create a billing portal session

Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing portal-session [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--open` |  | `bool` |  | open the minted URL in your browser |

### daytona billing profile

Read billing profile

Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing profile
```

### daytona billing top-up

Create a manual top-up session

Create a manual top-up checkout session. Amounts are integer cents. Requires write:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing top-up [amount-cents] [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--amount-cents` |  | `int` |  | top-up amount in integer cents |

### daytona billing usage

Read current priced usage

Read the open billing usage period. Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing usage
```

### daytona billing usage-periods

List priced usage periods

List current and past priced usage periods. Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing usage-periods [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `12` | items per page, 1 to 60 |

### daytona billing wallet

Read billing wallet

Requires read:billing.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona billing wallet
```

## daytona invite

Organization invitations: create, list, revoke, get, accept, decline

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona invite
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona invite accept`](#daytona-invite-accept) | Accept an invitation by its token or invitation link |
| [`daytona invite create`](#daytona-invite-create) | Invite someone to the selected organization |
| [`daytona invite decline`](#daytona-invite-decline) | Decline an invitation by its token or invitation link |
| [`daytona invite get`](#daytona-invite-get) | Show the invitation behind a token or invitation link |
| [`daytona invite list`](#daytona-invite-list) | List invitations for the selected organization |
| [`daytona invite revoke`](#daytona-invite-revoke) | Revoke one pending or declined invitation |

### daytona invite accept

Accept an invitation by its token or invitation link

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona invite accept <token|link>
```

### daytona invite create

Invite someone to the selected organization

Invite someone to the selected organization by email. The invitee receives a link to accept the invitation; when the deployment sends no email, the link is printed instead.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona invite create <email> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--role` |  | `strings` |  | role to grant: a built-in role slug, or a custom role's id or name (repeatable or comma-separated; default developer) |

### daytona invite decline

Decline an invitation by its token or invitation link

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona invite decline <token|link>
```

### daytona invite get

Show the invitation behind a token or invitation link

Show who invited you to which organization, with which roles, and until when — before accepting or declining. Takes the dtni_ token or the full link from the invitation email.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona invite get <token|link>
```

### daytona invite list

List invitations for the selected organization

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona invite list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona invite revoke

Revoke one pending or declined invitation

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona invite revoke <id>
```

## daytona key

Project API keys: mint, list, revoke

```shell
daytona key
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona key list`](#daytona-key-list) | List project API keys |
| [`daytona key mint`](#daytona-key-mint) | Mint a project API key |
| [`daytona key revoke`](#daytona-key-revoke) | Revoke a project API key |

### daytona key list

List project API keys

```shell
daytona key list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona key mint

Mint a project API key

```shell
daytona key mint [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--expires` |  | `DURATION\|RFC3339` |  | expiry as a whole-second Go duration (e.g. 720h) or an RFC3339 timestamp |
| `--expires-at` |  | `RFC3339\|DURATION` |  | same as --expires: an RFC3339 timestamp or a whole-second Go duration from now |
| `--name` |  | `string` |  | key name |
| `--permission` |  | `strings` |  | project permission (required, at least one; repeatable or comma-separated) |
| `--service-account` |  | `string` |  | service account id or name to mint this key for |

### daytona key revoke

Revoke a project API key

```shell
daytona key revoke <id>
```

## daytona member

Organization members: list, change roles, remove

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona member
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona member list`](#daytona-member-list) | List members of the selected organization |
| [`daytona member remove`](#daytona-member-remove) | Remove a member from the selected organization |
| [`daytona member update`](#daytona-member-update) | Replace a member's roles |

### daytona member list

List members of the selected organization

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona member list [flags]
```

__Examples__

```shell
daytona member list
daytona member list --org org-123
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona member remove

Remove a member from the selected organization

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona member remove <user> [flags]
```

__Examples__

```shell
daytona member remove user-123 --yes
daytona member remove user@example.com --dry-run
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--dry-run` |  | `bool` |  | show the revoked API-key count without removing the member |

### daytona member update

Replace a member's roles

--role takes a built-in role slug, or a custom role's id or name (see `daytona role list --custom`).

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona member update <user> [flags]
```

__Examples__

```shell
daytona member update user-123 --role admin
daytona member update user@example.com --role developer,auditor --dry-run
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--dry-run` |  | `bool` |  | preview the revocation count without committing the role change |
| `--role` |  | `strings` |  | role to grant: a built-in role slug, or a custom role's id or name (required, at least one; repeatable or comma-separated); replaces the member's roles |

## daytona org

Organizations: list, select, create, rename, delete, leave, limits, regions

```shell
daytona org
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona org create`](#daytona-org-create) | Create an organization |
| [`daytona org delete`](#daytona-org-delete) | Delete an organization (personal orgs cannot be deleted) |
| [`daytona org get`](#daytona-org-get) | Show one organization (default: the selected one) |
| [`daytona org leave`](#daytona-org-leave) | Leave an organization (revokes the API keys you minted in it) |
| [`daytona org limits`](#daytona-org-limits) | Show the organization's limits and current usage (default: the selected one) |
| [`daytona org list`](#daytona-org-list) | List the organizations you belong to |
| [`daytona org region`](#daytona-org-region) | Regions the organization runs on its own infrastructure, and their runners |
| [`daytona org update`](#daytona-org-update) | Rename an organization |
| [`daytona org use`](#daytona-org-use) | Select the organization for following commands |

### daytona org create

Create an organization

The name is 1 to 64 characters after trimming, with no control characters.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org create <name>
```

### daytona org delete

Delete an organization (personal orgs cannot be deleted)

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org delete <id|name>
```

### daytona org get

Show one organization (default: the selected one)

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org get [id|name]
```

### daytona org leave

Leave an organization (revokes the API keys you minted in it)

The CLI also forgets cached project keys and platform tokens for that organization. If it cannot list the org's projects during cleanup, it forgets the remembered project for that org and warns that other cached credentials may remain; run `daytona logout` to clear them all.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org leave [id|name]
```

### daytona org limits

Show the organization's limits and current usage (default: the selected one)

Show the organization's limits — concurrent sandboxes, image builds, Mac
reservations, members, secrets and API keys — each with the current usage it
is checked against; "unlimited" means no limit applies. Queued sandboxes
(creates, starts and resumes waiting for capacity) hold no concurrent slot and
are counted on their own row, never in the concurrent count; "-" means no
queued limit is reported.
Some organization limits are not returned: Daytona determines them for each
organization, so the table has no row for them. A request refused by one of
them — a Mac reservation purchase included (reservation create or renew, or a
sandbox create-macos or start that buys a Mac) — exits 6 with
"LIMIT_EXCEEDED" naming the limit, with the current count and the maximum
when the refusal reports them; contact support to request a higher limit.
Requires read:organization, or read:limits with an API key. An API key reads
its own organization when none is named, and its read leaves out the member
counts.

```shell
daytona org limits [id|name]
```

### daytona org list

List the organizations you belong to

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona org region

Regions the organization runs on its own infrastructure, and their runners

Manage the selected organization's own regions: create and update them, read what an installation needs, mint the tokens runners enroll with and the region's proxy authenticates with, and manage the enrolled runners. `daytona region list` lists the regions you can create sandboxes in.

Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona org region create`](#daytona-org-region-create) | Create a region on the organization's own infrastructure |
| [`daytona org region delete`](#daytona-org-region-delete) | Delete one of the organization's own regions |
| [`daytona org region get`](#daytona-org-region-get) | Show one of the organization's own regions |
| [`daytona org region installation`](#daytona-org-region-installation) | Show what an installation of the region's runners needs |
| [`daytona org region list`](#daytona-org-region-list) | List the organization's own regions |
| [`daytona org region proxy-token`](#daytona-org-region-proxy-token) | Tokens the region's own proxy authenticates with |
| [`daytona org region registration-token`](#daytona-org-region-registration-token) | Tokens runners enroll into a region with |
| [`daytona org region runner`](#daytona-org-region-runner) | Runners enrolled in the organization's own regions |
| [`daytona org region update`](#daytona-org-region-update) | Rename a region, or set its proxy URL and preview domain |

### daytona org region create

Create a region on the organization's own infrastructure

Create a region under one of the organization's parent regions. --sandbox-cidr is the private IPv4 range sandbox addresses come from (a prefix length between 12 and 20; default 10.213.0.0/16) and --subnet-prefix-length the prefix length of each runner's subnet (22 to 28 and longer than the range's; default 24). The server picks the defaults when the flags are omitted.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region create [flags]
```

__Examples__

```shell
daytona org region create --name factory-1 --parent us
daytona org region create --name lab --parent eu --sandbox-cidr 10.40.0.0/16 --subnet-prefix-length 26
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--name` |  | `string` |  | display name, 1 to 100 characters (required) |
| `--parent` |  | `string` |  | id of the parent region to create it under (required) |
| `--sandbox-cidr` |  | `string` |  | private IPv4 range sandbox addresses are allocated from |
| `--subnet-prefix-length` |  | `int32` |  | prefix length of each runner's subnet |

### daytona org region delete

Delete one of the organization's own regions

The server refuses while the region still has runners or sandboxes.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region delete <region-id>
```

__Examples__

```shell
daytona org region delete <region-id> --yes
```

### daytona org region get

Show one of the organization's own regions

Show one of the selected organization's own regions.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region get <region-id>
```

### daytona org region installation

Show what an installation of the region's runners needs

Show the non-secret values an installation in the region needs: the Helm chart and its version, the images, the Terraform module, and the addresses the runners connect to (allow them in your firewall). The secrets are the registration and proxy tokens.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region installation <region-id>
```

### daytona org region list

List the organization's own regions

List the selected organization's own regions.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region list [flags]
```

__Examples__

```shell
daytona org region list
daytona org region list --all -o json
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona org region proxy-token

Tokens the region's own proxy authenticates with

```shell
daytona org region proxy-token
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona org region proxy-token create`](#daytona-org-region-proxy-token-create) | Create a token for the region's own proxy |
| [`daytona org region proxy-token delete`](#daytona-org-region-proxy-token-delete) | Delete a proxy token; it stops working at once |
| [`daytona org region proxy-token list`](#daytona-org-region-proxy-token-list) | List a region's live proxy tokens (never their secrets) |
| [`daytona org region proxy-token rotate`](#daytona-org-region-proxy-token-rotate) | Replace a proxy token with a new one |

### daytona org region proxy-token create

Create a token for the region's own proxy

Create a proxy token. Its secret is printed once, here: store it now, the API never returns it again. Pass --expires (a whole-second duration such as 720h, or an RFC3339 timestamp) or --no-expiry.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region proxy-token create <region-id> [flags]
```

__Examples__

```shell
daytona org region proxy-token create <region-id> --name edge --expires 720h
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--expires` |  | `DURATION\|RFC3339` |  | expiry as a whole-second Go duration (e.g. 720h) or an RFC3339 timestamp |
| `--name` |  | `string` |  | display name, 1 to 100 characters |
| `--no-expiry` |  | `bool` |  | the token never expires |

### daytona org region proxy-token delete

Delete a proxy token; it stops working at once

Delete a proxy token. A proxy that authenticates with it is refused from then on.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region proxy-token delete <region-id> <token-id>
```

### daytona org region proxy-token list

List a region's live proxy tokens (never their secrets)

List a region's live proxy tokens, newest first. A token's secret is shown only when it is created or rotated.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region proxy-token list <region-id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona org region proxy-token rotate

Replace a proxy token with a new one

Create a successor for a proxy token. The successor's secret is printed once, here: store it now. The replaced token keeps working for --overlap (0 to 24h; default 0, it stops at once), so the proxy can switch over. With no or a zero overlap the rotation ends the replaced token at once, so it asks first (--yes or DAYTONA_YES=1 off a terminal). Pass the successor's --expires or --no-expiry.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region proxy-token rotate <region-id> <token-id> [flags]
```

__Examples__

```shell
daytona org region proxy-token rotate <region-id> <token-id> --expires 720h --overlap 1h
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--expires` |  | `DURATION\|RFC3339` |  | the successor's expiry as a whole-second Go duration (e.g. 720h) or an RFC3339 timestamp |
| `--name` |  | `string` |  | the successor's display name |
| `--no-expiry` |  | `bool` |  | the successor never expires |
| `--overlap` |  | `DURATION` |  | how long the replaced token keeps working |

### daytona org region registration-token

Tokens runners enroll into a region with

```shell
daytona org region registration-token
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona org region registration-token create`](#daytona-org-region-registration-token-create) | Create a token runners enroll into the region with |
| [`daytona org region registration-token delete`](#daytona-org-region-registration-token-delete) | Delete a registration token; runners it enrolled stay enrolled |
| [`daytona org region registration-token list`](#daytona-org-region-registration-token-list) | List a region's live registration tokens (never their secrets) |

### daytona org region registration-token create

Create a token runners enroll into the region with

Create a registration token. Its secret is printed once, here: store it now, the API never returns it again. The token enrolls runners until it expires (--expires-in, 5m to 30 days; default 7 days) or has enrolled --max-uses runners (1 to 1000; default 100).
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region registration-token create <region-id> [flags]
```

__Examples__

```shell
daytona org region registration-token create <region-id> --name rack-1 --expires-in 24h --max-uses 10
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--expires-in` |  | `DURATION` |  | how long the token enrolls runners (default 7 days) |
| `--max-uses` |  | `int32` |  | how many runners the token may enroll (default 100) |
| `--name` |  | `string` |  | display name, 1 to 100 characters (required) |

### daytona org region registration-token delete

Delete a registration token; runners it enrolled stay enrolled

Delete a registration token so it enrolls no more runners. Runners it already enrolled stay enrolled.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region registration-token delete <region-id> <token-id>
```

### daytona org region registration-token list

List a region's live registration tokens (never their secrets)

List a region's live registration tokens, newest first. A token's secret is shown only when it is created.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region registration-token list <region-id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona org region runner

Runners enrolled in the organization's own regions

```shell
daytona org region runner
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona org region runner cordon`](#daytona-org-region-runner-cordon) | Stop a runner from accepting new sandboxes |
| [`daytona org region runner delete`](#daytona-org-region-runner-delete) | Remove a runner from a region |
| [`daytona org region runner get`](#daytona-org-region-runner-get) | Show one runner of a region |
| [`daytona org region runner list`](#daytona-org-region-runner-list) | List the runners enrolled in a region |
| [`daytona org region runner uncordon`](#daytona-org-region-runner-uncordon) | Let a runner accept new sandboxes again |

### daytona org region runner cordon

Stop a runner from accepting new sandboxes

Stop a runner from accepting new sandboxes; the sandboxes on it keep running.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region runner cordon <region-id> <runner-id>
```

### daytona org region runner delete

Remove a runner from a region

Remove a runner from one of the organization's own regions. The server refuses while sandboxes still run on it: cordon it and move them first.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region runner delete <region-id> <runner-id>
```

### daytona org region runner get

Show one runner of a region

Show one runner enrolled in one of the organization's own regions.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region runner get <region-id> <runner-id>
```

### daytona org region runner list

List the runners enrolled in a region

List the runners enrolled in one of the organization's own regions.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region runner list <region-id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona org region runner uncordon

Let a runner accept new sandboxes again

Let a cordoned runner accept new sandboxes again.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region runner uncordon <region-id> <runner-id>
```

### daytona org region update

Rename a region, or set its proxy URL and preview domain

Change one of the organization's own regions. Only the flags given change; --clear-toolbox-proxy-url and --clear-preview-domain remove the value.
Needs a `daytona login` session or an organization API key (with --org).

```shell
daytona org region update <region-id> [flags]
```

__Examples__

```shell
daytona org region update <region-id> --toolbox-proxy-url https://proxy.example.com --preview-domain preview.example.com
daytona org region update <region-id> --clear-preview-domain
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--clear-preview-domain` |  | `bool` |  | remove the region's preview domain |
| `--clear-toolbox-proxy-url` |  | `bool` |  | remove the region's proxy URL |
| `--name` |  | `string` |  | new display name |
| `--preview-domain` |  | `string` |  | base domain of the region's preview URLs |
| `--toolbox-proxy-url` |  | `string` |  | base URL of the region's proxy (https://) |

### daytona org update

Rename an organization

The name is 1 to 64 characters after trimming, with no control characters;
a rename to the current name is sent and left to the API.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org update <id|name> --name <new> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--name` |  | `string` |  | new name (1 to 64 characters) |

### daytona org use

Select the organization for following commands

Selects an organization and restores the project you last used in it (or
its default project). Accepts an id or an unambiguous name; with no argument
shows a picker at a terminal.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org use [id|name]
```

## daytona org-key

Organization API keys: mint, list, get, revoke

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org-key
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona org-key get`](#daytona-org-key-get) | Show one organization API key |
| [`daytona org-key list`](#daytona-org-key-list) | List organization API keys |
| [`daytona org-key mint`](#daytona-org-key-mint) | Mint an organization API key |
| [`daytona org-key revoke`](#daytona-org-key-revoke) | Revoke an organization API key |

### daytona org-key get

Show one organization API key

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org-key get <id>
```

### daytona org-key list

List organization API keys

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org-key list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona org-key mint

Mint an organization API key

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org-key mint [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--assignable-project-permissions` |  | `strings` |  | with --service-account: the project permissions the key may grant to the project API keys it creates (required, at least one; repeatable or comma-separated) |
| `--expires` |  | `DURATION\|RFC3339` |  | expiry as a whole-second Go duration (e.g. 720h) or an RFC3339 timestamp |
| `--expires-at` |  | `RFC3339\|DURATION` |  | same as --expires: an RFC3339 timestamp or a whole-second Go duration from now |
| `--name` |  | `string` |  | key name |
| `--permission` |  | `strings` |  | organization permission (required, at least one; repeatable or comma-separated) |
| `--service-account` |  | `string` |  | service account id or name that owns the key; needs --assignable-project-permissions and an expiry (--expires or --expires-at, at most 365 days out) |

### daytona org-key revoke

Revoke an organization API key

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona org-key revoke <id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--revoke-minted-keys` |  | `bool` |  | also revoke every active project API key this key created (only for a key a service account owns; works on a key already revoked or expired) |

## daytona project

Projects in the selected organization: list, search, select, create, rename, delete, budget

```shell
daytona project
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona project budget`](#daytona-project-budget) | A project's monthly spend budget: get, set, remove |
| [`daytona project create`](#daytona-project-create) | Create a project in the selected organization |
| [`daytona project delete`](#daytona-project-delete) | Delete a project (refused while it still holds resources) |
| [`daytona project get`](#daytona-project-get) | Show one project (default: the selected one) |
| [`daytona project lifecycle`](#daytona-project-lifecycle) | Get or replace project lifecycle defaults |
| [`daytona project list`](#daytona-project-list) | List the projects you can reach in the selected organization |
| [`daytona project member`](#daytona-project-member) | Project membership: list, add, remove |
| [`daytona project search`](#daytona-project-search) | Search the projects you can reach in the selected organization |
| [`daytona project service-account`](#daytona-project-service-account) | Project service-account membership: list, add, remove |
| [`daytona project update`](#daytona-project-update) | Rename a project |
| [`daytona project use`](#daytona-project-use) | Select the project for following commands (remembered per organization) |

### daytona project budget

A project's monthly spend budget: get, set, remove

A project's monthly spend budget caps its spend in each calendar month (UTC),
at list price and before credits. When spend reaches the budget, new Linux
sandboxes in the project can't start, and after the organization's grace period
running Linux sandboxes are deleted. macOS sandboxes keep running; the budget
instead blocks buying or renewing a Mac reservation for the project.
Spend is evaluated periodically and can lag usage by several minutes.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project budget
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona project budget get`](#daytona-project-budget-get) | Show the project's monthly budget and this month's spend (default: the selected project) |
| [`daytona project budget remove`](#daytona-project-budget-remove) | Remove the project's monthly budget (default: the selected project) |
| [`daytona project budget set`](#daytona-project-budget-set) | Set or replace the project's monthly budget (default: the selected project) |

### daytona project budget get

Show the project's monthly budget and this month's spend (default: the selected project)

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project budget get [id|name]
```

### daytona project budget remove

Remove the project's monthly budget (default: the selected project)

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project budget remove [id|name]
```

### daytona project budget set

Set or replace the project's monthly budget (default: the selected project)

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project budget set [id|name] --monthly-usd <amount> [flags]
```

__Examples__

```shell
daytona project budget set --monthly-usd 500
daytona project budget set ml-training --monthly-usd 1250.50
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--monthly-usd` |  | `string` |  | monthly budget in US dollars, at least 1.00 and at most two decimals (e.g. 500 or 499.99) |

### daytona project create

Create a project in the selected organization

The name is 1 to 64 characters after trimming, with no
control characters; `default` is reserved.
--region runs the project in one of the organization's own (BYOC) regions: it then creates only there, no other
project can use that region, and the region cannot change later. It also needs permission to manage the
organization's regions. Without it the project uses Daytona's regions.

```shell
daytona project create <name> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--region` |  | `REGION` |  | an organization's own (BYOC) region the project runs in; fixed once set (default: Daytona's regions) |

### daytona project delete

Delete a project (refused while it still holds resources)

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project delete <id|name>
```

### daytona project get

Show one project (default: the selected one)

```shell
daytona project get [id|name]
```

### daytona project lifecycle

Get or replace project lifecycle defaults

Lifecycle defaults for new sandboxes, plus effective Linux and macOS policies.
macOS always uses platform defaults. Existing sandboxes are unchanged.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project lifecycle
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona project lifecycle get`](#daytona-project-lifecycle-get) | Show defaults and effective policies (default: selected project) |
| [`daytona project lifecycle set`](#daytona-project-lifecycle-set) | Replace named lifecycle blocks (default: selected project) |

### daytona project lifecycle get

Show defaults and effective policies (default: selected project)

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project lifecycle get [id|name]
```

__Examples__

```shell
daytona project lifecycle get
daytona project lifecycle get lab -o json
```

### daytona project lifecycle set

Replace named lifecycle blocks (default: selected project)

Replace each block named by its flags; an omitted block is kept.
Fields omitted inside a replaced block are unset, not merged with current defaults.
--clear-ephemeral and --clear-persistent send null to clear a block; they cannot combine with that block's fields.
Timeouts take whole-second Go durations; idle timeouts must be at least 1m.
An omitted timeout inherits the platform limit; an omitted idle timeout disables it.
Actions take delete, stop or pause; class-specific support is decided by the API.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project lifecycle set [id|name] [flags]
```

__Examples__

```shell
daytona project lifecycle set --persistent-timeout 2h --persistent-on-timeout pause --persistent-wake-on-request
daytona project lifecycle set lab --ephemeral-timeout 1h --ephemeral-idle-timeout 10m
daytona project lifecycle set --clear-persistent
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--clear-ephemeral` |  | `bool` |  | clear the entire ephemeral defaults block |
| `--clear-persistent` |  | `bool` |  | clear the entire persistent defaults block |
| `--ephemeral-idle-timeout` |  | `DURATION` |  | replacement ephemeral idle timeout (at least 1m) |
| `--ephemeral-timeout` |  | `DURATION` |  | replacement ephemeral maximum lifetime (e.g. 1h) |
| `--persistent-idle-timeout` |  | `DURATION` |  | replacement persistent idle timeout (at least 1m) |
| `--persistent-on-idle-timeout` |  | `string` |  | replacement idle action: delete, stop, pause |
| `--persistent-on-timeout` |  | `string` |  | replacement maximum-lifetime action: delete, stop, pause |
| `--persistent-timeout` |  | `DURATION` |  | replacement persistent maximum lifetime (e.g. 2h) |
| `--persistent-wake-on-request` |  | `bool` |  | wake new persistent Linux sandboxes on authenticated toolbox, SSH and private-preview requests; =false turns off |

### daytona project list

List the projects you can reach in the selected organization

```shell
daytona project list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona project member

Project membership: list, add, remove

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project member
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona project member add`](#daytona-project-member-add) | Add one or more members to the selected project |
| [`daytona project member list`](#daytona-project-member-list) | List members who can access the selected project |
| [`daytona project member remove`](#daytona-project-member-remove) | Remove one member from the selected project |

### daytona project member add

Add one or more members to the selected project

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project member add <user> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--bulk` |  | `string` |  | comma-separated user ids/emails/names to add in one request |

### daytona project member list

List members who can access the selected project

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project member list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona project member remove

Remove one member from the selected project

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project member remove <user>
```

### daytona project search

Search the projects you can reach in the selected organization

The query is optional: filters alone select a set.
The query matches a word of the project name, a phrase prefix, or any part of the name, case-insensitively. --name matches the exact name; --name-prefix is case-sensitive.
Results are sorted by name (case-insensitive) unless --sort says otherwise.
Search is eventually consistent: a project just created, renamed or deleted can show its old state for a few seconds.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project search [query] [flags]
```

__Examples__

```shell
daytona project search web
daytona project search --name-prefix team- --sort created_at --order desc
daytona project search --id <id> --id <id>
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--created-end-at` |  | `string` |  | exclusive creation-time upper bound (RFC3339) |
| `--created-start-at` |  | `string` |  | inclusive creation-time lower bound (RFC3339) |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--id` |  | `strings` |  | match these project ids (repeatable or comma-separated; at most 50 distinct ids) |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |
| `--name` |  | `string` |  | match this exact project name |
| `--name-prefix` |  | `string` |  | match names starting with this case-sensitive prefix |
| `--order` |  | `string` |  | sort order: asc (default) or desc |
| `--sort` |  | `string` |  | sort field: name (default), created_at or updated_at |
| `--updated-end-at` |  | `string` |  | exclusive update-time upper bound (RFC3339) |
| `--updated-start-at` |  | `string` |  | inclusive update-time lower bound (RFC3339) |

### daytona project service-account

Project service-account membership: list, add, remove

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project service-account
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona project service-account add`](#daytona-project-service-account-add) | Seat a service account in the selected project |
| [`daytona project service-account list`](#daytona-project-service-account-list) | List service accounts seated in the selected project |
| [`daytona project service-account remove`](#daytona-project-service-account-remove) | Unseat a service account from the selected project |

### daytona project service-account add

Seat a service account in the selected project

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project service-account add <service-account>
```

### daytona project service-account list

List service accounts seated in the selected project

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project service-account list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona project service-account remove

Unseat a service account from the selected project

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona project service-account remove <service-account>
```

### daytona project update

Rename a project

The name is 1 to 64 characters after trimming, with no control characters, and
not `default`; a rename to the current name is sent and left to the API (the default project
cannot be renamed).

```shell
daytona project update <id|name> --name <new> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--name` |  | `string` |  | new name (1 to 64 characters) |

### daytona project use

Select the project for following commands (remembered per organization)

```shell
daytona project use [id|name]
```

## daytona registry

Project registries: set, list, get, delete

```shell
daytona registry
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona registry delete`](#daytona-registry-delete) | Delete a registry credential |
| [`daytona registry get`](#daytona-registry-get) | Show one registry credential's metadata |
| [`daytona registry list`](#daytona-registry-list) | List project registries (metadata only) |
| [`daytona registry set`](#daytona-registry-set) | Create or update a registry credential |

### daytona registry delete

Delete a registry credential

```shell
daytona registry delete <host>
```

### daytona registry get

Show one registry credential's metadata

```shell
daytona registry get <host>
```

### daytona registry list

List project registries (metadata only)

```shell
daytona registry list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona registry set

Create or update a registry credential

Create or update a registry credential and print it (never its password). It reads the stored credential first to preserve omitted username, kind and description, so it needs read as well as write access. A new registry requires --username. The API requires a password on every set, including metadata-only updates, except for ecr_role; passwords cannot be read back or preserved by this endpoint.

```shell
daytona registry set <host> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--description` |  | `string` |  | registry description (set to an empty string to clear it) |
| `--kind` |  | `string` | `basic` | registry auth kind (basic, ghcr, gcr, ecr, ecr_role; ecr_role takes the IAM role ARN as --username and no password) |
| `--password` |  | `string` |  | registry password or token on the command line — visible via the process list and shell history; prefer --password-stdin |
| `--password-stdin` |  | `bool` |  | read the password from stdin |
| `--username` |  | `string` |  | registry username (required on create; omitted on update keeps the stored username) |

## daytona role

Organization roles: list the catalog, manage custom roles

```shell
daytona role
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona role create`](#daytona-role-create) | Create a custom role in the selected organization |
| [`daytona role delete`](#daytona-role-delete) | Delete a custom role of the selected organization |
| [`daytona role get`](#daytona-role-get) | Show one role of the selected organization |
| [`daytona role list`](#daytona-role-list) | List available roles |
| [`daytona role update`](#daytona-role-update) | Change a custom role of the selected organization |

### daytona role create

Create a custom role in the selected organization

--project-permission and --org-permission take the permissions the role grants (repeatable or comma-separated); a role needs at least one. Assign the role with `member update --role`, `invite create --role` or `service-account create --role`, by its id or name.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona role create [flags]
```

__Examples__

```shell
daytona role create --name "Sandbox operator" --project-permission read:sandboxes,write:sandboxes
daytona role create --name Auditor --org-permission read:audit --description "Reads the audit log"
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--description` |  | `string` |  | the role's purpose |
| `--name` |  | `string` |  | role name, unique in the organization ignoring case (required) |
| `--org-permission` |  | `strings` |  | organization permission the role grants (repeatable or comma-separated) |
| `--project-permission` |  | `strings` |  | project permission the role grants (repeatable or comma-separated) |

### daytona role delete

Delete a custom role of the selected organization

Delete a custom role, by id or name. The server refuses while a member, invitation or service account still holds the role.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona role delete <role>
```

__Examples__

```shell
daytona role delete "Sandbox operator" --yes
```

### daytona role get

Show one role of the selected organization

Show one role of the selected organization, built-in or custom, by id or name.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona role get <role>
```

__Examples__

```shell
daytona role get developer
daytona role get "Data Science"
```

### daytona role list

List available roles

List the built-in role catalog.
With --custom, list the selected organization's roles instead: the built-in roles, then the organization's custom roles, with each role's KIND. JSON and YAML then also carry max_custom_roles, the most custom roles the organization can define. --custom needs a `daytona login` session: an API key is refused before any request.

```shell
daytona role list [flags]
```

__Examples__

```shell
daytona role list
daytona role list --custom
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--custom` |  | `bool` |  | list the selected organization's roles, built-in and custom (needs a login session) |

### daytona role update

Change a custom role of the selected organization

Change a custom role, by id or name. Only the flags given change: --project-permission and --org-permission replace that whole set, and --clear-project-permissions / --clear-org-permissions empty it. Every member, invitation and service account holding the role gets the change; API keys that would keep a permission the role no longer grants are revoked.
--dry-run shows what the update would affect (members, service accounts and pending invitations holding the role, and the API keys it would revoke) without changing anything.

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona role update <role> [flags]
```

__Examples__

```shell
daytona role update "Sandbox operator" --project-permission read:sandboxes --dry-run
daytona role update "Sandbox operator" --name Operators --description "Runs sandboxes"
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--clear-org-permissions` |  | `bool` |  | remove every organization permission from the role |
| `--clear-project-permissions` |  | `bool` |  | remove every project permission from the role |
| `--description` |  | `string` |  | new role purpose |
| `--dry-run` |  | `bool` |  | show what the update would affect without changing the role |
| `--name` |  | `string` |  | new role name |
| `--org-permission` |  | `strings` |  | the complete new set of organization permissions (repeatable or comma-separated) |
| `--project-permission` |  | `strings` |  | the complete new set of project permissions (repeatable or comma-separated) |

## daytona secret

Project secrets: set, list, get, delete

```shell
daytona secret
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona secret delete`](#daytona-secret-delete) | Delete a project secret |
| [`daytona secret get`](#daytona-secret-get) | Show one project's secret metadata |
| [`daytona secret list`](#daytona-secret-list) | List project secrets (metadata only) |
| [`daytona secret set`](#daytona-secret-set) | Create or update a project secret |

### daytona secret delete

Delete a project secret

```shell
daytona secret delete <name>
```

### daytona secret get

Show one project's secret metadata

```shell
daytona secret get <name>
```

### daytona secret list

List project secrets (metadata only)

```shell
daytona secret list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona secret set

Create or update a project secret

Create or update a project secret and print it (never its value). The value is always required (--value, --from-file or --stdin) and is never returned by the API.
An existing secret is updated in place: the value is replaced, and the metadata options you do not pass (--allowed-domain, --description) keep their stored values. An existing secret with no allowed domains reaches no host, and the command warns until --allowed-domain sets them. A secret that does not exist yet is created, which also requires --allowed-domain.
Concurrent updates: two updates of an existing secret apply in turn, each changing only the fields it sends. A create fails with 412 SECRET_ALREADY_EXISTS if another caller created the secret first, or with 409 CONFLICT while another caller is creating it; run the command again to update it.

```shell
daytona secret set <name> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--allowed-domain` |  | `strings` |  | hosts where this secret's value may be sent (repeatable or comma-separated; no empty entries; required when creating; omitted keeps an existing secret's allowed domains), or '\*' to remove domain restrictions; '\*' lets the value reach any HTTPS host including one a compromised sandbox controls |
| `--description` |  | `string` |  | secret description (omitted keeps an existing secret's description; set to an empty string to clear it) |
| `--from-file` |  | `string` |  | read the secret value from a file; strips exactly one trailing newline (or CRLF) |
| `--stdin` |  | `bool` |  | read the secret value from stdin; strips exactly one trailing newline (or CRLF) |
| `--value` |  | `string` |  | secret value on the command line — visible to other local users via the process list and shell history; prefer --stdin or --from-file |

## daytona service-account

Service accounts: create, list, get, update, delete

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona service-account
```

__Commands__

| Command | Description |
| :------ | :---------- |
| [`daytona service-account create`](#daytona-service-account-create) | Create a service account |
| [`daytona service-account delete`](#daytona-service-account-delete) | Archive a service account and revoke its live keys |
| [`daytona service-account get`](#daytona-service-account-get) | Show one service account |
| [`daytona service-account list`](#daytona-service-account-list) | List service accounts in the selected organization |
| [`daytona service-account update`](#daytona-service-account-update) | Update a service account's name and/or roles |

### daytona service-account create

Create a service account

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona service-account create <name> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--role` |  | `strings` |  | role to grant: a built-in role slug, or a custom role's id or name (required, at least one; repeatable or comma-separated) |

### daytona service-account delete

Archive a service account and revoke its live keys

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona service-account delete <id>
```

### daytona service-account get

Show one service account

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona service-account get <id>
```

### daytona service-account list

List service accounts in the selected organization

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona service-account list [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--all` |  | `bool` |  | follow every page until exhausted |
| `--cursor` |  | `string` |  | opaque continuation token |
| `--limit` |  | `int` | `100` | max items to return, 1 to 200 |

### daytona service-account update

Update a service account's name and/or roles

Needs a `daytona login` session: an API key (--api-key, DAYTONA_API_KEY, or one saved with `daytona login --token`) is refused before any request.

```shell
daytona service-account update <id> [flags]
```

__Flags__

| Long | Short | Type | Default | Description |
| :--- | :---- | :--- | :------ | :---------- |
| `--name` |  | `string` |  | new service-account name |
| `--role` |  | `strings` |  | role to grant: a built-in role slug, or a custom role's id or name (repeatable or comma-separated); replaces the account's roles |
