import {
  attachGlobalTracerProvider,
  type DiagLogLevel,
  type GlobalTracerProviderRegistration,
  MimeType,
  type NodeTracerProvider,
  objectAsAttributes,
  OpenInferenceSpanKind,
  register,
  SemanticConventions,
  type Tracer,
  SpanStatusCode,
} from "@arizeai/phoenix-otel";
import invariant from "tiny-invariant";

import type { components } from "../__generated__/api/v1";
import { createClient, type PhoenixClient } from "../client";
import { createLogger, type Logger } from "../logger";
import type { ClientFn } from "../types/core";
import type {
  ExperimentEvaluatorLike,
  IncompleteEvaluation,
  TaskOutput,
} from "../types/experiments";
import { Channel, ChannelError } from "../utils/channel";
import { ensureString } from "../utils/ensureString";
import { toObjectHeaders } from "../utils/toObjectHeaders";
import { assertValidConcurrency } from "./assertValidConcurrency";
import {
  type EvaluationRunner,
  getEvaluationRunners,
  type NamedEvaluation,
} from "./evaluationRunners";
import { getExperimentInfo } from "./getExperimentInfo.js";
import { getExampleGlobalId } from "./helpers/getExampleGlobalId";
import { toExperimentEvaluationRequestBody } from "./helpers/toExperimentEvaluationRequestBody";
import { logEvalResumeSummary, PROGRESS_PREFIX } from "./logging";
import {
  cleanupOwnedTracerProvider,
  getTraceExportUrl,
  MISSING_BASE_URL_MESSAGE,
} from "./tracing";

/**
 * Error thrown when evaluation is aborted due to a failure in stopOnFirstError mode.
 * This provides semantic context that the abort was intentional, not an infrastructure failure.
 * @internal - Not exported to minimize API surface area
 */
class EvaluationAbortedError extends Error {
  constructor(message: string, cause?: Error) {
    super(message);
    this.name = "EvaluationAbortedError";
    this.cause = cause;
  }
}

/**
 * Error thrown when the producer fails to fetch incomplete evaluations from the server.
 * This is a critical error that should always be surfaced, even in stopOnFirstError=false mode.
 * @internal - Not exported to minimize API surface area
 */
class EvaluationFetchError extends Error {
  constructor(message: string, cause?: Error) {
    super(message);
    this.name = "EvaluationFetchError";
    this.cause = cause;
  }
}

export type ResumeEvaluationParams = ClientFn & {
  /**
   * The ID of the experiment to resume evaluations for
   */
  readonly experimentId: string;
  /**
   * A single evaluator or list of evaluators to run on incomplete evaluations
   */
  readonly evaluators:
    | ExperimentEvaluatorLike
    | readonly ExperimentEvaluatorLike[];
  /**
   * The logger to use
   * @default createLogger()
   */
  readonly logger?: Logger;
  /**
   * The number of concurrent evaluation executions. Must be a positive integer.
   * @default 5
   */
  readonly concurrency?: number;
  /**
   * Whether to set the global tracer provider when running evaluators.
   * @default true
   */
  readonly setGlobalTracerProvider?: boolean;
  /**
   * Whether to use batch span processor for tracing.
   * @default true
   */
  readonly useBatchSpanProcessor?: boolean;
  /**
   * Log level to set for the default DiagConsoleLogger when tracing.
   */
  readonly diagLogLevel?: DiagLogLevel;
  /**
   * Stop processing and exit as soon as any evaluation fails.
   * @default false
   */
  readonly stopOnFirstError?: boolean;
};

const DEFAULT_PAGE_SIZE = 50 as const;
/**
 * Channel capacity multiplier for producer-consumer buffering.
 * A value of 2 enables pipeline efficiency: workers process batch N while
 * the producer fetches batch N+1, eliminating idle time without excessive
 * memory usage. The channel blocks when full, providing natural backpressure.
 */
const CHANNEL_CAPACITY_MULTIPLIER = 2 as const;

/**
 * Evaluation item for the producer-consumer channel
 */
type EvalItem = {
  readonly incompleteEval: IncompleteEvaluation;
  readonly evaluator: EvaluationRunner;
};

/**
 * Transforms API incomplete evaluation response to IncompleteEvaluation
 */
function buildIncompleteEvaluation(
  apiResponse: components["schemas"]["IncompleteExperimentEvaluation"]
): IncompleteEvaluation {
  return {
    experimentRun: {
      id: apiResponse.experiment_run.id,
      experimentId: apiResponse.experiment_run.experiment_id,
      datasetExampleId: apiResponse.experiment_run.dataset_example_id,
      output: apiResponse.experiment_run.output ?? null,
      startTime: new Date(apiResponse.experiment_run.start_time),
      endTime: new Date(apiResponse.experiment_run.end_time),
      error: apiResponse.experiment_run.error ?? null,
      traceId: apiResponse.experiment_run.trace_id ?? null,
    },
    datasetExample: {
      id: apiResponse.dataset_example.id,
      nodeId: apiResponse.dataset_example.node_id,
      input: apiResponse.dataset_example.input,
      output: apiResponse.dataset_example.output ?? null,
      metadata: apiResponse.dataset_example.metadata || {},
      updatedAt: new Date(apiResponse.dataset_example.updated_at),
    },
    evaluationNames: apiResponse.evaluation_names,
  };
}

/**
 * Determines if an evaluator should run for an incomplete evaluation: when any
 * evaluation it records is missing or errored for the run.
 */
function shouldRunEvaluator(
  evaluator: EvaluationRunner,
  incompleteEval: IncompleteEvaluation
): boolean {
  return evaluator.evaluationNames.some((evaluationName) =>
    incompleteEval.evaluationNames.includes(evaluationName)
  );
}

/**
 * Handles fetch errors with helpful version information for unsupported features
 */
async function handleEvaluationFetchError(
  error: unknown,
  client: PhoenixClient,
  featureName: string
): Promise<never> {
  // Check if this is a JSON parse error (likely 404 HTML response from old server)
  const isJsonError =
    error instanceof SyntaxError &&
    error.message.toLowerCase().includes("json");

  if (isJsonError) {
    // Fetch server version to provide helpful context
    let versionInfo = "";
    try {
      const baseUrl = client.config.baseUrl || "";
      const versionRes = await fetch(`${baseUrl}/arize_phoenix_version`);
      if (versionRes.ok) {
        const version = await versionRes.text();
        versionInfo = ` Your current server version is ${version}.`;
      }
    } catch {
      // Ignore errors fetching version
    }

    throw new Error(
      `The ${featureName} feature is not available on this Phoenix server. ` +
        "Please upgrade your Phoenix server to use this feature." +
        versionInfo
    );
  }
  throw error;
}

/**
 * Sets up OpenTelemetry tracer for evaluation tracing
 */
function setupEvaluationTracer({
  projectName,
  traceExportUrl,
  headers,
  useBatchSpanProcessor,
  diagLogLevel,
  setGlobalTracerProvider,
}: {
  projectName: string | null;
  /** Where spans are exported; omit to let `register()` read the environment. */
  traceExportUrl?: string;
  headers?: Record<string, string>;
  useBatchSpanProcessor: boolean;
  diagLogLevel?: DiagLogLevel;
  setGlobalTracerProvider: boolean;
}): {
  provider: NodeTracerProvider;
  tracer: Tracer;
  globalRegistration: GlobalTracerProviderRegistration | null;
} | null {
  if (!projectName) {
    return null;
  }

  const provider = register({
    projectName,
    url: traceExportUrl,
    headers,
    batch: useBatchSpanProcessor,
    diagLogLevel,
    global: false,
  });
  const globalRegistration = setGlobalTracerProvider
    ? attachGlobalTracerProvider(provider)
    : null;

  const tracer = provider.getTracer(projectName);
  return { provider, tracer, globalRegistration };
}

/**
 * Resume incomplete evaluations for an experiment.
 *
 * This function identifies which evaluations have not been completed (either missing or failed)
 * and runs the evaluators only for those runs. This is useful for:
 * - Recovering from transient evaluator failures
 * - Adding new evaluators to completed experiments
 * - Completing partially evaluated experiments
 *
 * The function processes incomplete evaluations in batches using pagination to minimize memory usage.
 *
 * Evaluation names are matched to evaluator names. For example, if you pass
 * an evaluator with name "accuracy", it will check for and resume any runs missing the "accuracy" evaluation.
 *
 * A criteria classification evaluator from phoenix-evals records one evaluation per
 * criterion, named after the criterion. It runs for a run when any of its criteria's
 * evaluations is missing or errored, and re-records every criterion. A criterion the
 * model could not classify is recorded with no score rather than as an error, so it
 * is not re-run.
 *
 * **Note:** Other multi-output evaluators (evaluators that return an array of results)
 * are not supported for resume operations. Each evaluator should produce a single
 * evaluation result with a name matching the evaluator's name.
 *
 * @throws {Error} Throws different error types based on failure:
 *   - "EvaluationFetchError": Unable to fetch incomplete evaluations from the server.
 *     Always thrown regardless of stopOnFirstError, as it indicates critical infrastructure failure.
 *   - "EvaluationAbortedError": stopOnFirstError=true and an evaluator failed.
 *     Original error preserved in `cause` property.
 *   - Generic Error: Other evaluator execution errors or unexpected failures.
 *
 * @example
 * ```ts
 * import { resumeEvaluation } from "@arizeai/phoenix-client/experiments";
 *
 * // Standard usage: evaluation name matches evaluator name
 * try {
 *   await resumeEvaluation({
 *     experimentId: "exp_123",
 *     evaluators: [{
 *       name: "correctness",
 *       kind: "CODE",
 *       evaluate: async ({ output, expected }) => ({
 *         score: output === expected ? 1 : 0
 *       })
 *     }],
 *   });
 * } catch (error) {
 *   // Handle by error name (no instanceof needed)
 *   if (error.name === "EvaluationFetchError") {
 *     console.error("Failed to connect to server:", error.cause);
 *   } else if (error.name === "EvaluationAbortedError") {
 *     console.error("Evaluation stopped due to error:", error.cause);
 *   } else {
 *     console.error("Unexpected error:", error);
 *   }
 * }
 *
 * // Stop on first error (useful for debugging)
 * await resumeEvaluation({
 *   experimentId: "exp_123",
 *   evaluators: [myEvaluator],
 *   stopOnFirstError: true, // Exit immediately on first failure
 * });
 * ```
 */
function isEmptyEvaluationBatch({
  batchLength,
  totalProcessed,
  logger,
}: {
  batchLength: number;
  totalProcessed: number;
  logger: Logger;
}): boolean {
  if (batchLength > 0) return false;
  if (totalProcessed === 0) {
    logger.info(`${PROGRESS_PREFIX.completed}No incomplete evaluations found.`);
  }
  return true;
}

function shouldContinueEvaluationFetch({
  cursor,
  signal,
}: {
  cursor: string | null;
  signal: AbortSignal;
}): boolean {
  return cursor !== null && !signal.aborted;
}

function getEvaluationExecutionError({
  rejections,
  isAborted,
  logger,
}: {
  rejections: unknown[];
  isAborted: boolean;
  logger: Logger;
}): Error | null {
  if (rejections.length === 0) return null;
  const fetchError = rejections.find(
    (reason) => reason instanceof EvaluationFetchError
  );
  if (fetchError instanceof Error) {
    logger.error(`Critical: Failed to fetch evaluations from server`);
    return fetchError;
  }
  const workerError = rejections.find(
    (reason) =>
      reason instanceof Error &&
      !(reason instanceof EvaluationFetchError) &&
      !(reason instanceof ChannelError)
  );
  if (workerError instanceof Error) return workerError;
  const channelError = rejections.find(
    (reason) => reason instanceof ChannelError
  );
  if (channelError instanceof Error && isAborted) {
    return new EvaluationAbortedError(
      "Evaluation stopped due to error in concurrent evaluator",
      channelError
    );
  }
  const reason = rejections[0];
  const error = reason instanceof Error ? reason : new Error(String(reason));
  logger.error(`Unexpected error during evaluation: ${error.message}`);
  return error;
}

export async function resumeEvaluation({
  client: _client,
  experimentId,
  evaluators: _evaluators,
  logger = createLogger(),
  concurrency = 5,
  setGlobalTracerProvider = true,
  useBatchSpanProcessor = true,
  diagLogLevel,
  stopOnFirstError = false,
}: ResumeEvaluationParams): Promise<void> {
  assertValidConcurrency(concurrency);
  const client = _client ?? createClient();
  const pageSize = DEFAULT_PAGE_SIZE;

  // Normalize evaluators to array
  const evaluators = getEvaluationRunners(
    Array.isArray(_evaluators) ? _evaluators : [_evaluators]
  );
  // Validate inputs
  invariant(evaluators.length > 0, "Must specify at least one evaluator");

  // Get experiment info
  logger.info(`${PROGRESS_PREFIX.start}Checking for incomplete evaluations.`);
  const experiment = await getExperimentInfo({ client, experimentId });

  // Initialize tracer (only if experiment has a project_name)
  const baseUrl = client.config.baseUrl;
  invariant(baseUrl, MISSING_BASE_URL_MESSAGE);

  const tracerSetup = setupEvaluationTracer({
    projectName: experiment.projectName,
    traceExportUrl: getTraceExportUrl(client.config),
    headers: client.config.headers
      ? toObjectHeaders(client.config.headers)
      : undefined,
    useBatchSpanProcessor,
    diagLogLevel,
    setGlobalTracerProvider,
  });

  const provider = tracerSetup?.provider ?? null;
  const globalRegistration = tracerSetup?.globalRegistration ?? null;
  const evalTracer = tracerSetup?.tracer ?? null;

  try {
    // Build evaluation names list for query - derive from evaluator names
    const evaluationNamesList = evaluators.flatMap(
      (evaluator) => evaluator.evaluationNames
    );

    // Create a CSP-style bounded buffer for evaluation distribution
    const evalChannel = new Channel<EvalItem>(
      pageSize * CHANNEL_CAPACITY_MULTIPLIER
    );

    // Abort controller for stopOnFirstError coordination
    const abortController = new AbortController();
    const { signal } = abortController;

    let totalProcessed = 0;
    let totalCompleted = 0;
    let totalFailed = 0;

    // Producer: Fetch incomplete evaluations and send to channel
    async function fetchIncompleteEvaluations(): Promise<void> {
      let cursor: string | null = null;

      try {
        do {
          // Stop fetching if abort signal received
          if (signal.aborted) {
            logger.debug(`${PROGRESS_PREFIX.progress}Stopping fetch.`);
            break;
          }

          let res: {
            data?: components["schemas"]["GetIncompleteEvaluationsResponseBody"];
            error?: unknown;
          };

          try {
            res = await client.GET(
              "/v1/experiments/{experiment_id}/incomplete-evaluations",
              {
                params: {
                  path: {
                    experiment_id: experimentId,
                  },
                  query: {
                    cursor,
                    limit: pageSize,
                    evaluation_name: evaluationNamesList,
                  },
                },
              }
            );
          } catch (error: unknown) {
            // Check for version compatibility issues and throw helpful error
            try {
              await handleEvaluationFetchError(
                error,
                client,
                "resume_evaluation"
              );
              // TypeScript: handleEvaluationFetchError never returns, but add throw for safety
              throw new Error("handleEvaluationFetchError should never return");
            } catch (handledError) {
              // Wrap the error (from handleEvaluationFetchError or original) in semantic error type
              throw new EvaluationFetchError(
                "Failed to fetch incomplete evaluations from server",
                handledError instanceof Error ? handledError : undefined
              );
            }
          }

          // Check for API errors
          if (res.error) {
            throw new EvaluationFetchError(
              `Failed to fetch incomplete evaluations: ${ensureString(res.error)}`
            );
          }

          cursor = res.data?.next_cursor ?? null;
          const batchIncomplete = res.data?.data;
          invariant(batchIncomplete, "Failed to fetch incomplete evaluations");

          if (
            isEmptyEvaluationBatch({
              batchLength: batchIncomplete.length,
              totalProcessed,
              logger,
            })
          ) {
            break;
          }

          if (totalProcessed === 0) {
            logger.info(`${PROGRESS_PREFIX.start}Resuming evaluations.`);
          }

          // Build evaluation tasks and send to channel
          let batchCount = 0;
          for (const incomplete of batchIncomplete) {
            // Stop sending items if abort signal received
            if (signal.aborted) {
              break;
            }

            const incompleteEval = buildIncompleteEvaluation(incomplete);

            const evaluatorsToRun = evaluators.filter((evaluator) =>
              shouldRunEvaluator(evaluator, incompleteEval)
            );

            // Flatten: Send one channel item per evaluator
            for (const evaluator of evaluatorsToRun) {
              // Stop sending items if abort signal received
              if (signal.aborted) {
                break;
              }

              await evalChannel.send({ incompleteEval, evaluator });
              batchCount++;
              totalProcessed++;
            }
          }

          logger.debug(
            `${PROGRESS_PREFIX.progress}Fetched batch of ${batchCount} evaluation tasks.`
          );
        } while (shouldContinueEvaluationFetch({ cursor, signal }));
      } catch (error) {
        // Re-throw with context preservation
        if (error instanceof EvaluationFetchError) {
          throw error;
        }
        // ChannelError from blocked send() should bubble up naturally
        // (happens when channel closes while producer is blocked)
        if (error instanceof ChannelError) {
          throw error;
        }
        // Wrap any unexpected errors from channel operations
        throw new EvaluationFetchError(
          "Unexpected error during evaluation fetch",
          error instanceof Error ? error : undefined
        );
      } finally {
        evalChannel.close(); // Signal workers we're done
      }
    }

    // Worker: Process evaluations from channel
    async function processEvaluationsFromChannel(): Promise<void> {
      for await (const item of evalChannel) {
        // Stop processing if abort signal received
        if (signal.aborted) {
          break;
        }

        try {
          await runSingleEvaluation({
            client,
            experimentId,
            evaluator: item.evaluator,
            experimentRun: item.incompleteEval.experimentRun,
            datasetExample: item.incompleteEval.datasetExample,
            tracer: evalTracer,
          });
          totalCompleted++;
        } catch (error) {
          totalFailed++;
          logger.error(
            `Failed to run evaluator "${item.evaluator.name}" for run ${item.incompleteEval.experimentRun.id}: ${error}`
          );

          // If stopOnFirstError is enabled, abort and re-throw
          if (stopOnFirstError) {
            logger.warn("Stopping on first error");
            abortController.abort();
            throw error;
          }
        }
      }
    }

    // Start concurrent execution
    // Wrap in try-finally to ensure channel is always closed, even if a task throws
    let executionError: Error | null = null;
    try {
      const producerTask = fetchIncompleteEvaluations();
      const workerTasks = Array.from({ length: concurrency }, () =>
        processEvaluationsFromChannel()
      );

      // Wait for the producer AND every worker to settle before continuing.
      // Using allSettled (rather than Promise.all) is important: on the first
      // worker error, Promise.all rejects immediately while the remaining
      // workers keep running detached, logging and hitting the API after this
      // function has already returned/thrown. Draining all tasks guarantees no
      // background work outlives the call (and avoids teardown races in tests
      // where late console output is flushed after the test completes).
      const settled = await Promise.allSettled([producerTask, ...workerTasks]);
      const rejections = settled
        .filter(
          (result): result is PromiseRejectedResult =>
            result.status === "rejected"
        )
        .map((result) => result.reason);

      executionError = getEvaluationExecutionError({
        rejections,
        isAborted: signal.aborted,
        logger,
      });
    } finally {
      // Ensure channel is closed even if there are unexpected errors
      // This is a safety net in case producer's finally block didn't execute
      if (!evalChannel.isClosed) {
        evalChannel.close();
      }
    }

    // Only show completion message if we didn't stop on error
    if (!executionError) {
      logger.info(`${PROGRESS_PREFIX.completed}Evaluations completed.`);
    }

    if (totalFailed > 0 && !executionError) {
      logger.warn(
        `${totalFailed} out of ${totalProcessed} evaluations failed.`
      );
    }

    logEvalResumeSummary(logger, {
      experimentId: experiment.id,
      processed: totalProcessed,
      completed: totalCompleted,
      failed: totalFailed,
    });

    // Re-throw error if evaluation failed
    if (executionError) {
      throw executionError;
    }
  } finally {
    await cleanupOwnedTracerProvider({
      provider,
      globalRegistration,
    });
  }
}

/**
 * Record evaluation results to API, one per named evaluation.
 */
async function recordEvaluationResults({
  client,
  evaluator,
  experimentRun,
  evaluations,
  startTime,
  endTime,
  traceId = null,
}: {
  readonly client: PhoenixClient;
  readonly evaluator: EvaluationRunner;
  readonly experimentRun: IncompleteEvaluation["experimentRun"];
  readonly evaluations: readonly NamedEvaluation[];
  readonly startTime: Date;
  readonly endTime: Date;
  readonly traceId?: string | null;
}): Promise<void> {
  for (const { name, result, error } of evaluations) {
    await client.POST("/v1/experiment_evaluations", {
      body: toExperimentEvaluationRequestBody({
        experimentRunId: experimentRun.id,
        name,
        annotatorKind: evaluator.kind,
        startTime,
        endTime,
        result,
        error,
        traceId,
      }),
    });
  }
}

/**
 * The evaluations to record when an evaluator throws: the error, under each
 * name the evaluator records.
 */
function toFailedEvaluations({
  evaluator,
  error,
}: {
  evaluator: EvaluationRunner;
  error: string;
}): NamedEvaluation[] {
  return evaluator.evaluationNames.map((name) => ({
    name,
    result: null,
    error,
  }));
}

/**
 * Run a single evaluation and record the result.
 */
async function runSingleEvaluation({
  client,
  experimentId,
  evaluator,
  experimentRun,
  datasetExample,
  tracer,
}: {
  readonly client: PhoenixClient;
  readonly experimentId: string;
  readonly evaluator: EvaluationRunner;
  readonly experimentRun: IncompleteEvaluation["experimentRun"];
  readonly datasetExample: IncompleteEvaluation["datasetExample"];
  readonly tracer: Tracer | null;
}): Promise<void> {
  const startTime = new Date();

  // Prepare evaluator inputs
  const taskOutput: TaskOutput = experimentRun.output ?? null;
  const expectedOutput = datasetExample.output ?? undefined;

  // If no tracer (no project_name), execute without tracing
  if (!tracer) {
    let evaluations: readonly NamedEvaluation[] = [];

    try {
      evaluations = await evaluator.evaluate({
        input: datasetExample.input,
        output: taskOutput,
        expected: expectedOutput,
        metadata: datasetExample.metadata,
        traceId: experimentRun.traceId,
      });
    } catch (err) {
      evaluations = toFailedEvaluations({
        evaluator,
        error: err instanceof Error ? err.message : String(err),
      });
      throw err;
    } finally {
      const endTime = new Date();
      await recordEvaluationResults({
        client,
        evaluator,
        experimentRun,
        evaluations,
        startTime,
        endTime,
      });
    }
    return;
  }

  // With tracer: wrap execution in a span for observability
  return tracer.startActiveSpan(
    `Evaluation: ${evaluator.name}`,
    async (span) => {
      // Set span attributes for input
      span.setAttributes({
        [SemanticConventions.OPENINFERENCE_SPAN_KIND]:
          OpenInferenceSpanKind.EVALUATOR,
        [SemanticConventions.INPUT_MIME_TYPE]: MimeType.JSON,
        [SemanticConventions.INPUT_VALUE]: ensureString({
          input: datasetExample.input,
          output: experimentRun.output,
          expected: datasetExample.output,
          metadata: datasetExample.metadata,
        }),
        ...objectAsAttributes({
          experiment_id: experimentId,
          experiment_run_id: experimentRun.id,
          dataset_example_id: getExampleGlobalId(datasetExample),
        }),
      });

      let evaluations: readonly NamedEvaluation[] = [];

      try {
        // Execute the evaluator (only once!)
        evaluations = await evaluator.evaluate({
          input: datasetExample.input,
          output: taskOutput,
          expected: expectedOutput,
          metadata: datasetExample.metadata,
          traceId: experimentRun.traceId,
        });

        // Set output span attributes
        span.setAttributes({
          [SemanticConventions.OUTPUT_MIME_TYPE]: MimeType.JSON,
          [SemanticConventions.OUTPUT_VALUE]: ensureString(
            evaluations.length === 1
              ? evaluations[0]?.result
              : evaluations.map(({ name, result, error }) => ({
                  name,
                  result,
                  error,
                }))
          ),
        });

        // Set attributes from first result for span metadata
        const firstResult = evaluations[0]?.result;
        if (firstResult) {
          span.setAttributes(objectAsAttributes(firstResult));
        }

        span.setStatus({ code: SpanStatusCode.OK });
      } catch (err) {
        const error = err instanceof Error ? err.message : String(err);
        evaluations = toFailedEvaluations({ evaluator, error });

        span.setStatus({
          code: SpanStatusCode.ERROR,
          message: error,
        });
        span.recordException(err as Error);

        throw err;
      } finally {
        const endTime = new Date();
        span.end();

        // Record results to API
        await recordEvaluationResults({
          client,
          evaluator,
          experimentRun,
          evaluations,
          startTime,
          endTime,
          traceId: span.spanContext().traceId,
        });
      }
    }
  );
}
