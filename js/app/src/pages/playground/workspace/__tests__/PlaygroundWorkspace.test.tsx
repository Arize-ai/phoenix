import { act } from "react";
import type { Root } from "react-dom/client";
import { createRoot } from "react-dom/client";
import type { TabNode, WorkspaceModel } from "react-resizable-panels";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { PlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { ThemeContext } from "@phoenix/contexts/ThemeContext";
import { createPlaygroundStore } from "@phoenix/store/playground";

import { PlaygroundLayoutPresetMenu } from "../PlaygroundLayoutPresetMenu";
import { PlaygroundNewTaskLauncher } from "../PlaygroundNewTaskLauncher";
import type {
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData,
} from "../playgroundWorkspaceModel";
import {
  buildPresetWorkspaceModel,
  makeTaskTab,
} from "../playgroundWorkspaceModel";
import {
  getWorkspacePresetStorageKey,
  getWorkspaceStorageKey,
} from "../playgroundWorkspacePersistence";
import { usePlaygroundWorkspaceController } from "../usePlaygroundWorkspaceController";

vi.mock("@phoenix/pages/playground/TaskMenu/useTaskMenuOptions", () => ({
  useTaskMenuOptions: () => ({
    promptItems: [],
    decisions: [],
    evaluators: [],
    isLoading: false,
  }),
}));

installTestStorage();

const THEME_VALUE = {
  theme: "dark" as const,
  themeMode: "dark" as const,
  systemTheme: "dark" as const,
  setThemeMode: vi.fn(),
};

describe("PlaygroundLayoutPresetMenu", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  it("exposes the active preset via radio semantics and calls onSelectPreset", () => {
    const onSelectPreset = vi.fn();
    act(() => {
      root.render(
        <ThemeContext.Provider value={THEME_VALUE}>
          <PlaygroundLayoutPresetMenu
            activePreset="compare"
            workspaceMode="manual"
            showInputs
            onSelectPreset={onSelectPreset}
            onResetLayout={vi.fn()}
            onRevealToolTab={vi.fn()}
            onOpenNewLauncher={vi.fn()}
            canAddTask
          />
        </ThemeContext.Provider>
      );
    });

    const trigger = container.querySelector<HTMLButtonElement>(
      'button[aria-label="Workspace layout presets"]'
    );
    expect(trigger).not.toBeNull();
    act(() => {
      trigger?.click();
    });

    const radioGroup = document.querySelector(
      '[role="radiogroup"][aria-label="Workspace layout presets"]'
    );
    expect(radioGroup).not.toBeNull();

    const radios = Array.from(
      document.querySelectorAll<HTMLButtonElement>('[role="radio"]')
    );
    expect(radios).toHaveLength(4);
    const compareRadio = radios.find((el) =>
      el.textContent?.includes("Compare")
    );
    const stackedRadio = radios.find((el) =>
      el.textContent?.includes("Stacked")
    );
    expect(compareRadio?.getAttribute("aria-checked")).toBe("true");
    expect(stackedRadio?.getAttribute("aria-checked")).toBe("false");

    act(() => {
      stackedRadio?.click();
    });
    expect(onSelectPreset).toHaveBeenCalledWith("stacked");
  });
});

describe("PlaygroundNewTaskLauncher", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  it("prompts for confirmation before switching from a prompt workspace to an evaluator workspace", async () => {
    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const firstId = store.getState().instances[0].id;
    store.setState({ dirtyInstances: { [firstId]: true } });

    const onSelectSource = vi.fn();
    act(() => {
      root.render(
        <ThemeContext.Provider value={THEME_VALUE}>
          <PlaygroundContext.Provider value={store}>
            <PlaygroundNewTaskLauncher onSelectSource={onSelectSource} />
          </PlaygroundContext.Provider>
        </ThemeContext.Provider>
      );
    });

    const llmEvalBtn = Array.from(
      container.querySelectorAll<HTMLButtonElement>("button")
    ).find((button) => button.textContent?.includes("LLM Evaluator"));
    expect(llmEvalBtn).not.toBeNull();

    act(() => {
      llmEvalBtn?.click();
    });

    // Confirmation dialog opens with non-question title and dirty warning; onSelectSource not yet called.
    expect(onSelectSource).not.toHaveBeenCalled();
    const heading = document.querySelector("h2");
    expect(heading?.textContent).toBe("Switch to Evaluator workspace");
    expect(document.body.textContent).toContain("unsaved changes");

    const confirmBtn = Array.from(
      document.querySelectorAll<HTMLButtonElement>("button")
    ).find((button) => button.textContent === "Discard & switch");
    expect(confirmBtn).toBeDefined();

    await act(async () => {
      if (confirmBtn) {
        await userEvent.click(confirmBtn);
      }
    });
    expect(onSelectSource).toHaveBeenCalledWith({
      replaceExistingInstanceId: firstId,
      source: { type: "new", taskType: "evaluator", evaluatorKind: "LLM" },
    });
  });
});

describe("usePlaygroundWorkspaceController", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    window.localStorage.clear();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  function mountController({
    store,
    workspaceMode = "manual",
    showInputs = true,
  }: {
    store: ReturnType<typeof createPlaygroundStore>;
    workspaceMode?: "manual" | "dataset";
    showInputs?: boolean;
  }) {
    const ref: {
      current: ReturnType<typeof usePlaygroundWorkspaceController> | null;
    } = { current: null };

    function Harness({
      onUpdate,
    }: {
      onUpdate: (
        value: ReturnType<typeof usePlaygroundWorkspaceController>
      ) => void;
    }) {
      const instanceIds = store
        .getState()
        .instances.map((instance) => instance.id);
      const controller = usePlaygroundWorkspaceController({
        workspaceMode,
        showInputs,
        instanceIds,
      });
      onUpdate(controller);
      return null;
    }

    const handleUpdate = (
      value: ReturnType<typeof usePlaygroundWorkspaceController>
    ) => {
      ref.current = value;
    };

    act(() => {
      root.render(
        <PlaygroundContext.Provider value={store}>
          <Harness onUpdate={handleUpdate} />
        </PlaygroundContext.Provider>
      );
    });

    return {
      get current() {
        if (!ref.current) {
          throw new Error("Controller not mounted");
        }
        return ref.current;
      },
      rerender: () => {
        act(() => {
          root.render(
            <PlaygroundContext.Provider value={store}>
              <Harness onUpdate={handleUpdate} />
            </PlaygroundContext.Provider>
          );
        });
      },
    };
  }

  it("syncs activePreset to the fallback preset when saved layout storage is corrupt", () => {
    window.localStorage.setItem(
      getWorkspacePresetStorageKey("manual"),
      "focus"
    );
    window.localStorage.setItem(
      getWorkspaceStorageKey("manual"),
      "{not valid json"
    );

    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const controller = mountController({ store, workspaceMode: "manual" });

    expect(controller.current.activePreset).toBe("side-by-side");
  });

  it("blocks closing a task tab while any run is active and confirms before closing a dirty task", () => {
    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const instanceId = store.getState().instances[0].id;
    const taskTab: TabNode<PlaygroundWorkspaceTabData> = makeTaskTab({
      instanceId,
      title: "Prompt A",
    });

    const controller = mountController({ store });

    const emptyModel = {} as WorkspaceModel<
      PlaygroundWorkspaceTabData,
      PlaygroundWorkspaceTabsetData
    >;

    // Active run blocks close.
    store.getState().updateInstance({
      instanceId,
      patch: { activeRunId: 99 },
      dirty: false,
    });
    const blocked = controller.current.handleBeforeModelChange({
      reason: "close",
      removedTabs: [taskTab],
      model: emptyModel,
      prevModel: emptyModel,
    });
    expect(blocked).toBe(false);
    expect(controller.current.pendingCloseTabs).toHaveLength(0);

    // Clearing run + marking dirty triggers confirmation instead of immediate close.
    store.getState().updateInstance({
      instanceId,
      patch: { activeRunId: null },
      dirty: true,
    });
    const deferred = controller.current.handleBeforeModelChange({
      reason: "close",
      removedTabs: [taskTab],
      model: emptyModel,
      prevModel: emptyModel,
    });
    expect(deferred).toBe(false);
    controller.rerender();
    expect(controller.current.pendingCloseTabs).toEqual([
      { tabId: `task:${instanceId}`, instanceId },
    ]);

    // Confirming discard removes the instance from the store.
    act(() => {
      controller.current.handleConfirmDiscardClose();
    });
    expect(store.getState().instances).toHaveLength(0);
  });

  it("clones a task instance on copyTab and blocks copyTab while a run is active", () => {
    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const instanceId = store.getState().instances[0].id;
    const taskTab = makeTaskTab({ instanceId, title: "Prompt A" });

    const controller = mountController({ store });

    const clonedTab = controller.current.handleCopyTab(taskTab);
    expect(clonedTab).not.toBeNull();
    expect(store.getState().instances).toHaveLength(2);

    store.getState().updateInstance({
      instanceId,
      patch: { activeRunId: 42 },
      dirty: false,
    });
    expect(controller.current.handleCopyTab(taskTab)).toBeNull();
  });

  it("persists presets separately per workspace mode in localStorage", () => {
    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const controller = mountController({ store, workspaceMode: "manual" });

    const fakeModel = buildPresetWorkspaceModel({
      presetId: "compare",
      workspaceMode: "manual",
      instanceIds: [store.getState().instances[0].id],
      showInputs: true,
      titleForInstance: () => "Prompt A",
    }) as WorkspaceModel<
      PlaygroundWorkspaceTabData,
      PlaygroundWorkspaceTabsetData
    >;

    controller.current.workspaceRef.current = {
      setModel: vi.fn(() => fakeModel),
    } as unknown as NonNullable<typeof controller.current.workspaceRef.current>;

    act(() => {
      controller.current.applyPreset("compare");
    });

    expect(
      window.localStorage.getItem(getWorkspacePresetStorageKey("manual"))
    ).toBe("compare");
    expect(
      window.localStorage.getItem(getWorkspaceStorageKey("manual"))
    ).not.toBeNull();
    expect(
      window.localStorage.getItem(getWorkspacePresetStorageKey("dataset"))
    ).toBeNull();
  });
});
