import { DEFAULT_SPAN_FILTER_CONDITION } from "@phoenix/pages/project/spanFilterRootScopeConstants";

import {
  dropOtherRecordKindPathMappings,
  dropPathsShadowedByLiterals,
  formatMissingBindingMessage,
  getDefaultProjectEvaluatorFilterCondition,
  getUnboundRequiredVariables,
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

describe("dropOtherRecordKindPathMappings", () => {
  it("drops paths rooted at the record kind the evaluator no longer runs on", () => {
    expect(
      dropOtherRecordKindPathMappings(
        {
          literalMapping: { rubric: "helpfulness" },
          pathMapping: {
            whole: "metadata.attributes",
            nested: "metadata.attributes.llm.model_name",
            bracketed: "metadata.attributes['a.b']",
            scalar: "metadata.latency_ms",
            similarPrefix: "metadata.attributesX.name",
            shared: "metadata.start_time",
            kept: "metadata.turns[0].input",
            slot: "metadata.first_input",
          },
        },
        "session"
      )
    ).toEqual({
      literalMapping: { rubric: "helpfulness" },
      pathMapping: {
        similarPrefix: "metadata.attributesX.name",
        shared: "metadata.start_time",
        kept: "metadata.turns[0].input",
        slot: "metadata.first_input",
      },
    });
  });

  it("drops session-rooted paths when the evaluator moves to spans", () => {
    expect(
      dropOtherRecordKindPathMappings(
        {
          literalMapping: {},
          pathMapping: {
            stale: "metadata.turns[0].input",
            kept: "metadata.attributes",
          },
        },
        "span"
      )
    ).toEqual({
      literalMapping: {},
      pathMapping: { kept: "metadata.attributes" },
    });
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

describe("getUnboundRequiredVariables", () => {
  const unmapped = { pathMapping: {}, literalMapping: {} };

  it("names a required variable with no path and no field of its name", () => {
    // A gallery template's `{{context}}` reads nothing until it is mapped;
    // `input` and `output` read the fields of the same name.
    expect(
      getUnboundRequiredVariables({
        variables: ["input", "context", "output"],
        inputMapping: unmapped,
      })
    ).toEqual(["context"]);
  });

  it("clears a variable once it has a path or text", () => {
    expect(
      getUnboundRequiredVariables({
        variables: ["context", "tool_call"],
        inputMapping: {
          pathMapping: { context: "metadata.attributes.retrieval" },
          literalMapping: { tool_call: "" },
        },
      })
    ).toEqual([]);
  });

  it("leaves out a parameter the evaluator can run without", () => {
    expect(
      getUnboundRequiredVariables({
        variables: ["output", "threshold"],
        requiredVariables: ["output"],
        inputMapping: unmapped,
      })
    ).toEqual([]);
  });
});

describe("formatMissingBindingMessage", () => {
  it("names the path an authored mapping reads", () => {
    expect(
      formatMissingBindingMessage(
        {
          variable: "tool_call",
          path: "attributes.llm.tool_calls",
          status: "missing",
          source: "path",
        },
        "trace"
      )
    ).toBe(
      "attributes.llm.tool_calls does not exist on this trace, so evaluation fails"
    );
  });

  it("names the variable when it binds from the top of the context", () => {
    expect(
      formatMissingBindingMessage(
        {
          variable: "tool_call",
          path: "tool_call",
          status: "missing",
          source: "context",
        },
        "span"
      )
    ).toBe("tool_call does not exist on this span, so evaluation fails");
  });
});

describe("dropPathsShadowedByLiterals", () => {
  it("drops only the paths a literal overrides", () => {
    expect(
      dropPathsShadowedByLiterals({
        pathMapping: { context: "metadata.name", input: "metadata.attributes" },
        literalMapping: { context: "pinned" },
      })
    ).toEqual({
      pathMapping: { input: "metadata.attributes" },
      literalMapping: { context: "pinned" },
    });
  });
});
