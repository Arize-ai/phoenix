import { useMemo, useState } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";
import { useLocation, useNavigate, useParams } from "react-router";
import invariant from "tiny-invariant";

import {
  type DecisionEvaluatorData,
  readDecisionEvaluatorData,
} from "@phoenix/components/evaluators/decision/decisionEvaluatorUtils";
import { getEvaluatorCopyName } from "@phoenix/components/evaluators/evaluatorCopyName";
import {
  type EvaluatorDraftSource,
  type EvaluatorDuplicateKind,
  readDecisionEvaluatorDraftSource,
  readLlmEvaluatorDraftSource,
  useEvaluatorDuplicateSeed,
} from "@phoenix/components/evaluators/evaluatorDuplicate";
import type { EvaluatorKindSharedFields } from "@phoenix/components/evaluators/evaluatorKindSwitch";
import {
  getInputDescriptionsFromSchema,
  inferIncludeExplanationFromPrompt,
} from "@phoenix/components/evaluators/utils";
import type { fetchPlaygroundDecision_decisionVersion$key } from "@phoenix/components/playground/__generated__/fetchPlaygroundDecision_decisionVersion.graphql";
import { readFetchedDecisionVersion } from "@phoenix/components/playground/fetchPlaygroundDecision";
import type { projectEvaluatorDetailsQuery } from "@phoenix/pages/project/evaluators/__generated__/projectEvaluatorDetailsQuery.graphql";
import type { ProjectEvaluatorSlideoverRoutesCopyNamesQuery } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorSlideoverRoutesCopyNamesQuery.graphql";
import type { ProjectEvaluatorSlideoverRoutesDuplicateQuery } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorSlideoverRoutesDuplicateQuery.graphql";
import type { projectEvaluatorTemplatesQuery as ProjectEvaluatorTemplatesQueryType } from "@phoenix/pages/project/evaluators/__generated__/projectEvaluatorTemplatesQuery.graphql";
import {
  CreateProjectEvaluatorSlideover,
  type ProjectEvaluatorCreationMode,
} from "@phoenix/pages/project/evaluators/CreateProjectEvaluatorSlideover";
import { EditProjectEvaluatorSlideover } from "@phoenix/pages/project/evaluators/EditProjectEvaluatorSlideover";
import { useProjectEvaluatorDetailsOutletContext } from "@phoenix/pages/project/evaluators/projectEvaluatorDetailsOutletContext";
import {
  buildAttachCodeCreationMode,
  buildCopyCodeCreationMode,
  buildCopyLlmCreationMode,
  type CodeProjectEvaluatorDetails,
  convertProjectEvaluatorOutputConfigs,
  type LlmProjectEvaluatorDetails,
  projectEvaluatorDetailsQueryNode,
  readProjectEvaluatorDetails,
  UNSUPPORTED_PROMPT_TEMPLATE_ERROR,
} from "@phoenix/pages/project/evaluators/projectEvaluatorOptions";
import {
  parseDuplicateKindSegment,
  useProjectEvaluatorPaths,
} from "@phoenix/pages/project/evaluators/projectEvaluatorPaths";
import { ProjectEvaluatorSlideoverError } from "@phoenix/pages/project/evaluators/ProjectEvaluatorSlideoverError";
import {
  buildTemplateCreationMode,
  projectEvaluatorTemplatesQuery,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTemplates";

/**
 * Closes the slideover by leaving its nested route for its parent page.
 * Replaces rather than pushes, so a dismissed slideover does not sit one step
 * back in history waiting to be reopened. The current search is retained so
 * the parent page restores the view state the slideover was opened over.
 */
function useCloseSlideover() {
  const navigate = useNavigate();
  const { search } = useLocation();
  return (isOpen: boolean) => {
    if (!isOpen) {
      navigate(
        { pathname: "..", search },
        { relative: "route", replace: true }
      );
    }
  };
}

function useRouteProjectId() {
  const { projectId } = useParams();
  invariant(projectId, "projectId is required");
  return projectId;
}

/**
 * A creation slideover on its route. Dismissing returns to the parent route
 * (the list, or the gallery); finishing lands on the list showing the new
 * evaluator, wherever it was opened from. Both replace, so the slideover does
 * not linger in history.
 */
function CreateProjectEvaluatorRoute({
  creationMode,
}: {
  creationMode: ProjectEvaluatorCreationMode;
}) {
  const projectId = useRouteProjectId();
  const onOpenChange = useCloseSlideover();
  const navigate = useNavigate();
  const { list } = useProjectEvaluatorPaths();
  return (
    <CreateProjectEvaluatorSlideover
      isOpen
      onOpenChange={onOpenChange}
      onCreated={() => navigate(list, { replace: true })}
      projectId={projectId}
      creationMode={creationMode}
    />
  );
}

/**
 * The evaluator a copy or attach route is seeded from, or null when the id in
 * the URL names nothing. Suspends, so the slideover opens only once that
 * evaluator has loaded.
 */
function useSourceEvaluatorNode() {
  const { evaluatorId } = useParams();
  invariant(evaluatorId, "evaluatorId is required");
  const data = useLazyLoadQuery<projectEvaluatorDetailsQuery>(
    projectEvaluatorDetailsQueryNode,
    { id: evaluatorId },
    { fetchPolicy: "store-or-network" }
  );
  return data.evaluator;
}

function useSourceEvaluator() {
  return readProjectEvaluatorDetails(useSourceEvaluatorNode());
}

const copyNamesQuery = graphql`
  query ProjectEvaluatorSlideoverRoutesCopyNamesQuery(
    $projectId: ID!
    $filter: ProjectEvaluatorFilter!
  ) {
    project: node(id: $projectId) {
      ... on Project {
        evaluators(first: 100, filter: $filter) {
          edges {
            node {
              name
            }
          }
        }
      }
    }
  }
`;

function useTakenCopyNames(baseName: string): readonly string[] {
  const projectId = useRouteProjectId();
  const data = useLazyLoadQuery<ProjectEvaluatorSlideoverRoutesCopyNamesQuery>(
    copyNamesQuery,
    { projectId, filter: { col: "name", value: `${baseName.trim()}_copy` } },
    { fetchPolicy: "network-only" }
  );
  const edges = data.project.evaluators?.edges;
  return useMemo(() => edges?.map(({ node }) => node.name) ?? [], [edges]);
}

export function NewLlmProjectEvaluatorPage() {
  return <CreateProjectEvaluatorRoute creationMode={{ kind: "scratch" }} />;
}

export function NewCodeProjectEvaluatorPage() {
  return <CreateProjectEvaluatorRoute creationMode={{ kind: "newCode" }} />;
}

export function NewDecisionProjectEvaluatorPage() {
  return <CreateProjectEvaluatorRoute creationMode={{ kind: "newDecision" }} />;
}

export function NewLlmFromTemplateProjectEvaluatorPage() {
  const { templateName } = useParams();
  invariant(templateName, "templateName is required");
  const onOpenChange = useCloseSlideover();
  const data = useLazyLoadQuery<ProjectEvaluatorTemplatesQueryType>(
    projectEvaluatorTemplatesQuery,
    {},
    { fetchPolicy: "store-and-network" }
  );
  const template = data.evaluatorGalleryConfigs.find(
    (config) => config.name === templateName
  );
  if (!template) {
    return (
      <ProjectEvaluatorSlideoverError
        title="Cannot create evaluator"
        message="This link does not name an evaluator template."
        onOpenChange={onOpenChange}
      />
    );
  }
  return (
    <CreateProjectEvaluatorRoute
      creationMode={buildTemplateCreationMode(template)}
    />
  );
}

const COPY_ERROR_TITLE = "Cannot copy evaluator";

export function CopyLlmProjectEvaluatorPage() {
  const onOpenChange = useCloseSlideover();
  const evaluator = useSourceEvaluator();
  if (evaluator?.__typename !== "LLMEvaluator") {
    return (
      <ProjectEvaluatorSlideoverError
        title={COPY_ERROR_TITLE}
        message="This link does not name an LLM evaluator."
        onOpenChange={onOpenChange}
      />
    );
  }
  return <CopyLlmProjectEvaluatorRoute evaluator={evaluator} />;
}

function CopyLlmProjectEvaluatorRoute({
  evaluator,
}: {
  evaluator: LlmProjectEvaluatorDetails;
}) {
  const onOpenChange = useCloseSlideover();
  const takenNames = useTakenCopyNames(evaluator.name);
  // Memoized: this walks every prompt message and mints fresh message ids, and
  // the page re-renders under the open slideover (e.g. as the toolbar filter
  // changes). A new object each time would rebuild the evaluator store too.
  const built = useMemo(
    () => buildCopyLlmCreationMode(evaluator, takenNames),
    [evaluator, takenNames]
  );
  if (!built.ok) {
    return (
      <ProjectEvaluatorSlideoverError
        title={COPY_ERROR_TITLE}
        message={UNSUPPORTED_PROMPT_TEMPLATE_ERROR}
        onOpenChange={onOpenChange}
      />
    );
  }
  return <CreateProjectEvaluatorRoute creationMode={built.mode} />;
}

export function AttachProjectEvaluatorPage() {
  const onOpenChange = useCloseSlideover();
  const evaluator = useSourceEvaluator();
  // Memoized for the same reason as the copy route: it parses the evaluator's
  // source twice to extract its variables.
  const creationMode = useMemo(
    () =>
      evaluator?.__typename === "CodeEvaluator"
        ? buildAttachCodeCreationMode(evaluator)
        : null,
    [evaluator]
  );
  if (!creationMode) {
    return (
      <ProjectEvaluatorSlideoverError
        title="Cannot add evaluator"
        message="This link does not name a code evaluator."
        onOpenChange={onOpenChange}
      />
    );
  }
  return <CreateProjectEvaluatorRoute creationMode={creationMode} />;
}

export function CopyCodeProjectEvaluatorPage() {
  const onOpenChange = useCloseSlideover();
  const evaluator = useSourceEvaluator();
  if (evaluator?.__typename !== "CodeEvaluator") {
    return (
      <ProjectEvaluatorSlideoverError
        title={COPY_ERROR_TITLE}
        message="This link does not name a code evaluator."
        onOpenChange={onOpenChange}
      />
    );
  }
  return <CopyCodeProjectEvaluatorRoute evaluator={evaluator} />;
}

function CopyCodeProjectEvaluatorRoute({
  evaluator,
}: {
  evaluator: CodeProjectEvaluatorDetails;
}) {
  const takenNames = useTakenCopyNames(evaluator.name);
  return (
    <CreateProjectEvaluatorRoute
      creationMode={buildCopyCodeCreationMode(evaluator, takenNames)}
    />
  );
}

export function CopyDecisionProjectEvaluatorPage() {
  const onOpenChange = useCloseSlideover();
  const node = useSourceEvaluatorNode();
  const evaluator =
    node?.__typename === "DecisionEvaluator"
      ? readDecisionEvaluatorData(node)
      : null;
  if (node?.__typename !== "DecisionEvaluator" || !evaluator) {
    return (
      <ProjectEvaluatorSlideoverError
        title={COPY_ERROR_TITLE}
        message="This link does not name a decision evaluator."
        onOpenChange={onOpenChange}
      />
    );
  }
  return (
    <CopyDecisionProjectEvaluatorRoute
      evaluator={evaluator}
      description={node.description ?? ""}
    />
  );
}

function CopyDecisionProjectEvaluatorRoute({
  evaluator,
  description,
}: {
  evaluator: DecisionEvaluatorData;
  description: string;
}) {
  const takenNames = useTakenCopyNames(evaluator.name);
  return (
    <CreateProjectEvaluatorRoute
      creationMode={{
        kind: "copyDecision",
        initialState: {
          copyName: getEvaluatorCopyName(evaluator.name, takenNames),
          description,
          evaluator,
        },
      }}
    />
  );
}

const duplicateProjectEvaluatorQuery = graphql`
  query ProjectEvaluatorSlideoverRoutesDuplicateQuery(
    $projectEvaluatorId: ID!
  ) {
    projectEvaluator: node(id: $projectEvaluatorId) {
      __typename
      ... on ProjectEvaluator {
        id
        name
        evaluationTarget
        filterCondition
        samplingRate
        evaluationDelaySeconds
        tracingEnabled
        inputMapping {
          pathMapping
          literalMapping
        }
        evaluator {
          __typename
          description
          ... on LLMEvaluator {
            llmInputSchema: inputSchema
            outputConfigs {
              __typename
              ... on CategoricalAnnotationConfig {
                name
                optimizationDirection
                values {
                  label
                  score
                }
              }
              ... on ContinuousAnnotationConfig {
                name
                optimizationDirection
                lowerBound
                upperBound
              }
              ... on FreeformAnnotationConfig {
                name
                optimizationDirection
                threshold
                lowerBound
                upperBound
              }
            }
            promptVersion {
              templateFormat
              tools {
                tools {
                  __typename
                  ... on PromptToolFunction {
                    function {
                      parameters
                    }
                  }
                  ... on PromptToolRaw {
                    raw
                  }
                }
              }
              ...fetchPlaygroundPrompt_promptVersionToInstance_promptVersion
            }
          }
          ... on DecisionEvaluator {
            ...decisionEvaluatorFragment_evaluator @relay(mask: false)
            decisionVersion {
              ...fetchPlaygroundDecision_decisionVersion
            }
          }
        }
      }
    }
  }
`;

type DuplicatedProjectEvaluator = Extract<
  NonNullable<
    ProjectEvaluatorSlideoverRoutesDuplicateQuery["response"]["projectEvaluator"]
  >,
  { __typename: "ProjectEvaluator" }
>;

const DUPLICATE_ERROR_TITLE = "Cannot duplicate evaluator";

/**
 * A duplicate of a project evaluator: its definition, input mapping and
 * scope, under a copy of its name, as the kind the `duplicateKind` segment
 * names. A duplicate of the other kind is converted from the source.
 */
export function DuplicateProjectEvaluatorPage() {
  const { projectEvaluatorId, duplicateKind } = useParams();
  invariant(projectEvaluatorId, "projectEvaluatorId is required");
  const onOpenChange = useCloseSlideover();
  const data = useLazyLoadQuery<ProjectEvaluatorSlideoverRoutesDuplicateQuery>(
    duplicateProjectEvaluatorQuery,
    { projectEvaluatorId },
    { fetchPolicy: "network-only" }
  );
  const projectEvaluator = data.projectEvaluator;
  const kind = parseDuplicateKindSegment(duplicateKind);
  if (projectEvaluator?.__typename !== "ProjectEvaluator" || kind === null) {
    return (
      <ProjectEvaluatorSlideoverError
        title={DUPLICATE_ERROR_TITLE}
        message="This link does not name a project evaluator to duplicate."
        onOpenChange={onOpenChange}
      />
    );
  }
  const { evaluator } = projectEvaluator;
  if (evaluator.__typename === "LLMEvaluator") {
    return (
      <DuplicateLlmProjectEvaluator
        projectEvaluator={projectEvaluator}
        evaluator={evaluator}
        kind={kind}
      />
    );
  }
  if (evaluator.__typename === "DecisionEvaluator") {
    const decisionEvaluator = readDecisionEvaluatorData(evaluator);
    if (decisionEvaluator && evaluator.decisionVersion) {
      return (
        <DuplicateDecisionProjectEvaluator
          projectEvaluator={projectEvaluator}
          evaluator={decisionEvaluator}
          decisionVersionRef={evaluator.decisionVersion}
          kind={kind}
        />
      );
    }
  }
  return (
    <ProjectEvaluatorSlideoverError
      title={DUPLICATE_ERROR_TITLE}
      message="Only LLM and decision evaluators can be duplicated."
      onOpenChange={onOpenChange}
    />
  );
}

/** The fields a duplicate keeps of every kind of source, under a copy of its name. */
function useDuplicateSharedFields({
  projectEvaluator,
  inputSchema,
}: {
  projectEvaluator: DuplicatedProjectEvaluator;
  inputSchema: unknown;
}): EvaluatorKindSharedFields {
  const takenNames = useTakenCopyNames(projectEvaluator.name);
  return {
    globalName: getEvaluatorCopyName(projectEvaluator.name, takenNames),
    description: projectEvaluator.evaluator.description ?? "",
    inputMapping: {
      pathMapping: { ...projectEvaluator.inputMapping.pathMapping },
      literalMapping: { ...projectEvaluator.inputMapping.literalMapping },
    },
    inputDescriptions: getInputDescriptionsFromSchema(inputSchema),
  };
}

function DuplicateLlmProjectEvaluator({
  projectEvaluator,
  evaluator,
  kind,
}: {
  projectEvaluator: DuplicatedProjectEvaluator;
  evaluator: DuplicatedProjectEvaluator["evaluator"];
  kind: EvaluatorDuplicateKind;
}) {
  const onOpenChange = useCloseSlideover();
  const fields = useDuplicateSharedFields({
    projectEvaluator,
    inputSchema: evaluator.llmInputSchema,
  });
  const { promptVersion } = evaluator;
  if (!promptVersion) {
    return (
      <ProjectEvaluatorSlideoverError
        title={DUPLICATE_ERROR_TITLE}
        message={UNSUPPORTED_PROMPT_TEMPLATE_ERROR}
        onOpenChange={onOpenChange}
      />
    );
  }
  return (
    <DuplicateProjectEvaluatorRoute
      projectEvaluator={projectEvaluator}
      kind={kind}
      source={readLlmEvaluatorDraftSource({
        fields,
        promptVersionRef: promptVersion,
        templateFormat: promptVersion.templateFormat,
        outputConfigs: convertProjectEvaluatorOutputConfigs(
          evaluator.outputConfigs ?? []
        ),
        includeExplanation: inferIncludeExplanationFromPrompt(
          promptVersion.tools
        ),
      })}
    />
  );
}

function DuplicateDecisionProjectEvaluator({
  projectEvaluator,
  evaluator,
  decisionVersionRef,
  kind,
}: {
  projectEvaluator: DuplicatedProjectEvaluator;
  evaluator: DecisionEvaluatorData;
  decisionVersionRef: fetchPlaygroundDecision_decisionVersion$key;
  kind: EvaluatorDuplicateKind;
}) {
  const fields = useDuplicateSharedFields({
    projectEvaluator,
    inputSchema: evaluator.inputSchema,
  });
  return (
    <DuplicateProjectEvaluatorRoute
      projectEvaluator={projectEvaluator}
      kind={kind}
      source={readDecisionEvaluatorDraftSource({
        fields,
        decisionVersion: readFetchedDecisionVersion(decisionVersionRef),
        scoringConfig: evaluator.scoringConfig,
      })}
    />
  );
}

function DuplicateProjectEvaluatorRoute({
  projectEvaluator,
  source,
  kind,
}: {
  projectEvaluator: DuplicatedProjectEvaluator;
  source: EvaluatorDraftSource;
  kind: EvaluatorDuplicateKind;
}) {
  const seed = useEvaluatorDuplicateSeed({ source, kind });
  const [creationMode] = useState<ProjectEvaluatorCreationMode>(() => ({
    kind: "duplicate",
    initialState: {
      sourceName: projectEvaluator.name,
      sourceKind: source.kind,
      scope: {
        targetType: projectEvaluator.evaluationTarget,
        filterCondition: projectEvaluator.filterCondition,
        samplingRate: projectEvaluator.samplingRate,
        evaluationDelaySeconds: projectEvaluator.evaluationDelaySeconds,
        tracingEnabled: projectEvaluator.tracingEnabled,
      },
      seed,
    },
  }));
  return <CreateProjectEvaluatorRoute creationMode={creationMode} />;
}

export function EditProjectEvaluatorPage() {
  const onOpenChange = useCloseSlideover();
  const { projectEvaluator } = useProjectEvaluatorDetailsOutletContext();
  const { kind } = projectEvaluator.evaluator;
  if (kind !== "LLM" && kind !== "CODE" && kind !== "DECISION") {
    return (
      <ProjectEvaluatorSlideoverError
        title="Cannot edit evaluator"
        message={`“${projectEvaluator.name}” is a built-in evaluator, which cannot be edited. Copy it to author your own version.`}
        onOpenChange={onOpenChange}
      />
    );
  }
  return (
    <EditProjectEvaluatorSlideover
      isOpen
      onOpenChange={onOpenChange}
      projectEvaluatorId={projectEvaluator.id}
      kind={kind}
      name={projectEvaluator.name}
    />
  );
}
