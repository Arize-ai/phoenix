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

/**
 * The search param that holds the selected usage time range key.
 */
export const USAGE_TIME_RANGE_SEARCH_PARAM = "range";

export function isUsageTimeRangeKey(
  value: unknown
): value is UsageTimeRangeKey {
  return (
    typeof value === "string" && Object.hasOwn(USAGE_TIME_RANGE_NUM_DAYS, value)
  );
}

/**
 * Reads the usage time range key from a search param value, falling back to the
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
 * Computes the time range that usage is reported for, as whole local days
 * ending with today, and the period of the same length before it, which the
 * range is compared with.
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
 * Builds the query variables for daily usage over a time range. The span
 * count series also covers the period before the range, so one request
 * returns the spans of both periods.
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
