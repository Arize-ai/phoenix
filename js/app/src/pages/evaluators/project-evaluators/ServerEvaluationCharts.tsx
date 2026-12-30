import { type ReactNode, Suspense, useState } from "react";
import { graphql, useFragment, useLazyLoadQuery } from "react-relay";
import { Group, Panel } from "react-resizable-panels";
import type { LegendPayload, TooltipContentProps } from "recharts";
import {
  CartesianGrid,
  Line,
  LineChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import invariant from "tiny-invariant";

import {
  Alert,
  Button,
  Flex,
  Icon,
  Icons,
  MenuContainer,
  MenuTrigger,
  View,
} from "@phoenix/components";
import {
  ChartEmptyStateOverlay,
  ChartPanel,
  ChartPanelStrip,
  ChartSkeleton,
  ChartResponsiveContainer,
  compactChartMargin,
  compactLegendProps,
  compactTimeXAxisProps,
  compactYAxisProps,
  defaultCartesianGridProps,
  defaultTooltipProps,
  getCategoryChartColor,
  InteractiveLegend,
  METRIC_CHARTS_CONTENT_PANEL_ID,
  MetricChartsPanel,
  MetricsChartSelector,
  useBinTimeTickFormatter,
  useCategoryChartColors,
  useGrayscaleCategoricalColors,
  useInteractiveLegend,
  useMetricChartsLayout,
} from "@phoenix/components/chart";
import {
  useTimeRange,
  useTimeRangeSelectionKey,
} from "@phoenix/components/datetime";
import { ErrorBoundary } from "@phoenix/components/exception";
import { usePreferencesContext } from "@phoenix/contexts/PreferencesContext";
import { useTimeBinScale } from "@phoenix/hooks/useTimeBin";
import { useUTCOffsetMinutes } from "@phoenix/hooks/useUTCOffsetMinutes";
import type { ServerEvaluationCharts_queueSize$key } from "@phoenix/pages/evaluators/project-evaluators/__generated__/ServerEvaluationCharts_queueSize.graphql";
import type { ServerEvaluationChartsEvaluatorShareQuery } from "@phoenix/pages/evaluators/project-evaluators/__generated__/ServerEvaluationChartsEvaluatorShareQuery.graphql";
import type {
  ServerEvaluationChartsQuery,
  ServerEvaluationChartsQuery$data,
} from "@phoenix/pages/evaluators/project-evaluators/__generated__/ServerEvaluationChartsQuery.graphql";
import type {
  ServerEvaluationChart,
  ServerEvaluationChartKey,
} from "@phoenix/pages/evaluators/project-evaluators/serverEvaluationChartCatalog";
import {
  getServerEvaluationCharts,
  SERVER_EVALUATION_CHARTS,
} from "@phoenix/pages/evaluators/project-evaluators/serverEvaluationChartCatalog";
import type {
  ProjectSeries,
  ServerProjectSeries,
} from "@phoenix/pages/evaluators/project-evaluators/serverProjectSeries";
import {
  getServerProjectSeries,
  SHOWN_PROJECT_COUNT,
} from "@phoenix/pages/evaluators/project-evaluators/serverProjectSeries";
import { formatLag } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import {
  QueueSizeChart,
  QueueThroughputChart,
  TimeTooltipContent,
} from "@phoenix/pages/project/metrics/EvaluationQueueCharts";
import { getDurationTicks } from "@phoenix/pages/project/metrics/evaluatorActivity";
import {
  formatQueueGrowthSummary,
  getQueueSizeRows,
  getQueueThroughputRows,
  getTotalNet,
} from "@phoenix/pages/project/metrics/queueThroughput";
import type { ResourceShareMetric } from "@phoenix/pages/project/metrics/resourceShare";
import {
  getResourceShareRows,
  getResourceShareTitle,
  isTracedResourceShareMetric,
} from "@phoenix/pages/project/metrics/resourceShare";
import {
  ResourceShareChart,
  ResourceShareMenu,
} from "@phoenix/pages/project/metrics/ResourceShareChart";
import { useClosedTimeRange } from "@phoenix/pages/project/metrics/useClosedTimeRange";
import { assertUnreachable } from "@phoenix/typeUtils";
import { intShortFormatter } from "@phoenix/utils/numberFormatUtils";

type ActivityData = ServerEvaluationChartsQuery$data;
type Activity = ActivityData["evaluationActivity"];

/**
 * The server's evaluation activity over the selected range, grouped by
 * project, with the evaluations in the queue now. The charts and the queue
 * strip's cost read the same request. When a selected chart reads the queue
 * size, it arrives in a deferred part of the response, so the other charts
 * don't wait on it: it reads every evaluation in queue.
 */
export function useServerEvaluationActivity({
  fetchKey,
}: {
  fetchKey: string;
}) {
  const timeRange = useClosedTimeRange();
  const scale = useTimeBinScale({ timeRange });
  const utcOffsetMinutes = useUTCOffsetMinutes();
  const chartKeys = usePreferencesContext(
    (state) => state.serverEvaluationChartKeys
  );
  const includeQueueSize = getServerEvaluationCharts(chartKeys).some(
    (chart) => chart.readsQueueSize
  );
  const data = useLazyLoadQuery<ServerEvaluationChartsQuery>(
    graphql`
      query ServerEvaluationChartsQuery(
        $timeRange: TimeRange!
        $timeBinConfig: TimeBinConfig!
        $includeQueueSize: Boolean!
      ) {
        evaluationQueue {
          queuedCount
        }
        evaluationActivity(
          timeRange: $timeRange
          timeBinConfig: $timeBinConfig
        ) {
          evaluatedCount
          failedCount
          cost
          excludesUntracedEvaluators
          groups {
            project {
              id
              name
            }
            evaluatedCount
            failedCount
            cost
            evaluationSeconds
          }
          series {
            timestamp
            groups {
              project {
                id
              }
              evaluatedCount
              failedCount
              addedCount
              removedCount
              lagP95Seconds
            }
          }
        }
        ...ServerEvaluationCharts_queueSize
          @defer
          @arguments(
            timeRange: $timeRange
            timeBinConfig: $timeBinConfig
            includeQueueSize: $includeQueueSize
          )
      }
    `,
    {
      timeRange: {
        start: timeRange.start.toISOString(),
        end: timeRange.end.toISOString(),
      },
      timeBinConfig: { scale, utcOffsetMinutes },
      includeQueueSize,
    },
    { fetchKey, fetchPolicy: "store-and-network" }
  );
  return { data, timeRange, scale };
}

/**
 * The evaluations in queue at each bin's end, keyed by the bin's start.
 * Suspends until the deferred part of the activity response arrives.
 */
function useQueueSizeByTimestamp(
  queueSizeRef: ServerEvaluationCharts_queueSize$key
): Map<number, number> {
  const { queueSizeActivity } = useFragment(
    graphql`
      fragment ServerEvaluationCharts_queueSize on Query
      @argumentDefinitions(
        timeRange: { type: "TimeRange!" }
        timeBinConfig: { type: "TimeBinConfig!" }
        includeQueueSize: { type: "Boolean!" }
      ) {
        # Aliased so the server resolves it apart from the activity above and
        # reads only the queue size, instead of merging the two selections.
        # The Relay store keeps both on the same records, which is safe
        # because this only adds a value to each bin.
        queueSizeActivity: evaluationActivity(
          timeRange: $timeRange
          timeBinConfig: $timeBinConfig
        ) @include(if: $includeQueueSize) {
          series {
            timestamp
            # A failed deferred part leaves it unset, and Relay only logs the
            # error, so throw instead of drawing an empty queue.
            queueSize @required(action: THROW)
          }
        }
      }
    `,
    queueSizeRef
  );
  invariant(
    queueSizeActivity != null,
    "Queue size is read only by charts that request it"
  );
  return new Map(
    queueSizeActivity.series.map((bin) => [
      new Date(bin.timestamp).getTime(),
      bin.queueSize,
    ])
  );
}

/** A project series' color: the next palette color by rank, gray for the rest. */
function useProjectSeriesColor() {
  const colors = useCategoryChartColors();
  const grayscaleColors = useGrayscaleCategoricalColors();
  return ({ colorIndex }: ProjectSeries) =>
    colorIndex == null
      ? grayscaleColors.gray3
      : getCategoryChartColor({ index: colorIndex, colors });
}

/**
 * The selected charts above the table, in a resizable panel that the table
 * content fills below. With no chart selected, the content takes the space.
 */
export function ServerEvaluationChartsPanelGroup({
  fetchKey,
  children,
}: {
  /** From the page's queue stats poll. */
  fetchKey: string;
  children: ReactNode;
}) {
  const chartKeys = usePreferencesContext(
    (state) => state.serverEvaluationChartKeys
  );
  const charts = getServerEvaluationCharts(chartKeys);
  const hasCharts = charts.length > 0;
  const { timeRangeISOStrings } = useTimeRange();
  const timeRangeSelectionKey = useTimeRangeSelectionKey();
  const chartsLayout = useMetricChartsLayout({
    id: "server-evaluations-metrics-layout",
    isChartsPanelShown: hasCharts,
  });
  return (
    <Group orientation="vertical" {...chartsLayout}>
      {hasCharts && (
        <MetricChartsPanel>
          <View paddingTop="size-100" height="100%">
            {/* Retries after an error once the page refetches or the range changes. */}
            <ErrorBoundary
              resetKey={`${fetchKey} ${timeRangeISOStrings.start} ${timeRangeISOStrings.end}`}
              fallback={() => (
                <View paddingStart="size-200" paddingEnd="size-200">
                  <Alert variant="danger">Couldn't load the charts</Alert>
                </View>
              )}
            >
              <Suspense
                key={timeRangeSelectionKey}
                fallback={<ServerEvaluationChartsSkeleton charts={charts} />}
              >
                <ServerEvaluationCharts fetchKey={fetchKey} charts={charts} />
              </Suspense>
            </ErrorBoundary>
          </View>
        </MetricChartsPanel>
      )}
      <Panel id={METRIC_CHARTS_CONTENT_PANEL_ID}>{children}</Panel>
    </Group>
  );
}

/** The "Charts" button that picks which charts the page shows, and in what order. */
export function ServerEvaluationChartsSelector() {
  const chartKeys = usePreferencesContext(
    (state) => state.serverEvaluationChartKeys
  );
  const setChartKeys = usePreferencesContext(
    (state) => state.setServerEvaluationChartKeys
  );
  return (
    <MenuTrigger>
      <Button aria-label="Select metric charts">
        <Flex direction="row" alignItems="center" gap="size-100">
          <Icon svg={<Icons.BarChart />} />
          Charts
        </Flex>
      </Button>
      <MenuContainer placement="bottom end">
        <MetricsChartSelector
          options={SERVER_EVALUATION_CHARTS}
          selectedKeys={getServerEvaluationCharts(chartKeys).map(
            (chart) => chart.key
          )}
          onSelectionChange={setChartKeys}
        />
      </MenuContainer>
    </MenuTrigger>
  );
}

/**
 * Charts of the shared queue over the selected range: how fast it filled and
 * drained, how big it was, each project's lag, and what each project used.
 */
function ServerEvaluationCharts({
  fetchKey,
  charts,
}: {
  fetchKey: string;
  charts: ServerEvaluationChart[];
}) {
  const { data, timeRange, scale } = useServerEvaluationActivity({
    fetchKey,
  });
  const projectSeries = getServerProjectSeries(data.evaluationActivity.groups);
  const timeTickFormatter = useBinTimeTickFormatter({ scale });
  const xAxisProps: XAxisOverrides = {
    ...compactTimeXAxisProps,
    domain: [timeRange.start.getTime(), timeRange.end.getTime()],
    tickFormatter: (x: number) => timeTickFormatter(new Date(x)),
  };
  const context: ChartContext = {
    data,
    projectSeries,
    xAxisProps,
    queueSizeRef: data,
    timeRange,
    fetchKey,
  };
  return (
    <ChartPanelStrip chartCount={charts.length} hasPageGutters>
      {charts.map((chart) => (
        <ServerEvaluationChartPanel
          key={chart.key}
          chart={chart}
          context={context}
        />
      ))}
    </ChartPanelStrip>
  );
}

/** The selected charts' panels while their data loads. */
function ServerEvaluationChartsSkeleton({
  charts,
}: {
  charts: ServerEvaluationChart[];
}) {
  return (
    <ChartPanelStrip chartCount={charts.length} hasPageGutters>
      {charts.map((chart) => (
        <ChartPanel
          key={chart.key}
          title={chart.name}
          help={chart.help}
          fillHeight
        >
          <ChartSkeleton />
        </ChartPanel>
      ))}
    </ChartPanelStrip>
  );
}

type XAxisOverrides = {
  domain: number[];
  tickFormatter: (x: number) => string;
};

type ChartContext = {
  data: ActivityData;
  projectSeries: ServerProjectSeries;
  xAxisProps: XAxisOverrides;
  queueSizeRef: ServerEvaluationCharts_queueSize$key;
  timeRange: TimeRange;
  fetchKey: string;
};

function ServerEvaluationChartPanel({
  chart,
  context,
}: {
  chart: ServerEvaluationChart;
  context: ChartContext;
}) {
  const { data, projectSeries, xAxisProps, queueSizeRef } = context;
  const activity = data.evaluationActivity;
  const panel = (subtitle: string | undefined, content: ReactNode) => (
    <ChartPanel
      title={chart.name}
      subtitle={subtitle}
      help={chart.help}
      fillHeight
    >
      {content}
    </ChartPanel>
  );
  const key: ServerEvaluationChartKey = chart.key;
  switch (key) {
    case "queueThroughput":
      return panel(
        formatQueueGrowthSummary(getTotalNet(activity.series)),
        <ServerQueueThroughputChart
          activity={activity}
          xAxisProps={xAxisProps}
          queueSizeRef={queueSizeRef}
        />
      );
    case "queueSize":
      return panel(
        `${intShortFormatter(data.evaluationQueue.queuedCount)} in queue now`,
        <ServerQueueSizeChart
          activity={activity}
          xAxisProps={xAxisProps}
          queueSizeRef={queueSizeRef}
        />
      );
    case "lagByProject":
      return panel(
        undefined,
        <LagByProjectChart
          activity={activity}
          projectSeries={projectSeries}
          xAxisProps={xAxisProps}
        />
      );
    case "resourceShare":
      return <ServerResourceSharePanel chart={chart} context={context} />;
    default:
      return assertUnreachable(key);
  }
}

function LagTooltipContent(props: TooltipContentProps) {
  return <TimeTooltipContent {...props} formatValue={formatLag} />;
}

/** The server's throughput chart, with the queue size from the deferred part. */
function ServerQueueThroughputChart({
  activity,
  xAxisProps,
  queueSizeRef,
}: {
  activity: Activity;
  xAxisProps: XAxisOverrides;
  queueSizeRef: ServerEvaluationCharts_queueSize$key;
}) {
  const queueSizeByTimestamp = useQueueSizeByTimestamp(queueSizeRef);
  const rows = getQueueThroughputRows({
    bins: activity.series,
    queueSizeByTimestamp,
  });
  return <QueueThroughputChart rows={rows} xAxis={xAxisProps} />;
}

/** The server's queue size chart, from the deferred part of the request. */
function ServerQueueSizeChart({
  activity,
  xAxisProps,
  queueSizeRef,
}: {
  activity: Activity;
  xAxisProps: XAxisOverrides;
  queueSizeRef: ServerEvaluationCharts_queueSize$key;
}) {
  const queueSizeByTimestamp = useQueueSizeByTimestamp(queueSizeRef);
  const rows = getQueueSizeRows({
    bins: activity.series,
    queueSizeByTimestamp,
  });
  return <QueueSizeChart rows={rows} xAxis={xAxisProps} />;
}

/**
 * One chart row per bin with a value per series. A series that folds several
 * projects together takes the slowest one's p95, an upper bound on theirs,
 * and stays null where nothing finished.
 */
function getLagRows({
  activity,
  projectSeries,
}: {
  activity: Activity;
  projectSeries: ServerProjectSeries;
}): Array<Record<string, number | null>> {
  const { series, getKey } = projectSeries;
  return activity.series.map((bin) => {
    const datum: Record<string, number | null> = {
      timestamp: new Date(bin.timestamp).getTime(),
    };
    for (const { key } of series) {
      datum[key] = null;
    }
    for (const group of bin.groups) {
      if (group.lagP95Seconds == null) {
        continue;
      }
      const key = getKey(group.project.id);
      datum[key] = Math.max(datum[key] ?? 0, group.lagP95Seconds);
    }
    return datum;
  });
}

function getLegendDataKey(entry: LegendPayload): string | null {
  return typeof entry.dataKey === "string" ? entry.dataKey : null;
}

function LagByProjectChart({
  activity,
  projectSeries,
  xAxisProps,
}: {
  activity: Activity;
  projectSeries: ServerProjectSeries;
  xAxisProps: XAxisOverrides;
}) {
  const getColor = useProjectSeriesColor();
  const { series } = projectSeries;
  const chartData = getLagRows({ activity, projectSeries });
  const lags = chartData.flatMap((datum) =>
    series.flatMap(({ key }) => (datum[key] != null ? [datum[key]] : []))
  );
  const ticks = getDurationTicks(Math.max(0, ...lags));
  // A line needs two points, so a series with one gets a dot there instead.
  const singlePointKeys = new Set(
    series
      .filter(
        ({ key }) =>
          chartData.filter((datum) => datum[key] != null).length === 1
      )
      .map(({ key }) => key)
  );
  const { hiddenDataKeys, isDataKeyHidden, toggleDataKey, showAll } =
    useInteractiveLegend();
  // Hovering a project in the legend brings its line forward.
  const [highlightedKey, setHighlightedKey] = useState<string | null>(null);
  return (
    <ChartEmptyStateOverlay
      isEmpty={lags.length === 0}
      message="No completed evaluations in this time range"
      chartType="line"
    >
      <ChartResponsiveContainer>
        <LineChart data={chartData} margin={compactChartMargin}>
          <CartesianGrid {...defaultCartesianGridProps} />
          <XAxis {...xAxisProps} />
          <YAxis
            {...compactYAxisProps}
            tickFormatter={formatLag}
            ticks={ticks}
            domain={[0, ticks[ticks.length - 1]]}
            // Keeps the range, and its labels, when the legend hides every
            // series with data.
            allowDataOverflow
          />
          <Tooltip content={LagTooltipContent} {...defaultTooltipProps} />
          {series.map((entry) => {
            const { key, name } = entry;
            const isDimmed = highlightedKey != null && highlightedKey !== key;
            return (
              <Line
                key={key}
                type="monotone"
                dataKey={key}
                name={name}
                stroke={getColor(entry)}
                strokeWidth={highlightedKey === key ? 2.5 : 1.5}
                strokeOpacity={isDimmed ? 0.2 : 1}
                // A bin where nothing finished has no lag; bridge it so each
                // project reads as one line.
                connectNulls
                dot={singlePointKeys.has(key) ? { r: 2 } : false}
                activeDot={{ r: 4 }}
                hide={isDataKeyHidden(key)}
                isAnimationActive={false}
              />
            );
          })}
          <InteractiveLegend
            {...compactLegendProps}
            hiddenDataKeys={hiddenDataKeys}
            iconType="circle"
            iconSize={8}
            itemSorter={null}
            onToggleDataKey={toggleDataKey}
            onShowAll={showAll}
            onMouseEnter={(entry) => setHighlightedKey(getLegendDataKey(entry))}
            onMouseLeave={() => setHighlightedKey(null)}
          />
        </LineChart>
      </ChartResponsiveContainer>
    </ChartEmptyStateOverlay>
  );
}

/**
 * Each project's or evaluator's part of the server's cost, time, or
 * evaluations, with the metric and grouping picked from the panel's menu.
 */
function ServerResourceSharePanel({
  chart,
  context,
}: {
  chart: ServerEvaluationChart;
  context: ChartContext;
}) {
  const { metric, grouping } = usePreferencesContext(
    (state) => state.serverResourceShareView
  );
  const setView = usePreferencesContext(
    (state) => state.setServerResourceShareView
  );
  const { data, projectSeries, timeRange, fetchKey } = context;
  const activity = data.evaluationActivity;
  return (
    <ChartPanel
      title={getResourceShareTitle({ metric, grouping })}
      subtitle={
        activity.excludesUntracedEvaluators &&
        isTracedResourceShareMetric(metric)
          ? "Excludes evaluators with tracing off"
          : undefined
      }
      help={chart.help}
      fillHeight
      actions={
        <ResourceShareMenu
          metric={metric}
          onMetricChange={(nextMetric) =>
            setView({ metric: nextMetric, grouping })
          }
          grouping={grouping}
          onGroupingChange={(nextGrouping) =>
            setView({ metric, grouping: nextGrouping })
          }
        />
      }
    >
      {grouping === "project" ? (
        <ResourceShareChart
          rows={getResourceShareRows({
            groups: activity.groups,
            metric,
            namedRowCount: SHOWN_PROJECT_COUNT,
            getEntity: ({ project }) => ({
              key: project.id,
              name: project.name,
            }),
            getColorIndex: (projectId) =>
              projectSeries.series.find(({ key }) => key === projectId)
                ?.colorIndex ?? null,
            getOtherName: (foldedCount) =>
              foldedCount === 1
                ? "1 other project"
                : `${foldedCount} other projects`,
          })}
          metric={metric}
          emptyMessage={getResourceShareEmptyMessage(metric)}
        />
      ) : (
        // Its own request can fail alone. Kept apart from the panel's boundary,
        // the chart recovers on Project, on a refetch, or on a new range.
        <ErrorBoundary
          resetKey={`${fetchKey} ${timeRange.start.toISOString()} ${timeRange.end.toISOString()}`}
        >
          <EvaluatorResourceShareChart
            timeRange={timeRange}
            fetchKey={fetchKey}
            metric={metric}
          />
        </ErrorBoundary>
      )}
    </ChartPanel>
  );
}

function getResourceShareEmptyMessage(metric: ResourceShareMetric): string {
  return isTracedResourceShareMetric(metric)
    ? "Nothing traced by evaluators in this time range"
    : "No evaluations in this time range";
}

/** The server's activity grouped by evaluator, read only while shown. */
function EvaluatorResourceShareChart({
  timeRange,
  fetchKey,
  metric,
}: {
  timeRange: TimeRange;
  fetchKey: string;
  metric: ResourceShareMetric;
}) {
  const data = useLazyLoadQuery<ServerEvaluationChartsEvaluatorShareQuery>(
    graphql`
      query ServerEvaluationChartsEvaluatorShareQuery($timeRange: TimeRange!) {
        evaluationActivity(timeRange: $timeRange, groupBy: PROJECT_EVALUATOR) {
          groups {
            project {
              name
            }
            projectEvaluator {
              id
              name
            }
            evaluatedCount
            failedCount
            cost
            evaluationSeconds
          }
        }
      }
    `,
    {
      timeRange: {
        start: timeRange.start.toISOString(),
        end: timeRange.end.toISOString(),
      },
    },
    { fetchKey, fetchPolicy: "store-and-network" }
  );
  return (
    <ResourceShareChart
      rows={getResourceShareRows({
        groups: data.evaluationActivity.groups,
        metric,
        namedRowCount: SHOWN_PROJECT_COUNT,
        getEntity: ({ projectEvaluator, project }) =>
          projectEvaluator == null
            ? null
            : {
                key: projectEvaluator.id,
                name: `${projectEvaluator.name} · ${project.name}`,
              },
        getOtherName: () => "Other evaluators",
      })}
      metric={metric}
      emptyMessage={getResourceShareEmptyMessage(metric)}
    />
  );
}
