import { graphql, readInlineData } from "react-relay";

import {
  extractCodeEvaluatorVariables,
  extractRequiredCodeEvaluatorVariables,
} from "@phoenix/components/evaluators/codeEvaluatorUtils";
import { getEvaluatorCopyName } from "@phoenix/components/evaluators/evaluatorCopyName";
import {
  getInputDescriptionsFromSchema,
  inferIncludeExplanationFromPrompt,
} from "@phoenix/components/evaluators/utils";
import type { projectEvaluatorDetailsQuery } from "@phoenix/pages/project/evaluators/__generated__/projectEvaluatorDetailsQuery.graphql";
import type {
  projectEvaluatorOptions_codeEvaluatorDetails$data,
  projectEvaluatorOptions_codeEvaluatorDetails$key,
} from "@phoenix/pages/project/evaluators/__generated__/projectEvaluatorOptions_codeEvaluatorDetails.graphql";
import type {
  projectEvaluatorOptions_llmEvaluatorDetails$data,
  projectEvaluatorOptions_llmEvaluatorDetails$key,
} from "@phoenix/pages/project/evaluators/__generated__/projectEvaluatorOptions_llmEvaluatorDetails.graphql";
import type { projectEvaluatorOptionsQuery$data } from "@phoenix/pages/project/evaluators/__generated__/projectEvaluatorOptionsQuery.graphql";
import type { ProjectEvaluatorCreationMode } from "@phoenix/pages/project/evaluators/CreateProjectEvaluatorSlideover";
import { generateMessageId } from "@phoenix/store";
import type { AnnotationConfig } from "@phoenix/store/evaluatorStore";
import { isStringKeyedObject } from "@phoenix/typeUtils";
import { convertPromptVersionMessagesToPlaygroundInstanceMessages } from "@phoenix/utils/promptUtils";

export const projectEvaluatorOptionsQuery = graphql`
  query projectEvaluatorOptionsQuery(
    $kinds: [EvaluatorKind!]!
    $filter: EvaluatorFilter
    $excludeProjectId: ID
  ) {
    evaluators(
      first: 50
      sort: { col: updatedAt, dir: desc }
      kinds: $kinds
      filter: $filter
      excludeProjectId: $excludeProjectId
    ) {
      edges {
        evaluator: node {
          id
          name
          description
          projects {
            edges {
              project: node {
                id
                name
              }
            }
          }
          datasets {
            edges {
              dataset: node {
                id
              }
            }
          }
        }
      }
      pageInfo {
        hasNextPage
      }
    }
  }
`;

const llmProjectEvaluatorDetailsFragment = graphql`
  fragment projectEvaluatorOptions_llmEvaluatorDetails on LLMEvaluator @inline {
    __typename
    id
    name
    description
    kind
    llmInputSchema: inputSchema
    outputConfigs {
      __typename
      ... on CategoricalAnnotationConfig {
        name
        optimizationDirection
        values {
          label
          score
        }
      }
      ... on ContinuousAnnotationConfig {
        name
        optimizationDirection
        lowerBound
        upperBound
        threshold
      }
      ... on FreeformAnnotationConfig {
        name
        optimizationDirection
        threshold
        lowerBound
        upperBound
      }
    }
    promptVersion {
      templateFormat
      template {
        __typename
        ... on PromptChatTemplate {
          messages {
            ...promptUtils_promptMessages
          }
        }
        ... on PromptStringTemplate {
          template
        }
      }
      tools {
        tools {
          __typename
          ... on PromptToolFunction {
            function {
              parameters
            }
          }
          ... on PromptToolRaw {
            raw
          }
        }
      }
    }
  }
`;

const codeProjectEvaluatorDetailsFragment = graphql`
  fragment projectEvaluatorOptions_codeEvaluatorDetails on CodeEvaluator
  @inline {
    __typename
    id
    name
    description
    kind
    codeInputSchema: inputSchema
    outputConfigs {
      __typename
      ... on CategoricalAnnotationConfig {
        name
        optimizationDirection
        values {
          label
          score
        }
      }
      ... on ContinuousAnnotationConfig {
        name
        optimizationDirection
        lowerBound
        upperBound
        threshold
      }
      ... on FreeformAnnotationConfig {
        name
        optimizationDirection
        threshold
        lowerBound
        upperBound
      }
    }
    sourceCode
    language
    sandboxConfig {
      id
    }
    inputMapping {
      pathMapping
      literalMapping
    }
  }
`;

export const projectEvaluatorDetailsQueryNode = graphql`
  query projectEvaluatorDetailsQuery($id: ID!) {
    evaluator: node(id: $id) {
      __typename
      ...projectEvaluatorOptions_llmEvaluatorDetails
      ...projectEvaluatorOptions_codeEvaluatorDetails
      ... on DecisionEvaluator {
        description
        ...decisionEvaluatorFragment_evaluator @relay(mask: false)
        ...DecisionEvaluatorSummary_evaluator
      }
    }
  }
`;

export type ProjectEvaluatorOption =
  projectEvaluatorOptionsQuery$data["evaluators"]["edges"][number]["evaluator"];

type ProjectEvaluatorDetailsNode = NonNullable<
  projectEvaluatorDetailsQuery["response"]["evaluator"]
>;

export type EvaluatorInputSummary = {
  readonly name: string;
  readonly description?: string;
};

export type LlmProjectEvaluatorDetails =
  projectEvaluatorOptions_llmEvaluatorDetails$data & {
    readonly inputs: readonly EvaluatorInputSummary[];
  };
export type CodeProjectEvaluatorDetails =
  projectEvaluatorOptions_codeEvaluatorDetails$data & {
    readonly inputs: readonly EvaluatorInputSummary[];
  };
export type ProjectEvaluatorDetails =
  | LlmProjectEvaluatorDetails
  | CodeProjectEvaluatorDetails;

export function readProjectEvaluatorDetails(
  evaluator: ProjectEvaluatorDetailsNode | null
): ProjectEvaluatorDetails | null {
  if (evaluator?.__typename === "LLMEvaluator") {
    const details =
      readInlineData<projectEvaluatorOptions_llmEvaluatorDetails$key>(
        llmProjectEvaluatorDetailsFragment,
        evaluator
      );
    return {
      ...details,
      inputs: getEvaluatorInputSummaries(details.llmInputSchema),
    };
  }
  if (evaluator?.__typename === "CodeEvaluator") {
    const details =
      readInlineData<projectEvaluatorOptions_codeEvaluatorDetails$key>(
        codeProjectEvaluatorDetailsFragment,
        evaluator
      );
    return {
      ...details,
      inputs: getEvaluatorInputSummaries(details.codeInputSchema),
    };
  }
  return null;
}

export function getEvaluatorInputSummaries(
  inputSchema: unknown
): EvaluatorInputSummary[] {
  if (!isStringKeyedObject(inputSchema)) return [];
  const properties = inputSchema.properties;
  if (!isStringKeyedObject(properties)) return [];
  return Object.entries(properties).map(([name, unknownProperty]) => {
    if (!isStringKeyedObject(unknownProperty)) return { name };
    const description =
      typeof unknownProperty.description === "string" &&
      unknownProperty.description.trim()
        ? unknownProperty.description
        : undefined;
    return { name, description };
  });
}

export type BuildCopyLlmCreationModeResult =
  | {
      ok: true;
      mode: Extract<ProjectEvaluatorCreationMode, { kind: "copyLlm" }>;
    }
  | { ok: false; reason: "unsupported-prompt-template" };

export const UNSUPPORTED_PROMPT_TEMPLATE_ERROR =
  "This evaluator uses an unsupported prompt template. Edit it to use a chat or string template, then try again.";

export function buildCopyLlmCreationMode(
  evaluator: LlmProjectEvaluatorDetails,
  takenNames: Iterable<string>
): BuildCopyLlmCreationModeResult {
  const template = evaluator.promptVersion?.template;
  if (!template) {
    return { ok: false, reason: "unsupported-prompt-template" };
  }
  const defaultMessages =
    template.__typename === "PromptChatTemplate"
      ? convertPromptVersionMessagesToPlaygroundInstanceMessages({
          promptMessagesRefs: template.messages,
        })
      : template.__typename === "PromptStringTemplate"
        ? [
            {
              id: generateMessageId(),
              role: "user" as const,
              content: template.template,
            },
          ]
        : null;
  if (!defaultMessages) {
    return { ok: false, reason: "unsupported-prompt-template" };
  }
  return {
    ok: true,
    mode: {
      kind: "copyLlm",
      initialState: {
        name: evaluator.name,
        copyName: getEvaluatorCopyName(evaluator.name, takenNames),
        description: evaluator.description ?? "",
        outputConfigs: convertProjectEvaluatorOutputConfigs(
          evaluator.outputConfigs
        ),
        defaultMessages,
        templateFormat: evaluator.promptVersion?.templateFormat ?? "MUSTACHE",
        includeExplanation: inferIncludeExplanationFromPrompt(
          evaluator.promptVersion?.tools
        ),
        inputDescriptions: getInputDescriptionsFromSchema(
          evaluator.llmInputSchema
        ),
      },
    },
  };
}

export function buildAttachCodeCreationMode(
  evaluator: CodeProjectEvaluatorDetails
): ProjectEvaluatorCreationMode {
  const variables = extractCodeEvaluatorVariables({
    language: evaluator.language,
    sourceCode: evaluator.sourceCode,
  });
  const requiredVariables = extractRequiredCodeEvaluatorVariables({
    language: evaluator.language,
    sourceCode: evaluator.sourceCode,
  });
  return {
    kind: "code",
    evaluatorId: evaluator.id,
    name: evaluator.name,
    description: evaluator.description ?? "",
    outputConfigs: convertProjectEvaluatorOutputConfigs(
      evaluator.outputConfigs
    ),
    variables,
    requiredVariables,
    inputMapping: {
      pathMapping: { ...evaluator.inputMapping.pathMapping },
      literalMapping: { ...evaluator.inputMapping.literalMapping },
    },
    inputDescriptions: getInputDescriptionsFromSchema(
      evaluator.codeInputSchema
    ),
  };
}

export function buildCopyCodeCreationMode(
  evaluator: CodeProjectEvaluatorDetails,
  takenNames: Iterable<string>
): Extract<ProjectEvaluatorCreationMode, { kind: "copyCode" }> {
  return {
    kind: "copyCode",
    initialState: {
      name: evaluator.name,
      copyName: getEvaluatorCopyName(evaluator.name, takenNames),
      description: evaluator.description ?? "",
      outputConfigs: convertProjectEvaluatorOutputConfigs(
        evaluator.outputConfigs
      ),
      language: evaluator.language,
      sourceCode: evaluator.sourceCode,
      sandboxConfigId: evaluator.sandboxConfig?.id ?? null,
      inputMapping: {
        pathMapping: { ...evaluator.inputMapping.pathMapping },
        literalMapping: { ...evaluator.inputMapping.literalMapping },
      },
      inputDescriptions: getInputDescriptionsFromSchema(
        evaluator.codeInputSchema
      ),
    },
  };
}

export function convertProjectEvaluatorOutputConfigs(
  configs: ReadonlyArray<unknown>
): AnnotationConfig[] {
  return configs.map((unknownConfig) => {
    if (!isStringKeyedObject(unknownConfig)) {
      throw new Error("Evaluator output config must be an object");
    }
    const config = unknownConfig;
    if (typeof config.name !== "string") {
      throw new Error("Evaluator output config must have a name");
    }
    const name = config.name;
    const optimizationDirection = getOptimizationDirection(
      config.optimizationDirection
    );
    if (!optimizationDirection) {
      throw new Error(
        `Evaluator output config "${name}" has an unsupported optimization direction`
      );
    }
    if (
      config.__typename === "CategoricalAnnotationConfig" &&
      Array.isArray(config.values)
    ) {
      return {
        name,
        optimizationDirection,
        values: config.values.map((unknownValue) => {
          if (
            !isStringKeyedObject(unknownValue) ||
            typeof unknownValue.label !== "string"
          ) {
            throw new Error(
              `Categorical output config "${name}" has an invalid choice`
            );
          }
          return {
            label: unknownValue.label,
            score:
              typeof unknownValue.score === "number"
                ? unknownValue.score
                : undefined,
          };
        }),
      };
    }
    if (config.__typename === "ContinuousAnnotationConfig") {
      return {
        annotationType: "CONTINUOUS",
        name,
        optimizationDirection,
        lowerBound: getNullableNumber(config.lowerBound),
        upperBound: getNullableNumber(config.upperBound),
        threshold: getNullableNumber(config.threshold),
      };
    }
    if (config.__typename === "FreeformAnnotationConfig") {
      return {
        annotationType: "FREEFORM",
        name,
        optimizationDirection,
        threshold: getNullableNumber(config.threshold),
        lowerBound: getNullableNumber(config.lowerBound),
        upperBound: getNullableNumber(config.upperBound),
      };
    }
    throw new Error(
      `Unsupported evaluator output config variant: ${String(config.__typename)}`
    );
  });
}

function getOptimizationDirection(
  value: unknown
): "MAXIMIZE" | "MINIMIZE" | "NONE" | null {
  return value === "MAXIMIZE" || value === "MINIMIZE" || value === "NONE"
    ? value
    : null;
}

function getNullableNumber(value: unknown): number | null {
  return typeof value === "number" ? value : null;
}
