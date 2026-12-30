import type { LanguageModel } from "ai";

import type { DecisionModel } from "../utils/isDecisionModel";
import type { ObjectMapping } from "./data";
import type { WithTelemetry } from "./otel";
import type { PromptTemplate } from "./templating";

/**
 * A specific AI example that is under evaluation
 */
export interface ExampleRecord<OutputType, InputType> {
  output: OutputType;
  expected?: OutputType;
  input?: InputType;
  [key: string]: unknown;
}

export interface WithLLM {
  /**
   * Either a regular AI SDK {@link LanguageModel}, or an AI SDK
   * {@link DecisionModel} (e.g. `openai.decisionModel("gpt-6-luna")`) which
   * classifies without generating text and therefore cannot produce an
   * explanation. With a decision model, label probabilities are returned in
   * the result's `metadata.probabilities`.
   */
  model: LanguageModel | DecisionModel;
}

// eslint-disable-next-line @typescript-eslint/no-empty-object-type
export interface LLMEvaluationArgs extends WithLLM {}

/**
 * The result of an evaluation
 */
export interface EvaluationResult {
  /**
   * The score of the evaluation.
   * @example 0.95
   */
  score?: number;
  /**
   * The label of the evaluation.
   * @example "correct"
   */
  label?: string;
  /**
   * The explanation of the evaluation.
   * @example "The model correctly identified the sentiment of the text."
   */
  explanation?: string;
  /**
   * Additional information about how the result was produced, e.g. the
   * label probabilities reported by a decision model.
   */
  metadata?: Record<string, unknown>;
}

/**
 * The result of a classification
 */
export interface ClassificationResult {
  label: string;
  explanation?: string;
  metadata?: Record<string, unknown>;
}

/**
 * The choice (e.g. the label and score mapping) of a classification based evaluation
 */
export interface ClassificationChoice {
  label: string;
  score: number;
}

/**
 * A mapping of labels to scores
 */
export type ClassificationChoicesMap = Record<string, number>;

/**
 * Classification choices: a label-to-score map, or a list of labels with no scores.
 */
export type ClassificationChoices =
  | ClassificationChoicesMap
  | readonly string[];

/**
 * One named classification question asked by a criteria classification
 * evaluator. Every criterion is answered in the same backend request and
 * produces one {@link CriterionResult}.
 *
 * @example
 * ```ts
 * const helpfulness: Criterion = {
 *   name: "helpfulness",
 *   instruction: "Does the response resolve the user's request?",
 *   labels: { helpful: "the request is resolved", not_helpful: null },
 *   scoreMap: { helpful: 1, not_helpful: 0 },
 *   optimizationDirection: "MAXIMIZE",
 * };
 * ```
 */
export interface Criterion {
  /**
   * Names the criterion's result, and the question sent to the backend.
   * Must be unique within an evaluator.
   */
  name: string;
  /**
   * The question asked about the input for this criterion. Must be non-empty.
   */
  instruction: string;
  /**
   * The labels the criterion classifies into, each mapped to a description
   * of what it means, or `null` for none. Descriptions are sent to the model.
   */
  labels: Readonly<Record<string, string | null>>;
  /**
   * Maps labels to scores. A label without an entry produces a result with
   * a label and no score; omit the map for label-only classification.
   */
  scoreMap?: Readonly<Partial<Record<string, number>>>;
  /**
   * The direction in which this criterion's score should be optimized.
   * Defaults to the evaluator's `optimizationDirection`. It is set on each
   * {@link CriterionResult}; experiments don't record it in Phoenix.
   */
  optimizationDirection?: OptimizationDirection;
}

/**
 * Why one criterion could not be classified:
 * - `refusal`: the backend declined to answer the question.
 * - `invalid_label`: the backend answered with a label the criterion does not define.
 * - `error`: the backend returned no usable answer for the question.
 */
export type ClassificationFailureKind = "refusal" | "invalid_label" | "error";

/**
 * A criterion the backend could not classify. It does not affect the results
 * of the other criteria in the same request.
 */
export interface ClassificationFailure {
  kind: ClassificationFailureKind;
  /**
   * A human-readable description of the failure.
   */
  reason: string;
}

/**
 * The question a classification backend answers for one criterion: the
 * criterion without its scoring.
 */
export type ClassificationCriterion = Pick<
  Criterion,
  "name" | "instruction" | "labels"
>;

/**
 * What a classification backend returns for one criterion.
 */
export type ClassificationOutcome =
  | {
      name: string;
      status: "classified";
      result: ClassificationResult;
    }
  | {
      name: string;
      status: "failed";
      failure: ClassificationFailure;
      metadata?: Record<string, unknown>;
    };

interface ClassifiedCriterionResult extends EvaluationResult {
  /**
   * The name of the {@link Criterion} this result answers.
   */
  name: string;
  label: string;
  optimizationDirection?: OptimizationDirection;
  failure?: undefined;
}

interface FailedCriterionResult extends EvaluationResult {
  /**
   * The name of the {@link Criterion} this result answers.
   */
  name: string;
  score?: undefined;
  label?: undefined;
  /**
   * The failure's reason.
   */
  explanation: string;
  /**
   * The backend's metadata, plus the failure's kind as `failure_kind`.
   */
  metadata: Record<string, unknown> & {
    failure_kind: ClassificationFailureKind;
  };
  optimizationDirection?: OptimizationDirection;
  /**
   * Why the criterion could not be classified.
   */
  failure: ClassificationFailure;
}

/**
 * One criterion's result. A criterion that could not be classified carries a
 * `failure` and no label or score, so it is never aggregated as a score of 0.
 * Its reason is the explanation and its kind is `metadata.failure_kind`.
 */
export type CriterionResult = ClassifiedCriterionResult | FailedCriterionResult;

/**
 * The arguments for creating a classification-based evaluator
 */
export interface CreateClassifierArgs<
  ChoicesType extends ClassificationChoices = ClassificationChoicesMap,
> extends WithTelemetry {
  /*
   * The model to use for classification / evaluation
   */
  model: LanguageModel | DecisionModel;
  /**
   * The choices to classify the example into.
   * A map attaches a score to each label, e.g. { "correct": 1, "incorrect": 0 }.
   * A list of labels returns the label and no score.
   */
  choices: ChoicesType;
  /**
   * The prompt template to use for classification
   */
  promptTemplate: PromptTemplate;
}

export interface CreateEvaluatorArgs<
  ExampleType extends Record<string, unknown> = Record<string, unknown>,
> extends WithTelemetry {
  /**
   * The name of the metric that the evaluator produces
   * E.x. "correctness"
   */
  name: string;
  /**
   * The kind of the evaluation. Also known as the "kind" of evaluator.
   */
  kind: EvaluationKind;
  /**
   * If present, represents the direction in which you want the metric to be optimized
   * E.x. "MAXIMIZE" means you want the number to be higher.
   */
  optimizationDirection?: OptimizationDirection;
  /**
   * The mapping of the input to evaluate to the shape that the evaluator expects
   */
  inputMapping?: ObjectMapping<ExampleType>;
}

export type CreateLLMEvaluatorArgs<RecordType extends Record<string, unknown>> =
  Omit<CreateEvaluatorArgs<RecordType>, "kind">;

export interface CreateClassificationEvaluatorArgs<
  RecordType extends Record<string, unknown>,
  ChoicesType extends ClassificationChoices = ClassificationChoicesMap,
>
  extends
    CreateClassifierArgs<ChoicesType>,
    CreateLLMEvaluatorArgs<RecordType> {
  /**
   * The prompt template to use for classification
   */
  promptTemplate: PromptTemplate;
}

/**
 * The arguments for creating a criteria classification evaluator: a
 * classification evaluator whose `choices` are a list of criteria, all
 * answered in one backend request with one result per criterion.
 */
export interface CreateCriteriaClassificationEvaluatorArgs<
  RecordType extends Record<string, unknown>,
> extends Omit<CreateClassificationEvaluatorArgs<RecordType>, "choices"> {
  /**
   * The criteria to classify the example against. At least one is required,
   * and names must be unique.
   */
  choices: readonly Criterion[];
}

export type EvaluatorFn<ExampleType extends Record<string, unknown>> = (
  args: ExampleType
) => Promise<EvaluationResult>;

/**
 * The kind of the evaluation
 */
export type EvaluationKind = "LLM" | "CODE" | "DECISION";

/**
 * The direction to optimize the numeric evaluation score
 * E.x. "MAXIMIZE" means that the higher the score, the better the evaluation
 */
export type OptimizationDirection = "MAXIMIZE" | "MINIMIZE" | "NEUTRAL";

/**
 * The description of an evaluator
 */
interface EvaluatorDescription {
  /**
   * The name of the evaluator / the metric that it measures
   */
  name: string;
  /**
   * The kind of the evaluation. Also known as the "kind" of evaluator.
   */
  kind: EvaluationKind;
  /**
   * The direction to optimize the numeric evaluation score
   * E.x. "MAXIMIZE" means that the higher the score, the better the evaluation
   */
  optimizationDirection?: OptimizationDirection;
}

/**
 * The Base Evaluator interface
 * This is the interface that all evaluators must implement
 */
export interface EvaluatorInterface<
  ExampleType extends Record<string, unknown>,
  ResultType = EvaluationResult,
> extends EvaluatorDescription {
  /**
   * The function that evaluates the example
   */
  evaluate: (example: ExampleType) => Promise<ResultType>;
}
