import type { ComponentProps, ReactNode } from "react";
import { useId } from "react";

import {
  Card,
  Flex,
  Heading,
  Label,
  Switch,
  Text,
  View,
} from "@phoenix/components";
import { DecisionEvaluatorForm } from "@phoenix/components/evaluators/decision/DecisionEvaluatorForm";
import type { DecisionEvaluatorDraft } from "@phoenix/components/evaluators/decision/useDecisionEvaluatorDraft";
import { EvaluatorRecordInputMappingDock } from "@phoenix/components/evaluators/EvaluatorInputMappingDock";
import { EvaluatorNameAndDescriptionFields } from "@phoenix/components/evaluators/EvaluatorNameAndDescriptionFields";
import { EvaluatorSectionHeader } from "@phoenix/components/evaluators/EvaluatorSectionHeader";
import { LLMEvaluatorForm } from "@phoenix/components/evaluators/LLMEvaluatorForm";
import { formatEvaluationTargetPlural } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { ProjectEvaluatorScopeFieldGroup } from "@phoenix/pages/project/evaluators/ProjectEvaluatorScopeFields";
import {
  dropOtherRecordKindPathMappings,
  type ProjectEvaluatorScope,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import type { ProjectEvaluatorRecordKind } from "@phoenix/types";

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
      <EvaluatorNameAndDescriptionFields isNameRequired />
      <ProjectEvaluatorScopeSection {...scopeProps} />
      <LLMEvaluatorForm />
      <ProjectEvaluatorAdvancedSection {...scopeProps} />
    </>
  );
};

/**
 * The {@link EvaluatorRecordInputMappingDock} of a project evaluator form. A
 * project evaluator can be moved to another record kind, so the saved
 * mapping is cleared of paths into the previous kind's metadata.
 */
export const ProjectEvaluatorInputMappingDock = (
  props: Omit<
    ComponentProps<typeof EvaluatorRecordInputMappingDock>,
    "recordKind" | "filterInitialMapping"
  > & { recordKind: ProjectEvaluatorRecordKind }
) => {
  return (
    <EvaluatorRecordInputMappingDock
      {...props}
      filterInitialMapping={(inputMapping) =>
        dropOtherRecordKindPathMappings(inputMapping, props.recordKind)
      }
    />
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
