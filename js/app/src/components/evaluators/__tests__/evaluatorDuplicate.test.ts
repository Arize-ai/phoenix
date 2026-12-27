import { readDecisionEvaluatorDraftSource } from "@phoenix/components/evaluators/evaluatorDuplicate";
import type { EvaluatorKindSharedFields } from "@phoenix/components/evaluators/evaluatorKindSwitch";
import { DEFAULT_DECISION_MODEL_PROVIDER } from "@phoenix/constants/generativeConstants";

const FIELDS: EvaluatorKindSharedFields = {
  globalName: "correctness_copy",
  description: "Whether the answer is correct.",
  inputMapping: {
    pathMapping: { output: "attributes.output.value" },
    literalMapping: {},
  },
  inputDescriptions: { output: "The answer." },
};

describe("readDecisionEvaluatorDraftSource", () => {
  const decisionVersion = {
    decision: { id: "decision-1", name: "correctness", versionId: "v1" },
    version: {
      templateFormat: "MUSTACHE" as const,
      state: { kind: "text" as const, text: "{{output}}" },
      questions: [
        {
          kind: "predicate" as const,
          name: "correct",
          instructions: "Is the answer correct?",
          criteria: { true: "", false: "" },
        },
      ],
    },
    modelProvider: "TYPESAFE",
    modelName: "jev-latest",
    customProvider: null,
  };

  it("reads the saved version's state and questions, and its scoring", () => {
    const source = readDecisionEvaluatorDraftSource({
      fields: FIELDS,
      decisionVersion,
      scoringConfig: {
        questions: [
          {
            __typename: "DecisionPredicateScoring",
            name: "correct",
            optimizationDirection: "MAXIMIZE",
            threshold: 0.7,
          },
        ],
      },
    });
    if (source.kind !== "DECISION") {
      throw new Error("the source is a decision evaluator");
    }
    expect(source.draft.decisionPrompt.state.text).toBe("{{output}}");
    expect(source.draft.decisionPrompt.questions).toMatchObject([
      { type: "predicate", name: "correct" },
    ]);
    expect(source.draft.policy?.questions).toEqual([
      {
        predicate: {
          name: "correct",
          threshold: 0.7,
          optimizationDirection: "MAXIMIZE",
        },
      },
    ]);
    expect(source.draft.model).toEqual({
      provider: "TYPESAFE",
      modelName: "jev-latest",
      customProvider: null,
    });
  });

  it("runs on the default decision provider when the saved one is unknown", () => {
    const source = readDecisionEvaluatorDraftSource({
      fields: FIELDS,
      decisionVersion: { ...decisionVersion, modelProvider: "RETIRED" },
      scoringConfig: { questions: [] },
    });
    expect(source.draft.model.provider).toBe(DEFAULT_DECISION_MODEL_PROVIDER);
  });
});
