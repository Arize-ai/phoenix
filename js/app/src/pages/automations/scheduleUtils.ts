import { CronExpressionParser } from "cron-parser";
import cronstrue from "cronstrue";

import { assertUnreachable } from "@phoenix/typeUtils";

/**
 * How often an automation runs. Every frequency but CUSTOM is a preset the
 * schedule field edits with plain controls; CUSTOM is a raw cron expression.
 */
export type ScheduleFrequency =
  | "HOURLY"
  | "DAILY"
  | "WEEKDAYS"
  | "WEEKLY"
  | "CUSTOM";

export type Schedule = {
  frequency: ScheduleFrequency;
  /** Time of day as HH:mm. Unused by HOURLY and CUSTOM. */
  time: string;
  /** Cron day of week, 0 (Sunday) to 6. Used by WEEKLY. */
  dayOfWeek: number;
  /** The raw expression. Used by CUSTOM. */
  cronExpression: string;
};

export const DAYS_OF_WEEK = [
  "Sunday",
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
] as const;

export const DEFAULT_SCHEDULE: Schedule = {
  frequency: "WEEKDAYS",
  time: "09:00",
  dayOfWeek: 1,
  cronExpression: "0 9 * * 1-5",
};

const TIME_PATTERN = /^([01]\d|2[0-3]):([0-5]\d)$/;

function parseTime(time: string): { hour: number; minute: number } | null {
  const match = TIME_PATTERN.exec(time);
  if (!match) {
    return null;
  }
  return { hour: Number(match[1]), minute: Number(match[2]) };
}

function formatTime({ hour, minute }: { hour: number; minute: number }) {
  return `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
}

/** The five-field cron expression a schedule stands for. */
export function toCronExpression(schedule: Schedule): string {
  if (schedule.frequency === "CUSTOM") {
    return schedule.cronExpression.trim();
  }
  if (schedule.frequency === "HOURLY") {
    return "0 * * * *";
  }
  const { hour, minute } = parseTime(schedule.time) ?? { hour: 9, minute: 0 };
  switch (schedule.frequency) {
    case "DAILY":
      return `${minute} ${hour} * * *`;
    case "WEEKDAYS":
      return `${minute} ${hour} * * 1-5`;
    case "WEEKLY":
      return `${minute} ${hour} * * ${schedule.dayOfWeek}`;
    default:
      return assertUnreachable(schedule.frequency);
  }
}

/**
 * The schedule a cron expression stands for: one of the presets when the
 * expression has a preset's shape, otherwise CUSTOM carrying the expression.
 */
export function toSchedule(cronExpression: string): Schedule {
  const trimmedExpression = cronExpression.trim();
  const custom: Schedule = {
    ...DEFAULT_SCHEDULE,
    frequency: "CUSTOM",
    cronExpression: trimmedExpression,
  };
  const fields = trimmedExpression.split(/\s+/);
  if (fields.length !== 5) {
    return custom;
  }
  const [minuteField, hourField, dayOfMonthField, monthField, dayOfWeekField] =
    fields;
  if (dayOfMonthField !== "*" || monthField !== "*") {
    return custom;
  }
  if (minuteField === "0" && hourField === "*" && dayOfWeekField === "*") {
    return { ...custom, frequency: "HOURLY" };
  }
  if (!/^\d+$/.test(minuteField) || !/^\d+$/.test(hourField)) {
    return custom;
  }
  const time = formatTime({
    hour: Number(hourField),
    minute: Number(minuteField),
  });
  if (!parseTime(time)) {
    return custom;
  }
  if (dayOfWeekField === "*") {
    return { ...custom, frequency: "DAILY", time };
  }
  if (dayOfWeekField === "1-5") {
    return { ...custom, frequency: "WEEKDAYS", time };
  }
  if (/^[0-7]$/.test(dayOfWeekField)) {
    return {
      ...custom,
      frequency: "WEEKLY",
      time,
      dayOfWeek: Number(dayOfWeekField) % 7,
    };
  }
  return custom;
}

/**
 * Why a cron expression cannot be scheduled, or null when it can.
 */
export function getCronExpressionError(cronExpression: string): string | null {
  const trimmedExpression = cronExpression.trim();
  if (trimmedExpression.split(/\s+/).length !== 5) {
    return "Enter five fields: minute, hour, day of month, month, day of week";
  }
  try {
    CronExpressionParser.parse(trimmedExpression);
    return null;
  } catch (error) {
    return error instanceof Error ? error.message : "Invalid cron expression";
  }
}

/**
 * A schedule in words, such as "At 09:00 AM, Monday through Friday".
 * Falls back to the expression itself when it cannot be described.
 */
export function describeCronExpression(cronExpression: string): string {
  try {
    return cronstrue.toString(cronExpression, {
      verbose: false,
      throwExceptionOnParseError: true,
    });
  } catch {
    return cronExpression;
  }
}

/**
 * When a schedule next fires, or null when the expression or time zone is
 * invalid.
 * @param params - schedule parameters
 * @param params.cronExpression - five-field cron expression
 * @param params.timeZone - IANA time zone the expression is evaluated in
 * @param params.now - reference "now"; defaults to the current time
 */
export function getNextRunDate({
  cronExpression,
  timeZone,
  now = new Date(),
}: {
  cronExpression: string;
  timeZone: string;
  now?: Date;
}): Date | null {
  try {
    return CronExpressionParser.parse(cronExpression, {
      tz: timeZone,
      currentDate: now,
    })
      .next()
      .toDate();
  } catch {
    return null;
  }
}

/** A time zone name for display: "America/Los_Angeles" reads "Los Angeles". */
export function formatTimeZoneCity(timeZone: string): string {
  const city = timeZone.split("/").at(-1) ?? timeZone;
  return city.replaceAll("_", " ");
}
