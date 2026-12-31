import { css } from "@emotion/react";
import { flexRender, useTable } from "@tanstack/react-table";
import { useMemo } from "react";
import { graphql, readInlineData, useLazyLoadQuery } from "react-relay";

import { Card, ContextualHelp, Flex, Text } from "@phoenix/components";
import {
  getCommonPinningStyles,
  tableCSS,
} from "@phoenix/components/table/styles";
import { TableEmpty } from "@phoenix/components/table/TableEmpty";
import {
  appTableFeatures,
  type ColumnDef,
} from "@phoenix/components/table/tableFeatures";
import { UserPicture } from "@phoenix/components/user/UserPicture";

import type { SettingsAccessGroupsPage_userGroup$key } from "./__generated__/SettingsAccessGroupsPage_userGroup.graphql";
import type { SettingsAccessGroupsPageQuery } from "./__generated__/SettingsAccessGroupsPageQuery.graphql";
import { accessSentencePartsCSS, SubjectChip } from "./AccessPolicySentence";
import { formatCount, formatGroupProvider } from "./accessPolicyUtils";
import { UserGroupActionMenu } from "./UserGroupActionMenu";
import { NewUserGroupButton } from "./UserGroupDialogs";

const USER_GROUP_FRAGMENT = graphql`
  fragment SettingsAccessGroupsPage_userGroup on UserGroup @inline {
    id
    groupKey
    displayName
    provider
    memberCount
    accessPolicyCount
    members(first: 5) {
      edges {
        node {
          id
          username
          profilePictureUrl
        }
      }
    }
  }
`;

function GroupsHelp() {
  return (
    <ContextualHelp
      variant="info"
      triggerAriaLabel="Learn more about groups"
      onPress={() =>
        window.alert("TODO: implement the user groups documentation.")
      }
    >
      <Text size="S">
        Groups collect users so that one policy can give access to all of them.
        Groups synced from LDAP or OAuth2 are managed by the identity provider
      </Text>
    </ContextualHelp>
  );
}

const GROUP_ROW_HEIGHT = 55;

const MEMBER_AVATAR_SIZE = 18;

const memberStackCSS = css`
  display: inline-flex;
  align-items: center;

  /* Avatars are translucent, so a solid backing keeps the one underneath
     from showing through where they overlap. */
  .member-stack__avatar {
    display: inline-flex;
    border-radius: 50%;
    background-color: var(--global-background-color-default);
    box-shadow: 0 0 0 2px var(--global-background-color-default);
  }

  .member-stack__avatar + .member-stack__avatar {
    margin-left: -5px;
  }

  .member-stack__more {
    margin-left: var(--global-dimension-size-50);
    font-size: var(--global-font-size-xs);
    color: var(--global-text-color-700);
    font-variant-numeric: tabular-nums;
  }
`;

type GroupMember = {
  id: string;
  username: string;
  profilePictureUrl: string | null;
};

function MemberStack({
  members,
  memberCount,
}: {
  members: readonly GroupMember[];
  memberCount: number;
}) {
  if (memberCount === 0) {
    return (
      <Text size="S" color="text-500">
        No members
      </Text>
    );
  }
  const numHiddenMembers = memberCount - members.length;
  return (
    <span
      css={memberStackCSS}
      role="group"
      aria-label={formatCount({
        count: memberCount,
        singular: "member",
        plural: "members",
      })}
    >
      {members.map((member) => (
        <span
          key={member.id}
          className="member-stack__avatar"
          title={member.username}
        >
          <UserPicture
            name={member.username}
            profilePictureUrl={member.profilePictureUrl}
            size={MEMBER_AVATAR_SIZE}
          />
        </span>
      ))}
      {numHiddenMembers > 0 && (
        <span className="member-stack__more">{`+${numHiddenMembers}`}</span>
      )}
    </span>
  );
}

const groupRowCSS = css`
  height: ${GROUP_ROW_HEIGHT}px;
`;

type UserGroupRow = {
  id: string;
  displayName: string;
  provider: string;
  memberCount: number;
  members: GroupMember[];
  accessPolicyCount: number;
};

export function SettingsAccessGroupsPage() {
  const data = useLazyLoadQuery<SettingsAccessGroupsPageQuery>(
    graphql`
      query SettingsAccessGroupsPageQuery {
        userGroups(first: 1000)
          @connection(key: "SettingsAccessGroupsPage_userGroups") {
          edges {
            node {
              ...SettingsAccessGroupsPage_userGroup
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
      data.userGroups.edges.map(({ node: nodeKey }) => {
        const node = readInlineData<SettingsAccessGroupsPage_userGroup$key>(
          USER_GROUP_FRAGMENT,
          nodeKey
        );
        return {
          id: node.id,
          displayName: node.displayName ?? node.groupKey,
          provider: node.provider,
          memberCount: node.memberCount,
          members: node.members.edges.map(({ node: member }) => ({
            id: member.id,
            username: member.username,
            profilePictureUrl: member.profilePictureUrl ?? null,
          })),
          accessPolicyCount: node.accessPolicyCount,
        };
      }),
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
          <MemberStack
            members={row.original.members}
            memberCount={row.original.memberCount}
          />
        ),
      },
      {
        header: "Policies",
        id: "policies",
        cell: ({ row }) => (
          <Text size="S">{row.original.accessPolicyCount}</Text>
        ),
      },
      {
        header: "",
        id: "actions",
        size: 56,
        cell: ({ row }) => (
          <Flex direction="row" justifyContent="end" width="100%">
            <UserGroupActionMenu
              userGroupId={row.original.id}
              displayName={row.original.displayName}
              provider={row.original.provider}
              accessPolicyCount={row.original.accessPolicyCount}
            />
          </Flex>
        ),
      },
    ],
    []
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
    <Card
      title="Groups"
      titleExtra={<GroupsHelp />}
      extra={<NewUserGroupButton />}
    >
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
          <TableEmpty message="No groups yet" />
        ) : (
          <tbody>
            {rows.map((row) => (
              <tr key={row.id} css={groupRowCSS}>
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
    </Card>
  );
}
