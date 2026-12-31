import { css } from "@emotion/react";
import { flexRender, useTable } from "@tanstack/react-table";
import { useMemo } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";

import { Card, Text } from "@phoenix/components";
import { tableCSS } from "@phoenix/components/table/styles";
import { TableEmpty } from "@phoenix/components/table/TableEmpty";
import {
  appTableFeatures,
  type ColumnDef,
} from "@phoenix/components/table/tableFeatures";

import type { SettingsAccessGroupsPageQuery } from "./__generated__/SettingsAccessGroupsPageQuery.graphql";
import { accessSentencePartsCSS, SubjectChip } from "./AccessPolicySentence";
import { formatCount, formatGroupProvider } from "./accessPolicyUtils";

const GROUP_ROW_HEIGHT = 55;

const groupRowCSS = css`
  height: ${GROUP_ROW_HEIGHT}px;
`;

type UserGroupRow = {
  id: string;
  displayName: string;
  provider: string;
  memberCount: number;
  accessPolicyCount: number;
};

export function SettingsAccessGroupsPage() {
  const data = useLazyLoadQuery<SettingsAccessGroupsPageQuery>(
    graphql`
      query SettingsAccessGroupsPageQuery {
        userGroups(first: 1000) {
          edges {
            node {
              id
              groupKey
              displayName
              provider
              memberCount
              accessPolicyCount
            }
          }
        }
      }
    `,
    {},
    { fetchPolicy: "store-and-network" }
  );
  const tableData = useMemo<UserGroupRow[]>(
    () =>
      data.userGroups.edges.map(({ node }) => ({
        id: node.id,
        displayName: node.displayName ?? node.groupKey,
        provider: node.provider,
        memberCount: node.memberCount,
        accessPolicyCount: node.accessPolicyCount,
      })),
    [data.userGroups]
  );
  const columns = useMemo<ColumnDef<UserGroupRow>[]>(
    () => [
      {
        header: "Group",
        id: "group",
        cell: ({ row }) => (
          <span css={accessSentencePartsCSS}>
            <SubjectChip
              subject={{ kind: "group", displayName: row.original.displayName }}
            />
          </span>
        ),
      },
      {
        header: "Source",
        id: "source",
        cell: ({ row }) => (
          <Text size="S">{formatGroupProvider(row.original.provider)}</Text>
        ),
      },
      {
        header: "Members",
        id: "members",
        cell: ({ row }) => (
          <Text size="S">
            {formatCount({
              count: row.original.memberCount,
              singular: "user",
              plural: "users",
            })}
          </Text>
        ),
      },
      {
        header: "Policies",
        id: "policies",
        cell: ({ row }) => (
          <Text size="S">{row.original.accessPolicyCount}</Text>
        ),
      },
    ],
    []
  );
  const table = useTable({
    features: appTableFeatures,
    columns,
    data: tableData,
    getRowId: (row) => row.id,
  });
  const rows = table.getRowModel().rows;
  return (
    <Card title="Groups">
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
          <TableEmpty message="No groups yet" />
        ) : (
          <tbody>
            {rows.map((row) => (
              <tr key={row.id} css={groupRowCSS}>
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
    </Card>
  );
}
