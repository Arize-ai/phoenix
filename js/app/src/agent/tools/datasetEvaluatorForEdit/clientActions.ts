import {
  editBuiltInEvaluatorDraftOperation,
  readBuiltInEvaluatorDraftOperation,
  testBuiltInEvaluatorDraftOperation,
} from "@phoenix/agent/uiOperations/operations/builtInEvaluatorDraft";
import {
  editCodeEvaluatorDraftOperation,
  readCodeEvaluatorDraftOperation,
  testCodeEvaluatorDraftOperation,
} from "@phoenix/agent/uiOperations/operations/codeEvaluatorDraft";
import {
  editDecisionEvaluatorDraftOperation,
  readDecisionEvaluatorDraftOperation,
  testDecisionEvaluatorDraftOperation,
} from "@phoenix/agent/uiOperations/operations/decisionEvaluatorDraft";
import {
  editLlmEvaluatorDraftOperation,
  readLlmEvaluatorDraftOperation,
  testLlmEvaluatorDraftOperation,
} from "@phoenix/agent/uiOperations/operations/llmEvaluatorDraft";
import type { EvaluatorItem } from "@phoenix/components/evaluators/EvaluatorSelectMenuItem";
import type {
  AgentClientActionResult,
  AgentStore,
} from "@phoenix/store/agentStore";
import { waitForRegisteredClientActions } from "@phoenix/store/agentStore";
import type { EvaluatorKind } from "@phoenix/types";

import { parseOpenDatasetEvaluatorForEditInput } from "./parsers";

const DRAFT_TOOL_NAMES_BY_KIND: Record<EvaluatorKind, readonly string[]> = {
  CODE: [
    readCodeEvaluatorDraftOperation.name,
    editCodeEvaluatorDraftOperation.name,
    testCodeEvaluatorDraftOperation.name,
  ],
  LLM: [
    readLlmEvaluatorDraftOperation.name,
    editLlmEvaluatorDraftOperation.name,
    testLlmEvaluatorDraftOperation.name,
  ],
  DECISION: [
    readDecisionEvaluatorDraftOperation.name,
    editDecisionEvaluatorDraftOperation.name,
    testDecisionEvaluatorDraftOperation.name,
  ],
  BUILTIN: [
    readBuiltInEvaluatorDraftOperation.name,
    editBuiltInEvaluatorDraftOperation.name,
    testBuiltInEvaluatorDraftOperation.name,
  ],
};

const KIND_LABELS: Record<EvaluatorKind, string> = {
  CODE: "code",
  LLM: "LLM",
  DECISION: "decision",
  BUILTIN: "built-in",
};

const ALL_DRAFT_TOOL_NAMES: readonly string[] = Object.values(
  DRAFT_TOOL_NAMES_BY_KIND
).flat();

export type OpenEvaluatorForEditTarget = {
  datasetEvaluatorId: string;
  kind: EvaluatorKind;
  isBuiltIn: boolean;
};

export function createOpenDatasetEvaluatorForEditClientAction({
  agentStore,
  getEvaluators,
  getEditingEvaluator,
  openEvaluatorForEdit,
}: {
  agentStore: AgentStore;
  getEvaluators: () => EvaluatorItem[];
  getEditingEvaluator: () => OpenEvaluatorForEditTarget | null;
  openEvaluatorForEdit: (target: OpenEvaluatorForEditTarget) => void;
}) {
  return async (input: unknown): Promise<AgentClientActionResult> => {
    const parsed = parseOpenDatasetEvaluatorForEditInput(input);
    if (!parsed) {
      return {
        ok: false,
        error: "Invalid evaluators.openForEdit input.",
      };
    }

    const evaluator = getEvaluators().find(
      (candidate) => candidate.id === parsed.datasetEvaluatorId
    );
    if (!evaluator) {
      return {
        ok: false,
        error:
          "That evaluator id is not on the dataset (it may have been deleted). " +
          "Re-check the roster and retry.",
      };
    }

    // The playground opens no edit form for a code or LLM evaluator flagged
    // built-in, so the draft tools would never appear.
    if (evaluator.isBuiltIn && evaluator.kind !== "BUILTIN") {
      return {
        ok: false,
        error:
          "This built-in evaluator can't be edited via the assistant. Code, " +
          "LLM, decision, and built-in evaluators can be opened for editing.",
      };
    }

    // The edit slideovers share one editingEvaluator slot (PlaygroundDatasetSection);
    // opening a second clobbers the first's unsaved draft.
    if (getEditingEvaluator() !== null) {
      return {
        ok: false,
        error:
          "An evaluator form is already open for editing. Ask the user to " +
          "close it, then retry — the open form's unsaved changes are not " +
          "discarded automatically.",
      };
    }

    // Create forms register their kind's draft tools without touching the slot above.
    const registeredClientActions =
      agentStore.getState().registeredClientActions;
    const draftFormMounted = ALL_DRAFT_TOOL_NAMES.some(
      (name) => name in registeredClientActions
    );
    if (draftFormMounted) {
      return {
        ok: false,
        error:
          "An evaluator form is already open. Ask the user to close it, then " +
          "retry — the open form's unsaved changes are not discarded " +
          "automatically.",
      };
    }

    openEvaluatorForEdit({
      datasetEvaluatorId: evaluator.id,
      kind: evaluator.kind,
      isBuiltIn: evaluator.isBuiltIn,
    });

    const isReady = await waitForRegisteredClientActions({
      agentStore,
      names: DRAFT_TOOL_NAMES_BY_KIND[evaluator.kind],
    });
    if (!isReady) {
      return {
        ok: false,
        error:
          "The evaluator form opened, but its draft tools did not finish " +
          "loading. Try opening the evaluator again before reading the draft.",
      };
    }

    return {
      ok: true,
      output: `Opened the ${KIND_LABELS[evaluator.kind]}-evaluator form for editing; draft tools are ready.`,
    };
  };
}
