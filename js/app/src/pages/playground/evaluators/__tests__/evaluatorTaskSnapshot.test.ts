import { describe, expect, it } from "vitest";

import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { materializeEvaluatorContext } from "@phoenix/components/evaluators/evaluatorContext";
import { createEvaluatorStore } from "@phoenix/store/evaluatorStore";
import { createPlaygroundStore } from "@phoenix/store/playground";

import { createEvaluatorTaskStoreState } from "../evaluatorTaskSnapshot";

installTestStorage();

describe("createEvaluatorTaskStoreState", () => {
  it("leaves paths unchecked until a dataset example loads", () => {
    const playgroundStore = createPlaygroundStore({
      datasetId: null,
      modelConfigByProvider: {},
    });
    const [first] = playgroundStore.getState().instances;
    const instanceId = playgroundStore.getState().replaceInstance({
      instanceId: first.id,
      source: { type: "new", taskType: "evaluator", evaluatorKind: "CODE" },
    })!;
    const instance = playgroundStore
      .getState()
      .instances.find((candidate) => candidate.id === instanceId)!;
    if (instance.task.type !== "evaluator") throw new Error("not an evaluator");
    const store = createEvaluatorStore(
      createEvaluatorTaskStoreState(instance.task.evaluator)
    );

    const context = materializeEvaluatorContext({
      recordKind: "dataset",
      evaluatorMappingSource: store.getState().evaluatorMappingSource,
      inputMapping: {
        pathMapping: { input: "input.question" },
        literalMapping: {},
      },
    });

    expect(context?.evaluatorInputs[0]).toMatchObject({
      name: "input",
      status: "unverifiable",
    });
  });
});
