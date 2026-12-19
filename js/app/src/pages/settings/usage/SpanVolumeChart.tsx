import { css } from "@emotion/react";
import type { TooltipContentProps } from "recharts";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";

import { Text } from "@phoenix/components";
import {
  ChartEmptyStateOverlay,
  ChartResponsiveContainer,
  ChartTooltip,
  ChartTooltipItem,
  compactChartMargin,
  compactTimeXAxisProps,
  compactYAxisProps,
  defaultCartesianGridProps,
  defaultTooltipProps,
  useBinTimeTickFormatter,
  useSequentialChartColors,
} from "@phoenix/components/chart";
import { useTimeFormatters } from "@phoenix/hooks/useTimeFormatters";
import {
  intFormatter,
  intShortFormatter,
} from "@phoenix/utils/numberFormatUtils";

import type { SpanVolumeDatum } from "./spanVolume";

const DAY_MS = 24 * 60 * 60 * 1000;

const chartContainerCSS = css`
  height: 180px;
`;

function SpanVolumeTooltipContent({
  active,
  payload,
  label,
}: TooltipContentProps) {
  const { dateFormatter } = useTimeFormatters();
  if (!active || !payload?.length) {
    return null;
  }
  return (
    <ChartTooltip>
      <Text weight="heavy" size="S">
        {dateFormatter(new Date(Number(label)))}
      </Text>
      <ChartTooltipItem
        color={payload[0].color ?? "transparent"}
        shape="square"
        name="spans"
        value={intFormatter(Number(payload[0].value))}
      />
    </ChartTooltip>
  );
}

/**
 * A bar chart of the number of spans received each day.
 */
export function SpanVolumeChart({
  data,
}: {
  /** One bin per day, in time order. */
  data: SpanVolumeDatum[];
}) {
  const colors = useSequentialChartColors();
  const timeTickFormatter = useBinTimeTickFormatter({ scale: "DAY" });
  const hasSpans = data.some((datum) => datum.numSpans > 0);
  const firstTimestamp = data[0]?.timestamp ?? 0;
  const lastTimestamp = data[data.length - 1]?.timestamp ?? DAY_MS;
  return (
    <div css={chartContainerCSS}>
      <ChartEmptyStateOverlay
        isEmpty={!hasSpans}
        message="No spans in this time range"
        chartType="bar"
      >
        <ChartResponsiveContainer>
          <BarChart data={data} margin={compactChartMargin}>
            <XAxis
              {...compactTimeXAxisProps}
              dataKey="timestamp"
              type="number"
              scale="time"
              domain={[firstTimestamp - DAY_MS / 2, lastTimestamp + DAY_MS / 2]}
              tickFormatter={(timestamp) =>
                timeTickFormatter(new Date(timestamp))
              }
            />
            <YAxis
              {...compactYAxisProps}
              allowDecimals={false}
              tickFormatter={(count) => intShortFormatter(count)}
            />
            <CartesianGrid {...defaultCartesianGridProps} />
            <Tooltip
              content={SpanVolumeTooltipContent}
              {...defaultTooltipProps}
            />
            <Bar
              dataKey="numSpans"
              name="spans"
              fill={colors.gray300}
              radius={[2, 2, 0, 0]}
            />
          </BarChart>
        </ChartResponsiveContainer>
      </ChartEmptyStateOverlay>
    </div>
  );
}
