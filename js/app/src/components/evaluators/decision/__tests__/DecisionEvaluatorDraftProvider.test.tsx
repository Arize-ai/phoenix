import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ModelProviderInfo } from "@phoenix/components/generative/useModelMenuData";
import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";

import { DecisionEvaluatorDraftProvider } from "../DecisionEvaluatorDraftProvider";

const { menuData } = vi.hoisted(() => ({
  menuData: {
    visibleProviders: [] as ModelProviderInfo[],
    modelsByProvider: new Map<string, string[]>(),
    customProviders: [],
  },
}));
vi.mock(
  "@phoenix/components/generative/useModelMenuData",
  async (importOriginal) => ({
    ...(await importOriginal<object>()),
    useModelMenuData: () => menuData,
  })
);

const decisionProvider = (
  info: Pick<ModelProviderInfo, "key" | "name" | "credentialsSet">
): ModelProviderInfo => ({
  dependenciesInstalled: true,
  modelTypes: ["DECISION"],
  ...info,
});

function StartingModel() {
  const model = usePlaygroundContext((state) => state.instances[0]?.model);
  return <span>{`${model?.provider} ${model?.modelName}`}</span>;
}

describe("DecisionEvaluatorDraftProvider", () => {
  let container: HTMLDivElement;
  let root: Root;
  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
    menuData.modelsByProvider = new Map([
      ["OLLAMA", ["llama-decide"]],
      ["OPENAI", ["gpt-6-luna"]],
      ["TYPESAFE", ["jev-latest"]],
    ]);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  const renderStartingModel = async () => {
    await act(async () => {
      root.render(
        <DecisionEvaluatorDraftProvider surface="project">
          <StartingModel />
        </DecisionEvaluatorDraftProvider>
      );
    });
    return container.textContent;
  };

  it("starts on a model whose provider has credentials when the default's has none", async () => {
    menuData.visibleProviders = [
      decisionProvider({
        key: "OLLAMA",
        name: "Ollama",
        credentialsSet: false,
      }),
      decisionProvider({ key: "OPENAI", name: "OpenAI", credentialsSet: true }),
      decisionProvider({
        key: "TYPESAFE",
        name: "TypeSafe",
        credentialsSet: false,
      }),
    ];
    expect(await renderStartingModel()).toBe("OPENAI gpt-6-luna");
  });

  it("keeps the default model when its provider has credentials", async () => {
    menuData.visibleProviders = [
      decisionProvider({ key: "OPENAI", name: "OpenAI", credentialsSet: true }),
      decisionProvider({
        key: "TYPESAFE",
        name: "TypeSafe",
        credentialsSet: true,
      }),
    ];
    expect(await renderStartingModel()).toBe("TYPESAFE jev-latest");
  });
});
