import { canRetentionRuleDeleteTraces } from "../canRetentionRuleDeleteTraces";

const NOW = new Date("2026-12-21T00:00:00Z");
const TEN_DAYS_AGO = new Date("2026-12-11T00:00:00Z");

describe("canRetentionRuleDeleteTraces", () => {
  it("is false for a project without traces", () => {
    expect(
      canRetentionRuleDeleteTraces({
        rule: { __typename: "TraceRetentionRuleMaxDays", maxDays: 7 },
        oldestTraceStartTime: null,
        now: NOW,
      })
    ).toBe(false);
  });

  it("is false for a rule that keeps every trace", () => {
    expect(
      canRetentionRuleDeleteTraces({
        rule: { __typename: "TraceRetentionRuleMaxDays", maxDays: 0 },
        oldestTraceStartTime: TEN_DAYS_AGO,
        now: NOW,
      })
    ).toBe(false);
  });

  it("compares the oldest trace with a rule of days", () => {
    expect(
      canRetentionRuleDeleteTraces({
        rule: { __typename: "TraceRetentionRuleMaxDays", maxDays: 7 },
        oldestTraceStartTime: TEN_DAYS_AGO,
        now: NOW,
      })
    ).toBe(true);
    expect(
      canRetentionRuleDeleteTraces({
        rule: { __typename: "TraceRetentionRuleMaxDays", maxDays: 30 },
        oldestTraceStartTime: TEN_DAYS_AGO,
        now: NOW,
      })
    ).toBe(false);
  });

  it("is true for a rule that limits the trace count", () => {
    expect(
      canRetentionRuleDeleteTraces({
        rule: { __typename: "TraceRetentionRuleMaxCount", maxCount: 100 },
        oldestTraceStartTime: TEN_DAYS_AGO,
        now: NOW,
      })
    ).toBe(true);
    expect(
      canRetentionRuleDeleteTraces({
        rule: {
          __typename: "TraceRetentionRuleMaxDaysOrCount",
          maxDays: 30,
          maxCount: 100,
        },
        oldestTraceStartTime: TEN_DAYS_AGO,
        now: NOW,
      })
    ).toBe(true);
  });
});
