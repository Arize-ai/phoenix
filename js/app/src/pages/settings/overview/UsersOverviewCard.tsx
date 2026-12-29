import { graphql } from "react-relay";

import { CircleStack } from "@phoenix/components";
import { UserPicture } from "@phoenix/components/user/UserPicture";
import { formatInt } from "@phoenix/utils/numberFormatUtils";

import type { UsersOverviewCardQuery } from "./__generated__/UsersOverviewCardQuery.graphql";
import type { RenderOverviewSummary } from "./OverviewCard";
import { SettingsTabOverviewCard } from "./SettingsTabOverviewCard";
import { type OverviewQueryRef, useOverviewQuery } from "./useOverviewQuery";

/**
 * Fills a 28px circle of a `CircleStack`: a `UserPicture` draws a 1px border
 * outside its size.
 */
const USER_PICTURE_SIZE = 26;

export const usersOverviewCardGql = graphql`
  query UsersOverviewCardQuery {
    userCount
    # A stack shows at most four circles.
    users(first: 4) {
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

type UsersOverviewCardProps = {
  queryRef: OverviewQueryRef<UsersOverviewCardQuery>;
};

function UsersSummary({
  queryRef,
  children,
}: UsersOverviewCardProps & {
  children: RenderOverviewSummary;
}) {
  const { userCount, users } = useOverviewQuery<UsersOverviewCardQuery>({
    query: usersOverviewCardGql,
    queryRef,
  });
  const value = formatInt(userCount);
  const isOnlyViewer = userCount <= 1;
  if (isOnlyViewer) {
    return children({ value, nextStep: "Add" });
  }
  return children({
    value,
    visual: (
      <CircleStack
        numItems={userCount}
        items={users.edges.map(({ node }) => ({
          id: node.id,
          label: node.username,
          visual: (
            <UserPicture
              name={node.username}
              profilePictureUrl={node.profilePictureUrl}
              size={USER_PICTURE_SIZE}
            />
          ),
        }))}
      />
    ),
  });
}

/**
 * The people who can sign in.
 */
export function UsersOverviewCard({ queryRef }: UsersOverviewCardProps) {
  return (
    <SettingsTabOverviewCard
      tabId="users"
      linkLabel="Manage"
      renderSummary={(render) => (
        <UsersSummary queryRef={queryRef}>{render}</UsersSummary>
      )}
    />
  );
}
