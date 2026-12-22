import { ONE_DAY_MS } from "@phoenix/constants/timeConstants";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";

type SpanCountDatum = {
  readonly timestamp: string;
  readonly totalCount: number | null;
};

export type SpanVolumeDatum = {
  /** The start of the bin, in epoch milliseconds. */
  timestamp: number;
  numSpans: number;
};

/**
 * The middle of a daily bin. The bins share one UTC offset, so across a
 * daylight saving change a bin starts an hour before local midnight, on the
 * day before the one it reports. The middle of the bin is always on that day.
 */
export function getSpanVolumeBinMidpoint(binStartTimestamp: number): Date {
  return new Date(binStartTimestamp + ONE_DAY_MS / 2);
}

type SpanVolumeSummary = {
  /** One bin per day of the current period, in time order. */
  dailySpans: SpanVolumeDatum[];
  numSpans: number;
  numSpansBefore: number;
};

/**
 * Split a span count series that covers the previous and current periods
 * into the current period's daily counts and the totals of both periods.
 * @param params.data - the span count series, in any order
 * @param params.currentStart - the start of the current period
 */
export function summarizeSpanVolume({
  data,
  currentStart,
}: {
  data: readonly SpanCountDatum[];
  currentStart: Date;
}): SpanVolumeSummary {
  const currentStartTime = currentStart.getTime();
  const points = data
    .map((datum) => ({
      timestamp: new Date(datum.timestamp).getTime(),
      numSpans: datum.totalCount ?? 0,
    }))
    .sort((left, right) => left.timestamp - right.timestamp);
  // The bins share one UTC offset, but local midnight at `currentStart` can be
  // an hour off from it across a daylight saving change, so a bin belongs to
  // the period that holds its midpoint.
  const isInCurrentPeriod = (point: SpanVolumeDatum) =>
    getSpanVolumeBinMidpoint(point.timestamp).getTime() >= currentStartTime;
  const dailySpans = points.filter(isInCurrentPeriod);
  const numSpans = sumSpans(dailySpans);
  const numSpansBefore = sumSpans(
    points.filter((point) => !isInCurrentPeriod(point))
  );
  return { dailySpans, numSpans, numSpansBefore };
}

function sumSpans(points: readonly SpanVolumeDatum[]): number {
  return points.reduce((total, point) => total + point.numSpans, 0);
}

/**
 * Describe how a period's span count compares with the period before it,
 * e.g. "up from 1.9M the 30 days before".
 */
export function getSpanVolumeChangeText({
  numSpans,
  numSpansBefore,
  numDays,
}: {
  numSpans: number;
  numSpansBefore: number;
  numDays: number;
}): string {
  const period = `the ${numDays} days before`;
  if (numSpansBefore === 0) {
    return `none ${period}`;
  }
  const formattedBefore = formatIntCompact(numSpansBefore);
  if (numSpans > numSpansBefore) {
    return `up from ${formattedBefore} ${period}`;
  }
  if (numSpans < numSpansBefore) {
    return `down from ${formattedBefore} ${period}`;
  }
  return `the same as ${period}`;
}
