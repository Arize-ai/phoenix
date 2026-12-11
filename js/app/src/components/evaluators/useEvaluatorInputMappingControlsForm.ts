import { useCallback, useEffect, useMemo, useRef } from "react";
import { useForm } from "react-hook-form";

import {
  escapeFieldNameForReactHookForm,
  unescapeFieldNameFromReactHookForm,
} from "@phoenix/components/evaluators/fieldNameUtils";
import { normalizeInputMapping } from "@phoenix/components/evaluators/utils";
import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";
import type { EvaluatorInputMapping as EvaluatorInputMappingValue } from "@phoenix/types";

/**
 * Escapes all keys in a mapping object for use with react-hook-form.
 * This prevents dots in keys from being interpreted as nested paths.
 */
function escapeMapping<T>(mapping: Record<string, T>): Record<string, T> {
  const result: Record<string, T> = {};
  for (const [key, value] of Object.entries(mapping)) {
    result[escapeFieldNameForReactHookForm(key)] = value;
  }
  return result;
}

/**
 * Unescapes all keys in a mapping object after reading from react-hook-form.
 * This converts the escaped keys back to their original form with dots.
 */
function unescapeMapping<T>(mapping: Record<string, T>): Record<string, T> {
  const result: Record<string, T> = {};
  for (const [key, value] of Object.entries(mapping)) {
    result[unescapeFieldNameFromReactHookForm(key)] = value;
  }
  return result;
}

/**
 * A react-hook-form instance over the evaluator's input mapping, kept in sync
 * with the evaluator store. A row left blank stores nothing, since every row's
 * controls register whether or not they are filled in.
 */
export const useEvaluatorInputMappingControlsForm = ({
  declaredVariables,
}: {
  /**
   * The variables the evaluator declares. The store only ever holds entries
   * for these: a path left behind by a variable the evaluator no longer
   * declares is still resolved when it runs, and fails it if it matches
   * nothing. The form keeps what was typed, so a variable that comes back
   * brings its path back with it.
   */
  declaredVariables: readonly string[];
}) => {
  const store = useEvaluatorStoreInstance();
  // Initialize RHF from the store once. Subscribing this component to the same
  // mapping values it writes causes controlled input focus/caret churn.
  const initialInputMappingRef = useRef(
    normalizeInputMapping(store.getState().evaluator.inputMapping)
  );
  const { pathMapping, literalMapping } = initialInputMappingRef.current;
  // Escape keys for react-hook-form to prevent dots from being interpreted as nested paths
  const escapedPathMapping = useMemo(
    // eslint-disable-next-line react/refs
    () => escapeMapping(pathMapping),
    [pathMapping]
  );
  const escapedLiteralMapping = useMemo(
    // eslint-disable-next-line react/refs
    () => escapeMapping(literalMapping),
    [literalMapping]
  );
  const form = useForm({
    defaultValues: {
      pathMapping: escapedPathMapping,
      literalMapping: escapedLiteralMapping,
    },
    mode: "onChange",
  });
  // Keyed by content: callers derive the list on every render.
  const declaredKey = JSON.stringify(declaredVariables);
  const declaredNames = useMemo(
    () => new Set<string>(JSON.parse(declaredKey) as string[]),
    [declaredKey]
  );
  const writeToStore = useCallback(
    ({
      pathMapping,
      literalMapping,
    }: {
      pathMapping: Record<string, string>;
      literalMapping: EvaluatorInputMappingValue["literalMapping"];
    }) => {
      const { setPathMapping, setLiteralMapping } = store.getState();
      const write = <T>(mapping: Record<string, T>) =>
        Object.fromEntries(
          Object.entries(pruneEmpty(unescapeMapping(mapping))).filter(([key]) =>
            declaredNames.has(key)
          )
        );
      setPathMapping(write(pathMapping ?? {}));
      setLiteralMapping(write(literalMapping ?? {}));
    },
    [store, declaredNames]
  );
  const subscribe = form.subscribe;
  useEffect(() => {
    return subscribe({
      formState: { isValid: true, values: true },
      callback({ values, isValid }) {
        if (!isValid) {
          return;
        }
        writeToStore(values);
      },
    });
  }, [subscribe, writeToStore]);
  // A change to what the evaluator declares rewrites the store even though no
  // field changed. Mounting does not, so a form nobody touched stays clean.
  const getValues = form.getValues;
  const initialDeclaredKeyRef = useRef(declaredKey);
  const hasDeclaredChangedRef = useRef(false);
  useEffect(() => {
    if (
      !hasDeclaredChangedRef.current &&
      declaredKey === initialDeclaredKeyRef.current
    ) {
      return;
    }
    hasDeclaredChangedRef.current = true;
    writeToStore(getValues());
  }, [declaredKey, writeToStore, getValues]);
  return form;
};

function pruneEmpty<T>(mapping: Record<string, T>): Record<string, T> {
  return Object.fromEntries(
    Object.entries(mapping).filter(
      ([, value]) => value !== undefined && value !== null && value !== ""
    )
  );
}
