import type { TooltipContentProps } from "recharts";
import {
  Bar,
  BarChart,
  Cell,
  LabelList,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Text } from "@phoenix/components";
import {
  ChartEmptyStateOverlay,
  ChartResponsiveContainer,
  ChartTooltip,
  ChartTooltipItem,
  ChartViewMenu,
  ChartViewMenuField,
  compactChartMargin,
  defaultTooltipProps,
  defaultYAxisProps,
  getCategoryChartColor,
  useCategoryChartColors,
  useGrayscaleCategoricalColors,
} from "@phoenix/components/chart";
import { formatPercentShort } from "@phoenix/utils/numberFormatUtils";

import type {
  ResourceShareGrouping,
  ResourceShareMetric,
  ResourceShareRow,
} from "./resourceShare";
import {
  formatResourceShareValue,
  formatResourceShareValueShort,
  RESOURCE_SHARE_METRICS,
} from "./resourceShare";

const NAME_AXIS_WIDTH = 112;
const NAME_AXIS_MAX_CHARS = 16;

function truncateName(name: string): string {
  return name.length > NAME_AXIS_MAX_CHARS
    ? `${name.slice(0, NAME_AXIS_MAX_CHARS - 1)}…`
    : name;
}

function formatShare(share: number): string {
  return formatPercentShort(share * 100);
}

function useRowColor() {
  const colors = useCategoryChartColors();
  const grayscaleColors = useGrayscaleCategoricalColors();
  return ({ colorIndex }: ResourceShareRow) =>
    colorIndex == null
      ? grayscaleColors.gray3
      : getCategoryChartColor({ index: colorIndex, colors });
}

function ResourceShareTooltipContent({
  active,
  payload,
  metric,
  color,
}: TooltipContentProps & {
  metric: ResourceShareMetric;
  color: (row: ResourceShareRow) => string;
}) {
  const row = payload?.[0]?.payload as ResourceShareRow | undefined;
  if (!active || row == null) {
    return null;
  }
  return (
    <ChartTooltip>
      <ChartTooltipItem
        color={color(row)}
        shape="circle"
        name={row.name}
        value={formatResourceShareValue({ value: row.value, metric })}
      />
      <Text size="S" color="text-700">
        {`${formatShare(row.share)} of total`}
      </Text>
    </ChartTooltip>
  );
}

/**
 * A horizontal bar per series with its total of the metric over the range,
 * labeled with the total and its share.
 */
export function ResourceShareChart({
  rows,
  metric,
  emptyMessage,
}: {
  rows: ReadonlyArray<ResourceShareRow>;
  metric: ResourceShareMetric;
  emptyMessage: string;
}) {
  const getColor = useRowColor();
  const labelByKey = new Map(
    rows.map((row) => [
      row.key,
      `${formatResourceShareValueShort({ value: row.value, metric })} · ${formatShare(row.share)}`,
    ])
  );
  return (
    <ChartEmptyStateOverlay
      isEmpty={rows.length === 0}
      message={emptyMessage}
      chartType="barHorizontal"
    >
      <ChartResponsiveContainer>
        <BarChart
          data={[...rows]}
          layout="vertical"
          margin={{ ...compactChartMargin, right: 88 }}
          barSize={10}
        >
          <XAxis
            type="number"
            hide
            domain={[0, (dataMax: number) => (dataMax > 0 ? dataMax : 1)]}
          />
          <YAxis
            {...defaultYAxisProps}
            type="category"
            dataKey="name"
            width={NAME_AXIS_WIDTH}
            axisLine={false}
            tickLine={false}
            tickMargin={4}
            interval={0}
            tickFormatter={truncateName}
          />
          <Tooltip
            content={(props: TooltipContentProps) => (
              <ResourceShareTooltipContent
                {...props}
                metric={metric}
                color={getColor}
              />
            )}
            {...defaultTooltipProps}
          />
          <Bar
            dataKey="value"
            radius={2}
            minPointSize={2}
            isAnimationActive={false}
          >
            {rows.map((row) => (
              <Cell key={row.key} fill={getColor(row)} />
            ))}
            <LabelList
              dataKey="key"
              position="right"
              formatter={(key) => labelByKey.get(String(key)) ?? ""}
              fill="var(--chart-axis-text-color)"
              fontSize={12}
            />
          </Bar>
        </BarChart>
      </ChartResponsiveContainer>
    </ChartEmptyStateOverlay>
  );
}

const RESOURCE_SHARE_GROUPINGS: ReadonlyArray<{
  id: ResourceShareGrouping;
  label: string;
}> = [
  { id: "project", label: "Project" },
  { id: "evaluator", label: "Evaluator" },
];

/**
 * The resource share chart's view menu: what the bars measure, and, across
 * projects, whether there is a bar per project or per evaluator.
 */
export function ResourceShareMenu({
  metric,
  onMetricChange,
  grouping,
  onGroupingChange,
}: {
  metric: ResourceShareMetric;
  onMetricChange: (metric: ResourceShareMetric) => void;
  grouping?: ResourceShareGrouping;
  onGroupingChange?: (grouping: ResourceShareGrouping) => void;
}) {
  return (
    <ChartViewMenu aria-label="Choose resource share view">
      <ChartViewMenuField
        label="X axis"
        options={RESOURCE_SHARE_METRICS}
        selectedKey={metric}
        onSelectionChange={onMetricChange}
      />
      {grouping != null && onGroupingChange != null ? (
        <ChartViewMenuField
          label="Y axis"
          options={RESOURCE_SHARE_GROUPINGS}
          selectedKey={grouping}
          onSelectionChange={onGroupingChange}
        />
      ) : null}
    </ChartViewMenu>
  );
}
