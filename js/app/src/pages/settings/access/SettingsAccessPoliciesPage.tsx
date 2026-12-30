import { useMemo } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";

import { Card } from "@phoenix/components";

import type { SettingsAccessPoliciesPageQuery } from "./__generated__/SettingsAccessPoliciesPageQuery.graphql";
import { AccessPoliciesTable } from "./AccessPoliciesTable";
import { NewAccessPolicyButton } from "./AccessPolicyEditorDrawer";

export function SettingsAccessPoliciesPage() {
  const data = useLazyLoadQuery<SettingsAccessPoliciesPageQuery>(
    graphql`
      query SettingsAccessPoliciesPageQuery {
        ...AccessPoliciesTable_accessPolicies
        users(first: 1000) {
          edges {
            node {
              id
              role {
                id
              }
            }
          }
        }
        projectCount
      }
    `,
    {},
    { fetchPolicy: "store-and-network" }
  );
  const users = useMemo(
    () =>
      data.users.edges.map(({ node }) => ({
        id: node.id,
        roleId: node.role.id,
      })),
    [data.users]
  );
  return (
    <Card title="Policies" extra={<NewAccessPolicyButton />}>
      <AccessPoliciesTable
        query={data}
        users={users}
        projectCount={data.projectCount}
      />
    </Card>
  );
}
