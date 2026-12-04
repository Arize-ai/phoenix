import { css } from "@emotion/react";
import { flexRender, useTable } from "@tanstack/react-table";
import type { KeyboardEvent } from "react";

import {
  Flex,
  IDBadge,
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
import { AnnotationPreviewPopoverButton } from "@phoenix/components/evaluators/EvaluatorOutputPreview";
import {
  selectableTableCSS,
  TABLE_DATA_CELL_CLASS,
} from "@phoenix/components/table/styles";
import type { ColumnDef } from "@phoenix/components/table/tableFeatures";
import { appTableFeatures } from "@phoenix/components/table/tableFeatures";
import { SpanKindToken } from "@phoenix/components/trace/SpanKindToken";
import {
  formatElapsedShort,
  formatEvaluationRecordKind,
} from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import {
  isRecordedRunEntryRunnable,
  type RecordedRunEntry,
  type RecordedRunRow,
  shortenRecordId,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTestBenchTypes";
import type { ProjectEvaluatorRecordKind } from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import { assertUnreachable } from "@phoenix/typeUtils";

/** The columns that split whatever width the fixed-size columns leave. */
const FLEXIBLE_COLUMN_IDS: ReadonlySet<string> = new Set(["name", "result"]);

/**
 * The least a flexible column shrinks to: room for its header and the start
 * of its value. Below it, the table scrolls sideways instead.
 */
const FLEXIBLE_COLUMN_MIN_WIDTH = 128;

/** What the per-kind size column adds up, in its header. */
const SIZE_HEADER_BY_RECORD_KIND: Record<
  Exclude<ProjectEvaluatorRecordKind, "span">,
  string
> = {
  trace: "Spans · tokens",
  session: "Traces · tokens",
};

/** Whether the key chord that tests the focused row was pressed. */
export function isRunRowKeyChord(event: KeyboardEvent): boolean {
  return event.key === "Enter" && (event.metaKey || event.ctrlKey);
}

/**
 * The records the evaluator would run on, one per row, dense enough to scan.
 * Clicking a row focuses it in the inspector below. The test control sits at
 * the end of the row with the result it produces, so the two read as one
 * thing; the header's button tests every row that can run. Arrow keys move
 * the focused row and ⌘/Ctrl+Enter tests it. Plain Enter does nothing: it
 * conventionally selects, and the row is already selected.
 */
export function ProjectEvaluatorRecordTable({
  entries,
  recordKind,
  focusedRowKey,
  onFocusRow,
  isRunnable,
  runBlocker,
  onRunRow,
  hasMore,
  isLoadingMore,
  onLoadMore,
}: {
  /** The rows with their mapping and run state already derived. */
  entries: readonly RecordedRunEntry[];
  recordKind: ProjectEvaluatorRecordKind;
  focusedRowKey: string | null;
  onFocusRow: (rowKey: string) => void;
  isRunnable: boolean;
  /** Why no row can run right now, shown on each disabled test button. */
  runBlocker: string | null;
  onRunRow: (row: RecordedRunRow) => void;
  hasMore: boolean;
  isLoadingMore: boolean;
  onLoadMore: () => void;
}) {
  // TanStack's table instance hands back functions the compiler cannot
  // memoize without leaving stale rows; the table is cheap to re-derive.
  const tableData = entries as RecordedRunEntry[];
  const recordNoun = formatEvaluationRecordKind(recordKind);
  const columns: ColumnDef<RecordedRunEntry>[] = [
    ...(recordKind === "span"
      ? [
          {
            id: "kind",
            header: "Kind",
            size: 84,
            cell: ({ row: { original } }) =>
              original.row.spanKind ? (
                <SpanKindToken spanKind={original.row.spanKind} size="S" />
              ) : null,
          } satisfies ColumnDef<RecordedRunEntry>,
        ]
      : []),
    {
      id: "name",
      header: recordNoun,
      cell: ({ row: { original } }) => (
        <div className="record-table__name">
          <Flex direction="row" alignItems="center" gap="size-100">
            <span className="record-table__title" title={original.row.name}>
              {original.row.name}
            </span>
            {original.row.isSample ? <Token size="S">Sample</Token> : null}
          </Flex>
          {original.row.snippet ? (
            <span
              className="record-table__snippet"
              title={original.row.snippet}
            >
              {original.row.snippet}
            </span>
          ) : null}
        </div>
      ),
    },
    // A session is named by its id, so an id column would repeat the name.
    ...(recordKind !== "session"
      ? [
          {
            id: "recordId",
            header: `${recordNoun} ID`,
            size: 112,
            cell: ({ row: { original } }) => (
              <IDBadge
                id={original.row.recordId}
                label={shortenRecordId(original.row.recordId)}
                variant="quiet"
                tooltipText={`Copy ${recordNoun} ID`}
              />
            ),
          } satisfies ColumnDef<RecordedRunEntry>,
        ]
      : []),
    {
      id: "age",
      header: "Age",
      size: 56,
      cell: ({ row: { original } }) =>
        original.row.startTime ? (
          <Text size="XS" color="text-500">
            {formatElapsedShort(original.row.startTime)}
          </Text>
        ) : null,
    },
    ...(recordKind !== "span"
      ? [
          {
            id: "metric",
            header: SIZE_HEADER_BY_RECORD_KIND[recordKind],
            size: 180,
            cell: ({ row: { original } }) =>
              original.row.metric ? (
                <Text size="S" color="text-500">
                  {original.row.metric}
                </Text>
              ) : null,
          } satisfies ColumnDef<RecordedRunEntry>,
        ]
      : []),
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
        aria-label={`Recent matching ${recordKind}s`}
        data-testid="project-evaluator-record-table"
      >
        {/* Fixed layout reads the column widths from here: every column but
            the name and result takes its size, and those two split what is
            left. */}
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
                    // A control inside the row owns its own keys.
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
            // Spans exactly the table's columns: a larger span would add
            // phantom columns that the fixed layout hands width to.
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

/**
 * Why this row cannot be tested right now, or null when it can. The record's
 * own reasons come first: a context the server could not build, then a
 * mapping with nothing to read, then whatever stops every row.
 */
export function getRowTestBlocker({
  entry,
  recordKind,
  isRunnable,
  runBlocker,
}: {
  entry: RecordedRunEntry;
  recordKind: ProjectEvaluatorRecordKind;
  isRunnable: boolean;
  runBlocker: string | null;
}): string | null {
  const { row, resultState } = entry;
  if (resultState.kind === "unavailable") {
    return row.unavailableReason ?? "No evaluation context";
  }
  if (resultState.kind === "missing") {
    return `Map ${resultState.count === 1 ? "the missing input" : "the missing inputs"} before testing this ${recordKind}`;
  }
  if (!isRunnable) {
    return runBlocker ?? "Fix the evaluator's annotation configuration to test";
  }
  return null;
}

/**
 * The row's test control: a play icon before the first run, a refresh icon
 * once a result exists, and a spinner while a test is in flight.
 */
function TestRowButton({
  entry,
  recordKind,
  isRunnable,
  runBlocker,
  onRun,
}: {
  entry: RecordedRunEntry;
  recordKind: ProjectEvaluatorRecordKind;
  isRunnable: boolean;
  runBlocker: string | null;
  onRun: () => void;
}) {
  const { row, run, resultState } = entry;
  if (resultState.kind === "running") {
    // In a box the button's size, so the cell's value keeps its width.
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
        // Recent records commonly share a name; suffix the record id so
        // each row's button has a distinct accessible name.
        row.isSample
          ? `Test evaluator on ${row.name}`
          : `Test evaluator on ${row.name}, ${recordKind} ${shortenRecordId(
              row.recordId
            )}`
      }
      isDisabled={blocker != null}
      onPress={onRun}
    >
      <Icon svg={isRetest ? <Icons.Refresh /> : <Icons.Play />} />
    </IconButton>
  );
  return (
    <TooltipTrigger delay={500}>
      {/* A disabled button takes no pointer events, so the reason it is
          disabled hangs off a wrapper that does. */}
      {blocker != null ? <TriggerWrap>{button}</TriggerWrap> : button}
      <Tooltip placement="start">
        <TooltipArrow />
        {blocker != null
          ? `${blocker}.`
          : `${isRetest ? "Re-test" : "Test"} the evaluator on this ${recordKind}. Results are previews and are not saved.`}
      </Tooltip>
    </TooltipTrigger>
  );
}

/**
 * The Result column: what the last test said, in plain words, with the
 * control that produces it at the end of the row. A verdict reads like the
 * name column beside it: the chip on the first line and the explanation
 * under it, cut to one line with the whole of it on hover; an error puts its
 * message in the same place. The annotation chip is the only coloured thing
 * here; the states around it are text, so a row that cannot run yet does not
 * shout over one that failed.
 */
function RecordedRunResultCell({
  entry,
  recordKind,
  isRunnable,
  runBlocker,
  onRun,
}: {
  entry: RecordedRunEntry;
  recordKind: ProjectEvaluatorRecordKind;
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
      // A failed output says more than a passing one's explanation, so its
      // message takes the line under the chips when there is one.
      const firstError = state.errors[0];
      // Several outputs stack one per line, which takes the explanation's
      // line; the explanation is still in each chip's popover.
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
      // The two lines a verdict will take, so the row's content holds still
      // when the result lands.
      return (
        <div className="result-cell__lines" aria-label="Testing" aria-busy>
          <Skeleton width="55%" height={24} borderRadius="small" />
          {/* The explanation's 14px line, with its text's height filled. */}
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
 * The outputs of a run that produced no annotation, beside the chips of the
 * ones that did: their count, with each one's message on hover. Nothing when
 * every output annotated.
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
        The evaluator changed after this result. Re-test to refresh it.
      </Tooltip>
    </TooltipTrigger>
  );
}

/**
 * The value takes what the button leaves. The compact chip hugs its content
 * up to its container's width, so it sits in a wrapper that shrinks and clips
 * while the stale note and the button never give way.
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
    // The full width of the cell's value, so the running state's skeletons
    // have a width to take their percentages of.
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
      // Every line starts on the left edge, and two lines fit in the height
      // of a verdict over its explanation.
      > .result-cell__chip {
        margin-block: -5px;
        margin-inline-start: -8px;
      }
    }
  }
  // Set like the excerpt under a record's name in the column beside it.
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
    // The chip's button pads its pill by 4px of nothing; giving 3px of that
    // back keeps the verdict and its explanation within a row's height.
    margin: -3px 0;
    // And by 8px either side: the first chip gives its leading 8px back, so
    // its text starts on the explanation's left edge under it.
    &:first-of-type {
      margin-inline-start: -8px;
    }
  }
`;

/** A record's row: a verdict line and an explanation line, padding and rule. */
const ROW_HEIGHT = 57;

const tableScrollCSS = css`
  height: 100%;
  overflow: auto;
  // No bounce at the ends, and no scroll chaining out to the dialog.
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
      // Rows stay one even height so the list scans as a grid, tall enough
      // from the start for a verdict over its explanation, so a result
      // arriving does not move the rows under the pointer.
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
    // Cells hold to one line each; what does not fit is cut, not wrapped.
    td.${TABLE_DATA_CELL_CLASS} {
      white-space: nowrap;
    }
  `
);
