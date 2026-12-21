import { getEvaluatorRecordNoun } from "@phoenix/components/evaluators/evaluatorContext";
import { resolveEvaluatorPath } from "@phoenix/components/evaluators/evaluatorPathCompletions";
import { isEvaluatorSlotName } from "@phoenix/components/evaluators/evaluatorSlotDefaults";
import type {
  EvaluatorInputMapping,
  EvaluatorRecordKind,
} from "@phoenix/types";
import { isStringKeyedObject } from "@phoenix/typeUtils";

export type EvaluatorMappingDiagnostic = {
  variable: string;
  path: string;
  status:
    | "resolved"
    | "missing"
    | "optional-missing"
    | "invalid"
    | "unverified";
  /**
   * Where the value comes from: a mapped path, a literal value, or a
   * same-named top-level field of the context. Only `path` has a path to show.
   */
  source: "path" | "literal" | "context";
};

export function getEvaluatorMappingDiagnostics({
  context,
  pathMapping,
  literalMapping = {},
  variables,
  requiredVariables = variables,
}: {
  context: unknown;
  pathMapping: Record<string, string>;
  literalMapping?: EvaluatorInputMapping["literalMapping"];
  variables: string[];
  requiredVariables?: string[];
}): EvaluatorMappingDiagnostic[] {
  const requiredVariableNames = new Set(requiredVariables);
  const missingStatus = (variable: string) =>
    requiredVariableNames.has(variable) ? "missing" : "optional-missing";
  const source = isStringKeyedObject(context) ? context : {};
  return variables.map((variable): EvaluatorMappingDiagnostic => {
    const mappedPath = pathMapping[variable];
    if (mappedPath != null) {
      // An empty context can't verify a path, so it is "unverified", not missing.
      // A mapped path that matches nothing fails the run even for an optional
      // parameter, since the server resolves every mapped path.
      const resolution = resolveEvaluatorPath({ source, path: mappedPath });
      const status =
        resolution.status === "unverifiable"
          ? "unverified"
          : resolution.status === "unresolved"
            ? "missing"
            : resolution.status;
      // The server still resolves the path (and fails if it matches nothing),
      // then overrides the value with the literal.
      if (status === "resolved" && Object.hasOwn(literalMapping, variable)) {
        return { variable, path: variable, status, source: "literal" };
      }
      return { variable, path: mappedPath, status, source: "path" };
    }
    if (Object.hasOwn(literalMapping, variable)) {
      return {
        variable,
        path: variable,
        status: "resolved",
        source: "literal",
      };
    }
    // Matches the server: an unmapped variable only binds to a top-level field
    // of the same name. A dotted name is not treated as a path.
    if (isStringKeyedObject(context) && variable in context) {
      return {
        variable,
        path: variable,
        status: "resolved",
        source: "context",
      };
    }
    return {
      variable,
      path: variable,
      status: missingStatus(variable),
      source: "context",
    };
  });
}

/**
 * Resolves each declared variable against one record's context. Returns an
 * empty list when the evaluator declares no variables.
 *
 * Used for both the row's missing count and the inspector's variable list.
 * For variables unbound across all records, see `useUnboundRequiredVariables`.
 */
export function getRecordMappingDiagnostics({
  context,
  inputMapping,
  declaredVariables,
  requiredVariables,
}: {
  context: unknown;
  inputMapping: EvaluatorInputMapping;
  declaredVariables: readonly string[];
  requiredVariables?: readonly string[];
}): EvaluatorMappingDiagnostic[] {
  return getEvaluatorMappingDiagnostics({
    context,
    pathMapping: inputMapping.pathMapping,
    literalMapping: inputMapping.literalMapping,
    variables: [...declaredVariables],
    requiredVariables: requiredVariables && [...requiredVariables],
  });
}

/**
 * Returns the required variables with no path, no text, and no record field
 * of the same name. An evaluator saved this way fails on every record.
 */
export function getUnboundRequiredVariables({
  variables,
  requiredVariables = variables,
  inputMapping,
  recordKind,
}: {
  variables: readonly string[];
  requiredVariables?: readonly string[];
  inputMapping: EvaluatorInputMapping;
  recordKind: EvaluatorRecordKind;
}): string[] {
  const required = new Set(requiredVariables);
  return variables.filter(
    (variable) =>
      required.has(variable) &&
      !isEvaluatorSlotName({ name: variable, recordKind }) &&
      !inputMapping.pathMapping[variable] &&
      !Object.hasOwn(inputMapping.literalMapping, variable)
  );
}

/**
 * Returns the message for a required variable or path that reads nothing on
 * the record.
 */
export function formatMissingBindingMessage({
  diagnostic,
  recordKind,
}: {
  diagnostic: EvaluatorMappingDiagnostic;
  recordKind: EvaluatorRecordKind;
}): string {
  const subject =
    diagnostic.source === "path" ? diagnostic.path : diagnostic.variable;
  return `${subject} does not exist on this ${getEvaluatorRecordNoun(recordKind)}, so evaluation fails`;
}
