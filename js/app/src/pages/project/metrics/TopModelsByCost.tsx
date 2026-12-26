import { graphql, useLazyLoadQuery } from "react-relay";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";

import {
  ChartEmptyStateOverlay,
  ChartResponsiveContainer,
  InteractiveLegend,
  compactChartMargin,
  defaultCartesianGridProps,
  defaultTooltipProps,
  compactLegendProps,
  defaultXAxisProps,
  defaultYAxisProps,
  getCostAxisProps,
  truncateModelName,
  useCategoryChartColors,
  useInteractiveLegend,
  stackedBarSeparatorProps,
} from "@phoenix/components/chart";
import type { ProjectMetricViewProps } from "@phoenix/pages/project/metrics/types";
import { useMetricQueryFetchOptions } from "@phoenix/pages/project/metrics/types";
import { costFormatter } from "@phoenix/utils/numberFormatUtils";

import type { TopModelsByCostQuery } from "./__generated__/TopModelsByCostQuery.graphql";
import { ModelTokenDetailBarShape } from "./ModelTokenDetailBarShape";
import { ModelTokenDetailTooltipContent } from "./ModelTokenDetailTooltipContent";
import {
  buildModelTokenDetailChartData,
  getCostChartEmptyStateMessage,
  getModelTokenDetailColors,
  getModelTokenDetailLabel,
} from "./tokenDetails";

export function TopModelsByCost({
  projectId,
  timeRange,
}: ProjectMetricViewProps) {
  const colors = useCategoryChartColors();
  const { hiddenDataKeys, isDataKeyHidden, toggleDataKey, showAll } =
    useInteractiveLegend();

  const data = useLazyLoadQuery<TopModelsByCostQuery>(
    graphql`
      query TopModelsByCostQuery($projectId: ID!, $timeRange: TimeRange!) {
        project: node(id: $projectId) {
          ... on Project {
            tokenCountTotal(timeRange: $timeRange)
            # Some usage only has cost rows (such as embeddings or an LLM
            # wrapper whose child did not report usage). The chart only needs
            # to know that usage exists, so the raw counts need no deduplication.
            traceTokenCountTimeSeries(
              timeRange: $timeRange
              timeBinConfig: { scale: YEAR }
            ) {
              data {
                totalTokenCount
              }
            }
            topModelsByCost(timeRange: $timeRange) {
              name
              modelType
              costSummary(projectId: $projectId, timeRange: $timeRange) {
                prompt {
                  cost
                }
                completion {
                  cost
                }
                total {
                  cost
                }
              }
              costDetailSummaryEntries(
                projectId: $projectId
                timeRange: $timeRange
              ) {
                tokenType
                isPrompt
                value {
                  cost
                }
              }
            }
          }
        }
      }
    `,
    {
      projectId,
      timeRange: {
        start: timeRange.start?.toISOString(),
        end: timeRange.end?.toISOString(),
      },
    },
    useMetricQueryFetchOptions()
  );

  const models = data.project.topModelsByCost ?? [];
  const { chartData, series } = buildModelTokenDetailChartData({
    metric: "cost",
    models,
  });
  const colorByDataKey = getModelTokenDetailColors({ colors, series });
  // A model with no measured usage contributes no series, and a chart with no
  // series has nothing to draw, so it counts as empty however many rows it has.
  const hasData = series.length > 0;
  const recordedCostTokens = data.project.traceTokenCountTimeSeries?.data.find(
    ({ totalTokenCount }) => (totalTokenCount ?? 0) > 0
  )?.totalTokenCount;
  const emptyStateMessage = getCostChartEmptyStateMessage({
    modelCount: models.length,
    tokenCount: Math.max(
      data.project.tokenCountTotal ?? 0,
      recordedCostTokens ?? 0
    ),
  });
  const costAxisProps = getCostAxisProps({
    rows: chartData,
    dataKeys: series.map(({ dataKey }) => dataKey),
    isDataKeyHidden,
  });

  return (
    <ChartEmptyStateOverlay
      isEmpty={!hasData}
      message={emptyStateMessage}
      chartType="barHorizontal"
    >
      <ChartResponsiveContainer>
        <BarChart
          data={chartData}
          margin={compactChartMargin}
          layout="vertical"
          barSize={10}
        >
          <CartesianGrid {...defaultCartesianGridProps} />
          <Tooltip
            content={
              <ModelTokenDetailTooltipContent
                totalLabel="Total cost"
                valueFormatter={costFormatter}
              />
            }
            {...defaultTooltipProps}
          />
          <XAxis
            {...defaultXAxisProps}
            type="number"
            tickLine={false}
            {...costAxisProps}
          />
          <YAxis
            {...defaultYAxisProps}
            dataKey="model"
            type="category"
            width={120}
            axisLine={false}
            tickLine={false}
            tickMargin={4}
            tickFormatter={truncateModelName}
          />
          {series.map((tokenSeries) => (
            <Bar
              dataKey={tokenSeries.dataKey}
              fill={colorByDataKey.get(tokenSeries.dataKey)}
              hide={isDataKeyHidden(tokenSeries.dataKey)}
              key={tokenSeries.dataKey}
              name={getModelTokenDetailLabel({
                allSeries: series,
                series: tokenSeries,
              })}
              shape={
                <ModelTokenDetailBarShape
                  allSeries={series}
                  isDataKeyHidden={isDataKeyHidden}
                  series={tokenSeries}
                />
              }
              stackId="a"
              {...stackedBarSeparatorProps}
            />
          ))}
          <InteractiveLegend
            {...compactLegendProps}
            hiddenDataKeys={hiddenDataKeys}
            iconType="circle"
            iconSize={8}
            onToggleDataKey={toggleDataKey}
            onShowAll={showAll}
          />
        </BarChart>
      </ChartResponsiveContainer>
    </ChartEmptyStateOverlay>
  );
}
