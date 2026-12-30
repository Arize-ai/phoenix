import { css } from "@emotion/react";
import { Bar, BarChart, XAxis } from "recharts";

import {
  ChartResponsiveContainer,
  useSequentialChartColors,
} from "@phoenix/components/chart";

import type { SpanVolumeDatum } from "./spanVolume";

/**
 * The height of the chart, in pixels.
 */
const SPAN_VOLUME_SPARK_CHART_HEIGHT = 28;

const sparkChartCSS = css`
  height: ${SPAN_VOLUME_SPARK_CHART_HEIGHT}px;
  min-width: 0;
`;

/**
 * A small bar chart of daily spans without axes, for a summary next to a
 * total.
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
          // This gap is on each side of a bar, so bars are 1px apart.
          barCategoryGap={0.5}
          // The card's link is its only tab stop.
          accessibilityLayer={false}
        >
          <XAxis dataKey="timestamp" hide />
          <Bar
            dataKey="numSpans"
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
