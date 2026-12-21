import { act, useMemo } from "react";
import { createPortal } from "react-dom";
import type { Root } from "react-dom/client";
import { createRoot } from "react-dom/client";
import type { TabNode, WorkspaceModel } from "react-resizable-panels";
import { Workspace } from "react-resizable-panels";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useShallow } from "zustand/react/shallow";

import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import {
  PlaygroundContext,
  usePlaygroundContext,
} from "@phoenix/contexts/PlaygroundContext";
import { ThemeContext } from "@phoenix/contexts/ThemeContext";
import { createPlaygroundStore } from "@phoenix/store/playground";

import { PlaygroundLayoutPresetMenu } from "../PlaygroundLayoutPresetMenu";
import { PlaygroundNewTaskLauncher } from "../PlaygroundNewTaskLauncher";
import { ToolSlotHost } from "../PlaygroundWorkspace";
import type {
  PlaygroundWorkspaceMode,
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData,
} from "../playgroundWorkspaceModel";
import {
  findTabLocation,
  getTaskTabId,
  listWorkspaceTabsets,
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
      'button[aria-label^="Workspace layout presets"]'
    );
    expect(trigger).not.toBeNull();
    expect(trigger?.getAttribute("aria-label")).toContain("Compare");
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
    workspaceMode?: PlaygroundWorkspaceMode;
    showInputs?: boolean;
  }) {
    const ref: {
      current: ReturnType<typeof usePlaygroundWorkspaceController> | null;
    } = { current: null };

    let currentMode: PlaygroundWorkspaceMode = workspaceMode;
    let currentShowInputs = showInputs;

    function Harness({
      mode,
      inputsVisible,
      onUpdate,
    }: {
      mode: PlaygroundWorkspaceMode;
      inputsVisible: boolean;
      onUpdate: (
        value: ReturnType<typeof usePlaygroundWorkspaceController>
      ) => void;
    }) {
      const instanceIds = usePlaygroundContext(
        useShallow((state) => state.instances.map((instance) => instance.id))
      );
      const controller = usePlaygroundWorkspaceController({
        workspaceMode: mode,
        showInputs: inputsVisible,
        instanceIds,
      });
      const outputSlot = useMemo(() => {
        const el = document.createElement("div");
        el.dataset.testid = "output-slot";
        return el;
      }, []);
      onUpdate(controller);
      return (
        <>
          <Workspace<PlaygroundWorkspaceTabData, PlaygroundWorkspaceTabsetData>
            workspaceRef={controller.workspaceRef}
            defaultModel={controller.initialModel}
            hiddenTabBehavior="keep-mounted"
            copyTab={controller.handleCopyTab}
            onBeforeModelChange={controller.handleBeforeModelChange}
            onModelChanged={controller.handleModelChanged}
            renderTabContent={(tab) => {
              if (tab.data.kind === "output") {
                return <ToolSlotHost slot={outputSlot} scroll="self" />;
              }
              return <div data-testid={`tab-content-${tab.id}`}>{tab.id}</div>;
            }}
          />
          {mode === "manual"
            ? createPortal(
                <div data-testid="unified-output-content">Output content</div>,
                outputSlot,
                "output"
              )
            : null}
        </>
      );
    }

    const handleUpdate = (
      value: ReturnType<typeof usePlaygroundWorkspaceController>
    ) => {
      ref.current = value;
    };

    const renderHarness = () => {
      act(() => {
        root.render(
          <PlaygroundContext.Provider value={store}>
            <Harness
              mode={currentMode}
              inputsVisible={currentShowInputs}
              onUpdate={handleUpdate}
            />
          </PlaygroundContext.Provider>
        );
      });
    };

    renderHarness();

    return {
      get current() {
        if (!ref.current) {
          throw new Error("Controller not mounted");
        }
        return ref.current;
      },
      rerender: (next?: {
        workspaceMode?: PlaygroundWorkspaceMode;
        showInputs?: boolean;
      }) => {
        if (next?.workspaceMode !== undefined) {
          currentMode = next.workspaceMode;
        }
        if (next?.showInputs !== undefined) {
          currentShowInputs = next.showInputs;
        }
        renderHarness();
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

  it("reconciles duplicated tasks in store order, swaps replaced tasks in place, and opens a launcher when the last task is removed", () => {
    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const idA = store.getState().instances[0].id;
    const idB = store
      .getState()
      .addInstance({ type: "new", taskType: "prompt" });
    expect(idB).not.toBeNull();

    const controller = mountController({ store, workspaceMode: "manual" });

    // Duplicate task A -> store order becomes [idA, idCopy, idB].
    act(() => {
      store.getState().duplicateInstance(idA);
    });
    controller.rerender();

    const storeIds = store.getState().instances.map((instance) => instance.id);
    expect(storeIds).toHaveLength(3);
    const workspace = controller.current.workspaceRef.current;
    expect(workspace).not.toBeNull();
    const editorsTabset = listWorkspaceTabsets(workspace!.getModel()).find(
      (tabset) => tabset.tabs.some((tab) => tab.data.kind === "task")
    );
    expect(editorsTabset?.tabs.map((tab) => tab.id)).toEqual(
      storeIds.map((id) => getTaskTabId(id))
    );

    // Replace the middle task in place -> tab stays at index 1.
    const middleId = storeIds[1];
    let replacedId: number | null = null;
    act(() => {
      replacedId = store.getState().replaceInstance({
        instanceId: middleId,
        source: { type: "new", taskType: "decision" },
      });
    });
    expect(replacedId).not.toBeNull();
    controller.rerender();

    const updatedTabset = listWorkspaceTabsets(workspace!.getModel()).find(
      (tabset) => tabset.tabs.some((tab) => tab.data.kind === "task")
    );
    expect(updatedTabset?.tabs.map((tab) => tab.id)).toEqual([
      getTaskTabId(storeIds[0]),
      getTaskTabId(replacedId!),
      getTaskTabId(storeIds[2]),
    ]);

    // Deleting all tasks falls back to a launcher tab in the editors pane.
    act(() => {
      for (const instance of [...store.getState().instances]) {
        store.getState().deleteInstance(instance.id);
      }
    });
    controller.rerender();

    const launcherTab = listWorkspaceTabsets(workspace!.getModel())
      .flatMap((tabset) => tabset.tabs)
      .find((tab) => tab.data.kind === "launcher");
    expect(launcherTab).toBeDefined();
  });

  it("switches between manual and dataset layouts and resets preset label on corrupt dataset storage", () => {
    window.localStorage.setItem(
      getWorkspacePresetStorageKey("dataset"),
      "focus"
    );
    window.localStorage.setItem(
      getWorkspaceStorageKey("dataset"),
      "{corrupt json"
    );

    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const controller = mountController({
      store,
      workspaceMode: "manual",
      showInputs: true,
    });

    expect(controller.current.activePreset).toBe("side-by-side");
    expect(
      findTabLocation({
        model: controller.current.workspaceRef.current!.getModel(),
        tabId: "output",
      })
    ).not.toBeNull();

    controller.rerender({ workspaceMode: "dataset", showInputs: false });

    expect(controller.current.activePreset).toBe("stacked");
    expect(
      findTabLocation({
        model: controller.current.workspaceRef.current!.getModel(),
        tabId: "experiment",
      })
    ).not.toBeNull();
  });

  it("restores Inputs after TemplateFormat None -> reload, while keeping user-closed tool tabs hidden until restored", () => {
    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const controller = mountController({
      store,
      workspaceMode: "manual",
      showInputs: true,
    });
    const workspace = controller.current.workspaceRef.current!;

    // Programmatic hide (TemplateFormat -> None) closes Inputs without marking it user-closed.
    controller.rerender({ showInputs: false });
    expect(
      findTabLocation({ model: workspace.getModel(), tabId: "inputs" })
    ).toBeNull();

    // Simulate reload back to Mustache (showInputs: true): Inputs must come back.
    act(() => root.unmount());
    root = createRoot(container);
    const reloaded = mountController({
      store,
      workspaceMode: "manual",
      showInputs: true,
    });
    expect(
      findTabLocation({
        model: reloaded.current.workspaceRef.current!.getModel(),
        tabId: "inputs",
      })
    ).not.toBeNull();
    expect(reloaded.current.hiddenToolKinds).toEqual([]);

    // User explicitly closes Output via middle-click -> stays hidden across reload until restored.
    const outputLoc = findTabLocation({
      model: reloaded.current.workspaceRef.current!.getModel(),
      tabId: "output",
    });
    expect(outputLoc).not.toBeNull();
    act(() => {
      reloaded.current.handleMiddleClickCloseTab(outputLoc!.tab);
    });
    expect(reloaded.current.hiddenToolKinds).toContain("output");

    act(() => root.unmount());
    root = createRoot(container);
    const afterUserCloseReload = mountController({
      store,
      workspaceMode: "manual",
      showInputs: true,
    });
    expect(afterUserCloseReload.current.hiddenToolKinds).toContain("output");

    act(() => {
      afterUserCloseReload.current.handleRevealToolTab("output");
    });
    expect(afterUserCloseReload.current.hiddenToolKinds).toEqual([]);
    expect(
      findTabLocation({
        model: afterUserCloseReload.current.workspaceRef.current!.getModel(),
        tabId: "output",
      })
    ).not.toBeNull();
  });

  it("keeps the Output DOM slot mounted across workspace tab moves", () => {
    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const controller = mountController({
      store,
      workspaceMode: "manual",
      showInputs: true,
    });
    const workspace = controller.current.workspaceRef.current!;
    const beforeNode = container.querySelector(
      '[data-testid="unified-output-content"]'
    );
    expect(beforeNode).not.toBeNull();

    const beforeSlot = container.querySelector('[data-testid="output-slot"]');
    const beforeTabset = beforeSlot?.closest("[data-tabset]");
    expect(beforeTabset).not.toBeNull();

    // Move Output tab into the editors tabset.
    const editorsTabset = listWorkspaceTabsets(workspace.getModel()).find(
      (tabset) => tabset.tabs.some((tab) => tab.data.kind === "task")
    );
    expect(editorsTabset).toBeDefined();
    act(() => {
      workspace.moveTab("output", {
        tabsetId: editorsTabset!.id,
        region: "center",
      });
    });

    const afterNode = container.querySelector(
      '[data-testid="unified-output-content"]'
    );
    const afterSlot = container.querySelector('[data-testid="output-slot"]');
    const afterTabset = afterSlot?.closest("[data-tabset]");
    expect(afterNode).toBe(beforeNode);
    expect(afterSlot).toBe(beforeSlot);
    expect(afterTabset).not.toBeNull();
    expect(afterTabset).not.toBe(beforeTabset);
    expect(afterSlot?.parentElement?.className).toContain(
      "playground-workspace__content"
    );
  });

  it("saves updated slot indices after middle-click closing a task tab", () => {
    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const idA = store.getState().instances[0].id;
    store.getState().addInstance({ type: "new", taskType: "prompt" });

    const controller = mountController({ store, workspaceMode: "manual" });
    const workspace = controller.current.workspaceRef.current!;
    const tabALocation = findTabLocation({
      model: workspace.getModel(),
      tabId: getTaskTabId(idA),
    });
    expect(tabALocation).not.toBeNull();

    act(() => {
      controller.current.handleMiddleClickCloseTab(tabALocation!.tab);
    });

    const savedRaw = window.localStorage.getItem(
      getWorkspaceStorageKey("manual")
    );
    expect(savedRaw).not.toBeNull();
    expect(savedRaw).toContain('"slot:0"');
    expect(savedRaw).not.toContain('"slot:1"');
  });

  it("reveals Output automatically when a run starts while Output is collapsed", () => {
    const store = createPlaygroundStore({
      modelConfigByProvider: {},
      datasetId: null,
    });
    const instanceId = store.getState().instances[0].id;
    const controller = mountController({ store, workspaceMode: "manual" });
    const workspace = controller.current.workspaceRef.current!;

    act(() => {
      controller.current.applyPreset("focus");
    });
    const collapsedLoc = findTabLocation({
      model: workspace.getModel(),
      tabId: "output",
    });
    expect(collapsedLoc?.tabset.collapsed).toBe(true);

    act(() => {
      store.getState().updateInstance({
        instanceId,
        patch: { activeRunId: 77 },
        dirty: false,
      });
    });

    const expandedLoc = findTabLocation({
      model: workspace.getModel(),
      tabId: "output",
    });
    expect(expandedLoc?.tabset.collapsed).toBeFalsy();
  });
});
