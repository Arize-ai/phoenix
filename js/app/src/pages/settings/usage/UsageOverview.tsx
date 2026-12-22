import { css } from "@emotion/react";

import { Skeleton, Text, TextSkeleton } from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";

import { isDatabaseUsageHigh } from "./databaseSize";
import { DatabaseUsage } from "./DatabaseUsage";
import { KeptForeverStat } from "./KeptForeverStat";
import type { SpanVolumeDatum } from "./spanVolume";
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
 * ingested in the period, and the projects that keep their traces forever.
 */
export function UsageOverview({
  dailySpans,
  numSpans,
  numDays,
  usedBytes,
  capacityBytes,
  numProjectsRetainedForever,
  numProjects,
  isCountingSomeProjects,
  policiesHref,
}: {
  /** One bin per day of the period, in time order. */
  dailySpans: SpanVolumeDatum[];
  numSpans: number;
  /** The number of days in the period. */
  numDays: number;
  usedBytes: number;
  /** The allocated capacity, or null when none is set. */
  capacityBytes: number | null;
  numProjectsRetainedForever: number;
  /** The number of projects counted. */
  numProjects: number;
  /** Whether more projects exist than were counted. */
  isCountingSomeProjects: boolean;
  /** Where to assign retention policies. */
  policiesHref: string;
}) {
  return (
    <UsageStatGroup>
      <DatabaseUsage usedBytes={usedBytes} capacityBytes={capacityBytes} />
      <UsageStat
        label="Spans ingested"
        value={formatIntCompact(numSpans)}
        valueVisual={
          <SpanVolumeSparkChart
            data={dailySpans}
            label={`Spans per day over the last ${numDays} days`}
          />
        }
      >
        <Text size="XS" color="text-700">
          {`Last ${numDays} days, ${formatIntCompact(Math.round(numSpans / numDays))} per day on average`}
        </Text>
      </UsageStat>
      <KeptForeverStat
        numProjectsRetainedForever={numProjectsRetainedForever}
        numProjects={numProjects}
        isCountingSomeProjects={isCountingSomeProjects}
        isDatabaseUsageHigh={isDatabaseUsageHigh({ usedBytes, capacityBytes })}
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
