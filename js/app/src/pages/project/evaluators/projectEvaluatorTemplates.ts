import { graphql } from "react-relay";
import z from "zod";

import type {
  EvaluatorCategory,
  projectEvaluatorTemplatesQuery$data,
} from "@phoenix/pages/project/evaluators/__generated__/projectEvaluatorTemplatesQuery.graphql";
import type { ProjectEvaluatorCreationMode } from "@phoenix/pages/project/evaluators/CreateProjectEvaluatorSlideover";
import {
  getDefaultProjectEvaluatorFilterCondition,
  type ProjectEvaluatorTarget,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import type {
  ClassificationChoice,
  EvaluatorInputMapping,
} from "@phoenix/types";
import { convertPromptVersionMessagesToPlaygroundInstanceMessages } from "@phoenix/utils/promptUtils";

export const projectEvaluatorTemplatesQuery = graphql`
  query projectEvaluatorTemplatesQuery {
    evaluatorGalleryConfigs {
      name
      description
      choices
      optimizationDirection
      scope
      category
      details
      inputs {
        name
        description
      }
      defaultFilterCondition
      defaultPathMapping
      messages {
        ...promptUtils_promptMessages
      }
    }
  }
`;

export type ProjectEvaluatorTemplate =
  projectEvaluatorTemplatesQuery$data["evaluatorGalleryConfigs"][number];

const EVALUATOR_CATEGORY_DETAILS: Record<
  EvaluatorCategory,
  { label: string; description: string }
> = {
  GROUNDING_AND_RETRIEVAL: {
    label: "Grounding & retrieval",
    description: "Check whether responses are supported by retrieved context.",
  },
  AGENTS: {
    label: "Agents",
    description: "Evaluate tool use, task completion, and agent behavior.",
  },
  RESPONSE_QUALITY: {
    label: "Response quality",
    description: "Assess correctness, relevance, and response quality.",
  },
  SAFETY_AND_SECURITY: {
    label: "Safety & security",
    description: "Detect harmful, insecure, or sensitive behavior.",
  },
  USER_EXPERIENCE: {
    label: "User experience",
    description: "Measure tone, clarity, and the user experience.",
  },
};

export const PROJECT_EVALUATOR_CATEGORIES = Object.entries(
  EVALUATOR_CATEGORY_DETAILS
).map(([value, details]) => ({
  value: value as EvaluatorCategory,
  ...details,
}));

/** The category a URL param names, or undefined for anything else. */
export function parseProjectEvaluatorCategory(
  value: string | null
): EvaluatorCategory | undefined {
  return PROJECT_EVALUATOR_CATEGORIES.find(
    (category) => category.value === value
  )?.value;
}

export function getProjectEvaluatorTemplateCategoryLabel(
  category: EvaluatorCategory | null
): string {
  return category ? EVALUATOR_CATEGORY_DETAILS[category].label : "Other";
}

const templateChoicesSchema = z.union([
  z.record(z.string(), z.number()),
  z.array(z.string()),
]);

/**
 * A template's labels: a label-to-score record, or a plain list of labels for
 * a descriptive evaluator whose labels carry no score.
 */
export function getProjectEvaluatorTemplateChoices(config: {
  choices: unknown;
}): ClassificationChoice[] {
  const parsedChoices = templateChoicesSchema.safeParse(config.choices);
  if (!parsedChoices.success) {
    return [];
  }
  if (Array.isArray(parsedChoices.data)) {
    return parsedChoices.data.map((label) => ({ label }));
  }
  return Object.entries(parsedChoices.data).map(([label, score]) => ({
    label,
    score,
  }));
}

export function getProjectEvaluatorTemplateMessages(
  config: ProjectEvaluatorTemplate
) {
  return convertPromptVersionMessagesToPlaygroundInstanceMessages({
    promptMessagesRefs: config.messages,
  });
}

/**
 * The JSONPath expressions a template ships for its declared inputs, keyed by
 * input name. Anything that is not a string-to-string record is ignored.
 */
export function getProjectEvaluatorTemplatePathMapping(config: {
  defaultPathMapping: unknown;
}): Record<string, string> {
  const parsed = z
    .record(z.string(), z.string())
    .safeParse(config.defaultPathMapping);
  return parsed.success ? parsed.data : {};
}

/**
 * Where a template opens the creation form: its target, the filter it starts
 * with (the template's own, else the target's default), and its input mapping.
 */
export function getProjectEvaluatorTemplateDefaults(config: {
  scope: ProjectEvaluatorTemplate["scope"];
  defaultFilterCondition: string | null;
  defaultPathMapping: unknown;
}): {
  targetType: ProjectEvaluatorTarget;
  filterCondition: string;
  inputMapping: EvaluatorInputMapping;
} {
  const targetType: ProjectEvaluatorTarget = config.scope ?? "SPAN";
  return {
    targetType,
    filterCondition:
      config.defaultFilterCondition ??
      getDefaultProjectEvaluatorFilterCondition(targetType),
    inputMapping: {
      pathMapping: getProjectEvaluatorTemplatePathMapping(config),
      literalMapping: {},
    },
  };
}

export function buildTemplateCreationMode(
  config: ProjectEvaluatorTemplate
): ProjectEvaluatorCreationMode {
  return {
    kind: "template",
    initialState: {
      ...getProjectEvaluatorTemplateDefaults(config),
      name: config.name,
      description: config.description ?? "",
      outputConfigs: [
        {
          name: config.name,
          optimizationDirection: config.optimizationDirection,
          values: getProjectEvaluatorTemplateChoices(config),
        },
      ],
      defaultMessages: getProjectEvaluatorTemplateMessages(config),
      templateFormat: "MUSTACHE",
      includeExplanation: true,
      inputDescriptions: Object.fromEntries(
        (config.inputs ?? []).map((input) => [input.name, input.description])
      ),
    },
  };
}
