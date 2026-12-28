import { css } from "@emotion/react";
import type { RowData } from "@tanstack/react-table";
import { flexRender, useTable } from "@tanstack/react-table";
import { useVirtualizer } from "@tanstack/react-virtual";
import type { ReactNode, RefObject } from "react";
import React, {
  startTransition,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type { PreloadedQuery } from "react-relay";
import { graphql, usePaginationFragment, usePreloadedQuery } from "react-relay";

import {
  Empty,
  ExpandableContent,
  Flex,
  Icon,
  IconButton,
  Icons,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
  View,
  ViewportModal,
  ViewportModalOverlay,
} from "@phoenix/components";
import type { AnnotationConfig } from "@phoenix/components/annotation";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import { DecisionAnswerList } from "@phoenix/components/decision/DecisionAnswerList";
import {
  calculateAnnotationListHeight,
  calculateEstimatedRowHeight,
  CELL_PRIMARY_CONTENT_HEIGHT,
  ExperimentAnnotationAggregates,
  ExperimentCostAndLatencySummary,
  ExperimentInputCell,
  ExperimentNameWithColorSwatch,
  ExperimentOutputContent,
  ExperimentReferenceOutputCell,
  ExperimentRunCellAnnotationsList,
  useExperimentColors,
} from "@phoenix/components/experiment";
import {
  getDecisionRunAnswers,
  getDecisionTaskQuestions,
} from "@phoenix/components/experiment/decisionRunOutput";
import { ExperimentActionMenu } from "@phoenix/components/experiment/ExperimentActionMenu";
import {
  CellTop,
  PaddedCell,
  TableViewSettingsButton,
} from "@phoenix/components/table";
import { borderedTableCSS, tableCSS } from "@phoenix/components/table/styles";
import { TableEmpty } from "@phoenix/components/table/TableEmpty";
import type { ColumnDef, Table } from "@phoenix/components/table/tableFeatures";
import { appTableFeatures } from "@phoenix/components/table/tableFeatures";
import { SELECTED_SPAN_NODE_ID_PARAM } from "@phoenix/constants/searchParams";
import { useStableSearchParams } from "@phoenix/hooks";
import type { ComparedExperimentSelection } from "@phoenix/pages/dataset/metrics/types";
import { ExampleDetailsDialog } from "@phoenix/pages/example/ExampleDetailsDialog";
import {
  ExperimentCompareSlideover,
  getExperimentExampleCount,
  getCompareRowProps,
  useExperimentCompareSlideoverState,
} from "@phoenix/pages/experiment/compareSlideover";
import { ExperimentComparePageQueriesCompareGridQuery } from "@phoenix/pages/experiment/ExperimentComparePageQueries";
import { ExperimentRunErrorContent } from "@phoenix/pages/experiment/ExperimentRunErrorContent";
import type { SelectedTraceDetails } from "@phoenix/pages/experiment/TraceDetailsDrawer";
import { TraceDetailsDrawer } from "@phoenix/pages/experiment/TraceDetailsDrawer";
import type { DecisionQuestionDraft } from "@phoenix/store/playground";
import {
  datasetEvaluatorsToAnnotationConfigs,
  getAnnotationConfigsWithResults,
} from "@phoenix/utils/datasetEvaluatorUtils";
import { makeSafeColumnId } from "@phoenix/utils/tableUtils";

import type {
  ExperimentCompareTable_comparisons$data,
  ExperimentCompareTable_comparisons$key,
} from "./__generated__/ExperimentCompareTable_comparisons.graphql";
import type { ExperimentCompareTableQuery as ExperimentCompareTableQueryType } from "./__generated__/ExperimentCompareTableQuery.graphql";
import { useExperimentCompareDeltasViewSetting } from "./experimentCompareDeltasViewSetting";
import {
  ExperimentCompareChartSelector,
  useExperimentCompareChartsViewSetting,
} from "./ExperimentCompareMetricsCharts";
import { ExperimentRepeatedRunGroupMetadata } from "./ExperimentRepeatedRunGroupMetadata";
import { ExperimentRepetitionSelector } from "./ExperimentRepetitionSelector";
import { ExperimentRunFilterConditionField } from "./ExperimentRunFilterConditionField";

type ExampleCompareTableProps = {
  queryRef: PreloadedQuery<ExperimentCompareTableQueryType>;
  datasetId: string;
  /**
   * The compared experiments, base experiment first
   */
  experimentSelection: ComparedExperimentSelection;
};

type Experiment = NonNullable<
  ExperimentCompareTable_comparisons$data["dataset"]["experiments"]
>["edges"][number]["experiment"];

type ExperimentInfoMap = Partial<Record<string, Experiment>>;

type ExperimentComparison =
  ExperimentCompareTable_comparisons$data["compareExperiments"]["edges"][number]["comparison"];
type ExperimentRepeatedRunGroup =
  ExperimentComparison["repeatedRunGroups"][number];
type AnnotationSummary =
  ExperimentRepeatedRunGroup["annotationSummaries"][number];
type ExperimentRun = ExperimentRepeatedRunGroup["runs"][number];

type TableRow = ExperimentComparison & {
  id: string;
  input: unknown;
  referenceOutput: unknown;
  repeatedRunGroupsByExperimentId: Record<string, ExperimentRepeatedRunGroup>;
};

const tableWrapCSS = css`
  flex: 1 1 auto;
  overflow: auto;
  // Make sure the table fills up the remaining space
  table {
    min-width: 100%;
    td {
      vertical-align: top;
    }
  }
`;

const aggregatesSummaryTbodyCSS = css`
  // Match tableCSS / borderedTableCSS specificity so the non-sticky summary row
  // visually continues the header surface and bottom divider in both themes.
  &:not(.is-empty) {
    tr {
      height: auto;
      & > td {
        box-sizing: border-box;
        overflow: hidden;
        vertical-align: top;
        padding: var(--global-table-cell-padding-y)
          var(--global-table-cell-padding-x);
        background-color: var(--global-table-header-background-color);
        border-bottom: 1px solid var(--global-border-color-default);
        &:not(:last-of-type) {
          border-right: 1px solid var(--global-border-color-default);
        }
      }
    }
  }
`;

const aggregatesSummaryCellContentCSS = css`
  width: 100%;
  max-width: 100%;
  overflow: hidden;
`;

const DEFAULT_FOCUS_SCROLL_BUFFER_PX = 8;

function useElementOffsetHeight(element: HTMLElement | null): number {
  const [measuredHeight, setMeasuredHeight] = useState(0);

  useLayoutEffect(() => {
    if (element == null) {
      return undefined;
    }
    const updateHeight = () => {
      const nextHeight = element.offsetHeight;
      setMeasuredHeight((previousHeight) =>
        previousHeight === nextHeight ? previousHeight : nextHeight
      );
    };
    updateHeight();
    if (typeof ResizeObserver === "undefined") {
      return undefined;
    }
    const observer = new ResizeObserver(updateHeight);
    observer.observe(element);
    return () => {
      observer.disconnect();
    };
  }, [element]);

  return element == null ? 0 : measuredHeight;
}

export function getScrollTopAdjustmentForFocusedElement({
  targetTop,
  targetBottom,
  containerTop,
  containerBottom,
  stickyHeaderBottom,
  bufferPx = DEFAULT_FOCUS_SCROLL_BUFFER_PX,
}: {
  targetTop: number;
  targetBottom: number;
  containerTop: number;
  containerBottom: number;
  stickyHeaderBottom: number;
  bufferPx?: number;
}): number {
  const visibleTop = Math.max(containerTop, stickyHeaderBottom);
  if (targetTop < visibleTop && targetBottom > containerBottom) {
    return 0;
  }
  if (targetTop < visibleTop) {
    return -(visibleTop - targetTop + bufferPx);
  }
  if (targetBottom > containerBottom) {
    const neededDownwardShift = targetBottom - containerBottom + bufferPx;
    const maxDownwardShift = Math.max(0, targetTop - visibleTop - bufferPx);
    return Math.min(neededDownwardShift, maxDownwardShift);
  }
  return 0;
}

/**
 * We change the size of the action menu to make it align with  the other headers
 */
const actionMenuContainerCSS = css`
  position: relative;
  height: var(--global-line-height-s);
  & > button {
    position: absolute;
  }
`;
const PAGE_SIZE = 50;
export function ExperimentCompareTable(props: ExampleCompareTableProps) {
  const [dialog, setDialog] = useState<ReactNode>(null);
  const { state: slideoverState, openExample } =
    useExperimentCompareSlideoverState();
  const selectedExampleId = slideoverState.selectedExampleId;
  const [selectedTraceDetails, setSelectedTraceDetails] =
    useState<SelectedTraceDetails | null>(null);
  const { datasetId, experimentSelection } = props;
  const { baseExperimentId, compareExperimentIds } = experimentSelection;
  const chartsViewSetting = useExperimentCompareChartsViewSetting(datasetId);
  const deltasViewSetting = useExperimentCompareDeltasViewSetting(datasetId);
  const areDeltasVisible = deltasViewSetting.isEnabled;
  const [filterCondition, setFilterCondition] = useState("");

  const tableContainerRef = useRef<HTMLDivElement>(null);
  const [tableHeaderElement, setTableHeaderElement] =
    useState<HTMLTableSectionElement | null>(null);
  const [aggregatesSummaryElement, setAggregatesSummaryElement] =
    useState<HTMLTableSectionElement | null>(null);
  const [, updateSearchParams] = useStableSearchParams();
  const clearSelectedSpanSearchParam = useCallback(() => {
    updateSearchParams({
      update: (currentSearchParams) => {
        currentSearchParams.delete(SELECTED_SPAN_NODE_ID_PARAM);
        return currentSearchParams;
      },
    });
  }, [updateSearchParams]);
  const openTraceDetails = useCallback(
    (details: SelectedTraceDetails) => {
      // The drawer is non-modal, so a trace can be opened while another one
      // is already showing (or after the table unmounted without closing the
      // drawer). The span selection in the URL belongs to that previous
      // trace, so drop it before the new trace renders.
      clearSelectedSpanSearchParam();
      setSelectedTraceDetails(details);
    },
    [clearSelectedSpanSearchParam]
  );
  // The slideover and the trace drawer share a plane, where the one opened
  // last is on top. Opening an example from the table closes the trace drawer
  // so the slideover is never treated as covered while it is the one on top.
  const openExampleFromTable = useCallback(
    (exampleId: string) => {
      setSelectedTraceDetails(null);
      openExample({ exampleId });
    },
    [openExample]
  );
  const { baseExperimentColor, getExperimentColor } = useExperimentColors();

  const preloadedData = usePreloadedQuery<ExperimentCompareTableQueryType>(
    ExperimentComparePageQueriesCompareGridQuery,
    props.queryRef
  );

  const { data, loadNext, hasNext, isLoadingNext, refetch } =
    usePaginationFragment<
      ExperimentCompareTableQueryType,
      ExperimentCompareTable_comparisons$key
    >(
      graphql`
        fragment ExperimentCompareTable_comparisons on Query
        @refetchable(queryName: "ExperimentCompareTableQuery")
        @argumentDefinitions(
          first: { type: "Int", defaultValue: 50 }
          after: { type: "String", defaultValue: null }
          baseExperimentId: { type: "ID!" }
          compareExperimentIds: { type: "[ID!]!" }
          experimentIds: { type: "[ID!]!" }
          datasetId: { type: "ID!" }
          filterCondition: { type: "String", defaultValue: null }
        ) {
          compareExperiments(
            first: $first
            after: $after
            baseExperimentId: $baseExperimentId
            compareExperimentIds: $compareExperimentIds
            filterCondition: $filterCondition
          ) @connection(key: "ExperimentCompareTable_compareExperiments") {
            edges {
              comparison: node {
                example {
                  id
                  externalId
                  revision {
                    input
                    referenceOutput: output
                  }
                }
                repeatedRunGroups {
                  ...ExperimentRepeatedRunGroupMetadataFragment
                  annotationSummaries {
                    annotationName
                    meanScore
                  }
                  experimentId
                  runs {
                    id
                    latencyMs
                    repetitionNumber
                    output
                    error
                    trace {
                      traceId
                      projectId
                    }
                    costSummary {
                      total {
                        tokens
                        cost
                      }
                    }
                    annotations(first: 50) {
                      edges {
                        annotation: node {
                          ...decisionAnnotation_annotation @relay(mask: false)
                          id
                          name
                          score
                          label
                          annotatorKind
                          explanation
                          metadata
                          trace {
                            traceId
                            projectId
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
          }
          dataset: node(id: $datasetId) {
            id
            ... on Dataset {
              experiments(
                first: 1000
                filterIds: $experimentIds
                includeEphemeral: true
              ) {
                edges {
                  experiment: node {
                    id
                    name
                    sequenceNumber
                    isBaseline
                    isEphemeral
                    metadata
                    datasetVersion {
                      id
                    }
                    project {
                      id
                    }
                    costSummary {
                      total {
                        cost
                        tokens
                      }
                    }
                    averageRunLatencyMs
                    runCount
                    expectedRunCount
                    repetitions
                    annotationSummaries {
                      annotationName
                      meanScore
                    }
                    ...decisionRunOutput_experiment
                  }
                }
              }
              datasetEvaluators(first: 100) {
                edges {
                  node {
                    name
                    outputConfigs {
                      __typename
                      ... on CategoricalAnnotationConfig {
                        name
                        optimizationDirection
                        values {
                          label
                          score
                        }
                      }
                      ... on ContinuousAnnotationConfig {
                        name
                        optimizationDirection
                        lowerBound
                        upperBound
                      }
                      ... on FreeformAnnotationConfig {
                        name
                        optimizationDirection
                        threshold
                        lowerBound
                        upperBound
                      }
                    }
                  }
                }
              }
            }
          }
        }
      `,
      preloadedData
    );
  const experimentInfoById = useMemo(() => {
    return (
      data.dataset?.experiments?.edges.reduce((acc, edge) => {
        acc[edge.experiment.id] = {
          ...edge.experiment,
        };
        return acc;
      }, {} as ExperimentInfoMap) || {}
    );
  }, [data]);

  // Only show annotations with results in at least one compared experiment,
  // so evaluators that never ran on them don't add empty rows.
  const annotationConfigs = useMemo(() => {
    const evaluators =
      data.dataset?.datasetEvaluators?.edges.map((edge) => edge.node) ?? [];
    return getAnnotationConfigsWithResults({
      annotationConfigs: datasetEvaluatorsToAnnotationConfigs(evaluators),
      annotationNames:
        data.dataset?.experiments?.edges.flatMap((edge) =>
          edge.experiment.annotationSummaries.map(
            (summary) => summary.annotationName
          )
        ) ?? [],
    });
  }, [data]);

  const decisionQuestionsByExperimentId = useMemo(
    () =>
      new Map(
        data.dataset?.experiments?.edges.map((edge) => [
          edge.experiment.id,
          getDecisionTaskQuestions(edge.experiment),
        ]) ?? []
      ),
    [data]
  );

  const baseExperiment = experimentInfoById[baseExperimentId];

  const tableData: TableRow[] = useMemo(
    () =>
      data.compareExperiments.edges.map((edge) => {
        const comparison = edge.comparison;
        const repeatedRunGroupsByExperimentId =
          comparison.repeatedRunGroups.reduce<
            Record<string, ExperimentRepeatedRunGroup>
          >((acc, group) => {
            acc[group.experimentId] = group;
            return acc;
          }, {});
        return {
          ...comparison,
          id: comparison.example.id,
          input: comparison.example.revision.input,
          referenceOutput: comparison.example.revision.referenceOutput,
          repeatedRunGroupsByExperimentId,
        };
      }),
    [data]
  );

  const navigationItems = useMemo(
    () =>
      tableData.map((row) => ({
        exampleId: row.id,
        exampleExternalId: row.example.externalId,
      })),
    [tableData]
  );

  // Every run cell lists each annotation config (as a result or a placeholder),
  // so the config count sets a consistent annotation list height
  const cellContentHeight =
    CELL_PRIMARY_CONTENT_HEIGHT +
    calculateAnnotationListHeight(annotationConfigs.length);

  const baseColumns: ColumnDef<TableRow>[] = useMemo(() => {
    return [
      {
        header: "input",
        accessorKey: "input",
        enableSorting: false,
        cell: ({ row }) => (
          <ExperimentInputCell
            exampleId={row.original.example.id}
            externalId={row.original.example.externalId}
            value={row.original.input}
            height={cellContentHeight}
            onExpand={() => {
              setDialog(
                <ExampleDetailsDialog
                  exampleId={row.original.example.id}
                  datasetVersionId={baseExperiment?.datasetVersion?.id}
                />
              );
            }}
          />
        ),
      },
      {
        header: () => (
          <Flex direction="column" gap="size-50" width="100%">
            <span>reference output</span>
            <ExperimentCostAndLatencySummary
              executionState="idle"
              isPlaceholder={true}
            />
          </Flex>
        ),
        accessorKey: "referenceOutput",
        enableSorting: false,
        cell: ({ getValue }) => (
          <ExperimentReferenceOutputCell
            value={getValue()}
            height={cellContentHeight}
          />
        ),
      },
    ];
  }, [baseExperiment?.datasetVersion?.id, cellContentHeight, setDialog]);

  const experimentColumns: ColumnDef<TableRow>[] = useMemo(() => {
    return [baseExperimentId, ...compareExperimentIds].map(
      (experimentId, experimentIndex) => ({
        header: () => {
          const experiment = experimentInfoById[experimentId];
          const isBaseColumn = experimentIndex === 0;
          const deltaBaseExperiment =
            areDeltasVisible && !isBaseColumn ? baseExperiment : undefined;
          const name = experiment?.name || "unknown-experiment";
          const metadata = experiment?.metadata;
          const projectId = experiment?.project?.id;
          const experimentColor =
            experimentIndex === 0
              ? baseExperimentColor
              : getExperimentColor(experimentIndex - 1);
          return (
            <Flex direction="column" gap="size-50">
              <Flex
                direction="row"
                gap="size-100"
                wrap
                justifyContent="space-between"
                alignItems="start"
              >
                <ExperimentNameWithColorSwatch
                  name={name}
                  color={experimentColor}
                  isBaseline={experiment?.isBaseline}
                />
                <div css={actionMenuContainerCSS}>
                  <ExperimentActionMenu
                    experimentId={experimentId}
                    {...(experiment && !experiment.isEphemeral
                      ? {
                          canSetBaseline: true as const,
                          isBaseline: experiment.isBaseline,
                        }
                      : { canSetBaseline: false as const })}
                    metadata={metadata}
                    projectId={projectId}
                    size="S"
                    canDeleteExperiment={false}
                  />
                </div>
              </Flex>
              <div>
                {experiment && (
                  <ExperimentCostAndLatencySummary
                    executionState="complete"
                    experiment={experiment}
                    baseExperiment={deltaBaseExperiment}
                  />
                )}
              </div>
            </Flex>
          );
        },
        accessorKey: experimentId,
        minSize: 500,
        enableSorting: false,
        cell: ({ row }) => {
          const repeatedRunGroup =
            row.original.repeatedRunGroupsByExperimentId[experimentId];
          // if a new experiment was just added, data may not be fully loaded yet
          if (repeatedRunGroup == null) {
            return null;
          }
          const annotationSummaries = repeatedRunGroup.annotationSummaries;
          const baseRepeatedRunGroup =
            areDeltasVisible && experimentIndex !== 0
              ? (row.original.repeatedRunGroupsByExperimentId[
                  baseExperimentId
                ] ?? null)
              : undefined;

          return (
            <ExperimentRunOutputCell
              experimentRepetitionCount={
                experimentInfoById[experimentId]?.repetitions ?? 0
              }
              repeatedRunGroup={repeatedRunGroup}
              baseRepeatedRunGroup={baseRepeatedRunGroup}
              onOpenTraceDetails={openTraceDetails}
              onOpenExample={() => openExampleFromTable(row.original.id)}
              annotationSummaries={annotationSummaries}
              annotationConfigs={annotationConfigs}
              decisionQuestions={
                decisionQuestionsByExperimentId.get(experimentId) ?? null
              }
              height={CELL_PRIMARY_CONTENT_HEIGHT}
            />
          );
        },
      })
    );
  }, [
    annotationConfigs,
    areDeltasVisible,
    baseExperiment,
    baseExperimentId,
    baseExperimentColor,
    compareExperimentIds,
    decisionQuestionsByExperimentId,
    experimentInfoById,
    getExperimentColor,
    openExampleFromTable,
    openTraceDetails,
  ]);

  const columns = useMemo(() => {
    return [...baseColumns, ...experimentColumns];
  }, [baseColumns, experimentColumns]);

  const loadNextPage = useCallback(() => {
    loadNext(PAGE_SIZE);
  }, [loadNext]);
  const table = useTable({
    features: appTableFeatures,
    columns: columns,
    data: tableData,
    // rows keep the order they are given in
    manualSorting: true,
    // Key rows by entity ID rather than by index so that row-hosted overlays
    // (action menus) and row selection stay bound to the row they were opened
    // on when a refetch re-orders the list.
    getRowId: (row) => row.id,
    columnResizeMode: "onChange",
  });

  /**
   * Instead of calling `column.getSize()` on every render for every header
   * and especially every data cell (very expensive),
   * we calculate all column sizes at once at the root table level
   * and pass the column sizes down as CSS variables to the <table> element.
   */
  const columnSizeVars: { [key: string]: number } = {};
  for (const header of table.getFlatHeaders()) {
    columnSizeVars[`--header-${makeSafeColumnId(header.id)}-size`] =
      header.getSize();
    columnSizeVars[`--col-${makeSafeColumnId(header.column.id)}-size`] =
      header.column.getSize();
  }

  const rows = table.getRowModel().rows;

  const isEmpty = rows.length === 0;

  const fetchMoreOnBottomReached = useCallback(
    (containerRefElement?: HTMLDivElement | null) => {
      if (containerRefElement) {
        const { scrollHeight, scrollTop, clientHeight } = containerRefElement;
        //once the user has scrolled within 300px of the bottom of the table, fetch more data if there is any
        if (
          scrollHeight - scrollTop - clientHeight < 300 &&
          !isLoadingNext &&
          hasNext
        ) {
          loadNext(PAGE_SIZE);
        }
      }
    },
    [hasNext, isLoadingNext, loadNext]
  );

  const hasAnnotationAggregates = annotationConfigs.length > 0;
  const stickyHeaderHeight = useElementOffsetHeight(tableHeaderElement);
  const aggregatesSummaryHeight = useElementOffsetHeight(
    hasAnnotationAggregates ? aggregatesSummaryElement : null
  );
  const tableBodyScrollMargin = hasAnnotationAggregates
    ? aggregatesSummaryHeight
    : 0;

  const handleTableFocusCapture = useCallback(
    (event: React.FocusEvent<HTMLDivElement>) => {
      const scrollContainer = tableContainerRef.current;
      const target = event.target;
      if (
        scrollContainer == null ||
        tableHeaderElement == null ||
        !(target instanceof HTMLElement) ||
        !scrollContainer.contains(target) ||
        tableHeaderElement.contains(target)
      ) {
        return;
      }
      const targetRect = target.getBoundingClientRect();
      const containerRect = scrollContainer.getBoundingClientRect();
      if (
        (targetRect.height === 0 && targetRect.width === 0) ||
        containerRect.height === 0
      ) {
        return;
      }
      const stickyHeaderRect = tableHeaderElement.getBoundingClientRect();
      const scrollDelta = getScrollTopAdjustmentForFocusedElement({
        targetTop: targetRect.top,
        targetBottom: targetRect.bottom,
        containerTop: containerRect.top,
        containerBottom: containerRect.bottom,
        stickyHeaderBottom: stickyHeaderRect.bottom,
      });
      if (scrollDelta !== 0) {
        scrollContainer.scrollTop = Math.max(
          0,
          scrollContainer.scrollTop + scrollDelta
        );
      }
    },
    [tableHeaderElement]
  );

  useEffect(() => {
    //if the filter condition changes, we need to reset the pagination
    startTransition(() => {
      refetch(
        {
          after: null,
          first: PAGE_SIZE,
          filterCondition,
          baseExperimentId,
          compareExperimentIds,
          datasetId,
        },
        { fetchPolicy: "store-and-network" }
      );
    });
  }, [
    datasetId,
    baseExperimentId,
    compareExperimentIds,
    filterCondition,
    refetch,
  ]);

  return (
    <View overflow="auto" height="100%">
      <Flex direction="column" height="100%">
        <View
          paddingTop="size-100"
          paddingBottom="size-100"
          paddingStart="size-200"
          paddingEnd="size-200"
          borderBottomColor="default"
          borderBottomWidth="thin"
          flex="none"
        >
          <Flex direction="row" alignItems="center" gap="size-100">
            <View flex="1 1 auto">
              <ExperimentRunFilterConditionField
                onValidCondition={({ condition }) =>
                  setFilterCondition(condition)
                }
              />
            </View>
            <ExperimentCompareChartSelector
              datasetId={datasetId}
              experimentSelection={experimentSelection}
            />
            <TableViewSettingsButton
              settings={[chartsViewSetting, deltasViewSetting]}
            />
          </Flex>
        </View>
        <div
          css={tableWrapCSS}
          style={{
            scrollPaddingTop:
              stickyHeaderHeight > 0 ? `${stickyHeaderHeight}px` : undefined,
          }}
          onScroll={(e) => fetchMoreOnBottomReached(e.target as HTMLDivElement)}
          onFocusCapture={handleTableFocusCapture}
          ref={tableContainerRef}
        >
          <table
            css={css(tableCSS, borderedTableCSS)}
            style={{
              ...columnSizeVars,
              width: table.getTotalSize(),
              minWidth: "100%",
            }}
          >
            <thead ref={setTableHeaderElement}>
              {table.getHeaderGroups().map((headerGroup) => (
                <tr key={headerGroup.id}>
                  {headerGroup.headers.map((header) => (
                    <th
                      key={header.id}
                      colSpan={header.colSpan}
                      style={{
                        width: `calc(var(--header-${makeSafeColumnId(header?.id)}-size) * 1px)`,
                      }}
                    >
                      {header.isPlaceholder ? null : (
                        <>
                          <div
                            {...{
                              className: header.column.getCanSort()
                                ? "sort"
                                : "",
                              onClick: header.column.getToggleSortingHandler(),
                              style: {
                                left: header.getStart(),
                                width: "100%",
                              },
                            }}
                          >
                            <Truncate maxWidth="100%">
                              {flexRender(
                                header.column.columnDef.header,
                                header.getContext()
                              )}
                            </Truncate>
                            {header.column.getIsSorted() ? (
                              <Icon
                                className="sort-icon"
                                svg={
                                  header.column.getIsSorted() === "asc" ? (
                                    <Icons.CaretUpFilled />
                                  ) : (
                                    <Icons.CaretDownFilled />
                                  )
                                }
                              />
                            ) : null}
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
                    </th>
                  ))}
                </tr>
              ))}
            </thead>
            {hasAnnotationAggregates ? (
              <tbody
                data-testid="experiment-compare-aggregates-row-group"
                ref={setAggregatesSummaryElement}
                css={aggregatesSummaryTbodyCSS}
              >
                <tr>
                  {(table.getHeaderGroups()[0]?.headers ?? []).map((header) => {
                    const columnId = header.column.id;
                    const columnWidthStyle = {
                      width: `calc(var(--col-${makeSafeColumnId(columnId)}-size) * 1px)`,
                      maxWidth: `calc(var(--col-${makeSafeColumnId(columnId)}-size) * 1px)`,
                    };
                    if (columnId === "input") {
                      return <td key={header.id} style={columnWidthStyle} />;
                    }
                    if (columnId === "referenceOutput") {
                      return (
                        <td key={header.id} style={columnWidthStyle}>
                          <div css={aggregatesSummaryCellContentCSS}>
                            <ExperimentAnnotationAggregates
                              executionState="idle"
                              annotationConfigs={annotationConfigs}
                              isPlaceholder={true}
                            />
                          </div>
                        </td>
                      );
                    }
                    const experiment = experimentInfoById[columnId];
                    const isBaseColumn = columnId === baseExperimentId;
                    const deltaBaseExperiment =
                      areDeltasVisible && !isBaseColumn
                        ? baseExperiment
                        : undefined;
                    return (
                      <td key={header.id} style={columnWidthStyle}>
                        <div css={aggregatesSummaryCellContentCSS}>
                          <ExperimentAnnotationAggregates
                            executionState="complete"
                            annotationConfigs={annotationConfigs}
                            annotationSummaries={
                              experiment?.annotationSummaries ?? []
                            }
                            baseAnnotationSummaries={
                              deltaBaseExperiment?.annotationSummaries ??
                              undefined
                            }
                          />
                        </div>
                      </td>
                    );
                  })}
                </tr>
              </tbody>
            ) : null}
            {isEmpty ? (
              <TableEmpty />
            ) : table.state.columnResizing.isResizingColumn ? (
              /* When resizing any column we will render this special memoized version of our table body */
              <MemoizedTableBody
                table={table}
                tableContainerRef={tableContainerRef}
                selectedRowId={selectedExampleId}
                onRowClick={openExampleFromTable}
                scrollMargin={tableBodyScrollMargin}
                estimatedRowHeight={calculateEstimatedRowHeight(
                  annotationConfigs.length
                )}
              />
            ) : (
              <TableBody
                table={table}
                tableContainerRef={tableContainerRef}
                selectedRowId={selectedExampleId}
                onRowClick={openExampleFromTable}
                scrollMargin={tableBodyScrollMargin}
                estimatedRowHeight={calculateEstimatedRowHeight(
                  annotationConfigs.length
                )}
              />
            )}
          </table>
        </div>
      </Flex>
      {baseExperiment != null ? (
        <ExperimentCompareSlideover
          datasetId={datasetId}
          baseExperimentId={baseExperimentId}
          compareExperimentIds={compareExperimentIds}
          navigationItems={navigationItems}
          totalItemCount={
            filterCondition === ""
              ? getExperimentExampleCount({
                  expectedRunCount: baseExperiment.expectedRunCount,
                  repetitions: baseExperiment.repetitions,
                })
              : null
          }
          hasMoreItems={hasNext}
          isLoadingMoreItems={isLoadingNext}
          onLoadMoreItems={loadNextPage}
          onOpenTrace={openTraceDetails}
          isObscured={selectedTraceDetails !== null}
        />
      ) : null}
      <ViewportModalOverlay
        isOpen={!!dialog}
        onOpenChange={() => {
          clearSelectedSpanSearchParam();
          setDialog(null);
        }}
      >
        <ViewportModal size="fullscreen">{dialog}</ViewportModal>
      </ViewportModalOverlay>
      {selectedTraceDetails !== null && (
        <TraceDetailsDrawer
          traceId={selectedTraceDetails.traceId}
          projectId={selectedTraceDetails.projectId}
          title={selectedTraceDetails.title}
          onClose={() => {
            clearSelectedSpanSearchParam();
            setSelectedTraceDetails(null);
          }}
        />
      )}
    </View>
  );
}

//un-memoized normal table body component - see memoized version below
function TableBody<T extends RowData>({
  table,
  tableContainerRef,
  estimatedRowHeight,
  scrollMargin = 0,
  selectedRowId,
  onRowClick,
}: {
  table: Table<T>;
  tableContainerRef: RefObject<HTMLDivElement | null>;
  estimatedRowHeight: number;
  scrollMargin?: number;
  /** The row whose example is open in the compare slideover */
  selectedRowId?: string | null;
  /** Called with a row's ID when the row itself, not a control in it, is clicked */
  onRowClick: (rowId: string) => void;
}) {
  const rows = table.getRowModel().rows;
  // eslint-disable-next-line react/incompatible-library
  const virtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: () => tableContainerRef.current,
    estimateSize: () => estimatedRowHeight,
    scrollMargin,
    overscan: 5,
  });
  const virtualRows = virtualizer.getVirtualItems();
  const totalHeight = virtualizer.getTotalSize();
  const spacerRowHeight = useMemo(() => {
    return totalHeight - virtualRows.reduce((acc, item) => acc + item.size, 0);
  }, [totalHeight, virtualRows]);

  return (
    <tbody>
      {virtualRows.map((virtualRow, index) => {
        const row = rows[virtualRow.index];
        const compareRowProps = getCompareRowProps({
          rowId: row.id,
          selectedRowId,
          onRowClick,
        });
        return (
          <tr
            key={row.id}
            {...compareRowProps}
            style={{
              ...compareRowProps.style,
              height: `${virtualRow.size}px`,
              // virtualRow.start includes scrollMargin, while this <tbody> already
              // sits below the non-sticky aggregates summary <tbody> in table flow.
              transform: `translateY(${
                virtualRow.start - scrollMargin - index * virtualRow.size
              }px)`,
            }}
          >
            {row.getVisibleCells().map((cell) => {
              return (
                <td
                  key={cell.id}
                  style={{
                    width: `calc(var(--col-${makeSafeColumnId(cell.column.id)}-size) * 1px)`,
                    maxWidth: `calc(var(--col-${makeSafeColumnId(cell.column.id)}-size) * 1px)`,
                    padding: 0,
                    overflowWrap: "anywhere",
                  }}
                >
                  {flexRender(cell.column.columnDef.cell, cell.getContext())}
                </td>
              );
            })}
          </tr>
        );
      })}
      {/* Add a spacer row to ensure the sticky header does not scroll out of view and to make scrolling smoother */}
      <tr>
        <td
          style={{
            height: `${spacerRowHeight}px`,
            padding: 0,
          }}
          colSpan={table.getAllColumns().length}
        />
      </tr>
    </tbody>
  );
}
//special memoized wrapper for our table body that we will use during column resizing
export const MemoizedTableBody = React.memo(
  TableBody,
  (prev, next) =>
    prev.table.options.data === next.table.options.data &&
    prev.selectedRowId === next.selectedRowId &&
    prev.scrollMargin === next.scrollMargin
) as typeof TableBody;

/**
 * Display the output of an experiment run.
 * If the output is a chat message format with an assistant message,
 * it extracts and renders just the content as markdown.
 */
const outputContentCSS = css`
  flex: none;
  padding: var(--global-dimension-size-200);
`;

export function ExperimentRunOutput(
  props: ExperimentRun & {
    numRepetitions: number;
    onOpenTraceDetails: (details: SelectedTraceDetails) => void;
    annotationSummaries: readonly AnnotationSummary[];
    annotationConfigs: readonly AnnotationConfig[];
    /** The experiment's decision questions, or null for other tasks. */
    decisionQuestions: readonly DecisionQuestionDraft[] | null;
    height: number;
    /**
     * The base experiment's run group for the same example, to show deltas
     * against. Omitted on the base column and when deltas are hidden; `null`
     * when the base has no group for the example.
     */
    baseRepeatedRunGroup?: ExperimentRepeatedRunGroup | null;
  }
) {
  const {
    output,
    error,
    annotations,
    onOpenTraceDetails,
    height,
    annotationConfigs,
    repetitionNumber,
    baseRepeatedRunGroup,
    decisionQuestions,
  } = props;

  if (error) {
    return <RunError error={error} height={height} />;
  }
  const decisionAnswers = getDecisionRunAnswers({
    questions: decisionQuestions,
    output,
  });
  const annotationsList = annotations?.edges.length
    ? annotations.edges.map((edge) => edge.annotation)
    : [];
  const baseRun = baseRepeatedRunGroup?.runs.find(
    (run) => run.repetitionNumber === repetitionNumber
  );
  const baseAnnotationsList =
    baseRun?.annotations?.edges.map((edge) => edge.annotation) ?? undefined;

  return (
    <Flex direction="column" height="100%" justifyContent="space-between">
      <ExpandableContent height={height}>
        <div css={outputContentCSS}>
          {decisionAnswers ? (
            <DecisionAnswerList answers={decisionAnswers} />
          ) : (
            <ExperimentOutputContent value={output} />
          )}
        </div>
      </ExpandableContent>
      <ExperimentRunCellAnnotationsList
        annotations={annotationsList}
        annotationSummaries={props.annotationSummaries}
        annotationConfigs={annotationConfigs}
        numRepetitions={props.numRepetitions}
        showDeltas={baseRepeatedRunGroup !== undefined}
        baseAnnotations={baseAnnotationsList}
        baseAnnotationSummaries={baseRepeatedRunGroup?.annotationSummaries}
        onTraceClick={({ traceId, projectId, annotationName }) => {
          onOpenTraceDetails({
            traceId,
            projectId,
            title: `Evaluator Trace: ${annotationName}`,
          });
        }}
        renderFilters={true}
      />
    </Flex>
  );
}

function RunError({ error, height }: { error: string; height: number }) {
  return (
    <Flex direction="column" height="100%">
      <ExpandableContent height={height}>
        <div css={outputContentCSS}>
          <ExperimentRunErrorContent error={error} />
        </div>
      </ExpandableContent>
    </Flex>
  );
}

function ExperimentRunOutputCell({
  experimentRepetitionCount,
  repeatedRunGroup,
  baseRepeatedRunGroup,
  onOpenTraceDetails,
  onOpenExample,
  annotationSummaries,
  annotationConfigs,
  decisionQuestions,
  height,
}: {
  experimentRepetitionCount: number;
  repeatedRunGroup: ExperimentRepeatedRunGroup;
  /**
   * The base experiment's run group for the same example, to show deltas
   * against. Omitted on the base column and when deltas are hidden; `null`
   * when the base has no group for the example.
   */
  baseRepeatedRunGroup?: ExperimentRepeatedRunGroup | null;
  onOpenTraceDetails: (details: SelectedTraceDetails) => void;
  onOpenExample: () => void;
  annotationSummaries: readonly AnnotationSummary[];
  annotationConfigs: readonly AnnotationConfig[];
  decisionQuestions: readonly DecisionQuestionDraft[] | null;
  height: number;
}) {
  const [selectedRepetitionNumber, setSelectedRepetitionNumber] = useState(1);

  const runsByRepetitionNumber = useMemo(() => {
    const runsByRepetitionNumber = repeatedRunGroup.runs.reduce<
      Record<number, ExperimentRun>
    >((acc, run) => {
      acc[run.repetitionNumber] = run;
      return acc;
    }, {});
    return runsByRepetitionNumber;
  }, [repeatedRunGroup.runs]);

  if (repeatedRunGroup.runs.length === 0) {
    return (
      <PaddedCell>
        <Empty message="No Run" />
      </PaddedCell>
    );
  }

  const run: ExperimentRun | null =
    runsByRepetitionNumber[selectedRepetitionNumber];

  const traceId = run?.trace?.traceId;
  const projectId = run?.trace?.projectId;
  const hasTrace = traceId != null && projectId != null;
  const runControls = (
    <>
      {experimentRepetitionCount > 1 ? (
        <ExperimentRepetitionSelector
          repetitionNumber={selectedRepetitionNumber}
          totalRepetitions={experimentRepetitionCount}
          setRepetitionNumber={setSelectedRepetitionNumber}
        />
      ) : null}
      <TooltipTrigger>
        <IconButton
          className="expand-button"
          size="S"
          aria-label="View example run details"
          onPress={onOpenExample}
        >
          <Icon svg={<Icons.Expand />} />
        </IconButton>
        <Tooltip>
          <TooltipArrow />
          view experiment run
        </Tooltip>
      </TooltipTrigger>
      <TooltipTrigger isDisabled={!hasTrace}>
        <IconButton
          className="trace-button"
          size="S"
          aria-label="View run trace"
          onPress={() => {
            if (!hasTrace) {
              return;
            }
            onOpenTraceDetails({
              traceId,
              projectId,
              title: "Experiment Run Trace",
            });
          }}
          isDisabled={!hasTrace}
        >
          <Icon svg={<Icons.Trace />} />
        </IconButton>
        <Tooltip>
          <TooltipArrow />
          view run trace
        </Tooltip>
      </TooltipTrigger>
    </>
  );

  return (
    <Flex direction="column" height="100%">
      <CellTop extra={runControls}>
        <ExperimentRepeatedRunGroupMetadata
          fragmentRef={repeatedRunGroup}
          baseFragmentRef={baseRepeatedRunGroup}
          runCount={repeatedRunGroup.runs.length}
          baseRunCount={baseRepeatedRunGroup?.runs.length ?? 0}
        />
      </CellTop>
      {run ? (
        <ExperimentRunOutput
          {...run}
          numRepetitions={experimentRepetitionCount}
          onOpenTraceDetails={onOpenTraceDetails}
          annotationSummaries={annotationSummaries}
          annotationConfigs={annotationConfigs}
          decisionQuestions={decisionQuestions}
          height={height}
          baseRepeatedRunGroup={baseRepeatedRunGroup}
        />
      ) : (
        <PaddedCell>
          <Empty message="Missing Repetition" />
        </PaddedCell>
      )}
    </Flex>
  );
}
