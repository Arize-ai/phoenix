import { format } from "d3-format";

import {
  ONE_HOUR_MS,
  ONE_MINUTE_MS,
  ONE_SECOND_MS,
} from "@phoenix/constants/timeConstants";

type NumberFormatFn = (number: number) => string;
type MaybeNumber = number | null | undefined;
type MaybeNumberFormatFn = (maybeNumber: MaybeNumber) => string;

// d3's format() regex-parses the specifier on every call, so the shared
// specifiers are compiled once at module load.
const commaFormat = format(",");
const siPrefixFormat = format("0.2s");
const threeSignificantSIPrefixFormat = format(".3~s");
const twoDecimalFormat = format("0.2f");
const groupedTwoDecimalFormat = format(",.2f");
const exponentFormat = format(".2e");
const percentDecimalFormat = format(".2f");
const oneDecimalFormat = format(".1f");
const integerFormat = format(".0f");
const fourDecimalFormat = format("0.4f");

/**
 * Formats ints cleanly across different sizes.
 * NB: this may not work for every type of int but can be used when you want to display a int
 * without knowing the range of the int
 * @param float
 * @returns {string} the string representation of the int
 */
export function formatInt(int: number): string {
  const absInt = Math.abs(int);
  if (absInt < 1000000) return commaFormat(int);
  return siPrefixFormat(int).replace("G", "B").replace("k", "K");
}

/**
 * Formats ints in a short format.
 * @param int
 * @returns {string} the string representation of the int
 */
export function formatIntShort(int: number): string {
  const absInt = Math.abs(int);
  // "0.2s" pads small ints with a misleading decimal (3 -> "3.0")
  if (absInt < 1000) return commaFormat(int);
  return siPrefixFormat(int).replace("G", "B").replace("k", "K");
}

/**
 * Formats an int in full with thousands separators (1,234,567).
 */
export function formatIntGrouped(int: number): string {
  return commaFormat(int);
}

/**
 * Formats an int to at most three significant digits with the app's
 * K/M/B suffixes (1.23K, 12.3M, 1.2B), and in full below 1,000.
 */
export function formatIntCompact(int: number): string {
  if (Math.abs(int) < 1000) return commaFormat(int);
  return threeSignificantSIPrefixFormat(int)
    .replace("G", "B")
    .replace("k", "K");
}

/**
 * Formats floats cleanly across different sizes.
 * NB: this may not work for every type of float but can be used when you want to display a float
 * without knowing the range of the float
 * @param float
 * @returns {string} the string representation of the float
 */
export function formatFloat(float: number): string {
  const absValue = Math.abs(float);
  if (absValue === 0.0) return "0.00";
  else if (absValue < 0.01) return exponentFormat(float);
  else if (absValue < 1) {
    // truncate instead of rounding to avoid displaying misleading values for averages
    // and draw attention to outliers (e.g. showing "0.99" instead of "1.00" when the actual value is 0.9999)
    const truncatedFloat = truncate(float, 2);
    return twoDecimalFormat(truncatedFloat);
  } else if (absValue < 1000) return twoDecimalFormat(float);
  return siPrefixFormat(float);
}

export function formatFloatShort(float: number): string {
  const absValue = Math.abs(float);
  if (absValue === 0.0) return "0.00";
  else if (absValue < 0.01) return exponentFormat(float);
  else if (absValue < 1000) return twoDecimalFormat(float);
  return siPrefixFormat(float).replace("G", "B").replace("k", "K");
}

export function formatPercent(float: number): string {
  return percentDecimalFormat(float) + "%";
}

/**
 * Formats a percentage in as few characters as still tell shares apart: one
 * decimal under 10%, whole numbers above, and a floor for traces of a share
 * that would otherwise round to nothing. For the tight "%" column beside a
 * value, where `formatPercent`'s two decimals would crowd the number out.
 * @param float - The percentage, e.g. 84 for 84%
 */
export function formatPercentShort(float: number): string {
  if (float === 0) return "0%";
  if (Math.abs(float) < 0.1) return "<0.1%";
  // Judged after rounding, so 9.96 reads "10%" like 10 does, not "10.0%"
  if (Math.abs(Math.round(float * 10) / 10) < 10) {
    return oneDecimalFormat(float) + "%";
  }
  return integerFormat(float) + "%";
}

/**
 * Formats a number to be displayed cleanly across different sizes.
 * NB: this may not work for every type of number but can be used when you want to display a number
 * without knowing the range of the number
 * @param number
 * @returns {string} the string representation of the number
 */
export function formatNumber(number: number): string {
  if (Number.isInteger(number)) return formatInt(number);
  return formatFloat(number);
}

/**
 * Formats a cost value in dollars.
 * Provides special handling for small and zero costs.
 * @param cost The cost value in dollars
 * @returns {string} The formatted cost string with dollar sign
 */
export function formatCost(cost: number): string {
  if (cost === 0) {
    return "$0";
  }
  if (cost < 0.01) {
    return "<$0.01";
  }
  // Show 2 decimal places for small costs under 100
  if (cost < 100) return `$${twoDecimalFormat(cost)}`;
  if (cost < 10000) return `$${groupedTwoDecimalFormat(cost)}`;
  return `$${siPrefixFormat(cost).replace("G", "B").replace("k", "K")}`;
}

/**
 * Formats a cost in dollars with the precision a breakdown needs: the parts
 * of a cent that `formatCost` rounds away are the whole difference between
 * the token types of one LLM call. Four decimals under a dollar, then as
 * `formatCost`.
 * @param cost The cost value in dollars
 */
export function formatCostPrecise(cost: number): string {
  if (cost === 0) {
    return "$0";
  }
  if (cost < 0.0001) {
    return "<$0.0001";
  }
  // Judged after rounding, so 0.99996 reads "$1.00" like 1 does, not "$1.0000"
  if (Math.round(cost * 10_000) / 10_000 < 1) {
    return `$${fourDecimalFormat(cost)}`;
  }
  return formatCost(cost);
}

/**
 * The most decimals a cost axis tick shows before the axis switches to
 * scientific notation: the four `formatCostPrecise` shows. Past them, leading
 * zeros make up most of the label ("$0.00003").
 */
const MAX_COST_AXIS_TICK_DECIMALS = 4;

/**
 * Creates the tick formatter for a cost axis whose ticks are `step` dollars
 * apart. Every tick gets the decimals the step needs, so neighboring ticks
 * never read the same:
 * - Whole-dollar steps read as `formatIntCompact` ("$250", "$1.25K"), whose
 *   three significant digits keep every round tick exact.
 * - Steps of a cent up to a dollar read as `formatCost` ("$2.50").
 * - Finer steps get the decimals they need, up to four ("$0.0025").
 * - Finer still, ticks switch to scientific notation ("$2.50e-5").
 * @param step The distance between neighboring ticks, in dollars
 */
export function createCostAxisTickFormatter({
  step,
}: {
  step: number;
}): (cost: number) => string {
  const decimalCount = getDecimalCount(step);
  if (decimalCount === 0) {
    return (cost) => `$${formatIntCompact(cost)}`;
  }
  if (decimalCount <= 2) {
    return formatCost;
  }
  const tickFormat =
    decimalCount > MAX_COST_AXIS_TICK_DECIMALS
      ? exponentFormat
      : format(`.${decimalCount}f`);
  return (cost) => (cost === 0 ? "$0" : `$${tickFormat(cost)}`);
}

/**
 * Counts the decimals needed to write a number exactly, e.g. 2 for 0.25 and
 * 3 for 0.025.
 */
function getDecimalCount(value: number): number {
  let decimalCount = 0;
  // Rounding to 12 significant digits absorbs floating point drift, such as
  // the 0.0000024999999999999998 left by subtracting one tick from the next
  while (
    decimalCount < 20 &&
    !Number.isInteger(Number((value * 10 ** decimalCount).toPrecision(12)))
  ) {
    decimalCount++;
  }
  return decimalCount;
}

/**
 * Formats a latency (given in milliseconds) to be displayed across different scales.
 * @param number
 * @returns {string} the string representation of the number
 */
export function formatLatencyMs(number: number): string {
  const hours = Math.floor(number / ONE_HOUR_MS);
  const minutes = Math.floor((number % ONE_HOUR_MS) / ONE_MINUTE_MS);
  const seconds = Math.floor((number % ONE_MINUTE_MS) / ONE_SECOND_MS);
  const milliseconds = Math.floor(number % ONE_SECOND_MS);

  if (hours > 0) {
    return `${hours}h${minutes ? ` ${minutes}m` : ""}${seconds ? ` ${seconds}s` : ""}`;
  }
  if (minutes > 0) {
    return `${minutes}m${seconds ? ` ${seconds}s` : ""}`;
  }
  if (seconds > 0) {
    const tenthSeconds = Math.floor(milliseconds / 100);
    return `${seconds}${tenthSeconds > 0 ? `.${tenthSeconds.toFixed(0)}` : ""}s`;
  }
  return `${milliseconds.toFixed(0)}ms`;
}

/**
 * A factory function to create a formatter for a number that is tolerant of nulls and undefined values
 * @param {Function} formatFn a format function that takes a number and returns a string
 * @returns {string} textual representation of the value
 */
export function createNumberFormatter(
  formatFn: NumberFormatFn
): MaybeNumberFormatFn {
  return (maybeNumber: MaybeNumber) => {
    if (typeof maybeNumber !== "number") return "--";
    return formatFn(maybeNumber);
  };
}

export const intFormatter = createNumberFormatter(formatInt);
export const intShortFormatter = createNumberFormatter(formatIntShort);
export const floatShortFormatter = createNumberFormatter(formatFloatShort);
export const floatFormatter = createNumberFormatter(formatFloat);
export const numberFormatter = createNumberFormatter(formatNumber);
export const percentFormatter = createNumberFormatter(formatPercent);
/** Formats a rate given as a fraction, e.g. `0.125` → `12.50%`. */
export const errorRateFormatter = createNumberFormatter((rate) =>
  formatPercent(rate * 100)
);
export const costFormatter = createNumberFormatter(formatCost);
export const costPreciseFormatter = createNumberFormatter(formatCostPrecise);
export const latencyMsFormatter = createNumberFormatter(formatLatencyMs);

/**
 * Truncates a number to a given precision.
 * e.g. truncate(0.9999, 2) => 0.99
 * @param number
 * @param precision
 * @returns {number} the truncated number
 */
function truncate(number: number, precision: number): number {
  const parts = number.toString().split(".");
  if (parts.length < 2) {
    return number;
  }
  return Number(parts[0] + "." + parts[1].substring(0, precision));
}
