import { addDays, startOfDay } from "date-fns";

import { getUTCOffsetMinutes } from "@phoenix/hooks/useUTCOffsetMinutes";

/**
 * The number of days in each usage time range, today included.
 */
const USAGE_TIME_RANGE_NUM_DAYS = { "7d": 7, "30d": 30, "90d": 90 } as const;

export type UsageTimeRangeKey = keyof typeof USAGE_TIME_RANGE_NUM_DAYS;

export const USAGE_TIME_RANGE_KEYS = Object.keys(
  USAGE_TIME_RANGE_NUM_DAYS
) as UsageTimeRangeKey[];

const DEFAULT_USAGE_TIME_RANGE_KEY: UsageTimeRangeKey = "30d";

export const USAGE_TIME_RANGE_SEARCH_PARAM = "range";

export function isUsageTimeRangeKey(
  value: unknown
): value is UsageTimeRangeKey {
  return (
    typeof value === "string" && Object.hasOwn(USAGE_TIME_RANGE_NUM_DAYS, value)
  );
}

/**
 * Read the usage time range from a search param value, falling back to the
 * default range for a missing or unknown value.
 */
export function parseUsageTimeRangeKey(
  value: string | null
): UsageTimeRangeKey {
  return isUsageTimeRangeKey(value) ? value : DEFAULT_USAGE_TIME_RANGE_KEY;
}

export function getUsageTimeRangeNumDays(key: UsageTimeRangeKey): number {
  return USAGE_TIME_RANGE_NUM_DAYS[key];
}

type UsageTimeRange = {
  start: Date;
  end: Date;
};

export type UsageTimeRanges = {
  /** Whole local days, ending with today. */
  current: UsageTimeRange;
  /** The same number of whole days immediately before `current`. */
  previous: UsageTimeRange;
};

/**
 * The time range usage is reported for, as whole local days ending with
 * today, and the period of the same length before it for comparison.
 * @param params.numDays - the number of days in the range, today included
 * @param params.now - the current time
 */
export function getUsageTimeRanges({
  numDays,
  now = new Date(),
}: {
  numDays: number;
  now?: Date;
}): UsageTimeRanges {
  const end = addDays(startOfDay(now), 1);
  const start = addDays(end, -numDays);
  return {
    current: { start, end },
    previous: { start: addDays(start, -numDays), end: start },
  };
}

/**
 * The query variables for daily usage over a range: the range itself, and a
 * span count series that also covers the period before it so the change can
 * be computed from one series.
 */
export function getUsageQueryVariables({
  timeRanges,
  utcOffsetMinutes = getUTCOffsetMinutes(),
}: {
  timeRanges: UsageTimeRanges;
  utcOffsetMinutes?: number;
}) {
  return {
    timeRange: {
      start: timeRanges.current.start.toISOString(),
      end: timeRanges.current.end.toISOString(),
    },
    spanCountTimeRange: {
      start: timeRanges.previous.start.toISOString(),
      end: timeRanges.current.end.toISOString(),
    },
    timeBinConfig: {
      scale: "DAY",
      utcOffsetMinutes,
    },
  } as const;
}
