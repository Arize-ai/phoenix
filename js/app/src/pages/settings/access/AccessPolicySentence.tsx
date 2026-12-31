import { css } from "@emotion/react";

import { Icon, Icons } from "@phoenix/components";
import { UserPicture } from "@phoenix/components/user/UserPicture";
import { normalizeUserRole } from "@phoenix/constants";
import { assertUnreachable } from "@phoenix/typeUtils";

import type { AccessVerb } from "./accessPolicyUtils";
import { getAccessVerbLabel, getAccessVerbRank } from "./accessPolicyUtils";

export type AccessPolicySubjectDisplay =
  | { kind: "everyone" }
  | { kind: "role"; roleName: string }
  | { kind: "user"; username: string; profilePictureUrl: string | null }
  | { kind: "group"; displayName: string };

export type AccessPolicyScopeDisplay =
  | { kind: "allProjects" }
  | { kind: "oneProject"; projectName: string }
  | { kind: "conditions"; numConditions: number }
  | { kind: "unset" };

const sentenceCSS = css`
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--global-dimension-size-75);
  font-size: var(--global-font-size-s);
  color: var(--global-text-color-900);

  .access-sentence__word {
    color: var(--global-text-color-700);
  }

  .access-sentence__chip,
  .access-sentence__slot {
    display: inline-flex;
    align-items: center;
    gap: var(--global-dimension-size-65);
    min-width: 0;
    max-width: var(--global-dimension-size-3600);
    padding: var(--global-dimension-size-25) var(--global-dimension-size-100)
      var(--global-dimension-size-25) var(--global-dimension-size-50);
    border: 1px solid var(--global-border-color-default);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .access-sentence__chip {
    border-radius: var(--global-rounding-full);
    background-color: var(--global-color-gray-100);
  }

  .access-sentence__slot {
    border-color: var(--global-color-gray-300);
    border-radius: var(--global-rounding-small);
    padding-left: var(--global-dimension-size-100);
    background-color: var(--global-color-gray-100);
  }

  .access-sentence__slot[data-unset="true"] {
    border-style: dashed;
    background-color: transparent;
    color: var(--global-text-color-500);
  }

  .access-sentence__subject-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 18px;
    height: 18px;
    flex: none;
    border-radius: var(--global-rounding-full);
    font-size: 12px;
  }

  .access-sentence__subject-icon[data-kind="everyone"] {
    background-color: var(--global-color-green-200);
    color: var(--global-color-green-1100);
  }

  .access-sentence__subject-icon[data-kind="role"] {
    background-color: var(--global-color-orange-200);
    color: var(--global-color-orange-1100);
  }

  .access-sentence__subject-icon[data-kind="group"] {
    border-radius: var(--global-rounding-xsmall);
    background-color: var(--global-color-purple-200);
    color: var(--global-color-purple-1100);
  }
`;

const accessLevelCSS = css`
  display: inline-flex;
  align-items: center;
  gap: var(--global-dimension-size-65);
  height: 22px;
  padding: 0 var(--global-dimension-size-100);
  border: 1px solid var(--global-color-gray-300);
  border-radius: var(--global-rounding-small);
  background-color: var(--global-color-gray-100);
  color: var(--global-text-color-900);
  font-size: var(--global-font-size-xs);
  font-weight: 500;
  white-space: nowrap;

  .access-level__meter {
    display: inline-flex;
    align-items: flex-end;
    gap: 2px;
    height: 12px;
  }

  .access-level__bar {
    width: 3px;
    border-radius: 1px;
    background-color: var(--global-color-gray-300);
  }

  .access-level__bar[data-filled="true"] {
    background-color: currentColor;
  }
`;

const ACCESS_LEVEL_BAR_HEIGHTS = [6, 9, 12] as const;

/**
 * A three-bar meter and a verb: view, edit or manage.
 */
export function AccessLevel({ verb }: { verb: AccessVerb }) {
  const rank = getAccessVerbRank(verb);
  return (
    <span css={accessLevelCSS}>
      <span className="access-level__meter" aria-hidden="true">
        {ACCESS_LEVEL_BAR_HEIGHTS.map((height, index) => (
          <span
            key={height}
            className="access-level__bar"
            data-filled={index < rank}
            style={{ height }}
          />
        ))}
      </span>
      {getAccessVerbLabel(verb)}
    </span>
  );
}

/**
 * The colored badge for everyone, a role or a group. Needs accessSentencePartsCSS
 * on an ancestor.
 */
export function SubjectIcon({
  subject,
}: {
  subject: Exclude<AccessPolicySubjectDisplay, { kind: "user" }>;
}) {
  switch (subject.kind) {
    case "everyone":
      return (
        <span className="access-sentence__subject-icon" data-kind="everyone">
          <Icon svg={<Icons.Globe />} />
        </span>
      );
    case "role":
      return (
        <span className="access-sentence__subject-icon" data-kind="role">
          <Icon svg={<Icons.BadgeCheck />} />
        </span>
      );
    case "group":
      return (
        <span className="access-sentence__subject-icon" data-kind="group">
          <Icon svg={<Icons.Person />} />
        </span>
      );
    default:
      return assertUnreachable(subject);
  }
}

/**
 * For example "Member".
 */
export function formatRoleName(roleName: string): string {
  const role = normalizeUserRole(roleName);
  return `${role.charAt(0).toUpperCase()}${role.slice(1)}`;
}

/**
 * For example "Member role".
 */
export function formatRoleLabel(roleName: string): string {
  return `${formatRoleName(roleName)} role`;
}

export function getSubjectDisplayLabel(
  subject: AccessPolicySubjectDisplay
): string {
  switch (subject.kind) {
    case "everyone":
      return "Everyone";
    case "role":
      return formatRoleLabel(subject.roleName);
    case "user":
      return subject.username;
    case "group":
      return subject.displayName;
    default:
      return assertUnreachable(subject);
  }
}

/**
 * A pill naming who a policy grants access to.
 */
export function SubjectChip({
  subject,
}: {
  subject: AccessPolicySubjectDisplay;
}) {
  return (
    <span className="access-sentence__chip">
      {subject.kind === "user" ? (
        <UserPicture
          name={subject.username}
          profilePictureUrl={subject.profilePictureUrl}
          size={18}
        />
      ) : (
        <SubjectIcon subject={subject} />
      )}
      {getSubjectDisplayLabel(subject)}
    </span>
  );
}

export function getScopeDisplayLabel(scope: AccessPolicyScopeDisplay): string {
  switch (scope.kind) {
    case "allProjects":
      return "all projects";
    case "oneProject":
      return scope.projectName;
    case "conditions":
      return scope.numConditions === 1
        ? "Projects matching 1 condition"
        : `Projects matching ${scope.numConditions} conditions`;
    case "unset":
      return "Which projects?";
    default:
      return assertUnreachable(scope);
  }
}

/**
 * Reads a policy as "[who] can [view] [which projects]".
 */
export function AccessPolicySentence({
  subject,
  verb,
  scope,
}: {
  subject: AccessPolicySubjectDisplay | null;
  verb: AccessVerb | null;
  scope: AccessPolicyScopeDisplay;
}) {
  return (
    <span css={sentenceCSS}>
      {subject ? (
        <SubjectChip subject={subject} />
      ) : (
        <span className="access-sentence__slot" data-unset="true">
          Who?
        </span>
      )}
      <span className="access-sentence__word">can</span>
      {verb ? (
        <AccessLevel verb={verb} />
      ) : (
        <span className="access-sentence__slot" data-unset="true">
          do what?
        </span>
      )}
      {verb === "manage" ? (
        <span className="access-sentence__word">to</span>
      ) : null}
      <span
        className="access-sentence__slot"
        data-unset={scope.kind === "unset"}
      >
        <Icon svg={<Icons.Folder />} />
        {getScopeDisplayLabel(scope)}
      </span>
    </span>
  );
}

/**
 * Styles for a lone SubjectChip or AccessLevel shown outside a sentence.
 */
export const accessSentencePartsCSS = sentenceCSS;
