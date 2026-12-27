import { css } from "@emotion/react";

import { Skeleton, Text, TextSkeleton } from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";

import { isDatabaseUsageHigh } from "./databaseSize";
import { DatabaseUsage } from "./DatabaseUsage";
import { DefaultRetentionStat } from "./DefaultRetentionStat";
import { getSpanVolumeChangeText, type SpanVolumeDatum } from "./spanVolume";
import {
  SPAN_VOLUME_SPARK_CHART_HEIGHT,
  SpanVolumeSparkChart,
} from "./SpanVolumeSparkChart";
import { UsageStat } from "./UsageStat";
import { UsageStatGroup } from "./UsageStatGroup";

/**
 * The number of figures in the overview.
 */
const NUM_USAGE_STATS = 3;

const usageOverviewSkeletonCSS = css`
  display: flex;
  flex-wrap: wrap;

  .usage-overview-skeleton__stat {
    display: flex;
    flex-direction: column;
    flex: 1 1 var(--global-dimension-size-2000);
    gap: var(--global-dimension-size-50);
    box-sizing: border-box;
    min-width: 0;
    padding: var(--global-dimension-size-200);
  }

  .usage-overview-skeleton__detail {
    padding-top: var(--global-dimension-size-100);
  }
`;

/**
 * The instance's usage at a glance: the space the database uses, the spans
 * ingested in the period, and the default retention policy.
 */
export function UsageOverview({
  dailySpans,
  numSpans,
  numSpansBefore,
  numDays,
  usedBytes,
  capacityBytes,
  defaultRetentionRuleText,
  isDefaultRetentionInfinite,
  numDefaultRetentionProjects,
  hasMoreDefaultRetentionProjects,
  policiesHref,
}: {
  /** One bin per day of the period, in time order. */
  dailySpans: SpanVolumeDatum[];
  numSpans: number;
  /**
   * The spans ingested in the period before. With it, the spans figure
   * compares the two periods; without it, the figure charts the daily spans.
   */
  numSpansBefore?: number;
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
  /** Where to manage retention policies. */
  policiesHref?: string;
}) {
  return (
    <UsageStatGroup>
      <DatabaseUsage usedBytes={usedBytes} capacityBytes={capacityBytes} />
      <UsageStat
        label="Spans ingested"
        value={formatIntCompact(numSpans)}
        valueVisual={
          numSpansBefore == null ? (
            <SpanVolumeSparkChart
              data={dailySpans}
              label={`Spans per day over the last ${numDays} days`}
            />
          ) : undefined
        }
      >
        <Text size="XS" color="text-700">
          {`Last ${numDays} days, ${
            numSpansBefore == null
              ? `${formatIntCompact(Math.round(numSpans / numDays))} per day on average`
              : getSpanVolumeChangeText({ numSpans, numSpansBefore, numDays })
          }`}
        </Text>
      </UsageStat>
      <DefaultRetentionStat
        ruleText={defaultRetentionRuleText}
        numProjects={numDefaultRetentionProjects}
        hasMoreProjects={hasMoreDefaultRetentionProjects}
        isWarning={
          isDefaultRetentionInfinite &&
          isDatabaseUsageHigh({ usedBytes, capacityBytes })
        }
        policiesHref={policiesHref}
      />
    </UsageStatGroup>
  );
}

/**
 * {@link UsageOverview} while its figures load: a label, a value and a detail
 * skeleton for each figure, in the figures' layout.
 */
export function UsageOverviewSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading usage"
      css={usageOverviewSkeletonCSS}
    >
      {Array.from({ length: NUM_USAGE_STATS }, (_, statIndex) => (
        <div
          key={statIndex}
          className="usage-overview-skeleton__stat"
          aria-hidden
        >
          <TextSkeleton size="S" width="var(--global-dimension-size-1200)" />
          <TextSkeleton size="XL" width="var(--global-dimension-size-900)" />
          <div className="usage-overview-skeleton__detail">
            <Skeleton height={SPAN_VOLUME_SPARK_CHART_HEIGHT / 2} />
          </div>
        </div>
      ))}
    </div>
  );
}
