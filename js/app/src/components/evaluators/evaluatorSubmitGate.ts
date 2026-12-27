import { getUnboundRequiredVariables } from "@phoenix/components/evaluators/evaluatorMappingDiagnostics";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import type { EvaluatorStoreInstance } from "@phoenix/store/evaluatorStore";
import type {
  EvaluatorInputMapping,
  EvaluatorRecordKind,
} from "@phoenix/types";

/**
 * What an evaluator form's save button depends on, apart from the fields it
 * validates on press. The button and PXI's submit read the same gate, so PXI
 * cannot save what the human could not.
 */
export type EvaluatorSubmitGateInput = {
  recordKind: EvaluatorRecordKind;
  variables: readonly string[];
  /** The variables that must resolve; every variable when omitted. */
  requiredVariables?: readonly string[];
  /** The verb the button's hint uses, e.g. "create", "save", "attach". */
  submitLabel: string;
  /** How an agent maps an input on this form, named in its refusal. */
  mapWith?: string;
  /** Why the form cannot save yet for some other reason, e.g. still loading. */
  pendingReason?: string | null;
};

export type EvaluatorSubmitGate = {
  isSubmitDisabled: boolean;
  /** Shown beside the disabled button. */
  submitHint?: string;
  /** Why a submit is refused, worded for an agent; null while it may save. */
  blocker: string | null;
};

const DEFAULT_MAP_WITH = "a set_input_mapping edit";

/** The gate for the form as it is, given the mapping in its store. */
export function getEvaluatorSubmitGate({
  recordKind,
  variables,
  requiredVariables,
  submitLabel,
  mapWith = DEFAULT_MAP_WITH,
  pendingReason,
  inputMapping,
}: EvaluatorSubmitGateInput & {
  inputMapping: EvaluatorInputMapping;
}): EvaluatorSubmitGate {
  if (pendingReason) {
    return {
      isSubmitDisabled: true,
      blocker: `Not saved: ${pendingReason}`,
    };
  }
  const unbound = getUnboundRequiredVariables({
    variables,
    requiredVariables,
    inputMapping,
    recordKind,
  });
  if (unbound.length > 0) {
    const names = unbound.join(", ");
    const recordNoun = recordKind === "dataset" ? "example" : recordKind;
    return {
      isSubmitDisabled: true,
      submitHint: `Map ${names} to ${submitLabel}`,
      blocker:
        `Not saved: the form's ${submitLabel} button is disabled because ` +
        `${names} ${unbound.length === 1 ? "has" : "have"} no input mapping. ` +
        `Map ${unbound.length === 1 ? "it" : "each"} to a path on the ` +
        `${recordNoun} (or a literal) with ${mapWith}, then submit again.`,
    };
  }
  return { isSubmitDisabled: false, blocker: null };
}

/**
 * The refusal a blocked submit resolves with, or null when it may save. The
 * mapping is read now rather than from the last render, so a mapping PXI set
 * just before submitting counts.
 */
export function getEvaluatorSubmitRefusal({
  gate,
  store,
}: {
  gate: EvaluatorSubmitGateInput;
  store: EvaluatorStoreInstance;
}): { ok: false; error: string } | null {
  const { blocker } = getEvaluatorSubmitGate({
    ...gate,
    inputMapping: store.getState().evaluator.inputMapping,
  });
  return blocker ? { ok: false, error: blocker } : null;
}

/**
 * The gate the save button renders with. Must be called under an
 * `EvaluatorStoreProvider`.
 */
export function useEvaluatorSubmitGate(
  gate: EvaluatorSubmitGateInput
): EvaluatorSubmitGate {
  const inputMapping = useEvaluatorStore(
    (state) => state.evaluator.inputMapping
  );
  return getEvaluatorSubmitGate({ ...gate, inputMapping });
}
