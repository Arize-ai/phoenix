

Every Daytona sandbox runs in a **region**: a geographic or logical grouping of compute infrastructure. When creating a sandbox, you can target a specific region. Shared GPU placement follows the [Earth region](#earth-region) rules below.

## Shared regions

Regions managed by Daytona and available to all organizations:

| **Region**    | **Target** |
| ------------- | ---------- |
| United States | **`us`**   |
| Europe        | **`eu`**   |

```java
import io.daytona.sdk.Daytona;
import io.daytona.sdk.DaytonaConfig;
import io.daytona.sdk.Sandbox;

public class App {
    public static void main(String[] args) {
        // Configure Daytona to use the US region
        DaytonaConfig config = new DaytonaConfig.Builder()
                .apiKey(System.getenv("DAYTONA_API_KEY"))
                .target("us")
                .build();

        try (Daytona daytona = new Daytona(config)) {
            // Create a sandbox in the US region
            Sandbox sandbox = daytona.create();
        }
    }
}
```

List regions managed by Daytona and available to all organizations:

**API:**

```bash
curl 'https://app.daytona.io/api/shared-regions' \
  --header 'Authorization: Bearer YOUR_API_KEY'
```

## Earth region

[GPU sandboxes](./sandboxes.md#gpu-sandboxes) and [GPU snapshots](./snapshots.md#gpu-snapshots) on shared regions belong to the **Earth** region: a global logical region that spans the shared GPU fleet. When creating a GPU sandbox without a target or with `earth`, Daytona selects a shared region with GPU quota. Explicit shared targets such as `us` and `eu` do not guarantee GPU placement in that geography.

Earth is not a physical region. It is not returned by the regions or shared regions endpoints, and it is a reserved region ID that cannot be assigned to a [custom region](#custom-regions). GPU sandboxes and snapshots on [dedicated](#dedicated-regions) and [custom](#custom-regions) regions keep their real region ID and remain targetable.

The earth region ID appears in:

- **`target`** of a GPU sandbox on a shared region
- **`regionIds`** of a GPU snapshot on a shared region
- **`regionUsage`** entries of the [usage overview](../platform/organizations.md#usage-overview): one **`earth`** entry per sandbox class aggregates the shared GPU quota and usage; shared region entries report no GPU quota
- [Available sandbox classes](../platform/organizations.md#list-available-sandbox-classes): one **`earth`** entry per sandbox class with **`gpuAvailable`** and **`allowedGpuTypes`**; shared region entries report **`gpuAvailable: false`**
- **Region quota of a GPU sandbox**: GPU quota fields aggregated under **`earth`**
- **`region.id`** attribute of the GPU [organization metrics](../platform/otel-collection.md#organization-metrics)
- **Error messages** that reference the region of a GPU workload

## Dedicated regions

Dedicated regions are managed by Daytona and provisioned exclusively for an organization. The infrastructure is not shared with other organizations, and Daytona operates it as a managed service.
> **Note:**
> Contact [sales@daytona.io](mailto:sales@daytona.io) to set up a dedicated region for your organization.

## Custom regions

Custom regions run on compute that your organization provides and manages. Attach your own machines through [bring your own compute (BYOC)](../platform/bring-your-own-compute.md) to control data locality, compliance, and infrastructure configuration, and scale capacity independently within each region.

Custom regions have no limits on concurrent resource usage: capacity is bounded only by the compute you attach.

## See Also
- [Python SDK - regions](../python-sdk/regions.md)
- [TypeScript SDK - regions](../typescript-sdk/regions.md)
