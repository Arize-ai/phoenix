# Bring Your Own Compute (Go SDK)

Run sandboxes on machines in your own cloud account or data center.

Bring your own compute (BYOC) is the running of sandboxes on machines that an organization owns, in its own cloud account or data center. It keeps sandboxes, their data, and their network traffic on infrastructure that the organization controls.

Daytona runs the sandboxes of a BYOC region as Firecracker microVMs on the Kubernetes nodes of the organization. A BYOC region belongs to one organization and sits inside a parent region.

Use BYOC when data or network rules require sandboxes to run on your own hardware. To run sandboxes in a chosen location on shared hosts instead, pick one of the [regions](./regions.md). BYOC needs the Enterprise [plan](../platform/billing.md#get-the-plan).

## Contents

- [Use cases](#use-cases)
- [Create a region](#create-a-region)
- [Create a registration token](#create-a-registration-token)
- [Region proxy](#region-proxy)
- [Install hosts](#install-hosts)
- [Create sandboxes in a region](#create-sandboxes-in-a-region)
- [Cordon a host](#cordon-a-host)
- [Operations](#operations)
- [Permissions](#permissions)

## Use cases

BYOC fits workloads whose sandboxes must run on machines and networks that the organization runs itself, not on shared hosts of the platform.

- **Data residency.** Sandboxes, their files, and their processes stay on hosts in a cluster the organization runs. A sandbox is placed in the region only when its create request names it.

- **Private network traffic.** The region proxy runs in the cluster of the organization, so toolbox and preview traffic to the sandboxes stays in its network. Sandbox addresses come from a private IPv4 range that the organization chooses at create.

- **Own hardware.** Sandboxes run on nodes that the organization picks: bare-metal machines, or virtual machines with nested virtualization. A host that needs maintenance is cordoned, so its sandboxes keep running and new sandboxes go to the other hosts.

## Create a region

Create a region to add a location whose sandboxes run on the hosts of an organization. A region is a named area in which sandboxes are placed, and it groups the hosts that run them.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click **Create Region**
3. Enter the name
4. Select the parent region
5. Click **Create Region**

**CLI:**

```bash
daytona org region create \
  --name on-prem-frankfurt \
  --parent PARENT_REGION_ID \
  --sandbox-cidr 172.20.0.0/16 \
  --subnet-prefix-length 24
```

| **Flag** | **Description** |
| --- | --- |
| `--name` | Sets the display name of the region.<br />**Required**<br />**Format:** 1 to 100 characters, with no control characters |
| `--parent` | Sets the parent region.<br />**Required**<br />**Format:** an ID from the parent regions of the organization |
| `--sandbox-cidr` | Sets the private IPv4 range that sandbox addresses come from.<br />**Default:** `10.213.0.0/16`<br />**Format:** an IPv4 CIDR block inside 10.0.0.0/8, 172.16.0.0/12, or 192.168.0.0/16, with a prefix length from 12 to 20 and no host bits |
| `--subnet-prefix-length` | Sets the prefix length of the subnet of each host.<br />**Default:** `24`<br />**Minimum:** `22`<br />**Maximum:** `28`<br />**Format:** longer than the prefix length of --sandbox-cidr |

**API:**

```bash
# Parent regions that the organization may create a region under
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/parent-regions' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'

# Create the region; the response holds its generated ID
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY' \
  --data '{
  "name": "on-prem-frankfurt",
  "parent_region_id": "PARENT_REGION_ID",
  "sandbox_cidr": "172.20.0.0/16",
  "subnet_prefix_length": 24
}'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the display name of the region.<br />**Required**<br />**Format:** 1 to 100 characters, with no control characters |
| `parent_region_id` | Sets the parent region.<br />**Required**<br />**Format:** an ID from the parent regions of the organization |
| `sandbox_cidr` | Sets the private IPv4 range that sandbox addresses come from.<br />**Default:** `"10.213.0.0/16"`<br />**Format:** an IPv4 CIDR block inside 10.0.0.0/8, 172.16.0.0/12, or 192.168.0.0/16, with a prefix length from 12 to 20 and no host bits |
| `subnet_prefix_length` | Sets the prefix length of the subnet of each host.<br />**Default:** `24`<br />**Minimum:** `22`<br />**Maximum:** `28`<br />**Format:** longer than the prefix length of sandbox_cidr |

## Create a registration token

Create a registration token to let hosts join a region. A registration token is a shared secret that a machine presents once to join a group and receive credentials of its own.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Tokens** tab
4. Click **Create Token** in **Registration tokens**
5. Enter the name
6. Click **Create**
7. Copy the token

**CLI:**

```bash
daytona org region registration-token create {regionId} \
  --name cluster-1 \
  --expires-in 24h \
  --max-uses 10
```

| **Flag** | **Description** |
| --- | --- |
| `--name` | Sets the display name of the token.<br />**Required**<br />**Format:** 1 to 100 characters, with no control characters |
| `--expires-in` | Sets the time until the token expires.<br />**Default:** `168h`<br />**Minimum:** `5m`<br />**Maximum:** `720h`<br />**Format:** a Go duration in whole seconds |
| `--max-uses` | Sets the number of hosts that the token may enroll.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `1000` |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/registration-tokens' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY' \
  --data '{
  "name": "cluster-1",
  "expires_in_seconds": 86400,
  "max_uses": 10
}'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the display name of the token.<br />**Required**<br />**Format:** 1 to 100 characters, with no control characters |
| `expires_in_seconds` | Sets the seconds until the token expires.<br />**Default:** `604800`<br />**Minimum:** `300`<br />**Maximum:** `2592000` |
| `max_uses` | Sets the number of hosts that the token may enroll.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `1000` |

## Region proxy

A region proxy is a proxy server that receives requests addressed to the sandboxes of one region and forwards them to the hosts that run them. It is the single entry point of the region, the one server that clients connect to in place of the hosts.

### Create a proxy token

Create a proxy token to give the region proxy its own credential. A token is a secret string that a program presents to prove its identity on each request.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Tokens** tab
4. Click **Create Token** in **Proxy tokens**
5. Enter the name
6. Click **Create**
7. Copy the token

**CLI:**

```bash
daytona org region proxy-token create {regionId} \
  --name region-proxy \
  --no-expiry
```

| **Flag** | **Description** |
| --- | --- |
| `--expires` | Sets when the token expires.<br />**Format:** a Go duration in whole seconds, counted from now, or an RFC 3339 time in the future |
| `--name` | Sets the display name of the token.<br />**Format:** 1 to 100 characters, with no control characters |
| `--no-expiry` | Makes the token never expire. |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/proxy-tokens' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY' \
  --data '{
  "name": "region-proxy",
  "no_expiry": true
}'
```

| **Field** | **Description** |
| --- | --- |
| `expires_at` | Sets when the token expires.<br />**Format:** an RFC 3339 time in the future |
| `name` | Sets the display name of the token.<br />**Format:** 1 to 100 characters, with no control characters |
| `no_expiry` | Makes the token never expire. |

### Rotate a proxy token

Rotate a proxy token to replace it without cutting off the region proxy. Rotation issues a successor credential and retires the old one, so a leaked or aging secret stops working.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Tokens** tab
4. Open the actions of the token in **Proxy tokens**
5. Click **Rotate**
6. Select the **Current token** overlap
7. Click **Rotate**
8. Copy the new token

**CLI:**

```bash
daytona org region proxy-token rotate {regionId} {proxyTokenId} \
  --overlap 15m \
  --no-expiry
```

| **Flag** | **Description** |
| --- | --- |
| `--expires` | Sets when the new token expires.<br />**Format:** a Go duration in whole seconds, counted from now, or an RFC 3339 time in the future |
| `--name` | Sets the display name of the new token.<br />**Format:** 1 to 100 characters, with no control characters |
| `--no-expiry` | Makes the new token never expire. |
| `--overlap` | Sets the time that the replaced token keeps working.<br />**Default:** `0s`<br />**Minimum:** `0s`<br />**Maximum:** `24h`<br />**Format:** a Go duration in whole seconds |
| `-y`, `--yes` | Skips the confirmation prompt of a rotation without an overlap. |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/proxy-tokens/{proxyTokenId}/rotation' \
  --request POST \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY' \
  --data '{
  "overlap_seconds": 900,
  "no_expiry": true
}'
```

| **Field** | **Description** |
| --- | --- |
| `expires_at` | Sets when the new token expires.<br />**Format:** an RFC 3339 time in the future |
| `name` | Sets the display name of the new token.<br />**Format:** 1 to 100 characters, with no control characters |
| `no_expiry` | Makes the new token never expire. |
| `overlap_seconds` | Sets the seconds that the replaced token keeps working.<br />**Default:** `0`<br />**Minimum:** `0`<br />**Maximum:** `86400` |

### Set the proxy addresses

Set the proxy addresses to route toolbox and preview URLs of a region to its proxy. A preview domain is the base domain under which each exposed port of a sandbox gets an address.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Details** tab
4. Enter the **Proxy URL**
5. Enter the **Preview domain**
6. Click **Save**

**CLI:**

```bash
daytona org region update {regionId} \
  --toolbox-proxy-url https://proxy.example.com/toolbox \
  --preview-domain preview.example.com
```

| **Flag** | **Description** |
| --- | --- |
| `--clear-preview-domain` | Removes the preview domain of the region. |
| `--clear-toolbox-proxy-url` | Removes the toolbox proxy URL of the region. |
| `--preview-domain` | Sets the base domain of the preview URLs of the region.<br />**Format:** a lowercase DNS name of at least two labels that is not a public suffix |
| `--toolbox-proxy-url` | Sets the base URL of the toolbox of the region proxy, at its /toolbox path.<br />**Format:** an https URL with a host and no credentials, query, or fragment |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY' \
  --data '{
  "toolbox_proxy_url": "https://proxy.example.com/toolbox",
  "preview_domain": "preview.example.com"
}'
```

| **Field** | **Description** |
| --- | --- |
| `preview_domain` | Sets the base domain of the preview URLs of the region.<br />**Format:** a lowercase DNS name of at least two labels that is not a public suffix<br />**Value:** `null` to clear |
| `toolbox_proxy_url` | Sets the base URL of the toolbox of the region proxy, at its /toolbox path.<br />**Format:** an https URL with a host and no credentials, query, or fragment<br />**Value:** `null` to clear |

## Install hosts

Install hosts to add the machines that run the sandboxes of a region. An install puts the host software on each node of a cluster and connects the node to the platform.

| **Requirement**      | **Description**                                                                                                    |
| -------------------- | ------------------------------------------------------------------------------------------------------------------ |
| **KVM nodes**        | amd64 nodes on bare metal or with nested virtualization, labelled `byoc.daytona.com/kvm=true`.                      |
| **Node tools**       | The nftables and conntrack tools on the node image.                                                                |
| **Privileged pods**  | Pod Security admission that allows privileged pods with host networking and the host PID namespace in the install namespace. |
| **Proxy node pool**  | A node pool of its own for the region proxy.                                                                       |
| **Outbound traffic** | TLS to the bus_url, and HTTPS to the api_url and the usage_reporting_url, of the installation values of the region. |
| **Local tools**      | kubectl, and Helm 3.8 or later.                                                                                    |

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Install** tab
4. Select **Helm**
5. Copy the commands
6. Run the commands against the cluster

**CLI:**

```bash
# The chart, its version, the images, and the addresses that the hosts connect to
daytona org region installation {regionId}

# The tokens from creating a registration token and a proxy token
export DAYTONA_REGISTRATION_TOKEN='YOUR_REGISTRATION_TOKEN'
export DAYTONA_REGION_PROXY_TOKEN='YOUR_PROXY_TOKEN'

kubectl create namespace daytona-byoc
kubectl label namespace daytona-byoc pod-security.kubernetes.io/enforce=privileged
kubectl -n daytona-byoc create secret generic daytona-byoc-tokens \
  --from-literal=DAYTONA_REGISTRATION_TOKEN="$DAYTONA_REGISTRATION_TOKEN" \
  --from-literal=DAYTONA_REGION_PROXY_TOKEN="$DAYTONA_REGION_PROXY_TOKEN"

# The values in capitals come from the installation values of the region
helm upgrade --install daytona-byoc CHART \
  --version CHART_VERSION \
  --namespace daytona-byoc \
  --set region={regionId} \
  --set image.repository=INSTALLER_IMAGE_REPOSITORY \
  --set-string image.tag=INSTALLER_IMAGE_TAG \
  --set proxy.image.repository=PROXY_IMAGE_REPOSITORY \
  --set-string proxy.image.tag=PROXY_IMAGE_TAG \
  --set enrollment.apiUrl=API_URL \
  --set enrollment.tokenSecret.name=daytona-byoc-tokens \
  --set enrollment.tokenSecret.key=DAYTONA_REGISTRATION_TOKEN \
  --set proxy.tokenSecret.name=daytona-byoc-tokens \
  --set proxy.tokenSecret.key=DAYTONA_REGION_PROXY_TOKEN \
  --set proxy.enabled=true \
  --set-json 'proxy.sourceCIDRs=["PROXY_NODE_SUBNET"]' \
  --set-json 'proxy.runnerProxyAllowedCIDRs=["HOST_NODE_SUBNET"]' \
  --set runnerProxy.enabled=true
```

| **Flag** | **Description** |
| --- | --- |
| `image.tag` | Sets the tag of the installer image.<br />**Required**<br />**Format:** the installer_image of the installation values, after its last colon |
| `region` | Sets the region that the hosts enroll in.<br />**Required**<br />**Format:** a BYOC region ID |
| `enrollment.apiUrl` | Sets the API that the hosts enroll with.<br />**Required**<br />**Format:** the api_url of the installation values |
| `enrollment.tokenSecret.name` | Sets the Kubernetes Secret that holds the registration token.<br />**Required** |
| `proxy.image.tag` | Sets the tag of the region proxy image.<br />**Required**<br />**Format:** the proxy_image of the installation values, after its last colon |
| `proxy.tokenSecret.name` | Sets the Kubernetes Secret that holds the proxy token.<br />**Required** |
| `proxy.sourceCIDRs` | Sets the node subnets of the node pool that runs the region proxy.<br />**Required**<br />**Format:** a JSON list of IPv4 CIDR blocks |
| `proxy.runnerProxyAllowedCIDRs` | Sets the node subnets of the KVM nodes that the region proxy connects to.<br />**Required**<br />**Format:** a JSON list of IPv4 CIDR blocks |
| `enrollment.tokenSecret.key` | Sets the key of the registration token in the Secret.<br />**Default:** `RLP_REGISTRATION_TOKEN` |
| `image.repository` | Sets the repository of the installer image.<br />**Default:** `ghcr.io/daytona/v2/byoc-runner-installer`<br />**Format:** the installer_image of the installation values, before its last colon |
| `proxy.enabled` | Runs the region proxy in the cluster.<br />**Default:** `false` |
| `proxy.image.repository` | Sets the repository of the region proxy image.<br />**Default:** `ghcr.io/daytona/v2/byoc-proxy`<br />**Format:** the proxy_image of the installation values, before its last colon |
| `proxy.tokenSecret.key` | Sets the key of the proxy token in the Secret.<br />**Default:** `RLP_REGION_PROXY_TOKEN` |
| `runnerProxy.enabled` | Runs a tunnel endpoint on each KVM node for the region proxy.<br />**Default:** `false` |
| `--version` | Sets the chart version.<br />**Format:** the chart_version of the installation values |

**API:**

```bash
# The chart, its version, the images, and the addresses that the hosts connect to
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/installation' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

## Create sandboxes in a region

Create sandboxes in a BYOC region to run them on the hosts of that region. Placement is the choice of the host that a new sandbox starts and runs on.

1. Go to [Daytona Sandboxes ↗](https://app.daytona.com/dashboard/sandboxes)
2. Click **Create**
3. Select the region in **Region**
4. Click **Create Sandbox**

**main.go:**

```go
package main

import (
	"context"
	"log"

	"go.daytona.com/sdk/v2"
)

func main() {
	ctx := context.Background()
	client, err := daytona.New()
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close()

	_, err = client.Create(ctx, "", &daytona.CreateOptions{Region: "{regionId}"})
	if err != nil {
		log.Fatal(err)
	}
}
```

| **Parameter** | **Description** |
| --- | --- |
| `Region` | Sets the region.<br />**Format:** a BYOC region ID |

## Cordon a host

Cordon a host to stop the placement of new sandboxes on it. A cordon marks a machine as closed to new work while the work already on it keeps running.

1. Go to [Daytona Runners ↗](https://app.daytona.com/dashboard/runners)
2. Open the actions of the host
3. Click **Cordon**

**CLI:**

```bash
# Cordon
daytona org region runner cordon {regionId} {runnerId}

# Uncordon
daytona org region runner uncordon {regionId} {runnerId}
```

**API:**

```bash
# Cordon
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/runners/{runnerId}/cordon' \
  --request POST \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'

# Uncordon
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/runners/{runnerId}/uncordon' \
  --request POST \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

## Operations

Operations act on resources that already exist, after they were created. They change the settings of a resource or remove it when it is no longer needed.

### List regions

List regions to see the BYOC regions of an organization. A paginated list returns a large collection in pages, and each page continues where the previous one ended.

**CLI:**

```bash
daytona org region list --limit 20
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |
| `--cursor` | Continues from a previous page. |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `100` |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions?limit=20' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the number of items per page.<br />**Default:** `50`<br />**Minimum:** `1`<br />**Maximum:** `100` |

##### Iterate over all regions

Iterate over all regions to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

**CLI:**

```bash
daytona org region list --all
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |

**API:**

```bash
# Repeat with the next_cursor of each response until it is null
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions?cursor={next_cursor}' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |

### Get a region

Get a region to read its settings and its current state by ID. A get reads one resource by its identifier and changes nothing about it on the server.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Details** tab

**CLI:**

```bash
daytona org region get {regionId}
```

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

### Rename a region

Rename a region to change the name that people see when they choose it. A rename changes a display label and keeps the identifier that requests use.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Details** tab
4. Enter the **Name**
5. Click **Save**

**CLI:**

```bash
daytona org region update {regionId} --name on-prem-berlin
```

| **Flag** | **Description** |
| --- | --- |
| `--name` | Sets the display name of the region.<br />**Format:** 1 to 100 characters, with no control characters |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}' \
  --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY' \
  --data '{ "name": "on-prem-berlin" }'
```

| **Field** | **Description** |
| --- | --- |
| `name` | Sets the display name of the region.<br />**Format:** 1 to 100 characters, with no control characters |

### Delete a region

Delete a region to remove it from the organization when it no longer runs sandboxes. Deletion removes a resource permanently, together with the data stored only in it.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Details** tab
4. Click **Delete Region**
5. Click **Delete**

**CLI:**

```bash
daytona org region delete {regionId} --yes
```

| **Flag** | **Description** |
| --- | --- |
| `-y`, `--yes` | Skips the confirmation prompt. |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

### List registration tokens

List registration tokens to see which tokens can still enroll hosts in a region. A list of credentials shows each one by its metadata, never by its secret.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Tokens** tab

**CLI:**

```bash
daytona org region registration-token list {regionId} --limit 20
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |
| `--cursor` | Continues from a previous page. |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `100` |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/registration-tokens?limit=20' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the number of items per page.<br />**Default:** `50`<br />**Minimum:** `1`<br />**Maximum:** `100` |

##### Iterate over all registration tokens

Iterate over all registration tokens to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

**CLI:**

```bash
daytona org region registration-token list {regionId} --all
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |

**API:**

```bash
# Repeat with the next_cursor of each response until it is null
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/registration-tokens?cursor={next_cursor}' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |

### Revoke a registration token

Revoke a registration token to stop new hosts from joining a region with it. Revocation ends the validity of a credential before it would expire on its own.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Tokens** tab
4. Click **Revoke** on the token in **Registration tokens**

**CLI:**

```bash
daytona org region registration-token delete {regionId} {registrationTokenId} --yes
```

| **Flag** | **Description** |
| --- | --- |
| `-y`, `--yes` | Skips the confirmation prompt. |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/registration-tokens/{registrationTokenId}' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

### List proxy tokens

List proxy tokens to see the credentials that the region proxy of a region uses. A list of credentials shows each one by its metadata, never by its secret.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Tokens** tab

**CLI:**

```bash
daytona org region proxy-token list {regionId} --limit 20
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |
| `--cursor` | Continues from a previous page. |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `100` |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/proxy-tokens?limit=20' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the number of items per page.<br />**Default:** `50`<br />**Minimum:** `1`<br />**Maximum:** `100` |

##### Iterate over all proxy tokens

Iterate over all proxy tokens to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

**CLI:**

```bash
daytona org region proxy-token list {regionId} --all
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |

**API:**

```bash
# Repeat with the next_cursor of each response until it is null
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/proxy-tokens?cursor={next_cursor}' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |

### Revoke a proxy token

Revoke a proxy token to stop the region proxy from authenticating with it. Revocation ends the validity of a credential before it would expire on its own.

1. Go to [Daytona Regions ↗](https://app.daytona.com/dashboard/regions)
2. Click the region
3. Open the **Tokens** tab
4. Open the actions of the token in **Proxy tokens**
5. Click **Revoke**

**CLI:**

```bash
daytona org region proxy-token delete {regionId} {proxyTokenId} --yes
```

| **Flag** | **Description** |
| --- | --- |
| `-y`, `--yes` | Skips the confirmation prompt. |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/proxy-tokens/{proxyTokenId}' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

### List hosts

List hosts to see the machines that run the sandboxes of a region. A paginated list returns a large collection in pages, and each page continues where the previous one ended.

| **State**    | **Description**                                                                   |
| ------------ | --------------------------------------------------------------------------------- |
| **Online**   | The host is connected to the platform.                                            |
| **Offline**  | The host is not connected, or has not connected since it enrolled.                |
| **Lost**     | The host has been out of contact long enough that the platform treats it as gone. |
| **Active**   | The host takes new sandboxes.                                                     |
| **Cordoned** | The host keeps its sandboxes running and takes no new ones.                       |

**CLI:**

```bash
daytona org region runner list {regionId} --limit 20
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |
| `--cursor` | Continues from a previous page. |
| `--limit` | Sets the page size.<br />**Default:** `100`<br />**Minimum:** `1`<br />**Maximum:** `100` |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/runners?limit=20' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |
| `limit` | Sets the number of items per page.<br />**Default:** `50`<br />**Minimum:** `1`<br />**Maximum:** `100` |

##### Iterate over all hosts

Iterate over all hosts to read every page of the list in one pass. Iteration over a paginated list reads one page after another until no page remains.

**CLI:**

```bash
daytona org region runner list {regionId} --all
```

| **Flag** | **Description** |
| --- | --- |
| `--all` | Follows every page until the list is exhausted. |

**API:**

```bash
# Repeat with the next_cursor of each response until it is null
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/runners?cursor={next_cursor}' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

| **Field** | **Description** |
| --- | --- |
| `cursor` | Continues from a previous page. |

### Get a host

Get a host to read its current status and its number of sandboxes by ID. A get reads one resource by its identifier and changes nothing on the server.

**CLI:**

```bash
daytona org region runner get {regionId} {runnerId}
```

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/runners/{runnerId}' \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

### Remove a host

Remove a host to take a machine out of a region for good. Removal revokes the credentials of the machine, so it can no longer connect to the platform.

1. Go to [Daytona Runners ↗](https://app.daytona.com/dashboard/runners)
2. Open the actions of the host
3. Click **Remove**

**CLI:**

```bash
daytona org region runner delete {regionId} {runnerId} --yes
```

| **Flag** | **Description** |
| --- | --- |
| `-y`, `--yes` | Skips the confirmation prompt. |

**API:**

```bash
curl 'https://api.daytona.com/orgs/ORGANIZATION_ID/regions/{regionId}/runners/{runnerId}' \
  --request DELETE \
  --header 'Authorization: Bearer YOUR_ORG_API_KEY'
```

## Permissions

BYOC regions, their tokens, and hosts are scoped to an organization. Six organization permissions govern them, which you grant to an [organization role](./organizations.md#roles) or an [organization API key](./api-keys.md#organization-api-keys).

Creating a sandbox in a BYOC region requires the permission to write sandboxes in its project. The [audit logs](./audit-logs.md) record region creates, updates, and deletes, token creates, rotations, and revocations, and host cordons, uncordons, and removals.

| **Permission**         | **Grants**                                                                                    |
| ---------------------- | --------------------------------------------------------------------------------------------- |
| **`read:regions`**     | List and get regions, their parent regions, their installation values, and their tokens       |
| **`write:regions`**    | Create and rename regions, set their proxy addresses, and create and rotate proxy tokens      |
| **`delete:regions`**   | Delete regions and revoke proxy tokens                                                        |
| **`read:runners`**     | List and get hosts                                                                            |
| **`write:runners`**    | Create registration tokens, and cordon and uncordon hosts                                     |
| **`delete:runners`**   | Revoke registration tokens and remove hosts                                                   |
