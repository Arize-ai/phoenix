import { css } from "@emotion/react";
import { flexRender, useTable } from "@tanstack/react-table";
import { useMemo } from "react";
import { graphql, readInlineData, usePaginationFragment } from "react-relay";

import { Flex, Text } from "@phoenix/components";
import {
  getCommonPinningStyles,
  tableCSS,
} from "@phoenix/components/table/styles";
import { TableEmpty } from "@phoenix/components/table/TableEmpty";
import {
  appTableFeatures,
  type ColumnDef,
} from "@phoenix/components/table/tableFeatures";
import { assertUnreachable } from "@phoenix/typeUtils";

import type { AccessPoliciesTable_accessPolicies$key } from "./__generated__/AccessPoliciesTable_accessPolicies.graphql";
import type {
  AccessPoliciesTable_accessPolicy$data,
  AccessPoliciesTable_accessPolicy$key,
} from "./__generated__/AccessPoliciesTable_accessPolicy.graphql";
import type { AccessPoliciesTableAccessPoliciesQuery } from "./__generated__/AccessPoliciesTableAccessPoliciesQuery.graphql";
import { AccessPolicyActionMenu } from "./AccessPolicyActionMenu";
import type {
  AccessPolicyScopeDisplay,
  AccessPolicySubjectDisplay,
} from "./AccessPolicySentence";
import { AccessPolicySentence } from "./AccessPolicySentence";
import type {
  AccessPolicyCandidateUser,
  AccessPolicySubjectRef,
} from "./accessPolicyUtils";
import {
  formatCount,
  getAccessVerb,
  listUsersMatchingSubject,
} from "./accessPolicyUtils";

export const ACCESS_POLICIES_CONNECTION_KEY =
  "AccessPoliciesTable_accessPolicies";

const ACCESS_POLICY_FRAGMENT = graphql`
  fragment AccessPoliciesTable_accessPolicy on AccessPolicy @inline {
    id
    name
    subject {
      __typename
      ... on User {
        id
        username
        profilePictureUrl
      }
      ... on UserRole {
        id
        name
      }
      ... on UserGroup {
        id
        groupKey
        displayName
        memberCount
      }
    }
    permissionSet {
      permissions
    }
    project {
      id
      name
    }
    conditions {
      resourceAttributeKey
    }
  }
`;

type AccessPolicyData = AccessPoliciesTable_accessPolicy$data;

type AccessPolicyRow = {
  id: string;
  name: string | null;
  subjectRef: AccessPolicySubjectRef | null;
  subjectDisplay: AccessPolicySubjectDisplay | null;
  /**
   * Group members aren't loaded with the users, so a group policy carries
   * its own count.
   */
  numGroupMembers: number | null;
  permissions: readonly string[];
  scope: AccessPolicyScopeDisplay;
};

function toSubjectParts(subject: AccessPolicyData["subject"]): {
  subjectRef: AccessPolicySubjectRef | null;
  subjectDisplay: AccessPolicySubjectDisplay | null;
  numGroupMembers: number | null;
} {
  if (subject == null) {
    return {
      subjectRef: { kind: "everyone" },
      subjectDisplay: { kind: "everyone" },
      numGroupMembers: null,
    };
  }
  switch (subject.__typename) {
    case "User":
      return {
        subjectRef: { kind: "user", userId: subject.id },
        subjectDisplay: {
          kind: "user",
          username: subject.username,
          profilePictureUrl: subject.profilePictureUrl ?? null,
        },
        numGroupMembers: null,
      };
    case "UserRole":
      return {
        subjectRef: { kind: "role", userRoleId: subject.id },
        subjectDisplay: { kind: "role", roleName: subject.name },
        numGroupMembers: null,
      };
    case "UserGroup":
      return {
        subjectRef: { kind: "group", userGroupId: subject.id },
        subjectDisplay: {
          kind: "group",
          displayName: subject.displayName ?? subject.groupKey,
        },
        numGroupMembers: subject.memberCount,
      };
    case "%other":
      return { subjectRef: null, subjectDisplay: null, numGroupMembers: null };
    default:
      return assertUnreachable(subject);
  }
}

function toScopeDisplay(policy: AccessPolicyData): AccessPolicyScopeDisplay {
  if (policy.conditions.length > 0) {
    return { kind: "conditions", numConditions: policy.conditions.length };
  }
  if (policy.project) {
    return { kind: "oneProject", projectName: policy.project.name };
  }
  return { kind: "allProjects" };
}

function toAccessPolicyRow(policy: AccessPolicyData): AccessPolicyRow {
  return {
    id: policy.id,
    name: policy.name ?? null,
    ...toSubjectParts(policy.subject),
    permissions: policy.permissionSet.permissions,
    scope: toScopeDisplay(policy),
  };
}

function getProjectsText({
  scope,
  projectCount,
}: {
  scope: AccessPolicyScopeDisplay;
  projectCount: number;
}): string {
  switch (scope.kind) {
    case "allProjects":
      return formatCount({
        count: projectCount,
        singular: "project",
        plural: "projects",
      });
    case "oneProject":
      return "1 project";
    case "conditions":
    case "unset":
      return "Matching projects";
    default:
      return assertUnreachable(scope);
  }
}

function getAppliesToText({
  row,
  users,
  projectCount,
}: {
  row: AccessPolicyRow;
  users: readonly AccessPolicyCandidateUser[];
  projectCount: number;
}): string {
  const numUsers =
    row.numGroupMembers ??
    (row.subjectRef
      ? listUsersMatchingSubject({ subject: row.subjectRef, users })?.length
      : null);
  const usersText =
    numUsers == null
      ? "--"
      : formatCount({ count: numUsers, singular: "user", plural: "users" });
  return `${usersText} · ${getProjectsText({ scope: row.scope, projectCount })}`;
}

const ACCESS_POLICY_ROW_HEIGHT = 55;

const accessPolicyRowCSS = css`
  height: ${ACCESS_POLICY_ROW_HEIGHT}px;
`;

export function AccessPoliciesTable({
  query,
  users,
  projectCount,
}: {
  query: AccessPoliciesTable_accessPolicies$key;
  users: readonly AccessPolicyCandidateUser[];
  projectCount: number;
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
        toAccessPolicyRow(
          readInlineData<AccessPoliciesTable_accessPolicy$key>(
            ACCESS_POLICY_FRAGMENT,
            edge.node
          )
        )
      ),
    [data]
  );

  const columns = useMemo<ColumnDef<AccessPolicyRow>[]>(
    () => [
      {
        header: "Policy",
        id: "policy",
        cell: ({ row }) => (
          <AccessPolicySentence
            subject={row.original.subjectDisplay}
            verb={getAccessVerb(row.original.permissions)}
            scope={row.original.scope}
          />
        ),
      },
      {
        header: "Name",
        id: "name",
        cell: ({ row }) => <Text size="S">{row.original.name ?? "--"}</Text>,
      },
      {
        header: "Applies to",
        id: "appliesTo",
        cell: ({ row }) => (
          <Text size="XS" color="text-700">
            {getAppliesToText({ row: row.original, users, projectCount })}
          </Text>
        ),
      },
      {
        header: "",
        id: "actions",
        size: 56,
        cell: () => (
          <Flex direction="row" justifyContent="end" width="100%">
            <AccessPolicyActionMenu />
          </Flex>
        ),
      },
    ],
    [users, projectCount]
  );

  const table = useTable({
    features: appTableFeatures,
    columns,
    data: tableData,
    state: {
      columnPinning: {
        start: [],
        end: ["actions"],
      },
    },
    getRowId: (row) => row.id,
  });
  const rows = table.getRowModel().rows;

  return (
    <table css={tableCSS}>
      <thead>
        {table.getHeaderGroups().map((headerGroup) => (
          <tr key={headerGroup.id}>
            {headerGroup.headers.map((header) => (
              <th
                colSpan={header.colSpan}
                key={header.id}
                style={
                  header.column.getIsPinned()
                    ? {
                        ...getCommonPinningStyles(header.column),
                        // The other columns size to fit, so a 1% width keeps
                        // the table's spare width out of the actions column.
                        width: "1%",
                        zIndex: 3,
                      }
                    : undefined
                }
              >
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
        <TableEmpty message="No project policies yet" />
      ) : (
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} css={accessPolicyRowCSS}>
              {row.getVisibleCells().map((cell) => (
                <td
                  key={cell.id}
                  style={
                    cell.column.getIsPinned()
                      ? {
                          ...getCommonPinningStyles(cell.column),
                          width: "1%",
                        }
                      : undefined
                  }
                >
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
