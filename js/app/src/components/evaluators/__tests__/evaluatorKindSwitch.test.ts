import {
  convertDecisionEvaluatorToLlm,
  convertLlmEvaluatorToDecision,
  CONVERTED_QUESTION_INSTRUCTIONS,
} from "@phoenix/components/evaluators/evaluatorKindConversion";
import {
  type EvaluatorKindSharedFields,
  type LlmEvaluatorDraftSnapshot,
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

const FIELDS: EvaluatorKindSharedFields = {
  globalName: "correctness",
  description: "Whether the answer is correct.",
  inputMapping: {
    pathMapping: { input: "attributes.input" },
    literalMapping: {},
  },
  inputDescriptions: { input: "The question." },
};

const LLM_DRAFT: LlmEvaluatorDraftSnapshot = {
  messages: [
    {
      role: "user",
      content: "Is this answer correct?\n{{input}}\n{{output}}",
    },
  ],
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
  includeExplanation: false,
  model: {
    provider: "OPENAI",
    modelName: "gpt-4o",
    customProvider: null,
    invocationParameters: {
      ...getDefaultInvocationConfig("OPENAI"),
      temperature: 0.2,
    },
  },
};

const DECISION_MODEL = {
  provider: "TYPESAFE" as const,
  modelName: "jev-latest",
  modelType: "DECISION" as const,
};

describe("convertLlmEvaluatorToDecision", () => {
  it("asks the prompt's annotation as a choice question with the same labels and scores", () => {
    const { decisionPrompt, policy } = convertLlmEvaluatorToDecision({
      messages: [
        { role: "system", content: "You grade answers." },
        { role: "user", content: "{{input}}\n{{output}}" },
      ],
      outputConfigs: LLM_DRAFT.outputConfigs,
      evaluatorName: "correctness",
    });
    expect(decisionPrompt.state.text).toBe(
      "You grade answers.\n\n{{input}}\n{{output}}"
    );
    expect(decisionPrompt.questions).toHaveLength(1);
    const [question] = decisionPrompt.questions;
    expect(question).toMatchObject({
      type: "choice",
      name: "correctness",
      instructions: CONVERTED_QUESTION_INSTRUCTIONS,
    });
    expect(question.choices.map(({ value }) => value)).toEqual([
      "correct",
      "incorrect",
    ]);
    expect(policy).toEqual({
      questions: [
        {
          choice: {
            name: "correctness",
            scores: [
              { choice: "correct", score: 1 },
              { choice: "incorrect", score: 0 },
            ],
            optimizationDirection: "MAXIMIZE",
          },
        },
      ],
    });
  });

  it("scores nothing for labels that carry no score", () => {
    const { policy } = convertLlmEvaluatorToDecision({
      messages: LLM_DRAFT.messages,
      outputConfigs: [
        {
          name: "language",
          optimizationDirection: "NONE",
          values: [{ label: "english" }, { label: "french" }],
        },
      ],
      evaluatorName: "language",
    });
    expect(policy.questions).toEqual([
      {
        choice: { name: "language", scores: [], optimizationDirection: "NONE" },
      },
    ]);
  });

  it("names the question with characters every decision provider accepts", () => {
    const { decisionPrompt } = convertLlmEvaluatorToDecision({
      messages: LLM_DRAFT.messages,
      outputConfigs: [
        { ...LLM_DRAFT.outputConfigs[0], name: "is it correct?" },
      ],
      evaluatorName: "correctness",
    });
    expect(decisionPrompt.questions[0].name).toBe("is_it_correct_");
  });
});

describe("convertDecisionEvaluatorToLlm", () => {
  it("keeps the state, instructions and choice descriptions in the prompt, and the scores in the annotation", () => {
    const { messages, outputConfigs } = convertDecisionEvaluatorToLlm({
      decisionPrompt: {
        state: createDecisionStateDraft({ text: "{{output}}" }),
        questions: [
          createDecisionQuestion({
            type: "choice",
            name: "tone",
            instructions: "What is the tone of the response?",
            choices: [
              createChoiceOption({ value: "friendly", description: "Warm" }),
              createChoiceOption({ value: "rude" }),
            ],
          }),
        ],
      },
      policy: {
        questions: [
          {
            choice: {
              name: "tone",
              scores: [{ choice: "friendly", score: 1 }],
              optimizationDirection: "MAXIMIZE",
            },
          },
        ],
      },
      evaluatorName: "tone",
    });
    expect(messages).toEqual([
      {
        role: "user",
        content:
          "{{output}}\n\nWhat is the tone of the response?\n- friendly: Warm",
      },
    ]);
    expect(outputConfigs).toEqual([
      {
        name: "tone",
        optimizationDirection: "MAXIMIZE",
        values: [{ label: "friendly", score: 1 }, { label: "rude" }],
      },
    ]);
  });

  it("records a yes / no question as true or false, and a scale as its levels", () => {
    const predicate = convertDecisionEvaluatorToLlm({
      decisionPrompt: {
        state: createDecisionStateDraft({ text: "{{output}}" }),
        questions: [
          createDecisionQuestion({
            type: "predicate",
            name: "relevant",
            instructions: "Is it relevant?",
          }),
        ],
      },
      policy: null,
      evaluatorName: "relevant",
    });
    expect(predicate.outputConfigs[0].values).toEqual([
      { label: "true", score: 1 },
      { label: "false", score: 0 },
    ]);
    const scale = convertDecisionEvaluatorToLlm({
      decisionPrompt: {
        state: createDecisionStateDraft({ text: "{{output}}" }),
        questions: [
          createDecisionQuestion({
            type: "scale",
            name: "quality",
            instructions: "How good is it?",
            levels: [
              createScaleLevel({ label: "poor" }),
              createScaleLevel({ label: "good" }),
            ],
          }),
        ],
      },
      policy: null,
      evaluatorName: "quality",
    });
    expect(scale.outputConfigs[0].values).toEqual([
      { label: "poor", score: 0 },
      { label: "good", score: 1 },
    ]);
  });
});

describe("switching an evaluator between LLM and decision", () => {
  it("restores the original prompt and model when switched back without edits", () => {
    const toDecision = switchToDecisionEvaluator({
      draft: LLM_DRAFT,
      fields: FIELDS,
      model: DECISION_MODEL,
      origin: null,
    });
    if (toDecision.kind !== "DECISION") throw new Error("expected a decision");
    expect(toDecision.fields).toEqual(FIELDS);
    expect(toDecision.draft.model).toEqual({
      provider: "TYPESAFE",
      modelName: "jev-latest",
      customProvider: null,
    });
    const backToLlm = switchToLlmEvaluator({
      draft: toDecision.draft,
      fields: FIELDS,
      model: { provider: "OPENAI", modelName: "gpt-4o", modelType: "CHAT" },
      origin: toDecision.origin,
    });
    expect(backToLlm.draft).toEqual(LLM_DRAFT);
  });

  it("converts the edited decision when it changed after the switch", () => {
    const toDecision = switchToDecisionEvaluator({
      draft: LLM_DRAFT,
      fields: FIELDS,
      model: DECISION_MODEL,
      origin: null,
    });
    if (toDecision.kind !== "DECISION") throw new Error("expected a decision");
    const editedDraft = {
      ...toDecision.draft,
      decisionPrompt: {
        ...toDecision.draft.decisionPrompt,
        state: createDecisionStateDraft({ text: "Edited {{output}}" }),
      },
    };
    const backToLlm = switchToLlmEvaluator({
      draft: editedDraft,
      fields: FIELDS,
      model: { provider: "ANTHROPIC", modelName: "claude", modelType: "CHAT" },
      origin: toDecision.origin,
    });
    if (backToLlm.kind !== "LLM") throw new Error("expected an LLM");
    expect(backToLlm.draft.messages).toEqual([
      { role: "user", content: "Edited {{output}}" },
    ]);
    expect(backToLlm.draft.outputConfigs).toEqual(LLM_DRAFT.outputConfigs);
    expect(backToLlm.draft.model).toMatchObject({
      provider: "ANTHROPIC",
      modelName: "claude",
    });
  });
});
