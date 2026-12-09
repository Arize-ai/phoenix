import { graphql, readInlineData } from "relay-runtime";

import {
  getOptimizationValue,
  getOptimizationValueFromConfig,
} from "@phoenix/components/annotation/optimizationUtils";
import type { AnnotationConfig as TypedAnnotationConfig } from "@phoenix/components/annotation/types";
import type {
  AnnotationConfigInput,
  CreateDatasetLLMEvaluatorInput,
} from "@phoenix/components/dataset/__generated__/CreateLLMDatasetEvaluatorSlideover_createLLMEvaluatorMutation.graphql";
import type { UpdateDatasetLLMEvaluatorInput } from "@phoenix/components/dataset/__generated__/EditLLMDatasetEvaluatorSlideover_updateLLMEvaluatorMutation.graphql";
import type { utils_datasetExampleToEvaluatorInput_example$key } from "@phoenix/components/evaluators/__generated__/utils_datasetExampleToEvaluatorInput_example.graphql";
import { getInstancePromptParamsFromStore } from "@phoenix/components/playground/playgroundPromptUtils";
import type { usePlaygroundStore } from "@phoenix/contexts/PlaygroundContext";
import {
  evaluatorInputDescriptionsSchema,
  type EvaluatorInputSchemaInput,
} from "@phoenix/schemas";
import type { AnnotationConfig } from "@phoenix/store/evaluatorStore";
import type {
  ClassificationEvaluatorAnnotationConfig,
  ContinuousEvaluatorAnnotationConfig,
  EvaluatorInputMapping,
  EvaluatorKind,
  EvaluatorMappingSource,
  FreeformEvaluatorAnnotationConfig,
} from "@phoenix/types";
import { isObject } from "@phoenix/typeUtils";

/**
 * The input schema sent with an evaluator: its declared inputs, each with the
 * description the author wrote for it. Only the declared inputs are sent, since
 * the server refuses a description of an input the source does not name, and
 * every declared one is listed so a cleared description clears on the server.
 */
export function buildInputSchemaInput({
  variables,
  inputDescriptions,
}: {
  variables: readonly string[];
  inputDescriptions: Record<string, string>;
}): EvaluatorInputSchemaInput {
  return {
    type: "object",
    properties: Object.fromEntries(
      variables.map((variable) => {
        const description = inputDescriptions[variable]?.trim();
        return [variable, description ? { description } : {}];
      })
    ),
  };
}

/**
 * The descriptions an evaluator's input schema carries, by input name, as the
 * form holds them. Blank descriptions and malformed entries are left out.
 */
export function getInputDescriptionsFromSchema(
  inputSchema: unknown
): Record<string, string> {
  const parsed = evaluatorInputDescriptionsSchema.safeParse(inputSchema);
  if (!parsed.success) return {};
  return Object.fromEntries(
    Object.entries(parsed.data.properties).flatMap(([name, { description }]) =>
      description?.trim() ? [[name, description]] : []
    )
  );
}

/**
 * Whether an evaluator of this kind can be opened in the playground. Built-in
 * evaluators have no prompt or code to calibrate there.
 */
// TODO: support opening a decision evaluator as a playground evaluator task.
export function canOpenEvaluatorInPlayground(kind: EvaluatorKind): boolean {
  return kind !== "BUILTIN" && kind !== "DECISION";
}

/**
 * Drops each path whose variable also has a literal. The server applies the
 * literal over the path, so the literal is what the variable reads; a form
 * that shows the path would show a binding that never takes effect.
 */
export function dropPathsShadowedByLiterals(
  inputMapping: EvaluatorInputMapping
): EvaluatorInputMapping {
  const pathMapping = Object.fromEntries(
    Object.entries(inputMapping.pathMapping).filter(
      ([variable]) => !Object.hasOwn(inputMapping.literalMapping, variable)
    )
  );
  return { ...inputMapping, pathMapping };
}

/** Returns whether a mapping value survives persistence. */
/**
 * Reads a built-in evaluator's boolean argument. A saved literal may be the
 * string "true" or "false" rather than a boolean.
 */
export function parseBooleanArgument({
  value,
  defaultValue,
}: {
  value: unknown;
  defaultValue: boolean;
}): boolean {
  if (typeof value === "boolean") {
    return value;
  }
  if (typeof value === "string") {
    return value.toLowerCase() === "true";
  }
  return defaultValue;
}

export function hasMappingValue(value: unknown): boolean {
  return value != null && value !== "";
}

/** Removes paths shadowed by literal mappings, matching server precedence. */
export function normalizeInputMapping(
  mapping: EvaluatorInputMapping
): EvaluatorInputMapping {
  const pathMapping = { ...mapping.pathMapping };

  for (const [name, value] of Object.entries(mapping.literalMapping)) {
    if (hasMappingValue(value)) {
      delete pathMapping[name];
    }
  }

  return { ...mapping, pathMapping };
}

// Single source of judge tools, shared by Save and preview so the two can't diverge.
export const buildJudgeToolFunctions = ({
  outputConfigs,
  includeExplanation,
  description,
}: {
  outputConfigs: AnnotationConfig[];
  includeExplanation: boolean;
  description?: string;
}) => {
  const categoricalConfigs = outputConfigs.filter(
    (c): c is ClassificationEvaluatorAnnotationConfig => "values" in c
  );
  return categoricalConfigs.map((config) => ({
    function: {
      name: config.name,
      description: description ?? null,
      parameters: {
        type: "object",
        properties: {
          label: {
            type: "string",
            enum: config.values.map((value) => value.label),
            description: config.name,
          },
          ...(includeExplanation
            ? {
                explanation: {
                  type: "string",
                  description: `Explanation for choosing the label "${config.name}"`,
                },
              }
            : {}),
        },
        required: ["label", ...(includeExplanation ? ["explanation"] : [])],
      },
      strict: null,
    },
  }));
};

const createPromptVersionInput = ({
  playgroundStore,
  instanceId,
  description,
  outputConfigs,
  includeExplanation,
}: {
  playgroundStore: ReturnType<typeof usePlaygroundStore>;
  instanceId: number;
  name: string;
  /**
   * The description of the evaluator.
   */
  description?: string;
  /**
   * The output configs of the evaluator. Only categorical configs generate tools.
   */
  outputConfigs: AnnotationConfig[];
  /**
   * Whether to include an explanation for the evaluation score.
   */
  includeExplanation: boolean;
  /**
   * The input mapping of the evaluator.
   */
  inputMapping?: EvaluatorInputMapping;
  /**
   * The dataset ID to assign the evaluator to.
   */
  datasetId?: string;
}) => {
  const { promptInput, promptVersionId } = getInstancePromptParamsFromStore(
    instanceId,
    playgroundStore
  );

  const toolFunctions = buildJudgeToolFunctions({
    outputConfigs,
    includeExplanation,
    description,
  });

  const prunedPromptInput: CreateDatasetLLMEvaluatorInput["promptVersion"] = {
    ...promptInput,
    invocationParameters: promptInput.invocationParameters,
    tools: toolFunctions.length
      ? {
          tools: toolFunctions,
          toolChoice: { oneOrMore: true },
        }
      : null,
    responseFormat: null,
  };

  return {
    prunedPromptInput,
    promptVersionId,
  };
};

export const updateLLMEvaluatorPayload = ({
  playgroundStore,
  instanceId,
  name: rawName,
  description: rawDescription,
  outputConfigs,
  datasetId,
  datasetEvaluatorId,
  inputMapping,
  includeExplanation,
}: {
  datasetEvaluatorId: string;
  datasetId: string;
  playgroundStore: ReturnType<typeof usePlaygroundStore>;
  instanceId: number;
  name: string;
  description: string;
  /**
   * The output configs for the evaluator. Used for prompt tool definitions and GraphQL payload.
   */
  outputConfigs: AnnotationConfig[];
  inputMapping?: EvaluatorInputMapping;
  includeExplanation: boolean;
}): UpdateDatasetLLMEvaluatorInput => {
  const name = rawName.trim();
  const description = rawDescription.trim() || undefined;

  const { prunedPromptInput: promptVersion, promptVersionId } =
    createPromptVersionInput({
      playgroundStore,
      instanceId,
      name,
      description,
      outputConfigs,
      includeExplanation,
    });

  return {
    name,
    description,
    datasetEvaluatorId,
    datasetId,
    inputMapping: inputMapping && normalizeInputMapping(inputMapping),
    promptVersion,
    outputConfigs: buildOutputConfigsInput(outputConfigs),
    promptVersionId: promptVersionId ?? null,
  };
};
/**
 * Create a payload for the createLLMEvaluator or updateLLMEvaluator mutations.
 */
export const createLLMEvaluatorPayload = ({
  playgroundStore,
  instanceId,
  name: rawName,
  description: rawDescription,
  outputConfigs,
  datasetId,
  inputMapping,
  includeExplanation,
}: {
  /**
   * The playground store to use to get the instance prompt params.
   */
  playgroundStore: ReturnType<typeof usePlaygroundStore>;
  /**
   * The instance ID to use to get the instance prompt params.
   */
  instanceId: number;
  /**
   * The name of the evaluator.
   */
  name: string;
  /**
   * The description of the evaluator.
   */
  description: string;
  /**
   * The output configs for the evaluator. Used for prompt tool definitions and GraphQL payload.
   */
  outputConfigs: AnnotationConfig[];
  /**
   * The input mapping of the evaluator.
   */
  inputMapping?: EvaluatorInputMapping;
  /**
   * Whether to include an explanation for the evaluation score.
   */
  includeExplanation: boolean;
  /**
   * The dataset ID to assign the evaluator to.
   */
  datasetId: string;
}): CreateDatasetLLMEvaluatorInput => {
  const name = rawName.trim();
  const description = rawDescription.trim() || undefined;

  const { prunedPromptInput: promptVersion, promptVersionId } =
    createPromptVersionInput({
      playgroundStore,
      instanceId,
      name,
      description,
      outputConfigs,
      includeExplanation,
    });

  return {
    name,
    description,
    datasetId,
    inputMapping: inputMapping && normalizeInputMapping(inputMapping),
    promptVersion,
    outputConfigs: buildOutputConfigsInput(outputConfigs),
    promptVersionId: promptVersionId ?? null,
  };
};

export type CreateLLMEvaluatorPayload = ReturnType<
  typeof createLLMEvaluatorPayload
>;

export const datasetExampleToEvaluatorInput = ({
  exampleRef,
  taskOutput = {},
}: {
  exampleRef: utils_datasetExampleToEvaluatorInput_example$key;
  taskOutput?: Record<string, unknown>;
}): EvaluatorMappingSource<"dataset"> => {
  const example = readInlineData(
    graphql`
      fragment utils_datasetExampleToEvaluatorInput_example on DatasetExampleRevision
      @inline {
        input
        output
        metadata
      }
    `,
    exampleRef
  );
  return {
    input: example.input,
    output: taskOutput,
    reference: example.output,
    metadata: example.metadata,
  };
};

/**
 * Checks whether the prompt tools are configured to generate an explanation, looking for
 * the format generated by the createPromptVersionInput helper above.
 */
export const inferIncludeExplanationFromPrompt = (
  promptTools?: {
    readonly tools: ReadonlyArray<{
      readonly __typename?: string;
      readonly function?: { readonly parameters: unknown } | null;
    }>;
  } | null
): boolean => {
  if (!promptTools || promptTools.tools.length === 0) {
    return false;
  }

  const tool = promptTools.tools.find(
    (tool) => tool.__typename !== "PromptToolRaw" && tool.function != null
  );
  if (!tool?.function) {
    return false;
  }

  try {
    const parameters = tool.function.parameters;
    if (!isObject(parameters)) {
      return false;
    }
    const params = parameters as Record<string, unknown>;
    return (
      isObject(params.properties) &&
      "explanation" in (params.properties as Record<string, unknown>)
    );
  } catch {
    return false;
  }
};

/**
 * Convert an annotation config to the GraphQL AnnotationConfigInput format.
 *
 * This function transforms frontend annotation configs into the format
 * expected by the GraphQL mutations.
 */
export const toAnnotationConfigInput = (
  config: AnnotationConfig
): AnnotationConfigInput => {
  const description = config.description ?? null;

  if ("values" in config) {
    return {
      categorical: {
        name: config.name,
        description,
        optimizationDirection: config.optimizationDirection,
        values: config.values.map((v) => ({
          label: v.label,
          score: v.score ?? null,
        })),
      },
    };
  }

  if ("threshold" in config) {
    const freeformConfig = config as FreeformEvaluatorAnnotationConfig;
    return {
      freeform: {
        name: freeformConfig.name,
        description,
        optimizationDirection: freeformConfig.optimizationDirection,
        ...(freeformConfig.threshold != null
          ? { threshold: freeformConfig.threshold }
          : {}),
        ...(freeformConfig.lowerBound != null
          ? { lowerBound: freeformConfig.lowerBound }
          : {}),
        ...(freeformConfig.upperBound != null
          ? { upperBound: freeformConfig.upperBound }
          : {}),
      },
    };
  }

  const continuousConfig = config as ContinuousEvaluatorAnnotationConfig;
  return {
    continuous: {
      name: continuousConfig.name,
      description,
      optimizationDirection: continuousConfig.optimizationDirection,
      lowerBound: continuousConfig.lowerBound ?? null,
      upperBound: continuousConfig.upperBound ?? null,
    },
  };
};

/**
 * Convert an array of annotation configs to the GraphQL outputConfigs format.
 *
 * @param configs - Array of annotation configs from the store
 * @returns Array of AnnotationConfigInput objects for GraphQL
 */
export const buildOutputConfigsInput = (
  configs: AnnotationConfig[]
): ReturnType<typeof toAnnotationConfigInput>[] => {
  return configs.map(toAnnotationConfigInput);
};

/**
 * Validates that all output config names are unique.
 *
 * @param configs - Array of annotation configs to validate
 * @returns An object with `isValid` boolean and `duplicateNames` set of duplicate names
 */
const validateOutputConfigNames = (
  configs: AnnotationConfig[]
): { isValid: boolean; duplicateNames: Set<string>; emptyNames: number[] } => {
  const names = configs.map((config) => config.name);
  const seen = new Set<string>();
  const duplicateNames = new Set<string>();
  const emptyNames: number[] = [];

  names.forEach((name, index) => {
    if (!name || name.trim() === "") {
      emptyNames.push(index);
    } else if (seen.has(name)) {
      duplicateNames.add(name);
    }
    seen.add(name);
  });

  return {
    isValid: duplicateNames.size === 0 && emptyNames.length === 0,
    duplicateNames,
    emptyNames,
  };
};

/**
 * Why an output config cannot belong to an evaluator of this kind, or null.
 *
 * An LLM judge chooses one of its labels; its score is the score attached to
 * the chosen label. It has no way to emit a free number, so the server rejects
 * continuous and freeform outputs for LLM evaluators on both run and save. Code
 * evaluators return whatever their function returns, so any output type fits.
 */
export const getOutputConfigKindError = ({
  kind,
  config,
}: {
  kind: EvaluatorKind;
  config: AnnotationConfig;
}): string | null => {
  if (kind !== "LLM" || "values" in config) return null;

  return (
    `LLM evaluators only support categorical outputs, but "${config.name}" is ` +
    "continuous or freeform. Define labels with scores instead (for a 0–1 " +
    "scale, e.g. poor=0, fair=0.5, good=1), or use a code evaluator for a " +
    "free numeric score."
  );
};

/**
 * Validation errors for an evaluator's output configs: the name checks below
 * plus the per-kind type rule, so callers that know the evaluator kind reject
 * an impossible configuration before a run or save does.
 */
export const getEvaluatorOutputConfigValidationErrors = ({
  kind,
  configs,
}: {
  kind: EvaluatorKind;
  configs: AnnotationConfig[];
}): string[] => [
  ...getOutputConfigValidationErrors(configs),
  ...configs.flatMap((config) => {
    const error = getOutputConfigKindError({ kind, config });

    return error ? [error] : [];
  }),
];

/**
 * Returns an array of validation error messages for output configs.
 *
 * @param configs - Array of annotation configs to validate
 * @returns Array of error messages, or empty array if valid
 */
export const getOutputConfigValidationErrors = (
  configs: AnnotationConfig[]
): string[] => {
  const errors: string[] = [];
  const { duplicateNames, emptyNames } = validateOutputConfigNames(configs);

  if (emptyNames.length > 0) {
    errors.push(
      `Output config name${emptyNames.length > 1 ? "s" : ""} cannot be empty`
    );
  }

  if (duplicateNames.size > 0) {
    errors.push(
      `Duplicate output config names: ${Array.from(duplicateNames).join(", ")}`
    );
  }

  return errors;
};

/**
 * The output config an evaluator's annotation came from: its only config, or
 * for a multi-output evaluator the one its `evaluatorName.configName` name
 * points at.
 */
export function matchOutputConfigForAnnotation<T extends { name: string }>({
  annotationName,
  evaluatorName,
  outputConfigs,
}: {
  annotationName: string;
  evaluatorName: string;
  outputConfigs: readonly T[];
}): T | undefined {
  if (outputConfigs.length === 1) {
    return outputConfigs[0];
  }
  const prefix = evaluatorName + ".";
  if (!annotationName.startsWith(prefix)) {
    return undefined;
  }
  const configName = annotationName.slice(prefix.length);
  return outputConfigs.find((config) => config.name === configName);
}

/**
 * Maps an evaluator preview's annotation score onto the optimization value of
 * a typed output config it came from, such as a decision evaluator's derived
 * outputs.
 */
export function getTypedOutputConfigOptimizationValue({
  annotationName,
  score,
  evaluatorName,
  outputConfigs,
}: {
  annotationName: string;
  score: number | null | undefined;
  evaluatorName: string;
  outputConfigs: readonly TypedAnnotationConfig[];
}): number | null {
  const config = matchOutputConfigForAnnotation({
    annotationName,
    evaluatorName,
    outputConfigs,
  });
  return config == null
    ? null
    : getOptimizationValueFromConfig({ config, score });
}

/**
 * Maps an evaluator preview's annotation score onto the optimization value of
 * the output config it came from. Multi-output evaluators name annotations
 * `evaluatorName.configName`.
 */
export function getOutputConfigOptimizationValue({
  annotationName,
  score,
  evaluatorName,
  outputConfigs,
}: {
  annotationName: string;
  score: number | null | undefined;
  evaluatorName: string;
  outputConfigs: AnnotationConfig[];
}): number | null {
  const matchedConfig = matchOutputConfigForAnnotation({
    annotationName,
    evaluatorName,
    outputConfigs,
  });

  if (matchedConfig == null) {
    return null;
  }

  const optimizationDirection =
    matchedConfig.optimizationDirection === "MAXIMIZE" ||
    matchedConfig.optimizationDirection === "MINIMIZE"
      ? matchedConfig.optimizationDirection
      : undefined;

  let lowerBound: number | undefined;
  let upperBound: number | undefined;
  let threshold: number | undefined;

  if ("values" in matchedConfig) {
    const scores = matchedConfig.values
      .map((v) => v.score)
      .filter((s): s is number => s != null);
    if (scores.length > 0) {
      lowerBound = Math.min(...scores);
      upperBound = Math.max(...scores);
    }
  } else if ("threshold" in matchedConfig) {
    threshold = matchedConfig.threshold ?? undefined;
    lowerBound = matchedConfig.lowerBound ?? undefined;
    upperBound = matchedConfig.upperBound ?? undefined;
  } else if ("lowerBound" in matchedConfig) {
    lowerBound = matchedConfig.lowerBound ?? undefined;
    upperBound = matchedConfig.upperBound ?? undefined;
  }

  return getOptimizationValue({
    score,
    lowerBound,
    upperBound,
    threshold,
    optimizationDirection,
  });
}
