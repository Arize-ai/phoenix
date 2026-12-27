import {
  type DecisionChoiceScoreValue,
  type DecisionScoringConfigValue,
  getQuestionScoringSettings,
} from "@phoenix/components/evaluators/decision/decisionPolicyUtils";
import {
  createChoiceOption,
  createDecisionQuestion,
  createDecisionStateDraft,
} from "@phoenix/components/playground/decisionUtils";
import type {
  ChatMessage,
  DecisionPromptDraft,
  DecisionQuestionDraft,
} from "@phoenix/store/playground";
import type {
  ClassificationEvaluatorAnnotationConfig,
  EvaluatorOptimizationDirection,
} from "@phoenix/types";
import { assertUnreachable } from "@phoenix/typeUtils";

/**
 * The instructions of a question converted from an LLM evaluator. The prompt
 * already asks the question, so the decision model only has to pick a label.
 */
export const CONVERTED_QUESTION_INSTRUCTIONS =
  "Select the single best label for the input.";

/** The message parts of a chat message, without the store's id. */
export type EvaluatorChatMessage = Pick<ChatMessage, "role" | "content">;

const DEFAULT_QUESTION_NAME = "label";

/**
 * A name a decision question can use: every provider accepts letters,
 * digits, `_` and `-`, up to 64 characters.
 */
function toDecisionQuestionName(name: string): string {
  const questionName = name
    .trim()
    .replace(/[^A-Za-z0-9_-]+/g, "_")
    .slice(0, 64);
  return questionName || DEFAULT_QUESTION_NAME;
}

function isCategoricalOutputConfig(
  outputConfig: object
): outputConfig is ClassificationEvaluatorAnnotationConfig {
  return "values" in outputConfig;
}

/**
 * Converts an LLM evaluator's prompt and annotation into a decision: the
 * prompt's messages become the state, and its categorical annotation a
 * choice question with the same name, labels and scores, so the decision
 * evaluator records the same annotation.
 */
export function convertLlmEvaluatorToDecision({
  messages,
  outputConfigs,
  evaluatorName,
}: {
  messages: readonly EvaluatorChatMessage[];
  outputConfigs: readonly object[];
  /** Names the question when the evaluator has no categorical annotation. */
  evaluatorName: string;
}): {
  decisionPrompt: DecisionPromptDraft;
  policy: DecisionScoringConfigValue;
} {
  const stateText = messages
    .map((message) => message.content?.trim() ?? "")
    .filter(Boolean)
    .join("\n\n");
  const outputConfig = outputConfigs.find(isCategoricalOutputConfig);
  if (!outputConfig) {
    const question = createDecisionQuestion({
      type: "choice",
      name: toDecisionQuestionName(evaluatorName),
      instructions: CONVERTED_QUESTION_INSTRUCTIONS,
    });
    return {
      decisionPrompt: {
        state: createDecisionStateDraft({ text: stateText }),
        questions: [question],
      },
      policy: { questions: [] },
    };
  }
  const questionName = toDecisionQuestionName(outputConfig.name);
  const scores: DecisionChoiceScoreValue[] = outputConfig.values.flatMap(
    ({ label, score }) => (score == null ? [] : [{ choice: label, score }])
  );
  return {
    decisionPrompt: {
      state: createDecisionStateDraft({ text: stateText }),
      questions: [
        createDecisionQuestion({
          type: "choice",
          name: questionName,
          instructions: CONVERTED_QUESTION_INSTRUCTIONS,
          choices: outputConfig.values.map(({ label }) =>
            createChoiceOption({ value: label })
          ),
        }),
      ],
    },
    policy: {
      questions: [
        {
          choice: {
            name: questionName,
            scores,
            optimizationDirection: outputConfig.optimizationDirection,
          },
        },
      ],
    },
  };
}

/** The question's instructions and criteria, as lines of an LLM prompt. */
function describeQuestion(question: DecisionQuestionDraft): string[] {
  const instructions = question.instructions.trim();
  const lines =
    instructions && instructions !== CONVERTED_QUESTION_INSTRUCTIONS
      ? [instructions]
      : [];
  switch (question.type) {
    case "choice":
      return [
        ...lines,
        ...question.choices.flatMap((option) =>
          option.description.trim()
            ? [`- ${option.value.trim()}: ${option.description.trim()}`]
            : []
        ),
      ];
    case "scale":
      return [
        ...lines,
        ...question.levels.flatMap((level) =>
          level.description.trim()
            ? [`- ${level.label.trim()}: ${level.description.trim()}`]
            : []
        ),
      ];
    case "predicate": {
      const { trueDescription, falseDescription } = question.predicate;
      return [
        ...lines,
        ...(trueDescription.trim()
          ? [`- true: ${trueDescription.trim()}`]
          : []),
        ...(falseDescription.trim()
          ? [`- false: ${falseDescription.trim()}`]
          : []),
      ];
    }
    default:
      return assertUnreachable(question.type);
  }
}

function getQuestionLabels(question: DecisionQuestionDraft): string[] {
  switch (question.type) {
    case "choice":
      return question.choices.map(({ value }) => value.trim());
    case "scale":
      return question.levels.map(({ label }) => label.trim());
    case "predicate":
      return ["true", "false"];
    default:
      return assertUnreachable(question.type);
  }
}

/**
 * The score each label records: a choice's configured score, a scale level's
 * index (a decision scores the expected level on 0..levels-1), and 1 or 0 for
 * true or false.
 */
function getQuestionLabelScores({
  question,
  policy,
}: {
  question: DecisionQuestionDraft;
  policy: DecisionScoringConfigValue | null;
}): Map<string, number> {
  switch (question.type) {
    case "choice": {
      const scoring = policy?.questions.find(
        (questionScoring) =>
          "choice" in questionScoring &&
          questionScoring.choice.name === question.name
      );
      return new Map(
        (scoring && "choice" in scoring ? scoring.choice.scores : []).map(
          ({ choice, score }) => [choice, score]
        )
      );
    }
    case "scale":
      return new Map(
        question.levels.map(({ label }, index) => [label.trim(), index])
      );
    case "predicate":
      return new Map([
        ["true", 1],
        ["false", 0],
      ]);
    default:
      return assertUnreachable(question.type);
  }
}

function getQuestionOptimizationDirection({
  question,
  policy,
}: {
  question: DecisionQuestionDraft;
  policy: DecisionScoringConfigValue | null;
}): EvaluatorOptimizationDirection {
  const settings = (policy?.questions ?? [])
    .map(getQuestionScoringSettings)
    .find(({ name }) => name === question.name);
  return settings?.optimizationDirection ?? "NONE";
}

/**
 * Converts a decision into an LLM evaluator's prompt and annotation. LLM
 * evaluators record one annotation, so only the first question carries over:
 * the state becomes the user message, followed by the question's own
 * instructions and criteria, and its answers become the annotation's labels
 * and scores.
 */
export function convertDecisionEvaluatorToLlm({
  decisionPrompt,
  policy,
  evaluatorName,
}: {
  decisionPrompt: DecisionPromptDraft;
  policy: DecisionScoringConfigValue | null;
  /** Names the annotation when the decision has no question. */
  evaluatorName: string;
}): {
  messages: EvaluatorChatMessage[];
  outputConfigs: ClassificationEvaluatorAnnotationConfig[];
} {
  const { state, questions } = decisionPrompt;
  const stateText = state.mode === "json" ? state.json : state.text;
  const question = questions[0];
  if (!question) {
    return {
      messages: [{ role: "user", content: stateText }],
      outputConfigs: [
        {
          name: evaluatorName,
          optimizationDirection: "NONE",
          values: [],
        },
      ],
    };
  }
  const questionLines = describeQuestion(question);
  const labelScores = getQuestionLabelScores({ question, policy });
  return {
    messages: [
      {
        role: "user",
        content: [stateText.trim(), questionLines.join("\n")]
          .filter(Boolean)
          .join("\n\n"),
      },
    ],
    outputConfigs: [
      {
        name: question.name.trim(),
        optimizationDirection: getQuestionOptimizationDirection({
          question,
          policy,
        }),
        values: getQuestionLabels(question).map((label) => {
          const score = labelScores.get(label);
          return score == null ? { label } : { label, score };
        }),
      },
    ],
  };
}

/**
 * A key for a decision's content, equal for drafts that would save the same
 * definition, so a draft left unchanged since a conversion can be told apart
 * from an edited one.
 */
export function getDecisionContentKey({
  decisionPrompt,
  policy,
  templateFormat,
}: {
  decisionPrompt: DecisionPromptDraft;
  policy: DecisionScoringConfigValue | null;
  templateFormat: string;
}): string {
  return JSON.stringify({
    state: decisionPrompt.state,
    questions: decisionPrompt.questions.map(
      ({ id: _id, choices, levels, ...question }) => ({
        ...question,
        choices: choices.map(({ id: _choiceId, ...choice }) => choice),
        levels: levels.map(({ id: _levelId, ...level }) => level),
      })
    ),
    policy,
    templateFormat,
  });
}

/** Like {@link getDecisionContentKey}, for an LLM evaluator's content. */
export function getLlmContentKey({
  messages,
  outputConfigs,
  templateFormat,
}: {
  messages: readonly EvaluatorChatMessage[];
  outputConfigs: readonly object[];
  templateFormat: string;
}): string {
  return JSON.stringify({
    messages: messages.map(({ role, content }) => ({ role, content })),
    outputConfigs,
    templateFormat,
  });
}
