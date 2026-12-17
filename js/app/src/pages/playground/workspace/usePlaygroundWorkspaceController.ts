import { useCallback, useEffect, useRef, useState } from "react";
import type {
  BeforeModelChangeArgs,
  TabNode,
  WorkspaceChangedMeta,
  WorkspaceImperativeHandle,
  WorkspaceModel,
  WorkspaceModelInput,
} from "react-resizable-panels";
import { useWorkspaceRef } from "react-resizable-panels";

import { useNotify } from "@phoenix/contexts";
import {
  usePlaygroundContext,
  usePlaygroundStore,
} from "@phoenix/contexts/PlaygroundContext";
import { NUM_MAX_PLAYGROUND_INSTANCES } from "@phoenix/pages/playground/constants";
import { getTaskMenuLabel } from "@phoenix/pages/playground/TaskMenu/taskMenuItems";
import type {
  PlaygroundInstanceSource,
  PlaygroundNormalizedInstance,
} from "@phoenix/store/playground";

import type {
  PlaygroundWorkspaceMode,
  PlaygroundWorkspacePresetId,
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData,
  PlaygroundWorkspaceToolKind,
} from "./playgroundWorkspaceModel";
import {
  buildPresetWorkspaceModel,
  findPrimaryEditorTabsetId,
  findTabLocation,
  getDefaultPresetForMode,
  getHiddenToolTabKinds,
  getTaskTabId,
  listWorkspaceTabsets,
  makeLauncherTab,
  makeTaskTab,
  makeToolTab,
  resolveSavedPlaygroundWorkspaceModel,
} from "./playgroundWorkspaceModel";
import type { ActivePresetSelection } from "./playgroundWorkspacePersistence";
import {
  persistWorkspaceModel,
  readSavedClosedToolKinds,
  readSavedPresetId,
  readSavedWorkspaceModel,
  saveClosedToolKinds,
  savePresetId,
} from "./playgroundWorkspacePersistence";

type TabData = PlaygroundWorkspaceTabData;
type TabsetData = PlaygroundWorkspaceTabsetData;

const CUSTOM_LAYOUT_REASONS = new Set<WorkspaceChangedMeta["reason"]>([
  "move",
  "resize",
  "float",
  "collapse",
  "expand",
]);

function collectTaskIdsInModel(
  model: WorkspaceModel<TabData, TabsetData>
): Set<number> {
  const ids = new Set<number>();
  for (const tabset of listWorkspaceTabsets(model)) {
    for (const tab of tabset.tabs) {
      if (tab.data.kind === "task") {
        ids.add(tab.data.instanceId);
      }
    }
  }
  return ids;
}

function getSelectedTaskInstanceId({
  model,
  activeTabsetId,
}: {
  model: WorkspaceModel<TabData, TabsetData>;
  activeTabsetId: string | undefined;
}): number | null {
  const activeTabset = listWorkspaceTabsets(model).find(
    (tabset) => tabset.id === activeTabsetId
  );
  const activeTab = activeTabset?.tabs.find(
    (tab) => tab.id === activeTabset.selectedId
  );
  return activeTab?.data.kind === "task" ? activeTab.data.instanceId : null;
}

export function getInstanceTabTitle({
  instance,
  index,
}: {
  instance: PlaygroundNormalizedInstance | undefined;
  index: number;
}): string {
  const letter = String.fromCharCode("A".charCodeAt(0) + Math.max(0, index));
  if (!instance) {
    return `Task ${letter}`;
  }
  const label = getTaskMenuLabel(instance);
  if (label) {
    return label;
  }
  if (instance.task.type === "decision") {
    return `Decision ${letter}`;
  }
  if (instance.task.type === "evaluator") {
    return `Evaluator ${letter}`;
  }
  return `Prompt ${letter}`;
}

function addTabToEditorsArea({
  workspace,
  tab,
  workspaceMode,
  preferredTabsetId,
  index,
}: {
  workspace: WorkspaceImperativeHandle<TabData, TabsetData>;
  tab: TabNode<TabData>;
  workspaceMode: PlaygroundWorkspaceMode;
  preferredTabsetId?: string | null;
  index?: number;
}): void {
  const model = workspace.getModel();
  const targetTabsetId = preferredTabsetId ?? findPrimaryEditorTabsetId(model);
  if (targetTabsetId != null) {
    const targetTabset = listWorkspaceTabsets(model).find(
      (tabset) => tabset.id === targetTabsetId
    );
    if (targetTabset?.collapsed) {
      workspace.expandTabset(targetTabsetId);
    }
    workspace.addTab(tab, {
      tabsetId: targetTabsetId,
      index,
      select: true,
    });
    return;
  }
  // No docked editors tabset exists (e.g. it was floated and closed): split a
  // fresh editors area instead of dropping the task into a tool pane.
  workspace.addTab(tab, {
    target: { edge: workspaceMode === "dataset" ? "top" : "left" },
    size: workspaceMode === "dataset" ? "54%" : "58%",
    select: true,
  });
}

function findInsertionTargetForTask({
  model,
  instanceId,
  instanceIds,
}: {
  model: WorkspaceModel<TabData, TabsetData>;
  instanceId: number;
  instanceIds: readonly number[];
}): { tabsetId: string; index: number } | null {
  const storeIndex = instanceIds.indexOf(instanceId);
  if (storeIndex < 0) {
    return null;
  }
  for (let i = storeIndex - 1; i >= 0; i -= 1) {
    const prevLocation = findTabLocation({
      model,
      tabId: getTaskTabId(instanceIds[i]),
    });
    if (prevLocation) {
      return {
        tabsetId: prevLocation.tabset.id,
        index: prevLocation.index + 1,
      };
    }
  }
  for (let i = storeIndex + 1; i < instanceIds.length; i += 1) {
    const nextLocation = findTabLocation({
      model,
      tabId: getTaskTabId(instanceIds[i]),
    });
    if (nextLocation) {
      return {
        tabsetId: nextLocation.tabset.id,
        index: nextLocation.index,
      };
    }
  }
  return null;
}

type CloseEvaluationResult =
  | { status: "allow" }
  | { status: "blocked-running" }
  | {
      status: "confirm-dirty";
      tabs: Array<{ tabId: string; instanceId: number }>;
    };

function evaluateTaskTabsClose({
  tabs,
  instances,
  dirtyInstances,
}: {
  tabs: readonly TabNode<TabData>[];
  instances: readonly PlaygroundNormalizedInstance[];
  dirtyInstances: Record<number, boolean>;
}): CloseEvaluationResult {
  const taskTabs = tabs.filter(
    (tab): tab is TabNode<Extract<TabData, { kind: "task" }>> =>
      tab.data.kind === "task"
  );
  if (taskTabs.length === 0) {
    return { status: "allow" };
  }
  const anyRunActive = instances.some(
    (instance) => instance.activeRunId != null
  );
  if (anyRunActive) {
    return { status: "blocked-running" };
  }
  const hasDirtyTask = taskTabs.some(
    (tab) => dirtyInstances[tab.data.instanceId] === true
  );
  if (hasDirtyTask) {
    return {
      status: "confirm-dirty",
      tabs: taskTabs.map((tab) => ({
        tabId: tab.id,
        instanceId: tab.data.instanceId,
      })),
    };
  }
  return { status: "allow" };
}

export function usePlaygroundWorkspaceController({
  workspaceMode,
  showInputs,
  instanceIds,
}: {
  workspaceMode: PlaygroundWorkspaceMode;
  showInputs: boolean;
  instanceIds: readonly number[];
}) {
  const playgroundStore = usePlaygroundStore();
  const notify = useNotify();
  const workspaceRef = useWorkspaceRef<TabData, TabsetData>();

  const [selectedTaskInstanceId, setSelectedTaskInstanceId] = useState<
    number | null
  >(() => instanceIds[0] ?? null);
  const activeTaskInstanceId =
    selectedTaskInstanceId != null &&
    instanceIds.includes(selectedTaskInstanceId)
      ? selectedTaskInstanceId
      : (instanceIds[0] ?? null);

  const [pendingCloseTabs, setPendingCloseTabs] = useState<
    Array<{ tabId: string; instanceId: number }>
  >([]);

  const titleForInstance = useCallback(
    ({ instanceId, index }: { instanceId: number; index: number }) => {
      const instance = playgroundStore
        .getState()
        .instances.find((item) => item.id === instanceId);
      return getInstanceTabTitle({ instance, index });
    },
    [playgroundStore]
  );

  const [initialBoot] = useState<{
    model: WorkspaceModelInput<TabData, TabsetData>;
    initialPresets: Record<PlaygroundWorkspaceMode, ActivePresetSelection>;
    initialClosedTools: Record<
      PlaygroundWorkspaceMode,
      PlaygroundWorkspaceToolKind[]
    >;
  }>(() => {
    const savedManualPreset = readSavedPresetId("manual");
    const savedDatasetPreset = readSavedPresetId("dataset");
    const initialClosedTools: Record<
      PlaygroundWorkspaceMode,
      PlaygroundWorkspaceToolKind[]
    > = {
      manual: readSavedClosedToolKinds("manual"),
      dataset: readSavedClosedToolKinds("dataset"),
    };
    const fallbackPreset = getDefaultPresetForMode(workspaceMode);
    const resolved = resolveSavedPlaygroundWorkspaceModel({
      saved: readSavedWorkspaceModel(workspaceMode),
      workspaceMode,
      instanceIds,
      showInputs,
      userClosedToolKinds: initialClosedTools[workspaceMode],
      fallbackPresetId: fallbackPreset,
      titleForInstance,
    });
    const initialPresets: Record<
      PlaygroundWorkspaceMode,
      ActivePresetSelection
    > = {
      manual: savedManualPreset,
      dataset: savedDatasetPreset,
    };
    if (resolved.usedFallback) {
      initialPresets[workspaceMode] = fallbackPreset;
    }
    return { model: resolved.model, initialPresets, initialClosedTools };
  });

  const userClosedToolsRef = useRef<
    Record<PlaygroundWorkspaceMode, PlaygroundWorkspaceToolKind[]>
  >(initialBoot.initialClosedTools);

  const updateUserClosedTools = useCallback(
    ({
      targetMode,
      closedToolKinds,
    }: {
      targetMode: PlaygroundWorkspaceMode;
      closedToolKinds: PlaygroundWorkspaceToolKind[];
    }) => {
      userClosedToolsRef.current = {
        ...userClosedToolsRef.current,
        [targetMode]: closedToolKinds,
      };
      saveClosedToolKinds({
        workspaceMode: targetMode,
        closedToolKinds,
      });
    },
    []
  );

  const [presetByMode, setPresetByMode] = useState<
    Record<PlaygroundWorkspaceMode, ActivePresetSelection>
  >(initialBoot.initialPresets);
  const activePreset = presetByMode[workspaceMode];

  const [hiddenToolKinds, setHiddenToolKinds] = useState<
    PlaygroundWorkspaceToolKind[]
  >(() =>
    getHiddenToolTabKinds({
      model: initialBoot.model as WorkspaceModel<TabData, TabsetData>,
      workspaceMode,
      showInputs,
    })
  );

  // Sync preset label and hidden tool chips when switching between manual and
  // dataset modes without calling setState inside an effect.
  const [renderedMode, setRenderedMode] = useState(workspaceMode);
  if (renderedMode !== workspaceMode) {
    setRenderedMode(workspaceMode);
    const savedPreset = readSavedPresetId(workspaceMode);
    const fallbackPreset = getDefaultPresetForMode(workspaceMode);
    const resolved = resolveSavedPlaygroundWorkspaceModel({
      saved: readSavedWorkspaceModel(workspaceMode),
      workspaceMode,
      instanceIds,
      showInputs,
      userClosedToolKinds: readSavedClosedToolKinds(workspaceMode),
      fallbackPresetId: fallbackPreset,
      titleForInstance,
    });
    const nextPreset = resolved.usedFallback ? fallbackPreset : savedPreset;
    setPresetByMode((prev) =>
      prev[workspaceMode] === nextPreset
        ? prev
        : { ...prev, [workspaceMode]: nextPreset }
    );
    setHiddenToolKinds(
      getHiddenToolTabKinds({
        model: resolved.model as WorkspaceModel<TabData, TabsetData>,
        workspaceMode,
        showInputs,
      })
    );
  }

  const updateActivePreset = useCallback(
    ({
      targetMode,
      presetId,
    }: {
      targetMode: PlaygroundWorkspaceMode;
      presetId: ActivePresetSelection;
    }) => {
      setPresetByMode((prev) =>
        prev[targetMode] === presetId
          ? prev
          : { ...prev, [targetMode]: presetId }
      );
      savePresetId({ workspaceMode: targetMode, presetId });
    },
    []
  );

  const workspaceModeRef = useRef(workspaceMode);
  const prevShowInputsRef = useRef(showInputs);
  const prevInstanceIdsRef = useRef<readonly number[]>(instanceIds);

  // Transition between Manual <-> Dataset modes cleanly while keeping live tasks.
  useEffect(() => {
    if (workspaceModeRef.current === workspaceMode) {
      return;
    }
    workspaceModeRef.current = workspaceMode;
    prevShowInputsRef.current = showInputs;

    const workspace = workspaceRef.current;
    if (!workspace) {
      return;
    }

    const fallbackPreset = getDefaultPresetForMode(workspaceMode);
    const savedClosedTools = readSavedClosedToolKinds(workspaceMode);
    userClosedToolsRef.current = {
      ...userClosedToolsRef.current,
      [workspaceMode]: savedClosedTools,
    };
    const resolved = resolveSavedPlaygroundWorkspaceModel({
      saved: readSavedWorkspaceModel(workspaceMode),
      workspaceMode,
      instanceIds: playgroundStore
        .getState()
        .instances.map((instance) => instance.id),
      showInputs,
      userClosedToolKinds: savedClosedTools,
      fallbackPresetId: fallbackPreset,
      titleForInstance,
    });
    workspace.setModel(resolved.model);
    if (resolved.usedFallback) {
      savePresetId({ workspaceMode, presetId: fallbackPreset });
    }
  }, [
    workspaceMode,
    showInputs,
    playgroundStore,
    titleForInstance,
    workspaceRef,
  ]);

  // Show or hide the Inputs tab when TemplateFormat switches to/from NONE in manual mode.
  useEffect(() => {
    if (prevShowInputsRef.current === showInputs) {
      return;
    }
    prevShowInputsRef.current = showInputs;
    const workspace = workspaceRef.current;
    if (!workspace || workspaceMode !== "manual") {
      return;
    }
    const model = workspace.getModel();
    const inputsLocation = findTabLocation({ model, tabId: "inputs" });
    const isInputsUserClosed =
      userClosedToolsRef.current.manual.includes("inputs");
    if (showInputs && !inputsLocation && !isInputsUserClosed) {
      const outputLocation = findTabLocation({ model, tabId: "output" });
      if (outputLocation) {
        workspace.addTab(makeToolTab("inputs"), {
          tabsetId: outputLocation.tabset.id,
          index: 0,
          select: false,
        });
      } else {
        workspace.addTab(makeToolTab("inputs"), {
          target: { edge: "right" },
          size: "40%",
          select: false,
        });
      }
    } else if (!showInputs && inputsLocation) {
      workspace.closeTab("inputs");
    }
  }, [showInputs, workspaceMode, workspaceRef]);

  // Reconcile store instances <-> workspace task tabs.
  useEffect(() => {
    const prevIds = prevInstanceIdsRef.current;
    prevInstanceIdsRef.current = instanceIds;

    const workspace = workspaceRef.current;
    if (!workspace) {
      return;
    }

    const prevSet = new Set(prevIds);
    const nextSet = new Set(instanceIds);
    const removedIds = prevIds.filter((id) => !nextSet.has(id));
    const addedIds = instanceIds.filter((id) => !prevSet.has(id));

    // In-place replacement (e.g. replacing a prompt with a decision or evaluator):
    // swap the tab inside the same tabset and index.
    if (removedIds.length === 1 && addedIds.length === 1) {
      const oldId = removedIds[0];
      const newId = addedIds[0];
      const model = workspace.getModel();
      const oldLocation = findTabLocation({
        model,
        tabId: getTaskTabId(oldId),
      });
      const newAlreadyPresent =
        findTabLocation({ model, tabId: getTaskTabId(newId) }) != null;

      if (oldLocation && !newAlreadyPresent) {
        const nextIndex = instanceIds.indexOf(newId);
        workspace.addTab(
          makeTaskTab({
            instanceId: newId,
            title: titleForInstance({ instanceId: newId, index: nextIndex }),
          }),
          {
            tabsetId: oldLocation.tabset.id,
            index: oldLocation.index,
            select: true,
          }
        );
        workspace.closeTab(getTaskTabId(oldId));
        return;
      }
    }

    for (const removedId of removedIds) {
      const model = workspace.getModel();
      const tabId = getTaskTabId(removedId);
      if (findTabLocation({ model, tabId }) != null) {
        workspace.closeTab(tabId);
      }
    }

    for (const addedId of addedIds) {
      const model = workspace.getModel();
      const tabId = getTaskTabId(addedId);
      if (findTabLocation({ model, tabId }) != null) {
        continue;
      }
      const nextIndex = instanceIds.indexOf(addedId);
      const insertionTarget = findInsertionTargetForTask({
        model,
        instanceId: addedId,
        instanceIds,
      });
      addTabToEditorsArea({
        workspace,
        tab: makeTaskTab({
          instanceId: addedId,
          title: titleForInstance({ instanceId: addedId, index: nextIndex }),
        }),
        workspaceMode,
        preferredTabsetId: insertionTarget?.tabsetId,
        index: insertionTarget?.index,
      });
    }

    const finalModel = workspace.getModel();
    const hasAnyEditorTab = listWorkspaceTabsets(finalModel).some((tabset) =>
      tabset.tabs.some(
        (tab) => tab.data.kind === "task" || tab.data.kind === "launcher"
      )
    );
    if (!hasAnyEditorTab) {
      addTabToEditorsArea({
        workspace,
        tab: makeLauncherTab(),
        workspaceMode,
      });
    }
  }, [instanceIds, titleForInstance, workspaceMode, workspaceRef]);

  const applyPreset = useCallback(
    (presetId: PlaygroundWorkspacePresetId) => {
      const workspace = workspaceRef.current;
      if (!workspace) {
        return;
      }
      const currentInstanceIds = playgroundStore
        .getState()
        .instances.map((instance) => instance.id);
      const model = workspace.setModel(
        buildPresetWorkspaceModel({
          presetId,
          workspaceMode,
          instanceIds: currentInstanceIds,
          showInputs,
          titleForInstance,
        })
      );
      if (currentInstanceIds.length > 0) {
        setSelectedTaskInstanceId(currentInstanceIds[0]);
      }
      updateUserClosedTools({
        targetMode: workspaceMode,
        closedToolKinds: [],
      });
      setHiddenToolKinds(
        getHiddenToolTabKinds({ model, workspaceMode, showInputs })
      );
      updateActivePreset({ targetMode: workspaceMode, presetId });
      persistWorkspaceModel({
        workspaceMode,
        model,
        instanceIds: currentInstanceIds,
      });
    },
    [
      workspaceRef,
      playgroundStore,
      workspaceMode,
      showInputs,
      titleForInstance,
      updateActivePreset,
      updateUserClosedTools,
    ]
  );

  const handleResetLayout = useCallback(() => {
    applyPreset(getDefaultPresetForMode(workspaceMode));
  }, [workspaceMode, applyPreset]);

  const handleRevealToolTab = useCallback(
    (kind: PlaygroundWorkspaceToolKind) => {
      const workspace = workspaceRef.current;
      if (!workspace) {
        return;
      }
      const nextClosed = userClosedToolsRef.current[workspaceMode].filter(
        (closedKind) => closedKind !== kind
      );
      if (
        nextClosed.length !== userClosedToolsRef.current[workspaceMode].length
      ) {
        updateUserClosedTools({
          targetMode: workspaceMode,
          closedToolKinds: nextClosed,
        });
      }
      const model = workspace.getModel();
      const location = findTabLocation({ model, tabId: kind });
      if (!location) {
        workspace.addTab(makeToolTab(kind), {
          target: { edge: kind === "experiment" ? "bottom" : "right" },
          size: "40%",
          select: true,
        });
        const updatedModel = workspace.getModel();
        const addedLocation = findTabLocation({
          model: updatedModel,
          tabId: kind,
        });
        if (addedLocation) {
          workspace.updateTabset(addedLocation.tabset.id, {
            collapsible: true,
          });
        }
        const finalModel = workspace.getModel();
        persistWorkspaceModel({
          workspaceMode,
          model: finalModel,
          instanceIds: playgroundStore
            .getState()
            .instances.map((instance) => instance.id),
        });
        return;
      }
      if (
        model.maximizedTabsetId != null &&
        model.maximizedTabsetId !== location.tabset.id
      ) {
        workspace.restoreTabset();
      }
      if (location.tabset.collapsed) {
        workspace.expandTabset(location.tabset.id);
      }
      workspace.selectTab(kind);
    },
    [playgroundStore, updateUserClosedTools, workspaceMode, workspaceRef]
  );

  // When a run starts, ensure Output (manual) or Experiment (dataset) is visible
  // so users in Focus mode or with a closed results panel see live feedback.
  const isAnyRunActive = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );
  const prevIsAnyRunActiveRef = useRef(isAnyRunActive);
  useEffect(() => {
    const started = !prevIsAnyRunActiveRef.current && isAnyRunActive;
    prevIsAnyRunActiveRef.current = isAnyRunActive;
    if (!started) {
      return;
    }
    handleRevealToolTab(workspaceMode === "dataset" ? "experiment" : "output");
  }, [handleRevealToolTab, isAnyRunActive, workspaceMode]);

  const handleOpenNewLauncher = useCallback(
    (targetTabsetId?: string) => {
      const workspace = workspaceRef.current;
      if (!workspace) {
        return;
      }
      addTabToEditorsArea({
        workspace,
        tab: makeLauncherTab(),
        workspaceMode,
        preferredTabsetId: targetTabsetId,
      });
    },
    [workspaceMode, workspaceRef]
  );

  const handleLauncherSelect = useCallback(
    ({
      launcherTabId,
      source,
      replaceExistingInstanceId,
    }: {
      launcherTabId: string;
      source: PlaygroundInstanceSource;
      replaceExistingInstanceId?: number;
    }) => {
      const workspace = workspaceRef.current;
      const store = playgroundStore.getState();

      if (replaceExistingInstanceId != null) {
        const replacedId = store.replaceInstance({
          instanceId: replaceExistingInstanceId,
          source,
        });
        if (replacedId != null && workspace) {
          workspace.closeTab(launcherTabId);
          setSelectedTaskInstanceId(replacedId);
        }
        return;
      }

      const newInstanceId = store.addInstance(source);
      if (newInstanceId == null || !workspace) {
        return;
      }

      const model = workspace.getModel();
      const launcherLocation = findTabLocation({
        model,
        tabId: launcherTabId,
      });
      const updatedInstances = playgroundStore.getState().instances;
      const newIndex = updatedInstances.findIndex(
        (instance) => instance.id === newInstanceId
      );
      const tab = makeTaskTab({
        instanceId: newInstanceId,
        title: titleForInstance({ instanceId: newInstanceId, index: newIndex }),
      });

      if (launcherLocation) {
        workspace.addTab(tab, {
          tabsetId: launcherLocation.tabset.id,
          index: launcherLocation.index,
          select: true,
        });
        workspace.closeTab(launcherTabId);
      } else {
        addTabToEditorsArea({ workspace, tab, workspaceMode });
      }
      setSelectedTaskInstanceId(newInstanceId);
    },
    [playgroundStore, titleForInstance, workspaceMode, workspaceRef]
  );

  const handleBeforeModelChange = useCallback(
    (args: BeforeModelChangeArgs<TabData, TabsetData>): boolean => {
      if (args.reason !== "close" || args.removedTabs.length === 0) {
        return true;
      }
      const state = playgroundStore.getState();
      const evaluation = evaluateTaskTabsClose({
        tabs: args.removedTabs,
        instances: state.instances,
        dirtyInstances: state.dirtyInstances,
      });
      if (evaluation.status === "blocked-running") {
        notify({
          title: "Stop active runs before closing",
          message: "Wait for the running task to finish or stop it first.",
        });
        return false;
      }
      if (evaluation.status === "confirm-dirty") {
        setPendingCloseTabs(evaluation.tabs);
        return false;
      }
      return true;
    },
    [notify, playgroundStore]
  );

  const handleMiddleClickCloseTab = useCallback(
    (tab: TabNode<TabData>) => {
      if (tab.disableClose) {
        return;
      }
      const workspace = workspaceRef.current;
      if (!workspace) {
        return;
      }
      if (tab.data.kind !== "task") {
        if (tab.data.kind !== "launcher") {
          const closedKind = tab.data.kind;
          const currentClosed = userClosedToolsRef.current[workspaceMode];
          if (!currentClosed.includes(closedKind)) {
            updateUserClosedTools({
              targetMode: workspaceMode,
              closedToolKinds: [...currentClosed, closedKind],
            });
          }
        }
        workspace.closeTab(tab.id);
        return;
      }
      const state = playgroundStore.getState();
      const evaluation = evaluateTaskTabsClose({
        tabs: [tab],
        instances: state.instances,
        dirtyInstances: state.dirtyInstances,
      });
      if (evaluation.status === "blocked-running") {
        notify({
          title: "Stop active runs before closing",
          message: "Wait for the running task to finish or stop it first.",
        });
        return;
      }
      if (evaluation.status === "confirm-dirty") {
        setPendingCloseTabs(evaluation.tabs);
        return;
      }
      if (evaluation.status === "allow") {
        // Delete from the store before closing the tab because closeTab fires
        // onModelChanged synchronously, which serializes slot indices from store order.
        state.deleteInstance(tab.data.instanceId);
        workspace.closeTab(tab.id);
      }
    },
    [
      notify,
      playgroundStore,
      updateUserClosedTools,
      workspaceMode,
      workspaceRef,
    ]
  );

  const handleConfirmDiscardClose = useCallback(() => {
    const workspace = workspaceRef.current;
    const toClose = pendingCloseTabs;
    setPendingCloseTabs([]);
    for (const item of toClose) {
      playgroundStore.getState().deleteInstance(item.instanceId);
      workspace?.closeTab(item.tabId);
    }
  }, [pendingCloseTabs, playgroundStore, workspaceRef]);

  const handleCancelDiscardClose = useCallback(() => {
    setPendingCloseTabs([]);
  }, []);

  // Option-drag on macOS (Ctrl-drag elsewhere) clones a task tab into any split.
  const handleCopyTab = useCallback(
    (tab: TabNode<TabData>): TabNode<TabData> | null => {
      if (tab.data.kind !== "task") {
        return null;
      }
      const state = playgroundStore.getState();
      const anyRunActive = state.instances.some(
        (instance) => instance.activeRunId != null
      );
      if (
        anyRunActive ||
        state.instances.length >= NUM_MAX_PLAYGROUND_INSTANCES
      ) {
        return null;
      }
      const clonedId = state.duplicateInstance(tab.data.instanceId);
      if (clonedId == null) {
        return null;
      }
      const updatedInstances = playgroundStore.getState().instances;
      const newIndex = updatedInstances.findIndex(
        (instance) => instance.id === clonedId
      );
      setSelectedTaskInstanceId(clonedId);
      return makeTaskTab({
        instanceId: clonedId,
        title: titleForInstance({ instanceId: clonedId, index: newIndex }),
      });
    },
    [playgroundStore, titleForInstance]
  );

  const handleModelChanged = useCallback(
    (
      model: WorkspaceModel<TabData, TabsetData>,
      meta: WorkspaceChangedMeta
    ) => {
      const state = playgroundStore.getState();

      const focusedTaskId = getSelectedTaskInstanceId({
        model,
        activeTabsetId: workspaceRef.current?.getActiveTabsetId(),
      });
      if (focusedTaskId != null) {
        setSelectedTaskInstanceId(focusedTaskId);
      }

      if (meta.isUserInteraction && meta.reason === "close") {
        const remainingTaskIds = collectTaskIdsInModel(model);
        for (const instance of state.instances) {
          if (!remainingTaskIds.has(instance.id)) {
            state.deleteInstance(instance.id);
          }
        }
        const newlyHiddenTools = getHiddenToolTabKinds({
          model,
          workspaceMode,
          showInputs,
        });
        const mergedClosedTools = Array.from(
          new Set([
            ...userClosedToolsRef.current[workspaceMode],
            ...newlyHiddenTools,
          ])
        );
        if (
          mergedClosedTools.length !==
          userClosedToolsRef.current[workspaceMode].length
        ) {
          updateUserClosedTools({
            targetMode: workspaceMode,
            closedToolKinds: mergedClosedTools,
          });
        }
      }

      for (const floatingTabset of model.floating ?? []) {
        if (floatingTabset.tabs.length === 0) {
          workspaceRef.current?.closeTabset(floatingTabset.id);
        }
      }

      if (meta.isUserInteraction && CUSTOM_LAYOUT_REASONS.has(meta.reason)) {
        updateActivePreset({ targetMode: workspaceMode, presetId: "custom" });
      }

      setHiddenToolKinds(
        getHiddenToolTabKinds({ model, workspaceMode, showInputs })
      );

      if (meta.reason !== "select" && meta.reason !== "raise") {
        const currentIds = playgroundStore
          .getState()
          .instances.map((instance) => instance.id);
        persistWorkspaceModel({
          workspaceMode,
          model,
          instanceIds: currentIds,
        });
      }
    },
    [
      playgroundStore,
      showInputs,
      updateActivePreset,
      updateUserClosedTools,
      workspaceMode,
      workspaceRef,
    ]
  );

  const handleDockFloatingTabset = useCallback(
    (tabsetId: string) => {
      workspaceRef.current?.moveTabset(tabsetId, { edge: "left" });
    },
    [workspaceRef]
  );

  return {
    workspaceRef,
    initialModel: initialBoot.model,
    activePreset,
    activeTaskInstanceId,
    hiddenToolKinds,
    pendingCloseTabs,
    applyPreset,
    handleResetLayout,
    handleRevealToolTab,
    handleOpenNewLauncher,
    handleLauncherSelect,
    handleBeforeModelChange,
    handleMiddleClickCloseTab,
    handleConfirmDiscardClose,
    handleCancelDiscardClose,
    handleCopyTab,
    handleModelChanged,
    handleDockFloatingTabset,
  };
}
