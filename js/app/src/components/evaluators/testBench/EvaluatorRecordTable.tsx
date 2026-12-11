import { css } from "@emotion/react";
import { flexRender, useTable } from "@tanstack/react-table";
import type { KeyboardEvent } from "react";

import {
  Flex,
  Icon,
  IconButton,
  Icons,
  Text,
  Token,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
  TriggerWrap,
  Skeleton,
} from "@phoenix/components";
import { LoadMoreButton } from "@phoenix/components/core/LoadMoreButton";
import { ProgressCircle } from "@phoenix/components/core/progress/ProgressCircle";
import { getEvaluatorRecordNoun } from "@phoenix/components/evaluators/evaluatorContext";
import { AnnotationPreviewPopoverButton } from "@phoenix/components/evaluators/EvaluatorOutputPreview";
import {
  isRecordedRunEntryRunnable,
  type RecordedRunEntry,
  type RecordedRunRow,
  shortenRecordId,
} from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";
import {
  selectableTableCSS,
  TABLE_DATA_CELL_CLASS,
} from "@phoenix/components/table/styles";
import type { ColumnDef } from "@phoenix/components/table/tableFeatures";
import { appTableFeatures } from "@phoenix/components/table/tableFeatures";
import type { EvaluatorRecordKind } from "@phoenix/types";
import { assertUnreachable } from "@phoenix/typeUtils";

/** Columns that share the width left by the fixed-size columns. */
const FLEXIBLE_COLUMN_IDS: ReadonlySet<string> = new Set(["name", "result"]);

/** A flexible column's minimum width; below it the table scrolls sideways. */
const FLEXIBLE_COLUMN_MIN_WIDTH = 128;

/** Whether the event is ⌘/Ctrl+Enter, which tests the focused row. */
export function isRunRowKeyChord(event: KeyboardEvent): boolean {
  return event.key === "Enter" && (event.metaKey || event.ctrlKey);
}

/**
 * Lists records with their test results. Clicking a row focuses it; arrow keys
 * move the focus and ⌘/Ctrl+Enter tests the focused row. Plain Enter does
 * nothing, since the row is already selected.
 *
 * The caller supplies the record columns; the Result column, with each row's
 * test button, is always last.
 */
export function EvaluatorRecordTable({
  entries,
  recordColumns,
  recordKind,
  "aria-label": ariaLabel,
  focusedRowKey,
  onFocusRow,
  isRunnable,
  runBlocker,
  onRunRow,
  hasMore,
  isLoadingMore,
  onLoadMore,
}: {
  /** The rows, with missing-input counts and runs already derived. */
  entries: readonly RecordedRunEntry[];
  /**
   * Columns describing the record. A column with id `name` shares the
   * remaining width with the Result column; others use their set size.
   */
  recordColumns: ColumnDef<RecordedRunEntry>[];
  recordKind: EvaluatorRecordKind;
  "aria-label": string;
  focusedRowKey: string | null;
  onFocusRow: (rowKey: string) => void;
  isRunnable: boolean;
  /** Why no row can run; shown on each disabled test button. */
  runBlocker: string | null;
  onRunRow: (row: RecordedRunRow) => void;
  hasMore: boolean;
  isLoadingMore: boolean;
  onLoadMore: () => void;
}) {
  // Not memoized: the compiler can't memoize TanStack's table functions
  // without leaving stale rows, and the table is cheap to rebuild.
  const tableData = entries as RecordedRunEntry[];
  const columns: ColumnDef<RecordedRunEntry>[] = [
    ...recordColumns,
    {
      id: "result",
      header: "Result",
      cell: ({ row: { original } }) => (
        <RecordedRunResultCell
          entry={original}
          recordKind={recordKind}
          isRunnable={isRunnable}
          runBlocker={runBlocker}
          onRun={() => onRunRow(original.row)}
        />
      ),
    },
  ];
  const table = useTable({
    features: appTableFeatures,
    columns,
    data: tableData,
    getRowId: (entry) => entry.row.key,
  });
  const tableRows = table.getRowModel().rows;
  const leafColumns = table.getAllLeafColumns();
  const tableMinWidth = leafColumns.reduce(
    (total, column) =>
      total +
      (FLEXIBLE_COLUMN_IDS.has(column.id)
        ? FLEXIBLE_COLUMN_MIN_WIDTH
        : column.getSize()),
    0
  );
  const focusRowAt = (
    event: KeyboardEvent<HTMLTableRowElement>,
    index: number
  ) => {
    const target = tableRows[index];
    if (!target) {
      return;
    }
    event.preventDefault();
    onFocusRow(target.original.row.key);
    const tbody = event.currentTarget.parentElement;
    const nextRow = tbody?.children.item(index);
    if (nextRow instanceof HTMLElement) {
      nextRow.focus();
    }
  };
  return (
    <div css={tableScrollCSS}>
      <table
        css={recordTableCSS}
        style={{ minWidth: tableMinWidth }}
        aria-label={ariaLabel}
        data-testid="evaluator-record-table"
      >
        {/* Fixed table layout reads column widths from here: name and result
            split the width the sized columns leave. */}
        <colgroup>
          {leafColumns.map((column) => (
            <col
              key={column.id}
              style={
                FLEXIBLE_COLUMN_IDS.has(column.id)
                  ? undefined
                  : { width: column.getSize() }
              }
            />
          ))}
        </colgroup>
        <thead>
          {table.getHeaderGroups().map((headerGroup) => (
            <tr key={headerGroup.id}>
              {headerGroup.headers.map((header) => (
                <th key={header.id}>
                  {header.isPlaceholder
                    ? null
                    : flexRender(
                        header.column.columnDef.header,
                        header.getContext()
                      )}
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {tableRows.map((tableRow, index) => {
            const { row } = tableRow.original;
            const isFocused = row.key === focusedRowKey;
            const canRun =
              isRunnable && isRecordedRunEntryRunnable(tableRow.original);
            return (
              <tr
                key={tableRow.id}
                data-selected={isFocused}
                tabIndex={isFocused ? 0 : -1}
                onClick={() => onFocusRow(row.key)}
                onKeyDown={(event) => {
                  if (event.target !== event.currentTarget) {
                    // Controls inside the row handle their own keys.
                    return;
                  }
                  if (event.key === "ArrowDown") {
                    focusRowAt(event, index + 1);
                  } else if (event.key === "ArrowUp") {
                    focusRowAt(event, index - 1);
                  } else if (isRunRowKeyChord(event) && canRun) {
                    event.preventDefault();
                    onRunRow(row);
                  }
                }}
              >
                {tableRow.getVisibleCells().map((cell) => (
                  <td key={cell.id} className={TABLE_DATA_CELL_CLASS}>
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            );
          })}
          {hasMore ? (
            // colSpan must equal the column count: a larger span adds phantom
            // columns that the fixed layout gives width to.
            <tr>
              <td colSpan={columns.length} className="record-table__load-more">
                <LoadMoreButton
                  onLoadMore={onLoadMore}
                  isLoadingNext={isLoadingMore}
                />
              </td>
            </tr>
          ) : null}
        </tbody>
      </table>
    </div>
  );
}

/** The name column: the record's name, a Sample token if needed, and its snippet. */
export function getRecordNameColumn({
  header,
}: {
  header: string;
}): ColumnDef<RecordedRunEntry> {
  return {
    id: "name",
    header,
    cell: ({ row: { original } }) => (
      <div className="record-table__name">
        <Flex direction="row" alignItems="center" gap="size-100">
          <span className="record-table__title" title={original.row.name}>
            {original.row.name}
          </span>
          {original.row.isSample ? <Token size="S">Sample</Token> : null}
        </Flex>
        {original.row.snippet ? (
          <span className="record-table__snippet" title={original.row.snippet}>
            {original.row.snippet}
          </span>
        ) : null}
      </div>
    ),
  };
}

/**
 * Why the row can't be tested, or null if it can. Checks, in order: no
 * context, missing inputs, then whatever blocks every row.
 */
export function getRowTestBlocker({
  entry,
  recordKind,
  isRunnable,
  runBlocker,
}: {
  entry: RecordedRunEntry;
  recordKind: EvaluatorRecordKind;
  isRunnable: boolean;
  runBlocker: string | null;
}): string | null {
  const { row, resultState } = entry;
  if (resultState.kind === "unavailable") {
    return row.unavailableReason ?? "No evaluation context";
  }
  if (resultState.kind === "missing") {
    return `Map ${resultState.count === 1 ? "the missing input" : "the missing inputs"} before testing this ${getEvaluatorRecordNoun(recordKind)}`;
  }
  if (!isRunnable) {
    return runBlocker ?? "Fix the evaluator's annotation configuration to test";
  }
  return null;
}

/** The row's test button: play, refresh once tested, or a spinner while running. */
function TestRowButton({
  entry,
  recordKind,
  isRunnable,
  runBlocker,
  onRun,
}: {
  entry: RecordedRunEntry;
  recordKind: EvaluatorRecordKind;
  isRunnable: boolean;
  runBlocker: string | null;
  onRun: () => void;
}) {
  const recordNoun = getEvaluatorRecordNoun(recordKind);
  const { row, run, resultState } = entry;
  if (resultState.kind === "running") {
    // Same size as the button, so the result keeps its width.
    return (
      <span className="result-cell__running">
        <ProgressCircle isIndeterminate size="S" aria-label="Testing" />
      </span>
    );
  }
  const blocker = getRowTestBlocker({
    entry,
    recordKind,
    isRunnable,
    runBlocker,
  });
  const isRetest = run != null;
  const button = (
    <IconButton
      size="S"
      aria-label={
        // Records often share a name, so add the id for a unique accessible name.
        row.isSample
          ? `Test evaluator on ${row.name}`
          : `Test evaluator on ${row.name}, ${recordNoun} ${shortenRecordId({
              recordId: row.recordId,
              recordKind,
            })}`
      }
      isDisabled={blocker != null}
      onPress={onRun}
    >
      <Icon svg={isRetest ? <Icons.Refresh /> : <Icons.Play />} />
    </IconButton>
  );
  return (
    <TooltipTrigger delay={500}>
      {/* A disabled button gets no pointer events, so the tooltip needs a
          wrapper. */}
      {blocker != null ? <TriggerWrap>{button}</TriggerWrap> : button}
      <Tooltip placement="start">
        <TooltipArrow />
        {blocker != null
          ? `${blocker}.`
          : `${isRetest ? "Re-test" : "Test"} the evaluator on this ${recordNoun}. Results are previews and are not saved.`}
      </Tooltip>
    </TooltipTrigger>
  );
}

/**
 * The Result cell: the last test's result and the row's test button. A result
 * shows its annotation chips over a one-line explanation or error message.
 * Other states are plain text, so only the annotation chips are colored.
 */
function RecordedRunResultCell({
  entry,
  recordKind,
  isRunnable,
  runBlocker,
  onRun,
}: {
  entry: RecordedRunEntry;
  recordKind: EvaluatorRecordKind;
  isRunnable: boolean;
  runBlocker: string | null;
  onRun: () => void;
}) {
  return (
    <div css={resultCellCSS}>
      <div className="result-cell__value">
        <RecordedRunResultValue entry={entry} />
      </div>
      <TestRowButton
        entry={entry}
        recordKind={recordKind}
        isRunnable={isRunnable}
        runBlocker={runBlocker}
        onRun={onRun}
      />
    </div>
  );
}

function RecordedRunResultValue({ entry }: { entry: RecordedRunEntry }) {
  const { resultState: state } = entry;
  switch (state.kind) {
    case "annotated": {
      // An output error takes priority over the explanation line.
      const firstError = state.errors[0];
      // Stacked chips use the explanation's line; each chip's popover still
      // has its explanation.
      const isStacked = state.annotations.length > 1;
      const explanation = isStacked
        ? undefined
        : state.annotations.find(({ explanation }) => explanation)?.explanation;
      return (
        <div className="result-cell__lines" data-stale={state.isStale}>
          <div className="result-cell__annotation">
            <div className="result-cell__chips" data-stacked={isStacked}>
              {state.annotations.map((annotation, index) => (
                <span key={index} className="result-cell__chip">
                  <AnnotationPreviewPopoverButton
                    annotation={annotation}
                    compact
                    omitEvaluatorName
                  />
                </span>
              ))}
            </div>
            <OutputErrorsNote errors={state.errors} />
            {state.isStale ? <StaleNote /> : null}
          </div>
          {firstError ? (
            <span
              className="result-cell__detail"
              data-variant="danger"
              title={state.errors.join("\n")}
            >
              {firstError}
            </span>
          ) : explanation ? (
            <span className="result-cell__detail" title={explanation}>
              {explanation}
            </span>
          ) : null}
        </div>
      );
    }
    case "failed":
      return (
        <div className="result-cell__lines" data-stale={state.isStale}>
          <Flex direction="row" alignItems="center" gap="size-75">
            <Text size="S" color="danger">
              Error
            </Text>
            {state.isStale ? <StaleNote /> : null}
          </Flex>
          <span
            className="result-cell__detail"
            data-variant="danger"
            title={state.message}
          >
            {state.message}
          </span>
        </div>
      );
    case "missing":
      return (
        <Text size="S" color="text-700">
          {state.count === 1
            ? "1 input missing"
            : `${state.count} inputs missing`}
        </Text>
      );
    case "unavailable":
      return (
        <Text size="S" color="text-700">
          No context
        </Text>
      );
    case "running":
      // Placeholders for a result's two lines, so the row doesn't shift.
      return (
        <div className="result-cell__lines" aria-label="Testing" aria-busy>
          <Skeleton width="55%" height={24} borderRadius="small" />
          {/* Fills the explanation's 14px line height. */}
          <Skeleton
            width="85%"
            height={10}
            borderRadius="small"
            style={{ margin: "2px 0" }}
          />
        </div>
      );
    case "idle":
      return (
        <Text size="S" color="text-300">
          Not tested
        </Text>
      );
    default:
      return assertUnreachable(state);
  }
}

/**
 * The number of outputs that produced no annotation, with their errors on
 * hover. Renders nothing when there are none.
 */
export function OutputErrorsNote({ errors }: { errors: readonly string[] }) {
  if (errors.length === 0) {
    return null;
  }
  return (
    <TooltipTrigger delay={300}>
      <TriggerWrap>
        <Text size="XS" color="danger">
          {errors.length === 1 ? "1 error" : `${errors.length} errors`}
        </Text>
      </TriggerWrap>
      <Tooltip placement="top">
        <TooltipArrow />
        {errors.join("\n")}
      </Tooltip>
    </TooltipTrigger>
  );
}

export function StaleNote() {
  return (
    <TooltipTrigger delay={300}>
      <TriggerWrap>
        <Text size="XS" color="text-500">
          stale
        </Text>
      </TriggerWrap>
      <Tooltip placement="top">
        <TooltipArrow />
        The evaluator or this record's data changed after this result. Re-test
        to refresh it.
      </Tooltip>
    </TooltipTrigger>
  );
}

/**
 * The value takes the space the button leaves. The compact chip grows to its
 * container's width, so it sits in a wrapper that shrinks and clips, while the
 * stale note and button keep their size.
 */
const resultCellCSS = css`
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: var(--global-dimension-size-100);
  min-width: 0;
  .result-cell__value {
    display: flex;
    flex: 1 1 auto;
    min-width: 0;
    align-items: center;
  }
  > :not(.result-cell__value) {
    flex: none;
  }
  .result-cell__running {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: var(--global-button-height-s);
    height: var(--global-button-height-s);
  }
  .result-cell__lines {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
    max-width: 100%;
    // Fills the value's width so the running skeletons' percentage widths
    // resolve.
    flex: 1 1 auto;
    &[data-stale="true"] .result-cell__chip,
    &[data-stale="true"] .result-cell__detail {
      opacity: 0.5;
    }
  }
  .result-cell__annotation {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: var(--global-dimension-size-75);
    min-width: 0;
    max-width: 100%;
    > :not(.result-cell__chips) {
      flex: none;
    }
  }
  .result-cell__chips {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: var(--global-dimension-size-75);
    flex: 0 1 auto;
    min-width: 0;
    &[data-stacked="true"] {
      flex-direction: column;
      align-items: flex-start;
      gap: 0;
      // Aligns lines to the left edge and fits two lines in a row's height.
      > .result-cell__chip {
        margin-block: -5px;
        margin-inline-start: -8px;
      }
    }
  }
  // Styled like the snippet in the name column.
  .result-cell__detail {
    font-size: var(--global-font-size-xs);
    line-height: 14px;
    color: var(--global-text-color-500);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    &[data-variant="danger"] {
      color: var(--global-color-danger);
    }
  }
  .result-cell__chip {
    display: flex;
    flex: 0 1 auto;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    // The chip's button adds 4px of vertical padding; removing 3px keeps the
    // chip and explanation within the row height.
    margin: -3px 0;
    // Removes the first chip's 8px leading padding so its text lines up with
    // the explanation.
    &:first-of-type {
      margin-inline-start: -8px;
    }
  }
`;

/** Fits a result line, an explanation line, padding and the border. */
const ROW_HEIGHT = 57;

const tableScrollCSS = css`
  height: 100%;
  overflow: auto;
  // No overscroll bounce or scroll chaining to the dialog.
  overscroll-behavior: none;
`;

const recordTableCSS = css(
  selectableTableCSS,
  css`
    table-layout: fixed;
    tbody:not(.is-empty) tr {
      &:focus-visible {
        outline: 2px solid var(--global-color-info);
        outline-offset: -2px;
      }
      // A fixed height that already fits a result and its explanation, so
      // rows don't move when a result arrives.
      height: ${ROW_HEIGHT}px;
      td.${TABLE_DATA_CELL_CLASS} {
        vertical-align: middle;
        overflow: hidden;
      }
    }
    .record-table__name {
      display: flex;
      flex-direction: column;
      gap: 2px;
      min-width: 0;
    }
    .record-table__title {
      color: var(--global-text-color-900);
      font-weight: 600;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .record-table__snippet {
      color: var(--global-text-color-500);
      font-size: var(--global-font-size-xs);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .record-table__load-more {
      text-align: center;
      > * {
        display: inline-flex;
      }
    }
    td.${TABLE_DATA_CELL_CLASS} {
      white-space: nowrap;
    }
  `
);
