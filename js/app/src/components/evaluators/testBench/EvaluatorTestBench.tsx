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
 * Pairs each record with its missing-input count, its latest test run and its
 * result state, and runs tests against them. The focused record also feeds the
 * input mapping editor, so paths are suggested and checked against its data.
 *
 * @param params - the records and the evaluator to test them with
 * @param params.rows - the records to list, in order
 * @param params.recordKind - the kind of record the rows are
 * @param params.focusedKey - the focused row's key; defaults to the first row
 * @param params.requiredVariables - the variables a row must map before it can run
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
  const runnableEntries = entries.filter(isRecordedRunEntryRunnable);
  const focusedEntry =
    entries.find(({ row }) => row.key === focusedRow?.key) ?? null;
  return {
    ...previewRuns,
    entries,
    runnableEntries,
    focusedEntry,
    inputMapping,
  };
}

/** Tests every runnable row, or re-tests them once they all have a result. */
export function EvaluatorBulkTestButton({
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
 * The title and bulk test button, a summary of the records and their results,
 * and a warning when something prevents tests from running.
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
  /** The start of the summary line, describing the records listed. */
  summaryLead: ReactNode;
  /** The rest of the summary line; null parts are left out. */
  summaryParts: readonly (string | null)[];
  blocker: string | null;
  /** Why the last test could not run at all; the same for every row. */
  runError?: string | null;
  /** The bulk test button. */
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
 * Tests an unsaved evaluator against real records: lists the records with
 * their results, and shows the inputs the evaluator receives from the focused
 * record and what it returned.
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
  /** Shows the loading state under the header while new records load. */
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

/** The header over a loading state, shown until the records load. */
export function EvaluatorTestBenchSkeleton({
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

/** Keeps the table's header and two rows, and the inspector's first input, visible. */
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
