import type { LanguageModel } from "ai";

import { EvaluatorBase } from "../core/EvaluatorBase";
import type {
  CreateLLMEvaluatorArgs,
  EvaluationKind,
  EvaluationResult,
} from "../types";
import type { DecisionModel } from "../utils/isDecisionModel";
import { isDecisionModel } from "../utils/isDecisionModel";

/**
 * Base class for llm evaluation metrics / scores
 */
export abstract class LLMEvaluator<
  RecordType extends Record<string, unknown>,
  ResultType = EvaluationResult,
> extends EvaluatorBase<RecordType, ResultType> {
  constructor({
    ...args
  }: CreateLLMEvaluatorArgs<RecordType> & {
    model?: LanguageModel | DecisionModel;
  }) {
    const kind: EvaluationKind =
      args.model !== undefined && isDecisionModel(args.model)
        ? "DECISION"
        : "LLM";
    super({ kind, ...args });
  }
}
