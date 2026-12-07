import type { ReactNode } from "react";
import { useId } from "react";

import {
  Card,
  Flex,
  Icon,
  Icons,
  Heading,
  Label,
  Switch,
  Text,
  View,
} from "@phoenix/components";
import { CompactEmptyState } from "@phoenix/components/core/empty";
import { DecisionEvaluatorForm } from "@phoenix/components/evaluators/decision/DecisionEvaluatorForm";
import type { DecisionEvaluatorDraft } from "@phoenix/components/evaluators/decision/useDecisionEvaluatorDraft";
import { EvaluatorInputMappingDock } from "@phoenix/components/evaluators/EvaluatorInputMappingDock";
import { useEvaluatorInputVariables } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/useEvaluatorInputVariables";
import { EvaluatorNameAndDescriptionFields } from "@phoenix/components/evaluators/EvaluatorNameAndDescriptionFields";
import { EvaluatorSectionHeader } from "@phoenix/components/evaluators/EvaluatorSectionHeader";
import { LLMEvaluatorForm } from "@phoenix/components/evaluators/LLMEvaluatorForm";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import { formatEvaluationTargetPlural } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { ProjectEvaluatorInputMapping } from "@phoenix/pages/project/evaluators/ProjectEvaluatorInputMapping";
import { ProjectEvaluatorScopeFieldGroup } from "@phoenix/pages/project/evaluators/ProjectEvaluatorScopeFields";
import { useUnboundRequiredVariables } from "@phoenix/pages/project/evaluators/ProjectEvaluatorSubmitHint";
import type {
  ProjectEvaluatorRecordKind,
  ProjectEvaluatorScope,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";

/** Scope-editing props shared by every left definition panel. */
type ProjectEvaluatorScopeProps = {
  /** The record filter autocompletes against this project's records. */
  projectId: string;
  /** Target, sampling, and the record filter render below the name. */
  scope: ProjectEvaluatorScope;
  onScopeChange: (scope: ProjectEvaluatorScope) => void;
  onFilterValidityChange?: (isValid: boolean) => void;
  isTargetDisabled?: boolean;
};

/**
 * The "Evaluator Scope" section every project evaluator form renders under
 * the name and description: target, sampling, and the record filter.
 */
const ProjectEvaluatorScopeSection = ({
  projectId,
  scope,
  onScopeChange,
  onFilterValidityChange,
  isTargetDisabled = false,
}: ProjectEvaluatorScopeProps) => {
  return (
    <View marginBottom="size-200" flex="none">
      <Flex direction="column" gap="size-200">
        <EvaluatorSectionHeader
          title="Evaluator Scope"
          description={`Select which ${formatEvaluationTargetPlural(scope.targetType)} this evaluator runs on and how often.`}
        />
        <ProjectEvaluatorScopeFieldGroup
          projectId={projectId}
          scope={scope}
          onScopeChange={onScopeChange}
          onFilterValidityChange={onFilterValidityChange}
          isTargetDisabled={isTargetDisabled}
        />
      </Flex>
    </View>
  );
};

/**
 * The "Advanced" card every project evaluator form ends with: settings that
 * change what an evaluation stores, not what it evaluates. It starts
 * collapsed, and its header says whether tracing is on, to sight and to
 * screen readers, so a closed card never hides that an evaluator has stopped
 * storing traces.
 */
export const ProjectEvaluatorAdvancedSection = ({
  scope,
  onScopeChange,
}: Pick<ProjectEvaluatorScopeProps, "scope" | "onScopeChange">) => {
  const tracingDescriptionId = useId();
  return (
    <View marginTop="size-200" marginBottom="size-200" flex="none">
      <Card
        title="Advanced"
        collapsible
        defaultOpen={false}
        // Plain text rather than a collapsed preview, which is hidden from
        // assistive tech: the state is short, and part of the toggle's name.
        headerContent={
          <Text size="S" color="text-700">
            {scope.tracingEnabled ? "Tracing on" : "Tracing off"}
          </Text>
        }
        testId="project-evaluator-advanced-card"
      >
        <View padding="size-200">
          <Flex direction="column" gap="size-50">
            <Switch
              isSelected={scope.tracingEnabled}
              onChange={(tracingEnabled) =>
                onScopeChange({ ...scope, tracingEnabled })
              }
              aria-describedby={tracingDescriptionId}
            >
              <Label>Tracing</Label>
            </Switch>
            <Text id={tracingDescriptionId} size="S" color="text-500">
              {scope.tracingEnabled
                ? "Each evaluation stores a trace of its inputs, outputs, latency, and token cost, so you can analyze this evaluator's cost and performance and improve it."
                : "Evaluations store only their annotations. This saves storage, but this evaluator's cost, latency, and inputs are not recorded."}
            </Text>
          </Flex>
        </View>
      </Card>
    </View>
  );
};

/**
 * The left definition panel for an LLM project evaluator; the matching-record
 * test bench lives in {@link ProjectEvaluatorScopePanel} and the input
 * mapping in {@link ProjectEvaluatorInputMappingDock}, pinned under this.
 *
 * The layout mirrors the dataset evaluator form: name and description, then
 * target, sampling, and the record filter, then the prompt with the annotation
 * config, then the advanced settings.
 */
export const ProjectLlmEvaluatorFormSections = (
  scopeProps: ProjectEvaluatorScopeProps
) => {
  return (
    <>
      <EvaluatorNameAndDescriptionFields />
      <ProjectEvaluatorScopeSection {...scopeProps} />
      <LLMEvaluatorForm showInputMapping={false} />
      <ProjectEvaluatorAdvancedSection {...scopeProps} />
    </>
  );
};

/**
 * Where each declared variable is read from on the record, in the form's
 * {@link EvaluatorInputMappingDock}. Review found the section hard to
 * discover at the end of the scroll, and the mapping is what most often
 * blocks a save, so the dock counts the variables that have nothing to read
 * and reopens when one appears. With no variables declared it says what the
 * section is for instead.
 */
export const ProjectEvaluatorInputMappingDock = ({
  recordKind,
  requiredVariables,
  evaluatorKind,
  canDescribeInputs,
}: {
  recordKind: ProjectEvaluatorRecordKind;
  requiredVariables?: readonly string[];
  evaluatorKind: "prompt" | "code" | "decision";
  /** See {@link ProjectEvaluatorInputMapping}; defaults to true. */
  canDescribeInputs?: boolean;
}) => {
  const variables = useEvaluatorInputVariables();
  const unboundVariables = useUnboundRequiredVariables({
    variables,
    requiredVariables,
  });
  const inputMappingRevision = useEvaluatorStore(
    (state) => state.inputMappingRevision ?? 0
  );
  return (
    <EvaluatorInputMappingDock
      title={
        evaluatorKind === "prompt" ? "Map Prompt Variables" : "Input Mapping"
      }
      unboundCount={unboundVariables.length}
      testId="project-evaluator-mapping-dock"
    >
      {/* With nothing to map, the empty state says what the section is for
          instead. */}
      {variables.length > 0 ? (
        <Text size="S" color="text-500">
          {`Map evaluator variables to paths on the ${recordKind}. Unmapped input, output, and metadata read the ${recordKind} fields of the same name.`}
        </Text>
      ) : null}
      {/* Keyed so the rows rebuild against the new record kind rather than
          carrying the previous one's paths forward, and against a
          mapping PXI replaced rather than writing the old one back. */}
      <ProjectEvaluatorInputMapping
        key={`${recordKind}:${inputMappingRevision}`}
        recordKind={recordKind}
        requiredVariables={requiredVariables}
        canDescribeInputs={canDescribeInputs}
        emptyState={
          <CompactEmptyState
            icon={<Icon svg={<Icons.Plus />} />}
            description={
              evaluatorKind === "prompt"
                ? `Variables in the prompt appear here, each mapped to the ${recordKind} data it reads.`
                : evaluatorKind === "decision"
                  ? `Variables in the decision's state appear here, each mapped to the ${recordKind} data it reads.`
                  : `Parameters of the evaluator's function appear here, each mapped to the ${recordKind} data it reads.`
            }
          />
        }
      />
    </EvaluatorInputMappingDock>
  );
};

/**
 * The left definition panel for a code project evaluator. When authoring code
 * (`codeDefinition` given) it is laid out the same way as
 * {@link ProjectLlmEvaluatorFormSections}: name and description, then the
 * scope, then the code authoring fields. When attaching an existing evaluator
 * there is no name to edit, so a summary card of that evaluator stands in for
 * the name, and the scope follows it. The input mapping is docked under
 * either layout by {@link ProjectEvaluatorInputMappingDock}.
 */
export const ProjectCodeEvaluatorFormSections = ({
  codeEvaluatorName,
  codeDefinition,
  onFieldChange,
  ...scopeProps
}: ProjectEvaluatorScopeProps & {
  codeEvaluatorName?: string;
  /** Rendered as the definition section for an editable code evaluator. */
  codeDefinition?: ReactNode;
  /** Fires when the name or description changes. */
  onFieldChange?: () => void;
}) => {
  if (codeDefinition == null) {
    return (
      <>
        <ProjectEvaluatorAddExistingSummary evaluatorName={codeEvaluatorName} />
        <ProjectEvaluatorScopeSection {...scopeProps} />
        <ProjectEvaluatorAdvancedSection {...scopeProps} />
      </>
    );
  }
  return (
    <>
      <EvaluatorNameAndDescriptionFields
        onValueChange={onFieldChange}
        isNameRequired
        descriptionPlaceholder="e.g. code evaluator description"
      />
      <ProjectEvaluatorScopeSection {...scopeProps} />
      {codeDefinition}
      <ProjectEvaluatorAdvancedSection {...scopeProps} />
    </>
  );
};

/** Laid out like {@link ProjectCodeEvaluatorFormSections}. */
export const ProjectDecisionEvaluatorFormSections = ({
  draft,
  isDisabled,
  ...scopeProps
}: ProjectEvaluatorScopeProps & {
  draft: DecisionEvaluatorDraft;
  isDisabled?: boolean;
}) => {
  return (
    <>
      <EvaluatorNameAndDescriptionFields isNameRequired />
      <ProjectEvaluatorScopeSection {...scopeProps} />
      <DecisionEvaluatorForm
        draft={draft}
        isDisabled={isDisabled}
        scoringDescription="Turn each answer into the score this evaluator records, and which answers are good."
        showInputMapping={false}
      />
      <ProjectEvaluatorAdvancedSection {...scopeProps} />
    </>
  );
};

/** Read-only: adding an existing evaluator shares its definition, not a copy. */
const ProjectEvaluatorAddExistingSummary = ({
  evaluatorName,
}: {
  evaluatorName?: string;
}) => {
  return (
    <View marginBottom="size-200" flex="none">
      <Flex direction="column" gap="size-100">
        <EvaluatorSectionHeader
          title="Evaluator"
          description="Adds this same evaluator to the project. Edits to it apply everywhere it is used."
        />
        <View
          borderRadius="medium"
          borderWidth="thin"
          borderColor="default"
          padding="size-200"
        >
          <Heading level={3}>{evaluatorName}</Heading>
        </View>
      </Flex>
    </View>
  );
};
