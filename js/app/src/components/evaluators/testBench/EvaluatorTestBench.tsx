import { css } from "@emotion/react";
import type { ReactNode } from "react";
import { Activity, Fragment } from "react";
import { Group, Panel } from "react-resizable-panels";

import {
  Alert,
  Button,
  EdgeFade,
  Flex,
  Heading,
  Icon,
  Icons,
  Skeleton,
  Text,
} from "@phoenix/components";
import { useEvaluatorInputVariables } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/useEvaluatorInputVariables";
import { getRecordMappingDiagnostics } from "@phoenix/components/evaluators/evaluatorMappingDiagnostics";
import {
  EvaluatorPreviewOutputConfigsProvider,
  useEvaluatorPreviewOutputConfigs,
} from "@phoenix/components/evaluators/EvaluatorPreviewOutputConfigsContext";
import {
  formatBulkTestLabel,
  getRecordedRunResultState,
  isRecordedRunEntryRunnable,
  type RecordedRunEntry,
  type RecordedRunRow,
} from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";
import { useEvaluatorMappingSourceBoundToRow } from "@phoenix/components/evaluators/testBench/useEvaluatorMappingSourceBoundToRow";
import {
  type EvaluatorPreviewDefinition,
  fingerprintRowRun,
  selectPreviewEvaluatorName,
  useEvaluatorPreviewRuns,
} from "@phoenix/components/evaluators/testBench/useEvaluatorPreviewRuns";
import {
  GRIP_RESIZE_TARGET_MINIMUM_SIZE,
  GripResizeHandle,
} from "@phoenix/components/resize";
import { TableSkeleton } from "@phoenix/components/table";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import type { EvaluatorRecordKind } from "@phoenix/types";

/**
 * The records a test bench lists, each with its mapping checked against it
 * and its preview run attached, and the runs that test them.
 *
 * The focused row is also the mapping source, so the input mapping beside the
 * bench is authored and diagnosed against a real context.
 *
 * @param params - the bench's rows and the evaluator they are tested with
 * @param params.rows - the records listed, in order
 * @param params.recordKind - the kind of record the rows are, bound with the focused row's context
 * @param params.focusedKey - the focused row's key; the first row when it is not listed
 * @param params.requiredVariables - the variables a row must bind before it can run
 */
export function useEvaluatorTestBench({
  rows,
  recordKind,
  focusedKey,
  requiredVariables,
  ...definition
}: EvaluatorPreviewDefinition & {
  rows: RecordedRunRow[];
  recordKind: EvaluatorRecordKind;
  focusedKey: string | null | undefined;
  requiredVariables?: string[];
}) {
  const focusedRow =
    rows.find(({ key }) => key === focusedKey) ?? rows[0] ?? null;
  const inputMapping = useEvaluatorStore(
    (state) => state.evaluator.inputMapping
  );
  useEvaluatorMappingSourceBoundToRow({
    recordKind,
    rowKey: focusedRow?.key ?? null,
    context: focusedRow?.context,
  });
  const previewRuns = useEvaluatorPreviewRuns(definition);
  const { runs, definitionFingerprint } = previewRuns;
  const declaredVariables = useEvaluatorInputVariables();
  const entries: RecordedRunEntry[] = rows.map((row) => {
    const missingCount = getRecordMappingDiagnostics({
      context: row.context,
      inputMapping,
      declaredVariables,
      requiredVariables,
    }).filter(({ status }) => status === "missing").length;
    const run = runs[row.key];
    return {
      row,
      missingCount,
      run,
      resultState: getRecordedRunResultState({
        run,
        missingCount,
        isUnavailable: row.unavailableReason != null,
        currentFingerprint: fingerprintRowRun({
          definitionFingerprint,
          context: row.context,
        }),
      }),
    };
  });
  // The bulk test runs what a row's own button could: a record the server
  // built no context for, or whose mapping binds nothing, is left out. One
  // row at a time is a click on that row's own button.
  const runnableEntries = entries.filter(isRecordedRunEntryRunnable);
  return {
    ...previewRuns,
    entries,
    runnableEntries,
    focusedEntry:
      entries.find(({ row }) => row.key === focusedRow?.key) ?? null,
    inputMapping,
  };
}

/**
 * The bench's one action: test every row that can run, or re-test them once
 * each has a result.
 */
export function EvaluatorTestBenchBulkTestButton({
  entries,
  runnableEntries,
  isDisabled,
  onPress,
}: {
  entries: readonly RecordedRunEntry[];
  runnableEntries: readonly RecordedRunEntry[];
  isDisabled: boolean;
  onPress: () => void;
}) {
  const isRetest =
    runnableEntries.length > 0 &&
    runnableEntries.every(({ run }) => run != null);
  return (
    <Button
      size="S"
      variant="primary"
      leadingVisual={
        <Icon svg={isRetest ? <Icons.Refresh /> : <Icons.Play />} />
      }
      isDisabled={isDisabled || runnableEntries.length === 0}
      onPress={onPress}
    >
      {formatBulkTestLabel({
        runnableCount: runnableEntries.length,
        totalCount: entries.length,
        isRetest,
      })}
    </Button>
  );
}

/**
 * The title row, then one line that says everything about the list: what it
 * holds, how many are listed, how the tests stand, and that nothing here is
 * saved. Anything that stops a test from starting sits on its own line, in
 * the warning colour, because it is the one sentence the author has to act on.
 */
export function EvaluatorTestBenchHeader({
  title,
  summaryLead,
  summaryParts,
  blocker,
  runError,
  action,
}: {
  title: string;
  /** The start of the summary line, which says what the bench lists. */
  summaryLead: ReactNode;
  /** The rest of the summary line; null parts are left out. */
  summaryParts: readonly (string | null)[];
  blocker: string | null;
  /** Why the last test could not run at all; the same for every row. */
  runError?: string | null;
  /** The bench's test button, beside the title. */
  action: ReactNode;
}) {
  return (
    <div className="test-bench__header">
      <Flex
        direction="row"
        justifyContent="space-between"
        alignItems="center"
        gap="size-200"
        wrap
      >
        <Heading level={2} weight="heavy">
          {title}
        </Heading>
        {action}
      </Flex>
      <Text size="S" color="text-500">
        <span className="test-bench__summary">
          {summaryLead}
          {summaryParts
            .filter((part) => part != null)
            .map((part) => (
              <Fragment key={part}> · {part}</Fragment>
            ))}
        </span>
      </Text>
      {blocker ? (
        <div className="test-bench__blocker" role="status">
          <Icon svg={<Icons.AlertTriangle />} color="warning" />
          <Text size="S" color="warning">
            {blocker}.
          </Text>
        </div>
      ) : null}
      {runError ? <Alert variant="danger">{runError}</Alert> : null}
    </div>
  );
}

/**
 * The right pane of an evaluator form: the records the evaluator can be
 * tested on, one per row, with a docked inspector for the focused one. It
 * answers, before the evaluator is saved, what the evaluator receives from
 * each record and what it returns.
 *
 * Results are named the way the bench names its preview runs, whatever kind
 * of evaluator ran them; a form's provided output configs still apply.
 */
export function EvaluatorTestBench({
  header,
  records,
  inspector,
  isPending = false,
  loadingLabel,
  testId,
}: {
  /** An {@link EvaluatorTestBenchHeader}. */
  header: ReactNode;
  /** The record table. */
  records: ReactNode;
  /** The focused record's inspector. */
  inspector: ReactNode;
  /**
   * True while a change to what the bench lists is loading: the header stays
   * and the records and inspector give way to their loading state.
   */
  isPending?: boolean;
  /** Names what is loading, for assistive technology. */
  loadingLabel: string;
  testId: string;
}) {
  const previewOutputConfigs = useEvaluatorPreviewOutputConfigs();
  const previewEvaluatorName = useEvaluatorStore(selectPreviewEvaluatorName);
  return (
    <EvaluatorPreviewOutputConfigsProvider
      value={{ ...previewOutputConfigs, evaluatorName: previewEvaluatorName }}
    >
      <div css={evaluatorTestBenchCSS} data-testid={testId}>
        {header}
        {isPending ? (
          <EvaluatorTestBenchLoadingBody aria-label={loadingLabel} />
        ) : null}
        {/* Hidden rather than unmounted, so the split keeps its sizes and the
            table its scroll position while the next records load. */}
        <Activity mode={isPending ? "hidden" : "visible"}>
          <Group
            orientation="vertical"
            className="test-bench__split"
            resizeTargetMinimumSize={GRIP_RESIZE_TARGET_MINIMUM_SIZE}
          >
            <Panel
              id="evaluator-test-bench-records"
              defaultSize="55%"
              minSize={RECORDS_PANEL_MIN_SIZE}
              className="test-bench__panel"
            >
              {records}
            </Panel>
            <GripResizeHandle />
            <Panel
              id="evaluator-test-bench-inspector"
              minSize={INSPECTOR_PANEL_MIN_SIZE}
              className="test-bench__panel"
            >
              {inspector}
            </Panel>
          </Group>
        </Activity>
      </div>
    </EvaluatorPreviewOutputConfigsProvider>
  );
}

/** A bench whose records have not loaded yet: its header over the loading state. */
export function EvaluatorTestBenchFallback({
  header,
  loadingLabel,
}: {
  header: ReactNode;
  loadingLabel: string;
}) {
  return (
    <div css={evaluatorTestBenchCSS}>
      {header}
      <EvaluatorTestBenchLoadingBody aria-label={loadingLabel} />
    </div>
  );
}

/** Stands in for the records and the inspector while they load. */
function EvaluatorTestBenchLoadingBody({
  "aria-label": ariaLabel,
}: {
  "aria-label": string;
}) {
  return (
    <div className="test-bench__loading" role="status" aria-label={ariaLabel}>
      <div className="test-bench__loading-records">
        <TableSkeleton rowCount="fill" aria-hidden />
      </div>
      <EdgeFade edge="bottom" className="test-bench__loading-inspector">
        <Skeleton height="100%" borderRadius="medium" aria-hidden />
      </EdgeFade>
    </div>
  );
}

/**
 * Floors in pixels for the split under the bench header: the table keeps its
 * header and two rows, the inspector its header and the first input, however
 * short the screen.
 */
const RECORDS_PANEL_MIN_SIZE = "160px";
const INSPECTOR_PANEL_MIN_SIZE = "200px";

const evaluatorTestBenchCSS = css`
  display: flex;
  flex-direction: column;
  flex: 1 1 auto;
  min-height: 0;
  .test-bench__header {
    flex: none;
    display: flex;
    flex-direction: column;
    gap: var(--global-dimension-size-50);
    padding: 0 var(--global-dimension-size-200) var(--global-dimension-size-100);
  }
  .test-bench__summary {
    display: inline;
    line-height: var(--global-line-height-m);
  }
  .test-bench__blocker {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: var(--global-dimension-size-50);
  }
  .test-bench__split {
    flex: 1 1 auto;
    min-height: 0;
    border-top: 1px solid var(--global-border-color-default);
  }
  .test-bench__panel {
    display: flex;
    flex-direction: column;
    min-height: 0;
    // The resizable panel scrolls if its content outgrows it; like the
    // regions inside it, it neither bounces nor chains out to the dialog.
    overscroll-behavior: none;
  }
  .test-bench__loading {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }
  .test-bench__loading-records {
    flex: 0 0 55%;
    min-height: ${RECORDS_PANEL_MIN_SIZE};
    display: flex;
    flex-direction: column;
  }
  .test-bench__loading-inspector {
    flex: 1 1 auto;
    min-height: 0;
    padding: var(--global-dimension-size-200);
  }
`;
