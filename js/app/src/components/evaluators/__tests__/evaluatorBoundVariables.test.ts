import { describe, expect, it } from "vitest";

import { dropOtherRecordKindPathMappings } from "@phoenix/components/evaluators/evaluatorBoundVariables";

describe("dropOtherRecordKindPathMappings", () => {
  it("drops paths rooted at the record kind the evaluator no longer runs on", () => {
    expect(
      dropOtherRecordKindPathMappings({
        inputMapping: {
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
        recordKind: "session",
      })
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
      dropOtherRecordKindPathMappings({
        inputMapping: {
          literalMapping: {},
          pathMapping: {
            stale: "metadata.turns[0].input",
            kept: "metadata.attributes",
          },
        },
        recordKind: "span",
      })
    ).toEqual({
      literalMapping: {},
      pathMapping: { kept: "metadata.attributes" },
    });
  });
});
