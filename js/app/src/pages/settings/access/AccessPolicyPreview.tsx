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

  .access-preview__row {
    margin: 0;
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: var(--global-dimension-size-50) var(--global-dimension-size-150);
    font-family: var(--global-font-family-mono);
    font-size: var(--global-font-size-xs);
  }

  .access-preview__row dd {
    margin: 0;
    overflow-wrap: anywhere;
  }

  summary {
    cursor: pointer;
    font-size: var(--global-font-size-s);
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

function getStoredSubjectColumns(draft: AccessPolicyDraft): {
  userId: string;
  userRoleId: string;
} {
  switch (draft.subject?.kind) {
    case "user":
      return { userId: draft.subject.userId, userRoleId: "null" };
    case "role":
      return { userId: "null", userRoleId: draft.subject.userRoleId };
    default:
      return { userId: "null", userRoleId: "null" };
  }
}

function StoredRow({
  draft,
  permissionSetName,
}: {
  draft: AccessPolicyDraft;
  permissionSetName: string | null;
}) {
  const { userId, userRoleId } = getStoredSubjectColumns(draft);
  const name = draft.name.trim();
  const description = draft.description.trim();
  const columns: [string, string][] = [
    ["user_id", userId],
    ["user_role_id", userRoleId],
    ["user_group_id", "null"],
    ["permission_set", permissionSetName ?? "null"],
    ["resource_type", "projects"],
    [
      "project_id",
      draft.scope.kind === "oneProject"
        ? (draft.scope.projectId ?? "null")
        : "null",
    ],
    ["name", name ? JSON.stringify(name) : "null"],
    ["description", description ? JSON.stringify(description) : "null"],
  ];
  return (
    <dl className="access-preview__row">
      {columns.map(([column, value]) => (
        <div key={column} style={{ display: "contents" }}>
          <dt>{column}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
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
 * Who the draft would match today, and the row it would store.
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
    <Flex direction="column" gap="size-150">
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
      <details css={previewCardCSS}>
        <summary>Database row (for engineers)</summary>
        <StoredRow
          draft={draft}
          permissionSetName={permissionSet?.name ?? null}
        />
      </details>
    </Flex>
  );
}
