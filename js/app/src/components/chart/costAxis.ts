import { createCostAxisTickFormatter } from "@phoenix/utils/numberFormatUtils";

import type { RoundedLinearAxis } from "./roundedLinearAxis";
import { getRoundedLinearAxis } from "./roundedLinearAxis";

export type CostAxisProps = Partial<RoundedLinearAxis> & {
  tickFormatter: (cost: number) => string;
};

/**
 * Props for a chart's cost axis: round ticks that fit the tallest stack of
 * visible series, labeled with the decimals their step needs. Hiding a series
 * in the legend takes its costs off the axis, so the axis fits what is drawn.
 * With no cost above zero there is no step to go by, so recharts places the
 * ticks and they read as whole dollars.
 * @param rows The chart's rows, one stacked bar each
 * @param dataKeys The keys of the stacked cost series
 * @param isDataKeyHidden Whether the legend hides a series
 */
export function getCostAxisProps<DataKey extends string>({
  rows,
  dataKeys,
  isDataKeyHidden,
}: {
  rows: ReadonlyArray<Partial<Record<DataKey, unknown>>>;
  dataKeys: ReadonlyArray<DataKey>;
  isDataKeyHidden: (dataKey: DataKey) => boolean;
}): CostAxisProps {
  const visibleDataKeys = dataKeys.filter(
    (dataKey) => !isDataKeyHidden(dataKey)
  );
  const axis = getRoundedLinearAxis({
    values: rows.map((row) =>
      visibleDataKeys.reduce((stackedCost, dataKey) => {
        const cost = row[dataKey];
        return stackedCost + (typeof cost === "number" ? cost : 0);
      }, 0)
    ),
  });
  if (axis == null) {
    // recharts spaces the ticks of an axis whose only value is zero a dollar
    // apart
    return { tickFormatter: createCostAxisTickFormatter({ step: 1 }) };
  }
  const [firstTick, secondTick] = axis.ticks;
  return {
    ...axis,
    tickFormatter: createCostAxisTickFormatter({
      step: secondTick - firstTick,
    }),
  };
}
