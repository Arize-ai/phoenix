import { assertUnreachable } from "@phoenix/typeUtils";

import type { CreateAccessPolicyInput } from "./__generated__/NewAccessPolicyDialogMutation.graphql";

const ACCESS_POLICY_SUBJECT_KINDS = ["everyone", "role", "user"] as const;

export type AccessPolicySubjectKind =
  (typeof ACCESS_POLICY_SUBJECT_KINDS)[number];

export function isAccessPolicySubjectKind(
  value: string
): value is AccessPolicySubjectKind {
  return (ACCESS_POLICY_SUBJECT_KINDS as readonly string[]).includes(value);
}

const ACCESS_POLICY_RESOURCE_SCOPES = ["allProjects", "oneProject"] as const;

export type AccessPolicyResourceScope =
  (typeof ACCESS_POLICY_RESOURCE_SCOPES)[number];

export function isAccessPolicyResourceScope(
  value: string
): value is AccessPolicyResourceScope {
  return (ACCESS_POLICY_RESOURCE_SCOPES as readonly string[]).includes(value);
}

export type AccessPolicyFormValues = {
  subjectKind: AccessPolicySubjectKind;
  userRoleId: string;
  userId: string;
  permissionSetId: string;
  resourceScope: AccessPolicyResourceScope;
  projectId: string;
  name: string;
  description: string;
};

export const DEFAULT_ACCESS_POLICY_FORM_VALUES: AccessPolicyFormValues = {
  subjectKind: "role",
  userRoleId: "",
  userId: "",
  permissionSetId: "",
  resourceScope: "allProjects",
  projectId: "",
  name: "",
  description: "",
};

function toSubjectInput(
  values: AccessPolicyFormValues
): CreateAccessPolicyInput["subject"] {
  const { subjectKind } = values;
  switch (subjectKind) {
    case "everyone":
      return { everyone: true };
    case "role":
      return { userRoleId: values.userRoleId };
    case "user":
      return { userId: values.userId };
    default:
      return assertUnreachable(subjectKind);
  }
}

function toProjectId(values: AccessPolicyFormValues): string | null {
  const { resourceScope } = values;
  switch (resourceScope) {
    case "allProjects":
      return null;
    case "oneProject":
      return values.projectId;
    default:
      return assertUnreachable(resourceScope);
  }
}

/**
 * Builds the createAccessPolicy input from the form, sending only the subject and
 * project the chosen options use, and leaving out a blank name or description.
 */
export function toCreateAccessPolicyInput(
  values: AccessPolicyFormValues
): CreateAccessPolicyInput {
  const name = values.name.trim();
  const description = values.description.trim();
  return {
    subject: toSubjectInput(values),
    permissionSetId: values.permissionSetId,
    resourceType: "PROJECTS",
    projectId: toProjectId(values),
    name: name || null,
    description: description || null,
  };
}
