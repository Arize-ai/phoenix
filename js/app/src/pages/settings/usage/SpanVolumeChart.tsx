import { css } from "@emotion/react";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";

import {
  ChartEmptyStateOverlay,
  ChartResponsiveContainer,
  compactChartMargin,
  compactTimeXAxisProps,
  compactYAxisProps,
  defaultCartesianGridProps,
  defaultTooltipProps,
  useBinTimeTickFormatter,
  useSequentialChartColors,
} from "@phoenix/components/chart";
import { ONE_DAY_MS } from "@phoenix/constants/timeConstants";
import { intShortFormatter } from "@phoenix/utils/numberFormatUtils";

import type { SpanVolumeDatum } from "./spanVolume";
import { SpanVolumeTooltipContent } from "./SpanVolumeTooltipContent";

const chartContainerCSS = css`
  height: 180px;
`;

/**
 * A bar chart of the number of spans ingested each day.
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
  const lastTimestamp = data[data.length - 1]?.timestamp ?? ONE_DAY_MS;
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
              domain={[
                firstTimestamp - ONE_DAY_MS / 2,
                lastTimestamp + ONE_DAY_MS / 2,
              ]}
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
