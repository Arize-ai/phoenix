import { graphql, useLazyLoadQuery } from "react-relay";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";

import {
  ChartEmptyStateOverlay,
  ChartResponsiveContainer,
  compactChartMargin,
  compactLegendProps,
  compactTimeXAxisProps,
  compactYAxisProps,
  defaultCartesianGridProps,
  defaultTooltipProps,
  InteractiveLegend,
  stackedBarSeparatorProps,
  TimeRangeChartBrush,
  useBinTimeTickFormatter,
  useInteractiveLegend,
  useSemanticChartColors,
  useSequentialChartColors,
} from "@phoenix/components/chart";
import { useFrozenWhileHidden } from "@phoenix/hooks/useFrozenWhileHidden";
import { useTimeBinScale } from "@phoenix/hooks/useTimeBin";
import { useUTCOffsetMinutes } from "@phoenix/hooks/useUTCOffsetMinutes";
import type { ProjectEvaluatorEvaluationsTimeSeriesQuery } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorEvaluationsTimeSeriesQuery.graphql";
import { CountTimeSeriesTooltipContent } from "@phoenix/pages/project/metrics/CountTimeSeriesTooltipContent";
import type { ProjectMetricViewProps } from "@phoenix/pages/project/metrics/types";
import {
  PROJECT_METRICS_CHART_SYNC_ID,
  useMetricQueryFetchOptions,
} from "@phoenix/pages/project/metrics/types";
import { intFormatter } from "@phoenix/utils/numberFormatUtils";

/**
 * One evaluator's evaluations per bin, evaluated or failed, placed by when
 * each finished. These are the evaluations its Overview and the evaluators
 * table count: an evaluation retried after an error counts once.
 */
export function ProjectEvaluatorEvaluationsTimeSeries({
  projectEvaluatorId,
  timeRange,
  onTimeRangeSelected,
}: Omit<ProjectMetricViewProps, "projectId"> & {
  projectEvaluatorId: string;
}) {
  const visibleTimeRange = useFrozenWhileHidden(timeRange);
  const scale = useTimeBinScale({ timeRange: visibleTimeRange });
  const utcOffsetMinutes = useUTCOffsetMinutes();
  const data = useLazyLoadQuery<ProjectEvaluatorEvaluationsTimeSeriesQuery>(
    graphql`
      query ProjectEvaluatorEvaluationsTimeSeriesQuery(
        $projectEvaluatorId: ID!
        $timeRange: TimeRange!
        $timeBinConfig: TimeBinConfig!
      ) {
        projectEvaluator: node(id: $projectEvaluatorId) {
          ... on ProjectEvaluator {
            evaluationCountTimeSeries(
              timeRange: $timeRange
              timeBinConfig: $timeBinConfig
            ) {
              data {
                timestamp
                evaluatedCount
                failedCount
              }
            }
          }
        }
      }
    `,
    {
      projectEvaluatorId,
      timeRange: {
        start: visibleTimeRange.start.toISOString(),
        end: visibleTimeRange.end.toISOString(),
      },
      timeBinConfig: { scale, utcOffsetMinutes },
    },
    useMetricQueryFetchOptions()
  );
  const chartData = (
    data.projectEvaluator.evaluationCountTimeSeries?.data ?? []
  ).map((point) => ({
    timestamp: new Date(point.timestamp).getTime(),
    failed: point.failedCount,
    evaluated: point.evaluatedCount,
  }));
  const hasData = chartData.some(
    ({ failed, evaluated }) => failed + evaluated > 0
  );
  const timeTickFormatter = useBinTimeTickFormatter({ scale });
  const colors = useSequentialChartColors();
  const semanticColors = useSemanticChartColors();
  const { hiddenDataKeys, isDataKeyHidden, toggleDataKey, showAll } =
    useInteractiveLegend();
  return (
    <TimeRangeChartBrush
      onTimeRangeSelected={onTimeRangeSelected}
      scale={scale}
    >
      {({ chartProps }) => (
        <ChartEmptyStateOverlay
          isEmpty={!hasData}
          message="No data in this time range"
          chartType="bar"
        >
          <ChartResponsiveContainer>
            <BarChart
              data={chartData}
              margin={compactChartMargin}
              barSize={10}
              syncId={PROJECT_METRICS_CHART_SYNC_ID}
              {...chartProps}
            >
              <XAxis
                {...compactTimeXAxisProps}
                domain={[
                  visibleTimeRange.start.getTime(),
                  visibleTimeRange.end.getTime(),
                ]}
                tickFormatter={(x) => timeTickFormatter(new Date(x))}
              />
              <YAxis
                {...compactYAxisProps}
                allowDecimals={false}
                tickFormatter={(x) => intFormatter(x)}
              />
              <CartesianGrid {...defaultCartesianGridProps} />
              <Tooltip
                content={CountTimeSeriesTooltipContent}
                {...defaultTooltipProps}
              />
              <Bar
                dataKey="failed"
                stackId="evaluations"
                {...stackedBarSeparatorProps}
                fill={semanticColors.danger}
                hide={isDataKeyHidden("failed")}
              />
              <Bar
                dataKey="evaluated"
                stackId="evaluations"
                {...stackedBarSeparatorProps}
                fill={colors.gray300}
                hide={isDataKeyHidden("evaluated")}
                radius={[2, 2, 0, 0]}
              />
              <InteractiveLegend
                iconType="circle"
                iconSize={8}
                {...compactLegendProps}
                hiddenDataKeys={hiddenDataKeys}
                onToggleDataKey={toggleDataKey}
                onShowAll={showAll}
              />
            </BarChart>
          </ChartResponsiveContainer>
        </ChartEmptyStateOverlay>
      )}
    </TimeRangeChartBrush>
  );
}
