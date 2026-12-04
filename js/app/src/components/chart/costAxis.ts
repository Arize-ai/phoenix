import {
  createCostAxisTickFormatter,
  formatCost,
} from "@phoenix/utils/numberFormatUtils";

import type { RoundedLinearAxis } from "./roundedLinearAxis";
import { getRoundedLinearAxis } from "./roundedLinearAxis";

export type CostAxisProps = Partial<RoundedLinearAxis> & {
  tickFormatter: (cost: number) => string;
};

/**
 * Props for a chart's cost axis: round ticks that fit the costs, labeled with
 * the decimals their step needs. With no cost above zero there is no step to
 * go by, so recharts places the ticks and `formatCost` labels them.
 * @param values Each bar's stacked cost, counting only visible series
 */
export function getCostAxisProps({
  values,
}: {
  values: ReadonlyArray<number>;
}): CostAxisProps {
  const axis = getRoundedLinearAxis({ values });
  if (axis == null) {
    return { tickFormatter: formatCost };
  }
  const [firstTick, secondTick] = axis.ticks;
  return {
    ...axis,
    tickFormatter: createCostAxisTickFormatter({
      step: secondTick - firstTick,
    }),
  };
}
