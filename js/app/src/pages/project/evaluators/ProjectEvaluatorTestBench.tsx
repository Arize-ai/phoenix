import { css } from "@emotion/react";
import upperFirst from "lodash/upperFirst";
import type { ReactNode, TransitionStartFunction } from "react";
import {
  createContext,
  Suspense,
  useContext,
  useOptimistic,
  useState,
  useTransition,
} from "react";
import invariant from "tiny-invariant";

import { summarizeBenchEntry } from "@phoenix/agent/tools/projectEvaluatorBench/bench";
import {
  Button,
  Icon,
  Icons,
  ListBox,
  Popover,
  Select,
  SelectItem,
  SelectValue,
} from "@phoenix/components";
import { SelectChevronUpDownIcon } from "@phoenix/components/core/icon";
import {
  EvaluatorTestBench,
  EvaluatorTestBenchBulkTestButton,
  EvaluatorTestBenchFallback,
  EvaluatorTestBenchHeader,
  useEvaluatorTestBench,
} from "@phoenix/components/evaluators/testBench/EvaluatorTestBench";
import {
  formatRecordedRunSummary,
  type RecordedRunRow,
  summarizeRecordedRuns,
} from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";
import type { EvaluatorPreviewDefinition } from "@phoenix/components/evaluators/testBench/useEvaluatorPreviewRuns";
import { formatEvaluationTargetPlural } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { ProjectEvaluatorRecordInspector } from "@phoenix/pages/project/evaluators/ProjectEvaluatorRecordInspector";
import { ProjectEvaluatorRecordTable } from "@phoenix/pages/project/evaluators/ProjectEvaluatorRecordTable";
import type {
  ProjectEvaluatorRecordKind,
  ProjectEvaluatorTarget,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import { usePublishProjectEvaluatorBench } from "@phoenix/pages/project/evaluators/useProjectEvaluatorBenchRegistration";

/**
 * Labels read inside the sentence "12 spans matched in the …", so they are
 * lowercase phrases rather than titles.
 */
export const TIME_WINDOW_PRESETS = [
  { id: "1h", label: "last hour", ms: 3_600_000 },
  { id: "24h", label: "last 24 hours", ms: 86_400_000 },
  { id: "7d", label: "last 7 days", ms: 7 * 86_400_000 },
  { id: "30d", label: "last 30 days", ms: 30 * 86_400_000 },
] as const;

const isTimeWindowPresetId = (value: string): value is TimeWindowPresetId =>
  TIME_WINDOW_PRESETS.some(({ id }) => id === value);

export type TimeWindowPresetId = (typeof TIME_WINDOW_PRESETS)[number]["id"];

/**
 * `startIso` is computed once when the preset is chosen so re-renders do not
 * shift the window and refire the queries.
 */
export type TimeWindow = {
  presetId: TimeWindowPresetId;
  startIso: string;
};

export function makeTimeWindow(presetId: TimeWindowPresetId): TimeWindow {
  const preset = TIME_WINDOW_PRESETS.find(({ id }) => id === presetId);
  invariant(preset, `unknown time window preset: ${presetId}`);
  return {
    presetId,
    startIso: new Date(Date.now() - preset.ms).toISOString(),
  };
}

type ProjectEvaluatorPreviewContextValue = {
  /** The window the preview queries read. */
  timeWindow: TimeWindow;
  /** The window the picker shows: the new one while its records load. */
  optimisticTimeWindow: TimeWindow;
  setTimeWindow: (timeWindow: TimeWindow) => void;
  /**
   * True while a change to what the preview lists, a new window or filter,
   * is loading. The bench keeps its header in place and shows its loading
   * state below it.
   */
  isPending: boolean;
  /** Marks a change to what the preview lists, so `isPending` follows it. */
  startTransition: TransitionStartFunction;
};

const ProjectEvaluatorPreviewContext =
  createContext<ProjectEvaluatorPreviewContextValue | null>(null);

/**
 * Lives above the form's Suspense boundary so its retries keep the window.
 * Every change to what the preview lists goes through its one transition,
 * so the form and the bench beside it agree on whether the records are
 * loading.
 */
export function ProjectEvaluatorPreviewProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [timeWindow, setCommittedTimeWindow] = useState(() =>
    makeTimeWindow("7d")
  );
  const [optimisticTimeWindow, setOptimisticTimeWindow] =
    useOptimistic(timeWindow);
  const [isPending, startTransition] = useTransition();
  const setTimeWindow = (next: TimeWindow) => {
    startTransition(() => {
      setOptimisticTimeWindow(next);
      setCommittedTimeWindow(next);
    });
  };
  return (
    <ProjectEvaluatorPreviewContext
      value={{
        timeWindow,
        optimisticTimeWindow,
        setTimeWindow,
        isPending,
        startTransition,
      }}
    >
      {children}
    </ProjectEvaluatorPreviewContext>
  );
}

export function useProjectEvaluatorPreview() {
  const value = useContext(ProjectEvaluatorPreviewContext);
  invariant(
    value,
    "useProjectEvaluatorPreview must be used within ProjectEvaluatorPreviewProvider"
  );
  return value;
}

/** What the bench's header needs before and after the records load. */
export type TestBenchHeaderProps = {
  targetType: ProjectEvaluatorTarget;
  /**
   * The matched-count phrase, ending where the time window picker takes
   * over: "12 spans matched in the". It loads and suspends on its own.
   */
  countLine: ReactNode;
};

/**
 * The right pane of the project evaluator form: the records in scope, one
 * per row, with a docked inspector for the focused one. It answers three
 * questions before the evaluator is saved: what the scope catches, what the
 * evaluator receives from each record, and what it returns.
 */
export function ProjectEvaluatorTestBench({
  rows,
  filterCondition,
  recordKind,
  hasMore,
  isLoadingMore,
  onLoadMore,
  requiredVariables,
  targetType,
  countLine,
  ...definition
}: TestBenchHeaderProps &
  Omit<EvaluatorPreviewDefinition, "builtInEvaluatorId"> & {
    rows: RecordedRunRow[];
    /** The scope's filter these rows were listed for. */
    filterCondition: string;
    recordKind: ProjectEvaluatorRecordKind;
    hasMore: boolean;
    isLoadingMore: boolean;
    onLoadMore: () => void;
    requiredVariables?: string[];
  }) {
  // `undefined` is no explicit choice yet (the newest row is focused); a key
  // that has since left the list falls back the same way.
  const [focusedKey, setFocusedKey] = useState<string | undefined>(undefined);
  const { isPending, timeWindow } = useProjectEvaluatorPreview();
  const {
    entries,
    runnableEntries,
    focusedEntry,
    inputMapping,
    runOnRows,
    runError,
    isRunnable,
    runBlocker,
  } = useEvaluatorTestBench({
    ...definition,
    rows,
    recordKind,
    focusedKey,
    requiredVariables,
  });
  const hasAnyRun = entries.some(({ run }) => run != null);
  usePublishProjectEvaluatorBench({
    targetType,
    filterCondition,
    getEntries: () => entries,
    getSnapshot: () => ({
      targetType,
      recordKind,
      timeWindow: timeWindow.presetId,
      records: entries.map(summarizeBenchEntry),
      hasMore,
      runBlocker,
    }),
    runEntries: (selected) => {
      // Focus the first record run, so the inspector shows what PXI tested.
      if (selected[0]) {
        setFocusedKey(selected[0].row.key);
      }
      return runOnRows(selected.map(({ row }) => row));
    },
  });
  return (
    <EvaluatorTestBench
      testId="project-evaluator-test-bench"
      isPending={isPending}
      loadingLabel={`Loading ${formatEvaluationTargetPlural(targetType)}`}
      header={
        <ProjectTestBenchHeader
          targetType={targetType}
          countLine={countLine}
          summaryParts={[
            hasMore ? `showing the ${rows.length} most recent` : null,
            hasAnyRun
              ? formatRecordedRunSummary(summarizeRecordedRuns(entries))
              : null,
            "previews are not saved to the project",
          ]}
          blocker={runBlocker}
          runError={runError}
          action={
            <EvaluatorTestBenchBulkTestButton
              entries={entries}
              runnableEntries={runnableEntries}
              isDisabled={isPending || !isRunnable}
              onPress={() =>
                void runOnRows(runnableEntries.map(({ row }) => row))
              }
            />
          }
        />
      }
      records={
        <ProjectEvaluatorRecordTable
          entries={entries}
          recordKind={recordKind}
          focusedRowKey={focusedEntry?.row.key ?? null}
          onFocusRow={setFocusedKey}
          isRunnable={isRunnable}
          runBlocker={runBlocker}
          onRunRow={(row) => void runOnRows([row])}
          hasMore={hasMore}
          isLoadingMore={isLoadingMore}
          onLoadMore={onLoadMore}
        />
      }
      inspector={
        focusedEntry ? (
          <ProjectEvaluatorRecordInspector
            entry={focusedEntry}
            recordKind={recordKind}
            inputMapping={inputMapping}
            requiredVariables={requiredVariables}
            isRunnable={isRunnable}
            runBlocker={runBlocker}
            onRun={() => void runOnRows([focusedEntry.row])}
          />
        ) : null
      }
    />
  );
}

/** The bench while its records load: the same header, and a disabled test button. */
export function ProjectEvaluatorTestBenchFallback({
  targetType,
  countLine,
}: TestBenchHeaderProps) {
  return (
    <EvaluatorTestBenchFallback
      loadingLabel={`Loading ${formatEvaluationTargetPlural(targetType)}`}
      header={
        <ProjectTestBenchHeader
          targetType={targetType}
          countLine={countLine}
          summaryParts={[]}
          blocker={null}
          action={
            <Button
              size="S"
              variant="primary"
              leadingVisual={<Icon svg={<Icons.Play />} />}
              isDisabled
            >
              Test all
            </Button>
          }
        />
      }
    />
  );
}

/**
 * The bench's header, whose summary line starts with how many records the
 * scope matches over the preview window. While a new window or filter loads,
 * the line says it is counting and leaves out the rest.
 */
function ProjectTestBenchHeader({
  targetType,
  countLine,
  summaryParts,
  blocker,
  runError,
  action,
}: TestBenchHeaderProps & {
  summaryParts: readonly (string | null)[];
  blocker: string | null;
  runError?: string | null;
  action: ReactNode;
}) {
  const records = formatEvaluationTargetPlural(targetType);
  const { optimisticTimeWindow, setTimeWindow, isPending } =
    useProjectEvaluatorPreview();
  const countingLine = <>Counting matching {records} in the</>;
  return (
    <EvaluatorTestBenchHeader
      title={`${upperFirst(records)} in scope`}
      summaryLead={
        <>
          {isPending ? (
            countingLine
          ) : (
            <Suspense fallback={countingLine}>{countLine}</Suspense>
          )}{" "}
          <TimeWindowSelect
            value={optimisticTimeWindow.presetId}
            onChange={setTimeWindow}
          />
        </>
      }
      summaryParts={isPending ? [] : summaryParts}
      blocker={blocker}
      runError={runError}
      action={action}
    />
  );
}

/**
 * The preview window, as a word in the count sentence rather than a control
 * beside the test button: it changes what the bench lists, never what the
 * evaluator is saved with, and the project page behind the dialog already
 * has a time picker that means something else.
 */
function TimeWindowSelect({
  value,
  onChange,
}: {
  value: TimeWindowPresetId;
  onChange: (timeWindow: TimeWindow) => void;
}) {
  return (
    <Select
      aria-label="Preview window"
      size="S"
      css={inlineSelectCSS}
      selectedKey={value}
      onSelectionChange={(key) => {
        if (typeof key === "string" && isTimeWindowPresetId(key)) {
          onChange(makeTimeWindow(key));
        }
      }}
    >
      <Button variant="quiet" size="S">
        <SelectValue />
        <SelectChevronUpDownIcon />
      </Button>
      <Popover>
        <ListBox>
          {TIME_WINDOW_PRESETS.map((preset) => (
            <SelectItem key={preset.id} id={preset.id} textValue={preset.label}>
              {preset.label}
            </SelectItem>
          ))}
        </ListBox>
      </Popover>
    </Select>
  );
}

const inlineSelectCSS = css`
  display: inline-flex;
  vertical-align: baseline;
  width: auto;
  // Sits inside a sentence of S text: no field chrome, no extra height.
  button {
    min-height: 0;
    height: auto;
    padding: 0 var(--global-dimension-size-25);
    font-size: inherit;
    line-height: inherit;
    font-weight: 600;
    color: var(--global-text-color-700);
    text-decoration: underline dotted;
    text-underline-offset: 3px;
  }
`;
