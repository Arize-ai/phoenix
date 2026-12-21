# SSO

Configure single sign-on and directory sync for your organization through the Admin Portal.

SSO (single sign-on) is the sign-in of the members of an organization through the identity provider of their company. It lets the company decide in one place who can sign in to the organization, and directory sync (SCIM) keeps the members in step with its directory.

Daytona represents each identity provider connected to an organization as an SSO connection, tied to the email domains whose members it signs in. The single sign-on and directory sync configuration belongs to the organization as a whole, not to one of its projects.

Use SSO to sign in the members of an organization with their company accounts, and directory sync to add and remove members as the directory changes. Set up both in the Admin Portal, which opens from the SSO page of the dashboard.

| **Field**           | **Description**                                         |
| ------------------- | ------------------------------------------------------- |
| **Name**            | The connection name.                                    |
| **Connection type** | The connection protocol and provider type.              |
| **Status**          | The connection status.                                  |
| **Email domains**   | The email domains the connection signs in.              |
| **Updated at**      | When the connection was last updated.                   |

> **Plan required:**
>
> SSO is available on the Enterprise plan for collaborative organizations. A personal organization cannot use SSO.

## Configure SSO and directory sync

Configure SSO and directory sync to connect an organization to the identity provider and the directory of its company. An identity provider confirms who a user is, and a directory holds the users and groups that may sign in.

1. Go to [Daytona SSO ↗](https://app.daytona.com/dashboard/sso)
2. Click **Configure SSO** or **Configure Directory Sync (SCIM)**
3. Complete the setup in the Admin Portal

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/sso/setup-links' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN' \
  --data '{ "intent": "sso" }'
```

| **Field** | **Description** |
| --- | --- |
| `intent` | Sets the setup area that the Admin Portal opens.<br />**Required**<br />**Value:** `sso` for single sign-on or `dsync` for directory sync |

> **Notes:**
>
> - **Limits:** The setup link expires five minutes after it is created.
> - **Effects:** The Admin Portal returns you to the SSO page of the dashboard when you finish the setup.

## List SSO connections

List SSO connections to see the identity providers connected to an organization. An SSO connection links an organization to one identity provider, which signs in its members.

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/sso/connections?limit=100' \
  --header 'Authorization: Bearer YOUR_OIDC_TOKEN'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page.<br />**Format:** the next_cursor of the previous page |
| `limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `200` |

> **Notes:**
>
> - **Effects:** The response holds no connections until the setup in the Admin Portal is complete.

## Permissions

SSO requests require a signed-in user token and do not accept [API keys](../python-sdk/api-keys.md). SSO configuration is governed by two organization permissions, which you can grant through an [organization role](../python-sdk/organizations.md#roles):

| **Permission**  | **Grants**                                |
| --------------- | ----------------------------------------- |
| **`read:sso`**  | List SSO connections                      |
| **`write:sso`** | Create SSO and directory sync setup links |
