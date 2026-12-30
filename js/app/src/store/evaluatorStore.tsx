import mergeWith from "lodash/mergeWith";
import invariant from "tiny-invariant";
import { createStore } from "zustand";
import { devtools } from "zustand/middleware";

import { dropOtherRecordKindPathMappings } from "@phoenix/components/evaluators/evaluatorBoundVariables";
import { DEFAULT_EVALUATOR_TEMPLATE } from "@phoenix/components/evaluators/templates/defaultEvaluatorTemplate";
import type {
  ClassificationChoice,
  ClassificationEvaluatorAnnotationConfig,
  ContinuousEvaluatorAnnotationConfig,
  DatasetEvaluatorMappingSource,
  EvaluatorInputMapping,
  EvaluatorKind,
  EvaluatorMappingSource,
  EvaluatorMappingSourceField,
  EvaluatorRecordKind,
  EvaluatorOptimizationDirection,
  FreeformEvaluatorAnnotationConfig,
} from "@phoenix/types";
import type { DeepPartial } from "@phoenix/typeUtils";
import { isStringKeyedObject } from "@phoenix/typeUtils";
import { compressObject } from "@phoenix/utils/objectUtils";

/**
 * Union type for annotation configs (categorical, continuous, or freeform).
 */
export type AnnotationConfig =
  | ClassificationEvaluatorAnnotationConfig
  | ContinuousEvaluatorAnnotationConfig
  | FreeformEvaluatorAnnotationConfig;

/** A mapping source and the kind of record it describes, one member per record kind. */
export type EvaluatorMappingSourceState = {
  [TRecordKind in EvaluatorRecordKind]: {
    recordKind: TRecordKind;
    source: EvaluatorMappingSource<TRecordKind>;
    /** Set while the source stands in for a record that isn't loaded. */
    isPlaceholder?: boolean;
  };
}[EvaluatorRecordKind];

/**
 * The task output is one sample shared by every example, since a dataset holds
 * no task output until an experiment runs; the other fields are the example's
 * own and edited per example.
 */
export type DatasetExampleEdits = {
  taskOutput: DatasetEvaluatorMappingSource["output"];
  fieldsByExampleKey: Partial<
    Record<string, Partial<DatasetEvaluatorMappingSource>>
  >;
};

export type EvaluatorStoreProps = {
  datasetEvaluator?: {
    id: string;
  };
  evaluator: {
    id?: string;
    /** The global/internal name of the base evaluator (e.g., "hallucination") */
    globalName: string;
    /** The user-facing name for this dataset evaluator instance */
    name: string;
    inputMapping: EvaluatorInputMapping;
    kind: EvaluatorKind;
    description: string;
    isBuiltin: boolean;
    includeExplanation: boolean;
    /**
     * What each input should hold, keyed by input name: a prompt variable or
     * a code parameter. Saved as the descriptions of the evaluator's input
     * schema. Kept for inputs the source no longer declares, so one that is
     * removed and typed back keeps its text; the save sends only the declared
     * ones.
     */
    inputDescriptions: Record<string, string>;
  };
  /**
   * Array of output configurations for multi-output evaluators.
   * Each config defines an annotation that the evaluator will produce.
   */
  outputConfigs: AnnotationConfig[];
  dataset?: {
    id: string;
    readonly: boolean;
    selectedExampleId: string | null;
    selectedSplitIds: string[];
  };
  /**
   * Edits to the dataset's examples on the test bench, made by the author or
   * by PXI. Only the bench's tests see them.
   */
  datasetExampleEdits?: DatasetExampleEdits;
  evaluatorMappingSource: EvaluatorMappingSourceState;
  /** The key of the bench row the mapping source was bound from, if any. */
  evaluatorMappingSourceRecordKey?: string | null;
  showPromptPreview: boolean;
  /** The variable whose mapping path is being edited, if any. */
  focusedMappingVariable?: string | null;
  /**
   * Bumped when the mapping is replaced from outside the mapping rows, such
   * as by PXI. The rows read the store once when they mount, so they key on
   * this to rebuild from the new mapping instead of writing their stale one
   * back on the next edit.
   */
  inputMappingRevision?: number;
};

export type EvaluatorStoreActions = {
  /** Sets the global/internal name of the base evaluator. */
  setEvaluatorGlobalName: (globalName: string) => void;
  /** Sets the user-facing name for this dataset evaluator instance. */
  setEvaluatorName: (name: string) => void;
  /** Sets the description of the evaluator. */
  setEvaluatorDescription: (description: string) => void;
  /** Sets what one input should hold; empty text removes the description. */
  setInputDescription: (name: string, description: string) => void;
  /** Sets whether the evaluator should include an explanation in its output. */
  setIncludeExplanation: (includeExplanation: boolean) => void;
  /** Sets a single path mapping entry by key. */
  setInputMappingPath: (path: string, value: string) => void;
  /** Sets a single literal mapping entry by key. */
  setInputMappingLiteral: (literal: string, value: string) => void;
  /** Replaces the entire path mapping object. */
  setPathMapping: (pathMapping: EvaluatorInputMapping["pathMapping"]) => void;
  /** Replaces the entire literal mapping object. */
  setLiteralMapping: (
    literalMapping: EvaluatorInputMapping["literalMapping"]
  ) => void;
  /**
   * Replaces the mapping from outside the mapping rows and bumps
   * `inputMappingRevision` so they rebuild from it. Callers skip a mapping
   * equal to the current one, so the rows don't rebuild for nothing.
   */
  replaceInputMapping: (inputMapping: EvaluatorInputMapping) => void;
  /** Sets the dataset configuration for the evaluator. */
  setDataset: (dataset: EvaluatorStoreProps["dataset"]) => void;
  /** Sets the dataset ID, or clears the dataset if null. */
  setDatasetId: (datasetId: string | null) => void;
  /**
   * Sets the evaluator mapping source data (input, output, reference) as a
   * record of the kind the caller declares it to be.
   *
   * Span and session sources are structurally identical, so a payload alone
   * cannot say which record it came from. The caller binding one knows — a run
   * list binds the kind of record it renders, a draft tool binds the kind it
   * was authored against — so the record kind travels with the payload rather
   * than being read back off whatever the store happens to hold.
   */
  setEvaluatorMappingSource: <
    TRecordKind extends EvaluatorRecordKind,
  >(evaluatorMappingSource: {
    recordKind: TRecordKind;
    source: EvaluatorMappingSource<TRecordKind>;
    /** The bench row the source was bound from; omitted for any other source. */
    recordKey?: string | null;
    /** Set when the source stands in for a record that isn't loaded. */
    isPlaceholder?: boolean;
  }) => void;
  /**
   * Replaces the test payload, as PXI does. On a dataset bench the payload
   * becomes an edit of the example the mapping source is bound to, so the
   * bench shows and tests it; elsewhere it replaces the mapping source.
   */
  setTestPayload: (source: EvaluatorMappingSource) => void;
  /** Edits one field of a dataset example on the bench. */
  setDatasetExampleField: (params: {
    exampleKey: string;
    field: keyof DatasetEvaluatorMappingSource;
    value: Record<string, unknown>;
  }) => void;
  /**
   * Sets the record kind and resets the mapping source to its default. Span
   * and session sources look alike, so callers that change the evaluated
   * target must call this. Switching between span, trace and session also
   * drops paths into metadata the new kind doesn't have.
   */
  setEvaluatorRecordKind: (recordKind: EvaluatorRecordKind) => void;
  /** Sets a single field of the evaluator mapping source. */
  setEvaluatorMappingSourceField: (
    params: {
      [TRecordKind in EvaluatorRecordKind]: {
        recordKind: TRecordKind;
        field: EvaluatorMappingSourceField<TRecordKind>;
        value: Record<string, unknown>;
      };
    }[EvaluatorRecordKind]
  ) => void;
  /** Sets the currently selected example ID within the dataset. */
  setSelectedExampleId: (selectedExampleId?: string | null) => void;
  /** Sets the selected split IDs for filtering dataset examples. */
  setSelectedSplitIds: (selectedSplitIds: string[]) => void;
  /** Sets whether to show the prompt preview panel. */
  setShowPromptPreview: (showPromptPreview: boolean) => void;
  /** Sets which variable's mapping path is being edited. */
  setFocusedMappingVariable: (focusedMappingVariable: string | null) => void;

  // Multi-output config CRUD actions
  /** Adds a new output config to the array. */
  addOutputConfig: (config: AnnotationConfig) => void;
  /** Removes an output config at the specified index. */
  removeOutputConfig: (index: number) => void;
  /** Updates an output config at the specified index with partial updates. */
  updateOutputConfig: (
    index: number,
    updates: Partial<AnnotationConfig>
  ) => void;
  /** Replaces all output configs with a new array. */
  setOutputConfigs: (configs: AnnotationConfig[]) => void;
  /** Sets the name of the output config at a specific index. */
  setOutputConfigNameAtIndex: (index: number, name: string) => void;
  /** Sets the optimization direction of the output config at a specific index. */
  setOutputConfigOptimizationDirectionAtIndex: (
    index: number,
    optimizationDirection: EvaluatorOptimizationDirection
  ) => void;
  /** Sets the threshold of the output config at a specific index. */
  setOutputConfigThresholdAtIndex: (
    index: number,
    threshold: number | null
  ) => void;
  /** Sets the lower bound of the output config at a specific index. */
  setOutputConfigLowerBoundAtIndex: (
    index: number,
    lowerBound: number | null
  ) => void;
  /** Sets the upper bound of the output config at a specific index. */
  setOutputConfigUpperBoundAtIndex: (
    index: number,
    upperBound: number | null
  ) => void;
  /** Sets the classification choices for the output config at a specific index. */
  setOutputConfigValuesAtIndex: (
    index: number,
    values: ClassificationChoice[]
  ) => void;
  /** Registers a sub-form's trigger function for validation on submit. Returns an unregister callback. */
  registerValidator: (
    key: string,
    trigger: () => Promise<boolean>
  ) => () => void;
  /** Triggers validation on all registered sub-forms. Returns true if all are valid. */
  validateAll: () => Promise<boolean>;
};

export type EvaluatorStore = EvaluatorStoreProps & EvaluatorStoreActions;

/**
 * Default value for the evaluator mapping source.
 */
export const EVALUATOR_MAPPING_SOURCE_DEFAULT: EvaluatorMappingSource<"dataset"> =
  {
    input: {},
    output: {
      messages: [
        {
          role: "assistant",
          content: "[SAMPLE] Replace this with your actual task output format",
          tool_calls: [
            {
              function: {
                name: "example_function",
                arguments: '{"param": "example_value"}',
              },
            },
          ],
        },
      ],
      available_tools: [
        {
          type: "function",
          function: {
            name: "example_function",
            description: "[SAMPLE] Example tool definition",
            parameters: {
              type: "object",
              properties: {
                param: {
                  type: "string",
                  description: "Example parameter",
                },
              },
              required: ["param"],
            },
          },
        },
      ],
    },
    reference: {},
    metadata: {},
  };

export const SPAN_EVALUATOR_MAPPING_SOURCE_DEFAULT: EvaluatorMappingSource<"span"> =
  {
    input: {},
    output: {},
    metadata: {},
  };

/** Stands in until a recorded session's server-computed context arrives. */
export const SESSION_EVALUATOR_MAPPING_SOURCE_DEFAULT: EvaluatorMappingSource<"session"> =
  {
    input: "",
    output: "",
    metadata: {},
  };

export const TRACE_EVALUATOR_MAPPING_SOURCE_DEFAULT: EvaluatorMappingSource<"trace"> =
  {
    input: "",
    output: "",
    metadata: {},
  };

/**
 * How each record kind reads a payload declared to be one of its records: its
 * own fields, validated against its own vocabulary and nothing else.
 *
 * Metadata a record kind cannot vouch for — an agent-authored payload, a
 * context built for another record kind — is dropped for that record kind's
 * empty metadata rather than read under a vocabulary it does not speak.
 */
const READ_MAPPING_SOURCE_BY_RECORD_KIND: {
  [TRecordKind in EvaluatorRecordKind]: (
    source: EvaluatorMappingSource<TRecordKind>
  ) => EvaluatorMappingSource<TRecordKind>;
} = {
  dataset: ({ input, output, reference, metadata }) => ({
    input: isStringKeyedObject(input) ? input : {},
    output: isStringKeyedObject(output) ? output : {},
    reference: isStringKeyedObject(reference) ? reference : {},
    // An example's metadata is the author's own, so nothing marks it.
    metadata: isStringKeyedObject(metadata) ? metadata : {},
  }),
  span: ({ input, output, metadata }) => ({
    input,
    output,
    metadata:
      isStringKeyedObject(metadata) && isStringKeyedObject(metadata.attributes)
        ? metadata
        : {},
  }),
  trace: ({ input, output, metadata }) => ({
    input,
    output,
    metadata:
      isStringKeyedObject(metadata) &&
      isStringKeyedObject(metadata.trace_annotations)
        ? metadata
        : {},
  }),
  session: ({ input, output, metadata }) => ({
    input,
    output,
    metadata:
      isStringKeyedObject(metadata) && Array.isArray(metadata.turns)
        ? metadata
        : {},
  }),
};

/** Reads a payload as the record kind whoever bound it declared it to be. */
export function readEvaluatorMappingSource<
  TRecordKind extends EvaluatorRecordKind,
>({
  recordKind,
  source,
}: {
  recordKind: TRecordKind;
  source: EvaluatorMappingSource<TRecordKind>;
}): EvaluatorMappingSourceState {
  // The cast pairs a record kind with its own source; the compiler tracks that
  // only once `TRecordKind` is one record kind, which it is at every call site.
  return {
    recordKind,
    source: READ_MAPPING_SOURCE_BY_RECORD_KIND[recordKind](source),
  } as EvaluatorMappingSourceState;
}

const MAPPING_SOURCE_DEFAULT_BY_RECORD_KIND: {
  [TRecordKind in EvaluatorRecordKind]: EvaluatorMappingSource<TRecordKind>;
} = {
  dataset: EVALUATOR_MAPPING_SOURCE_DEFAULT,
  span: SPAN_EVALUATOR_MAPPING_SOURCE_DEFAULT,
  trace: TRACE_EVALUATOR_MAPPING_SOURCE_DEFAULT,
  session: SESSION_EVALUATOR_MAPPING_SOURCE_DEFAULT,
};

/** The mapping source a record kind starts from before any record is selected. */
export function defaultEvaluatorMappingSourceState(
  recordKind: EvaluatorRecordKind
): EvaluatorMappingSourceState {
  return {
    recordKind,
    source: MAPPING_SOURCE_DEFAULT_BY_RECORD_KIND[recordKind],
  } as EvaluatorMappingSourceState;
}

/**
 * Default value for the evaluator mapping source as a string.
 */
export const EVALUATOR_MAPPING_SOURCE_DEFAULT_STRING = JSON.stringify(
  EVALUATOR_MAPPING_SOURCE_DEFAULT,
  null,
  2
);

export const DEFAULT_DATASET_EXAMPLE_EDITS: DatasetExampleEdits = {
  taskOutput: EVALUATOR_MAPPING_SOURCE_DEFAULT.output,
  fieldsByExampleKey: {},
};

/**
 * Common default values for all evaluator kinds.
 */
export const DEFAULT_STORE_VALUES = {
  evaluator: {
    globalName: "",
    name: "",
    description: "",
    inputMapping: {
      literalMapping: {},
      pathMapping: {},
    },
    inputDescriptions: {},
    includeExplanation: true,
  },
  evaluatorMappingSource: {
    recordKind: "dataset",
    source: EVALUATOR_MAPPING_SOURCE_DEFAULT,
  },
  showPromptPreview: false,
  inputMappingRevision: 0,
  outputConfigs: [] as AnnotationConfig[],
} satisfies DeepPartial<EvaluatorStoreProps>;

/**
 * Default output config for LLM evaluators.
 */
const DEFAULT_LLM_OUTPUT_CONFIG: ClassificationEvaluatorAnnotationConfig = {
  ...DEFAULT_EVALUATOR_TEMPLATE.outputConfigs[0],
};

/**
 * Default values for LLM evaluators.
 */
export const DEFAULT_LLM_EVALUATOR_STORE_VALUES = {
  ...DEFAULT_STORE_VALUES,
  evaluator: {
    ...DEFAULT_STORE_VALUES.evaluator,
    kind: "LLM",
    isBuiltin: false,
  },
  outputConfigs: [DEFAULT_LLM_OUTPUT_CONFIG],
} satisfies EvaluatorStoreProps;

/**
 * Default values for DECISION evaluators. Their outputs derive from the
 * decision's questions, so they carry no output configs.
 */
export const DEFAULT_DECISION_EVALUATOR_STORE_VALUES = {
  ...DEFAULT_STORE_VALUES,
  evaluator: {
    ...DEFAULT_STORE_VALUES.evaluator,
    kind: "DECISION",
    isBuiltin: false,
  },
  outputConfigs: [],
} satisfies EvaluatorStoreProps;

/**
 * Default values for CODE evaluators.
 */
export const DEFAULT_CODE_EVALUATOR_STORE_VALUES = {
  ...DEFAULT_STORE_VALUES,
  evaluator: {
    ...DEFAULT_STORE_VALUES.evaluator,
    kind: "BUILTIN",
    isBuiltin: true,
  },
  outputConfigs: [],
} satisfies EvaluatorStoreProps;

export const createEvaluatorStore = (
  props: Partial<EvaluatorStoreProps> & { evaluator: { kind: EvaluatorKind } }
) => {
  /**
   * Registry of sub-form trigger functions for validation on submit.
   * Stored outside Zustand's reactive state so that registering/unregistering
   * validators (which happens on every sub-form mount/unmount) does not cause
   * re-renders in consuming components.
   */
  const validators = new Map<string, () => Promise<boolean>>();

  return createStore<EvaluatorStore>()(
    devtools(
      (set, get) => {
        const mergedProperties = mergeWith(
          {},
          DEFAULT_STORE_VALUES,
          props.evaluator.kind === "LLM"
            ? DEFAULT_LLM_EVALUATOR_STORE_VALUES
            : {},
          props.evaluator.kind === "BUILTIN"
            ? DEFAULT_CODE_EVALUATOR_STORE_VALUES
            : {},
          props,
          (_objValue: unknown, srcValue: unknown, key: string) => {
            if (key === "evaluatorMappingSource") {
              return srcValue;
            }
            return Array.isArray(srcValue) ? srcValue : undefined;
          }
        ) satisfies EvaluatorStoreProps;
        const properties = mergedProperties;
        const actions = {
          setEvaluatorGlobalName(globalName) {
            set(
              {
                evaluator: { ...get().evaluator, globalName },
              },
              undefined,
              "setEvaluatorGlobalName"
            );
            if (get().outputConfigs.length <= 1) {
              get().setOutputConfigNameAtIndex(0, globalName);
            }
          },
          setEvaluatorName(name) {
            set(
              {
                evaluator: { ...get().evaluator, name },
              },
              undefined,
              "setEvaluatorName"
            );
            if (get().outputConfigs.length <= 1) {
              get().setOutputConfigNameAtIndex(0, name);
            }
          },
          setEvaluatorDescription(description) {
            set(
              { evaluator: { ...get().evaluator, description } },
              undefined,
              "setEvaluatorDescription"
            );
          },
          setInputDescription(name, description) {
            const { [name]: _previous, ...rest } =
              get().evaluator.inputDescriptions;
            const inputDescriptions = description.trim()
              ? { ...rest, [name]: description.trim() }
              : rest;
            set(
              { evaluator: { ...get().evaluator, inputDescriptions } },
              undefined,
              "setInputDescription"
            );
          },
          setPathMapping(pathMapping) {
            const newPathMapping =
              // filter out undefined and empty key value pairs
              compressObject(pathMapping) ?? {};
            set(
              {
                evaluator: {
                  ...get().evaluator,
                  inputMapping: {
                    ...get().evaluator.inputMapping,
                    // We have to perform this cast because the type system cannot distinguish between
                    // a partial object where some keys are actually missing, and a partial object where some keys have undefined values.
                    pathMapping: newPathMapping as unknown as Record<
                      string,
                      string
                    >,
                  },
                },
              },
              undefined,
              "setPathMapping"
            );
          },
          setLiteralMapping(literalMapping) {
            const newLiteralMapping =
              // filter out undefined and empty key value pairs
              compressObject(literalMapping) ?? {};
            set(
              {
                evaluator: {
                  ...get().evaluator,
                  inputMapping: {
                    ...get().evaluator.inputMapping,
                    literalMapping: newLiteralMapping as unknown as Record<
                      string,
                      boolean | string | number
                    >,
                  },
                },
              },
              undefined,
              "setLiteralMapping"
            );
          },
          replaceInputMapping(inputMapping) {
            const current = get().evaluator.inputMapping;
            set(
              {
                evaluator: {
                  ...get().evaluator,
                  inputMapping: {
                    ...current,
                    pathMapping: (compressObject(inputMapping.pathMapping) ??
                      {}) as unknown as Record<string, string>,
                    literalMapping: (compressObject(
                      inputMapping.literalMapping
                    ) ?? {}) as unknown as Record<
                      string,
                      boolean | string | number
                    >,
                  },
                },
                inputMappingRevision: (get().inputMappingRevision ?? 0) + 1,
              },
              undefined,
              "replaceInputMapping"
            );
          },
          setInputMappingPath(path, value) {
            const newPathMapping =
              // filter out undefined and empty key value pairs
              compressObject({
                ...get().evaluator.inputMapping.pathMapping,
                [path]: value,
              }) ?? {};
            set(
              {
                evaluator: {
                  ...get().evaluator,
                  inputMapping: {
                    ...get().evaluator.inputMapping,
                    // We have to perform this cast because the type system cannot distinguish between
                    // a partial object where some keys are actually missing, and a partial object where some keys have undefined values.
                    pathMapping: newPathMapping as unknown as Record<
                      string,
                      string
                    >,
                  },
                },
              },
              undefined,
              "setInputMappingPath"
            );
          },
          setInputMappingLiteral(literal, value) {
            const newLiteralMapping =
              // filter out undefined and empty key value pairs
              compressObject({
                ...get().evaluator.inputMapping.literalMapping,
                [literal]: value,
              }) ?? {};
            set(
              {
                evaluator: {
                  ...get().evaluator,
                  inputMapping: {
                    ...get().evaluator.inputMapping,
                    literalMapping: newLiteralMapping as unknown as Record<
                      string,
                      boolean | string | number
                    >,
                  },
                },
              },
              undefined,
              "setInputMappingLiteral"
            );
          },
          setDataset(dataset) {
            set({ dataset }, undefined, "setDataset");
          },
          setDatasetId(datasetId) {
            if (datasetId == null) {
              set({ dataset: undefined });
              return;
            }
            const baseDataset = get().dataset;
            invariant(baseDataset, "Dataset is required to set dataset id");
            set(
              { dataset: { ...baseDataset, id: datasetId } },
              undefined,
              "setDatasetId"
            );
          },
          setEvaluatorMappingSource({
            recordKey = null,
            isPlaceholder,
            ...source
          }) {
            const evaluatorMappingSource = readEvaluatorMappingSource(source);
            set(
              {
                evaluatorMappingSource: isPlaceholder
                  ? { ...evaluatorMappingSource, isPlaceholder }
                  : evaluatorMappingSource,
                evaluatorMappingSourceRecordKey: recordKey,
              },
              undefined,
              "setEvaluatorMappingSource"
            );
          },
          setTestPayload(source) {
            const {
              dataset,
              evaluatorMappingSource,
              evaluatorMappingSourceRecordKey: exampleKey,
            } = get();
            if (
              dataset == null ||
              exampleKey == null ||
              evaluatorMappingSource.recordKind !== "dataset"
            ) {
              set(
                {
                  evaluatorMappingSource: readEvaluatorMappingSource({
                    recordKind: evaluatorMappingSource.recordKind,
                    source,
                  }),
                },
                undefined,
                "setTestPayload"
              );
              return;
            }
            // A dataset form's draft tools only accept dataset-shaped payloads.
            const { output, ...exampleFields } =
              READ_MAPPING_SOURCE_BY_RECORD_KIND.dataset(
                source as DatasetEvaluatorMappingSource
              );
            const edits =
              get().datasetExampleEdits ?? DEFAULT_DATASET_EXAMPLE_EDITS;
            set(
              {
                datasetExampleEdits: {
                  taskOutput: output,
                  fieldsByExampleKey: {
                    ...edits.fieldsByExampleKey,
                    [exampleKey]: exampleFields,
                  },
                },
              },
              undefined,
              "setTestPayload"
            );
          },
          setDatasetExampleField({ exampleKey, field, value }) {
            const edits =
              get().datasetExampleEdits ?? DEFAULT_DATASET_EXAMPLE_EDITS;
            set(
              {
                datasetExampleEdits:
                  field === "output"
                    ? { ...edits, taskOutput: value }
                    : {
                        ...edits,
                        fieldsByExampleKey: {
                          ...edits.fieldsByExampleKey,
                          [exampleKey]: {
                            ...edits.fieldsByExampleKey[exampleKey],
                            [field]: value,
                          },
                        },
                      },
              },
              undefined,
              "setDatasetExampleField"
            );
          },
          setEvaluatorRecordKind(recordKind) {
            if (get().evaluatorMappingSource.recordKind === recordKind) {
              return;
            }
            const { evaluator } = get();
            set(
              {
                evaluatorMappingSource:
                  defaultEvaluatorMappingSourceState(recordKind),
                evaluator: {
                  ...evaluator,
                  inputMapping:
                    recordKind === "dataset"
                      ? evaluator.inputMapping
                      : dropOtherRecordKindPathMappings({
                          inputMapping: evaluator.inputMapping,
                          recordKind,
                        }),
                },
              },
              undefined,
              "setEvaluatorRecordKind"
            );
          },
          setEvaluatorMappingSourceField(params) {
            const evaluatorMappingSource = get().evaluatorMappingSource;
            invariant(
              evaluatorMappingSource.recordKind === params.recordKind,
              "Evaluator record kind must match the field record kind"
            );
            set(
              {
                evaluatorMappingSource: {
                  recordKind: evaluatorMappingSource.recordKind,
                  source: {
                    ...evaluatorMappingSource.source,
                    [params.field]: params.value,
                  },
                } as EvaluatorMappingSourceState,
              },
              undefined,
              "setEvaluatorMappingSourceField"
            );
          },
          setSelectedExampleId(selectedExampleId) {
            const baseDataset = get().dataset;
            invariant(
              baseDataset,
              "Dataset is required to set selected example id"
            );
            set(
              {
                dataset: {
                  ...baseDataset,
                  selectedExampleId: selectedExampleId ?? null,
                },
              },
              undefined,
              "setSelectedExampleId"
            );
          },
          setSelectedSplitIds(selectedSplitIds) {
            const baseDataset = get().dataset;
            invariant(
              baseDataset,
              "Dataset is required to set selected split ids"
            );
            set(
              { dataset: { ...baseDataset, selectedSplitIds } },
              undefined,
              "setSelectedSplitIds"
            );
          },
          setShowPromptPreview(showPromptPreview) {
            set({ showPromptPreview }, undefined, "setShowPromptPreview");
          },
          setFocusedMappingVariable(focusedMappingVariable) {
            set(
              { focusedMappingVariable },
              undefined,
              "setFocusedMappingVariable"
            );
          },
          setIncludeExplanation(includeExplanation) {
            set(
              { evaluator: { ...get().evaluator, includeExplanation } },
              undefined,
              "setIncludeExplanation"
            );
          },
          // Multi-output config CRUD actions
          addOutputConfig(config) {
            const currentConfigs = get().outputConfigs;
            set(
              { outputConfigs: [...currentConfigs, config] },
              undefined,
              "addOutputConfig"
            );
          },
          removeOutputConfig(index) {
            const currentConfigs = get().outputConfigs;
            const newConfigs = currentConfigs.filter((_, i) => i !== index);
            set(
              {
                outputConfigs: newConfigs,
              },
              undefined,
              "removeOutputConfig"
            );
          },
          updateOutputConfig(index, updates) {
            const currentConfigs = get().outputConfigs;
            if (index < 0 || index >= currentConfigs.length) return;
            const newConfigs = [...currentConfigs];
            newConfigs[index] = { ...newConfigs[index], ...updates };
            set({ outputConfigs: newConfigs }, undefined, "updateOutputConfig");
          },
          setOutputConfigs(configs) {
            set({ outputConfigs: configs }, undefined, "setOutputConfigs");
          },
          setOutputConfigNameAtIndex(index, name) {
            const currentConfigs = get().outputConfigs;
            if (index < 0 || index >= currentConfigs.length) return;
            const newConfigs = [...currentConfigs];
            newConfigs[index] = { ...newConfigs[index], name };
            set(
              { outputConfigs: newConfigs },
              undefined,
              "setOutputConfigNameAtIndex"
            );
          },
          setOutputConfigOptimizationDirectionAtIndex(
            index,
            optimizationDirection
          ) {
            const currentConfigs = get().outputConfigs;
            if (index < 0 || index >= currentConfigs.length) return;
            const newConfigs = [...currentConfigs];
            newConfigs[index] = { ...newConfigs[index], optimizationDirection };
            set(
              { outputConfigs: newConfigs },
              undefined,
              "setOutputConfigOptimizationDirectionAtIndex"
            );
          },
          setOutputConfigThresholdAtIndex(index, threshold) {
            const currentConfigs = get().outputConfigs;
            if (index < 0 || index >= currentConfigs.length) return;
            const newConfigs = [...currentConfigs];
            newConfigs[index] = { ...newConfigs[index], threshold };
            set(
              { outputConfigs: newConfigs },
              undefined,
              "setOutputConfigThresholdAtIndex"
            );
          },
          setOutputConfigLowerBoundAtIndex(index, lowerBound) {
            const currentConfigs = get().outputConfigs;
            if (index < 0 || index >= currentConfigs.length) return;
            const newConfigs = [...currentConfigs];
            newConfigs[index] = { ...newConfigs[index], lowerBound };
            set(
              { outputConfigs: newConfigs },
              undefined,
              "setOutputConfigLowerBoundAtIndex"
            );
          },
          setOutputConfigUpperBoundAtIndex(index, upperBound) {
            const currentConfigs = get().outputConfigs;
            if (index < 0 || index >= currentConfigs.length) return;
            const newConfigs = [...currentConfigs];
            newConfigs[index] = { ...newConfigs[index], upperBound };
            set(
              { outputConfigs: newConfigs },
              undefined,
              "setOutputConfigUpperBoundAtIndex"
            );
          },
          setOutputConfigValuesAtIndex(index, values) {
            const currentConfigs = get().outputConfigs;
            if (index < 0 || index >= currentConfigs.length) return;
            const newConfigs = [...currentConfigs];
            // Only update if it's a classification config
            const currentConfig = newConfigs[index];
            if ("values" in currentConfig) {
              newConfigs[index] = { ...currentConfig, values };
              set(
                { outputConfigs: newConfigs },
                undefined,
                "setOutputConfigValuesAtIndex"
              );
            }
          },
          registerValidator(key, trigger) {
            validators.set(key, trigger);
            return () => {
              validators.delete(key);
            };
          },
          async validateAll() {
            const results = await Promise.all(
              Array.from(validators.values()).map((trigger) => trigger())
            );
            return results.every(Boolean);
          },
        } satisfies EvaluatorStoreActions;
        return {
          ...properties,
          ...actions,
        };
      },
      {
        name: "evaluatorStore",
      }
    )
  );
};

export type EvaluatorStoreInstance = ReturnType<typeof createEvaluatorStore>;
