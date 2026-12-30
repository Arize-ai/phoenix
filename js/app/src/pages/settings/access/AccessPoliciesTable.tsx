import { css } from "@emotion/react";
import { flexRender, useTable } from "@tanstack/react-table";
import { useMemo } from "react";
import { graphql, readInlineData, usePaginationFragment } from "react-relay";

import { Text } from "@phoenix/components";
import { tableCSS } from "@phoenix/components/table/styles";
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
import type {
  AccessPolicyScopeDisplay,
  AccessPolicySubjectDisplay,
} from "./AccessPolicySentence";
import {
  AccessPolicySentence,
  getScopeDisplayLabel,
  getSubjectDisplayLabel,
} from "./AccessPolicySentence";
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
    description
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
      }
    }
    permissionSet {
      name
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
  description: string | null;
  subjectRef: AccessPolicySubjectRef | null;
  subjectDisplay: AccessPolicySubjectDisplay | null;
  permissionSetName: string;
  permissions: readonly string[];
  scope: AccessPolicyScopeDisplay;
};

function toSubjectParts(subject: AccessPolicyData["subject"]): {
  subjectRef: AccessPolicySubjectRef | null;
  subjectDisplay: AccessPolicySubjectDisplay | null;
} {
  if (subject == null) {
    return {
      subjectRef: { kind: "everyone" },
      subjectDisplay: { kind: "everyone" },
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
      };
    case "UserRole":
      return {
        subjectRef: { kind: "role", userRoleId: subject.id },
        subjectDisplay: { kind: "role", roleName: subject.name },
      };
    case "UserGroup":
      return {
        subjectRef: { kind: "group", userGroupId: subject.id },
        subjectDisplay: {
          kind: "group",
          displayName: subject.displayName ?? subject.groupKey,
        },
      };
    case "%other":
      return { subjectRef: null, subjectDisplay: null };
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
    description: policy.description ?? null,
    ...toSubjectParts(policy.subject),
    permissionSetName: policy.permissionSet.name,
    permissions: policy.permissionSet.permissions,
    scope: toScopeDisplay(policy),
  };
}

function getRowSearchText(row: AccessPolicyRow): string {
  return [
    row.name,
    row.description,
    row.permissionSetName,
    row.subjectDisplay ? getSubjectDisplayLabel(row.subjectDisplay) : null,
    getScopeDisplayLabel(row.scope),
  ]
    .filter((part) => part != null)
    .join(" ")
    .toLowerCase();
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
  const matchedUsers = row.subjectRef
    ? listUsersMatchingSubject({ subject: row.subjectRef, users })
    : null;
  const peopleText =
    matchedUsers == null
      ? "Group members"
      : formatCount({
          count: matchedUsers.length,
          singular: "person",
          plural: "people",
        });
  return `${peopleText} · ${getProjectsText({ scope: row.scope, projectCount })}`;
}

const policyNameCSS = css`
  margin-top: var(--global-dimension-size-50);
`;

export function AccessPoliciesTable({
  query,
  searchText,
  users,
  projectCount,
}: {
  query: AccessPoliciesTable_accessPolicies$key;
  searchText: string;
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

  const allRows = useMemo(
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
  const normalizedSearchText = searchText.trim().toLowerCase();
  const tableData = useMemo(
    () =>
      normalizedSearchText
        ? allRows.filter((row) =>
            getRowSearchText(row).includes(normalizedSearchText)
          )
        : allRows,
    [allRows, normalizedSearchText]
  );

  const columns = useMemo<ColumnDef<AccessPolicyRow>[]>(
    () => [
      {
        header: "Policy",
        id: "policy",
        cell: ({ row }) => (
          <>
            <AccessPolicySentence
              subject={row.original.subjectDisplay}
              verb={getAccessVerb(row.original.permissions)}
              scope={row.original.scope}
            />
            {row.original.name && (
              <div css={policyNameCSS}>
                <Text size="XS" color="text-500">
                  {row.original.name}
                </Text>
              </div>
            )}
          </>
        ),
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
    ],
    [users, projectCount]
  );

  const table = useTable({
    features: appTableFeatures,
    columns,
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
        <TableEmpty
          message={
            normalizedSearchText
              ? `No policies match “${searchText.trim()}”`
              : "No project policies yet"
          }
        />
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
