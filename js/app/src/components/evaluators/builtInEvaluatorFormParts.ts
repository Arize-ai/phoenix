import type { ComponentType } from "react";

import { ContainsEvaluatorCodeBlock } from "@phoenix/components/evaluators/ContainsEvaluatorCodeBlock";
import { ContainsEvaluatorArguments } from "@phoenix/components/evaluators/ContainsEvaluatorForm";
import { ExactMatchEvaluatorCodeBlock } from "@phoenix/components/evaluators/ExactMatchEvaluatorCodeBlock";
import { ExactMatchEvaluatorArguments } from "@phoenix/components/evaluators/ExactMatchEvaluatorForm";
import {
  JSONDistanceEvaluatorArgumentsCodeBlock,
  JSONDistanceEvaluatorArguments,
} from "@phoenix/components/evaluators/JSONDistanceEvaluatorForm";
import { LevenshteinDistanceEvaluatorCodeBlock } from "@phoenix/components/evaluators/LevenshteinDistanceEvaluatorCodeBlock";
import { LevenshteinDistanceEvaluatorArguments } from "@phoenix/components/evaluators/LevenshteinDistanceEvaluatorForm";
import { RegexEvaluatorCodeBlock } from "@phoenix/components/evaluators/RegexEvaluatorCodeBlock";
import { RegexEvaluatorArguments } from "@phoenix/components/evaluators/RegexEvaluatorForm";

/**
 * The parts of a built-in evaluator's form. Render them under a
 * `BuiltInEvaluatorFormProvider`.
 */
type BuiltInEvaluatorFormParts = {
  /**
   * The arguments that aren't options. The test bench lists them and won't run
   * until the required ones have a value.
   */
  inputVariableNames: readonly string[];
  /** Every argument, in the order of the evaluator function's parameters. */
  Arguments: ComponentType;
  CodeBlock: ComponentType;
};

const BUILT_IN_EVALUATOR_FORM_PARTS: Partial<
  Record<string, BuiltInEvaluatorFormParts>
> = {
  contains: {
    inputVariableNames: ["text", "words"],
    Arguments: ContainsEvaluatorArguments,
    CodeBlock: ContainsEvaluatorCodeBlock,
  },
  exact_match: {
    inputVariableNames: ["expected", "actual"],
    Arguments: ExactMatchEvaluatorArguments,
    CodeBlock: ExactMatchEvaluatorCodeBlock,
  },
  regex: {
    inputVariableNames: ["pattern", "text"],
    Arguments: RegexEvaluatorArguments,
    CodeBlock: RegexEvaluatorCodeBlock,
  },
  levenshtein_distance: {
    inputVariableNames: ["expected", "actual"],
    Arguments: LevenshteinDistanceEvaluatorArguments,
    CodeBlock: LevenshteinDistanceEvaluatorCodeBlock,
  },
  json_distance: {
    inputVariableNames: ["expected", "actual"],
    Arguments: JSONDistanceEvaluatorArguments,
    CodeBlock: JSONDistanceEvaluatorArgumentsCodeBlock,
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
