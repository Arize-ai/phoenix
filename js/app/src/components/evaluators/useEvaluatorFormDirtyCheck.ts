import { useEffect, useRef } from "react";

import type { PlaygroundStore } from "@phoenix/store";
import type { EvaluatorStoreInstance } from "@phoenix/store/evaluatorStore";

export type EvaluatorFormDirtyCheck = () => boolean;

/**
 * Returns a `trackStore` callback that must be invoked inside the evaluator
 * store provider's render prop.
 */
export function useEvaluatorFormDirtyCheck({
  registerDirtyCheck,
  scope,
  playgroundStore,
  localState,
}: {
  registerDirtyCheck: (check: EvaluatorFormDirtyCheck) => void;
  /** A project evaluator's scope fields. */
  scope?: unknown;
  /** Pass when the form edits a prompt template (LLM evaluators). */
  playgroundStore?: PlaygroundStore;
  /** Additional form state held outside the evaluator and playground stores. */
  localState?: unknown;
}) {
  const storeRef = useRef<EvaluatorStoreInstance | null>(null);
  const scopeRef = useRef(scope);
  scopeRef.current = scope;
  const localStateRef = useRef(localState);
  localStateRef.current = localState;
  const baselineRef = useRef<string | null>(null);
  useEffect(() => {
    const getSnapshot = () => {
      const storeState = storeRef.current?.getState();
      return JSON.stringify({
        evaluator: storeState?.evaluator,
        outputConfigs: storeState?.outputConfigs,
        template: playgroundStore?.getState().instances[0]?.template,
        messages: playgroundStore?.getState().allInstanceMessages,
        scope: scopeRef.current,
        localState: localStateRef.current,
      });
    };
    baselineRef.current = getSnapshot();
    registerDirtyCheck(() =>
      baselineRef.current == null ? true : getSnapshot() !== baselineRef.current
    );
    return () => registerDirtyCheck(() => false);
    // Mount-only: every input feeding the registered closure is read through a
    // ref or stable store handle.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (store: EvaluatorStoreInstance) => {
    storeRef.current = store;
  };
}
