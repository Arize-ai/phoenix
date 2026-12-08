import { describe, expect, it } from "vitest";

import type { ResourceShareGroup } from "../resourceShare";
import {
  getEvaluationTimeShares,
  getResourceShareRows,
  getResourceShareTitle,
} from "../resourceShare";

type Group = ResourceShareGroup & { id: string };

const group = (id: string, overrides: Partial<Group> = {}): Group => ({
  id,
  evaluatedCount: 0,
  failedCount: 0,
  cost: null,
  evaluationSeconds: null,
  ...overrides,
});

/** Palette slots the charts beside the share chart give their entities. */
const SIBLING_COLOR_INDEX_BY_KEY: Record<string, number> = { a: 0, b: 1 };

function getRows({
  groups,
  metric,
}: {
  groups: Group[];
  metric: Parameters<typeof getResourceShareRows>[0]["metric"];
}) {
  return getResourceShareRows({
    groups,
    metric,
    namedRowCount: 2,
    getEntity: ({ id }) =>
      id === "deleted" ? null : { key: id, name: `${id}-name` },
    getColorIndex: (key) => SIBLING_COLOR_INDEX_BY_KEY[key] ?? null,
    getOtherName: (foldedCount) => `${foldedCount} other`,
  });
}

describe("getResourceShareRows", () => {
  it("names the largest by the metric, whatever their run count, and folds the rest last", () => {
    const groups = [
      group("a", { evaluatedCount: 50, cost: 1 }),
      group("b", { evaluatedCount: 40, cost: 2 }),
      group("c", { evaluatedCount: 1, cost: 4 }),
      group("d", { evaluatedCount: 30, cost: 0.5 }),
      group("deleted", { evaluatedCount: 5, cost: 0.5 }),
    ];
    expect(getRows({ groups, metric: "cost" })).toEqual([
      // Not named beside the chart, so it takes the first free palette slot.
      { key: "c", name: "c-name", colorIndex: 0, value: 4, share: 0.5 },
      { key: "b", name: "b-name", colorIndex: 1, value: 2, share: 0.25 },
      {
        key: "other",
        name: "2 other",
        colorIndex: null,
        value: 2,
        share: 0.25,
      },
    ]);
  });

  it("splits time and evaluations, counting failures as evaluations", () => {
    const groups = [
      group("a", { evaluatedCount: 1, failedCount: 2, evaluationSeconds: 30 }),
      group("b", { evaluatedCount: 1, evaluationSeconds: 90 }),
    ];
    expect(
      getRows({ groups, metric: "time" }).map(({ key, share }) => [key, share])
    ).toEqual([
      ["b", 0.75],
      ["a", 0.25],
    ]);
    expect(
      getRows({ groups, metric: "evaluations" }).map(({ key, value }) => [
        key,
        value,
      ])
    ).toEqual([
      ["a", 3],
      ["b", 1],
    ]);
  });

  it("keeps series that recorded 0 and drops those that recorded nothing", () => {
    const groups = [
      group("a", { cost: 0, evaluatedCount: 1 }),
      group("b", { evaluatedCount: 1 }),
    ];
    expect(getRows({ groups, metric: "cost" })).toEqual([
      { key: "a", name: "a-name", colorIndex: 0, value: 0, share: 0 },
    ]);
  });
});

describe("getEvaluationTimeShares", () => {
  it("gives each evaluator with time recorded its part of the total", () => {
    const shares = getEvaluationTimeShares([
      { projectEvaluator: { id: "a" }, evaluationSeconds: 30 },
      { projectEvaluator: { id: "b" }, evaluationSeconds: 90 },
      { projectEvaluator: { id: "c" }, evaluationSeconds: null },
      { projectEvaluator: null, evaluationSeconds: 80 },
    ]);
    expect(Object.fromEntries(shares)).toEqual({
      a: { seconds: 30, share: 0.15 },
      b: { seconds: 90, share: 0.45 },
    });
  });
});

describe("getResourceShareTitle", () => {
  it("names the metric the bars measure and what each bar is", () => {
    expect(getResourceShareTitle({ metric: "cost", grouping: "project" })).toBe(
      "Cost by project"
    );
    expect(
      getResourceShareTitle({ metric: "time", grouping: "evaluator" })
    ).toBe("Evaluation time by evaluator");
    expect(
      getResourceShareTitle({ metric: "evaluations", grouping: "project" })
    ).toBe("Evaluation count by project");
  });
});
