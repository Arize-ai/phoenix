import type { LanguageModel } from "ai";

import { formatTemplate, getTemplateVariables } from "../template";
import type {
  ClassificationCriterion,
  ClassificationOutcome,
  CreateCriteriaClassificationEvaluatorArgs,
  Criterion,
  CriterionResult,
  OptimizationDirection,
  PromptTemplate,
  WithPromptTemplate,
} from "../types";
import type { ObjectMapping } from "../types/data";
import type { DecisionModel } from "../utils/isDecisionModel";
import { remapObject } from "../utils/objectMappingUtils";
import { generateClassifications } from "./generateClassifications";
import { LLMEvaluator } from "./LLMEvaluator";

/**
 * An LLM evaluator that classifies an example against several criteria in one
 * backend request, producing one {@link CriterionResult} per criterion in the
 * order the criteria were given.
 *
 * Create one with `createClassificationEvaluator` by passing a list of
 * criteria as `choices`.
 */
export class CriteriaClassificationEvaluator<
  RecordType extends Record<string, unknown>,
>
  extends LLMEvaluator<RecordType, CriterionResult[]>
  implements WithPromptTemplate
{
  readonly promptTemplate: PromptTemplate;
  /**
   * The model to use for classification
   */
  readonly model: LanguageModel | DecisionModel;
  /**
   * The criteria every example is classified against
   */
  readonly choices: readonly Criterion[];
  private readonly classificationCriteria: readonly [
    ClassificationCriterion,
    ...ClassificationCriterion[],
  ];

  constructor(args: CreateCriteriaClassificationEvaluatorArgs<RecordType>) {
    super(args);
    this.promptTemplate = args.promptTemplate;
    this.model = args.model;
    this.choices = args.choices;
    this.classificationCriteria = toClassificationCriteria(args.choices);
  }

  async evaluate(example: RecordType): Promise<CriterionResult[]> {
    const variables = this.inputMapping
      ? remapObject<RecordType>(example, this.inputMapping)
      : example;
    const outcomes = await generateClassifications({
      model: this.model,
      criteria: this.classificationCriteria,
      prompt: formatTemplate({
        template: this.promptTemplate,
        variables,
      }),
      telemetry: this.telemetry,
    });
    const criteriaByName = new Map(
      this.choices.map((criterion) => [criterion.name, criterion])
    );
    return outcomes.map((outcome) => {
      const criterion = criteriaByName.get(outcome.name);
      if (criterion === undefined) {
        throw new Error(
          `Received an outcome for unknown criterion '${outcome.name}'.`
        );
      }
      return toCriterionResult({
        criterion,
        outcome,
        defaultOptimizationDirection: this.optimizationDirection,
      });
    });
  }

  /**
   * List out the prompt template variables needed to perform evaluation
   */
  get promptTemplateVariables(): string[] {
    return getTemplateVariables({ template: this.promptTemplate });
  }

  /**
   * Binds the input mapping to the evaluator. It makes a copy of the evaluator and returns it.
   */
  bindInputMapping(
    inputMapping: ObjectMapping<RecordType>
  ): CriteriaClassificationEvaluator<RecordType> {
    return new CriteriaClassificationEvaluator({
      name: this.name,
      model: this.model,
      promptTemplate: this.promptTemplate,
      choices: this.choices,
      optimizationDirection: this.optimizationDirection,
      telemetry: this.telemetry,
      inputMapping,
    });
  }
}

/**
 * Validate the criteria an evaluator is created with and strip their scoring,
 * leaving the questions the backend answers.
 */
function toClassificationCriteria(
  criteria: readonly Criterion[]
): readonly [ClassificationCriterion, ...ClassificationCriterion[]] {
  const seenNames = new Set<string>();
  for (const criterion of criteria) {
    if (!criterion.name) {
      throw new Error("Each criterion must have a non-empty name.");
    }
    if (seenNames.has(criterion.name)) {
      throw new Error(
        `Criterion names must be unique; '${criterion.name}' appears more than once.`
      );
    }
    seenNames.add(criterion.name);
    if (!criterion.instruction) {
      throw new Error(
        `Criterion '${criterion.name}' must have a non-empty instruction.`
      );
    }
    if (Object.keys(criterion.labels).length === 0) {
      throw new Error(
        `Criterion '${criterion.name}' must define at least one label.`
      );
    }
    const unknownScoredLabels = Object.keys(criterion.scoreMap ?? {}).filter(
      (label) => !(label in criterion.labels)
    );
    if (unknownScoredLabels.length > 0) {
      throw new Error(
        `Criterion '${criterion.name}' scoreMap has labels that are not in its labels: ${unknownScoredLabels.join(", ")}.`
      );
    }
  }
  const [firstCriterion, ...otherCriteria] = criteria.map(
    ({ name, instruction, labels }): ClassificationCriterion => ({
      name,
      instruction,
      labels,
    })
  );
  if (firstCriterion === undefined) {
    throw new Error("At least one criterion must be provided.");
  }
  return [firstCriterion, ...otherCriteria];
}

/**
 * Score a backend outcome with its criterion. A failure has no label or
 * score, its reason as the explanation, and its kind as `failure_kind` in the
 * metadata, as phoenix-evals for Python records it.
 *
 * @param params.criterion - the criterion the outcome answers
 * @param params.outcome - the backend's outcome for the criterion
 * @param params.defaultOptimizationDirection - the evaluator's direction, used
 * when the criterion doesn't set one
 */
function toCriterionResult({
  criterion,
  outcome,
  defaultOptimizationDirection,
}: {
  criterion: Criterion;
  outcome: ClassificationOutcome;
  defaultOptimizationDirection: OptimizationDirection | undefined;
}): CriterionResult {
  const optimizationDirection =
    criterion.optimizationDirection ?? defaultOptimizationDirection;
  if (outcome.status === "failed") {
    return {
      name: criterion.name,
      explanation: outcome.failure.reason,
      metadata: { ...outcome.metadata, failure_kind: outcome.failure.kind },
      optimizationDirection,
      failure: outcome.failure,
    };
  }
  const { label, explanation, metadata } = outcome.result;
  return {
    name: criterion.name,
    label,
    score: criterion.scoreMap?.[label],
    explanation,
    metadata,
    optimizationDirection,
  };
}
