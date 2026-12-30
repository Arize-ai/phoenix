import { css } from "@emotion/react";
import { useState } from "react";

import { Button, Flex, Text } from "@phoenix/components";
import { UserPicture } from "@phoenix/components/user/UserPicture";
import { assertUnreachable } from "@phoenix/typeUtils";

import type {
  AccessPolicyEditorOptions,
  AccessPolicyEditorUser,
} from "./AccessPolicyEditorSteps";
import { getDraftPermissionSet } from "./AccessPolicyEditorSteps";
import type { AccessPolicyDraft } from "./accessPolicyUtils";
import {
  formatCount,
  getAccessVerb,
  getAccessVerbPhrase,
  listUsersMatchingSubject,
} from "./accessPolicyUtils";

const NUM_PEOPLE_SHOWN = 6;

const previewCardCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-100);
  padding: var(--global-dimension-size-200);
  border: 1px solid var(--global-border-color-default);
  border-radius: var(--global-rounding-medium);
  background-color: var(--global-color-gray-75);

  .access-preview__verdict {
    font-size: var(--global-font-size-m);
    font-weight: 600;
  }

  .access-preview__verdict[data-muted="true"] {
    font-weight: 400;
    color: var(--global-text-color-700);
  }

  .access-preview__person {
    display: flex;
    align-items: center;
    gap: var(--global-dimension-size-100);
    min-width: 0;
  }
`;

function MatchedPeople({
  users,
}: {
  users: readonly AccessPolicyEditorUser[];
}) {
  const [isShowingAll, setIsShowingAll] = useState(false);
  if (users.length === 0) {
    return null;
  }
  const shownUsers = isShowingAll ? users : users.slice(0, NUM_PEOPLE_SHOWN);
  return (
    <Flex direction="column" gap="size-75">
      <Text size="XS" color="text-500" weight="heavy">
        {`People it matches · ${users.length}`}
      </Text>
      {shownUsers.map((user) => (
        <div key={user.id} className="access-preview__person">
          <UserPicture
            name={user.username}
            profilePictureUrl={user.profilePictureUrl}
            size={20}
          />
          <Text size="S">{user.username}</Text>
        </div>
      ))}
      {users.length > NUM_PEOPLE_SHOWN && (
        <Button
          size="S"
          variant="quiet"
          onPress={() => setIsShowingAll(!isShowingAll)}
        >
          {isShowingAll ? "Show fewer" : `Show all ${users.length}`}
        </Button>
      )}
    </Flex>
  );
}

function countDraftProjects({
  draft,
  options,
}: {
  draft: AccessPolicyDraft;
  options: AccessPolicyEditorOptions;
}): number {
  switch (draft.scope.kind) {
    case "allProjects":
      return options.projectCount;
    case "oneProject":
      return draft.scope.projectId == null ? 0 : 1;
    default:
      return assertUnreachable(draft.scope);
  }
}

/**
 * Who the draft would match today.
 */
export function AccessPolicyPreview({
  draft,
  options,
}: {
  draft: AccessPolicyDraft;
  options: AccessPolicyEditorOptions;
}) {
  const permissionSet = getDraftPermissionSet({ draft, options });
  const matchedUsers = draft.subject
    ? (listUsersMatchingSubject({
        subject: draft.subject,
        users: options.users,
      }) ?? [])
    : null;
  const numProjects = countDraftProjects({ draft, options });

  return (
    <div css={previewCardCSS} aria-live="polite">
      <Text size="XS" color="text-500" weight="heavy">
        Preview
      </Text>
      {matchedUsers == null ? (
        <span className="access-preview__verdict" data-muted="true">
          Choose who gets access. You see who it matches before you save.
        </span>
      ) : (
        <span className="access-preview__verdict">
          {`${formatCount({ count: matchedUsers.length, singular: "person", plural: "people" })} can ${permissionSet ? getAccessVerbPhrase(getAccessVerb(permissionSet.permissions)) : "access"} ${formatCount({ count: numProjects, singular: "project", plural: "projects" })}.`}
        </span>
      )}
      {matchedUsers != null && <MatchedPeople users={matchedUsers} />}
    </div>
  );
}
