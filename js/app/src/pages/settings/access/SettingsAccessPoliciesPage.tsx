import { useMemo, useState } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";

import { Card, DebouncedSearch, View } from "@phoenix/components";

import type { SettingsAccessPoliciesPageQuery } from "./__generated__/SettingsAccessPoliciesPageQuery.graphql";
import { AccessPoliciesTable } from "./AccessPoliciesTable";
import { NewAccessPolicyButton } from "./AccessPolicyEditorDrawer";

export function SettingsAccessPoliciesPage() {
  const [searchText, setSearchText] = useState("");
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
      <View
        paddingX="size-200"
        paddingY="size-150"
        borderBottomWidth="thin"
        borderBottomColor="default"
      >
        <DebouncedSearch
          aria-label="Search policies"
          placeholder="Search by name, person or role"
          onChange={setSearchText}
          defaultValue={searchText}
        />
      </View>
      <AccessPoliciesTable
        query={data}
        searchText={searchText}
        users={users}
        projectCount={data.projectCount}
      />
    </Card>
  );
}
