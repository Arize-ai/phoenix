import { useMemo, useState } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";

import { Card, DebouncedSearch, Flex, Text, View } from "@phoenix/components";

import type { SettingsAccessPageQuery } from "./__generated__/SettingsAccessPageQuery.graphql";
import { AccessPoliciesTable } from "./AccessPoliciesTable";
import { NewAccessPolicyButton } from "./AccessPolicyEditorDrawer";

export function SettingsAccessPage() {
  const [searchText, setSearchText] = useState("");
  const data = useLazyLoadQuery<SettingsAccessPageQuery>(
    graphql`
      query SettingsAccessPageQuery {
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
        <Flex direction="column" gap="size-150">
          <Text size="S" color="text-700">
            Each policy lets someone view, edit or manage a set of projects.
            Policies only add access. If no policy matches, the project is
            hidden.
          </Text>
          <DebouncedSearch
            aria-label="Search policies"
            placeholder="Search by name, person or role"
            onChange={setSearchText}
            defaultValue={searchText}
          />
        </Flex>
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
