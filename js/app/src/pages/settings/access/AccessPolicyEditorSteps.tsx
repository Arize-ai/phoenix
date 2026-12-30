import { css } from "@emotion/react";
import type { ReactNode } from "react";
import {
  Header,
  ListBoxSection,
  Radio,
  RadioGroup,
} from "react-aria-components";

import {
  Button,
  ComboBox,
  ComboBoxItem,
  Flex,
  Icon,
  Icons,
  Input,
  Label,
  Text,
  TextArea,
  TextField,
} from "@phoenix/components";
import { UserPicture } from "@phoenix/components/user/UserPicture";
import { normalizeUserRole } from "@phoenix/constants";
import { assertUnreachable } from "@phoenix/typeUtils";

import type { AccessPolicySubjectDisplay } from "./AccessPolicySentence";
import {
  AccessLevel,
  AccessPolicySentence,
  accessSentencePartsCSS,
  formatRoleLabel,
  formatRoleName,
  getScopeDisplayLabel,
  getSubjectDisplayLabel,
  SubjectChip,
  SubjectIcon,
} from "./AccessPolicySentence";
import type {
  AccessPolicyDraft,
  AccessPolicyDraftScope,
  AccessPolicyDraftSubject,
} from "./accessPolicyUtils";
import {
  describeIncludedPermissions,
  formatCount,
  getAccessVerb,
  getAccessVerbPhrase,
  getAccessVerbRank,
  listUsersMatchingSubject,
} from "./accessPolicyUtils";

export type AccessPolicyEditorUser = {
  id: string;
  username: string;
  email: string | null;
  profilePictureUrl: string | null;
  roleId: string;
};

export type AccessPolicyEditorRole = { id: string; name: string };

export type AccessPolicyEditorGroup = {
  id: string;
  displayName: string;
  memberCount: number;
};

export type AccessPolicyEditorPermissionSet = {
  id: string;
  name: string;
  permissions: readonly string[];
};

export type AccessPolicyEditorProject = { id: string; name: string };

export type AccessPolicyEditorOptions = {
  users: readonly AccessPolicyEditorUser[];
  roles: readonly AccessPolicyEditorRole[];
  groups: readonly AccessPolicyEditorGroup[];
  permissionSets: readonly AccessPolicyEditorPermissionSet[];
  projects: readonly AccessPolicyEditorProject[];
  projectCount: number;
};

export type AccessPolicyDraftUpdate = (
  patch: Partial<AccessPolicyDraft>
) => void;

export function getDraftSubjectDisplay({
  subject,
  options,
}: {
  subject: AccessPolicyDraftSubject | null;
  options: AccessPolicyEditorOptions;
}): AccessPolicySubjectDisplay | null {
  if (subject == null) {
    return null;
  }
  switch (subject.kind) {
    case "everyone":
      return { kind: "everyone" };
    case "role": {
      const role = options.roles.find(
        (candidate) => candidate.id === subject.userRoleId
      );
      return role ? { kind: "role", roleName: role.name } : null;
    }
    case "user": {
      const user = options.users.find(
        (candidate) => candidate.id === subject.userId
      );
      return user
        ? {
            kind: "user",
            username: user.username,
            profilePictureUrl: user.profilePictureUrl,
          }
        : null;
    }
    case "group": {
      const group = options.groups.find(
        (candidate) => candidate.id === subject.userGroupId
      );
      return group ? { kind: "group", displayName: group.displayName } : null;
    }
    default:
      return assertUnreachable(subject);
  }
}

/**
 * How many users the subject covers today, and who they are when the editor
 * knows. It does not load group members, only their count.
 */
export function getDraftSubjectUsers({
  subject,
  options,
}: {
  subject: AccessPolicyDraftSubject;
  options: AccessPolicyEditorOptions;
}): { numUsers: number; users: AccessPolicyEditorUser[] | null } {
  if (subject.kind === "group") {
    const group = options.groups.find(
      (candidate) => candidate.id === subject.userGroupId
    );
    return { numUsers: group?.memberCount ?? 0, users: null };
  }
  const users =
    listUsersMatchingSubject({ subject, users: options.users }) ?? [];
  return { numUsers: users.length, users };
}

export function getDraftScopeDisplay({
  scope,
  options,
}: {
  scope: AccessPolicyDraftScope;
  options: AccessPolicyEditorOptions;
}) {
  switch (scope.kind) {
    case "allProjects":
      return { kind: "allProjects" } as const;
    case "oneProject": {
      const project = options.projects.find(
        (candidate) => candidate.id === scope.projectId
      );
      return project
        ? ({ kind: "oneProject", projectName: project.name } as const)
        : ({ kind: "unset" } as const);
    }
    default:
      return assertUnreachable(scope);
  }
}

export function getDraftPermissionSet({
  draft,
  options,
}: {
  draft: AccessPolicyDraft;
  options: AccessPolicyEditorOptions;
}): AccessPolicyEditorPermissionSet | null {
  return (
    options.permissionSets.find(
      (permissionSet) => permissionSet.id === draft.permissionSetId
    ) ?? null
  );
}

const howCSS = css`
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--global-dimension-size-100);

  .how-policies__item {
    display: flex;
    gap: var(--global-dimension-size-100);
    padding: var(--global-dimension-size-100) var(--global-dimension-size-150);
    border: 1px solid var(--global-border-color-default);
    border-radius: var(--global-rounding-medium);
    background-color: var(--global-color-gray-75);
  }
`;

const HOW_POLICIES_WORK = [
  {
    icon: <Icons.Plus />,
    title: "Policies only add access",
    text: "A policy never takes access away. To restrict, don't grant.",
  },
  {
    icon: <Icons.ArrowUp />,
    title: "Highest level wins",
    text: "If several policies match, people get the most any of them gives.",
  },
  {
    icon: <Icons.Lock />,
    title: "No match means hidden",
    text: "People can't see a project unless a policy gives them access.",
  },
] as const;

export function HowPoliciesWork() {
  return (
    <div css={howCSS}>
      {HOW_POLICIES_WORK.map((item) => (
        <div key={item.title} className="how-policies__item">
          <Icon svg={item.icon} />
          <Flex direction="column" gap="size-25">
            <Text size="S" weight="heavy">
              {item.title}
            </Text>
            <Text size="XS" color="text-700">
              {item.text}
            </Text>
          </Flex>
        </div>
      ))}
    </div>
  );
}

const stepCSS = css`
  border: 1px solid var(--global-border-color-default);
  border-radius: var(--global-rounding-medium);
  background-color: var(--global-background-color-default);

  &[data-open="true"] {
    border-color: var(--global-color-primary-700);
  }

  .access-step__head {
    all: unset;
    box-sizing: border-box;
    width: 100%;
    display: flex;
    align-items: center;
    gap: var(--global-dimension-size-150);
    padding: var(--global-dimension-size-150) var(--global-dimension-size-200);
    cursor: pointer;
  }

  .access-step__head:focus-visible {
    outline: 2px solid var(--focus-ring-color, var(--global-color-primary));
    outline-offset: -2px;
    border-radius: var(--global-rounding-medium);
  }

  .access-step__num {
    width: 22px;
    height: 22px;
    flex: none;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border-radius: var(--global-rounding-full);
    border: 1px solid var(--global-border-color-default);
    font-size: var(--global-font-size-xs);
    font-weight: 600;
  }

  &[data-open="true"] .access-step__num {
    background-color: var(--global-color-primary);
    border-color: var(--global-color-primary);
    color: var(--global-color-gray-50);
  }

  &[data-done="true"] .access-step__num {
    background-color: var(--global-color-green-200);
    border-color: var(--global-color-green-500);
    color: var(--global-color-green-1100);
  }

  .access-step__question {
    flex: none;
    font-weight: 600;
  }

  .access-step__answer {
    flex: 1 1 auto;
    min-width: 0;
    display: flex;
    justify-content: flex-end;
    overflow: hidden;
    color: var(--global-text-color-700);
    font-size: var(--global-font-size-s);
  }

  .access-step__body {
    display: flex;
    flex-direction: column;
    gap: var(--global-dimension-size-150);
    padding: 0 var(--global-dimension-size-200) var(--global-dimension-size-200)
      calc(
        var(--global-dimension-size-200) + 22px +
          var(--global-dimension-size-150)
      );
  }

  .access-step__foot {
    display: flex;
    justify-content: flex-end;
  }
`;

/**
 * One question of the policy editor. Collapsed, it shows the current answer.
 */
export function StepCard({
  stepNumber,
  question,
  answer,
  help,
  isOpen,
  isDone,
  onToggle,
  onContinue,
  children,
}: {
  stepNumber: number;
  question: string;
  answer: ReactNode;
  help?: string;
  isOpen: boolean;
  isDone: boolean;
  onToggle: () => void;
  onContinue?: () => void;
  children: ReactNode;
}) {
  const bodyId = `access-policy-step-${stepNumber}`;
  return (
    <section
      css={stepCSS}
      data-open={isOpen}
      data-done={isDone && !isOpen}
      aria-label={question}
    >
      <button
        type="button"
        className="access-step__head"
        aria-expanded={isOpen}
        aria-controls={bodyId}
        onClick={onToggle}
      >
        <span className="access-step__num">
          {isDone && !isOpen ? <Icon svg={<Icons.Checkmark />} /> : stepNumber}
        </span>
        <span className="access-step__question">{question}</span>
        <span className="access-step__answer">
          {isOpen ? null : (answer ?? "Not set")}
        </span>
        <Icon svg={isOpen ? <Icons.ChevronDown /> : <Icons.ChevronRight />} />
      </button>
      {isOpen && (
        <div className="access-step__body" id={bodyId}>
          {help && (
            <Text size="S" color="text-700">
              {help}
            </Text>
          )}
          {children}
          {onContinue && (
            <div className="access-step__foot">
              <Button
                size="S"
                onPress={onContinue}
                trailingVisual={<Icon svg={<Icons.ChevronRight />} />}
              >
                Continue
              </Button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

const optionsCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-100);

  .access-option {
    display: flex;
    align-items: flex-start;
    gap: var(--global-dimension-size-150);
    padding: var(--global-dimension-size-150);
    border: 1px solid var(--global-border-color-default);
    border-radius: var(--global-rounding-medium);
    cursor: pointer;
  }

  .access-option[data-hovered] {
    background-color: var(--global-color-gray-75);
  }

  .access-option[data-selected] {
    border-color: var(--global-color-primary-700);
    background-color: var(--global-color-primary-50);
  }

  .access-option[data-focus-visible] {
    outline: 2px solid var(--global-color-primary);
    outline-offset: 1px;
  }

  .access-option__radio {
    width: 14px;
    height: 14px;
    flex: none;
    margin-top: 2px;
    border-radius: var(--global-rounding-full);
    border: 1px solid var(--global-color-gray-500);
  }

  .access-option[data-selected] .access-option__radio {
    border: 4px solid var(--global-color-primary);
  }

  .access-option__content {
    flex: 1 1 auto;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: var(--global-dimension-size-50);
  }

  .access-option__title {
    display: flex;
    align-items: center;
    gap: var(--global-dimension-size-75);
    font-weight: 600;
  }

  .access-option__description {
    font-size: var(--global-font-size-xs);
    color: var(--global-text-color-700);
  }

  .access-option__subtitle {
    font-size: var(--global-font-size-xs);
    font-weight: 400;
    color: var(--global-text-color-500);
  }

  .access-option__meta {
    flex: none;
    color: var(--global-text-color-500);
    font-size: var(--global-font-size-xs);
  }
`;

function OptionCard({
  value,
  title,
  description,
  meta,
  children,
}: {
  value: string;
  title: ReactNode;
  description?: ReactNode;
  meta?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <Radio value={value} className="access-option">
      <span className="access-option__radio" aria-hidden="true" />
      <span className="access-option__content">
        <span className="access-option__title">{title}</span>
        {description && (
          <span className="access-option__description">{description}</span>
        )}
        {children}
      </span>
      {meta != null && <span className="access-option__meta">{meta}</span>}
    </Radio>
  );
}

const pickedCSS = css`
  font-size: var(--global-font-size-xs);
  color: var(--global-text-color-700);
`;

const suggestionsCSS = css`
  ${accessSentencePartsCSS};

  .access-suggestion {
    all: unset;
    cursor: pointer;
    border-radius: var(--global-rounding-full);
  }

  .access-suggestion:hover .access-sentence__chip {
    background-color: var(--global-color-gray-200);
  }

  .access-suggestion:focus-visible {
    outline: 2px solid var(--global-color-primary);
    outline-offset: 1px;
  }
`;

function toSubjectKey(subject: AccessPolicyDraftSubject | null): string | null {
  if (subject == null) {
    return null;
  }
  switch (subject.kind) {
    case "everyone":
      return "everyone";
    case "role":
      return `role:${subject.userRoleId}`;
    case "user":
      return `user:${subject.userId}`;
    case "group":
      return `group:${subject.userGroupId}`;
    default:
      return assertUnreachable(subject);
  }
}

function fromSubjectKey(key: string): AccessPolicyDraftSubject | null {
  if (key === "everyone") {
    return { kind: "everyone" };
  }
  const [kind, id] = key.split(/:(.*)/s);
  if (kind === "role" && id) {
    return { kind: "role", userRoleId: id };
  }
  if (kind === "user" && id) {
    return { kind: "user", userId: id };
  }
  if (kind === "group" && id) {
    return { kind: "group", userGroupId: id };
  }
  return null;
}

function describePickedSubject({
  subject,
  options,
}: {
  subject: AccessPolicyDraftSubject;
  options: AccessPolicyEditorOptions;
}): string | null {
  const { numUsers, users: matchedUsers } = getDraftSubjectUsers({
    subject,
    options,
  });
  switch (subject.kind) {
    case "everyone":
      return `All ${formatCount({ count: numUsers, singular: "person", plural: "people" })}, including people who join later.`;
    case "role":
      return `${formatCount({ count: numUsers, singular: "person has", plural: "people have" })} this role today.`;
    case "user":
      return matchedUsers?.[0]?.email ?? null;
    case "group":
      return `${formatCount({ count: numUsers, singular: "person is", plural: "people are" })} in this group today. Access follows membership in your identity provider.`;
    default:
      return assertUnreachable(subject);
  }
}

const subjectSectionCSS = css`
  .react-aria-Header {
    padding: var(--global-dimension-size-100) var(--global-dimension-size-200)
      var(--global-dimension-size-25);
    font-size: var(--global-font-size-xxs);
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--global-text-color-500);
  }
`;

const subjectOptionCSS = css`
  gap: var(--global-dimension-size-100);
  flex-wrap: nowrap;

  .access-subject-option__label {
    flex: 1 1 auto;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .access-subject-option__detail {
    flex: none;
    font-size: var(--global-font-size-xs);
    color: var(--global-text-color-500);
  }
`;

function SubjectOption({
  leading,
  label,
  detail,
}: {
  leading: ReactNode;
  label: string;
  detail: string | null;
}) {
  return (
    <span css={[accessSentencePartsCSS, subjectOptionCSS]}>
      {leading}
      <span className="access-subject-option__label">{label}</span>
      {detail && (
        <span className="access-subject-option__detail">{detail}</span>
      )}
    </span>
  );
}

function formatPeopleCount(numPeople: number): string {
  return formatCount({
    count: numPeople,
    singular: "person",
    plural: "people",
  });
}

function getUserRoleDetail({
  user,
  roles,
}: {
  user: AccessPolicyEditorUser;
  roles: readonly AccessPolicyEditorRole[];
}): string | null {
  const role = roles.find((candidate) => candidate.id === user.roleId);
  return role ? normalizeUserRole(role.name) : null;
}

export function WhoStep({
  draft,
  options,
  onChange,
}: {
  draft: AccessPolicyDraft;
  options: AccessPolicyEditorOptions;
  onChange: (subject: AccessPolicyDraftSubject | null) => void;
}) {
  const suggestions: AccessPolicyDraftSubject[] = [
    { kind: "everyone" },
    ...options.roles.map(
      (role): AccessPolicyDraftSubject => ({
        kind: "role",
        userRoleId: role.id,
      })
    ),
  ];
  return (
    <Flex direction="column" gap="size-150">
      <ComboBox
        label="Person, group or role"
        placeholder="Search people, groups or roles"
        size="L"
        menuTrigger="focus"
        selectedKey={toSubjectKey(draft.subject)}
        onSelectionChange={(key) =>
          onChange(key == null ? null : fromSubjectKey(String(key)))
        }
      >
        <ListBoxSection css={subjectSectionCSS}>
          <Header>Everyone</Header>
          <ComboBoxItem id="everyone" textValue="Everyone">
            <SubjectOption
              leading={<SubjectIcon subject={{ kind: "everyone" }} />}
              label="Everyone"
              detail={formatPeopleCount(options.users.length)}
            />
          </ComboBoxItem>
        </ListBoxSection>
        {options.groups.length > 0 && (
          <ListBoxSection css={subjectSectionCSS}>
            <Header>Groups</Header>
            {options.groups.map((group) => (
              <ComboBoxItem
                key={group.id}
                id={`group:${group.id}`}
                textValue={group.displayName}
              >
                <SubjectOption
                  leading={
                    <SubjectIcon
                      subject={{
                        kind: "group",
                        displayName: group.displayName,
                      }}
                    />
                  }
                  label={group.displayName}
                  detail={formatPeopleCount(group.memberCount)}
                />
              </ComboBoxItem>
            ))}
          </ListBoxSection>
        )}
        {options.users.length > 0 && (
          <ListBoxSection css={subjectSectionCSS}>
            <Header>People</Header>
            {options.users.map((user) => (
              <ComboBoxItem
                key={user.id}
                id={`user:${user.id}`}
                textValue={user.username}
              >
                <SubjectOption
                  leading={
                    <UserPicture
                      name={user.username}
                      profilePictureUrl={user.profilePictureUrl}
                      size={18}
                    />
                  }
                  label={user.username}
                  detail={getUserRoleDetail({ user, roles: options.roles })}
                />
              </ComboBoxItem>
            ))}
          </ListBoxSection>
        )}
        {options.roles.length > 0 && (
          <ListBoxSection css={subjectSectionCSS}>
            <Header>Roles</Header>
            {options.roles.map((role) => (
              <ComboBoxItem
                key={role.id}
                id={`role:${role.id}`}
                textValue={formatRoleLabel(role.name)}
              >
                <SubjectOption
                  leading={
                    <SubjectIcon
                      subject={{ kind: "role", roleName: role.name }}
                    />
                  }
                  label={formatRoleName(role.name)}
                  detail={formatPeopleCount(
                    options.users.filter((user) => user.roleId === role.id)
                      .length
                  )}
                />
              </ComboBoxItem>
            ))}
          </ListBoxSection>
        )}
      </ComboBox>
      {draft.subject && (
        <span css={pickedCSS}>
          {describePickedSubject({ subject: draft.subject, options })}
        </span>
      )}
      <Flex direction="column" gap="size-75">
        <Text size="XS" color="text-500" weight="heavy">
          Suggestions
        </Text>
        <div css={suggestionsCSS}>
          <Flex direction="row" gap="size-75" wrap>
            {suggestions.map((subject) => {
              const display = getDraftSubjectDisplay({ subject, options });
              if (display == null) {
                return null;
              }
              return (
                <button
                  key={toSubjectKey(subject)}
                  type="button"
                  className="access-suggestion"
                  aria-label={`Choose ${getSubjectDisplayLabel(display)}`}
                  onClick={() => onChange(subject)}
                >
                  <SubjectChip subject={display} />
                </button>
              );
            })}
          </Flex>
        </div>
      </Flex>
    </Flex>
  );
}

const ladderCSS = css`
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-50);
  font-size: var(--global-font-size-xs);

  li {
    display: flex;
    align-items: center;
    gap: var(--global-dimension-size-75);
  }

  li[data-included="true"] {
    color: var(--global-color-green-1100);
  }

  li[data-included="false"] {
    color: var(--global-text-color-500);
  }
`;

const ACCESS_LADDER = [
  {
    permission: "READ",
    label: "View",
    text: "See traces, spans, sessions and annotations.",
  },
  {
    permission: "WRITE",
    label: "Edit",
    text: "Annotate, delete traces and change project settings.",
  },
  {
    permission: "MANAGE_ACCESS",
    label: "Manage access",
    text: "Share the project and edit its attributes.",
  },
] as const;

function AccessLadder({ permissions }: { permissions: readonly string[] }) {
  return (
    <ul css={ladderCSS}>
      {ACCESS_LADDER.map((rung) => {
        const isIncluded = permissions.includes(rung.permission);
        return (
          <li key={rung.permission} data-included={isIncluded}>
            <Icon svg={isIncluded ? <Icons.Checkmark /> : <Icons.Close />} />
            <span>
              <strong>{rung.label}</strong> · {rung.text}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function AccessStep({
  draft,
  options,
  onChange,
}: {
  draft: AccessPolicyDraft;
  options: AccessPolicyEditorOptions;
  onChange: (permissionSetId: string) => void;
}) {
  const permissionSets = [...options.permissionSets].sort(
    (first, second) =>
      getAccessVerbRank(getAccessVerb(first.permissions)) -
      getAccessVerbRank(getAccessVerb(second.permissions))
  );
  return (
    <RadioGroup
      aria-label="Access level"
      css={optionsCSS}
      value={draft.permissionSetId}
      onChange={onChange}
    >
      {permissionSets.map((permissionSet) => {
        const isSelected = permissionSet.id === draft.permissionSetId;
        return (
          <OptionCard
            key={permissionSet.id}
            value={permissionSet.id}
            title={
              <>
                <span css={accessSentencePartsCSS}>
                  <AccessLevel
                    verb={getAccessVerb(permissionSet.permissions)}
                  />
                </span>
                <span className="access-option__subtitle">
                  {permissionSet.name}
                </span>
              </>
            }
            description={
              isSelected
                ? undefined
                : describeIncludedPermissions(permissionSet.permissions)
            }
          >
            {isSelected && (
              <AccessLadder permissions={permissionSet.permissions} />
            )}
          </OptionCard>
        );
      })}
    </RadioGroup>
  );
}

const PROJECT_SCOPE_KINDS = ["oneProject", "allProjects"] as const;

type ProjectScopeKind = (typeof PROJECT_SCOPE_KINDS)[number];

function isProjectScopeKind(value: string): value is ProjectScopeKind {
  return (PROJECT_SCOPE_KINDS as readonly string[]).includes(value);
}

export function ProjectsStep({
  draft,
  options,
  onChange,
}: {
  draft: AccessPolicyDraft;
  options: AccessPolicyEditorOptions;
  onChange: (scope: AccessPolicyDraftScope) => void;
}) {
  const { scope } = draft;
  return (
    <Flex direction="column" gap="size-150">
      <RadioGroup
        aria-label="Which projects"
        css={optionsCSS}
        value={scope.kind}
        onChange={(value) => {
          if (!isProjectScopeKind(value) || value === scope.kind) {
            return;
          }
          onChange(
            value === "oneProject"
              ? { kind: "oneProject", projectId: null }
              : { kind: "allProjects" }
          );
        }}
      >
        <OptionCard
          value="oneProject"
          title="One project"
          description="For one-off shares and restricted work."
          meta="1"
        />
        <OptionCard
          value="allProjects"
          title="All projects"
          description="Every project, including ones created later."
          meta={options.projectCount}
        />
      </RadioGroup>
      {scope.kind === "oneProject" && (
        <ComboBox
          label="Project"
          placeholder="Search projects"
          size="L"
          menuTrigger="focus"
          selectedKey={scope.projectId}
          onSelectionChange={(key) =>
            onChange({
              kind: "oneProject",
              projectId: key == null ? null : String(key),
            })
          }
        >
          {options.projects.map((project) => (
            <ComboBoxItem
              key={project.id}
              id={project.id}
              textValue={project.name}
            >
              {project.name}
            </ComboBoxItem>
          ))}
        </ComboBox>
      )}
    </Flex>
  );
}

const sentenceBoxCSS = css`
  padding: var(--global-dimension-size-150);
  border: 1px solid var(--global-border-color-default);
  border-radius: var(--global-rounding-medium);
  background-color: var(--global-color-gray-75);
`;

export function getDraftSentenceText({
  draft,
  options,
}: {
  draft: AccessPolicyDraft;
  options: AccessPolicyEditorOptions;
}): string | null {
  const subject = getDraftSubjectDisplay({ subject: draft.subject, options });
  const permissionSet = getDraftPermissionSet({ draft, options });
  if (subject == null || permissionSet == null) {
    return null;
  }
  const scope = getDraftScopeDisplay({ scope: draft.scope, options });
  return `${getSubjectDisplayLabel(subject)} can ${getAccessVerbPhrase(getAccessVerb(permissionSet.permissions))} ${getScopeDisplayLabel(scope)}`;
}

export function DraftSentence({
  draft,
  options,
}: {
  draft: AccessPolicyDraft;
  options: AccessPolicyEditorOptions;
}) {
  const permissionSet = getDraftPermissionSet({ draft, options });
  return (
    <AccessPolicySentence
      subject={getDraftSubjectDisplay({ subject: draft.subject, options })}
      verb={permissionSet ? getAccessVerb(permissionSet.permissions) : null}
      scope={getDraftScopeDisplay({ scope: draft.scope, options })}
    />
  );
}

export function ReviewStep({
  draft,
  options,
  onChange,
}: {
  draft: AccessPolicyDraft;
  options: AccessPolicyEditorOptions;
  onChange: AccessPolicyDraftUpdate;
}) {
  return (
    <Flex direction="column" gap="size-200">
      <div css={sentenceBoxCSS}>
        <DraftSentence draft={draft} options={options} />
      </div>
      <TextField value={draft.name} onChange={(name) => onChange({ name })}>
        <Label>Name</Label>
        <Input
          placeholder={
            getDraftSentenceText({ draft, options }) ??
            "For example: Engineers edit every project"
          }
        />
        <Text slot="description">
          Optional. Leave empty to use the sentence above.
        </Text>
      </TextField>
      <TextField
        value={draft.description}
        onChange={(description) => onChange({ description })}
      >
        <Label>Why does this access exist?</Label>
        <TextArea placeholder="For example: Engineers debug production traces." />
        <Text slot="description">Optional.</Text>
      </TextField>
    </Flex>
  );
}
