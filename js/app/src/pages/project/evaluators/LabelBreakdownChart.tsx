import { css } from "@emotion/react";
import type { TooltipContentProps } from "recharts";
import { Cell, Pie, PieChart, Tooltip } from "recharts";

import { Text } from "@phoenix/components";
import {
  ChartResponsiveContainer,
  ChartTooltip,
  ChartTooltipItem,
  defaultTooltipProps,
  SegmentChart,
} from "@phoenix/components/chart";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import {
  formatPercentShort,
  intFormatter,
  intShortFormatter,
} from "@phoenix/utils/numberFormatUtils";

export type LabelBreakdownView = "donut" | "bar";

export type LabelBreakdownSegment = {
  /** The label to select; null for a group of results that can't be selected. */
  label: string | null;
  name: string;
  count: number;
  color: string;
};

const breakdownCSS = css`
  display: flex;
  align-items: center;
  gap: var(--global-dimension-size-200);
  width: 100%;
  height: 100%;
  min-height: 0;

  &[data-view="bar"] {
    flex-direction: column;
    align-items: stretch;
    gap: var(--global-dimension-size-100);
  }

  .label-breakdown__donut {
    position: relative;
    flex: none;
    height: 100%;
    max-width: 45%;
    aspect-ratio: 1;
  }
  .label-breakdown__segment[data-selectable="true"] {
    cursor: pointer;
  }
  .label-breakdown__total {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    pointer-events: none;
  }
  .label-breakdown__legend {
    flex: 1 1 auto;
    display: flex;
    flex-direction: column;
    min-width: 0;
    min-height: 0;
    max-height: 100%;
    margin: 0;
    padding: 0;
    overflow-y: auto;
    list-style: none;
  }
`;

const legendRowCSS = css`
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto 6ch;
  align-items: center;
  gap: var(--global-dimension-size-100);
  box-sizing: border-box;
  width: 100%;
  min-height: var(--global-dimension-size-300);
  padding: 0 var(--global-dimension-size-75);
  border: 0;
  border-radius: var(--global-rounding-small);
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: start;

  &:is(button) {
    cursor: pointer;
  }
  &:is(button):hover,
  &[aria-pressed="true"] {
    background-color: var(--global-color-gray-200);
  }
  &:focus-visible {
    outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
    outline-offset: calc(-1 * var(--focus-ring-thickness));
  }
  .label-breakdown__swatch {
    width: 8px;
    height: 8px;
  }
  .label-breakdown__share {
    text-align: end;
  }
`;

function BreakdownTooltip({ active, payload }: TooltipContentProps) {
  const segment = payload?.[0]?.payload as LabelBreakdownSegment | undefined;
  if (!active || segment == null) {
    return null;
  }
  return (
    <ChartTooltip>
      <ChartTooltipItem
        shape="square"
        color={segment.color}
        name={segment.name}
        value={intFormatter(segment.count)}
      />
    </ChartTooltip>
  );
}

/**
 * How results divide between labels, as a donut or one segmented bar, over a
 * legend with each label's count and share. Choosing a label in the donut or
 * the legend selects it, and choosing it again clears the selection.
 */
export function LabelBreakdownChart({
  segments,
  view,
  selectedLabel,
  onSelectedLabelChange,
}: {
  segments: ReadonlyArray<LabelBreakdownSegment>;
  view: LabelBreakdownView;
  selectedLabel: string | null;
  onSelectedLabelChange: (label: string | null) => void;
}) {
  const total = segments.reduce((sum, { count }) => sum + count, 0);
  const getSegmentColor = ({ label, color }: LabelBreakdownSegment) =>
    selectedLabel == null || label === selectedLabel
      ? color
      : `color-mix(in srgb, ${color} 30%, transparent)`;
  const toggleSegment = ({ label }: LabelBreakdownSegment) => {
    if (label != null) {
      onSelectedLabelChange(label === selectedLabel ? null : label);
    }
  };
  return (
    <div css={breakdownCSS} data-view={view}>
      {view === "donut" ? (
        <div className="label-breakdown__donut">
          <ChartResponsiveContainer>
            <PieChart accessibilityLayer={false}>
              <Pie
                data={[...segments]}
                dataKey="count"
                nameKey="name"
                innerRadius="64%"
                outerRadius="100%"
                startAngle={90}
                endAngle={-270}
                stroke="var(--chart-panel-background-color)"
                strokeWidth={2}
                rootTabIndex={-1}
                isAnimationActive={false}
                onClick={(_, index) => toggleSegment(segments[index])}
              >
                {segments.map((segment) => (
                  <Cell
                    key={segment.name}
                    className="label-breakdown__segment"
                    data-selectable={segment.label != null}
                    fill={getSegmentColor(segment)}
                  />
                ))}
              </Pie>
              <Tooltip {...defaultTooltipProps} content={BreakdownTooltip} />
            </PieChart>
          </ChartResponsiveContainer>
          <div className="label-breakdown__total">
            <Text weight="heavy">{intShortFormatter(total)}</Text>
            <Text size="XS" color="text-700">
              results
            </Text>
          </div>
        </div>
      ) : (
        <SegmentChart
          height={12}
          minimumSegmentPercentage={1}
          segments={segments.map((segment) => ({
            name: segment.name,
            value: segment.count,
            color: getSegmentColor(segment),
          }))}
        />
      )}
      <ul className="label-breakdown__legend">
        {segments.map((segment) => (
          <li key={`${segment.label == null} ${segment.name}`}>
            <LegendRow
              segment={segment}
              share={segment.count / total}
              isSelected={
                segment.label != null && segment.label === selectedLabel
              }
              onPress={() => toggleSegment(segment)}
            />
          </li>
        ))}
      </ul>
    </div>
  );
}

function LegendRow({
  segment,
  share,
  isSelected,
  onPress,
}: {
  segment: LabelBreakdownSegment;
  share: number;
  isSelected: boolean;
  onPress: () => void;
}) {
  const content = (
    <>
      <span
        className="label-breakdown__swatch"
        style={{ backgroundColor: segment.color }}
      />
      <Text size="S" title={segment.name} minWidth={0}>
        <Truncate maxWidth="100%">{segment.name}</Truncate>
      </Text>
      <Text size="S" color="text-700">
        {intFormatter(segment.count)}
      </Text>
      <span className="label-breakdown__share">
        <Text size="S">{formatPercentShort(share * 100)}</Text>
      </span>
    </>
  );
  return segment.label == null ? (
    <div css={legendRowCSS}>{content}</div>
  ) : (
    <button
      type="button"
      css={legendRowCSS}
      aria-pressed={isSelected}
      onClick={onPress}
    >
      {content}
    </button>
  );
}
