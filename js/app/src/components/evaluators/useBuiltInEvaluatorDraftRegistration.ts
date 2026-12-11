import { useContext, useEffect, useRef } from "react";

import type { EvaluatorSubmitResult } from "@phoenix/agent/tools/approval";
import { createEvaluatorHostSubmit } from "@phoenix/agent/tools/approval";
import {
  applyBuiltInEvaluatorDraftOperations,
  type BuiltInEvaluatorDraftHost,
  type BuiltInEvaluatorDraftSnapshot,
  createEditBuiltInEvaluatorDraftClientAction,
  createReadBuiltInEvaluatorDraftClientAction,
  createSubmitBuiltInEvaluatorDraftClientAction,
} from "@phoenix/agent/tools/builtInEvaluatorDraft";
import { registerUIOperations } from "@phoenix/agent/uiOperations/catalog";
import {
  editBuiltInEvaluatorDraftOperation,
  readBuiltInEvaluatorDraftOperation,
  submitBuiltInEvaluatorDraftOperation,
} from "@phoenix/agent/uiOperations/operations/builtInEvaluatorDraft";
import { useBuiltInEvaluatorForm } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { AgentContext } from "@phoenix/contexts/AgentContext";
import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";

/**
 * Lets PXI read, edit, and save the open built-in evaluator form. Must be
 * called under `BuiltInEvaluatorFormProvider`: the arguments live in its
 * form, so a mapping edit resets the form as well as the store.
 */
export function useBuiltInEvaluatorDraftRegistration({
  mode,
  inputs,
  requiredInputs,
  submit,
}: {
  mode: "create" | "update";
  inputs: readonly string[];
  requiredInputs: readonly string[];
  submit: () => Promise<EvaluatorSubmitResult>;
}) {
  const agentStore = useContext(AgentContext);
  const store = useEvaluatorStoreInstance();
  const { reset } = useBuiltInEvaluatorForm();
  const latestRef = useRef({ inputs, requiredInputs, submit });
  // eslint-disable-next-line react/refs
  latestRef.current = { inputs, requiredInputs, submit };
  useEffect(() => {
    if (!agentStore) {
      return undefined;
    }
    const buildSnapshot = (): BuiltInEvaluatorDraftSnapshot => {
      const { evaluator, outputConfigs } = store.getState();
      return {
        mode,
        builtInEvaluator: evaluator.globalName,
        name: evaluator.name,
        description: evaluator.description,
        inputs: latestRef.current.inputs,
        requiredInputs: latestRef.current.requiredInputs,
        inputMapping: evaluator.inputMapping,
        outputConfigs,
      };
    };
    const applyOperations: BuiltInEvaluatorDraftHost["applyOperations"] = (
      operations
    ) => {
      const before = buildSnapshot();
      const result = applyBuiltInEvaluatorDraftOperations({
        snapshot: before,
        operations,
      });
      if (!result.ok) {
        return result;
      }
      const state = store.getState();
      const { draft } = result;
      if (draft.name !== before.name) {
        state.setEvaluatorName(draft.name);
      }
      if (draft.description !== before.description) {
        state.setEvaluatorDescription(draft.description);
      }
      if (
        JSON.stringify(draft.inputMapping) !==
        JSON.stringify(before.inputMapping)
      ) {
        reset(draft.inputMapping);
        // Replaced, not set, so the argument fields remount with the new mode.
        state.replaceInputMapping(draft.inputMapping);
      }
      return { ok: true, output: buildSnapshot() };
    };
    let host: BuiltInEvaluatorDraftHost | null = {
      getSnapshot: buildSnapshot,
      applyOperations,
      submit: createEvaluatorHostSubmit({
        getHandleSubmit: () => latestRef.current.submit,
        unmountedError:
          "The built-in evaluator form is not mounted; cannot submit.",
      }),
    };
    const getDraftHost = () => host;
    const shouldAutoAccept = () =>
      agentStore.getState().permissions.edits === "bypass";
    const unregister = registerUIOperations({
      agentStore,
      operations: [
        {
          descriptor: readBuiltInEvaluatorDraftOperation,
          handler: createReadBuiltInEvaluatorDraftClientAction({
            getDraftHost,
          }),
        },
        {
          descriptor: editBuiltInEvaluatorDraftOperation,
          handler: createEditBuiltInEvaluatorDraftClientAction({
            getDraftHost,
            shouldAutoAccept,
          }),
        },
        {
          descriptor: submitBuiltInEvaluatorDraftOperation,
          handler: createSubmitBuiltInEvaluatorDraftClientAction({
            getDraftHost,
            shouldAutoAccept,
          }),
        },
      ],
    });
    return () => {
      host = null;
      unregister();
    };
  }, [agentStore, store, reset, mode]);
}
