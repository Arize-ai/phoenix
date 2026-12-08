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
 * The context fields of a record kind. Left unmapped, a variable reads the
 * context field of the same name, so these are the variables that bind
 * without a mapping. A dataset example also carries its expected output as
 * `reference`.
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

const PLACEHOLDER_TEXT_LENGTH = 60;

/**
 * What an evaluator input's empty path field shows: what the input reads while
 * no path is set. Saved text wins, since the server applies it over anything
 * else; then a default input's own field; otherwise nothing, which a required
 * input cannot run with.
 */
export function getEvaluatorInputPlaceholder({
  variableName,
  recordKind,
  isRequired,
  literal,
}: {
  variableName: string;
  recordKind: EvaluatorRecordKind;
  isRequired: boolean;
  /** Text saved for the input, if any. */
  literal?: string | number | boolean;
}): string {
  if (literal !== undefined) {
    const text = JSON.stringify(literal);
    return text.length > PLACEHOLDER_TEXT_LENGTH
      ? `${text.slice(0, PLACEHOLDER_TEXT_LENGTH - 1)}…`
      : text;
  }
  if (isEvaluatorSlotName({ name: variableName, recordKind })) {
    return variableName;
  }
  return isRequired ? "Required" : "Optional";
}
