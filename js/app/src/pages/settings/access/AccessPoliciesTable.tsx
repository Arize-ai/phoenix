import { flexRender, useTable } from "@tanstack/react-table";
import { useMemo } from "react";
import { graphql, readInlineData, usePaginationFragment } from "react-relay";

import { Flex, Text } from "@phoenix/components";
import { ProjectToken } from "@phoenix/components/project";
import { tableCSS } from "@phoenix/components/table/styles";
import { TableEmpty } from "@phoenix/components/table/TableEmpty";
import {
  appTableFeatures,
  type ColumnDef,
} from "@phoenix/components/table/tableFeatures";
import { normalizeUserRole } from "@phoenix/constants";
import { assertUnreachable } from "@phoenix/typeUtils";

import type { AccessPoliciesTable_accessPolicies$key } from "./__generated__/AccessPoliciesTable_accessPolicies.graphql";
import type {
  AccessPoliciesTable_accessPolicy$data,
  AccessPoliciesTable_accessPolicy$key,
} from "./__generated__/AccessPoliciesTable_accessPolicy.graphql";
import type { AccessPoliciesTableAccessPoliciesQuery } from "./__generated__/AccessPoliciesTableAccessPoliciesQuery.graphql";

export const ACCESS_POLICIES_CONNECTION_KEY =
  "AccessPoliciesTable_accessPolicies";

const ACCESS_POLICY_FRAGMENT = graphql`
  fragment AccessPoliciesTable_accessPolicy on AccessPolicy @inline {
    id
    name
    description
    subject {
      __typename
      ... on User {
        username
      }
      ... on UserRole {
        name
      }
      ... on UserGroup {
        groupKey
        displayName
      }
    }
    permissionSet {
      name
    }
    project {
      id
      name
      gradientStartColor
      gradientEndColor
    }
    conditions {
      resourceAttributeKey
    }
  }
`;

type AccessPolicyRow = AccessPoliciesTable_accessPolicy$data;

function getSubjectLabel(subject: AccessPolicyRow["subject"]): string {
  if (subject == null) {
    return "Everyone";
  }
  switch (subject.__typename) {
    case "User":
      return subject.username;
    case "UserRole":
      return `Role: ${normalizeUserRole(subject.name)}`;
    case "UserGroup":
      return `Group: ${subject.displayName ?? subject.groupKey}`;
    case "%other":
      return "Unknown";
    default:
      return assertUnreachable(subject);
  }
}

function ResourcesCell({ policy }: { policy: AccessPolicyRow }) {
  const numConditions = policy.conditions.length;
  return (
    <Flex direction="row" gap="size-100" alignItems="center" wrap>
      {policy.project ? (
        <ProjectToken
          name={policy.project.name}
          gradientStartColor={policy.project.gradientStartColor}
          gradientEndColor={policy.project.gradientEndColor}
        />
      ) : (
        <Text>All projects</Text>
      )}
      {numConditions > 0 && (
        <Text size="S" color="text-700">
          {numConditions === 1
            ? "with 1 condition"
            : `with ${numConditions} conditions`}
        </Text>
      )}
    </Flex>
  );
}

const COLUMNS: ColumnDef<AccessPolicyRow>[] = [
  {
    header: "Name",
    accessorKey: "name",
    cell: ({ row }) =>
      row.original.name ?? (
        <Text color="text-700" fontStyle="italic">
          Unnamed policy
        </Text>
      ),
  },
  {
    header: "Who",
    id: "subject",
    cell: ({ row }) => getSubjectLabel(row.original.subject),
  },
  {
    header: "Access",
    id: "permissionSet",
    cell: ({ row }) => row.original.permissionSet.name,
  },
  {
    header: "Resources",
    id: "resources",
    cell: ({ row }) => <ResourcesCell policy={row.original} />,
  },
  {
    header: "Description",
    accessorKey: "description",
    cell: ({ row }) => row.original.description ?? "",
  },
];

export function AccessPoliciesTable({
  query,
}: {
  query: AccessPoliciesTable_accessPolicies$key;
}) {
  const { data } = usePaginationFragment<
    AccessPoliciesTableAccessPoliciesQuery,
    AccessPoliciesTable_accessPolicies$key
  >(
    graphql`
      fragment AccessPoliciesTable_accessPolicies on Query
      @refetchable(queryName: "AccessPoliciesTableAccessPoliciesQuery")
      @argumentDefinitions(
        after: { type: "String", defaultValue: null }
        first: { type: "Int", defaultValue: 1000 }
      ) {
        accessPolicies(first: $first, after: $after)
          @connection(key: "AccessPoliciesTable_accessPolicies") {
          edges {
            node {
              ...AccessPoliciesTable_accessPolicy
            }
          }
        }
      }
    `,
    query
  );

  const tableData = useMemo(
    () =>
      data.accessPolicies.edges.map((edge) =>
        readInlineData<AccessPoliciesTable_accessPolicy$key>(
          ACCESS_POLICY_FRAGMENT,
          edge.node
        )
      ),
    [data]
  );

  const table = useTable({
    features: appTableFeatures,
    columns: COLUMNS,
    data: tableData,
    getRowId: (row) => row.id,
  });
  const rows = table.getRowModel().rows;

  return (
    <table css={tableCSS}>
      <thead>
        {table.getHeaderGroups().map((headerGroup) => (
          <tr key={headerGroup.id}>
            {headerGroup.headers.map((header) => (
              <th colSpan={header.colSpan} key={header.id}>
                {header.isPlaceholder
                  ? null
                  : flexRender(
                      header.column.columnDef.header,
                      header.getContext()
                    )}
              </th>
            ))}
          </tr>
        ))}
      </thead>
      {rows.length === 0 ? (
        <TableEmpty />
      ) : (
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              {row.getVisibleCells().map((cell) => (
                <td key={cell.id}>
                  {flexRender(cell.column.columnDef.cell, cell.getContext())}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      )}
    </table>
  );
}
