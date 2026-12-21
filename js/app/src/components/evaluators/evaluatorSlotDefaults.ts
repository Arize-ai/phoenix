import type { EvaluatorRecordKind } from "@phoenix/types";

const RECORD_SLOT_NAMES = ["input", "output", "metadata"] as const;

const DATASET_EXAMPLE_SLOT_NAMES = [
  "input",
  "output",
  "reference",
  "metadata",
] as const;

export type EvaluatorSlotName = (typeof DATASET_EXAMPLE_SLOT_NAMES)[number];

/**
 * Returns the record fields that a variable of the same name reads when it
 * has no mapping. Dataset examples add `reference`.
 */
export function getEvaluatorSlotNames(
  recordKind: EvaluatorRecordKind
): readonly EvaluatorSlotName[] {
  return recordKind === "dataset"
    ? DATASET_EXAMPLE_SLOT_NAMES
    : RECORD_SLOT_NAMES;
}

/**
 * Whether a variable binds without a mapping on this record kind.
 * @param params.name - the variable's name
 * @param params.recordKind - the kind of record the evaluator reads
 */
export function isEvaluatorSlotName({
  name,
  recordKind,
}: {
  name: string;
  recordKind: EvaluatorRecordKind;
}): boolean {
  return (getEvaluatorSlotNames(recordKind) as readonly string[]).includes(
    name
  );
}

/**
 * What an evaluator input's empty path field shows: what the input reads while
 * no path is set. A default input reads its own field; otherwise nothing,
 * which a required input cannot run with.
 */
export function getEvaluatorInputPlaceholder({
  variableName,
  recordKind,
  isRequired,
}: {
  variableName: string;
  recordKind: EvaluatorRecordKind;
  isRequired: boolean;
}): string {
  if (isEvaluatorSlotName({ name: variableName, recordKind })) {
    return variableName;
  }
  return isRequired ? "Required" : "Optional";
}
