import type { ProjectUsage } from "../projectUsage";
import { rankProjectsBySpans } from "../projectUsage";

function makeProject(name: string, numSpans: number): ProjectUsage {
  return {
    id: name,
    name,
    gradientStartColor: "#000000",
    gradientEndColor: "#ffffff",
    numSpans,
    retentionPolicyName: "Default",
    retentionRuleText: "Infinite",
    isRetainedForever: true,
    oldestTraceStartTime: null,
  };
}

describe("rankProjectsBySpans", () => {
  it("orders projects by spans, then name, with each project's share", () => {
    const ranked = rankProjectsBySpans([
      makeProject("beta", 25),
      makeProject("gamma", 50),
      makeProject("alpha", 25),
      makeProject("idle", 0),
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
      rankProjectsBySpans([makeProject("idle", 0)]).map(({ share }) => share)
    ).toEqual([0]);
  });
});
