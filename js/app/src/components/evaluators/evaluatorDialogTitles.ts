import { useState } from "react";

import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";

export type EvaluatorDialogKindLabel = "LLM" | "code" | "decision" | "built-in";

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
 * The heading of a dataset evaluator dialog. An edit names the evaluator as it
 * was saved, so the heading doesn't change while its name is being edited.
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
