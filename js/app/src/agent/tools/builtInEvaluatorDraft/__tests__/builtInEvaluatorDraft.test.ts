import {
  applyBuiltInEvaluatorDraftOperations,
  type BuiltInEvaluatorDraftSnapshot,
  editBuiltInEvaluatorDraftInputSchema,
  getBuiltInEvaluatorInputs,
} from "@phoenix/agent/tools/builtInEvaluatorDraft";

const SNAPSHOT: BuiltInEvaluatorDraftSnapshot = {
  mode: "update",
  builtInEvaluator: "contains",
  name: "contains",
  description: "",
  inputs: ["text", "words", "case_sensitive"],
  requiredInputs: ["text", "words"],
  inputMapping: { pathMapping: { text: "output" }, literalMapping: {} },
  outputConfigs: [],
};

function parseOperations(operations: unknown[]) {
  return editBuiltInEvaluatorDraftInputSchema.parse({ operations }).operations;
}

describe("applyBuiltInEvaluatorDraftOperations", () => {
  it("applies a name and a mapping that includes an option", () => {
    const result = applyBuiltInEvaluatorDraftOperations({
      snapshot: SNAPSHOT,
      operations: parseOperations([
        { type: "set_name", name: "mentions-refund" },
        {
          type: "set_input_mapping",
          input_mapping: {
            path_mapping: { text: "output.answer" },
            literal_mapping: { words: "refund", case_sensitive: false },
          },
        },
      ]),
    });
    expect(result).toEqual({
      ok: true,
      draft: {
        ...SNAPSHOT,
        name: "mentions-refund",
        inputMapping: {
          pathMapping: { text: "output.answer" },
          literalMapping: { words: "refund", case_sensitive: false },
        },
      },
    });
  });

  it("refuses the whole edit when it maps an input the built-in does not take", () => {
    const result = applyBuiltInEvaluatorDraftOperations({
      snapshot: SNAPSHOT,
      operations: parseOperations([
        { type: "set_name", name: "renamed" },
        {
          type: "set_input_mapping",
          inputMapping: { pathMapping: { text: "output", pattern: "input" } },
        },
      ]),
    });
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain("Nothing was changed");
    expect(result.error).toContain("not pattern");
  });
});

describe("getBuiltInEvaluatorInputs", () => {
  it("reads inputs that declare no type, as json_distance's do", () => {
    expect(
      getBuiltInEvaluatorInputs({
        type: "object",
        properties: {
          expected: { description: "The expected JSON structure" },
          actual: { description: "The actual JSON structure to compare" },
          parse_strings: { type: "boolean" },
        },
        required: ["expected", "actual"],
      })
    ).toEqual({
      inputs: ["expected", "actual", "parse_strings"],
      requiredInputs: ["expected", "actual"],
    });
  });
});
