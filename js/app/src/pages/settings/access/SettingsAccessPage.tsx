import { graphql, useLazyLoadQuery } from "react-relay";

import { Card } from "@phoenix/components";

import type { SettingsAccessPageQuery } from "./__generated__/SettingsAccessPageQuery.graphql";
import { AccessPoliciesTable } from "./AccessPoliciesTable";
import { NewAccessPolicyButton } from "./NewAccessPolicyDialog";

export function SettingsAccessPage() {
  const data = useLazyLoadQuery<SettingsAccessPageQuery>(
    graphql`
      query SettingsAccessPageQuery {
        ...AccessPoliciesTable_accessPolicies
      }
    `,
    {},
    { fetchPolicy: "store-and-network" }
  );
  return (
    <Card title="Access Policies" extra={<NewAccessPolicyButton />}>
      <AccessPoliciesTable query={data} />
    </Card>
  );
}
