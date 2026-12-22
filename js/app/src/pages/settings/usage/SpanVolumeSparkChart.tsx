import { css } from "@emotion/react";
import type { TooltipContentProps } from "recharts";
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

/**
 * The space between the chart and its tooltip, in pixels.
 */
const TOOLTIP_GAP = 8;

/**
 * Lifts the tooltip by its own height so that it sits above the chart, which
 * is shorter than the tooltip and would be covered by it.
 */
const tooltipAboveChartCSS = css`
  transform: translateY(-100%);
`;

function SpanVolumeSparkTooltipContent(props: TooltipContentProps) {
  return (
    <div css={tooltipAboveChartCSS}>
      <SpanVolumeTooltipContent {...props} />
    </div>
  );
}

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
            content={SpanVolumeSparkTooltipContent}
            {...defaultTooltipProps}
            position={{ y: -TOOLTIP_GAP }}
            allowEscapeViewBox={{ x: true, y: true }}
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
