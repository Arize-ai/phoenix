import { css } from "@emotion/react";
import type {
  ColumnPinningState,
  OnChangeFn,
  RowSelectionState,
} from "@tanstack/react-table";
import { functionalUpdate, flexRender, useTable } from "@tanstack/react-table";
import {
  createContext,
  startTransition,
  Suspense,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { graphql, readInlineData, usePaginationFragment } from "react-relay";
import { useNavigate } from "react-router";
import type { GraphQLResponse, Observable } from "relay-runtime";

import {
  Flex,
  Icon,
  Icons,
  Link,
  LoadMoreButton,
  Text,
  View,
} from "@phoenix/components";
import { CompactEmptyState } from "@phoenix/components/core/empty";
import { PythonSVG, TypeScriptSVG } from "@phoenix/components/core/icon/Icons";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import type { TimeRangeISOStrings } from "@phoenix/components/datetime";
import { useTimeRange } from "@phoenix/components/datetime";
import type { EvaluatorDuplicateKind } from "@phoenix/components/evaluators/evaluatorDuplicate";
import { EvaluatorKindToken } from "@phoenix/components/evaluators/EvaluatorKindToken";
import { GenerativeProviderIcon } from "@phoenix/components/generative";
import { SandboxConfigLabel } from "@phoenix/components/sandbox/SandboxConfigLabel";
import { StopPropagation } from "@phoenix/components/StopPropagation";
import {
  ACTIONS_COLUMN_ID,
  CHECKBOX_COLUMN_ID,
  CHECKBOX_COLUMN_PINNING,
  ColumnHeaderCell,
  ColumnOrderingProvider,
  createRowSelectionColumn,
  useColumnOrder,
  useShiftClickRowSelection,
} from "@phoenix/components/table";
import { ColumnHeaderWithHelp } from "@phoenix/components/table/ColumnHeaderWithHelp";
import {
  getCommonPinningStyles,
  selectableTableCSS,
} from "@phoenix/components/table/styles";
import { TableEmptyWrap } from "@phoenix/components/table/TableEmptyWrap";
import type { ColumnDef } from "@phoenix/components/table/tableFeatures";
import { appTableFeatures } from "@phoenix/components/table/tableFeatures";
import { TimestampCell } from "@phoenix/components/table/TimestampCell";
import { useProjectEvaluatorsTableContext } from "@phoenix/contexts/ProjectEvaluatorsTableContext";
import { useStreamState } from "@phoenix/contexts/StreamStateContext";
import { getProjectEvaluatorResultAnnotations } from "@phoenix/hooks/useProjectEvaluatorResultAnnotations";
import { useUTCOffsetMinutes } from "@phoenix/hooks/useUTCOffsetMinutes";
import { DecisionCell } from "@phoenix/pages/evaluators/DecisionCell";
import { PromptCell } from "@phoenix/pages/evaluators/PromptCell";
import type { ProjectEvaluatorCost_cost$key } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorCost_cost.graphql";
import type { ProjectEvaluatorMeanScoreCell_scores$key } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorMeanScoreCell_scores.graphql";
import type { ProjectEvaluatorsTable_failures$key } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorsTable_failures.graphql";
import type { ProjectEvaluatorsTable_lag$key } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorsTable_lag.graphql";
import type { ProjectEvaluatorsTable_project$key } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorsTable_project.graphql";
import type { ProjectEvaluatorsTable_row$key } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorsTable_row.graphql";
import { getClearableCount } from "@phoenix/pages/project/evaluators/evaluationQueueCounts";
import { ProjectEvaluatorCostCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorCost";
import { ProjectEvaluatorEnabledSwitch } from "@phoenix/pages/project/evaluators/ProjectEvaluatorEnabledSwitch";
import { ProjectEvaluatorFailuresCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorFailuresCell";
import {
  formatEvaluationTarget,
  formatEvaluationTargetPlural,
  formatSamplingRate,
} from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { ProjectEvaluatorLagCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorLagCell";
import {
  EvaluatorResultsProvider,
  ProjectEvaluatorMeanScoreCellSkeleton,
  ProjectEvaluatorMeanScoreHeader,
  ProjectEvaluatorResultsCell,
} from "@phoenix/pages/project/evaluators/ProjectEvaluatorMeanScoreCell";
import {
  useProjectEvaluatorCreationPaths,
  useProjectEvaluatorPaths,
} from "@phoenix/pages/project/evaluators/projectEvaluatorPaths";
import { ProjectEvaluatorQueueCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorQueueCell";
import { ProjectEvaluatorRowActions } from "@phoenix/pages/project/evaluators/ProjectEvaluatorRowActions";
import type { EvaluatorScoreWindow } from "@phoenix/pages/project/evaluators/projectEvaluatorScoreWindow";
import {
  getEvaluatorScoreWindow,
  isSameEvaluatorScoreWindow,
} from "@phoenix/pages/project/evaluators/projectEvaluatorScoreWindow";
import {
  reconcileProjectEvaluatorSelection,
  type ProjectEvaluatorSelection,
  toRowSelectionState,
} from "@phoenix/pages/project/evaluators/projectEvaluatorSelection";
import { ProjectEvaluatorSelectionToolbar } from "@phoenix/pages/project/evaluators/ProjectEvaluatorSelectionToolbar";
import { ProjectEvaluatorsEmptyState } from "@phoenix/pages/project/evaluators/ProjectEvaluatorsEmptyState";
import { ProjectEvaluatorStatusCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorStatusCell";
import { ProjectEvaluatorTargetIcon } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTargetIcon";
import { ProjectEvaluatorProjectTimeShare } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTimeShare";
import { useClosedTimeRange } from "@phoenix/pages/project/metrics/useClosedTimeRange";
import { isModelProvider } from "@phoenix/utils/generativeUtils";

const PAGE_SIZE = 30;
/** Labels for columns whose header is not a plain string. */
const COLUMN_LABELS: Partial<Record<string, string>> = {
  results: "results",
};

// Module-level so the pinning keeps its identity across renders: tanstack's
// v9 store compares state slices by reference, and a fresh object every render
// reads as a state change that schedules another render.
const COLUMN_PINNING = {
  start: [...CHECKBOX_COLUMN_PINNING.start, "enabled"],
  end: [ACTIONS_COLUMN_ID],
} satisfies ColumnPinningState;

const scrollableAreaCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
`;

const readRow = (
  row: ProjectEvaluatorsTable_row$key &
    ProjectEvaluatorCost_cost$key &
    ProjectEvaluatorsTable_failures$key &
    ProjectEvaluatorsTable_lag$key &
    ProjectEvaluatorMeanScoreCell_scores$key
) => {
  const rowData = readInlineData<ProjectEvaluatorsTable_row$key>(
    graphql`
      fragment ProjectEvaluatorsTable_row on ProjectEvaluator @inline {
        id
        name
        evaluationTarget
        filterCondition
        samplingRate
        evaluationDelaySeconds
        enabled
        updatedAt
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
        evaluator {
          id
          kind
          # Selections must cover getProjectEvaluatorResultAnnotations, which
          # resolves the names and optimization metadata of the annotations the
          # evaluator writes for the mean score column.
          outputConfigs {
            ... on AnnotationConfigBase {
              name
              annotationType
            }
            ... on CategoricalAnnotationConfig {
              optimizationDirection
              values {
                label
                score
              }
            }
            ... on ContinuousAnnotationConfig {
              optimizationDirection
              lowerBound
              upperBound
            }
            ... on FreeformAnnotationConfig {
              optimizationDirection
              threshold
              lowerBound
              upperBound
            }
          }
          ... on LLMEvaluator {
            prompt {
              id
              name
            }
            promptVersionTag {
              name
            }
            promptVersion {
              modelName
              modelProvider
            }
          }
          ... on DecisionEvaluator {
            decisionVersionTag {
              name
            }
            decisionVersion {
              id
              decisionId
              decision {
                name
              }
              modelName
              modelProvider
            }
          }
          ... on CodeEvaluator {
            language
            sandboxConfig {
              id
              name
              enabled
              provider {
                backendType
                enabled
              }
            }
          }
        }
      }
    `,
    row
  );
  const failuresData = readInlineData<ProjectEvaluatorsTable_failures$key>(
    graphql`
      fragment ProjectEvaluatorsTable_failures on ProjectEvaluator
      @inline
      @argumentDefinitions(timeRange: { type: "TimeRange!" }) {
        failureSummary(timeRange: $timeRange) {
          failedCount
          evaluatedCount
          failureRate
          lastFailedAt
          lastError
        }
      }
    `,
    row
  );
  const lagData = readInlineData<ProjectEvaluatorsTable_lag$key>(
    graphql`
      fragment ProjectEvaluatorsTable_lag on ProjectEvaluator
      @inline
      @argumentDefinitions(timeRange: { type: "TimeRange!" }) {
        lag(timeRange: $timeRange) {
          p50Seconds
          p95Seconds
          p99Seconds
        }
      }
    `,
    row
  );
  return {
    ...rowData,
    ...failuresData,
    ...lagData,
    scores: row,
    cost: row,
  };
};

type TableRow = ReturnType<typeof readRow>;

/**
 * The time share cells' refresh key. Read through context rather than the
 * column definitions, which would remount every cell, and close any menu or
 * dialog open in a row, each time the key changes.
 */
const TimeShareFetchKeyContext = createContext<string | undefined>(undefined);

function TimeShareCell({
  projectEvaluatorId,
  projectId,
  isTracingEnabled,
}: {
  projectEvaluatorId: string;
  projectId: string;
  isTracingEnabled: boolean;
}) {
  const timeRange = useClosedTimeRange();
  const fetchKey = useContext(TimeShareFetchKeyContext);
  return (
    <ProjectEvaluatorProjectTimeShare
      projectEvaluatorId={projectEvaluatorId}
      projectId={projectId}
      timeRange={timeRange}
      fetchKey={fetchKey}
      isTracingEnabled={isTracingEnabled}
    />
  );
}

export function ProjectEvaluatorsTable({
  project,
  projectId,
  filter,
  timeRange,
  initialFilter,
  initialTimeRange,
  initialScoreWindow,
  initialIncludeMeanScore,
  initialRequest,
  selection,
  onSelectionChange,
}: {
  project: ProjectEvaluatorsTable_project$key;
  projectId: string;
  /** Free-text name search from the toolbar; empty means unfiltered. */
  filter: string;
  /** Selected project time range used by the cost, failure and lag aggregates. */
  timeRange: TimeRangeISOStrings;
  /** Normalized filter used to fetch the rows supplied by the owner query. */
  initialFilter: string;
  /** Time range used to fetch the rows supplied by the owner query. */
  initialTimeRange: TimeRangeISOStrings;
  /** Score window used to fetch the rows supplied by the owner query. */
  initialScoreWindow: EvaluatorScoreWindow;
  /** Whether the owner query fetched the results column's data. */
  initialIncludeMeanScore: boolean;
  /** The owner query's request, read for a failure after the rows render. */
  initialRequest: Observable<GraphQLResponse> | null | undefined;
  selection: ProjectEvaluatorSelection;
  onSelectionChange: (selection: ProjectEvaluatorSelection) => void;
}) {
  "use no memo";
  const {
    data,
    hasNext,
    isLoadingNext,
    loadNext: _loadNext,
    refetch,
  } = usePaginationFragment(
    graphql`
      fragment ProjectEvaluatorsTable_project on Project
      @refetchable(queryName: "ProjectEvaluatorsTablePaginationQuery")
      @argumentDefinitions(
        first: { type: "Int", defaultValue: 30 }
        after: { type: "String", defaultValue: null }
        filter: { type: "ProjectEvaluatorFilter", defaultValue: null }
        timeRange: { type: "TimeRange!" }
        scoreTimeRange: { type: "TimeRange!" }
        scorePreviousTimeRange: { type: "TimeRange!" }
        scoreTimeBinConfig: { type: "TimeBinConfig!" }
        includeMeanScore: { type: "Boolean!" }
      ) {
        evaluators(first: $first, after: $after, filter: $filter)
          @connection(key: "ProjectEvaluatorsTable_evaluators") {
          __id
          edges {
            node {
              ...ProjectEvaluatorsTable_row
              ...ProjectEvaluatorsTable_failures
                @arguments(timeRange: $timeRange)
              ...ProjectEvaluatorsTable_lag @arguments(timeRange: $timeRange)
              ...ProjectEvaluatorMeanScoreCell_scores
                @defer
                @arguments(
                  scoreTimeRange: $scoreTimeRange
                  scorePreviousTimeRange: $scorePreviousTimeRange
                  scoreTimeBinConfig: $scoreTimeBinConfig
                  includeMeanScore: $includeMeanScore
                )
              ...ProjectEvaluatorCost_cost
                @defer
                @arguments(timeRange: $timeRange)
            }
          }
        }
      }
    `,
    project
  );
  const connectionId = data.evaluators.__id;
  const trimmedFilter = filter.trim();
  const { timeRange: pageTimeRange } = useTimeRange();
  const utcOffsetMinutes = useUTCOffsetMinutes();
  // Memoized so an open-ended range resolves "now" once per range change
  // instead of minting new query variables (and refetches) every render.
  const scoreWindow = useMemo<EvaluatorScoreWindow>(
    () =>
      getEvaluatorScoreWindow({ timeRange: pageTimeRange, utcOffsetMinutes }),
    [pageTimeRange, utcOffsetMinutes]
  );
  const isMeanScoreColumnVisible = useProjectEvaluatorsTableContext(
    (state) => state.columnVisibility["results"] !== false
  );
  // Latched: once the results column has been shown, keep fetching its
  // data so hiding and re-showing it does not churn the connection. Set
  // during render (not in an effect) so the latch lands in the same pass.
  const [includeMeanScore, setIncludeMeanScore] = useState(
    initialIncludeMeanScore || isMeanScoreColumnVisible
  );
  if (isMeanScoreColumnVisible && !includeMeanScore) {
    setIncludeMeanScore(true);
  }
  const [deferredError, setDeferredError] = useState<string | null>(null);
  // Counts the refetches started, so that the owner request's failure counts
  // only until a refetch replaces the rows it delivered.
  const refetchCountRef = useRef(0);
  useEffect(() => {
    const refetchCount = refetchCountRef.current;
    const subscription = initialRequest?.subscribe({
      error: (error: Error) => {
        if (refetchCountRef.current === refetchCount) {
          setDeferredError(error.message);
        }
      },
    });
    return () => subscription?.unsubscribe();
  }, [initialRequest]);
  // Advances while the project page streams and new spans or evaluation
  // results land, so the rows refetch as evaluations run.
  const { fetchKey } = useStreamState();
  // Frozen at mount: they are compared only on the effect's first run, and a
  // loader revalidation (opening a slideover) passes fresh copies of the same
  // inputs that would otherwise re-run the effect and refetch.
  const [initialQueryInputs] = useState(() => ({
    filter: initialFilter,
    timeRange: initialTimeRange,
    scoreWindow: initialScoreWindow,
    includeMeanScore: initialIncludeMeanScore,
  }));
  const hasComparedInitialQueryInputs = useRef(false);
  // Filtered server-side; a client-side filter would only see the loaded page.
  useEffect(() => {
    if (!hasComparedInitialQueryInputs.current) {
      hasComparedInitialQueryInputs.current = true;
      const hasInitialFilter = trimmedFilter === initialQueryInputs.filter;
      const hasInitialTimeRange =
        timeRange.start === initialQueryInputs.timeRange.start &&
        timeRange.end === initialQueryInputs.timeRange.end;
      const hasInitialScoreWindow = isSameEvaluatorScoreWindow(
        scoreWindow,
        initialQueryInputs.scoreWindow
      );
      const hasInitialIncludeMeanScore =
        includeMeanScore === initialQueryInputs.includeMeanScore;
      // Avoid a duplicate request only when the rows supplied by the owner
      // query already answer the table's current filter, range, and columns.
      if (
        hasInitialFilter &&
        hasInitialTimeRange &&
        hasInitialScoreWindow &&
        hasInitialIncludeMeanScore
      ) {
        return;
      }
    }
    // A refetch starts over: the rows on screen are about to be replaced and
    // the refetch's own are still loading. Cleared outside the transition,
    // which keeps the current rows on screen until the refetch's can show.
    refetchCountRef.current += 1;
    setDeferredError(null);
    startTransition(() => {
      refetch(
        {
          after: null,
          first: PAGE_SIZE,
          filter: trimmedFilter ? { col: "name", value: trimmedFilter } : null,
          timeRange,
          scoreTimeRange: scoreWindow.timeRange,
          scorePreviousTimeRange: scoreWindow.previousTimeRange,
          scoreTimeBinConfig: scoreWindow.timeBinConfig,
          includeMeanScore,
        },
        {
          fetchPolicy: "store-and-network",
          onComplete: (error) => setDeferredError(error?.message ?? null),
        }
      );
    });
  }, [
    initialQueryInputs,
    trimmedFilter,
    refetch,
    timeRange,
    scoreWindow,
    includeMeanScore,
    fetchKey,
  ]);
  const loadNext = useCallback(() => {
    _loadNext(PAGE_SIZE, {
      UNSTABLE_extraVariables: {
        filter: trimmedFilter ? { col: "name", value: trimmedFilter } : null,
        timeRange,
        scoreTimeRange: scoreWindow.timeRange,
        scorePreviousTimeRange: scoreWindow.previousTimeRange,
        scoreTimeBinConfig: scoreWindow.timeBinConfig,
        includeMeanScore,
      },
      onComplete: (error) => {
        if (error != null) {
          setDeferredError(error.message);
        }
      },
    });
  }, [_loadNext, trimmedFilter, timeRange, scoreWindow, includeMeanScore]);
  const tableData = useMemo(
    () => data.evaluators.edges.map(({ node }) => readRow(node)),
    [data.evaluators.edges]
  );
  // Every evaluator's share depends on the others, so a delete refreshes the
  // shares of the rows that stay.
  const [deletionCount, setDeletionCount] = useState(0);
  const countDeletion = useCallback(
    () => setDeletionCount((count) => count + 1),
    []
  );
  const evaluatorsById = useMemo<ProjectEvaluatorSelection>(
    () =>
      Object.fromEntries(
        tableData.map(({ id, name, evaluationTarget, evaluator }) => [
          id,
          { evaluationTarget, name, kind: evaluator.kind },
        ])
      ),
    [tableData]
  );
  const rowSelection = useMemo(
    () => toRowSelectionState(selection),
    [selection]
  );
  const handleRowSelectionChange = useCallback<OnChangeFn<RowSelectionState>>(
    (updater) => {
      const nextRowSelection = functionalUpdate(updater, rowSelection);
      onSelectionChange(
        reconcileProjectEvaluatorSelection({
          nextRowSelection,
          previousSelection: selection,
          evaluatorsById,
        })
      );
    },
    [onSelectionChange, rowSelection, selection, evaluatorsById]
  );
  const navigate = useNavigate();
  const paths = useProjectEvaluatorPaths();
  const openEditSlideover = useCallback(
    (projectEvaluatorId: string) => navigate(paths.edit(projectEvaluatorId)),
    [navigate, paths]
  );
  const creationPaths = useProjectEvaluatorCreationPaths();
  const openDuplicateSlideover = useCallback(
    (args: { projectEvaluatorId: string; kind: EvaluatorDuplicateKind }) =>
      navigate(creationPaths.duplicate(args)),
    [navigate, creationPaths]
  );
  const { selectRow } = useShiftClickRowSelection<TableRow>({
    resetKey: tableData,
  });
  const columns = useMemo<ColumnDef<TableRow>[]>(
    () => [
      createRowSelectionColumn<TableRow>({ selectRow, size: 40 }),
      {
        id: "enabled",
        header: "enabled",
        size: 90,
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
        header: "name",
        size: 200,
        accessorKey: "name",
        cell: ({ getValue, row }) => (
          <Flex direction="row" gap="size-100" alignItems="center">
            <ProjectEvaluatorTargetIcon
              target={row.original.evaluationTarget}
            />
            <Link to={paths.details(row.original.id)}>
              <Truncate maxWidth="100%">{getValue() as string}</Truncate>
            </Link>
          </Flex>
        ),
      },
      {
        id: "status",
        header: "status",
        size: 130,
        cell: ({ row }) => (
          <ProjectEvaluatorStatusCell projectEvaluator={row.original} />
        ),
      },
      {
        id: "results",
        // The header reads the score window from context so the column def —
        // and with it the cell component identity tanstack renders — stays
        // stable when the window changes. A def that closed over the window
        // would remount every cell on each live-range re-anchor.
        header: () => <ProjectEvaluatorMeanScoreHeader />,
        // Room for the widest common pill and change (a label row's
        // "positive 50% ▼ 8.6 pts") beside the fixed-width chart every row
        // shares, so the charts line up.
        size: 352,
        cell: ({ row }) => {
          const annotations = getProjectEvaluatorResultAnnotations({
            name: row.original.name,
            outputConfigs: row.original.evaluator.outputConfigs,
          });
          return (
            <Suspense
              fallback={
                <ProjectEvaluatorMeanScoreCellSkeleton
                  annotations={annotations}
                />
              }
            >
              <ProjectEvaluatorResultsCell
                annotations={annotations}
                projectEvaluator={row.original.scores}
              />
            </Suspense>
          );
        },
      },
      {
        id: "queue",
        header: "in queue",
        size: 96,
        meta: { textAlign: "right" },
        cell: ({ row }) => (
          <ProjectEvaluatorQueueCell queuedWork={row.original.runSummary} />
        ),
      },
      {
        id: "load",
        // Kept on one line: the table's layout wraps headers at spaces.
        header: () => (
          <ColumnHeaderWithHelp help="Share of this project's evaluation time in the time range.">
            eval{"\u00a0"}time{"\u00a0"}share
          </ColumnHeaderWithHelp>
        ),
        size: 130,
        meta: { textAlign: "right" },
        cell: ({ row }) => (
          <TimeShareCell
            projectEvaluatorId={row.original.id}
            projectId={projectId}
            isTracingEnabled={row.original.tracingEnabled}
          />
        ),
      },
      {
        id: "lag",
        header: "lag p95",
        size: 80,
        meta: { textAlign: "right" },
        cell: ({ row }) => <ProjectEvaluatorLagCell lag={row.original.lag} />,
      },
      {
        id: "failures",
        header: "failure rate",
        size: 110,
        meta: { textAlign: "right" },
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
        cell: ({ row }) => (
          <EvaluatorKindToken kind={row.original.evaluator.kind} />
        ),
      },
      {
        id: "prompt",
        header: "prompt / decision",
        // Room for a name and a tag at their 10rem truncation widths, so both read.
        size: 360,
        cell: ({ row }) => {
          const {
            prompt,
            promptVersionTag,
            decisionVersion,
            decisionVersionTag,
          } = row.original.evaluator;
          if (decisionVersion) {
            return (
              <DecisionCell
                decisionVersion={decisionVersion}
                decisionVersionTag={decisionVersionTag?.name}
              />
            );
          }
          if (!prompt) {
            return <Text color="text-700">--</Text>;
          }
          return (
            <PromptCell
              prompt={prompt}
              promptVersionTag={promptVersionTag?.name}
            />
          );
        },
      },
      {
        id: "model",
        header: "model",
        size: 180,
        cell: ({ row }) => {
          const modelVersion =
            row.original.evaluator.promptVersion ??
            row.original.evaluator.decisionVersion;
          if (!modelVersion) {
            return <Text color="text-700">--</Text>;
          }
          const { modelName, modelProvider } = modelVersion;
          const providerIsValid = isModelProvider(modelProvider);
          return (
            <Flex direction="row" gap="size-100" alignItems="center">
              {providerIsValid && (
                <GenerativeProviderIcon provider={modelProvider} height={16} />
              )}
              <Text minWidth={0}>
                <Truncate>{modelName}</Truncate>
              </Text>
            </Flex>
          );
        },
      },
      {
        id: "cost",
        header: "total cost",
        size: 120,
        meta: { textAlign: "right" },
        cell: ({ row }) => (
          <ProjectEvaluatorCostCell
            measure="total"
            evaluatorKind={row.original.evaluator.kind}
            isTracingEnabled={row.original.tracingEnabled}
            projectEvaluator={row.original.cost}
          />
        ),
      },
      {
        id: "averageCost",
        header: "avg cost / evaluation",
        size: 200,
        meta: { textAlign: "right" },
        cell: ({ row }) => (
          <ProjectEvaluatorCostCell
            measure="average"
            evaluatorKind={row.original.evaluator.kind}
            isTracingEnabled={row.original.tracingEnabled}
            projectEvaluator={row.original.cost}
          />
        ),
      },
      {
        id: "language",
        header: "language",
        size: 110,
        cell: ({ row }) => {
          const language = row.original.evaluator.language;
          if (!language) {
            return <Text color="text-700">--</Text>;
          }
          return (
            <Flex direction="row" gap="size-100" alignItems="center">
              {language === "PYTHON" ? <PythonSVG /> : <TypeScriptSVG />}
              <Text>{language === "PYTHON" ? "Python" : "TypeScript"}</Text>
            </Flex>
          );
        },
      },
      {
        id: "sandbox",
        header: "sandbox",
        size: 160,
        cell: ({ row }) => {
          const sandboxConfig = row.original.evaluator.sandboxConfig;
          if (!sandboxConfig) {
            return <Text color="text-700">--</Text>;
          }
          return (
            <SandboxConfigLabel
              sandboxConfigId={sandboxConfig.id}
              name={sandboxConfig.name}
              backendType={sandboxConfig.provider.backendType}
            />
          );
        },
      },
      {
        id: "target",
        header: "target",
        size: 110,
        // A disabled evaluator already reads as not running from its own
        // column, so only flag scope-driven reasons here.
        cell: ({ row }) => (
          <Text>{formatEvaluationTarget(row.original.evaluationTarget)}</Text>
        ),
      },
      {
        id: "filter",
        header: "filter",
        size: 180,
        cell: ({ row }) => (
          <Text color={row.original.filterCondition ? undefined : "text-700"}>
            {row.original.filterCondition ||
              `All ${formatEvaluationTargetPlural(row.original.evaluationTarget)}`}
          </Text>
        ),
      },
      {
        id: "sampling",
        header: "sampling",
        size: 100,
        cell: ({ row }) => formatSamplingRate(row.original.samplingRate),
      },
      {
        id: "updatedAt",
        header: "last updated",
        size: 160,
        accessorKey: "updatedAt",
        cell: TimestampCell,
      },
      {
        id: ACTIONS_COLUMN_ID,
        header: "",
        size: 150,
        enableSorting: false,
        cell: ({ row }) => (
          <ProjectEvaluatorRowActions
            projectEvaluatorId={row.original.id}
            projectId={projectId}
            evaluatorKind={row.original.evaluator.kind}
            evaluatorName={row.original.name}
            connectionIds={[connectionId]}
            onEdit={openEditSlideover}
            onDuplicate={openDuplicateSlideover}
            onDeleted={countDeletion}
          />
        ),
      },
    ],
    [
      projectId,
      connectionId,
      openEditSlideover,
      openDuplicateSlideover,
      paths,
      selectRow,
      countDeletion,
    ]
  );
  const columnVisibility = useProjectEvaluatorsTableContext(
    (state) => state.columnVisibility
  );
  const setColumnVisibility = useProjectEvaluatorsTableContext(
    (state) => state.setColumnVisibility
  );
  const columnSizing = useProjectEvaluatorsTableContext(
    (state) => state.columnSizing
  );
  const setColumnSizing = useProjectEvaluatorsTableContext(
    (state) => state.setColumnSizing
  );
  const storedColumnOrder = useProjectEvaluatorsTableContext(
    (state) => state.columnOrder
  );
  const setColumnOrder = useProjectEvaluatorsTableContext(
    (state) => state.setColumnOrder
  );
  const {
    leafColumnOrder,
    visibleColumnOrder,
    onVisibleColumnOrderChange,
    getColumnOrderIndex,
  } = useColumnOrder({
    columns,
    columnOrder: storedColumnOrder,
    onColumnOrderChange: setColumnOrder,
    columnVisibility,
    // The pinned columns keep their places on the table's outer edges.
    nonOrderableColumnIds: [CHECKBOX_COLUMN_ID, "enabled", ACTIONS_COLUMN_ID],
  });
  const table = useTable({
    features: appTableFeatures,
    columns,
    data: tableData,
    state: {
      columnPinning: COLUMN_PINNING,
      columnSizing,
      columnVisibility,
      columnOrder: leafColumnOrder,
      rowSelection,
    },
    columnResizeMode: "onChange",
    onColumnSizingChange: setColumnSizing,
    onColumnVisibilityChange: setColumnVisibility,
    onRowSelectionChange: handleRowSelectionChange,
    enableRowSelection: true,
    getRowId: (row) => row.id,
  });
  const { columnResizing } = table.state;
  const getFlatHeaders = table.getFlatHeaders;
  /**
   * Calculate all column sizes at once at the root table level
   * and pass them down as CSS variables to the <table> element.
   * This avoids calling `column.getSize()` on every render for every cell.
   * @see https://tanstack.com/table/v8/docs/framework/react/examples/column-resizing-performant
   */
  const columnSizeVars = useMemo(() => {
    const headers = getFlatHeaders();
    const colSizes: { [key: string]: number } = {};
    for (let i = 0; i < headers.length; i++) {
      const header = headers[i]!;
      colSizes[`--header-${header.id}-size`] = header.getSize();
      colSizes[`--col-${header.column.id}-size`] = header.column.getSize();
    }
    return colSizes;
    // Disabled lint as per tanstack docs linked above

    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [getFlatHeaders, columnResizing, columnSizing]);
  const rows = table.getRowModel().rows;
  const isEmpty = rows.length === 0;
  const isFiltered = trimmedFilter.length > 0;
  if (isEmpty && !isFiltered) {
    return (
      <div css={scrollableAreaCSS}>
        <ProjectEvaluatorsEmptyState />
      </div>
    );
  }
  return (
    <div css={scrollableAreaCSS}>
      <TimeShareFetchKeyContext.Provider value={`${fetchKey} ${deletionCount}`}>
        <EvaluatorResultsProvider
          scoreWindow={scoreWindow}
          deferredError={deferredError}
        >
          <ColumnOrderingProvider
            columnOrder={visibleColumnOrder}
            onColumnOrderChange={onVisibleColumnOrderChange}
          >
            <table
              css={selectableTableCSS}
              aria-label="Project evaluators"
              style={{
                ...columnSizeVars,
                width: table.getTotalSize(),
                minWidth: "100%",
              }}
            >
              <thead>
                {table.getHeaderGroups().map((headerGroup) => (
                  <tr key={headerGroup.id}>
                    {headerGroup.headers.map((header) => (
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
                            <div
                              style={{
                                textAlign:
                                  header.column.columnDef.meta?.textAlign,
                              }}
                            >
                              {flexRender(
                                header.column.columnDef.header,
                                header.getContext()
                              )}
                            </div>
                            <div
                              {...{
                                onMouseDown: header.getResizeHandler(),
                                onTouchStart: header.getResizeHandler(),
                                className: `resizer ${
                                  header.column.getIsResizing()
                                    ? "isResizing"
                                    : ""
                                }`,
                              }}
                            />
                          </>
                        )}
                      </ColumnHeaderCell>
                    ))}
                  </tr>
                ))}
              </thead>
              {isEmpty ? (
                <TableEmptyWrap>
                  <CompactEmptyState
                    icon={<Icon svg={<Icons.Scale />} />}
                    description="No evaluators"
                    isFiltered={isFiltered}
                  />
                </TableEmptyWrap>
              ) : (
                <tbody>
                  {rows.map((row) => (
                    <tr
                      key={row.id}
                      onClick={() => navigate(paths.details(row.original.id))}
                    >
                      {row.getVisibleCells().map((cell) => {
                        const colSizeVar = `--col-${cell.column.id}-size`;
                        return (
                          <td
                            key={cell.id}
                            style={{
                              width: `calc(var(${colSizeVar}) * 1px)`,
                              maxWidth: `calc(var(${colSizeVar}) * 1px)`,
                              overflow: "hidden",
                              textOverflow: "ellipsis",
                              whiteSpace: "nowrap",
                              textAlign: cell.column.columnDef.meta?.textAlign,
                              userSelect:
                                cell.column.id === CHECKBOX_COLUMN_ID
                                  ? "none"
                                  : undefined,
                              ...(cell.column.getIsPinned()
                                ? getCommonPinningStyles(cell.column)
                                : {}),
                            }}
                          >
                            {flexRender(
                              cell.column.columnDef.cell,
                              cell.getContext()
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              )}
            </table>
          </ColumnOrderingProvider>
        </EvaluatorResultsProvider>
      </TimeShareFetchKeyContext.Provider>
      {Object.keys(selection).length > 0 ? (
        <ProjectEvaluatorSelectionToolbar
          projectId={projectId}
          selection={selection}
          evaluatorsById={evaluatorsById}
          connectionIds={[connectionId]}
          onClearSelection={() => onSelectionChange({})}
          onDeleted={countDeletion}
        />
      ) : null}
      {hasNext ? (
        <View padding="size-100">
          <Flex justifyContent="center">
            <LoadMoreButton
              isLoadingNext={isLoadingNext}
              onLoadMore={loadNext}
            />
          </Flex>
        </View>
      ) : null}
    </div>
  );
}
