import { assertUnreachable } from "@phoenix/typeUtils";

import type { CreateAccessPolicyInput } from "./__generated__/AccessPolicyEditorDrawerMutation.graphql";

/**
 * Who a policy grants access to.
 */
export type AccessPolicySubjectRef =
  | { kind: "everyone" }
  | { kind: "role"; userRoleId: string }
  | { kind: "user"; userId: string }
  | { kind: "group"; userGroupId: string };

export type AccessPolicyDraftSubject = AccessPolicySubjectRef;

export type AccessPolicyDraftScope =
  | { kind: "allProjects" }
  | { kind: "oneProject"; projectId: string | null };

export type AccessPolicyDraft = {
  subject: AccessPolicyDraftSubject | null;
  permissionSetId: string | null;
  scope: AccessPolicyDraftScope;
  name: string;
  description: string;
};

export function createEmptyAccessPolicyDraft({
  permissionSetId,
}: {
  permissionSetId: string | null;
}): AccessPolicyDraft {
  return {
    subject: null,
    permissionSetId,
    scope: { kind: "allProjects" },
    name: "",
    description: "",
  };
}

export type ParsedAccessPolicyDraft =
  | { ok: true; input: CreateAccessPolicyInput }
  | { ok: false; problem: string };

function toSubjectInput(
  subject: AccessPolicyDraftSubject
): CreateAccessPolicyInput["subject"] {
  switch (subject.kind) {
    case "everyone":
      return { everyone: true };
    case "role":
      return { userRoleId: subject.userRoleId };
    case "user":
      return { userId: subject.userId };
    case "group":
      return { userGroupId: subject.userGroupId };
    default:
      return assertUnreachable(subject);
  }
}

/**
 * Checks that the draft names who, what and which projects, and builds the
 * createAccessPolicy input from it, leaving out a blank name or description.
 */
export function parseAccessPolicyDraft(
  draft: AccessPolicyDraft
): ParsedAccessPolicyDraft {
  if (draft.subject == null) {
    return { ok: false, problem: "Choose who gets access." };
  }
  if (draft.permissionSetId == null) {
    return { ok: false, problem: "Choose what they can do." };
  }
  if (draft.scope.kind === "oneProject" && draft.scope.projectId == null) {
    return { ok: false, problem: "Choose a project." };
  }
  const name = draft.name.trim();
  const description = draft.description.trim();
  return {
    ok: true,
    input: {
      subject: toSubjectInput(draft.subject),
      permissionSetId: draft.permissionSetId,
      resourceType: "PROJECTS",
      projectId:
        draft.scope.kind === "oneProject" ? draft.scope.projectId : null,
      name: name || null,
      description: description || null,
    },
  };
}

export type AccessVerb = "view" | "edit" | "manage";

const ACCESS_VERB_RANK: Record<AccessVerb, number> = {
  view: 1,
  edit: 2,
  manage: 3,
};

/**
 * The highest thing a permission set lets someone do. Manage includes edit,
 * and edit includes view.
 */
export function getAccessVerb(permissions: readonly string[]): AccessVerb {
  if (permissions.includes("MANAGE_ACCESS")) {
    return "manage";
  }
  if (permissions.includes("WRITE")) {
    return "edit";
  }
  return "view";
}

export function getAccessVerbRank(verb: AccessVerb): number {
  return ACCESS_VERB_RANK[verb];
}

const ACCESS_VERB_LABEL: Record<AccessVerb, string> = {
  view: "view",
  edit: "edit",
  manage: "manage access",
};

export function getAccessVerbLabel(verb: AccessVerb): string {
  return ACCESS_VERB_LABEL[verb];
}

/**
 * The verb as it reads before a project: "view", "edit" or "manage access to".
 */
export function getAccessVerbPhrase(verb: AccessVerb): string {
  return verb === "manage" ? "manage access to" : ACCESS_VERB_LABEL[verb];
}

const ACCESS_PERMISSION_WORDS = [
  ["READ", "view"],
  ["WRITE", "edit"],
  ["MANAGE_ACCESS", "manage access"],
] as const;

function joinWords(words: readonly string[]): string {
  if (words.length <= 1) {
    return words.join("");
  }
  return `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;
}

/**
 * For example "Includes view and edit. Not manage access."
 */
export function describeIncludedPermissions(
  permissions: readonly string[]
): string {
  const included = ACCESS_PERMISSION_WORDS.filter(([permission]) =>
    permissions.includes(permission)
  ).map(([, word]) => word);
  const excluded = ACCESS_PERMISSION_WORDS.filter(
    ([permission]) => !permissions.includes(permission)
  ).map(([, word]) => word);
  const includedText = included.length
    ? `Includes ${joinWords(included)}.`
    : "Includes nothing.";
  return excluded.length
    ? `${includedText} Not ${joinWords(excluded)}.`
    : includedText;
}

export type AccessPolicyCandidateUser = {
  id: string;
  roleId: string;
};

/**
 * The users a subject names today, or null when Phoenix can't tell from users
 * alone, as for a group.
 */
export function listUsersMatchingSubject<
  User extends AccessPolicyCandidateUser,
>({
  subject,
  users,
}: {
  subject: AccessPolicySubjectRef;
  users: readonly User[];
}): User[] | null {
  switch (subject.kind) {
    case "everyone":
      return [...users];
    case "role":
      return users.filter((user) => user.roleId === subject.userRoleId);
    case "user":
      return users.filter((user) => user.id === subject.userId);
    case "group":
      return null;
    default:
      return assertUnreachable(subject);
  }
}

export function formatCount({
  count,
  singular,
  plural,
}: {
  count: number;
  singular: string;
  plural: string;
}): string {
  return `${count} ${count === 1 ? singular : plural}`;
}

const OAUTH2_PROVIDER_PREFIX = "oauth2:";

/**
 * Names where a group's membership comes from: "Phoenix", "LDAP", or the
 * OAuth2 identity provider, such as "Google".
 */
export function formatGroupProvider(provider: string): string {
  if (provider === "local") {
    return "Phoenix";
  }
  if (provider === "ldap") {
    return "LDAP";
  }
  if (provider.startsWith(OAUTH2_PROVIDER_PREFIX)) {
    const idpName = provider.slice(OAUTH2_PROVIDER_PREFIX.length);
    return `${idpName.charAt(0).toUpperCase()}${idpName.slice(1)}`;
  }
  return provider;
}
