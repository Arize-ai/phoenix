import { Text } from "@phoenix/components";
import { percentFormatter } from "@phoenix/utils/numberFormatUtils";
import { storageSizeFormatter } from "@phoenix/utils/storageSizeFormatUtils";

import { UsageMeter } from "./UsageMeter";
import { UsageStat } from "./UsageStat";

/**
 * The share of the capacity at which database usage shows as high.
 */
const HIGH_DATABASE_USAGE_RATIO = 0.9;

/**
 * The space the database uses, out of its capacity when one is set.
 */
export function DatabaseUsage({
  label,
  usedBytes,
  capacityBytes,
}: {
  label?: string;
  usedBytes: number;
  /** The allocated capacity, or null when none is set. */
  capacityBytes: number | null;
}) {
  const hasCapacity = capacityBytes != null && capacityBytes > 0;
  const usedPercent = hasCapacity ? (usedBytes / capacityBytes) * 100 : null;
  return (
    <UsageStat
      label={label}
      value={storageSizeFormatter(usedBytes)}
      valueDetail={
        hasCapacity ? `of ${storageSizeFormatter(capacityBytes)}` : undefined
      }
    >
      {hasCapacity && (
        <UsageMeter
          value={usedBytes}
          maxValue={capacityBytes}
          label="Database space used"
          highUsageRatio={HIGH_DATABASE_USAGE_RATIO}
        />
      )}
      <Text size="XS" color="text-700">
        {usedPercent != null
          ? `${percentFormatter(usedPercent)} used`
          : "Approximate space used. No capacity is set."}
      </Text>
    </UsageStat>
  );
}
