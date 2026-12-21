import { EvaluatorBase } from "../core/EvaluatorBase";
import type { CreateLLMEvaluatorArgs, EvaluationResult } from "../types";

/**
 * Base class for llm evaluation metrics / scores
 */
export abstract class LLMEvaluator<
  RecordType extends Record<string, unknown>,
  ResultType = EvaluationResult,
> extends EvaluatorBase<RecordType, ResultType> {
  constructor({ ...args }: CreateLLMEvaluatorArgs<RecordType>) {
    super({ kind: "LLM", ...args });
  }
}
