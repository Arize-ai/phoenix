import {
  type EvaluatorDraftSource,
  readDecisionEvaluatorDraftSource,
  seedEvaluatorDuplicate,
} from "@phoenix/components/evaluators/evaluatorDuplicate";
import {
  type EvaluatorKindSharedFields,
  switchToDecisionEvaluator,
  switchToLlmEvaluator,
} from "@phoenix/components/evaluators/evaluatorKindSwitch";
import {
  createChoiceOption,
  createDecisionQuestion,
  createDecisionStateDraft,
  createScaleLevel,
} from "@phoenix/components/playground/decisionUtils";
import { getDefaultInvocationConfig } from "@phoenix/components/playground/providerAdapters";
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

const LLM_SOURCE: EvaluatorDraftSource = {
  kind: "LLM",
  fields: FIELDS,
  draft: {
    messages: [{ role: "user", content: "Is this correct?\n{{output}}" }],
    templateFormat: "MUSTACHE",
    outputConfigs: [
      {
        name: "correctness",
        optimizationDirection: "MAXIMIZE",
        values: [
          { label: "correct", score: 1 },
          { label: "incorrect", score: 0 },
        ],
      },
    ],
    includeExplanation: true,
    model: {
      provider: "OPENAI",
      modelName: "gpt-4o",
      customProvider: null,
      invocationParameters: {
        ...getDefaultInvocationConfig("OPENAI"),
        temperature: 0.2,
      },
    },
  },
};

const DECISION_SOURCE: EvaluatorDraftSource = {
  kind: "DECISION",
  fields: FIELDS,
  draft: {
    decisionPrompt: {
      state: createDecisionStateDraft({ text: "{{output}}" }),
      questions: [
        createDecisionQuestion({
          type: "choice",
          name: "correctness",
          instructions: "Is the answer correct?",
          choices: [
            createChoiceOption({ value: "correct" }),
            createChoiceOption({ value: "incorrect" }),
          ],
        }),
        createDecisionQuestion({
          type: "scale",
          name: "confidence",
          instructions: "How sure are you?",
          levels: [
            createScaleLevel({ label: "low" }),
            createScaleLevel({ label: "high" }),
          ],
        }),
      ],
    },
    templateFormat: "MUSTACHE",
    policy: null,
    model: {
      provider: "TYPESAFE",
      modelName: "jev-latest",
      customProvider: null,
    },
  },
};

const DECISION_MODEL = {
  provider: "TYPESAFE" as const,
  modelName: "jev-latest",
  modelType: "DECISION" as const,
};
const LLM_MODEL = {
  provider: "OPENAI" as const,
  modelName: "gpt-4o",
  modelType: "CHAT" as const,
};

describe("seedEvaluatorDuplicate", () => {
  it("starts a duplicate of the same kind from the source as it is", () => {
    expect(
      seedEvaluatorDuplicate({
        source: LLM_SOURCE,
        kind: "LLM",
        model: DECISION_MODEL,
      })
    ).toEqual({ ...LLM_SOURCE, origin: null });
  });

  it("converts an LLM evaluator to a decision on the given model, and restores it exactly when switched back", () => {
    const seed = seedEvaluatorDuplicate({
      source: LLM_SOURCE,
      kind: "DECISION",
      model: DECISION_MODEL,
    });
    if (seed.kind !== "DECISION") {
      throw new Error("the duplicate is a decision evaluator");
    }
    expect(seed.fields).toEqual(FIELDS);
    expect(seed.draft.model).toMatchObject({
      provider: "TYPESAFE",
      modelName: "jev-latest",
    });
    expect(
      seed.draft.decisionPrompt.questions[0].choices.map(({ value }) => value)
    ).toEqual(["correct", "incorrect"]);

    const switchedBack = switchToLlmEvaluator({
      draft: seed.draft,
      fields: seed.fields,
      model: LLM_MODEL,
      origin: seed.origin,
    });
    expect(switchedBack.draft).toEqual(LLM_SOURCE.draft);
  });

  it("converts a decision evaluator to an LLM evaluator, and restores every question when switched back", () => {
    const seed = seedEvaluatorDuplicate({
      source: DECISION_SOURCE,
      kind: "LLM",
      model: LLM_MODEL,
    });
    if (seed.kind !== "LLM") {
      throw new Error("the duplicate is an LLM evaluator");
    }
    expect(seed.draft.model).toMatchObject({
      provider: "OPENAI",
      modelName: "gpt-4o",
    });

    const switchedBack = switchToDecisionEvaluator({
      draft: seed.draft,
      fields: seed.fields,
      model: DECISION_MODEL,
      origin: seed.origin,
    });
    if (switchedBack.kind !== "DECISION") {
      throw new Error("the duplicate is a decision evaluator again");
    }
    expect(
      switchedBack.draft.decisionPrompt.questions.map(({ name }) => name)
    ).toEqual(["correctness", "confidence"]);
  });
});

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
