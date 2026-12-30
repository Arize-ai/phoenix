import { css } from "@emotion/react";
import { Suspense, useState } from "react";
import {
  ConnectionHandler,
  graphql,
  useLazyLoadQuery,
  useMutation,
} from "react-relay";

import {
  Alert,
  Button,
  Dialog,
  DialogCloseButton,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  Drawer,
  Flex,
  Icon,
  Icons,
  Loading,
  Text,
} from "@phoenix/components";
import { DRAWER_DEFAULT_MIN_SIZE } from "@phoenix/components/core/overlay";
import { useNotifySuccess } from "@phoenix/contexts";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

import type { AccessPolicyEditorDrawerMutation } from "./__generated__/AccessPolicyEditorDrawerMutation.graphql";
import type { AccessPolicyEditorDrawerOptionsQuery } from "./__generated__/AccessPolicyEditorDrawerOptionsQuery.graphql";
import { ACCESS_POLICIES_CONNECTION_KEY } from "./AccessPoliciesTable";
import type {
  AccessPolicyDraftUpdate,
  AccessPolicyEditorOptions,
} from "./AccessPolicyEditorSteps";
import {
  AccessStep,
  getDraftPermissionSet,
  getDraftScopeDisplay,
  getDraftSubjectDisplay,
  HowPoliciesWork,
  ProjectsStep,
  ReviewStep,
  StepCard,
  WhoStep,
} from "./AccessPolicyEditorSteps";
import { AccessPolicyPreview } from "./AccessPolicyPreview";
import {
  AccessLevel,
  accessSentencePartsCSS,
  getScopeDisplayLabel,
  SubjectChip,
} from "./AccessPolicySentence";
import type { AccessPolicyDraft } from "./accessPolicyUtils";
import {
  createEmptyAccessPolicyDraft,
  getAccessVerb,
  parseAccessPolicyDraft,
} from "./accessPolicyUtils";

const EDITOR_DRAWER_SIZE_PX = 880;

type EditorStep = "who" | "access" | "projects" | "review";

const bodyCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: var(--global-dimension-size-200);
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-200);
`;

const layoutCSS = css`
  display: grid;
  grid-template-columns: minmax(0, 1fr) 280px;
  gap: var(--global-dimension-size-200);
  align-items: start;

  .access-editor__preview {
    position: sticky;
    top: 0;
  }
`;

const footerStatusCSS = css`
  margin-right: auto;
`;

export function NewAccessPolicyButton() {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <>
      <Button
        size="S"
        variant="primary"
        leadingVisual={<Icon svg={<Icons.Plus />} />}
        onPress={() => setIsOpen(true)}
      >
        Add Policy
      </Button>
      {isOpen && (
        <Drawer
          isOpen
          onClose={() => setIsOpen(false)}
          defaultSize={EDITOR_DRAWER_SIZE_PX}
          minSize={DRAWER_DEFAULT_MIN_SIZE}
        >
          <Dialog aria-label="New policy">
            <DialogContent>
              <DialogHeader>
                <Flex direction="row" gap="size-200" alignItems="center">
                  <DialogCloseButton slot="close" />
                  <DialogTitle>New policy</DialogTitle>
                </Flex>
              </DialogHeader>
              <Suspense fallback={<Loading />}>
                <AccessPolicyEditor onClose={() => setIsOpen(false)} />
              </Suspense>
            </DialogContent>
          </Dialog>
        </Drawer>
      )}
    </>
  );
}

function useAccessPolicyEditorOptions(): AccessPolicyEditorOptions {
  const data = useLazyLoadQuery<AccessPolicyEditorDrawerOptionsQuery>(
    graphql`
      query AccessPolicyEditorDrawerOptionsQuery {
        permissionSets(first: 1000) {
          edges {
            node {
              id
              name
              permissions
            }
          }
        }
        userRoles {
          id
          name
        }
        users(first: 1000) {
          edges {
            node {
              id
              username
              email
              profilePictureUrl
              role {
                id
              }
            }
          }
        }
        userGroups(first: 1000) {
          edges {
            node {
              id
              groupKey
              displayName
              memberCount
            }
          }
        }
        projects(first: 1000) {
          edges {
            node {
              id
              name
            }
          }
        }
        projectCount
      }
    `,
    {},
    { fetchPolicy: "store-and-network" }
  );
  return {
    permissionSets: data.permissionSets.edges.map((edge) => edge.node),
    roles: data.userRoles,
    users: data.users.edges.map(({ node }) => ({
      id: node.id,
      username: node.username,
      email: node.email ?? null,
      profilePictureUrl: node.profilePictureUrl ?? null,
      roleId: node.role.id,
    })),
    groups: data.userGroups.edges.map(({ node }) => ({
      id: node.id,
      displayName: node.displayName ?? node.groupKey,
      memberCount: node.memberCount,
    })),
    projects: data.projects.edges.map((edge) => edge.node),
    projectCount: data.projectCount,
  };
}

function AccessPolicyEditor({ onClose }: { onClose: () => void }) {
  const options = useAccessPolicyEditorOptions();
  const notifySuccess = useNotifySuccess();
  const [error, setError] = useState<string | null>(null);
  const [openStep, setOpenStep] = useState<EditorStep | null>("who");
  const [draft, setDraft] = useState<AccessPolicyDraft>(() =>
    createEmptyAccessPolicyDraft({
      permissionSetId:
        options.permissionSets.find(
          (permissionSet) => getAccessVerb(permissionSet.permissions) === "view"
        )?.id ?? null,
    })
  );
  const [commit, isCommitting] = useMutation<AccessPolicyEditorDrawerMutation>(
    graphql`
      mutation AccessPolicyEditorDrawerMutation(
        $input: CreateAccessPolicyInput!
        $connections: [ID!]!
      ) {
        createAccessPolicy(input: $input) {
          node
            @appendNode(
              connections: $connections
              edgeTypeName: "AccessPolicyEdge"
            ) {
            ...AccessPoliciesTable_accessPolicy
          }
        }
      }
    `
  );

  const updateDraft: AccessPolicyDraftUpdate = (patch) =>
    setDraft((previousDraft) => ({ ...previousDraft, ...patch }));
  const toggleStep = (step: EditorStep) =>
    setOpenStep(openStep === step ? null : step);
  const parsedDraft = parseAccessPolicyDraft(draft);

  const subjectDisplay = getDraftSubjectDisplay({
    subject: draft.subject,
    options,
  });
  const permissionSet = getDraftPermissionSet({ draft, options });
  const scopeDisplay = getDraftScopeDisplay({ scope: draft.scope, options });

  const onCreate = () => {
    if (!parsedDraft.ok) {
      return;
    }
    setError(null);
    commit({
      variables: {
        input: parsedDraft.input,
        connections: [
          ConnectionHandler.getConnectionID(
            "client:root",
            ACCESS_POLICIES_CONNECTION_KEY
          ),
        ],
      },
      onCompleted: () => {
        notifySuccess({
          title: "Policy created",
          message: "It applies to the next request.",
        });
        onClose();
      },
      onError: (mutationError) => {
        setError(
          getErrorMessagesFromRelayMutationError(mutationError)?.join("\n") ??
            mutationError.message
        );
      },
    });
  };

  return (
    <>
      <div css={bodyCSS}>
        {error && (
          <Alert variant="danger" banner>
            {error}
          </Alert>
        )}
        <HowPoliciesWork />
        <div css={layoutCSS}>
          <Flex direction="column" gap="size-100">
            <StepCard
              stepNumber={1}
              question="Who gets access?"
              answer={
                subjectDisplay && (
                  <span css={accessSentencePartsCSS}>
                    <SubjectChip subject={subjectDisplay} />
                  </span>
                )
              }
              isOpen={openStep === "who"}
              isDone={draft.subject != null}
              onToggle={() => toggleStep("who")}
              onContinue={() => setOpenStep("access")}
            >
              <WhoStep
                draft={draft}
                options={options}
                onChange={(subject) => updateDraft({ subject })}
              />
            </StepCard>
            <StepCard
              stepNumber={2}
              question="What can they do?"
              help="Edit includes view. Manage includes both, plus sharing."
              answer={
                permissionSet && (
                  <span css={accessSentencePartsCSS}>
                    <AccessLevel
                      verb={getAccessVerb(permissionSet.permissions)}
                    />
                  </span>
                )
              }
              isOpen={openStep === "access"}
              isDone={draft.permissionSetId != null}
              onToggle={() => toggleStep("access")}
              onContinue={() => setOpenStep("projects")}
            >
              <AccessStep
                draft={draft}
                options={options}
                onChange={(permissionSetId) => updateDraft({ permissionSetId })}
              />
            </StepCard>
            <StepCard
              stepNumber={3}
              question="On which projects?"
              answer={
                scopeDisplay.kind === "unset"
                  ? null
                  : getScopeDisplayLabel(scopeDisplay)
              }
              isOpen={openStep === "projects"}
              isDone={scopeDisplay.kind !== "unset"}
              onToggle={() => toggleStep("projects")}
              onContinue={() => setOpenStep("review")}
            >
              <ProjectsStep
                draft={draft}
                options={options}
                onChange={(scope) => updateDraft({ scope })}
              />
            </StepCard>
            <StepCard
              stepNumber={4}
              question="Name and review"
              answer={draft.name.trim() || "Optional"}
              isOpen={openStep === "review"}
              isDone={draft.name.trim() !== ""}
              onToggle={() => toggleStep("review")}
            >
              <ReviewStep
                draft={draft}
                options={options}
                onChange={updateDraft}
              />
            </StepCard>
          </Flex>
          <aside className="access-editor__preview" aria-label="Preview">
            <AccessPolicyPreview draft={draft} options={options} />
          </aside>
        </div>
      </div>
      <DialogFooter>
        <span css={footerStatusCSS}>
          <Text size="XS" color="text-700">
            {parsedDraft.ok
              ? "Applies to the next request after you save."
              : parsedDraft.problem}
          </Text>
        </span>
        <Button size="S" onPress={onClose}>
          Cancel
        </Button>
        <Button
          size="S"
          variant="primary"
          isDisabled={!parsedDraft.ok || isCommitting}
          onPress={onCreate}
        >
          {isCommitting ? "Creating..." : "Create policy"}
        </Button>
      </DialogFooter>
    </>
  );
}
