import { useMemo } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";

import { Card, ContextualHelp, Text } from "@phoenix/components";

import type { SettingsAccessPoliciesPageQuery } from "./__generated__/SettingsAccessPoliciesPageQuery.graphql";
import { AccessPoliciesTable } from "./AccessPoliciesTable";
import { NewAccessPolicyButton } from "./AccessPolicyEditorDrawer";

function PoliciesHelp() {
  return (
    <ContextualHelp
      variant="info"
      triggerAriaLabel="Learn more about policies"
      onPress={() =>
        window.alert("TODO: implement the access policies documentation.")
      }
    >
      <Text size="S">
        Define policies for who can view, edit, or manage access to projects,
        datasets, and other resources
      </Text>
    </ContextualHelp>
  );
}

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
    <Card
      title="Policies"
      titleExtra={<PoliciesHelp />}
      extra={<NewAccessPolicyButton />}
    >
      <AccessPoliciesTable
        query={data}
        users={users}
        projectCount={data.projectCount}
      />
    </Card>
  );
}
