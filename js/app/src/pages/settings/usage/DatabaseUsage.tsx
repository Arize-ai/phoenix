import { Text } from "@phoenix/components";
import { percentFormatter } from "@phoenix/utils/numberFormatUtils";
import { storageSizeFormatter } from "@phoenix/utils/storageSizeFormatUtils";

import { isDatabaseUsageHigh } from "./databaseSize";
import { UsageMeter } from "./UsageMeter";
import { UsageStat } from "./UsageStat";

/**
 * The space the database uses, out of its capacity when one is set.
 */
export function DatabaseUsage({
  usedBytes,
  capacityBytes,
}: {
  usedBytes: number;
  /** The allocated capacity, or null when none is set. */
  capacityBytes: number | null;
}) {
  const hasCapacity = capacityBytes != null && capacityBytes > 0;
  return (
    <UsageStat
      label="Database"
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
          isHigh={isDatabaseUsageHigh({ usedBytes, capacityBytes })}
        />
      )}
      <Text size="XS" color="text-700">
        {hasCapacity
          ? `${percentFormatter((usedBytes / capacityBytes) * 100)} used, ${storageSizeFormatter(Math.max(capacityBytes - usedBytes, 0))} free`
          : "No capacity limit set"}
      </Text>
    </UsageStat>
  );
}
