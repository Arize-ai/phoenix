import {
  attachGlobalTracerProvider,
  createNoOpProvider,
  type DiagLogLevel,
  type GlobalTracerProviderRegistration,
  MimeType,
  type NodeTracerProvider,
  objectAsAttributes,
  OpenInferenceSpanKind,
  SemanticConventions,
  type Tracer,
  register,
  SpanStatusCode,
} from "@arizeai/phoenix-otel";
import { queue } from "async";
import invariant from "tiny-invariant";

import { createClient, type PhoenixClient } from "../client";
import { getDataset } from "../datasets/getDataset";
import { createLogger, type Logger } from "../logger";
import type { AnnotatorKind } from "../types/annotations";
import type { ClientFn } from "../types/core";
import type {
  Dataset,
  DatasetSelector,
  Example,
  ExampleWithId,
} from "../types/datasets";
import type {
  Evaluator,
  ExperimentEvaluationRun,
  ExperimentEvaluatorLike,
  ExperimentInfo,
  ExperimentRun,
  ExperimentRunID,
  ExperimentTask,
  RanExperiment,
} from "../types/experiments";
import { ensureString } from "../utils/ensureString";
import { pluralize } from "../utils/pluralize";
import { promisifyResult } from "../utils/promisifyResult";
import { toObjectHeaders } from "../utils/toObjectHeaders";
import {
  getDatasetExperimentsUrl,
  getDatasetUrl,
  getExperimentUrl,
} from "../utils/urlUtils";
import { assertValidConcurrency } from "./assertValidConcurrency";
import {
  type EvaluationRunner,
  getEvaluationRunners,
  type NamedEvaluation,
} from "./evaluationRunners";
import { getExperimentInfo } from "./getExperimentInfo";
import { getExampleGlobalId } from "./helpers/getExampleGlobalId";
import { toExperimentEvaluationRequestBody } from "./helpers/toExperimentEvaluationRequestBody";
import {
  logEvalSummary,
  logLinks,
  logTaskSummary,
  PROGRESS_PREFIX,
} from "./logging";
import {
  cleanupOwnedTracerProvider,
  getTraceExportUrl,
  MISSING_BASE_URL_MESSAGE,
} from "./tracing";

/**
 * Validate that a repetition is valid
 */
function isValidRepetitionParam(repetitions: number) {
  return Number.isInteger(repetitions) && repetitions > 0;
}
/**
 * Parameters for running an experiment.
 *
 * @experimental This feature is not complete, and will change in the future.
 */
export type RunExperimentParams = ClientFn & {
  /**
   * An optional name for the experiment.
   * Defaults to the dataset name + a timestamp
   */
  experimentName?: string;
  /**
   * The description of the experiment
   */
  experimentDescription?: string;
  /**
   * Experiment metadata
   * E.x. modelName
   */
  experimentMetadata?: Record<string, unknown>;
  /**
   * The dataset to run the experiment on
   */
  dataset: DatasetSelector;
  /**
   * The task to run
   */
  task: ExperimentTask;
  /**
   * The evaluators to use
   */
  evaluators?: ExperimentEvaluatorLike[];
  /**
   * The logger to use
   */
  logger?: Logger;
  /**
   * Whether to record the experiment results
   */
  record?: boolean;
  /**
   * The number of dataset examples to run in parallel. Must be a positive integer.
   * @default 5
   */
  concurrency?: number;
  /**
   * Whether or not to run the experiment as a dry run. If a number is privided, n examples will be run.
   * @default false
   */
  dryRun?: number | boolean;
  /**
   * Whether to set the global tracer provider when running the task.
   * If set to false, a locally scoped tracer will be created but will not get registered.
   * This may cause certain spans to not be picked up by Phoenix. Notably libraries like the AI SDK that leverage the global tracer.
   * @default true
   */
  setGlobalTracerProvider?: boolean;
  /**
   * Number of times to repeat each dataset example
   * @default 1
   */
  repetitions?: number;
  /*
   * Whether to use batching for the span processor.
   * @default true
   */
  useBatchSpanProcessor?: boolean;
  /**
   * Log level to set for the default DiagConsoleLogger when tracing.
   * Omit to disable default diag logging, or to bring your own.
   */
  diagLogLevel?: DiagLogLevel;
};

type PreparedExperiment = {
  experiment: ExperimentInfo;
  projectName: string;
  taskTracer: Tracer;
  taskProvider?: NodeTracerProvider;
  taskGlobalRegistration: GlobalTracerProviderRegistration | null;
};

function prepareDryRunExperiment({
  dataset,
  datasetSelector,
  projectName,
  experimentMetadata,
  repetitions,
  nExamples,
}: {
  dataset: Dataset;
  datasetSelector: DatasetSelector;
  projectName: string;
  experimentMetadata: Record<string, unknown>;
  repetitions: number;
  nExamples: number;
}): PreparedExperiment {
  const now = new Date().toISOString();
  return {
    experiment: {
      id: localId(),
      datasetId: dataset.id,
      datasetVersionId: dataset.versionId,
      datasetSplits: datasetSelector.splits ?? [],
      projectName,
      metadata: experimentMetadata,
      repetitions,
      createdAt: now,
      updatedAt: now,
      exampleCount: nExamples,
      successfulRunCount: 0,
      failedRunCount: 0,
      missingRunCount: nExamples * repetitions,
    },
    projectName,
    taskTracer: createNoOpProvider().getTracer("no-op"),
    taskGlobalRegistration: null,
  };
}

async function prepareRecordedExperiment({
  client,
  dataset,
  datasetSelector,
  projectName: defaultProjectName,
  experimentName,
  experimentDescription,
  experimentMetadata,
  repetitions,
  useBatchSpanProcessor,
  diagLogLevel,
  setGlobalTracerProvider,
}: {
  client: PhoenixClient;
  dataset: Dataset;
  datasetSelector: DatasetSelector;
  projectName: string;
  experimentName: string | undefined;
  experimentDescription: string | undefined;
  experimentMetadata: Record<string, unknown>;
  repetitions: number;
  useBatchSpanProcessor: boolean;
  diagLogLevel: DiagLogLevel | undefined;
  setGlobalTracerProvider: boolean;
}): Promise<PreparedExperiment> {
  const response = await client
    .POST("/v1/datasets/{dataset_id}/experiments", {
      params: { path: { dataset_id: dataset.id } },
      body: {
        name: experimentName,
        description: experimentDescription,
        metadata: experimentMetadata,
        project_name: defaultProjectName,
        repetitions,
        ...(datasetSelector.splits ? { splits: datasetSelector.splits } : {}),
        ...(dataset.versionId ? { version_id: dataset.versionId } : {}),
      },
    })
    .then((result) => result.data?.data);
  invariant(response, `Failed to create experiment`);
  const projectName = response.project_name ?? defaultProjectName;
  const experiment: ExperimentInfo = {
    id: response.id,
    datasetId: response.dataset_id,
    datasetVersionId: response.dataset_version_id,
    datasetSplits: datasetSelector.splits ?? [],
    projectName,
    repetitions: response.repetitions,
    metadata: response.metadata || {},
    createdAt: response.created_at,
    updatedAt: response.updated_at,
    exampleCount: response.example_count,
    successfulRunCount: response.successful_run_count,
    failedRunCount: response.failed_run_count,
    missingRunCount: response.missing_run_count,
  };
  invariant(client.config.baseUrl, MISSING_BASE_URL_MESSAGE);
  const taskProvider = register({
    projectName,
    url: getTraceExportUrl(client.config),
    headers: client.config.headers
      ? toObjectHeaders(client.config.headers)
      : undefined,
    batch: useBatchSpanProcessor,
    diagLogLevel,
    global: false,
  });
  return {
    experiment,
    projectName,
    taskProvider,
    taskGlobalRegistration: setGlobalTracerProvider
      ? attachGlobalTracerProvider(taskProvider)
      : null,
    taskTracer: taskProvider.getTracer(projectName),
  };
}

function buildExperimentLinks({
  client,
  datasetId,
  experimentId,
  isDryRun,
}: {
  client: PhoenixClient;
  datasetId: string;
  experimentId: string;
  isDryRun: boolean;
}): Array<{ label: string; url: string }> {
  const baseUrl = client.config.baseUrl;
  if (isDryRun || !baseUrl) return [];
  return [
    { label: "Dataset", url: getDatasetUrl({ baseUrl, datasetId }) },
    {
      label: "Experiments",
      url: getDatasetExperimentsUrl({ baseUrl, datasetId }),
    },
    {
      label: "Experiment",
      url: getExperimentUrl({ baseUrl, datasetId, experimentId }),
    },
  ];
}

function logEvaluatorStart({
  evaluators,
  logger,
}: {
  evaluators: ExperimentEvaluatorLike[] | undefined;
  logger: Logger;
}): void {
  if (!evaluators || evaluators.length === 0) return;
  const names = getEvaluationRunners(evaluators)
    .map((runner) => runner.name)
    .join(", ");
  logger.info(`${PROGRESS_PREFIX.start}Evaluations (${names})`);
}

async function refreshRecordedExperiment({
  isDryRun,
  client,
  experiment,
  ranExperiment,
}: {
  isDryRun: boolean;
  client: PhoenixClient;
  experiment: ExperimentInfo;
  ranExperiment: RanExperiment;
}): Promise<void> {
  if (isDryRun) return;
  const updated = await getExperimentInfo({
    client,
    experimentId: experiment.id,
  });
  Object.assign(ranExperiment, updated);
}

function logEvaluationSummary({
  logger,
  evaluationRuns,
}: {
  logger: Logger;
  evaluationRuns: ExperimentEvaluationRun[] | undefined;
}): void {
  if (evaluationRuns?.length) logEvalSummary(logger, evaluationRuns);
}

/**
 * Runs an experiment using a given set of dataset of examples.
 *
 *   An experiment is a user-defined task that runs on each example in a dataset. The results from
 *   each experiment can be evaluated using any number of evaluators to measure the behavior of the
 *   task. The experiment and evaluation results are stored in the Phoenix database for comparison
 *   and analysis.
 *
 *   A `task` is either a sync or async function that returns a JSON serializable
 *   output. If the `task` is a function of one argument then that argument will be bound to the
 *   `input` field of the dataset example. Alternatively, the `task` can be a function of any
 *   combination of specific argument names that will be bound to special values:
 *
 *   - `input`: The input field of the dataset example
 *   - `expected`: The expected or reference output of the dataset example
 *   - `reference`: An alias for `expected`
 *   - `metadata`: Metadata associated with the dataset example
 *   - `example`: The dataset `Example` object with all associated fields
 *
 * @example
 * ```ts
 * import { asEvaluator, runExperiment } from "@phoenix/client/experiments";
 *
 * const experiment = await runExperiment({
 *   dataset: "my-dataset",
 *   task: async (example) => example.input,
 *   evaluators: [
 *     asEvaluator({ name: "my-evaluator", kind: "CODE", evaluate: async (params) => params.output }),
 *   ],
 * });
 * ```
 */
export async function runExperiment({
  experimentName,
  experimentDescription,
  experimentMetadata = {},
  client: _client,
  dataset: datasetSelector,
  task,
  evaluators,
  logger = createLogger(),
  record = true,
  concurrency = 5,
  dryRun = false,
  setGlobalTracerProvider = true,
  repetitions = 1,
  useBatchSpanProcessor = true,
  diagLogLevel,
}: RunExperimentParams): Promise<RanExperiment> {
  // Validation
  invariant(
    isValidRepetitionParam(repetitions),
    "repetitions must be an integer greater than 0"
  );
  assertValidConcurrency(concurrency);
  let taskProvider: NodeTracerProvider | undefined;
  let taskGlobalRegistration: GlobalTracerProviderRegistration | null = null;
  const isDryRun = typeof dryRun === "number" || dryRun === true;
  const client = _client ?? createClient();
  const dataset = await getDataset({
    dataset: datasetSelector,
    client,
  });
  invariant(dataset, `Dataset not found`);
  invariant(dataset.examples.length > 0, `Dataset has no examples`);
  const nExamples =
    typeof dryRun === "number"
      ? Math.min(dryRun, dataset.examples.length)
      : dataset.examples.length;

  const defaultProjectName = `${dataset.name}-exp-${new Date().toISOString()}`;
  const prepared = isDryRun
    ? prepareDryRunExperiment({
        dataset,
        datasetSelector,
        projectName: defaultProjectName,
        experimentMetadata,
        repetitions,
        nExamples,
      })
    : await prepareRecordedExperiment({
        client,
        dataset,
        datasetSelector,
        projectName: defaultProjectName,
        experimentName,
        experimentDescription,
        experimentMetadata,
        repetitions,
        useBatchSpanProcessor,
        diagLogLevel,
        setGlobalTracerProvider,
      });
  const { experiment, taskTracer } = prepared;
  taskProvider = prepared.taskProvider;
  taskGlobalRegistration = prepared.taskGlobalRegistration;
  try {
    if (!record) {
      logger.info(
        `Running experiment in readonly mode. Results will not be recorded.`
      );
    }

    const links = buildExperimentLinks({
      client,
      datasetId: dataset.id,
      experimentId: experiment.id,
      isDryRun,
    });

    const evCount = evaluators?.length ?? 0;
    logger.info(
      `${PROGRESS_PREFIX.start}Experiment ${experimentName || "<unnamed>"} (dataset ${dataset.name}, ${nExamples} ${pluralize("example", nExamples)}, ${evCount} ${pluralize("evaluator", evCount)})`
    );

    const runs: Record<ExperimentRunID, ExperimentRun> = {};
    await runTaskWithExamples({
      client,
      experimentId: experiment.id,
      task,
      dataset,
      logger,
      onComplete: (run) => {
        runs[run.id] = run;
      },
      concurrency,
      isDryRun,
      nExamples,
      tracer: taskTracer,
      repetitions,
    });
    const taskRuns = Object.values(runs);
    const taskErrors = taskRuns.filter((run) => run.error != null).length;
    const taskTotal = nExamples * repetitions;
    const taskOkStr =
      taskErrors > 0
        ? `${taskRuns.length - taskErrors}/${taskTotal} ok  (${taskErrors} failed)`
        : `${taskRuns.length}/${taskTotal} ok`;
    logger.info(`${PROGRESS_PREFIX.completed}Tasks ${taskOkStr}`);

    const ranExperiment: RanExperiment = {
      ...experiment,
      runs,
    };

    await cleanupOwnedTracerProvider({
      provider: taskProvider,
      globalRegistration: taskGlobalRegistration,
    });
    taskProvider = undefined;
    taskGlobalRegistration = null;

    logEvaluatorStart({ evaluators, logger });

    const { evaluationRuns } = await evaluateExperiment({
      experiment: ranExperiment,
      evaluators: evaluators ?? [],
      client,
      logger,
      concurrency,
      dryRun,
      diagLogLevel,
      useBatchSpanProcessor,
      setGlobalTracerProvider,
    });
    ranExperiment.evaluationRuns = evaluationRuns;

    await refreshRecordedExperiment({
      isDryRun,
      client,
      experiment,
      ranExperiment,
    });

    logTaskSummary(logger, {
      nExamples,
      repetitions,
      nRuns: taskRuns.length,
      nErrors: taskErrors,
    });

    logEvaluationSummary({
      logger,
      evaluationRuns: ranExperiment.evaluationRuns,
    });

    logLinks(logger, links);

    return ranExperiment;
  } finally {
    // Safety net: on error paths the happy-path cleanup above is skipped,
    // so ensure the task provider is always cleaned up. On the happy path
    // taskProvider is already undefined (no-op).
    await cleanupOwnedTracerProvider({
      provider: taskProvider,
      globalRegistration: taskGlobalRegistration,
    });
  }
}

/**
 * Run a task against n examples in a dataset.
 */
function runTaskWithExamples({
  client,
  experimentId,
  task,
  dataset,
  onComplete,
  logger,
  concurrency = 5,
  isDryRun,
  nExamples,
  tracer,
  repetitions = 1,
}: {
  /** The client to use */
  client: PhoenixClient;
  /** The id of the experiment */
  experimentId: string;
  /** The task to run */
  task: ExperimentTask;
  /** The dataset to run the task on */
  dataset: Dataset;
  /** A callback to call when the task is complete */
  onComplete: (run: ExperimentRun) => void;
  /** The logger to use */
  logger: Logger;
  /** The number of examples to run in parallel */
  concurrency: number;
  /** Whether to run the task as a dry run */
  isDryRun: boolean;
  /** The number of examples to run */
  nExamples: number;
  /** TraceProvider instance that will be used to create spans from task calls */
  tracer: Tracer;
  /** Number of repetitions per example */
  repetitions?: number;
}): Promise<void> {
  // Validate the input
  invariant(
    isValidRepetitionParam(repetitions),
    "repetitions must be an integer greater than 0"
  );

  logger.debug(
    `${PROGRESS_PREFIX.start}Tasks (${nExamples} ${pluralize("example", nExamples)} × ${repetitions} ${pluralize("repetition", repetitions)})`
  );
  const run = async ({
    example,
    repetitionNumber,
  }: {
    example: ExampleWithId;
    repetitionNumber: number;
  }) => {
    return tracer.startActiveSpan(`Task: ${task.name}`, async (span) => {
      logger.debug(`${PROGRESS_PREFIX.progress}Task on example ${example.id}`);
      const traceId = span.spanContext().traceId;
      const thisRun: ExperimentRun = {
        id: localId(), // initialized with local id, will be replaced with server-assigned id when dry run is false
        traceId,
        experimentId,
        datasetExampleId: getExampleGlobalId(example),
        startTime: new Date(),
        endTime: new Date(), // will get replaced with actual end time
        output: null,
        error: null,
      };
      try {
        const taskOutput = await promisifyResult(task(example));
        thisRun.output = taskOutput;
        span.setStatus({ code: SpanStatusCode.OK });
      } catch (error) {
        thisRun.error =
          error instanceof Error ? error.message : "Unknown error";
        span.setStatus({ code: SpanStatusCode.ERROR });
      }
      thisRun.endTime = new Date();
      if (!isDryRun) {
        // Log the run to the server
        const res = await client.POST("/v1/experiments/{experiment_id}/runs", {
          params: {
            path: {
              experiment_id: experimentId,
            },
          },
          body: {
            dataset_example_id: getExampleGlobalId(example),
            output: thisRun.output,
            repetition_number: repetitionNumber,
            start_time: thisRun.startTime.toISOString(),
            end_time: thisRun.endTime.toISOString(),
            trace_id: thisRun.traceId,
            error: thisRun.error,
          },
        });
        // replace the local run id with the server-assigned id
        thisRun.id = res.data?.data.id ?? thisRun.id;
        const inputMimeType =
          typeof example.input === "string" ? MimeType.TEXT : MimeType.JSON;
        const outputMimeType =
          typeof thisRun.output === "string" ? MimeType.TEXT : MimeType.JSON;
        span.setAttributes({
          [SemanticConventions.OPENINFERENCE_SPAN_KIND]:
            OpenInferenceSpanKind.CHAIN,
          [SemanticConventions.INPUT_MIME_TYPE]: inputMimeType,
          [SemanticConventions.INPUT_VALUE]: ensureString(example.input),
          [SemanticConventions.OUTPUT_MIME_TYPE]: outputMimeType,
          [SemanticConventions.OUTPUT_VALUE]: ensureString(thisRun.output),
        });
      }
      span?.end();
      onComplete(thisRun);
      return thisRun;
    });
  };
  const q = queue(run, concurrency);
  const examplesToUse = dataset.examples.slice(0, nExamples);

  examplesToUse
    .flatMap((example) =>
      Array.from({ length: repetitions }, (_, index) => ({
        example,
        repetitionNumber: index + 1, // Repetitions start at 1
      }))
    )
    .forEach((exampleWithRepetition) =>
      q.push(exampleWithRepetition, (err) => {
        if (err) {
          logger.error(
            `Error running task "${task.name}" on example "${exampleWithRepetition.example.id}" repetition ${exampleWithRepetition.repetitionNumber}: ${err}`
          );
        }
      })
    );
  return q.drain();
}

/**
 * Evaluate an experiment.
 *
 * @experimental This feature is not complete, and will change in the future.
 */
export async function evaluateExperiment({
  experiment,
  evaluators,
  client: _client,
  logger = createLogger(),
  concurrency = 5,
  dryRun = false,
  setGlobalTracerProvider = true,
  useBatchSpanProcessor = true,
  tracerProvider: paramsTracerProvider,
  diagLogLevel,
}: {
  /**
   * The experiment to evaluate
   **/
  experiment: RanExperiment;
  /** The evaluators to use */
  evaluators: ExperimentEvaluatorLike[];
  /** The client to use */
  client?: PhoenixClient;
  /** The logger to use */
  logger?: Logger;
  /** The number of evaluators to run in parallel. Must be a positive integer. */
  concurrency?: number;
  /**
   * Whether to run the evaluation as a dry run
   * If a number is provided, the evaluation will be run for the first n runs
   * @default false
   * */
  dryRun?: boolean | number;
  /**
   * Whether to set the global tracer provider when running the evaluators
   * @default true
   */
  setGlobalTracerProvider?: boolean;
  /**
   * Whether to use batching for the span processor.
   * @default true
   */
  useBatchSpanProcessor?: boolean;
  /**
   * The tracer provider to use. If set, the other parameters will be ignored and the passed tracer provider will get used
   * Intended as a pass-through from runExperiment
   */
  tracerProvider?: NodeTracerProvider | null;
  /**
   * Log level to set for the default DiagConsoleLogger when tracing.
   * Omit to disable default diag logging, or to bring your own.
   */
  diagLogLevel?: DiagLogLevel;
}): Promise<RanExperiment> {
  assertValidConcurrency(concurrency);
  const isDryRun = typeof dryRun === "number" || dryRun === true;
  const client = _client ?? createClient();
  const baseUrl = client.config.baseUrl;
  invariant(baseUrl, MISSING_BASE_URL_MESSAGE);
  let provider: NodeTracerProvider;
  let globalRegistration: GlobalTracerProviderRegistration | null = null;
  const ownsProvider = !paramsTracerProvider;

  // Always allow changing of tracer providers
  if (paramsTracerProvider) {
    provider = paramsTracerProvider;
  } else if (!isDryRun) {
    provider = register({
      projectName: "evaluators",
      url: getTraceExportUrl(client.config),
      headers: client.config.headers
        ? toObjectHeaders(client.config.headers)
        : undefined,
      batch: useBatchSpanProcessor,
      diagLogLevel,
      global: false,
    });
    globalRegistration = setGlobalTracerProvider
      ? attachGlobalTracerProvider(provider)
      : null;
  } else {
    provider = createNoOpProvider();
  }
  const tracer = isDryRun
    ? provider.getTracer("no-op")
    : provider.getTracer("evaluators");
  try {
    const nRuns =
      typeof dryRun === "number"
        ? Math.min(dryRun, Object.keys(experiment.runs).length)
        : Object.keys(experiment.runs).length;
    const dataset = await getDataset({
      dataset: {
        datasetId: experiment.datasetId,
        versionId: experiment.datasetVersionId,
        splits: experiment.datasetSplits,
      },
      client,
    });
    invariant(dataset, `Dataset "${experiment.datasetId}" not found`);
    invariant(
      dataset.examples.length > 0,
      `Dataset "${experiment.datasetId}" has no examples`
    );
    invariant(experiment.runs, `Experiment "${experiment.id}" has no runs`);

    const runsToEvaluate = Object.values(experiment.runs).slice(0, nRuns);
    if (evaluators?.length === 0) {
      return {
        ...experiment,
        evaluationRuns: [],
      };
    }
    type EvaluationId = string;
    const evaluationRuns: Record<EvaluationId, ExperimentEvaluationRun> = {};

    // Index examples by node GlobalID, matching how runs record
    // datasetExampleId.
    const examplesById: Record<string, Example> = {};
    for (const example of dataset.examples) {
      examplesById[getExampleGlobalId(example)] = example;
    }

    // Run evaluators against all runs
    // Flat list of evaluator + run tuples
    const runners = getEvaluationRunners(evaluators);
    const evaluatorsAndRuns = runners.flatMap((runner) =>
      runsToEvaluate.map((run) => ({
        runner,
        run,
      }))
    );
    const evaluatorsQueue = queue(
      async (evaluatorAndRun: {
        runner: EvaluationRunner;
        run: ExperimentRun;
      }) => {
        return tracer.startActiveSpan(
          `Evaluation: ${evaluatorAndRun.runner.name}`,
          async (span) => {
            const evalRuns = await runEvaluator({
              runner: evaluatorAndRun.runner,
              run: evaluatorAndRun.run,
              exampleCache: examplesById,
              logger,
            });
            const [singleEvalRun] = evalRuns.length === 1 ? evalRuns : [];
            span.setAttributes({
              [SemanticConventions.OPENINFERENCE_SPAN_KIND]:
                OpenInferenceSpanKind.EVALUATOR,
              [SemanticConventions.INPUT_MIME_TYPE]: MimeType.JSON,
              [SemanticConventions.INPUT_VALUE]: ensureString({
                input:
                  examplesById[evaluatorAndRun.run.datasetExampleId]?.input,
                output: evaluatorAndRun.run.output,
                expected:
                  examplesById[evaluatorAndRun.run.datasetExampleId]?.output,
                metadata:
                  examplesById[evaluatorAndRun.run.datasetExampleId]?.metadata,
              }),
              [SemanticConventions.OUTPUT_MIME_TYPE]: MimeType.JSON,
              [SemanticConventions.OUTPUT_VALUE]: ensureString(
                singleEvalRun
                  ? singleEvalRun.result
                  : evalRuns.map(({ name, result, error }) => ({
                      name,
                      result,
                      error,
                    }))
              ),
            });
            const errors = evalRuns.flatMap(({ error }) =>
              error ? [error] : []
            );
            if (errors.length > 0) {
              span.setStatus({
                code: SpanStatusCode.ERROR,
                message: errors.join("; "),
              });
            } else {
              span.setStatus({ code: SpanStatusCode.OK });
            }
            if (singleEvalRun?.result) {
              span.setAttributes(objectAsAttributes(singleEvalRun.result));
            }
            const traceId = span.spanContext().traceId;
            for (const evalRun of evalRuns) {
              evalRun.traceId = traceId;
              evaluationRuns[evalRun.id] = evalRun;
              if (!isDryRun) {
                // Log the evaluation to the server
                // We log this without awaiting (e.g. best effort)
                client.POST("/v1/experiment_evaluations", {
                  body: toExperimentEvaluationRequestBody({
                    experimentRunId: evaluatorAndRun.run.id,
                    name: evalRun.name,
                    annotatorKind: evalRun.annotatorKind,
                    startTime: evalRun.startTime,
                    endTime: evalRun.endTime,
                    result: evalRun.result,
                    error: evalRun.error,
                    traceId,
                  }),
                });
              }
            }
            span.end();
            return evalRuns;
          }
        );
      },
      concurrency
    );
    if (!evaluatorsAndRuns.length) {
      logger.warn(`No evaluators to run`);
      return {
        ...experiment,
        evaluationRuns: [],
      };
    }
    evaluatorsAndRuns.forEach((evaluatorAndRun) =>
      evaluatorsQueue.push(evaluatorAndRun, (err) => {
        if (err) {
          logger.error(
            `Error running evaluator "${evaluatorAndRun.runner.name}" on run "${evaluatorAndRun.run.id}": ${err}`
          );
        }
      })
    );
    await evaluatorsQueue.drain();
    const evalTotal = Object.values(evaluationRuns).length;
    const evalErrors = Object.values(evaluationRuns).filter(
      (ev) => ev.error != null
    ).length;
    const evalExpected =
      runsToEvaluate.length *
      runners.reduce(
        (numEvaluations, runner) =>
          numEvaluations + runner.evaluationNames.length,
        0
      );
    const evalOkStr =
      evalErrors > 0
        ? `${evalTotal - evalErrors}/${evalExpected} ok  (${evalErrors} failed)`
        : `${evalTotal}/${evalExpected} ok`;
    logger.info(`${PROGRESS_PREFIX.completed}Evaluations ${evalOkStr}`);

    return {
      ...experiment,
      evaluationRuns: Object.values(evaluationRuns),
    };
  } finally {
    if (ownsProvider) {
      await cleanupOwnedTracerProvider({
        provider,
        globalRegistration,
      });
    }
  }
}

/**
 * Run an evaluator against a run, producing one evaluation run per evaluation
 * the evaluator records. When the evaluator throws, each of its evaluations
 * records the error.
 *
 * @experimental This feature is not complete, and will change in the future.
 */
async function runEvaluator({
  runner,
  run,
  exampleCache,
  logger,
}: {
  runner: EvaluationRunner;
  run: ExperimentRun;
  exampleCache: Record<string, Example>;
  logger: Logger;
}): Promise<ExperimentEvaluationRun[]> {
  const example = exampleCache[run.datasetExampleId];
  invariant(example, `Example "${run.datasetExampleId}" not found`);
  logger.debug(
    `${PROGRESS_PREFIX.progress}Eval ${runner.name} on run ${run.id}`
  );
  const startTime = new Date();
  let evaluations: readonly NamedEvaluation[];
  try {
    evaluations = await runner.evaluate({
      input: example.input,
      output: run.output ?? null,
      expected: example.output,
      metadata: example?.metadata,
      traceId: run.traceId,
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown error";
    evaluations = runner.evaluationNames.map((name) => ({
      name,
      result: null,
      error: message,
    }));
  }
  const endTime = new Date();
  return evaluations.map(({ name, result, error }) => {
    if (error !== null) {
      logger.error(`Evaluator "${name}" on run "${run.id}" failed: ${error}`);
    }
    return {
      id: localId(),
      traceId: null,
      experimentRunId: run.id,
      startTime,
      endTime,
      name,
      result,
      error,
      annotatorKind: runner.kind,
    };
  });
}

/**
 * Wrap an evaluator function in an object with a name property.
 *
 * @experimental This feature is not complete, and will change in the future.
 *
 * @param params - The parameters for creating the evaluator
 * @param params.name - The name of the evaluator.
 * @param params.kind - The kind of evaluator (e.g., "CODE", "LLM")
 * @param params.evaluate - The evaluator function.
 * @returns The evaluator object.
 * @deprecated use asExperimentEvaluator instead
 */
export function asEvaluator({
  name,
  kind,
  evaluate,
}: {
  name: string;
  kind: AnnotatorKind;
  evaluate: Evaluator["evaluate"];
}): Evaluator {
  return {
    name,
    kind,
    evaluate,
  };
}

let _localIdIndex = 1000;

/**
 * Generate a local id.
 *
 * @returns A semi-unique id.
 */
function localId(): string {
  _localIdIndex++;
  return `local_${_localIdIndex}`;
}
