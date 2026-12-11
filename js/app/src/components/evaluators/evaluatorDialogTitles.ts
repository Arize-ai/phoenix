import { useState } from "react";

import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";

type EvaluatorDialogKindLabel = "LLM" | "code" | "decision" | "built-in";

export function getCreateEvaluatorTitle(
  kindLabel: EvaluatorDialogKindLabel
): string {
  return `Create new ${kindLabel} evaluator`;
}

export function getEditEvaluatorTitle({
  kindLabel,
  name,
}: {
  kindLabel: EvaluatorDialogKindLabel;
  name: string;
}): string {
  return `Edit ${kindLabel} evaluator “${name}”`;
}

/**
 * Returns a dataset evaluator dialog's title. An edit title uses the saved
 * name, so it doesn't change while the name is edited.
 */
export function useDatasetEvaluatorDialogTitle({
  mode,
  kindLabel,
}: {
  mode: "create" | "update";
  kindLabel: EvaluatorDialogKindLabel;
}): string {
  const store = useEvaluatorStoreInstance();
  const [savedName] = useState(() => store.getState().evaluator.name);
  return mode === "create"
    ? getCreateEvaluatorTitle(kindLabel)
    : getEditEvaluatorTitle({ kindLabel, name: savedName });
}
