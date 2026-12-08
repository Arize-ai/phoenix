import { resolveEvaluatorPath } from "@phoenix/components/evaluators/evaluatorPathCompletions";
import type { EvaluatorInputMapping } from "@phoenix/types";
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
   * Where the value comes from: a path the author wrote, text saved on the
   * evaluator, or a field of the same name at the top of the evaluation
   * context. Only `path` carries a path worth showing.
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
      // One resolver reads every path this feature writes; a context with
      // nothing in it yet leaves a valid path unverified rather than wrong.
      const resolution = resolveEvaluatorPath({ source, path: mappedPath });
      const status =
        resolution.status === "unverifiable"
          ? "unverified"
          : resolution.status === "unresolved"
            ? missingStatus(variable)
            : resolution.status;
      // The server still resolves the path, and fails on one that matches
      // nothing, but then applies the literal over what it found.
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
    // An unmapped variable binds only from a field of the same name at the top
    // of the context — never by walking into it — so a dotted variable name
    // resolves here exactly as little as it does at evaluation time.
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
 * What each declared variable resolves to on one record. An evaluator that
 * declares no variables has nothing to check: it is not handed the record's
 * fields on their behalf, so none are listed for it.
 *
 * The one place this is derived per record: the row's missing count and the
 * inspector's list both read it. (The dock's counter asks a different
 * question, which variables have nothing to read on any record, and is
 * `useUnboundRequiredVariables`.)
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
