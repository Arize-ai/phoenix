import { isRetentionRuleInfinite } from "../retentionPolicyUtils";

describe("isRetentionRuleInfinite", () => {
  it("is true only for a rule of zero days", () => {
    expect(
      isRetentionRuleInfinite({
        __typename: "TraceRetentionRuleMaxDays",
        maxDays: 0,
      })
    ).toBe(true);
    expect(
      isRetentionRuleInfinite({
        __typename: "TraceRetentionRuleMaxDays",
        maxDays: 7,
      })
    ).toBe(false);
    expect(
      isRetentionRuleInfinite({
        __typename: "TraceRetentionRuleMaxCount",
        maxCount: 100,
      })
    ).toBe(false);
  });
});
