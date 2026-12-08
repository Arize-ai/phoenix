import { css } from "@emotion/react";
import { Suspense, useContext, useEffect, useState } from "react";

import {
  Flex,
  Input,
  NumberField,
  SegmentedControl,
  SegmentedControlItem,
  Slider,
  SliderNumberField,
  Text,
} from "@phoenix/components";
import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";
import { formatEvaluationTarget } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { UncommittedFilterContext } from "@phoenix/pages/project/evaluators/ProjectEvaluatorSlideover";
import { useProjectEvaluatorPreview } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTestBench";
import {
  dropOtherRecordKindPathMappings,
  getDefaultProjectEvaluatorFilterCondition,
  hasEvaluationDelay,
  isProjectEvaluatorTarget,
  MIN_EVALUATION_DELAY_SECONDS,
  PROJECT_EVALUATOR_TARGETS,
  toEvaluatorRecordKind,
  toProjectEvaluatorSamplingFraction,
  type ProjectEvaluatorScope,
  type ProjectEvaluatorTarget,
  withProjectEvaluatorTarget,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import { useProjectEvaluatorScopeRegistration } from "@phoenix/pages/project/evaluators/useProjectEvaluatorScopeRegistration";
import {
  EMPTY_SESSION_FILTER_VOCABULARY,
  SessionFilterConditionFieldCore,
  type SessionFilterConditionFieldCoreProps,
  useSessionFilterVocabulary,
} from "@phoenix/pages/project/SessionFilterConditionField";
import {
  SpanFilterConditionFieldCore,
  type SpanFilterValidConditionArgs,
} from "@phoenix/pages/project/SpanFilterConditionField";
import {
  EMPTY_TRACE_FILTER_VOCABULARY,
  TraceFilterConditionFieldCore,
  type TraceFilterConditionFieldCoreProps,
  useTraceFilterVocabulary,
} from "@phoenix/pages/project/TraceFilterConditionField";
import type { ProjectEvaluatorRecordKind } from "@phoenix/types";
import { assertUnreachable } from "@phoenix/typeUtils";

/** The target, sampling, delay, and filter fields wired to a scope object. */
export const ProjectEvaluatorScopeFieldGroup = ({
  projectId,
  scope,
  onScopeChange,
  onFilterValidityChange,
  isTargetDisabled = false,
}: {
  projectId: string;
  scope: ProjectEvaluatorScope;
  onScopeChange: (scope: ProjectEvaluatorScope) => void;
  onFilterValidityChange?: (isValid: boolean) => void;
  isTargetDisabled?: boolean;
}) => {
  const isDelayedTarget = hasEvaluationDelay(scope.targetType);
  const evaluatorStore = useEvaluatorStoreInstance();
  const { startTransition: startPreviewTransition } =
    useProjectEvaluatorPreview();
  // Each target speaks its own filter language, so a switch cannot carry the
  // condition across. It is kept here instead and restored on the way back,
  // so a span filter the author wrote survives a look at the session level.
  const [filterByTarget, setFilterByTarget] = useState<
    Partial<Record<ProjectEvaluatorTarget, string>>
  >({});
  // Bumped when PXI writes the scope, so the filter field, which keeps its
  // own draft of the condition, remounts on the value it was given.
  const [filterRevision, setFilterRevision] = useState(0);
  /** Every scope change goes through here, from the fields or from PXI. */
  const applyScope = (next: ProjectEvaluatorScope) => {
    if (next.targetType !== scope.targetType) {
      setFilterByTarget((current) => ({
        ...current,
        [scope.targetType]: scope.filterCondition,
      }));
      const recordKind = toEvaluatorRecordKind(next.targetType);
      if (recordKind !== toEvaluatorRecordKind(scope.targetType)) {
        const state = evaluatorStore.getState();
        state.setEvaluatorRecordKind(recordKind);
        state.setPathMapping(
          dropOtherRecordKindPathMappings(
            state.evaluator.inputMapping,
            recordKind
          ).pathMapping
        );
      }
    }
    onScopeChange(next);
  };
  const handleTargetChange = (targetType: ProjectEvaluatorTarget) => {
    if (targetType === scope.targetType) {
      return;
    }
    const next = withProjectEvaluatorTarget({ scope, targetType });
    applyScope({
      ...next,
      filterCondition: filterByTarget[targetType] ?? next.filterCondition,
    });
  };
  useProjectEvaluatorScopeRegistration({
    projectId,
    scope,
    isTargetEditable: !isTargetDisabled,
    rememberedFilters: filterByTarget,
    applyScope: (next) => {
      applyScope(next);
      if (next.filterCondition !== scope.filterCondition) {
        setFilterRevision((revision) => revision + 1);
      }
    },
  });
  const rememberedFilters = PROJECT_EVALUATOR_TARGETS.filter(
    (target) =>
      target !== scope.targetType &&
      (filterByTarget[target] ?? "").trim() !== "" &&
      filterByTarget[target] !==
        getDefaultProjectEvaluatorFilterCondition(target)
  );
  return (
    <Flex direction="column" gap="size-200">
      <Flex direction="row" gap="size-400" wrap alignItems="start">
        <ProjectEvaluatorTargetField
          value={scope.targetType}
          onChange={handleTargetChange}
          isDisabled={isTargetDisabled}
        />
        <ProjectEvaluatorSamplingField
          // A filled slider takes the whole row, which would wrap the delay
          // field onto a line of its own.
          fill={!isDelayedTarget}
          value={scope.samplingRate}
          onChange={(samplingRate) => onScopeChange({ ...scope, samplingRate })}
        />
        {isDelayedTarget ? (
          <ProjectEvaluatorEvaluationDelayField
            value={scope.evaluationDelaySeconds}
            onChange={(evaluationDelaySeconds) =>
              onScopeChange({ ...scope, evaluationDelaySeconds })
            }
          />
        ) : null}
      </Flex>
      {isDelayedTarget ? (
        <Text size="XS" color="text-500">
          {`${formatEvaluationTarget(scope.targetType)}s are evaluated after this many seconds of inactivity.`}
        </Text>
      ) : null}
      {/* Remounted per target so the draft condition does not survive a switch
          into a language that cannot parse it, and when PXI sets the filter. */}
      <ProjectEvaluatorFilterField
        key={`${scope.targetType}:${filterRevision}`}
        projectId={projectId}
        targetType={scope.targetType}
        value={scope.filterCondition}
        onChange={(filterCondition) =>
          startPreviewTransition(() =>
            onScopeChange({ ...scope, filterCondition })
          )
        }
        onValidityChange={onFilterValidityChange}
      />
      {rememberedFilters.length > 0 ? (
        <Text size="XS" color="text-500">
          {`Your ${rememberedFilters
            .map((target) => formatEvaluationTarget(target).toLowerCase())
            .join(" and ")} filter is kept and comes back if you switch back.`}
        </Text>
      ) : null}
    </Flex>
  );
};

const ProjectEvaluatorEvaluationDelayField = ({
  value,
  onChange,
}: {
  value: number;
  onChange: (evaluationDelaySeconds: number) => void;
}) => {
  return (
    <Flex direction="column" gap="size-50">
      <Text size="XS" weight="heavy" color="text-700">
        Evaluation delay (sec)
      </Text>
      {/* Stays at the default M size so it lines up with the segmented
          control, slider, and select sharing this row. */}
      <NumberField
        aria-label="Evaluation delay in seconds"
        step={1}
        minValue={MIN_EVALUATION_DELAY_SECONDS}
        value={value}
        onChange={onChange}
        css={css`
          width: 140px;
        `}
      >
        <Input />
      </NumberField>
    </Flex>
  );
};

const AUTHORABLE_PROJECT_EVALUATOR_TARGETS = [
  "SPAN",
  "TRACE",
  "SESSION",
] as const satisfies readonly ProjectEvaluatorTarget[];

const ProjectEvaluatorTargetField = ({
  value,
  onChange,
  isDisabled = false,
}: {
  value: ProjectEvaluatorTarget;
  onChange: (target: ProjectEvaluatorTarget) => void;
  isDisabled?: boolean;
}) => {
  return (
    <Flex direction="column" gap="size-50" flex="none">
      <Text size="XS" weight="heavy" color="text-700">
        Target
      </Text>
      <SegmentedControl
        aria-label="Evaluator target"
        selectedKey={value}
        onSelectionChange={(key) => {
          if (typeof key === "string" && isProjectEvaluatorTarget(key)) {
            onChange(key);
          }
        }}
      >
        {AUTHORABLE_PROJECT_EVALUATOR_TARGETS.map((target) => (
          <SegmentedControlItem
            key={target}
            id={target}
            isDisabled={isDisabled}
          >
            {formatEvaluationTarget(target)}
          </SegmentedControlItem>
        ))}
      </SegmentedControl>
    </Flex>
  );
};

const ProjectEvaluatorSamplingField = ({
  value,
  onChange,
  fill = false,
}: {
  /** Sampling rate as a fraction in [0, 1]. */
  value: number;
  onChange: (samplingRate: number) => void;
  /** Grow to fill the row instead of the default fixed track width. */
  fill?: boolean;
}) => {
  return (
    <Flex direction="column" gap="size-50" flex={fill ? "1 1 auto" : undefined}>
      <Text size="XS" weight="heavy" color="text-700">
        Sampling
      </Text>
      <Slider
        aria-label="Sampling rate"
        css={fill ? samplingSliderFillCSS : samplingSliderCSS}
        minValue={0}
        maxValue={100}
        step={1}
        value={Math.round(value * 100)}
        onChange={(samplingRatePercent) =>
          onChange(toProjectEvaluatorSamplingFraction(samplingRatePercent))
        }
        thumbLabels={["Sampling rate percentage"]}
      >
        <SliderNumberField
          aria-label="Sampling rate percentage"
          formatOptions={{
            style: "unit",
            unit: "percent",
            unitDisplay: "narrow",
          }}
        />
      </Slider>
    </Flex>
  );
};

const samplingSliderCSS = css`
  grid-template-areas: "track output";
  grid-template-columns: 1fr auto;
  align-items: center;
  /* Match the specificity of the base component's orientation rule, which
     otherwise wins with width: 100% and collapses the track. */
  &[data-orientation="horizontal"] {
    width: 220px;
    height: var(--global-input-height-m);
  }
  .slider__output {
    display: flex;
    align-items: center;
    min-height: 0;
  }
  /* The base slider styles this input under an orientation-qualified selector;
     restate that qualification so these later, equal-specificity rules win. */
  &[data-orientation="horizontal"] .slider__number-field .react-aria-Input {
    margin-bottom: 0;
    height: var(--global-input-height-m);
  }
`;

const samplingSliderFillCSS = css`
  ${samplingSliderCSS};
  &[data-orientation="horizontal"] {
    width: 100%;
    min-width: 220px;
  }
`;

/**
 * The filter for whichever records the target names, with its own draft state:
 * only validated conditions are lifted into the committed scope via `onChange`.
 */
const ProjectEvaluatorFilterField = ({
  projectId,
  targetType,
  value,
  onChange,
  onValidityChange,
}: {
  projectId: string;
  /** Picks the filter language, and names the records in the label and hint. */
  targetType: ProjectEvaluatorTarget;
  value: string;
  onChange: (filterCondition: string) => void;
  onValidityChange?: (isValid: boolean) => void;
}) => {
  const { language, label, placeholder, emptyHint } =
    FILTER_FIELDS_BY_TARGET[targetType];
  const [draft, setDraft] = useState(value);
  const hasUncommittedFilterRef = useContext(UncommittedFilterContext);
  const hasUncommittedFilter = draft !== value;
  useEffect(() => {
    if (hasUncommittedFilterRef == null) {
      return undefined;
    }
    hasUncommittedFilterRef.current = hasUncommittedFilter;
    return () => {
      hasUncommittedFilterRef.current = false;
    };
  }, [hasUncommittedFilterRef, hasUncommittedFilter]);
  const applyValidCondition = (filterCondition: string) => {
    if (filterCondition === value) {
      return;
    }
    onChange(filterCondition);
  };
  const editor = () => {
    switch (language) {
      case "session":
        return (
          <SessionScopeFilterField
            projectId={projectId}
            filterCondition={draft}
            onFilterConditionChange={setDraft}
            onValidCondition={({ condition }) => applyValidCondition(condition)}
            onValidityChange={onValidityChange}
            placeholder={placeholder}
          />
        );
      case "trace":
        return (
          <TraceScopeFilterField
            projectId={projectId}
            filterCondition={draft}
            onFilterConditionChange={setDraft}
            onValidCondition={({ condition }) => applyValidCondition(condition)}
            onValidityChange={onValidityChange}
            placeholder={placeholder}
          />
        );
      case "span":
        return (
          <SpanFilterConditionFieldCore
            projectId={projectId}
            filterCondition={draft}
            onFilterConditionChange={setDraft}
            onValidCondition={({ condition }: SpanFilterValidConditionArgs) =>
              applyValidCondition(condition)
            }
            onValidityChange={onValidityChange}
            placeholder={placeholder}
          />
        );
      default:
        return assertUnreachable(language);
    }
  };
  return (
    <Flex direction="column" gap="size-50">
      <Text size="XS" weight="heavy" color="text-700">
        {label}
      </Text>
      {editor()}
      <Text size="XS" color="text-500">
        {emptyHint}
      </Text>
    </Flex>
  );
};

type ProjectEvaluatorFilterField = {
  /** The filter language the field parses, which also picks its editor. */
  language: ProjectEvaluatorRecordKind;
  label: string;
  /**
   * Must read as "nothing applied" at a glance: a bare expression here is
   * indistinguishable from a real filter, so the example sits behind a
   * "No filter" lead-in.
   */
  placeholder: string;
  /** What an empty condition evaluates, said in the records' own noun. */
  emptyHint: string;
};

const FILTER_FIELDS_BY_TARGET: Record<
  ProjectEvaluatorTarget,
  ProjectEvaluatorFilterField
> = {
  SPAN: {
    language: "span",
    label: "Span filter",
    placeholder: "Filter spans (e.g. span_kind == 'LLM')",
    emptyHint: "Leave empty to evaluate every span.",
  },
  TRACE: {
    language: "trace",
    label: "Trace filter",
    placeholder: "Filter traces (e.g. num_spans >= 5)",
    emptyHint: "Leave empty to evaluate every trace.",
  },
  SESSION: {
    language: "session",
    label: "Session filter",
    placeholder: "Filter sessions (e.g. num_traces >= 5)",
    emptyHint: "Leave empty to evaluate every session.",
  },
};

/**
 * Autocomplete data must not gate the field, so it filters with an empty
 * vocabulary until the project's vocabulary arrives.
 */
function SessionScopeFilterField(
  props: Omit<SessionFilterConditionFieldCoreProps, "vocabulary">
) {
  return (
    <Suspense
      fallback={
        <SessionFilterConditionFieldCore
          {...props}
          vocabulary={EMPTY_SESSION_FILTER_VOCABULARY}
        />
      }
    >
      <SessionScopeFilterFieldWithVocabulary {...props} />
    </Suspense>
  );
}

function SessionScopeFilterFieldWithVocabulary(
  props: Omit<SessionFilterConditionFieldCoreProps, "vocabulary">
) {
  const vocabulary = useSessionFilterVocabulary(props.projectId);
  return <SessionFilterConditionFieldCore {...props} vocabulary={vocabulary} />;
}

function TraceScopeFilterField(
  props: Omit<TraceFilterConditionFieldCoreProps, "vocabulary">
) {
  return (
    <Suspense
      fallback={
        <TraceFilterConditionFieldCore
          {...props}
          vocabulary={EMPTY_TRACE_FILTER_VOCABULARY}
        />
      }
    >
      <TraceScopeFilterFieldWithVocabulary {...props} />
    </Suspense>
  );
}

function TraceScopeFilterFieldWithVocabulary(
  props: Omit<TraceFilterConditionFieldCoreProps, "vocabulary">
) {
  const vocabulary = useTraceFilterVocabulary(props.projectId);
  return <TraceFilterConditionFieldCore {...props} vocabulary={vocabulary} />;
}
