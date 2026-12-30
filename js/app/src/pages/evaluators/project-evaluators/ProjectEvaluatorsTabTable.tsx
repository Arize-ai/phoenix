import type {
  ColumnPinningState,
  OnChangeFn,
  RowSelectionState,
  SortingState,
} from "@tanstack/react-table";
import { flexRender, useTable } from "@tanstack/react-table";
import { useState } from "react";
import { graphql, readInlineData, useLazyLoadQuery } from "react-relay";
import { useNavigate } from "react-router";

import { Flex, Icon, Icons, Link, Text } from "@phoenix/components";
import { CompactEmptyState } from "@phoenix/components/core/empty";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import { useTimeRange } from "@phoenix/components/datetime";
import { EvaluatorKindToken } from "@phoenix/components/evaluators/EvaluatorKindToken";
import { EvaluatorSelectionToolbar } from "@phoenix/components/evaluators/EvaluatorSelectionToolbar";
import { ProjectLink } from "@phoenix/components/project/ProjectLink";
import { StopPropagation } from "@phoenix/components/StopPropagation";
import {
  ACTIONS_COLUMN_ID,
  CHECKBOX_COLUMN_ID,
  ColumnHeaderCell,
  ColumnOrderingProvider,
  ColumnSelector,
  createRowSelectionColumn,
  orderColumns,
  useColumnOrder,
  useShiftClickRowSelection,
} from "@phoenix/components/table";
import { ColumnHeaderWithHelp } from "@phoenix/components/table/ColumnHeaderWithHelp";
import {
  getCommonPinningStyles,
  tableCSS,
} from "@phoenix/components/table/styles";
import { TableEmptyWrap } from "@phoenix/components/table/TableEmptyWrap";
import type { ColumnDef } from "@phoenix/components/table/tableFeatures";
import { appTableFeatures } from "@phoenix/components/table/tableFeatures";
import { EvaluatorsEmpty } from "@phoenix/pages/evaluators/EvaluatorsEmpty";
import type {
  ProjectEvaluatorsTabTable_timeShares$data,
  ProjectEvaluatorsTabTable_timeShares$key,
} from "@phoenix/pages/evaluators/project-evaluators/__generated__/ProjectEvaluatorsTabTable_timeShares.graphql";
import type { ProjectEvaluatorsTabTableQuery } from "@phoenix/pages/evaluators/project-evaluators/__generated__/ProjectEvaluatorsTabTableQuery.graphql";
import { useProjectEvaluatorsTabTableContext } from "@phoenix/pages/evaluators/project-evaluators/ProjectEvaluatorsTabTableContext";
import { DeleteProjectEvaluatorDialog } from "@phoenix/pages/project/evaluators/DeleteProjectEvaluatorDialog";
import { getClearableCount } from "@phoenix/pages/project/evaluators/evaluationQueueCounts";
import {
  ProjectEvaluatorAverageCost,
  ProjectEvaluatorCost,
} from "@phoenix/pages/project/evaluators/ProjectEvaluatorCost";
import { ProjectEvaluatorEnabledSwitch } from "@phoenix/pages/project/evaluators/ProjectEvaluatorEnabledSwitch";
import { ProjectEvaluatorFailuresCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorFailuresCell";
import { ProjectEvaluatorLagCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorLagCell";
import { duplicateProjectEvaluatorPath } from "@phoenix/pages/project/evaluators/projectEvaluatorPaths";
import { ProjectEvaluatorQueueCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorQueueCell";
import { ProjectEvaluatorRowActions } from "@phoenix/pages/project/evaluators/ProjectEvaluatorRowActions";
import { ProjectEvaluatorStatusCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorStatusCell";
import { ProjectEvaluatorTargetIcon } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTargetIcon";
import {
  ProjectEvaluatorTimeShareSkeleton,
  ProjectEvaluatorTimeShareValue,
} from "@phoenix/pages/project/evaluators/ProjectEvaluatorTimeShare";
import type { EvaluationTimeShare } from "@phoenix/pages/project/metrics/resourceShare";
import { getEvaluationTimeShares } from "@phoenix/pages/project/metrics/resourceShare";
import { useClosedTimeRange } from "@phoenix/pages/project/metrics/useClosedTimeRange";

type QueryData = ProjectEvaluatorsTabTableQuery["response"];

/**
 * The time shares as the table reads them. Relay types the activity as
 * present, but a deferred inline fragment reads as undefined until its
 * payload arrives. Read through this object type, rather than annotated in a
 * destructuring, the field keeps `undefined`: TypeScript would narrow the
 * binding to the generated type.
 */
type DeferredTimeShares = {
  evaluationActivity:
    | ProjectEvaluatorsTabTable_timeShares$data["evaluationActivity"]
    | undefined;
};

/** A row's server time share, loading until the deferred activity arrives. */
type RowTimeShare =
  | { status: "loading" }
  | {
      status: "loaded";
      timeShare: EvaluationTimeShare | undefined;
      excludesUntracedEvaluators: boolean;
    };

type TableRow = QueryData["projectEvaluators"]["edges"][number]["node"] & {
  /**
   * Carried on the row, not read by the columns, so a refetch does not rebuild
   * the columns and remount every cell.
   */
  timeShare: RowTimeShare;
};

/** Every project evaluator on the server is loaded; sorting happens here. */
const PROJECT_EVALUATORS_LIMIT = 1000;

/**
 * The selectable columns of {@link ProjectEvaluatorsTabTable}, in their
 * natural order. The selection checkbox, the enabled switch and the actions
 * column are left out: they stay pinned to the table's edges.
 */
const PROJECT_EVALUATORS_TAB_COLUMNS = [
  { id: "name", label: "name", isVisibilityToggleDisabled: true },
  { id: "status", label: "status" },
  { id: "project", label: "project" },
  { id: "queue", label: "in queue" },
  { id: "share", label: "share of server queue" },
  { id: "load", label: "eval time share" },
  { id: "lag", label: "lag p95" },
  { id: "failures", label: "failure rate" },
  { id: "kind", label: "kind" },
  { id: "cost", label: "total cost" },
  { id: "averageCost", label: "avg cost / evaluation" },
];

const COLUMN_LABELS: Partial<Record<string, string>> = Object.fromEntries(
  PROJECT_EVALUATORS_TAB_COLUMNS.map(({ id, label }) => [id, label])
);

// Module-level so the pinning keeps its identity across renders: tanstack's
// v9 store compares state slices by reference.
const COLUMN_PINNING = {
  start: [CHECKBOX_COLUMN_ID, "enabled"],
  end: [ACTIONS_COLUMN_ID],
} satisfies ColumnPinningState;
const NON_ORDERABLE_COLUMN_IDS = [...COLUMN_PINNING.start, ACTIONS_COLUMN_ID];

/** An evaluator's part of the server queue, at most all of it. */
function getEvaluatorShareOfServerQueue({
  evaluatorQueuedCount,
  serverQueuedCount,
}: {
  evaluatorQueuedCount: number;
  serverQueuedCount: number;
}): number {
  return serverQueuedCount > 0
    ? Math.min(1, evaluatorQueuedCount / serverQueuedCount)
    : 0;
}

const shareFormatter = new Intl.NumberFormat(undefined, {
  style: "percent",
  maximumFractionDigits: 0,
});

function ServerQueueShareCell({
  share,
  isServerQueueEmpty,
}: {
  share: number;
  /** With nothing queued on the server, there is no share to take. */
  isServerQueueEmpty: boolean;
}) {
  if (isServerQueueEmpty) {
    return (
      <Text fontFamily="mono" color="text-700">
        --
      </Text>
    );
  }
  if (share === 0) {
    return (
      <Text fontFamily="mono" color="text-700">
        0%
      </Text>
    );
  }
  return (
    <Text fontFamily="mono">
      {share < 0.01 ? "<1%" : shareFormatter.format(share)}
    </Text>
  );
}

/**
 * Shows, hides and reorders the columns of {@link ProjectEvaluatorsTabTable}.
 */
export function ProjectEvaluatorsTabColumnSelector() {
  const columnVisibility = useProjectEvaluatorsTabTableContext(
    (state) => state.columnVisibility
  );
  const setColumnVisibility = useProjectEvaluatorsTabTableContext(
    (state) => state.setColumnVisibility
  );
  const columnOrder = useProjectEvaluatorsTabTableContext(
    (state) => state.columnOrder
  );
  const setColumnOrder = useProjectEvaluatorsTabTableContext(
    (state) => state.setColumnOrder
  );
  const orderedColumns = orderColumns({
    columns: PROJECT_EVALUATORS_TAB_COLUMNS,
    columnOrder,
  });
  return (
    <ColumnSelector
      columns={orderedColumns}
      columnVisibility={columnVisibility}
      onColumnVisibilityChange={setColumnVisibility}
      onColumnOrderChange={setColumnOrder}
    />
  );
}

function getProjectEvaluatorDetailsPath(row: TableRow): string {
  return `/projects/${encodeURIComponent(row.project.id)}/evaluators/${encodeURIComponent(row.id)}`;
}

/**
 * Every project evaluator on the server, across projects, so the ones taking
 * the shared queue's bandwidth can be found and turned off from one place.
 */
export function ProjectEvaluatorsTabTable({
  filter,
  fetchKey,
  sorting,
  onSortingChange,
  onEvaluatorsDeleted,
}: {
  /** Matches an evaluator's name or its project's name. */
  filter: string;
  /** Changes when the queue was changed from this page, to refetch at once. */
  fetchKey: number;
  sorting: SortingState;
  onSortingChange: OnChangeFn<SortingState>;
  /** Called once selected evaluators are deleted, to refetch the page. */
  onEvaluatorsDeleted: () => void;
}) {
  const { timeRangeISOStrings } = useTimeRange();
  const shareTimeRange = useClosedTimeRange();
  const navigate = useNavigate();
  const [rowSelection, setRowSelection] = useState<RowSelectionState>({});
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  // While the pointer is over the rows or a control in them has keyboard
  // focus, a refresh that re-sorts them would move another evaluator under
  // the next click. Delete if the table stops sorting by values that change
  // on refresh.
  const [heldRowOrder, setHeldRowOrder] = useState<{
    rowIds: string[];
    sorting: SortingState;
  } | null>(null);
  // A sort asked for while the order is held applies at once, and the hold
  // continues from the new order.
  const heldRowIds =
    heldRowOrder?.sorting === sorting ? heldRowOrder.rowIds : null;
  const data = useLazyLoadQuery<ProjectEvaluatorsTabTableQuery>(
    graphql`
      query ProjectEvaluatorsTabTableQuery(
        $first: Int!
        $timeRange: TimeRange!
        $shareTimeRange: TimeRange!
      ) {
        evaluationQueue {
          queuedCount
        }
        # Reading every evaluator's traces takes longer than the rows, which
        # show first.
        ...ProjectEvaluatorsTabTable_timeShares
          @defer
          @arguments(shareTimeRange: $shareTimeRange)
        projectEvaluators(first: $first) {
          edges {
            node {
              id
              name
              enabled
              updatedAt
              evaluationTarget
              filterCondition
              samplingRate
              evaluationDelaySeconds
              project {
                id
                name
              }
              evaluator {
                kind
                ... on CodeEvaluator {
                  sandboxConfig {
                    enabled
                    provider {
                      enabled
                    }
                  }
                }
              }
              runSummary {
                status
                allArrivalsDeclined
                lastRunAt
                queuedCount
                runningCount
                evaluatedCount
                failedCount
                clearedCount
                oldestWaitingOrRetryingAt
              }
              tracingEnabled
              failureSummary(timeRange: $timeRange) {
                failedCount
                evaluatedCount
                failureRate
                lastFailedAt
                lastError
              }
              lag(timeRange: $timeRange) {
                p50Seconds
                p95Seconds
                p99Seconds
              }
              tracedEvaluationCount(timeRange: $timeRange)
              costSummary(timeRange: $timeRange) {
                total {
                  cost
                }
                prompt {
                  cost
                }
                completion {
                  cost
                }
              }
            }
          }
        }
      }
    `,
    {
      first: PROJECT_EVALUATORS_LIMIT,
      timeRange: timeRangeISOStrings,
      // Activity needs a start, so an open range is closed as the charts do.
      shareTimeRange: {
        start: shareTimeRange.start.toISOString(),
        end: shareTimeRange.end.toISOString(),
      },
    },
    { fetchKey, fetchPolicy: "store-and-network" }
  );
  const trimmedFilter = filter.trim().toLowerCase();
  const nodes = data.projectEvaluators.edges.map((edge) => edge.node);
  const deferredTimeShares: DeferredTimeShares =
    readInlineData<ProjectEvaluatorsTabTable_timeShares$key>(
      graphql`
        fragment ProjectEvaluatorsTabTable_timeShares on Query
        @inline
        @argumentDefinitions(shareTimeRange: { type: "TimeRange!" }) {
          evaluationActivity(
            timeRange: $shareTimeRange
            groupBy: PROJECT_EVALUATOR
          ) {
            excludesUntracedEvaluators
            groups {
              projectEvaluator {
                id
              }
              evaluationSeconds
            }
          }
        }
      `,
      data
    );
  const { evaluationActivity } = deferredTimeShares;
  const timeShares =
    evaluationActivity === undefined
      ? null
      : getEvaluationTimeShares(evaluationActivity.groups);
  const rows: TableRow[] = nodes
    .filter(
      (node) =>
        trimmedFilter.length === 0 ||
        node.name.toLowerCase().includes(trimmedFilter) ||
        node.project.name.toLowerCase().includes(trimmedFilter)
    )
    .map((node) => ({
      ...node,
      timeShare:
        evaluationActivity === undefined || timeShares === null
          ? { status: "loading" }
          : {
              status: "loaded",
              timeShare: timeShares.get(node.id),
              excludesUntracedEvaluators:
                evaluationActivity.excludesUntracedEvaluators,
            },
    }));
  const heldRowIndexById = new Map(
    heldRowIds?.map((rowId, index) => [rowId, index])
  );
  const tableData =
    heldRowIds === null
      ? rows
      : rows.toSorted(
          (rowA, rowB) =>
            (heldRowIndexById.get(rowA.id) ?? heldRowIds.length) -
            (heldRowIndexById.get(rowB.id) ?? heldRowIds.length)
        );
  const serverQueuedCount = data.evaluationQueue.queuedCount;
  // Only shown rows count, so a filter that hides a selected row also keeps
  // it out of a delete.
  const selectedEvaluators = rows
    .filter((row) => rowSelection[row.id])
    .map((row) => ({ id: row.id, name: row.name, kind: row.evaluator.kind }));
  const { selectRow } = useShiftClickRowSelection<TableRow>({
    resetKey: data,
  });
  const columns: ColumnDef<TableRow>[] = [
    createRowSelectionColumn<TableRow>({ selectRow }),
    {
      id: "enabled",
      header: "enabled",
      size: 80,
      enableSorting: false,
      cell: ({ row }) => (
        <StopPropagation>
          <ProjectEvaluatorEnabledSwitch
            projectEvaluatorId={row.original.id}
            name={row.original.name}
            enabled={row.original.enabled}
            updatedAt={row.original.updatedAt}
            clearableCount={getClearableCount(row.original.runSummary)}
          />
        </StopPropagation>
      ),
    },
    {
      id: "name",
      header: "name",
      size: 200,
      accessorFn: (row) => row.name,
      cell: ({ row }) => (
        <Flex direction="row" gap="size-100" alignItems="center">
          <ProjectEvaluatorTargetIcon target={row.original.evaluationTarget} />
          <Link to={getProjectEvaluatorDetailsPath(row.original)}>
            <Truncate maxWidth="100%">{row.original.name}</Truncate>
          </Link>
        </Flex>
      ),
    },
    {
      id: "status",
      header: "status",
      size: 120,
      accessorFn: (row) => row.runSummary.status,
      cell: ({ row }) => (
        <ProjectEvaluatorStatusCell projectEvaluator={row.original} />
      ),
    },
    {
      id: "project",
      header: "project",
      size: 180,
      accessorFn: (row) => row.project.name,
      cell: ({ row }) => (
        <ProjectLink
          name={row.original.project.name}
          to={`/projects/${encodeURIComponent(row.original.project.id)}/evaluators`}
        />
      ),
    },
    {
      id: "queue",
      header: () => (
        <ColumnHeaderWithHelp help="Evaluations waiting, retrying or running now, and how long the oldest has waited.">
          in queue
        </ColumnHeaderWithHelp>
      ),
      size: 110,
      meta: { textAlign: "right" },
      sortDescFirst: true,
      accessorFn: (row) => row.runSummary.queuedCount,
      cell: ({ row }) => (
        <ProjectEvaluatorQueueCell queuedWork={row.original.runSummary} />
      ),
    },
    {
      id: "share",
      header: () => (
        <ColumnHeaderWithHelp help="This evaluator's share of all queued evaluations.">
          share of server queue
        </ColumnHeaderWithHelp>
      ),
      size: 180,
      meta: { textAlign: "right" },
      sortDescFirst: true,
      accessorFn: (row) =>
        getEvaluatorShareOfServerQueue({
          evaluatorQueuedCount: row.runSummary.queuedCount,
          serverQueuedCount,
        }),
      cell: ({ getValue }) => (
        <ServerQueueShareCell
          share={getValue() as number}
          isServerQueueEmpty={serverQueuedCount === 0}
        />
      ),
    },
    {
      id: "load",
      header: () => (
        <ColumnHeaderWithHelp help="Share of all evaluation time on the server in the time range.">
          server time share
        </ColumnHeaderWithHelp>
      ),
      size: 150,
      meta: { textAlign: "right" },
      sortDescFirst: true,
      sortUndefined: "last",
      // Tracing off shows no share, so it sorts with the rows that have none,
      // as do all rows while the shares load.
      accessorFn: (row) =>
        row.tracingEnabled && row.timeShare.status === "loaded"
          ? row.timeShare.timeShare?.share
          : undefined,
      cell: ({ row }) => {
        const { timeShare, tracingEnabled } = row.original;
        if (tracingEnabled && timeShare.status === "loading") {
          return <ProjectEvaluatorTimeShareSkeleton />;
        }
        return (
          <ProjectEvaluatorTimeShareValue
            timeShare={
              timeShare.status === "loaded" ? timeShare.timeShare : undefined
            }
            isTracingEnabled={tracingEnabled}
            excludesUntracedEvaluators={
              timeShare.status === "loaded" &&
              timeShare.excludesUntracedEvaluators
            }
            scope="server"
          />
        );
      },
    },
    {
      id: "lag",
      header: () => (
        <ColumnHeaderWithHelp help="95% of evaluations that finished in the time range, failures included, did so within this long of being queued. Hover a value for p50 and p99.">
          lag p95
        </ColumnHeaderWithHelp>
      ),
      size: 120,
      meta: { textAlign: "right" },
      sortDescFirst: true,
      sortUndefined: "last",
      accessorFn: (row) => row.lag?.p95Seconds,
      cell: ({ row }) => <ProjectEvaluatorLagCell lag={row.original.lag} />,
    },
    {
      id: "failures",
      header: () => (
        <ColumnHeaderWithHelp help="Share of evaluations that finished in the time range and were given up on, because retries ran out or the error is not retried.">
          failure rate
        </ColumnHeaderWithHelp>
      ),
      size: 130,
      meta: { textAlign: "right" },
      sortDescFirst: true,
      sortUndefined: "last",
      accessorFn: (row) => row.failureSummary.failureRate ?? undefined,
      cell: ({ row }) => (
        <ProjectEvaluatorFailuresCell
          failureSummary={row.original.failureSummary}
        />
      ),
    },
    {
      id: "kind",
      header: "kind",
      size: 80,
      accessorFn: (row) => row.evaluator.kind,
      cell: ({ row }) => (
        <EvaluatorKindToken kind={row.original.evaluator.kind} />
      ),
    },
    {
      id: "cost",
      header: () => (
        <ColumnHeaderWithHelp help="Token cost of this evaluator's LLM calls in the time range. Evaluators that make no LLM calls have no cost.">
          total cost
        </ColumnHeaderWithHelp>
      ),
      size: 120,
      meta: { textAlign: "right" },
      sortDescFirst: true,
      sortUndefined: "last",
      accessorFn: (row) => row.costSummary?.total.cost ?? undefined,
      cell: ({ row }) => (
        <ProjectEvaluatorCost
          evaluatorKind={row.original.evaluator.kind}
          costSummary={row.original.costSummary}
          isTracingEnabled={row.original.tracingEnabled}
        />
      ),
    },
    {
      id: "averageCost",
      header: () => (
        <ColumnHeaderWithHelp help="Total cost divided by the number of evaluations traced in the time range.">
          avg cost / evaluation
        </ColumnHeaderWithHelp>
      ),
      size: 170,
      meta: { textAlign: "right" },
      sortDescFirst: true,
      sortUndefined: "last",
      accessorFn: (row) => {
        const cost = row.costSummary?.total.cost;
        const runCount = row.tracedEvaluationCount;
        return cost != null && runCount != null && runCount > 0
          ? cost / runCount
          : undefined;
      },
      cell: ({ row }) => (
        <ProjectEvaluatorAverageCost
          evaluatorKind={row.original.evaluator.kind}
          costSummary={row.original.costSummary}
          runCount={row.original.tracedEvaluationCount}
          isTracingEnabled={row.original.tracingEnabled}
        />
      ),
    },
    // Pinned to the right edge like the prompts table's actions column.
    {
      id: ACTIONS_COLUMN_ID,
      header: "",
      size: 150,
      enableSorting: false,
      cell: ({ row }) => (
        <ProjectEvaluatorRowActions
          projectEvaluatorId={row.original.id}
          evaluatorKind={row.original.evaluator.kind}
          evaluatorName={row.original.name}
          onEdit={() =>
            navigate(`${getProjectEvaluatorDetailsPath(row.original)}/edit`)
          }
          onDuplicate={({ projectEvaluatorId, kind }) =>
            navigate(
              duplicateProjectEvaluatorPath({
                projectRootPath: `/projects/${encodeURIComponent(row.original.project.id)}`,
                projectEvaluatorId,
                kind,
              })
            )
          }
          onDeleted={onEvaluatorsDeleted}
        />
      ),
    },
  ];
  const columnVisibility = useProjectEvaluatorsTabTableContext(
    (state) => state.columnVisibility
  );
  const setColumnVisibility = useProjectEvaluatorsTabTableContext(
    (state) => state.setColumnVisibility
  );
  const columnSizing = useProjectEvaluatorsTabTableContext(
    (state) => state.columnSizing
  );
  const setColumnSizing = useProjectEvaluatorsTabTableContext(
    (state) => state.setColumnSizing
  );
  const columnOrder = useProjectEvaluatorsTabTableContext(
    (state) => state.columnOrder
  );
  const setColumnOrder = useProjectEvaluatorsTabTableContext(
    (state) => state.setColumnOrder
  );
  const {
    leafColumnOrder,
    visibleColumnOrder,
    onVisibleColumnOrderChange,
    getColumnOrderIndex,
  } = useColumnOrder({
    columns,
    columnOrder,
    onColumnOrderChange: setColumnOrder,
    columnVisibility,
    // The pinned columns keep their places on the table's edges.
    nonOrderableColumnIds: NON_ORDERABLE_COLUMN_IDS,
  });
  const table = useTable({
    features: appTableFeatures,
    data: tableData,
    columns,
    manualSorting: heldRowIds !== null,
    state: {
      sorting,
      rowSelection,
      columnSizing,
      columnVisibility,
      columnOrder: leafColumnOrder,
      columnPinning: COLUMN_PINNING,
    },
    columnResizeMode: "onChange",
    onSortingChange,
    onColumnSizingChange: setColumnSizing,
    onColumnVisibilityChange: setColumnVisibility,
    enableRowSelection: true,
    onRowSelectionChange: setRowSelection,
    getRowId: (row) => row.id,
  });
  const columnSizeVars: Record<string, number> = {};
  for (const header of table.getFlatHeaders()) {
    columnSizeVars[`--header-${header.id}-size`] = header.getSize();
    columnSizeVars[`--col-${header.column.id}-size`] = header.column.getSize();
  }
  const tableRows = table.getRowModel().rows;
  if (heldRowOrder !== null && heldRowIds === null) {
    setHeldRowOrder({ rowIds: tableRows.map((row) => row.id), sorting });
  }
  const holdRowOrder = () =>
    setHeldRowOrder(
      (rowOrder) =>
        rowOrder ?? { rowIds: tableRows.map((row) => row.id), sorting }
    );
  return (
    <>
      <ColumnOrderingProvider
        columnOrder={visibleColumnOrder}
        onColumnOrderChange={onVisibleColumnOrderChange}
      >
        <table
          css={tableCSS}
          aria-label="Project evaluators across all projects"
          style={{
            ...columnSizeVars,
            width: table.getTotalSize(),
            minWidth: "100%",
          }}
        >
          <thead>
            {table.getHeaderGroups().map((headerGroup) => (
              <tr key={headerGroup.id}>
                {headerGroup.headers.map((header) => {
                  const sortDir = header.column.getIsSorted();
                  const toggleSorting = header.column.getToggleSortingHandler();
                  return (
                    <ColumnHeaderCell
                      key={header.id}
                      colSpan={header.colSpan}
                      columnId={header.column.id}
                      index={getColumnOrderIndex(header.column.id)}
                      label={
                        typeof header.column.columnDef.header === "string"
                          ? header.column.columnDef.header
                          : COLUMN_LABELS[header.column.id]
                      }
                      // `tableCSS` reads the attribute to align the sort control with it
                      align={header.column.columnDef.meta?.textAlign}
                      aria-sort={
                        sortDir === "asc"
                          ? "ascending"
                          : sortDir === "desc"
                            ? "descending"
                            : header.column.getCanSort()
                              ? "none"
                              : undefined
                      }
                      style={{
                        width: `calc(var(--header-${header.id}-size) * 1px)`,
                        ...(header.column.getIsPinned()
                          ? {
                              ...getCommonPinningStyles(header.column),
                              zIndex: 3,
                            }
                          : {}),
                      }}
                    >
                      {header.isPlaceholder ? null : (
                        <>
                          {header.column.getCanSort() ? (
                            <div
                              className="sort"
                              role="button"
                              tabIndex={0}
                              onClick={toggleSorting}
                              onKeyDown={(event) => {
                                // a div carrying a click handler is not a button; give it
                                // the keys one would have so the table can be sorted
                                // without a mouse
                                if (
                                  event.key === "Enter" ||
                                  event.key === " "
                                ) {
                                  event.preventDefault();
                                  toggleSorting?.(event);
                                }
                              }}
                            >
                              {flexRender(
                                header.column.columnDef.header,
                                header.getContext()
                              )}
                              {sortDir ? (
                                <Icon
                                  className="sort-icon"
                                  svg={
                                    sortDir === "asc" ? (
                                      <Icons.CaretUpFilled />
                                    ) : (
                                      <Icons.CaretDownFilled />
                                    )
                                  }
                                />
                              ) : null}
                            </div>
                          ) : (
                            flexRender(
                              header.column.columnDef.header,
                              header.getContext()
                            )
                          )}
                          {header.column.getCanResize() ? (
                            <div
                              onMouseDown={header.getResizeHandler()}
                              onTouchStart={header.getResizeHandler()}
                              className={`resizer ${
                                header.column.getIsResizing()
                                  ? "isResizing"
                                  : ""
                              }`}
                            />
                          ) : null}
                        </>
                      )}
                    </ColumnHeaderCell>
                  );
                })}
              </tr>
            ))}
          </thead>
          {tableRows.length === 0 ? (
            <TableEmptyWrap>
              {trimmedFilter.length > 0 ? (
                <CompactEmptyState
                  icon={<Icon svg={<Icons.Scale />} />}
                  description="No project evaluators"
                  isFiltered
                />
              ) : (
                <EvaluatorsEmpty scope="project" />
              )}
            </TableEmptyWrap>
          ) : (
            // Over and out rather than enter and leave: React's enter and
            // leave count a menu or dialog opened from a row as part of it.
            <tbody
              onPointerOver={(event) => {
                if (
                  event.target instanceof Node &&
                  event.currentTarget.contains(event.target)
                ) {
                  holdRowOrder();
                }
              }}
              onPointerOut={(event) => {
                if (
                  !(
                    event.relatedTarget instanceof Node &&
                    event.currentTarget.contains(event.relatedTarget)
                  ) &&
                  !event.currentTarget.querySelector(":focus-visible")
                ) {
                  setHeldRowOrder(null);
                }
              }}
              onFocus={(event) => {
                if (event.target.matches(":focus-visible")) {
                  holdRowOrder();
                }
              }}
              onBlur={(event) => {
                if (
                  !event.currentTarget.contains(event.relatedTarget) &&
                  !event.currentTarget.matches(":hover")
                ) {
                  setHeldRowOrder(null);
                }
              }}
            >
              {tableRows.map((row) => (
                <tr key={row.id}>
                  {row.getVisibleCells().map((cell) => (
                    <td
                      key={cell.id}
                      style={{
                        ...getCommonPinningStyles(cell.column),
                        width: `calc(var(--col-${cell.column.id}-size) * 1px)`,
                        maxWidth: `calc(var(--col-${cell.column.id}-size) * 1px)`,
                        overflow: "hidden",
                        whiteSpace: "nowrap",
                        textAlign: cell.column.columnDef.meta?.textAlign,
                        userSelect:
                          cell.column.id === CHECKBOX_COLUMN_ID
                            ? "none"
                            : undefined,
                      }}
                    >
                      {flexRender(
                        cell.column.columnDef.cell,
                        cell.getContext()
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          )}
        </table>
      </ColumnOrderingProvider>
      {selectedEvaluators.length > 0 ? (
        <>
          <EvaluatorSelectionToolbar
            selectedCount={selectedEvaluators.length}
            onClearSelection={() => setRowSelection({})}
            onDelete={() => setIsDeleteDialogOpen(true)}
          />
          <DeleteProjectEvaluatorDialog
            projectEvaluators={selectedEvaluators}
            isOpen={isDeleteDialogOpen}
            onOpenChange={setIsDeleteDialogOpen}
            onDeleted={() => {
              setRowSelection({});
              onEvaluatorsDeleted();
            }}
          />
        </>
      ) : null}
    </>
  );
}
