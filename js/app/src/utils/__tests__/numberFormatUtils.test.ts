import {
  ONE_HOUR_MS,
  ONE_MINUTE_MS,
  ONE_SECOND_MS,
} from "@phoenix/constants/timeConstants";

import {
  createCostAxisTickFormatter,
  errorRateFormatter,
  formatFloat,
  formatInt,
  formatIntCompact,
  formatIntGrouped,
  formatCost,
  formatCostPrecise,
  formatLatencyMs,
  formatPercentShort,
} from "../numberFormatUtils";

describe("formatInt", () => {
  it("formats integers cleanly", () => {
    expect(formatInt(1234234)).toEqual("1.2M");
    expect(formatInt(1230)).toEqual("1,230");
    expect(formatInt(12379)).toEqual("12,379");
    expect(formatInt(-12379)).toEqual("−12,379");
    expect(formatInt(123)).toEqual("123");
  });
});

describe("formatIntGrouped", () => {
  it("formats integers in full with separators", () => {
    expect(formatIntGrouped(1234567)).toEqual("1,234,567");
    expect(formatIntGrouped(12)).toEqual("12");
  });
});

describe("formatIntCompact", () => {
  it("abbreviates to three significant digits with app suffixes", () => {
    expect(formatIntCompact(42)).toEqual("42");
    expect(formatIntCompact(999)).toEqual("999");
    expect(formatIntCompact(1000)).toEqual("1K");
    expect(formatIntCompact(1234)).toEqual("1.23K");
    expect(formatIntCompact(12345678)).toEqual("12.3M");
    expect(formatIntCompact(1_200_000_000)).toEqual("1.2B");
  });
});

describe("formatFloat", () => {
  it("formats floats cleanly", () => {
    expect(formatFloat(0)).toEqual("0.00");
    expect(formatFloat(0.0000001)).toEqual("1.00e-7");
    expect(formatFloat(0.01)).toEqual("0.01");
    expect(formatFloat(0.1)).toEqual("0.10");
    expect(formatFloat(1234234.2)).toEqual("1.2M");
    expect(formatFloat(1230.8)).toEqual("1.2k");
    expect(formatFloat(123)).toEqual("123.00");
    expect(formatFloat(123.23)).toEqual("123.23");
    expect(formatFloat(12.23)).toEqual("12.23");
  });

  it("should truncate for values between 0.01 and 1", () => {
    expect(formatFloat(0.5555)).toEqual("0.55");
    expect(formatFloat(0.1111)).toEqual("0.11");
    expect(formatFloat(0.9999)).toEqual("0.99");
  });
});

describe("formatLatencyMs", () => {
  it("formats latency in milliseconds", () => {
    expect(formatLatencyMs(0)).toEqual("0ms");
    expect(formatLatencyMs(11)).toEqual("11ms");
    expect(formatLatencyMs(ONE_SECOND_MS)).toEqual("1s");
    expect(formatLatencyMs(ONE_SECOND_MS + 100)).toEqual("1.1s");
    expect(formatLatencyMs(ONE_MINUTE_MS)).toEqual("1m");
    expect(formatLatencyMs(ONE_HOUR_MS)).toEqual("1h");
    expect(formatLatencyMs(ONE_HOUR_MS + ONE_MINUTE_MS)).toEqual("1h 1m");
    expect(formatLatencyMs(2 * ONE_HOUR_MS + ONE_SECOND_MS)).toEqual("2h 1s");
    expect(
      formatLatencyMs(ONE_HOUR_MS + 15 * ONE_MINUTE_MS + 27 * ONE_SECOND_MS)
    ).toEqual("1h 15m 27s");
  });
});

describe("formatPercentShort", () => {
  it("spends decimals only where they tell shares apart", () => {
    expect(formatPercentShort(0)).toEqual("0%");
    expect(formatPercentShort(0.04)).toEqual("<0.1%");
    expect(formatPercentShort(2.56)).toEqual("2.6%");
    expect(formatPercentShort(9.94)).toEqual("9.9%");
    // Rounds up past the one-decimal range and is shown like 10 is
    expect(formatPercentShort(9.99)).toEqual("10%");
    expect(formatPercentShort(23.4)).toEqual("23%");
    expect(formatPercentShort(100)).toEqual("100%");
  });
});

describe("formatCost", () => {
  it("rounds to cents below ten thousand dollars", () => {
    expect(formatCost(0)).toEqual("$0");
    expect(formatCost(0.004)).toEqual("<$0.01");
    expect(formatCost(42.5)).toEqual("$42.50");
    expect(formatCost(99.999)).toEqual("$100.00");
    expect(formatCost(308.71602198)).toEqual("$308.72");
    expect(formatCost(1234.56789)).toEqual("$1,234.57");
    expect(formatCost(2500)).toEqual("$2,500.00");
  });

  it("abbreviates from ten thousand dollars", () => {
    expect(formatCost(12345.678)).toEqual("$12K");
    expect(formatCost(1234234.2)).toEqual("$1.2M");
  });
});

describe("formatCostPrecise", () => {
  it("keeps the parts of a cent under a dollar", () => {
    expect(formatCostPrecise(0)).toEqual("$0");
    expect(formatCostPrecise(0.00004)).toEqual("<$0.0001");
    expect(formatCostPrecise(0.0539)).toEqual("$0.0539");
    expect(formatCostPrecise(0.5)).toEqual("$0.5000");
    // Rounds up to a dollar and is shown like a dollar is
    expect(formatCostPrecise(0.99996)).toEqual("$1.00");
    expect(formatCostPrecise(27.09)).toEqual("$27.09");
  });
});

describe("createCostAxisTickFormatter", () => {
  const formatTicks = ({ step, ticks }: { step: number; ticks: number[] }) =>
    ticks.map(createCostAxisTickFormatter({ step }));

  it("reads like formatCost when the step is a cent up to a dollar", () => {
    expect(formatTicks({ step: 0.25, ticks: [0, 0.25, 1.5] })).toEqual([
      "$0",
      "$0.25",
      "$1.50",
    ]);
  });

  it("drops the cents from whole-dollar steps", () => {
    expect(formatTicks({ step: 1, ticks: [0, 1, 2] })).toEqual([
      "$0",
      "$1",
      "$2",
    ]);
  });

  it("abbreviates whole-dollar steps from a thousand dollars, keeping a third significant digit", () => {
    expect(formatTicks({ step: 250, ticks: [750, 1000, 1250] })).toEqual([
      "$750",
      "$1K",
      "$1.25K",
    ]);
    expect(formatTicks({ step: 2500, ticks: [10000, 12500] })).toEqual([
      "$10K",
      "$12.5K",
    ]);
  });

  it("gives every tick the decimals a sub-cent step needs, up to four", () => {
    expect(formatTicks({ step: 0.005, ticks: [0, 0.015, 0.02] })).toEqual([
      "$0",
      "$0.015",
      "$0.020",
    ]);
    expect(formatTicks({ step: 0.0005, ticks: [0.0005, 0.002] })).toEqual([
      "$0.0005",
      "$0.0020",
    ]);
  });

  it("switches to scientific notation past four decimals", () => {
    expect(formatTicks({ step: 0.00025, ticks: [0, 0.00025] })).toEqual([
      "$0",
      "$2.50e-4",
    ]);
    expect(formatTicks({ step: 0.00001, ticks: [0.00003] })).toEqual([
      "$3.00e-5",
    ]);
  });

  it("reads a step left with floating point drift by its intended value", () => {
    // 0.0000075 - 0.000005 is 0.0000024999999999999998
    expect(
      formatTicks({ step: 0.0000075 - 0.000005, ticks: [0.0000075] })
    ).toEqual(["$7.50e-6"]);
    // 0.3 - 0.1 is 0.19999999999999998
    expect(formatTicks({ step: 0.3 - 0.1, ticks: [0.2] })).toEqual(["$0.20"]);
  });
});

describe("errorRateFormatter", () => {
  it("formats a fraction as a percentage and tolerates missing values", () => {
    expect(errorRateFormatter(0.125)).toEqual("12.50%");
    expect(errorRateFormatter(0)).toEqual("0.00%");
    expect(errorRateFormatter(null)).toEqual("--");
  });
});
