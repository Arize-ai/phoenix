import { css } from "@emotion/react";
import { Bar, BarChart } from "recharts";

import {
  ChartResponsiveContainer,
  useSequentialChartColors,
} from "@phoenix/components/chart";

import type { SpanVolumeDatum } from "./spanVolume";

/**
 * The height of the chart, in pixels.
 */
export const SPAN_VOLUME_SPARK_CHART_HEIGHT = 32;

const sparkChartCSS = css`
  height: ${SPAN_VOLUME_SPARK_CHART_HEIGHT}px;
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
          barCategoryGap={1}
        >
          <Bar
            dataKey="numSpans"
            fill={colors.gray300}
            radius={[1, 1, 0, 0]}
            isAnimationActive={false}
          />
        </BarChart>
      </ChartResponsiveContainer>
    </div>
  );
}
