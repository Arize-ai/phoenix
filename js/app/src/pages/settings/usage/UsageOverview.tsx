import { css } from "@emotion/react";
import type { ReactNode } from "react";
import { Fragment } from "react";

import { Skeleton, Text, TextSkeleton } from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";
import { storageSizeFormatter } from "@phoenix/utils/storageSizeFormatUtils";

import type { SpanVolumeDatum } from "./spanVolume";
import {
  SPAN_VOLUME_SPARK_CHART_HEIGHT,
  SpanVolumeSparkChart,
} from "./SpanVolumeSparkChart";
import { UsageMeter } from "./UsageMeter";

/**
 * The share of the capacity at which database usage shows as high.
 */
const HIGH_DATABASE_USAGE_RATIO = 0.9;

const overviewCSS = css`
  display: grid;
  grid-template-columns: max-content max-content minmax(0, 1fr);
  align-items: center;
  column-gap: var(--global-dimension-size-300);
  row-gap: var(--global-dimension-size-200);
  padding: var(--global-dimension-size-200);
`;

const visualCSS = css`
  display: flex;
  align-items: center;
  gap: var(--global-dimension-size-150);
  min-width: 0;
  min-height: ${SPAN_VOLUME_SPARK_CHART_HEIGHT}px;
  & > :first-child {
    flex: 1 1 auto;
  }
`;

function UsageOverviewRow({
  label,
  value,
  children,
}: {
  label: string;
  value: ReactNode;
  /** The visualization of the value. */
  children: ReactNode;
}) {
  return (
    <>
      <Text size="S" color="text-700">
        {label}
      </Text>
      <Text size="L" fontFamily="mono">
        {value}
      </Text>
      <div css={visualCSS}>{children}</div>
    </>
  );
}

/**
 * Spans per day and database space at a glance, one aligned row each: a
 * label, the total, and a chart of it.
 */
export function UsageOverview({
  dailySpans,
  numSpans,
  numDays,
  usedBytes,
  capacityBytes,
}: {
  /** One bin per day of the period, in time order. */
  dailySpans: SpanVolumeDatum[];
  numSpans: number;
  numDays: number;
  usedBytes: number;
  /** The allocated capacity, or null when none is set. */
  capacityBytes: number | null;
}) {
  const hasCapacity = capacityBytes != null && capacityBytes > 0;
  return (
    <div css={overviewCSS}>
      <UsageOverviewRow label="Spans" value={formatIntCompact(numSpans)}>
        <SpanVolumeSparkChart
          data={dailySpans}
          label={`Spans per day over the last ${numDays} days`}
        />
      </UsageOverviewRow>
      <UsageOverviewRow
        label="Database"
        value={storageSizeFormatter(usedBytes)}
      >
        {hasCapacity ? (
          <>
            <UsageMeter
              value={usedBytes}
              maxValue={capacityBytes}
              label={`Database space used of ${storageSizeFormatter(capacityBytes)}`}
              highUsageRatio={HIGH_DATABASE_USAGE_RATIO}
            />
            <Text size="XS" color="text-700">
              {storageSizeFormatter(capacityBytes)}
            </Text>
          </>
        ) : (
          <Text size="XS" color="text-700">
            No capacity set
          </Text>
        )}
      </UsageOverviewRow>
    </div>
  );
}

/**
 * {@link UsageOverview} while its figures load, at the loaded size.
 */
export function UsageOverviewSkeleton() {
  return (
    <div css={overviewCSS} role="status" aria-label="Loading usage">
      {["Spans", "Database"].map((label) => (
        <Fragment key={label}>
          <Text size="S" color="text-700">
            {label}
          </Text>
          <TextSkeleton size="L" width="var(--global-dimension-size-900)" />
          <Skeleton height={SPAN_VOLUME_SPARK_CHART_HEIGHT} />
        </Fragment>
      ))}
    </div>
  );
}
