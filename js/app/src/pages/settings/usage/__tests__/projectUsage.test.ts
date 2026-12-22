import type { ProjectUsage } from "../projectUsage";
import { isProjectRetainedForever, rankProjectsBySpans } from "../projectUsage";

function makeProject({
  name,
  numSpans,
}: {
  name: string;
  numSpans: number;
}): ProjectUsage {
  return {
    id: name,
    name,
    gradientStartColor: "#000000",
    gradientEndColor: "#ffffff",
    numSpans,
    retentionPolicyId: "policy-default",
    retentionPolicyName: "Default",
    retentionRuleText: "Infinite",
    isRetainedForever: true,
    oldestTraceStartTime: null,
  };
}

describe("rankProjectsBySpans", () => {
  it("orders projects by spans, then name, with each project's share", () => {
    const ranked = rankProjectsBySpans([
      makeProject({ name: "beta", numSpans: 25 }),
      makeProject({ name: "gamma", numSpans: 50 }),
      makeProject({ name: "alpha", numSpans: 25 }),
      makeProject({ name: "idle", numSpans: 0 }),
    ]);

    expect(ranked.map(({ name, share }) => [name, share])).toEqual([
      ["gamma", 0.5],
      ["alpha", 0.25],
      ["beta", 0.25],
      ["idle", 0],
    ]);
  });

  it("gives every project no share when there are no spans", () => {
    expect(
      rankProjectsBySpans([makeProject({ name: "idle", numSpans: 0 })]).map(
        ({ share }) => share
      )
    ).toEqual([0]);
  });
});

describe("isProjectRetainedForever", () => {
  const infiniteRule = {
    __typename: "TraceRetentionRuleMaxDays",
    maxDays: 0,
  } as const;

  it("is true only on the default policy with no limit", () => {
    expect(
      isProjectRetainedForever({ policyName: "Default", rule: infiniteRule })
    ).toBe(true);
    expect(
      isProjectRetainedForever({
        policyName: "Default",
        rule: { __typename: "TraceRetentionRuleMaxDays", maxDays: 30 },
      })
    ).toBe(false);
    expect(
      isProjectRetainedForever({ policyName: "Archive", rule: infiniteRule })
    ).toBe(false);
  });
});
