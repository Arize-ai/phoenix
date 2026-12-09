import type { ComponentType } from "react";

import { ContainsEvaluatorCodeBlock } from "@phoenix/components/evaluators/ContainsEvaluatorCodeBlock";
import {
  ContainsEvaluatorInputs,
  ContainsEvaluatorSettings,
} from "@phoenix/components/evaluators/ContainsEvaluatorForm";
import { ExactMatchEvaluatorCodeBlock } from "@phoenix/components/evaluators/ExactMatchEvaluatorCodeBlock";
import {
  ExactMatchEvaluatorInputs,
  ExactMatchEvaluatorSettings,
} from "@phoenix/components/evaluators/ExactMatchEvaluatorForm";
import {
  JSONDistanceEvaluatorFormCodeBlock,
  JSONDistanceEvaluatorInputs,
  JSONDistanceEvaluatorSettings,
} from "@phoenix/components/evaluators/JSONDistanceEvaluatorForm";
import { LevenshteinDistanceEvaluatorCodeBlock } from "@phoenix/components/evaluators/LevenshteinDistanceEvaluatorCodeBlock";
import {
  LevenshteinDistanceEvaluatorInputs,
  LevenshteinDistanceEvaluatorSettings,
} from "@phoenix/components/evaluators/LevenshteinDistanceEvaluatorForm";
import { RegexEvaluatorCodeBlock } from "@phoenix/components/evaluators/RegexEvaluatorCodeBlock";
import {
  RegexEvaluatorInputs,
  RegexEvaluatorSettings,
} from "@phoenix/components/evaluators/RegexEvaluatorForm";

/**
 * A built-in evaluator's form, in the pieces the dialog places: the inputs it
 * reads from the example go in the mapping dock, its settings and code in the
 * form body. All render under a `BuiltInEvaluatorFormProvider`.
 */
export type BuiltInEvaluatorFormParts = {
  /** The arguments rendered by `Inputs`, counted by the dock when unmapped. */
  inputVariableNames: readonly string[];
  Inputs: ComponentType;
  Settings: ComponentType;
  CodeBlock: ComponentType;
};

const BUILT_IN_EVALUATOR_FORM_PARTS: Partial<
  Record<string, BuiltInEvaluatorFormParts>
> = {
  contains: {
    inputVariableNames: ["text", "words"],
    Inputs: ContainsEvaluatorInputs,
    Settings: ContainsEvaluatorSettings,
    CodeBlock: ContainsEvaluatorCodeBlock,
  },
  exact_match: {
    inputVariableNames: ["expected", "actual"],
    Inputs: ExactMatchEvaluatorInputs,
    Settings: ExactMatchEvaluatorSettings,
    CodeBlock: ExactMatchEvaluatorCodeBlock,
  },
  regex: {
    inputVariableNames: ["text"],
    Inputs: RegexEvaluatorInputs,
    Settings: RegexEvaluatorSettings,
    CodeBlock: RegexEvaluatorCodeBlock,
  },
  levenshtein_distance: {
    inputVariableNames: ["expected", "actual"],
    Inputs: LevenshteinDistanceEvaluatorInputs,
    Settings: LevenshteinDistanceEvaluatorSettings,
    CodeBlock: LevenshteinDistanceEvaluatorCodeBlock,
  },
  json_distance: {
    inputVariableNames: ["expected", "actual"],
    Inputs: JSONDistanceEvaluatorInputs,
    Settings: JSONDistanceEvaluatorSettings,
    CodeBlock: JSONDistanceEvaluatorFormCodeBlock,
  },
};

export function getBuiltInEvaluatorFormParts(
  builtInEvaluatorName: string
): BuiltInEvaluatorFormParts {
  const parts =
    BUILT_IN_EVALUATOR_FORM_PARTS[builtInEvaluatorName.toLowerCase()];
  if (!parts) {
    throw new Error(`Unknown built-in evaluator: ${builtInEvaluatorName}`);
  }
  return parts;
}
