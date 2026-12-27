import { createContext, type ReactNode, useContext } from "react";

import type { ModelMenuValue } from "@phoenix/components/generative";

/**
 * Turns the evaluator being created into the other kind when a model of the
 * other type is picked: an LLM evaluator into a decision evaluator, or back.
 * Without it, the evaluator's model menu offers only its own kind's models.
 */
export type SwitchEvaluatorModelType = (model: ModelMenuValue) => void;

const EvaluatorModelTypeSwitchContext =
  createContext<SwitchEvaluatorModelType | null>(null);

export function EvaluatorModelTypeSwitchProvider({
  value,
  children,
}: {
  value: SwitchEvaluatorModelType | null;
  children: ReactNode;
}) {
  return (
    <EvaluatorModelTypeSwitchContext.Provider value={value}>
      {children}
    </EvaluatorModelTypeSwitchContext.Provider>
  );
}

export function useEvaluatorModelTypeSwitch(): SwitchEvaluatorModelType | null {
  return useContext(EvaluatorModelTypeSwitchContext);
}
