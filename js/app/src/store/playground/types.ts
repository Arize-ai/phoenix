import { z } from "zod";

import type { ProviderInvocationConfig } from "@phoenix/components/playground/providerAdapters";
import type { chatMessageSchema } from "@phoenix/components/playground/schemas";
import type { TemplateFormat } from "@phoenix/components/templateEditor/types";
import type { PhoenixToolEditorType } from "@phoenix/schemas/phoenixToolTypeSchemas";
import type {
  CodeEvaluatorLanguage,
  EvaluatorInputMapping,
} from "@phoenix/types";

import type { AnnotationConfig } from "../evaluatorStore";

/**
 * Provider-agnostic canonical tool choice stored on PlaygroundInstance.
 * Mirrors the DB PromptToolChoice enum plus an optional function name.
 */
export type CanonicalToolChoice = {
  type: "NONE" | "ZERO_OR_MORE" | "ONE_OR_MORE" | "SPECIFIC_FUNCTION";
  functionName?: string;
};

/**
 * Name/description/metadata applied to the experiments produced by the next
 * dataset-backed run; an absent field falls back to the server default
 * (generated name, no description, empty metadata).
 */
export type ExperimentScaffold = {
  name?: string;
  description?: string;
  metadata?: Record<string, unknown>;
};

/**
 * Provider-agnostic canonical response format stored on ModelConfig.
 * Matches the GraphQL PromptResponseFormatJSONSchemaInput wire type.
 */
export type CanonicalResponseFormat = {
  type: string;
  jsonSchema: {
    name: string;
    schema?: unknown;
    strict?: boolean | null;
    description?: string | null;
  };
};

/**
 * Provider-agnostic canonical tool definition stored on Tool.
 * Isomorphic to OpenAIChatCompletionsToolDefinition.function but named independently
 * of any provider, consistent with CanonicalToolChoice and CanonicalResponseFormat.
 */
export type CanonicalToolDefinition = {
  name: string;
  description?: string | null;
  parameters?: unknown;
  strict?: boolean | null;
};

import type { ModelConfigByProvider } from "../preferencesStore";
export type GenAIOperationType = "chat" | "text_completion";
import type { PartialOutputToolCall } from "@phoenix/pages/playground/PlaygroundToolCall";

/**
 * A chat message with a role and content
 * @example { role: "user", content: "What is the weather in San Francisco?" }
 * @example
 * ```typescript
 * {
 *   "role": "assistant",
 *   "toolCalls": [
 *     {
 *       "id": "1",
 *       "function": {
 *         "name": "getCurrentWeather",
 *         "arguments": "{ \"city\": \"San Francisco\" }"
 *       }
 *     }
 *   ]
 * }
 * ```
 */
export type ChatMessage = z.infer<typeof chatMessageSchema>;

/**
 * A template for a chat completion playground
 * Takes a list of messages for multi-turn
 * @see https://platform.openai.com/docs/guides/chat-completions
 */
export type PlaygroundChatTemplate = {
  __type: "chat";
  messages: ChatMessage[];
};

/**
 * A template for a text completion playground
 * A single prompt for text completion
 */
export type PlaygroundTextCompletionTemplate = {
  __type: "text_completion";
  prompt: string;
};

/**
 * A playground template can be a chat completion or text completion (legacy)
 */
export type PlaygroundTemplate =
  | PlaygroundChatTemplate
  | PlaygroundTextCompletionTemplate;

export type DecisionQuestionType = "choice" | "predicate" | "scale";

export type DecisionChoiceOptionDraft = {
  id: string;
  value: string;
  description: string;
};

export type DecisionScaleLevelDraft = {
  id: string;
  /** Short name, such as "low". OpenAI requires it; TypeSafe sends it when there is no description. */
  label: string;
  /** Rubric text. TypeSafe sends this instead of the label when it is present. */
  description: string;
};

/**
 * One typed question in the decision prompt. Every type keeps its own
 * criteria so switching the type back and forth does not lose work.
 */
export type DecisionQuestionDraft = {
  id: string;
  name: string;
  type: DecisionQuestionType;
  instructions: string;
  choices: DecisionChoiceOptionDraft[];
  levels: DecisionScaleLevelDraft[];
  predicate: { trueDescription: string; falseDescription: string };
};

/**
 * One instance's decision prompt: the state (evidence) and the typed
 * questions asked about it. Each decision instance owns its own, like a
 * prompt, so instances can be compared and mixed with chat instances. Both
 * are templates in the playground's template format; their variables are
 * the decision's variables.
 */
export type DecisionPromptDraft = {
  state: DecisionStateDraft;
  questions: DecisionQuestionDraft[];
};

/**
 * The state template, as text or as JSON. Each mode keeps what was written
 * in it, so switching modes and back loses nothing.
 */
export type DecisionStateDraft = {
  /**
   * `text`: the state is a text template. `json`: the state is a JSON value
   * whose string leaves are templates; a string that is exactly one variable
   * tag is replaced by the variable's value, JSON type kept.
   */
  mode: "text" | "json";
  /** The text template. */
  text: string;
  /** The JSON template as written, so it can be edited while invalid. */
  json: string;
};

export type PlaygroundInput = {
  variablesValueCache?: Record<string, string | undefined>;
  /**
   * Variables a decision reads as text even when their value parses as
   * JSON. A decision otherwise reads a value that parses as JSON as that
   * JSON value; prompts always read values as text.
   */
  variablesReadAsText?: Record<string, boolean | undefined>;
};

export type PlaygroundError = {
  title: string;
  message?: string;
};

export type ModelConfig = {
  /**
   * Chat (LLM) or decision model; absent means chat. It follows the task: a
   * decision task holds a decision model, and the model picker switches the
   * two together.
   */
  modelType?: ModelType;
  provider: ModelProvider;
  modelName: string | null;
  baseUrl?: string | null;
  endpoint?: string | null;
  /**
   * The region of the deployment (e.x. us-east-1 for AWS Bedrock)
   */
  region?: string | null;
  /**
   * OpenAI/Azure built-in only: which API to use (Chat Completions vs Responses).
   * Omitted for custom providers (API type is set on the provider in Settings).
   */
  openaiApiType?: OpenAIApiType | null;
  /**
   * Custom headers to be sent with requests to the LLM provider
   */
  customHeaders?: Record<string, string> | null;
  /**
   * Reference to custom provider if using a custom provider configuration.
   * When set, the request will use the custom provider instead of the built-in provider.
   */
  customProvider?: { id: string; name: string } | null;
  /**
   * The response format for the model in canonical provider-agnostic form.
   * Null means no response format is set.
   */
  responseFormat?: CanonicalResponseFormat | null;
  /**
   * Provider-owned canonical invocation configuration. UI form rows, GraphQL
   * prompt input, and span payloads are projections of this config, not the
   * state shape itself.
   */
  invocationParameters: ProviderInvocationConfig;
};

/**
 * A normalized function tool. The `definition` is the *canonical* (provider-
 * agnostic) function shape — name, parameters (JSON Schema), strict flag,
 * description. This is the shape Phoenix renders in the editor UI, references
 * by name in tool-choice, and converts to the active provider's wire format
 * at display time.
 */
export type FunctionTool = {
  kind: "function";
  id: number;
  editorType: PhoenixToolEditorType;
  definition: CanonicalToolDefinition;
};

/**
 * A vendor passthrough tool. Phoenix stores the raw JSON object verbatim and
 * forwards it to the provider SDK at request time without parsing or
 * validation. Used for builtin / vendor-specific tools (OpenAI Responses
 * `web_search`, Anthropic `computer_use`, Bedrock provider-specific tool
 * configs, etc.) whose schemas Phoenix doesn't model.
 */
export type RawTool = {
  kind: "raw";
  id: number;
  editorType: PhoenixToolEditorType;
  raw: Record<string, unknown>;
};

/**
 * A tool attached to a prompt or playground instance. The `kind` discriminator
 * splits two fundamentally different storage strategies, each chosen to match
 * what the playground can actually do with the tool:
 *
 *   - `function` tools are *normalized*: parsed into a single canonical shape
 *     (`CanonicalToolDefinition`) regardless of the source provider's wire
 *     format. We do this because function tools across providers all describe
 *     the same thing — a callable named function with JSON-Schema parameters —
 *     so we can edit them in one UI, validate parameters, reference them by
 *     name in tool-choice, and convert to the target provider's exact shape
 *     only at the display/request boundary. Storing one shape lets us render
 *     N provider formats with no schema drift.
 *
 *   - `raw` tools are *passthrough*: kept as opaque JSON and forwarded to the
 *     provider SDK as-is. Vendor builtins (`web_search`, `computer_use`, ...)
 *     have provider-specific config shapes that change frequently and aren't
 *     useful to normalize — Phoenix has no editor UI for them beyond the JSON
 *     blob, no parameter validation to do, and no cross-provider portability
 *     to gain. Treating them as opaque means new vendor tools work the day
 *     OpenAI / Anthropic ship them, with zero Phoenix code changes.
 *
 * Consequences callers should know about:
 *   - Raw tools cannot be referenced by name in `SPECIFIC_FUNCTION` tool
 *     choice (no schema = no name to bind).
 *   - When the active provider/openaiApiType changes, raw tools may need to
 *     be dropped because their shape doesn't carry over (e.g. an OpenAI
 *     Responses `web_search` tool has no Chat Completions equivalent).
 *   - The function-vs-raw split is decided once at ingest by
 *     {@link toolFromEditorJSON} / {@link createToolFromRawDefinition} based
 *     on whether the JSON parses against any provider's known function-tool
 *     schema; once decided, the tool stays on its branch.
 */
export type Tool = FunctionTool | RawTool;

export type PlaygroundInstancePrompt = {
  /**
   * The relay global id of the prompt
   */
  id: string;
  /**
   * The name (Identifier) of the prompt
   */
  name: string;
  /**
   * The version of the prompt.
   */
  version: string;
  /**
   * The selected tag, if any
   */
  tag: string | null;
};

/**
 * Task mode runs prompts or decisions to produce outputs. Evaluator mode
 * judges outputs. Every instance on a page shares the same mode.
 */
export type PlaygroundMode = "task" | "evaluator";

/**
 * The task type shown in the task menu. It determines the playground mode
 * and the instance's data: decision tasks hold a decision prompt and model.
 * New task types are added here and in the mode mapping.
 */
export type PlaygroundTaskType = "prompt" | "decision" | "evaluator";

export type PlaygroundEvaluatorTaskKind = "LLM" | "CODE";

/** The executable half of a code evaluator task. */
export type PlaygroundEvaluatorTaskCode = {
  language: CodeEvaluatorLanguage;
  sourceCode: string;
  sandboxConfigId: string | null;
};

/**
 * The saved evaluator an evaluator task was loaded from, or that its last
 * save produced. Both ids are null for a draft that has never been saved.
 */
export type PlaygroundEvaluatorTaskSource = {
  evaluatorId: string | null;
  datasetEvaluatorId: string | null;
  /** The project binding the task was opened from; its mapping is what the task carries. */
  projectEvaluatorId: string | null;
};

/**
 * An evaluator draft edited in a playground instance. For an LLM evaluator
 * the judge prompt is the instance's own template, model and prompt
 * reference; this holds everything else the evaluator editor owns.
 */
export type PlaygroundEvaluatorTask = {
  kind: PlaygroundEvaluatorTaskKind;
  /** The evaluator store's globalName. */
  name: string;
  description: string;
  outputConfigs: AnnotationConfig[];
  inputMapping: EvaluatorInputMapping;
  /** LLM only. */
  includeExplanation: boolean;
  code: PlaygroundEvaluatorTaskCode | null;
  source: PlaygroundEvaluatorTaskSource;
  /** The evaluator content key captured by the last save, for the "Saved" status. */
  savedContentKey: string | null;
};

/**
 * A prompt, decision, or evaluator task. The type determines its data and
 * playground mode; every instance on a page shares that mode.
 */
export type PlaygroundTask =
  | { type: "prompt" }
  | { type: "decision" }
  | { type: "evaluator"; evaluator: PlaygroundEvaluatorTask };

/**
 * Where a new (or replacement) instance comes from. Saved prompts and
 * evaluators are fetched after the instance exists, see
 * {@link PlaygroundInstance.loadingSource}.
 */
export type PlaygroundInstanceSource =
  | { type: "duplicate" }
  | {
      type: "new";
      taskType: "prompt" | "decision";
    }
  | {
      type: "new";
      taskType: "evaluator";
      evaluatorKind: PlaygroundEvaluatorTaskKind;
    }
  | {
      type: "prompt";
      promptId: string;
      promptVersionId?: string | null;
      tagName?: string | null;
    }
  | {
      type: "decision";
      decisionId: string;
      decisionVersionId?: string | null;
      tagName?: string | null;
    }
  | { type: "evaluator"; evaluatorId: string }
  | { type: "datasetEvaluator"; datasetEvaluatorId: string }
  | { type: "projectEvaluator"; projectEvaluatorId: string };

/** A source that names a saved entity, so its content has to be fetched. */
export type PlaygroundInstanceLoadingSource = Exclude<
  PlaygroundInstanceSource,
  { type: "duplicate" | "new" }
>;

export type PlaygroundRepetitionStatus =
  | "notStarted"
  | "pending" // awaiting first token in streaming mode or awaiting response in non-streaming mode
  | "streamInProgress" // only in streaming mode
  | "finished"; // includes error states

type ToolCallId = string;

export type PlaygroundRepetition = {
  output: ChatMessage[] | string | null;
  toolCalls: Record<ToolCallId, PartialOutputToolCall>;
  spanId: string | null;
  traceId?: string | null;
  error: PlaygroundError | null;
  status: PlaygroundRepetitionStatus;
};

/** Cost and token figures a finished span reported for one run. */
export type PlaygroundRunUsage = {
  cost: number | null;
  tokenCount: number | null;
};

/** One run's usage in the session ledger, with the instance it belongs to. */
export type PlaygroundSessionRunUsage = PlaygroundRunUsage & {
  instanceId: number;
};

/** Running totals over a set of runs' usage. */
export type PlaygroundUsageTotals = {
  costSum: number;
  costCount: number;
  tokenCountSum: number;
  tokenCountCount: number;
};

/**
 * Tracks progress of experiment runs over a dataset
 */
export type ExperimentRunProgress = {
  /**
   * Total number of experiment runs expected (exampleCount * repetitions)
   */
  totalRuns: number;
  /**
   * Number of runs completed successfully
   */
  runsCompleted: number;
  /**
   * Number of runs that failed with errors
   */
  runsFailed: number;
  /**
   * Total number of evaluations expected (exampleCount * repetitions * evaluatorCount)
   */
  totalEvals: number;
  /**
   * Number of evaluations completed
   */
  evalsCompleted: number;
  /**
   * Number of evaluations that failed
   */
  evalsFailed: number;
};

/**
 * Experiment metadata associated with a playground instance.
 * Couples the experiment ID with whether it is ephemeral so they
 * are always set and cleared together.
 */
export type PlaygroundInstanceExperiment = {
  id: string;
  isEphemeral: boolean;
};

/** A saved decision version a decision instance is tied to. */
export type PlaygroundInstanceDecision = {
  id: string;
  name: string;
  versionId: string;
  /** The tag the version was loaded by or saved with, if any. */
  tag: string | null;
};

/**
 * A single instance of the playground that has
 * - a template
 * - tools
 * - output the output of running the playground or the initial data loaded from a span or dataset
 */
export interface PlaygroundInstance {
  /** Preserve chat configuration while the instance is a decision. */
  llmModel?: ModelConfig;
  /**
   * The decision prompt this instance runs when its task is a decision. Each instance owns its own, like a prompt, so instances can be
   * compared and mixed with chat instances.
   */
  decisionPrompt?: DecisionPromptDraft | null;
  /**
   * The decision prompt the latest run used. Its output is read against
   * this, not the draft, so editing the draft never relabels an old result.
   */
  decisionRunRequest?: DecisionPromptDraft | null;
  /**
   * An ID to uniquely identify the instance
   */
  id: number;
  template: PlaygroundTemplate;
  tools: Tool[];
  /**
   * How the LLM should choose the tool to use (canonical, provider-agnostic).
   * @default { type: "ZERO_OR_MORE" } (auto)
   */
  toolChoice?: CanonicalToolChoice | null;
  model: ModelConfig;
  repetitions: Record<number, PlaygroundRepetition | undefined>;
  activeRunId: number | null;
  /**
   * The experiment associated with the last playground run on this instance, if any.
   * Contains both the experiment ID and whether it is ephemeral (temporary).
   * Ephemeral experiments are created when recording is off and will be cleaned up
   * by the server — they should not be surfaced in the UI (e.g. "View Experiment" links).
   */
  experiment?: PlaygroundInstanceExperiment | null;
  /**
   * Details about the prompt hub prompt associated with the instance, if any
   */
  prompt?: PlaygroundInstancePrompt | null;
  /**
   * The saved decision version the instance's decision prompt was loaded
   * from or last saved as, if any
   */
  decision?: PlaygroundInstanceDecision | null;
  /**
   * The selected repetition number for the instance
   */
  selectedRepetitionNumber: number;
  /**
   * Progress tracking for experiment runs over a dataset
   */
  experimentRunProgress?: ExperimentRunProgress | null;
  /**
   * What the instance holds: a prompt, a decision, or an evaluator draft.
   */
  task: PlaygroundTask;
  /**
   * The saved prompt or evaluator being fetched into this instance, set by
   * addInstance/replaceInstance for a saved source and cleared by
   * loadInstance once its content has landed.
   */
  loadingSource?: PlaygroundInstanceLoadingSource | null;
}

/**
 * All actions for a playground instance must contain the id of the instance
 */
interface PlaygroundInstanceActionParams {
  playgroundInstanceId: number;
}

export interface AddMessageParams extends PlaygroundInstanceActionParams {
  /**
   * If not provided, a default empty message will be added
   */
  messages?: ChatMessage[];
}

export interface PlaygroundProps {
  /**
   * How the LLM API should be invoked. Distinguishes between chat and text_completion.
   * @see https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-spans/
   * @default "chat"
   */
  operationType: GenAIOperationType;
  /**
   * The input to all the playground instances
   */
  input: PlaygroundInput;
  /**
   * The current playground instances(s)
   * Defaults to a single instance until a second instance is added
   */
  instances: Array<PlaygroundInstance>;
  /**
   * The current template format for all instances
   * @default "MUSTACHE"
   */
  templateFormat: TemplateFormat;
  /**
   * Whether or not to use streaming
   * @default true
   */
  streaming: boolean;
  /**
   * The number of repetitions for the playground
   * @default 1
   */
  repetitions: number;
  /**
   * Whether to record (persist) experiments or create ephemeral ones
   * @default true
   */
  recordExperiments: boolean;
  /**
   * The dataset examples the active run covers, or null for every example
   * of the dataset. A row's play button runs the tasks on that one example.
   * @default null
   */
  runExampleIds: readonly string[] | null;
  /**
   * Name/description/metadata to apply to the experiments created by the next
   * dataset-backed run. Applied identically to every comparison instance and
   * cleared once the run consumes it.
   * @default null
   */
  nextExperimentScaffold: ExperimentScaffold | null;
}

/**
 * A dot-notation path prefix for template variables per mode, or null for the
 * example root. Prompt and decision tasks start at "input", so
 * {{query}} resolves to input.query of the dataset example; evaluator tasks
 * start at the root, where an evaluator's input mapping addresses input,
 * output and metadata.
 */
const TemplateVariablesPathByModeSchema = z.object({
  task: z.string().nullable(),
  evaluator: z.string().nullable(),
});

export const PlaygroundStateByDatasetIdSchema = z.record(
  z.string(),
  z.object({
    /**
     * Dot-notation path to messages in dataset example input to append to prompt.
     * When set, messages at this path will be appended to the playground prompt
     * after template variables are applied.
     * @example "messages" or "input_messages"
     * @default null
     */
    appendedMessagesPath: z.string().nullish(),
    /**
     * The maximum number of tasks/evals that will be run concurrently.
     * @default 10
     */
    maxConcurrency: z.number().int().min(1).max(100).default(10),
    /**
     * Optional name for experiments created by the next dataset-backed run.
     * Empty/null falls back to the server-generated playground experiment name.
     */
    experimentName: z.string().nullish(),
    /**
     * Optional description for experiments created by the next dataset-backed run.
     */
    experimentDescription: z.string().nullish(),
    /**
     * Where each mode reads its template variables from when running
     * over the dataset; see {@link TemplateVariablesPathByModeSchema}.
     */
    templateVariablesPathByMode: TemplateVariablesPathByModeSchema,
    /**
     * Available paths for template variable autocomplete.
     * These are extracted from dataset examples and cached per dataset.
     * Not persisted - computed at runtime when dataset is loaded.
     */
    availablePaths: z.array(z.string()).optional(),
  })
);

export type PlaygroundStateByDatasetId = z.infer<
  typeof PlaygroundStateByDatasetIdSchema
>;

export type InitialPlaygroundState = Partial<PlaygroundProps> & {
  modelConfigByProvider: ModelConfigByProvider;
  datasetId?: string | null;
  stateByDatasetId?: PlaygroundStateByDatasetId;
  selectedDatasetEvaluatorIds?: string[];
  /**
   * The user's preferred default model provider. Used as a bootstrap default
   * when no instance has been previously configured. Falls through to the
   * hardcoded {@link DEFAULT_MODEL_PROVIDER} when undefined.
   */
  defaultModelProvider?: ModelProvider;
  /**
   * The user's preferred default model name. Used as a bootstrap default
   * when no instance has been previously configured for the chosen provider.
   * Falls through to the hardcoded {@link DEFAULT_MODEL_NAME} when undefined.
   */
  defaultModelName?: string;
};

/**
 * A chat completion template, with normalized message ids
 *
 * The chat template only contains references to message ids, which are normalized to be unique
 * and stored elsewhere in the state
 */
export type PlaygroundNormalizedChatTemplate = Omit<
  PlaygroundChatTemplate,
  "messages"
> & {
  messageIds: number[];
};

/**
 * A playground instance, with normalized chat completion template messages
 * and a normalized decision prompt
 */
export type PlaygroundNormalizedInstance = Omit<
  PlaygroundInstance,
  "template" | "decisionPrompt"
> & {
  template: PlaygroundTextCompletionTemplate | PlaygroundNormalizedChatTemplate;
  /**
   * The id of the instance's decision prompt in `allInstanceDecisionPrompts`,
   * if it has one. Like a message id, it is unique across all instances.
   */
  decisionPromptId?: number | null;
};

export interface PlaygroundState extends Omit<PlaygroundProps, "instances"> {
  instances: Array<PlaygroundNormalizedInstance>;

  /**
   * A map of message id to message
   *
   * message ids must be globally unique across all instances
   */
  allInstanceMessages: Record<number, ChatMessage>;

  /**
   * Per-message revision bumped only by external programmatic edits that need
   * to reset the uncontrolled prompt editor. Normal typing does not update it.
   */
  externallyUpdatedMessageRevisionById: Record<number, number>;

  /**
   * Per-tool revision bumped only by external programmatic edits (e.g. PXI's
   * playground.prompt.tools.write) that need to reset the uncontrolled tool editor. Normal
   * typing in the editor does not update it.
   */
  externallyUpdatedToolRevisionById: Record<number, number>;

  /**
   * Per-decision-prompt revision bumped only by external programmatic edits
   * (e.g. PXI's evaluators.decision.edit) that need to reset the uncontrolled
   * state and question editors. Normal typing does not update it.
   */
  externallyUpdatedDecisionPromptRevisionById: Record<number, number>;

  /**
   * A map of decision prompt id to decision prompt
   *
   * decision prompt ids must be globally unique across all instances
   */
  allInstanceDecisionPrompts: Record<number, DecisionPromptDraft>;

  /**
   * A map of instance id to whether the instance is dirty
   */
  dirtyInstances: Record<number, boolean>;

  /**
   * The usage of every run in this playground session, keyed by span id so a
   * rerun of the same repetition is a new entry rather than a replacement.
   * The source of truth for the session totals in the page header. Never
   * persisted.
   */
  sessionRunUsageBySpanId: Record<string, PlaygroundSessionRunUsage>;

  /**
   * A map of dataset id to the playground state for that dataset
   */
  stateByDatasetId: PlaygroundStateByDatasetId;

  /**
   * Initial evaluator IDs from experiment rehydration, or null if not from an experiment.
   * Used by PlaygroundDatasetSection to restrict the initial evaluator selection.
   */
  initialSelectedDatasetEvaluatorIds: string[] | null;

  /**
   * The id of the dataset currently being used
   * @default null
   */
  datasetId: string | null;
  /**
   * Setter for the dataset id
   * @param datasetId the id of the dataset to set
   */
  setDatasetId: (datasetId: string | null) => void;

  /**
   * Setter for the invocation mode
   * @param operationType
   */
  setOperationType: (operationType: GenAIOperationType) => void;
  /**
   * The input for the playground. Setting a datasetId will cause the playground to use the dataset as input
   * The variablesValueCache will be set and maintained even when switching between dataset and manual input
   * This allows the user to switch between dataset and manual input without losing the manual input values
   */
  input: PlaygroundInput;
  /**
   * Sets the input for the playground
   */
  setInput: (input: PlaygroundInput) => void;
  /**
   * Add a comparison instance to the playground, built from `source`.
   * A saved prompt or evaluator source leaves the new instance with a
   * `loadingSource` until {@link loadInstance} lands its content.
   * @returns the new instance's id, or null when nothing could be added
   */
  addInstance: (source: PlaygroundInstanceSource) => number | null;
  /**
   * Swap an instance for a fresh one built from `source`, in the same
   * position. Used to change an instance's task, including its kind.
   * @returns the replacement's id, or null when the instance was not found
   */
  replaceInstance: (params: {
    instanceId: number;
    source: PlaygroundInstanceSource;
  }) => number | null;
  /**
   * Land fetched content in an instance: its template, model, prompt
   * reference and task. Clears `loadingSource` and the dirty flag.
   */
  loadInstance: (params: {
    instanceId: number;
    instance: Omit<PlaygroundInstance, "id">;
  }) => void;
  /**
   * Delete a specific instance of the playground
   * @param instanceId the instance to delete
   */
  deleteInstance: (instanceId: number) => void;
  /**
   * Add a copy of one instance right after it, with fresh ids and no runs.
   */
  /**
   * Insert a copy of the instance right after it. Returns the copy's id, or
   * null when no instance has the given id.
   */
  duplicateInstance: (instanceId: number) => number | null;
  /**
   * Add a message to a playground instance
   */
  addMessage: (params: AddMessageParams) => void;
  /**
   * Update a message in a playground instance
   */
  updateMessage: (params: {
    instanceId: number;
    messageId: number;
    patch: Partial<ChatMessage>;
  }) => void;
  /**
   * Delete a message from a playground instance
   */
  deleteMessage: (params: { instanceId: number; messageId: number }) => void;

  /**
   * Update an instance of the playground
   */
  updateInstance: (params: {
    instanceId: number;
    patch: Partial<PlaygroundNormalizedInstance>;
    /**
     * Should this update mark the instance as dirty?
     *
     * null means the dirty state should not be changed
     */
    dirty: boolean | null;
  }) => void;
  /**
   * Bump the external-update revision for the given tool ids so their
   * uncontrolled editors remount and pick up programmatic changes. Call only
   * for external edits (e.g. PXI writes), never for local typing.
   */
  markToolsExternallyUpdated: (toolIds: number[]) => void;
  /**
   * Bump the external-update revision for a decision prompt so its
   * uncontrolled editors remount and pick up programmatic changes. Call only
   * for external edits (e.g. PXI writes), never for local typing.
   */
  markDecisionPromptExternallyUpdated: (decisionPromptId: number) => void;
  /**
   * Replace the canonical invocation config for a model wholesale. Used for
   * bulk hydration (saved prompt loads, span replay).
   */
  updateInstanceModelInvocationParameters: (params: {
    instanceId: number;
    invocationParameters: ProviderInvocationConfig;
  }) => void;
  /**
   * Set a single user-facing leaf on the canonical invocation config. Passing
   * `value === undefined` clears the leaf when possible. Cross-field
   * invariants are enforced inside the adapter's `writeField`.
   */
  setInvocationParameterField: (params: {
    instanceId: number;
    fieldName: string;
    value: unknown;
  }) => void;
  /**
   * Update the supported invocation parameters for a model
   */
  /**
   * Reconcile invocation parameters against the static frontend spec table when the model
   * or OpenAI API type changes (replaces the former GraphQL `modelInvocationParameters` fetch).
   */
  syncInvocationParametersWithSpecs: (params: {
    instanceId: number;
    modelConfigByProvider: ModelConfigByProvider;
  }) => void;
  /**
   * Update an instances model provider, transforming various aspects about the instance to fit the new provider if possible
   * Also attempts to use the saved model configurations for providers as the default parameters for the new provider
   */
  updateProvider: (params: {
    instanceId: number;
    provider: ModelProvider;
    /**
     * The saved model configurations for providers. These will be used as the default parameters for the new provider if the provider is changed
     */
    modelConfigByProvider: ModelConfigByProvider;
  }) => void;
  /**
   * Set the response format for an instance in canonical form.
   */
  setResponseFormat: (params: {
    instanceId: number;
    responseFormat: CanonicalResponseFormat;
  }) => void;
  /**
   * Clear the response format for an instance.
   */
  deleteResponseFormat: (params: { instanceId: number }) => void;
  /**
   * Update an instance's model configuration excluding the provider and invocation parameters
   */
  updateModel: (params: {
    instanceId: number;
    patch: Partial<Omit<ModelConfig, "provider" | "invocationParameters">>;
  }) => void;
  /**
   * Run the playground instances: all of them, or only `instanceIds`; over
   * the whole dataset, or only `exampleIds` (a row's play button).
   */
  runPlaygroundInstances: (
    instanceIds?: readonly number[],
    options?: { exampleIds?: readonly string[] }
  ) => void;
  /**
   * Cancel all the active playground Instances
   */
  cancelPlaygroundInstances: () => void;
  /**
   * Mark a given playground instance as completed
   */
  markPlaygroundInstanceComplete: (instanceId: number) => void;
  /**
   * Set the template form  at for all instances
   */
  setTemplateFormat: (templateFormat: TemplateFormat) => void;
  /**
   * Set the value of a variable in the input
   */
  setVariableValue: (key: string, value: string) => void;
  /**
   * Replace one instance's decision prompt and mark the instance dirty.
   * Only the prompt's entry in `allInstanceDecisionPrompts` changes, so
   * typing in a decision leaves `instances` as it is.
   */
  updateDecisionPrompt: (params: {
    instanceId: number;
    request: DecisionPromptDraft;
  }) => void;
  /**
   * Set multiple variable values in the input
   */
  setVariableValues: (values: { key: string; value: string }[]) => void;
  /**
   * Whether decisions read a variable's value as text even when it parses
   * as JSON; see {@link PlaygroundInput.variablesReadAsText}.
   */
  setVariableReadAsText: (params: {
    name: string;
    isReadAsText: boolean;
  }) => void;
  /**
   * set the streaming mode for the playground
   */
  setStreaming: (streaming: boolean) => void;
  /**
   * set the repetitions for the playground
   */
  setRepetitions: (repetitions: number) => void;
  /**
   * set whether to record experiments
   */
  setRecordExperiments: (recordExperiments: boolean) => void;
  /**
   * Stage the name/description/metadata for the experiments created by the next
   * dataset-backed run. Passing null clears any staged scaffold.
   */
  setNextExperimentScaffold: (
    nextExperimentScaffold: ExperimentScaffold | null
  ) => void;
  /** Return the staged scaffold and clear it. */
  consumeNextExperimentScaffold: () => ExperimentScaffold | null;
  /**
   * Set the max concurrency for experiment execution
   */
  setMaxConcurrency: ({
    maxConcurrency,
    datasetId,
  }: {
    maxConcurrency: number;
    datasetId: string;
  }) => void;
  /**
   * Set the name applied to experiments created by the next dataset-backed run.
   */
  setExperimentName: ({
    experimentName,
    datasetId,
  }: {
    experimentName: string | null;
    datasetId: string;
  }) => void;
  /**
   * Set the description applied to experiments created by the next dataset-backed run.
   */
  setExperimentDescription: ({
    experimentDescription,
    datasetId,
  }: {
    experimentDescription: string | null;
    datasetId: string;
  }) => void;
  /**
   * Set the appended messages path
   */
  setAppendedMessagesPath: ({
    path,
    datasetId,
  }: {
    path: string | null;
    datasetId: string;
  }) => void;
  /**
   * Set the template variables path one mode uses for dataset
   * experiments; the other mode's path is left alone.
   */
  setTemplateVariablesPath: ({
    templateVariablesPath,
    datasetId,
    mode,
  }: {
    templateVariablesPath: string | null;
    datasetId: string;
    mode: PlaygroundMode;
  }) => void;
  /**
   * Set the available paths for template variable autocomplete.
   * These are extracted from dataset examples.
   */
  setAvailablePaths: ({
    availablePaths,
    datasetId,
  }: {
    availablePaths: string[];
    datasetId: string;
  }) => void;
  /**
   * Set the dirty state of an instance
   */
  setDirty: (instanceId: number, dirty: boolean) => void;
  /**
   * Unlink an instance from its saved prompt while keeping its template.
   * The dirty state is left alone so unsaved edits stay flagged as unsaved.
   */
  detachPrompt: (instanceId: number) => void;
  /**
   * Set the selected repetition number for an instance, which controls the currently displayed repetition
   */
  setSelectedRepetitionNumber: (
    instanceId: number,
    repetitionNumber: number
  ) => void;
  /**
   * Append a content chunk to the output of an instance
   */
  appendRepetitionOutput: (
    instanceId: number,
    repetitionNumber: number,
    content: string
  ) => void;
  /**
   * Set the error for a repetition
   */
  setRepetitionError: (
    instanceId: number,
    repetitionNumber: number,
    error: PlaygroundError
  ) => void;
  /**
   * Set the span id for a repetition
   */
  setRepetitionSpanId: (
    instanceId: number,
    repetitionNumber: number,
    spanId: string
  ) => void;
  /**
   * Set the trace id for a repetition
   */
  setRepetitionTraceId: (
    instanceId: number,
    repetitionNumber: number,
    traceId: string
  ) => void;
  /**
   * Record finished runs' cost and token figures in the session ledger.
   * Writing the same span id again replaces its entry, so duplicate
   * deliveries do not inflate the totals.
   */
  recordSessionRunUsages: (
    runs: Array<{
      spanId: string;
      instanceId: number;
      usage: PlaygroundRunUsage;
    }>
  ) => void;
  /**
   * Set the status for a repetition
   */
  setRepetitionStatus: (
    instanceId: number,
    repetitionNumber: number,
    status: PlaygroundRepetitionStatus
  ) => void;
  /**
   * Add a partial tool call to a repetition
   * If the tool call already exists, it will be updated with the new arguments
   * If the tool call does not exist, it will be added
   */
  addRepetitionPartialToolCall: (
    instanceId: number,
    repetitionNumber: number,
    toolCall: PartialOutputToolCall
  ) => void;
  /**
   * Set the tool calls for a repetition
   */
  setRepetitionToolCalls: (
    instanceId: number,
    repetitionNumber: number,
    toolCalls: PartialOutputToolCall[]
  ) => void;
  /**
   * Clears all repetitions for an instance
   */
  clearRepetitions: (instanceId: number) => void;
  /**
   * Initialize experiment run progress for an instance
   */
  initExperimentRunProgress: (
    instanceId: number,
    progress: ExperimentRunProgress
  ) => void;
  /**
   * Increment the number of completed runs for an instance
   */
  incrementRunsCompleted: (instanceId: number) => void;
  /**
   * Increment the number of failed runs for an instance
   */
  incrementRunsFailed: (instanceId: number) => void;
  /**
   * Increment the number of completed evaluations for an instance
   */
  incrementEvalsCompleted: (instanceId: number) => void;
  /**
   * Increment the number of failed evaluations for an instance
   */
  incrementEvalsFailed: (instanceId: number) => void;
  /**
   * Clear experiment run progress for an instance
   */
  clearExperimentRunProgress: (instanceId: number) => void;
  /**
   * Set the experiment for an instance. Pass null to clear.
   */
  setInstanceExperiment: (
    instanceId: number,
    experiment: PlaygroundInstanceExperiment | null
  ) => void;
}
