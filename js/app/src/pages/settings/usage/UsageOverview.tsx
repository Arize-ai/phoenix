import { Text } from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";

import { isRetentionFillingDatabase } from "./databaseSize";
import { DatabaseUsage } from "./DatabaseUsage";
import { DefaultRetentionStat } from "./DefaultRetentionStat";
import { getSpanVolumeChangeText } from "./spanVolume";
import { UsageStat } from "./UsageStat";
import { UsageStatGroup } from "./UsageStatGroup";

/**
 * The instance's usage at a glance: the space the database uses, the spans
 * ingested in the period, and the default retention policy.
 */
export function UsageOverview({
  numSpans,
  numSpansBefore,
  numDays,
  usedBytes,
  capacityBytes,
  defaultRetentionRuleText,
  isDefaultRetentionInfinite,
  numDefaultRetentionProjects,
  hasMoreDefaultRetentionProjects,
}: {
  numSpans: number;
  /** The spans ingested in the period before, to compare the two. */
  numSpansBefore: number;
  /** The number of days in the period. */
  numDays: number;
  usedBytes: number;
  /** The allocated capacity, or null when none is set. */
  capacityBytes: number | null;
  /** A summary of the default policy's rule, e.g. "30 days" or "Infinite". */
  defaultRetentionRuleText: string;
  /** Whether the default policy keeps every trace. */
  isDefaultRetentionInfinite: boolean;
  /** The number of projects counted on the default policy. */
  numDefaultRetentionProjects: number;
  /** Whether more projects are on the default policy than were counted. */
  hasMoreDefaultRetentionProjects: boolean;
}) {
  return (
    <UsageStatGroup>
      <DatabaseUsage usedBytes={usedBytes} capacityBytes={capacityBytes} />
      <UsageStat label="Spans ingested" value={formatIntCompact(numSpans)}>
        <Text size="XS" color="text-700">
          {`Last ${numDays} days, ${getSpanVolumeChangeText({ numSpans, numSpansBefore, numDays })}`}
        </Text>
      </UsageStat>
      <DefaultRetentionStat
        ruleText={defaultRetentionRuleText}
        numProjects={numDefaultRetentionProjects}
        hasMoreProjects={hasMoreDefaultRetentionProjects}
        isWarning={isRetentionFillingDatabase({
          isRetentionInfinite: isDefaultRetentionInfinite,
          usedBytes,
          capacityBytes,
        })}
      />
    </UsageStatGroup>
  );
}
