import { useCallback } from "react";
import { useHotkeys } from "react-hotkeys-hook";
import { useSearchParams } from "react-router";

import {
  Button,
  Icon,
  Icons,
  Keyboard,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
  VisuallyHidden,
} from "@phoenix/components";
import { getDecisionValidationError } from "@phoenix/components/playground/decisionUtils";
import type { TemplateFormat } from "@phoenix/components/templateEditor/types";
import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { useModifierKey } from "@phoenix/hooks/useModifierKey";
import {
  getPlaygroundMode,
  isDecisionInstance,
} from "@phoenix/store/playground";
import { getPlaygroundInstancesWithDecisionPrompts } from "@phoenix/store/playground/selectors";
import type {
  DecisionPromptDraft,
  PlaygroundNormalizedInstance,
} from "@phoenix/store/playground/types";

import { DisabledButtonTooltip } from "./DisabledButtonTooltip";
import { usePlaygroundExampleEditing } from "./examplesEditing";
import { resolvePlaygroundDatasetId } from "./playgroundURLSearchParamsUtils";
import { useCancelPlaygroundRun } from "./useCancelPlaygroundRun";

const EVALUATORS_NEED_A_DATASET = "Select a dataset to run evaluators";
const EXAMPLES_ARE_BEING_EDITED = "Save or cancel the example edits to run";
const NO_TASKS_TO_RUN = "Create or open a task to run";
/** Instance labels match the A, B, C shown in each instance header. */
function getInstanceLabel(index: number): string {
  return String.fromCharCode("A".charCodeAt(0) + index);
}

/** The first reason a decision instance cannot run, or null when all can. */
function getInvalidDecisionReason({
  instances,
  templateFormat,
}: {
  instances: readonly (Pick<PlaygroundNormalizedInstance, "model" | "task"> & {
    decisionPrompt: DecisionPromptDraft | null | undefined;
  })[];
  templateFormat: TemplateFormat;
}): string | null {
  for (const [index, instance] of instances.entries()) {
    if (!isDecisionInstance(instance)) continue;
    const label = getInstanceLabel(index);
    if (!instance.model.modelName?.trim()) {
      return `Instance ${label}: pick a decision model.`;
    }
    const problem = instance.decisionPrompt
      ? getDecisionValidationError({
          draft: instance.decisionPrompt,
          templateFormat,
        })
      : "no decision prompt";
    if (problem) return `Instance ${label}: ${problem}`;
  }
  return null;
}

export function PlaygroundRunButton() {
  const modifierKey = useModifierKey();
  const cancelPlaygroundRun = useCancelPlaygroundRun();
  const { runPlaygroundInstances, cancelPlaygroundInstances, instances } =
    usePlaygroundContext((state) => ({
      runPlaygroundInstances: state.runPlaygroundInstances,
      cancelPlaygroundInstances: state.cancelPlaygroundInstances,
      instances: state.instances,
    }));
  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );
  // A recorded dataset run keeps going on the server when the browser lets go
  // of it, so Stop waits for the experiment ids it has to stop.
  const isAwaitingRunExperiments = usePlaygroundContext(
    (state) =>
      state.runExampleIds == null &&
      state.instances.some(
        (instance) =>
          instance.activeRunId != null && instance.experiment == null
      )
  );
  // An invalid decision prompt is refused with its first problem as the
  // reason, since the error may sit in a collapsed card.
  const blockedReason = usePlaygroundContext((state) =>
    getInvalidDecisionReason({
      instances: getPlaygroundInstancesWithDecisionPrompts(state),
      templateFormat: state.templateFormat,
    })
  );

  const isJudgingRole = usePlaygroundContext(
    (state) => getPlaygroundMode(state.instances) === "evaluator"
  );

  const recordExperiments = usePlaygroundContext(
    (state) => state.recordExperiments
  );

  const [searchParams] = useSearchParams();
  const storeDatasetId = usePlaygroundContext((state) => state.datasetId);

  const hasDataset =
    resolvePlaygroundDatasetId({ searchParams, storeDatasetId }) != null;
  const canStop = !hasDataset || !isAwaitingRunExperiments;

  const isEditingExamples = usePlaygroundExampleEditing(
    (session) => session.mode !== "read"
  );

  const hasInstances = instances.length > 0;

  // Evaluators judge dataset examples; prompts can also run on manual input.
  // Neither runs while the examples are being edited: the server would judge
  // the saved examples, not the ones on screen.
  const canRun =
    hasInstances &&
    (!isJudgingRole || hasDataset) &&
    !isEditingExamples &&
    blockedReason == null;

  const toggleRunning = useCallback(() => {
    if (isRunning) {
      if (canStop) {
        cancelPlaygroundRun({ instances, cancelPlaygroundInstances });
      }
    } else if (canRun && blockedReason == null) {
      runPlaygroundInstances();
    }
  }, [
    blockedReason,
    isRunning,
    canRun,
    canStop,
    cancelPlaygroundInstances,
    cancelPlaygroundRun,
    runPlaygroundInstances,
    instances,
  ]);
  useHotkeys(
    "mod+enter",
    (e) => {
      e.preventDefault();
      e.stopPropagation();
      toggleRunning();
    },
    {
      enableOnFormTags: true,
      enableOnContentEditable: true,
      preventDefault: true,
    }
  );

  const button = (
    <Button
      data-testid="playground-run-button"
      variant="primary"
      leadingVisual={
        <Icon svg={isRunning ? <Icons.Loading /> : <Icons.PlayCircle />} />
      }
      size="S"
      isDisabled={isRunning ? !canStop : !canRun}
      onPress={() => {
        toggleRunning();
      }}
      trailingVisual={
        <Keyboard>
          <VisuallyHidden>{modifierKey}</VisuallyHidden>
          <span aria-hidden="true">{modifierKey === "Cmd" ? "⌘" : "Ctrl"}</span>
          <VisuallyHidden>enter</VisuallyHidden>
          <span aria-hidden="true">⏎</span>
        </Keyboard>
      }
    >
      {isRunning ? "Stop" : "Run"}
    </Button>
  );

  if (!canRun && !isRunning) {
    let disabledReason = EVALUATORS_NEED_A_DATASET;
    if (!hasInstances) {
      disabledReason = NO_TASKS_TO_RUN;
    } else if (isEditingExamples) {
      disabledReason = EXAMPLES_ARE_BEING_EDITED;
    } else if (blockedReason != null) {
      disabledReason = blockedReason;
    }
    return (
      <DisabledButtonTooltip label="Run" reason={disabledReason}>
        {button}
      </DisabledButtonTooltip>
    );
  }

  return (
    <TooltipTrigger>
      {button}
      <Tooltip>
        <TooltipArrow />
        {getRunTooltip({ isRunning, hasDataset, recordExperiments })}
      </Tooltip>
    </TooltipTrigger>
  );
}

/** What pressing the button does right now, in a sentence or two. */
function getRunTooltip({
  isRunning,
  hasDataset,
  recordExperiments,
}: {
  isRunning: boolean;
  hasDataset: boolean;
  recordExperiments: boolean;
}): string {
  if (isRunning) {
    return "Stop the running experiments.";
  }

  if (!hasDataset) {
    return "Run every prompt on the inputs.";
  }

  return recordExperiments
    ? "Run every task over the dataset. Recorded."
    : "Run every task over the dataset. Not recorded.";
}
