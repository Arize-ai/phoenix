import type { TooltipContentProps } from "recharts";

import { Text } from "@phoenix/components";
import { ChartTooltip, ChartTooltipItem } from "@phoenix/components/chart";
import { useTimeFormatters } from "@phoenix/hooks/useTimeFormatters";
import { intFormatter } from "@phoenix/utils/numberFormatUtils";

import { getSpanVolumeBinMidpoint } from "./spanVolume";

/**
 * The tooltip of a daily span bar: the day and its span count.
 */
export function SpanVolumeTooltipContent({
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
        {dateFormatter(getSpanVolumeBinMidpoint(Number(label)))}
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
