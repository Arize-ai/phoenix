import { useCallback, useMemo, useRef, useState } from "react";

import {
  type EvaluatorSubmitGate,
  type EvaluatorSubmitGateInput,
  getEvaluatorSubmitGate,
} from "@phoenix/components/evaluators/evaluatorSubmitGate";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import {
  type ProjectEvaluatorTarget,
  toEvaluatorRecordKind,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import type { EvaluatorStoreInstance } from "@phoenix/store/evaluatorStore";
import type { EvaluatorInputMapping } from "@phoenix/types";

/**
 * How long a submit waits for the filter field to finish validating. The
 * field reports invalid until the server answers, which includes the moment
 * right after PXI sets a filter and remounts it.
 */
export const FILTER_VALIDITY_SETTLE_TIMEOUT_MS = 3_000;

/** The filter field's validity, as the form tracks it. */
export type ProjectEvaluatorFilterValidity = {
  /** False while the filter does not parse, or is still being validated. */
  isFilterValid: boolean;
  onFilterValidityChange: (isValid: boolean) => void;
  /**
   * Resolves true as soon as the filter is valid, or with its validity once
   * the settle timeout passes.
   */
  waitForValidFilter: () => Promise<boolean>;
};

/** Tracks the filter field's validity for the gate. */
export function useProjectEvaluatorFilterValidity(): ProjectEvaluatorFilterValidity {
  const [isFilterValid, setIsFilterValid] = useState(true);
  // The latest report, outside render, so a submit that runs before the next
  // render reads it.
  const latestRef = useRef(true);
  const waitersRef = useRef(new Set<() => void>());
  const onFilterValidityChange = useCallback((isValid: boolean) => {
    latestRef.current = isValid;
    setIsFilterValid(isValid);
    if (isValid) {
      for (const resolveWaiter of waitersRef.current) {
        resolveWaiter();
      }
      waitersRef.current.clear();
    }
  }, []);
  const waitForValidFilter = useCallback(
    () =>
      latestRef.current
        ? Promise.resolve(true)
        : new Promise<boolean>((resolve) => {
            const resolveWaiter = () => {
              clearTimeout(timeout);
              resolve(true);
            };
            const timeout = setTimeout(() => {
              waitersRef.current.delete(resolveWaiter);
              resolve(latestRef.current);
            }, FILTER_VALIDITY_SETTLE_TIMEOUT_MS);
            waitersRef.current.add(resolveWaiter);
          }),
    []
  );
  return useMemo(
    () => ({ isFilterValid, onFilterValidityChange, waitForValidFilter }),
    [isFilterValid, onFilterValidityChange, waitForValidFilter]
  );
}

/** A project evaluator form's gate input: the shared one, plus its filter. */
export type ProjectEvaluatorSubmitGateInput = Omit<
  EvaluatorSubmitGateInput,
  "recordKind"
> & {
  targetType: ProjectEvaluatorTarget;
  filterValidity: Pick<
    ProjectEvaluatorFilterValidity,
    "isFilterValid" | "waitForValidFilter"
  >;
};

export type ProjectEvaluatorSubmitGate = EvaluatorSubmitGate;

/** How an agent maps an input on an attach form. */
export const ATTACH_MAP_WITH = "evaluators.project.attach.edit";

/** The gate for the form as it is, given the mapping in its store. */
export function getProjectEvaluatorSubmitGate({
  targetType,
  isFilterValid,
  inputMapping,
  ...gate
}: Omit<ProjectEvaluatorSubmitGateInput, "filterValidity"> & {
  isFilterValid: boolean;
  inputMapping: EvaluatorInputMapping;
}): ProjectEvaluatorSubmitGate {
  const recordKind = toEvaluatorRecordKind(targetType);
  if (!gate.pendingReason && !isFilterValid) {
    return {
      isSubmitDisabled: true,
      submitHint: `Fix the ${recordKind} filter to ${gate.submitLabel}`,
      blocker:
        `Not saved: the ${recordKind} filter in the form is invalid, so ` +
        `the form's ${gate.submitLabel} button is disabled. Set a valid ` +
        "filterCondition with evaluators.project.scope.edit (or ask the " +
        "human to fix the filter field), then submit again.",
    };
  }
  return getEvaluatorSubmitGate({ ...gate, recordKind, inputMapping });
}

/** The refusal a blocked submit resolves with, or null when it may save. */
export async function getProjectEvaluatorSubmitRefusal({
  gate: { filterValidity, ...gate },
  store,
}: {
  gate: ProjectEvaluatorSubmitGateInput;
  store: EvaluatorStoreInstance;
}): Promise<{ ok: false; error: string } | null> {
  // A filter PXI just set is still being validated; the human would wait for
  // the button to enable, so the submit waits too.
  const isFilterValid = await filterValidity.waitForValidFilter();
  const { blocker } = getProjectEvaluatorSubmitGate({
    ...gate,
    isFilterValid,
    inputMapping: store.getState().evaluator.inputMapping,
  });
  return blocker ? { ok: false, error: blocker } : null;
}

/**
 * The gate the save button renders with. Must be called under an
 * `EvaluatorStoreProvider`.
 */
export function useProjectEvaluatorSubmitGate({
  filterValidity,
  ...gate
}: ProjectEvaluatorSubmitGateInput): ProjectEvaluatorSubmitGate {
  const inputMapping = useEvaluatorStore(
    (state) => state.evaluator.inputMapping
  );
  return getProjectEvaluatorSubmitGate({
    ...gate,
    isFilterValid: filterValidity.isFilterValid,
    inputMapping,
  });
}
