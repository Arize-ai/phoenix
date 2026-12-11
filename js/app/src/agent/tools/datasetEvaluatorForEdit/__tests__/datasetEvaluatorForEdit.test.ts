import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { EDIT_CODE_EVALUATOR_DRAFT_TOOL_NAME } from "@phoenix/agent/tools/codeEvaluatorDraft";
import {
  editBuiltInEvaluatorDraftOperation,
  readBuiltInEvaluatorDraftOperation,
  testBuiltInEvaluatorDraftOperation,
} from "@phoenix/agent/uiOperations/operations/builtInEvaluatorDraft";
import {
  editDecisionEvaluatorDraftOperation,
  readDecisionEvaluatorDraftOperation,
  testDecisionEvaluatorDraftOperation,
} from "@phoenix/agent/uiOperations/operations/decisionEvaluatorDraft";
import type { EvaluatorItem } from "@phoenix/components/evaluators/EvaluatorSelectMenuItem";
import { createAgentStore } from "@phoenix/store/agentStore";

import { createOpenDatasetEvaluatorForEditClientAction } from "../clientActions";

installTestStorage();

const noop = async () => ({ ok: true as const });

function evaluator(overrides: Partial<EvaluatorItem> = {}): EvaluatorItem {
  return {
    id: "RXY6MQ==",
    kind: "CODE",
    isBuiltIn: false,
    name: "Exact Match",
    ...overrides,
  };
}

describe("open_dataset_evaluator_for_edit client action", () => {
  it.each([
    {
      kind: "DECISION" as const,
      isBuiltIn: false,
      label: "decision",
      tools: [
        readDecisionEvaluatorDraftOperation,
        editDecisionEvaluatorDraftOperation,
        testDecisionEvaluatorDraftOperation,
      ],
    },
    {
      kind: "BUILTIN" as const,
      isBuiltIn: true,
      label: "built-in",
      tools: [
        readBuiltInEvaluatorDraftOperation,
        editBuiltInEvaluatorDraftOperation,
        testBuiltInEvaluatorDraftOperation,
      ],
    },
  ])(
    "opens a $label evaluator once its draft tools register",
    async ({ kind, isBuiltIn, label, tools }) => {
      const agentStore = createAgentStore();
      const action = createOpenDatasetEvaluatorForEditClientAction({
        agentStore,
        getEvaluators: () => [evaluator({ id: "a", kind, isBuiltIn })],
        getEditingEvaluator: () => null,
        openEvaluatorForEdit: () => {
          for (const tool of tools) {
            agentStore.getState().registerClientAction(tool.name, noop);
          }
        },
      });

      const result = await action({ datasetEvaluatorId: "a" });

      expect(result).toEqual({
        ok: true,
        output: `Opened the ${label}-evaluator form for editing; draft tools are ready.`,
      });
    }
  );

  it("rejects a built-in-flagged code/LLM target (compound discriminator)", async () => {
    const agentStore = createAgentStore();
    const action = createOpenDatasetEvaluatorForEditClientAction({
      agentStore,
      getEvaluators: () => [
        evaluator({ id: "a", kind: "LLM", isBuiltIn: true }),
      ],
      getEditingEvaluator: () => null,
      openEvaluatorForEdit: () => {},
    });

    const result = await action({ datasetEvaluatorId: "a" });

    expect(result.ok).toBe(false);
  });

  it("rejects an id that is no longer on the roster", async () => {
    const agentStore = createAgentStore();
    const action = createOpenDatasetEvaluatorForEditClientAction({
      agentStore,
      getEvaluators: () => [evaluator({ id: "a" })],
      getEditingEvaluator: () => null,
      openEvaluatorForEdit: () => {},
    });

    const result = await action({ datasetEvaluatorId: "deleted" });

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.error).toContain("deleted");
    }
  });

  it("rejects opening a different-kind evaluator while the shared edit slot is occupied", async () => {
    const agentStore = createAgentStore();
    // The slot holds a CODE edit and its CODE draft tools are registered; the LLM target's
    // per-kind check would miss the collision, so only the slot guard catches it.
    agentStore
      .getState()
      .registerClientAction(EDIT_CODE_EVALUATOR_DRAFT_TOOL_NAME, noop);
    let openCalled = false;
    const action = createOpenDatasetEvaluatorForEditClientAction({
      agentStore,
      getEvaluators: () => [evaluator({ id: "a", kind: "LLM" })],
      getEditingEvaluator: () => ({
        datasetEvaluatorId: "code-being-edited",
        kind: "CODE",
        isBuiltIn: false,
      }),
      openEvaluatorForEdit: () => {
        openCalled = true;
      },
    });

    const result = await action({ datasetEvaluatorId: "a" });

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.error).toContain("already open");
    }
    expect(openCalled).toBe(false);
    // The mounted code draft action is untouched.
    expect(
      EDIT_CODE_EVALUATOR_DRAFT_TOOL_NAME in
        agentStore.getState().registeredClientActions
    ).toBe(true);
  });

  it("rejects opening a built-in edit form collision via the shared slot", async () => {
    const agentStore = createAgentStore();
    let openCalled = false;
    const action = createOpenDatasetEvaluatorForEditClientAction({
      agentStore,
      getEvaluators: () => [evaluator({ id: "a", kind: "CODE" })],
      getEditingEvaluator: () => ({
        datasetEvaluatorId: "builtin-being-edited",
        kind: "BUILTIN",
        isBuiltIn: true,
      }),
      openEvaluatorForEdit: () => {
        openCalled = true;
      },
    });

    const result = await action({ datasetEvaluatorId: "a" });

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.error).toContain("already open");
    }
    expect(openCalled).toBe(false);
  });

  it("rejects invalid input", async () => {
    const agentStore = createAgentStore();
    const action = createOpenDatasetEvaluatorForEditClientAction({
      agentStore,
      getEvaluators: () => [],
      getEditingEvaluator: () => null,
      openEvaluatorForEdit: () => {},
    });

    const result = await action({ datasetEvaluatorId: "" });

    expect(result).toEqual(
      expect.objectContaining({
        ok: false,
        error: "Invalid evaluators.openForEdit input.",
      })
    );
  });
});
