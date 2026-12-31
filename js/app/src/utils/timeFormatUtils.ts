import { formatRelative } from "date-fns/formatRelative";

import {
  ONE_DAY_MS,
  ONE_HOUR_MS,
  ONE_MINUTE_MS,
} from "@phoenix/constants/timeConstants";

import { toLocalISOWithOffset } from "./timeUtils";

/**
 * Creates a time formatter from a pattern
 * NB: this is intentionally made strict to Date for safety
 * @param pattern - The pattern to use for the formatter
 * @returns A time formatter
 */
export type TimeFormatter = (date: Date) => string;

/**
 * A time range formatter
 */
export type TimeRangeFormatter = (timeRange: OpenTimeRange) => string;

/**
 * A relative time formatter, e.g. "today at 11:31 AM"
 */
export type RelativeTimeFormatter = (params: {
  /** The moment to describe relative to the base date */
  date: Date;
  /** The moment the label is relative to. Defaults to the current time. */
  baseDate?: Date;
}) => string;

/**
 * A short relative formatter: a clock time within a day, otherwise hours or days
 */
export type RelativeShortFormatter = (params: {
  /** Unix timestamp in milliseconds. Returns an empty string when 0. */
  timestamp: number;
  /** The moment the label is relative to, in epoch milliseconds. Defaults to the current time. */
  now?: number;
}) => string;

/**
 * Options for displaying time in a specific locale and timezone
 */
export type TimeDisplayOptions = {
  /**
   * The locale to use for the formatter
   */
  locale: string;
  /**
   * The timezone to use for the formatter
   */
  timeZone: string;
};
/**
 * Creates a time formatter from a locale and options
 * @param locale - The locale to use for the formatter
 * @param options - The options to use for the formatter
 * @returns A time formatter
 */
export function createTimeFormatter(
  locale: string,
  options: Intl.DateTimeFormatOptions
): TimeFormatter {
  const formatter = new Intl.DateTimeFormat(locale, {
    ...options,
  });
  return (date: Date) => {
    return formatter.format(date);
  };
}

/**
 * Creates a full time formatter
 * @param displayOptions - The display options to use for the formatter
 * @returns A full time formatter
 */
export function createFullTimeFormatter(
  displayOptions: TimeDisplayOptions
): TimeFormatter {
  const { locale, timeZone } = displayOptions;
  return createTimeFormatter(locale, {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: true,
    timeZone,
  });
}

/**
 * Creates a time-of-day formatter with seconds, for placing one moment
 * against another within a trace. Carries no date: the surface that shows
 * it says the day.
 * @param displayOptions - The display options to use for the formatter
 * @returns A time-of-day formatter
 */
export function createTimeOfDayFormatter(
  displayOptions: TimeDisplayOptions
): TimeFormatter {
  const { locale, timeZone } = displayOptions;
  return createTimeFormatter(locale, {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: true,
    timeZone,
  });
}

/**
 * Creates a short time formatter
 * @param displayOptions - The display options to use for the formatter
 * @returns A short time formatter
 */
export function createShortTimeFormatter(
  displayOptions: TimeDisplayOptions
): TimeFormatter {
  const { locale, timeZone } = displayOptions;
  return createTimeFormatter(locale, {
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
    timeZone,
  });
}

/**
 * Creates a short date time formatter (date + time without seconds)
 * @param displayOptions - The display options to use for the formatter
 * @returns A short date time formatter
 */
export function createShortDateTimeFormatter(
  displayOptions: TimeDisplayOptions
): TimeFormatter {
  const { locale, timeZone } = displayOptions;
  return createTimeFormatter(locale, {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
    timeZone,
  });
}

/**
 * Creates a date formatter with an abbreviated month and no time, e.g. "Jan 1, 2099"
 * @param displayOptions - The display options to use for the formatter
 * @returns A date formatter
 */
export function createDateFormatter(
  displayOptions: TimeDisplayOptions
): TimeFormatter {
  const { locale, timeZone } = displayOptions;
  return createTimeFormatter(locale, {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone,
  });
}

/**
 * Creates a date-only formatter (e.g. "Aug 25, 2026")
 * @param displayOptions - The display options to use for the formatter
 * @returns A short date formatter
 */
export function createShortDateFormatter(
  displayOptions: TimeDisplayOptions
): TimeFormatter {
  const { locale, timeZone } = displayOptions;
  return createTimeFormatter(locale, {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone,
  });
}

/**
 * Creates a time range formatter
 * @param displayOptions - The display options to use for the formatter
 * @returns A time range formatter
 */
export function createTimeRangeFormatter(
  displayOptions: TimeDisplayOptions
): TimeRangeFormatter {
  const dateTimeFormatter = createShortDateTimeFormatter(displayOptions);
  return (timeRange: OpenTimeRange) => {
    if (timeRange.start && timeRange.end) {
      return `${dateTimeFormatter(timeRange.start)} - ${dateTimeFormatter(timeRange.end)}`;
    } else if (timeRange.start) {
      return `From ${dateTimeFormatter(timeRange.start)}`;
    } else if (timeRange.end) {
      return `Until ${dateTimeFormatter(timeRange.end)}`;
    } else {
      return "All Time";
    }
  };
}

/**
 * A function that returns the offset string for a given timezone
 * @param params - The parameters to use for the formatter
 * @returns The offset string
 */
export function getTimeZoneShortName(
  params: TimeDisplayOptions
): string | undefined {
  const { timeZone, locale } = params;
  return Intl.DateTimeFormat(locale, {
    timeZoneName: "short",
    timeZone,
  })
    .formatToParts()
    .find((i) => i.type === "timeZoneName")?.value;
}

/**
 * Projects a moment onto the wall clock of `timeZone`, returned as a Date whose
 * local getters read that wall clock. Lets formatters that only understand the
 * runtime timezone (e.g. date-fns `formatRelative`) render in another timezone.
 */
function getWallClockDate({
  date,
  timeZone,
}: {
  date: Date;
  timeZone: string;
}): Date {
  const localIso = toLocalISOWithOffset(date, timeZone);
  return new Date(localIso.slice(0, 19));
}

/**
 * Creates a relative time formatter ("today at …", "yesterday at …") that
 * resolves both the day bucket and the time of day in the display timezone.
 * @param displayOptions - The display options to use for the formatter
 * @returns A relative time formatter
 */
export function createRelativeTimeFormatter(
  displayOptions: TimeDisplayOptions
): RelativeTimeFormatter {
  const { timeZone } = displayOptions;
  return ({ date, baseDate = new Date() }) =>
    formatRelative(
      getWallClockDate({ date, timeZone }),
      getWallClockDate({ date: baseDate, timeZone })
    );
}

/**
 * Formats a Unix timestamp as a compact, human-readable age string.
 *
 * Rules:
 * - Within 6 hours: locale-formatted time in the display timezone, e.g. "1:23 PM"
 * - Between 6 and 24 hours: whole hours, e.g. "8h"
 * - Beyond 24 hours: whole days, e.g. "1d", "45d"
 *
 * @param displayOptions - The display options to use for the formatter
 * @returns A short relative formatter
 */
export function createRelativeShortFormatter(
  displayOptions: TimeDisplayOptions
): RelativeShortFormatter {
  const { locale, timeZone } = displayOptions;
  const formatTime = createTimeFormatter(locale, {
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  });
  return ({ timestamp, now = Date.now() }) => {
    if (timestamp === 0) return "";

    const diffMs = now - timestamp;

    if (diffMs < 6 * ONE_HOUR_MS) {
      return formatTime(new Date(timestamp));
    }

    if (diffMs < ONE_DAY_MS) {
      return `${Math.floor(diffMs / ONE_HOUR_MS)}h`;
    }

    return `${Math.floor(diffMs / ONE_DAY_MS)}d`;
  };
}

/** A duration in its largest whole unit: "<1m", "12m", "3h", "2d". */
function formatDurationShort(milliseconds: number): string {
  const duration = Math.max(0, milliseconds);
  if (duration >= ONE_DAY_MS) {
    return `${Math.floor(duration / ONE_DAY_MS)}d`;
  }
  if (duration >= ONE_HOUR_MS) {
    return `${Math.floor(duration / ONE_HOUR_MS)}h`;
  }
  if (duration >= ONE_MINUTE_MS) {
    return `${Math.floor(duration / ONE_MINUTE_MS)}m`;
  }
  return "<1m";
}

/**
 * Time elapsed since `since`, in its largest whole unit.
 * @param params.since - ISO timestamp the elapsed time starts from
 * @param params.now - reference time in epoch milliseconds; defaults to the current time
 */
export function formatElapsedShort({
  since,
  now = Date.now(),
}: {
  since: string;
  now?: number;
}): string {
  return formatDurationShort(now - new Date(since).getTime());
}

export function getLocaleDateFormatPattern(locale: string) {
  const formatParts = new Intl.DateTimeFormat(locale, {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).formatToParts(new Date());

  const pattern = formatParts
    .map((part) => {
      switch (part.type) {
        case "day":
          return "dd";
        case "month":
          return "mm";
        case "year":
          return "yyyy";
        case "literal":
          return part.value;
        default:
          return "";
      }
    })
    .join("");

  return pattern;
}
