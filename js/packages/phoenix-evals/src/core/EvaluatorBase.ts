import type {
  CreateEvaluatorArgs,
  EvaluationKind,
  EvaluationResult,
  EvaluatorInterface,
  OptimizationDirection,
  TelemetryConfig,
} from "../types";
import type { ObjectMapping } from "../types/data";

/**
 * Base class for all evaluators.
 *
 * `ResultType` is what one evaluation produces: a single
 * {@link EvaluationResult} for most evaluators, or one result per criterion
 * for a criteria classification evaluator.
 */
export abstract class EvaluatorBase<
  RecordType extends Record<string, unknown>,
  ResultType = EvaluationResult,
> implements EvaluatorInterface<RecordType, ResultType> {
  readonly name: string;
  readonly kind: EvaluationKind;
  readonly optimizationDirection?: OptimizationDirection;
  readonly inputMapping?: ObjectMapping<RecordType>;
  readonly telemetry?: TelemetryConfig;
  constructor({
    name,
    kind,
    optimizationDirection,
    inputMapping,
    telemetry,
  }: CreateEvaluatorArgs<RecordType>) {
    this.name = name;
    this.kind = kind;
    this.optimizationDirection = optimizationDirection;
    this.inputMapping = inputMapping;
    this.telemetry = telemetry;
  }
  abstract evaluate(_example: RecordType): Promise<ResultType>;

  /**
   * Binds the input mapping to the evaluator. It makes a a copy of the evaluator and returns it.
   */
  abstract bindInputMapping(
    inputMapping: ObjectMapping<RecordType>
  ): EvaluatorBase<RecordType, ResultType>;
}
