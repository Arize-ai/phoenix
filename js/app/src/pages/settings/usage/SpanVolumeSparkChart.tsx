import { css } from "@emotion/react";
import { Bar, BarChart, Tooltip, XAxis } from "recharts";

import {
  ChartResponsiveContainer,
  defaultTooltipProps,
  useSequentialChartColors,
} from "@phoenix/components/chart";

import type { SpanVolumeDatum } from "./spanVolume";
import { SpanVolumeTooltipContent } from "./SpanVolumeTooltipContent";

/**
 * The height of the chart, in pixels.
 */
export const SPAN_VOLUME_SPARK_CHART_HEIGHT = 32;

const sparkChartCSS = css`
  height: ${SPAN_VOLUME_SPARK_CHART_HEIGHT}px;
  min-width: 0;
`;

/**
 * A small bar chart of daily spans without axes, for a summary next to a
 * total. Hovering a bar shows its day and span count.
 */
export function SpanVolumeSparkChart({
  data,
  label,
}: {
  /** One bin per day, in time order. */
  data: SpanVolumeDatum[];
  /** Describes the chart to assistive technology. */
  label: string;
}) {
  const colors = useSequentialChartColors();
  return (
    <div css={sparkChartCSS} role="img" aria-label={label}>
      <ChartResponsiveContainer>
        <BarChart
          data={data}
          margin={{ top: 0, right: 0, bottom: 0, left: 0 }}
          barCategoryGap={2}
        >
          <XAxis dataKey="timestamp" hide />
          <Tooltip
            content={SpanVolumeTooltipContent}
            {...defaultTooltipProps}
          />
          <Bar
            dataKey="numSpans"
            name="spans"
            fill={colors.gray300}
            radius={[2, 2, 0, 0]}
            minPointSize={1}
            isAnimationActive={false}
          />
        </BarChart>
      </ChartResponsiveContainer>
    </div>
  );
}
