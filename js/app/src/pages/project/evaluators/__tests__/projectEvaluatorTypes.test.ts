import { DEFAULT_SPAN_FILTER_CONDITION } from "@phoenix/pages/project/spanFilterRootScopeConstants";

import {
  getDefaultProjectEvaluatorFilterCondition,
  isSameInputMapping,
  PROJECT_EVALUATOR_TARGETS,
  toProjectEvaluatorSamplingFraction,
  type ProjectEvaluatorTarget,
  withProjectEvaluatorTarget,
} from "../projectEvaluatorTypes";

const EXPECTED_DEFAULT_FILTER_BY_TARGET = {
  SPAN: DEFAULT_SPAN_FILTER_CONDITION,
  SESSION: "",
  TRACE: "",
} as const satisfies Record<ProjectEvaluatorTarget, string>;

describe("getDefaultProjectEvaluatorFilterCondition", () => {
  it.each(PROJECT_EVALUATOR_TARGETS)(
    "returns the creation default for %s evaluators",
    (targetType) => {
      expect(getDefaultProjectEvaluatorFilterCondition(targetType)).toBe(
        EXPECTED_DEFAULT_FILTER_BY_TARGET[targetType]
      );
    }
  );
});

describe("withProjectEvaluatorTarget", () => {
  it.each(PROJECT_EVALUATOR_TARGETS)(
    "changes the target to %s, resets its filter, and preserves other settings",
    (targetType) => {
      expect(
        withProjectEvaluatorTarget({
          scope: {
            targetType: "SESSION",
            filterCondition: "custom filter",
            samplingRate: 0.25,
            evaluationDelaySeconds: 90,
            tracingEnabled: false,
          },
          targetType,
        })
      ).toEqual({
        targetType,
        filterCondition: EXPECTED_DEFAULT_FILTER_BY_TARGET[targetType],
        samplingRate: 0.25,
        evaluationDelaySeconds: 90,
        tracingEnabled: false,
      });
    }
  );
});

describe("toProjectEvaluatorSamplingFraction", () => {
  it.each([
    [-10, 0],
    [0, 0],
    [50, 0.5],
    [100, 1],
    [150, 1],
  ])("clamps %s percent to %s", (percent, expected) => {
    expect(toProjectEvaluatorSamplingFraction(percent)).toBe(expected);
  });
});

describe("isSameInputMapping", () => {
  it("reads the store's copy of a stored mapping as unchanged", () => {
    // The store merges a loaded mapping onto defaults that list `literalMapping`
    // first, so its copy of an untouched mapping serializes differently from the
    // value that was loaded. Comparing the two as strings reported an edit on a
    // form nobody touched, which wrote an empty mapping over a stored `null`.
    const loaded = { pathMapping: {}, literalMapping: {} };
    const storeCopy = { literalMapping: {}, pathMapping: {} };
    expect(JSON.stringify(loaded)).not.toEqual(JSON.stringify(storeCopy));
    expect(isSameInputMapping(storeCopy, loaded)).toBe(true);

    expect(
      isSameInputMapping(
        {
          literalMapping: {},
          pathMapping: { output: "metadata.attributes" },
        },
        loaded
      )
    ).toBe(false);
  });
});
