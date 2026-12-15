import { css } from "@emotion/react";
import type { MouseEvent as ReactMouseEvent, ReactNode } from "react";
import {
  Suspense,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { createPortal } from "react-dom";
import type {
  BeforeModelChangeArgs,
  DragPreviewState,
  TabNode,
  TabRenderProps,
  TabsetNode,
  WorkspaceChangedMeta,
  WorkspaceModel,
  WorkspaceModelInput,
} from "react-resizable-panels";
import {
  TabCloseButton,
  TabsetCollapseButton,
  TabsetMaximizeButton,
  useParentTabset,
  useParentTabsetState,
  useTabListOverflow,
  useWorkspaceRef,
  Workspace,
} from "react-resizable-panels";
import { useShallow } from "zustand/react/shallow";

import {
  Button,
  Counter,
  Dialog,
  Flex,
  Icon,
  IconButton,
  Icons,
  Loading,
  Menu,
  MenuContainer,
  MenuItem,
  MenuTrigger,
  Modal,
  ModalOverlay,
  ProgressCircle,
  SegmentedControl,
  SegmentedControlItem,
  Text,
  View,
} from "@phoenix/components";
import { AlphabeticIndexIcon } from "@phoenix/components/AlphabeticIndexIcon";
import {
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@phoenix/components/core/dialog";
import { useDerivedPlaygroundVariables } from "@phoenix/components/playground/useDerivedPlaygroundVariables";
import { GripResizeHandle } from "@phoenix/components/resize";
import { TableSkeleton } from "@phoenix/components/table";
import { TemplateFormats } from "@phoenix/components/templateEditor/constants";
import {
  usePlaygroundContext,
  usePlaygroundStore,
} from "@phoenix/contexts/PlaygroundContext";
import { NUM_MAX_PLAYGROUND_INSTANCES } from "@phoenix/pages/playground/constants";
import { EvaluatorPlaygroundEmptySource } from "@phoenix/pages/playground/evaluators";
import { PlaygroundDatasetSection } from "@phoenix/pages/playground/PlaygroundDatasetSection";
import { PlaygroundDatasetSelect } from "@phoenix/pages/playground/PlaygroundDatasetSelect";
import { PlaygroundDecisionOutput } from "@phoenix/pages/playground/PlaygroundDecisionOutput";
import { PlaygroundInput } from "@phoenix/pages/playground/PlaygroundInput";
import { PlaygroundOutput } from "@phoenix/pages/playground/PlaygroundOutput";
import { PlaygroundTaskInstance } from "@phoenix/pages/playground/PlaygroundTaskInstance";
import { getTaskMenuLabel } from "@phoenix/pages/playground/TaskMenu/taskMenuItems";
import type {
  PlaygroundInstanceSource,
  PlaygroundNormalizedInstance,
} from "@phoenix/store/playground";
import {
  getPlaygroundMode,
  isDecisionInstance,
} from "@phoenix/store/playground";
import { assertUnreachable } from "@phoenix/typeUtils";

import { PlaygroundLayoutPresetMenu } from "./PlaygroundLayoutPresetMenu";
import { PlaygroundNewTaskLauncher } from "./PlaygroundNewTaskLauncher";
import type {
  PlaygroundWorkspaceMode,
  PlaygroundWorkspacePresetId,
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData,
} from "./playgroundWorkspaceModel";
import {
  buildPresetWorkspaceModel,
  findPrimaryEditorTabsetId,
  findTabLocation,
  getDefaultPresetForMode,
  getTaskTabId,
  getWorkspacePresetStorageKey,
  getWorkspaceStorageKey,
  listWorkspaceTabsets,
  makeLauncherTab,
  makeTaskTab,
  makeToolTab,
  resolveSavedPlaygroundWorkspaceModel,
  serializePlaygroundWorkspaceModel,
  TASK_TABSET_MIN_HEIGHT,
  TASK_TABSET_MIN_WIDTH,
} from "./playgroundWorkspaceModel";

type TabData = PlaygroundWorkspaceTabData;
type TabsetData = PlaygroundWorkspaceTabsetData;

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

const CUSTOM_LAYOUT_REASONS = new Set<WorkspaceChangedMeta["reason"]>([
  "move",
  "resize",
  "float",
  "collapse",
  "expand",
]);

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

function getInstanceTabTitle(
  instance: PlaygroundNormalizedInstance | undefined,
  index: number
): string {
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

function readSavedPresetId(
  workspaceMode: PlaygroundWorkspaceMode
): PlaygroundWorkspacePresetId | "custom" {
  try {
    const raw = window.localStorage.getItem(
      getWorkspacePresetStorageKey(workspaceMode)
    );
    if (
      raw === "side-by-side" ||
      raw === "compare" ||
      raw === "stacked" ||
      raw === "focus" ||
      raw === "custom"
    ) {
      return raw;
    }
  } catch {
    // Storage may be unavailable.
  }
  return getDefaultPresetForMode(workspaceMode);
}

function savePresetId({
  workspaceMode,
  presetId,
}: {
  workspaceMode: PlaygroundWorkspaceMode;
  presetId: PlaygroundWorkspacePresetId | "custom";
}) {
  try {
    window.localStorage.setItem(
      getWorkspacePresetStorageKey(workspaceMode),
      presetId
    );
  } catch {
    // Storage may be full or blocked.
  }
}

function readSavedModelString(
  workspaceMode: PlaygroundWorkspaceMode
): string | null {
  try {
    return window.localStorage.getItem(getWorkspaceStorageKey(workspaceMode));
  } catch {
    return null;
  }
}

function persistWorkspaceModel({
  workspaceMode,
  model,
  instanceIds,
}: {
  workspaceMode: PlaygroundWorkspaceMode;
  model: WorkspaceModel<TabData, TabsetData>;
  instanceIds: readonly number[];
}) {
  const serialized = serializePlaygroundWorkspaceModel({ model, instanceIds });
  if (!serialized) {
    return;
  }
  try {
    window.localStorage.setItem(
      getWorkspaceStorageKey(workspaceMode),
      JSON.stringify(serialized)
    );
  } catch {
    // Storage may be full or blocked.
  }
}

type ToolSlots = Record<"inputs" | "output" | "experiment", HTMLElement>;

function createToolSlots(): ToolSlots {
  const makeSlot = (name: string) => {
    const element = document.createElement("div");
    element.className = "playground-workspace__slot";
    element.dataset.slot = name;
    return element;
  };
  return {
    inputs: makeSlot("inputs"),
    output: makeSlot("output"),
    experiment: makeSlot("experiment"),
  };
}

export type PlaygroundWorkspaceProps = {
  datasetId: string | null;
  splitIds?: string[];
  appendedMessagesPath?: string | null;
  availablePaths: string[] | undefined;
  isCodeEvaluatorFormOpen: boolean;
  onCodeEvaluatorFormOpenChange: (isOpen: boolean) => void;
  isLlmEvaluatorFormOpen: boolean;
  onLlmEvaluatorFormOpenChange: (isOpen: boolean) => void;
  /** Renders the header controls slot so the Layout Preset menu can sit in PageHeader. */
  renderHeader: (layoutPresetMenu: ReactNode) => ReactNode;
};

/**
 * IDE-style docking workspace for the Playground (Space B):
 * - First-class dynamic task tabs (Prompt / Decision / Evaluator) & New Task launcher tabs
 * - Collapsible, floatable, maximizable tool tabs (Inputs, unified Output, Experiment)
 * - Option/Alt-drag to duplicate a task tab into any split
 * - Visual layout presets + per-mode persistence
 */
export function PlaygroundWorkspace({
  datasetId,
  splitIds,
  appendedMessagesPath,
  availablePaths,
  isCodeEvaluatorFormOpen,
  onCodeEvaluatorFormOpenChange,
  isLlmEvaluatorFormOpen,
  onLlmEvaluatorFormOpenChange,
  renderHeader,
}: PlaygroundWorkspaceProps) {
  const playgroundStore = usePlaygroundStore();
  const templateFormat = usePlaygroundContext((state) => state.templateFormat);
  const mode = usePlaygroundContext((state) =>
    getPlaygroundMode(state.instances)
  );
  const instanceIds = usePlaygroundContext(
    useShallow((state) => state.instances.map((instance) => instance.id))
  );
  const decisionInstanceIds = usePlaygroundContext(
    useShallow((state) =>
      state.instances.filter(isDecisionInstance).map((instance) => instance.id)
    )
  );
  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );

  const isDatasetMode = datasetId != null;
  const workspaceMode: PlaygroundWorkspaceMode =
    isDatasetMode || mode === "evaluator" ? "dataset" : "manual";
  const showInputs =
    workspaceMode === "manual" && templateFormat !== TemplateFormats.NONE;

  const workspaceRef = useWorkspaceRef<TabData, TabsetData>();
  const [toolSlots] = useState<ToolSlots>(createToolSlots);

  // Track which task tab was most recently interacted with so the unified
  // Output pane's "Active tab" filter follows focus cleanly.
  const [selectedTaskInstanceId, setSelectedTaskInstanceId] = useState<
    number | null
  >(() => instanceIds[0] ?? null);
  const activeTaskInstanceId =
    selectedTaskInstanceId != null &&
    instanceIds.includes(selectedTaskInstanceId)
      ? selectedTaskInstanceId
      : (instanceIds[0] ?? null);

  const [presetByMode, setPresetByMode] = useState<
    Record<PlaygroundWorkspaceMode, PlaygroundWorkspacePresetId | "custom">
  >(() => ({
    manual: readSavedPresetId("manual"),
    dataset: readSavedPresetId("dataset"),
  }));
  const activePreset = presetByMode[workspaceMode];

  const updateActivePreset = useCallback(
    (
      targetMode: PlaygroundWorkspaceMode,
      presetId: PlaygroundWorkspacePresetId | "custom"
    ) => {
      setPresetByMode((prev) =>
        prev[targetMode] === presetId
          ? prev
          : { ...prev, [targetMode]: presetId }
      );
      savePresetId({ workspaceMode: targetMode, presetId });
    },
    []
  );

  // Pending close confirmation when closing dirty task tabs via the tab close button.
  const [pendingCloseTabs, setPendingCloseTabs] = useState<
    Array<{ tabId: string; instanceId: number }>
  >([]);

  const titleForInstance = useCallback(
    (instanceId: number, index: number) => {
      const instance = playgroundStore
        .getState()
        .instances.find((item) => item.id === instanceId);
      return getInstanceTabTitle(instance, index);
    },
    [playgroundStore]
  );

  const [initialModel] = useState<WorkspaceModelInput<TabData, TabsetData>>(
    () => {
      const fallbackPreset = getDefaultPresetForMode(workspaceMode);
      return resolveSavedPlaygroundWorkspaceModel({
        saved: readSavedModelString(workspaceMode),
        workspaceMode,
        instanceIds,
        showInputs,
        fallbackPresetId: fallbackPreset,
        titleForInstance,
      });
    }
  );

  // Keep refs to latest values for callbacks & mode/instance reconcilers.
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

    const nextPreset = readSavedPresetId(workspaceMode);
    const fallbackPreset =
      nextPreset === "custom"
        ? getDefaultPresetForMode(workspaceMode)
        : nextPreset;
    const nextModel = resolveSavedPlaygroundWorkspaceModel({
      saved: readSavedModelString(workspaceMode),
      workspaceMode,
      instanceIds: playgroundStore
        .getState()
        .instances.map((instance) => instance.id),
      showInputs,
      fallbackPresetId: fallbackPreset,
      titleForInstance,
    });
    workspace.setModel(nextModel);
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
    const hasInputs = findTabLocation({ model, tabId: "inputs" }) != null;
    if (!showInputs && hasInputs) {
      workspace.closeTab("inputs");
    } else if (showInputs && !hasInputs) {
      const outputLocation = findTabLocation({ model, tabId: "output" });
      if (outputLocation) {
        workspace.addTab(makeToolTab("inputs"), {
          target: { tabsetId: outputLocation.tabset.id, region: "top" },
          size: "34%",
          select: true,
        });
      } else {
        workspace.addTab(makeToolTab("inputs"), {
          target: { edge: "right" },
          size: "35%",
          select: true,
        });
      }
    }
  }, [showInputs, workspaceMode, workspaceRef]);

  // Reconcile store instances (add / replace / delete from PXI, TaskMenu, or
  // internal buttons) with Workspace tabs.
  useEffect(() => {
    const prevIds = prevInstanceIdsRef.current;
    prevInstanceIdsRef.current = instanceIds;

    const workspace = workspaceRef.current;
    if (!workspace) {
      return;
    }

    const removedIds = prevIds.filter((id) => !instanceIds.includes(id));
    const addedIds = instanceIds.filter((id) => !prevIds.includes(id));

    if (removedIds.length === 0 && addedIds.length === 0) {
      return;
    }

    // In-place replacement (e.g. TaskMenu switching Prompt -> Decision/Evaluator).
    if (
      prevIds.length === instanceIds.length &&
      removedIds.length === 1 &&
      addedIds.length === 1
    ) {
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
            title: titleForInstance(newId, nextIndex),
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

    // Close removed task tabs.
    for (const removedId of removedIds) {
      const model = workspace.getModel();
      const tabId = getTaskTabId(removedId);
      if (findTabLocation({ model, tabId }) != null) {
        workspace.closeTab(tabId);
      }
    }

    // Add newly created task tabs that aren't already in the workspace.
    for (const addedId of addedIds) {
      const model = workspace.getModel();
      const tabId = getTaskTabId(addedId);
      if (findTabLocation({ model, tabId }) != null) {
        continue;
      }
      const nextIndex = instanceIds.indexOf(addedId);
      const targetTabsetId = findPrimaryEditorTabsetId(model);
      workspace.addTab(
        makeTaskTab({
          instanceId: addedId,
          title: titleForInstance(addedId, nextIndex),
        }),
        {
          tabsetId: targetTabsetId,
          select: true,
        }
      );
    }

    // Never leave the editor area with zero task or launcher tabs.
    const finalModel = workspace.getModel();
    const hasAnyEditorTab = listWorkspaceTabsets(finalModel).some((tabset) =>
      tabset.tabs.some(
        (tab) => tab.data.kind === "task" || tab.data.kind === "launcher"
      )
    );
    if (!hasAnyEditorTab) {
      const targetTabsetId = findPrimaryEditorTabsetId(finalModel);
      workspace.addTab(makeLauncherTab(), {
        tabsetId: targetTabsetId,
        select: true,
      });
    }
  }, [instanceIds, titleForInstance, workspaceRef]);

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
      updateActivePreset(workspaceMode, presetId);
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
    ]
  );

  const handleResetLayout = useCallback(() => {
    const defaultPreset = getDefaultPresetForMode(workspaceMode);
    applyPreset(defaultPreset);
  }, [workspaceMode, applyPreset]);

  const handleRevealToolTab = useCallback(
    (kind: "inputs" | "output" | "experiment") => {
      const workspace = workspaceRef.current;
      if (!workspace) {
        return;
      }
      const model = workspace.getModel();
      const location = findTabLocation({ model, tabId: kind });
      if (!location) {
        workspace.addTab(makeToolTab(kind), {
          target: { edge: kind === "experiment" ? "bottom" : "right" },
          size: "40%",
          select: true,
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
    [workspaceRef]
  );

  const handleOpenNewLauncher = useCallback(
    (targetTabsetId?: string) => {
      const workspace = workspaceRef.current;
      if (!workspace) {
        return;
      }
      const model = workspace.getModel();
      const tabsetId = targetTabsetId ?? findPrimaryEditorTabsetId(model);
      const targetTabset = listWorkspaceTabsets(model).find(
        (tabset) => tabset.id === tabsetId
      );
      if (targetTabset?.collapsed) {
        workspace.expandTabset(tabsetId);
      }
      workspace.addTab(makeLauncherTab(), { tabsetId, select: true });
    },
    [workspaceRef]
  );

  // Resolve a choice made inside a "New task" launcher tab by creating or
  // replacing the store instance and swapping the tab in-place.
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
        title: titleForInstance(newInstanceId, newIndex),
      });

      if (launcherLocation) {
        workspace.addTab(tab, {
          tabsetId: launcherLocation.tabset.id,
          index: launcherLocation.index,
          select: true,
        });
        workspace.closeTab(launcherTabId);
      } else {
        workspace.addTab(tab, {
          tabsetId: findPrimaryEditorTabsetId(model),
          select: true,
        });
      }
      setSelectedTaskInstanceId(newInstanceId);
    },
    [playgroundStore, titleForInstance, workspaceRef]
  );

  // Guard user tab closes: never close during an active run, and confirm before
  // discarding unsaved changes in a task tab.
  const handleBeforeModelChange = useCallback(
    (args: BeforeModelChangeArgs<TabData, TabsetData>): boolean => {
      if (args.reason !== "close" || args.removedTabs.length === 0) {
        return true;
      }
      const state = playgroundStore.getState();
      const removedTaskTabs = args.removedTabs.filter(
        (tab): tab is TabNode<Extract<TabData, { kind: "task" }>> =>
          tab.data.kind === "task"
      );
      if (removedTaskTabs.length === 0) {
        return true;
      }
      const anyRunActive = state.instances.some(
        (instance) => instance.activeRunId != null
      );
      if (anyRunActive) {
        return false;
      }
      const dirtyTaskTabs = removedTaskTabs.filter(
        (tab) => state.dirtyInstances[tab.data.instanceId] === true
      );
      if (dirtyTaskTabs.length > 0) {
        setPendingCloseTabs(
          removedTaskTabs.map((tab) => ({
            tabId: tab.id,
            instanceId: tab.data.instanceId,
          }))
        );
        return false;
      }
      return true;
    },
    [playgroundStore]
  );

  const handleConfirmDiscardClose = useCallback(() => {
    const workspace = workspaceRef.current;
    const toClose = pendingCloseTabs;
    setPendingCloseTabs([]);
    for (const item of toClose) {
      workspace?.closeTab(item.tabId);
      playgroundStore.getState().deleteInstance(item.instanceId);
    }
  }, [pendingCloseTabs, playgroundStore, workspaceRef]);

  // Option/Alt-drag a task tab to clone it into any split or tabset.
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
        title: titleForInstance(clonedId, newIndex),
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

      // Sync active task focus when the user selects or moves a task tab.
      const focusedTaskId = getSelectedTaskInstanceId({
        model,
        activeTabsetId: workspaceRef.current?.getActiveTabsetId(),
      });
      if (focusedTaskId != null) {
        setSelectedTaskInstanceId(focusedTaskId);
      }

      // If the user closed a clean task tab, remove its instance from the store.
      if (meta.isUserInteraction && meta.reason === "close") {
        const remainingTaskIds = collectTaskIdsInModel(model);
        for (const instance of state.instances) {
          if (!remainingTaskIds.has(instance.id)) {
            state.deleteInstance(instance.id);
          }
        }
      }

      // Close any floating window once all of its inner tabs have been closed
      // or dragged out so empty popouts never linger on screen.
      for (const floatingTabset of model.floating ?? []) {
        if (floatingTabset.tabs.length === 0) {
          workspaceRef.current?.closeTabset(floatingTabset.id);
        }
      }

      // Mark layout as "custom" when the user manually rearranges or resizes.
      if (meta.isUserInteraction && CUSTOM_LAYOUT_REASONS.has(meta.reason)) {
        updateActivePreset(workspaceMode, "custom");
      }

      // Persist structural changes to localStorage.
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
    [playgroundStore, updateActivePreset, workspaceMode, workspaceRef]
  );

  const renderTabContent = useCallback(
    (tab: TabNode<TabData>) => {
      switch (tab.data.kind) {
        case "task":
          return (
            <div css={taskPaneScrollCSS}>
              <Suspense fallback={<Loading size="S" />}>
                <PlaygroundTaskInstance
                  instanceId={tab.data.instanceId}
                  datasetId={datasetId}
                  splitIds={splitIds}
                  appendedMessagesPath={appendedMessagesPath}
                  availablePaths={availablePaths}
                />
              </Suspense>
            </div>
          );
        case "launcher":
          return (
            <div css={taskPaneScrollCSS}>
              <Suspense fallback={<Loading size="S" />}>
                <PlaygroundNewTaskLauncher
                  onSelectSource={({ source, replaceExistingInstanceId }) =>
                    handleLauncherSelect({
                      launcherTabId: tab.id,
                      source,
                      replaceExistingInstanceId,
                    })
                  }
                />
              </Suspense>
            </div>
          );
        case "inputs":
          return <ToolSlotHost slot={toolSlots.inputs} scroll="tab" />;
        case "output":
          return <ToolSlotHost slot={toolSlots.output} scroll="self" />;
        case "experiment":
          return <ToolSlotHost slot={toolSlots.experiment} scroll="self" />;
        default:
          return assertUnreachable(tab.data);
      }
    },
    [
      datasetId,
      splitIds,
      appendedMessagesPath,
      availablePaths,
      handleLauncherSelect,
      toolSlots,
    ]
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
      if (tab.data.kind === "launcher") {
        workspace.closeTab(tab.id);
        return;
      }
      if (tab.data.kind === "task") {
        const state = playgroundStore.getState();
        const anyRunActive = state.instances.some(
          (instance) => instance.activeRunId != null
        );
        if (anyRunActive) {
          return;
        }
        const instanceId = tab.data.instanceId;
        if (state.dirtyInstances[instanceId] === true) {
          setPendingCloseTabs([{ tabId: tab.id, instanceId }]);
          return;
        }
        workspace.closeTab(tab.id);
        state.deleteInstance(instanceId);
      }
    },
    [playgroundStore, workspaceRef]
  );

  const handleDockFloatingTabset = useCallback(
    (tabsetId: string) => {
      const workspace = workspaceRef.current;
      if (!workspace) {
        return;
      }
      workspace.moveTabset(tabsetId, { edge: "left" });
    },
    [workspaceRef]
  );

  const renderTab = useCallback(
    (tab: TabNode<TabData>, props: TabRenderProps) => (
      <PlaygroundWorkspaceTab
        tab={tab}
        props={props}
        onMiddleClickClose={handleMiddleClickCloseTab}
      />
    ),
    [handleMiddleClickCloseTab]
  );

  const renderTabsetToolbar = useCallback(
    (tabset: TabsetNode<TabData, TabsetData>) => (
      <PlaygroundTabsetToolbar
        tabset={tabset}
        onAddLauncher={() => handleOpenNewLauncher(tabset.id)}
        onDockFloating={() => handleDockFloatingTabset(tabset.id)}
      />
    ),
    [handleOpenNewLauncher, handleDockFloatingTabset]
  );

  const renderDragPreview = useCallback(
    (tab: TabNode<TabData>, state: DragPreviewState) => (
      <PlaygroundDragPreview tab={tab} isCopy={state.isCopy} />
    ),
    []
  );

  const renderEmptyTabset = useCallback(
    (tabset: TabsetNode<TabData, TabsetData>) => (
      <div className="playground-workspace__empty">
        <Flex direction="column" gap="size-100" alignItems="center">
          <Text color="text-500" size="S">
            Drop a tab here or create a new pane
          </Text>
          <Button
            size="S"
            leadingVisual={<Icon svg={<Icons.Plus />} />}
            onPress={() => handleOpenNewLauncher(tabset.id)}
          >
            New pane
          </Button>
        </Flex>
      </div>
    ),
    [handleOpenNewLauncher]
  );

  const renderSeparator = useCallback(() => <GripResizeHandle />, []);

  const canAddTask =
    !isRunning && instanceIds.length < NUM_MAX_PLAYGROUND_INSTANCES;

  const layoutPresetMenu = (
    <PlaygroundLayoutPresetMenu
      activePreset={activePreset}
      workspaceMode={workspaceMode}
      showInputs={showInputs}
      onSelectPreset={applyPreset}
      onResetLayout={handleResetLayout}
      onRevealToolTab={handleRevealToolTab}
      onOpenNewLauncher={() => handleOpenNewLauncher()}
      canAddTask={canAddTask}
    />
  );

  return (
    <>
      {renderHeader(layoutPresetMenu)}
      <div css={workspaceContainerCSS}>
        <Workspace<TabData, TabsetData>
          workspaceRef={workspaceRef}
          defaultModel={initialModel}
          css={workspaceCSS}
          tabsetMinWidth={TASK_TABSET_MIN_WIDTH}
          tabsetMinHeight={TASK_TABSET_MIN_HEIGHT}
          hiddenTabBehavior="keep-mounted"
          tabRemovalSelectionBehavior="recent"
          renderTabContent={renderTabContent}
          renderTab={renderTab}
          renderTabsetToolbar={renderTabsetToolbar}
          renderSeparator={renderSeparator}
          renderDragPreview={renderDragPreview}
          renderEmptyTabset={renderEmptyTabset}
          copyTab={handleCopyTab}
          onBeforeModelChange={handleBeforeModelChange}
          onModelChanged={handleModelChanged}
        />
      </div>

      {/* Tool panes render through stable DOM slots so live streaming
          subscriptions and virtualized table state survive drags, collapses,
          maximizes, and preset switches without remounting. */}
      {showInputs
        ? createPortal(<PlaygroundInputsPane />, toolSlots.inputs, "inputs")
        : null}
      {workspaceMode === "manual"
        ? createPortal(
            <PlaygroundUnifiedOutputPane
              instanceIds={instanceIds}
              decisionInstanceIds={decisionInstanceIds}
              activeTaskInstanceId={activeTaskInstanceId}
            />,
            toolSlots.output,
            "output"
          )
        : null}
      {workspaceMode === "dataset"
        ? createPortal(
            isDatasetMode && datasetId != null ? (
              <Suspense fallback={<TableSkeleton rowCount="fill" />}>
                <PlaygroundDatasetSection
                  key={datasetId}
                  datasetId={datasetId}
                  splitIds={splitIds}
                  isCodeEvaluatorFormOpen={isCodeEvaluatorFormOpen}
                  onCodeEvaluatorFormOpenChange={onCodeEvaluatorFormOpenChange}
                  isLlmEvaluatorFormOpen={isLlmEvaluatorFormOpen}
                  onLlmEvaluatorFormOpenChange={onLlmEvaluatorFormOpenChange}
                />
              </Suspense>
            ) : (
              <div css={emptyDatasetSourceWrapCSS}>
                <div css={emptyDatasetToolbarCSS}>
                  <Suspense fallback={null}>
                    <PlaygroundDatasetSelect />
                  </Suspense>
                </div>
                <EvaluatorPlaygroundEmptySource />
              </div>
            ),
            toolSlots.experiment,
            "experiment"
          )
        : null}

      <ConfirmCloseTaskDialog
        isOpen={pendingCloseTabs.length > 0}
        onKeepEditing={() => setPendingCloseTabs([])}
        onDiscard={handleConfirmDiscardClose}
      />
    </>
  );
}

function ToolSlotHost({
  slot,
  scroll,
}: {
  slot: HTMLElement;
  scroll: "tab" | "self";
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const host = hostRef.current;
    if (host == null) {
      return undefined;
    }
    host.appendChild(slot);
    return () => {
      if (slot.parentElement === host) {
        host.removeChild(slot);
      }
    };
  }, [slot]);
  return (
    <div
      ref={hostRef}
      className="playground-workspace__content"
      data-scroll={scroll}
    />
  );
}

function PlaygroundInputsPane() {
  return (
    <div css={inputsPaneWrapCSS}>
      <div css={paneSubToolbarCSS}>
        <Text size="XS" color="text-700">
          Template variables
        </Text>
        <Suspense fallback={null}>
          <PlaygroundDatasetSelect />
        </Suspense>
      </div>
      <div css={inputsPaneBodyCSS}>
        <PlaygroundInput />
      </div>
    </div>
  );
}

function PlaygroundUnifiedOutputPane({
  instanceIds,
  decisionInstanceIds,
  activeTaskInstanceId,
}: {
  instanceIds: readonly number[];
  decisionInstanceIds: readonly number[];
  activeTaskInstanceId: number | null;
}) {
  const [filterMode, setFilterMode] = useState<"all" | "active">("all");
  const effectiveActiveId =
    activeTaskInstanceId != null && instanceIds.includes(activeTaskInstanceId)
      ? activeTaskInstanceId
      : (instanceIds[0] ?? null);
  const activeIndex =
    effectiveActiveId != null ? instanceIds.indexOf(effectiveActiveId) : 0;
  const activeLetter = String.fromCharCode(
    "A".charCodeAt(0) + Math.max(0, activeIndex)
  );

  return (
    <div css={outputPaneWrapCSS}>
      {instanceIds.length > 1 ? (
        <div css={paneSubToolbarCSS}>
          <Text size="XS" color="text-700">
            Showing{" "}
            {filterMode === "all" ? "all tasks" : `Task ${activeLetter}`}
          </Text>
          <SegmentedControl
            aria-label="Output filter"
            size="S"
            selectedKey={filterMode}
            onSelectionChange={(key) =>
              setFilterMode(key === "active" ? "active" : "all")
            }
          >
            <SegmentedControlItem id="all">All</SegmentedControlItem>
            <SegmentedControlItem id="active">
              Active ({activeLetter})
            </SegmentedControlItem>
          </SegmentedControl>
        </div>
      ) : null}
      <div css={outputPaneBodyCSS}>
        {instanceIds.length === 0 ? (
          <View padding="size-200">
            <Text color="text-500" size="S">
              Create or open a task to see output here.
            </Text>
          </View>
        ) : (
          <div css={outputGridCSS}>
            {instanceIds.map((instanceId) => {
              const isHidden =
                filterMode === "active" &&
                effectiveActiveId != null &&
                instanceId !== effectiveActiveId;
              // Keep non-visible instances mounted so active streaming
              // subscriptions and decision runners stay alive.
              return (
                <div
                  key={`${instanceId}-output`}
                  css={outputColumnCSS}
                  style={isHidden ? { display: "none" } : undefined}
                >
                  {decisionInstanceIds.includes(instanceId) ? (
                    <PlaygroundDecisionOutput
                      playgroundInstanceId={instanceId}
                    />
                  ) : (
                    <PlaygroundOutput playgroundInstanceId={instanceId} />
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

function PlaygroundWorkspaceTab({
  tab,
  props,
  onMiddleClickClose,
}: {
  tab: TabNode<TabData>;
  props: TabRenderProps;
  onMiddleClickClose: (tab: TabNode<TabData>) => void;
}) {
  const middleClickProps = tab.disableClose
    ? {}
    : {
        onMouseDown: (event: ReactMouseEvent<HTMLDivElement>) => {
          if (event.button === 1) {
            event.preventDefault();
          }
        },
        onAuxClick: (event: ReactMouseEvent<HTMLDivElement>) => {
          if (event.button === 1) {
            event.preventDefault();
            event.stopPropagation();
            onMiddleClickClose(tab);
          }
        },
      };

  const tabProps = { ...props, ...middleClickProps };

  switch (tab.data.kind) {
    case "task":
      return (
        <TaskWorkspaceTab instanceId={tab.data.instanceId} props={tabProps} />
      );
    case "launcher":
      return (
        <div {...tabProps} title="New task">
          <Icon svg={<Icons.PlusCircle />} />
          <span css={tabTitleTextCSS}>New task</span>
          <TabCloseButton className="playground-workspace__tab-close" />
        </div>
      );
    case "inputs":
      return <InputsWorkspaceTab props={tabProps} />;
    case "output":
      return <OutputWorkspaceTab props={tabProps} />;
    case "experiment":
      return <ExperimentWorkspaceTab props={tabProps} />;
    default:
      return assertUnreachable(tab.data);
  }
}

function TaskWorkspaceTab({
  instanceId,
  props,
}: {
  instanceId: number;
  props: TabRenderProps;
}) {
  const index = usePlaygroundContext((state) =>
    state.instances.findIndex((instance) => instance.id === instanceId)
  );
  const instance = usePlaygroundContext((state) =>
    state.instances.find((item) => item.id === instanceId)
  );
  const isDirty = usePlaygroundContext(
    (state) => state.dirtyInstances[instanceId] === true
  );
  const isInstanceRunning = instance?.activeRunId != null;
  const title = getInstanceTabTitle(instance, index);

  return (
    <div {...props} title={title}>
      {index >= 0 ? (
        <span css={tabBadgeIndexCSS}>
          <AlphabeticIndexIcon index={index} />
        </span>
      ) : null}
      <span css={tabTitleTextCSS}>{title}</span>
      {isInstanceRunning ? (
        <ProgressCircle isIndeterminate size="S" aria-label="Running" />
      ) : isDirty ? (
        <span
          css={dirtyDotCSS}
          title="Unsaved changes"
          aria-label="Unsaved changes"
        />
      ) : null}
      <TabCloseButton className="playground-workspace__tab-close" />
    </div>
  );
}

function InputsWorkspaceTab({ props }: { props: TabRenderProps }) {
  const { variableKeys } = useDerivedPlaygroundVariables();
  return (
    <div {...props} title="Inputs">
      <Icon svg={<Icons.FileText />} />
      <span css={tabTitleTextCSS}>Inputs</span>
      {variableKeys.length > 0 ? (
        <Counter variant="quiet" count={variableKeys.length} />
      ) : null}
    </div>
  );
}

function OutputWorkspaceTab({ props }: { props: TabRenderProps }) {
  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );
  return (
    <div {...props} title="Output">
      <Icon svg={<Icons.Console />} />
      <span css={tabTitleTextCSS}>Output</span>
      {isRunning ? (
        <ProgressCircle isIndeterminate size="S" aria-label="Running" />
      ) : null}
    </div>
  );
}

function ExperimentWorkspaceTab({ props }: { props: TabRenderProps }) {
  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );
  return (
    <div {...props} title="Experiment">
      <Icon svg={<Icons.Database />} />
      <span css={tabTitleTextCSS}>Experiment</span>
      {isRunning ? (
        <ProgressCircle isIndeterminate size="S" aria-label="Running" />
      ) : null}
    </div>
  );
}

function PlaygroundDragPreview({
  tab,
  isCopy,
}: {
  tab: TabNode<TabData>;
  isCopy: boolean;
}) {
  const instances = usePlaygroundContext((state) => state.instances);
  const title = useMemo(() => {
    if (tab.data.kind === "task") {
      const idx = instances.findIndex(
        (item) =>
          item.id ===
          (tab.data as { kind: "task"; instanceId: number }).instanceId
      );
      return getInstanceTabTitle(instances[idx], idx);
    }
    return tab.title ?? tab.id;
  }, [tab, instances]);

  return (
    <span css={dragPreviewCSS}>
      <span>{title}</span>
      {isCopy ? <span css={copyPreviewBadgeCSS}>+ Copy</span> : null}
    </span>
  );
}

function PlaygroundTabsetToolbar({
  tabset,
  onAddLauncher,
  onDockFloating,
}: {
  tabset: TabsetNode<TabData, TabsetData>;
  onAddLauncher: () => void;
  onDockFloating: () => void;
}) {
  const parent = useParentTabset();
  const state = useParentTabsetState();
  const overflowTabIds = useTabListOverflow({ includePartiallyVisible: true });
  const overflowTabs = tabset.tabs.filter((tab) =>
    overflowTabIds.includes(tab.id)
  );
  const instances = usePlaygroundContext((state) => state.instances);
  const isRunning = instances.some((instance) => instance.activeRunId != null);
  const isEditorTabset =
    tabset.data?.role === "editors" ||
    tabset.tabs.some(
      (tab) => tab.data.kind === "task" || tab.data.kind === "launcher"
    );

  const labelForTab = (tab: TabNode<TabData>) => {
    const tabData = tab.data;
    if (tabData.kind === "task") {
      const idx = instances.findIndex((item) => item.id === tabData.instanceId);
      return getInstanceTabTitle(instances[idx], idx);
    }
    return tab.title ?? tab.id;
  };

  return (
    <div className="playground-workspace__toolbar">
      {isEditorTabset && !state?.isCollapsed ? (
        <IconButton
          size="S"
          aria-label="New task pane"
          isDisabled={isRunning}
          onPress={onAddLauncher}
        >
          <Icon svg={<Icons.Plus />} />
        </IconButton>
      ) : null}
      {overflowTabs.length > 0 && !state?.isCollapsed ? (
        <MenuTrigger>
          <Button
            size="S"
            variant="quiet"
            leadingVisual={<Icon svg={<Icons.ChevronRightDouble />} />}
            aria-label={`${overflowTabs.length} more tabs`}
          >
            {String(overflowTabs.length)}
          </Button>
          <MenuContainer minHeight="auto">
            <Menu
              aria-label="More tabs"
              onAction={(key) => parent?.selectTab(String(key))}
            >
              {overflowTabs.map((tab) => (
                <MenuItem key={tab.id} id={tab.id} textValue={labelForTab(tab)}>
                  {labelForTab(tab)}
                </MenuItem>
              ))}
            </Menu>
          </MenuContainer>
        </MenuTrigger>
      ) : null}
      {state?.isFloating ? (
        <IconButton
          size="S"
          aria-label="Dock panel back into workspace"
          onPress={onDockFloating}
        >
          <Icon svg={<Icons.SlideIn />} />
        </IconButton>
      ) : null}
      {state && !state.isFloating && !state.isRoot && !state.isMaximized ? (
        <IconButton
          size="S"
          aria-label="Float panel"
          onPress={() => parent?.float({ width: 560, height: 460 })}
        >
          <Icon svg={<Icons.ArrowUpRightCorner />} />
        </IconButton>
      ) : null}
      {tabset.collapsible ? (
        <TabsetCollapseButton
          className="playground-workspace__tool"
          aria-label="Collapse panel"
          title={({ isCollapsed }) =>
            isCollapsed ? "Expand panel" : "Collapse panel"
          }
        >
          {({ isCollapsed }) => (
            <Icon
              svg={isCollapsed ? <Icons.ChevronUp /> : <Icons.ChevronDown />}
            />
          )}
        </TabsetCollapseButton>
      ) : null}
      <TabsetMaximizeButton
        className="playground-workspace__tool"
        aria-label="Maximize panel"
        title={({ isMaximized }) =>
          isMaximized ? "Restore panel" : "Maximize panel"
        }
      >
        {({ isMaximized }) => (
          <Icon svg={isMaximized ? <Icons.Collapse /> : <Icons.Expand />} />
        )}
      </TabsetMaximizeButton>
    </div>
  );
}

function ConfirmCloseTaskDialog({
  isOpen,
  onKeepEditing,
  onDiscard,
}: {
  isOpen: boolean;
  onKeepEditing: () => void;
  onDiscard: () => void;
}) {
  return (
    <ModalOverlay
      isOpen={isOpen}
      onOpenChange={(open) => {
        if (!open) onKeepEditing();
      }}
    >
      <Modal size="S">
        <Dialog>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Close task with unsaved changes?</DialogTitle>
            </DialogHeader>
            <View padding="size-200">
              <Text>
                Closing this tab will discard the unsaved changes in this task.
                This cannot be undone.
              </Text>
            </View>
            <DialogFooter>
              <Button variant="default" onPress={onKeepEditing}>
                Keep editing
              </Button>
              <Button variant="danger" onPress={onDiscard}>
                Discard &amp; close
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </Modal>
    </ModalOverlay>
  );
}

const workspaceContainerCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
`;

const taskPaneScrollCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
  overscroll-behavior: none;
  scrollbar-gutter: stable;
  padding: var(--global-dimension-size-200);
  box-sizing: border-box;
`;

const inputsPaneWrapCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
`;

const inputsPaneBodyCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
  padding: var(--global-dimension-size-200);
`;

const outputPaneWrapCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
`;

const outputPaneBodyCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
  padding: var(--global-dimension-size-200);
`;

const outputGridCSS = css`
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: var(--global-dimension-size-200);
  align-items: flex-start;
`;

const outputColumnCSS = css`
  flex: 1 1 320px;
  min-width: 0;
`;

const paneSubToolbarCSS = css`
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--global-dimension-size-100);
  flex: none;
  padding: var(--global-dimension-size-75) var(--global-dimension-size-200);
  border-bottom: var(--global-border-size-thin) solid
    var(--global-border-color-default);
  background-color: var(--global-background-color-default);
`;

const emptyDatasetSourceWrapCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
`;

const emptyDatasetToolbarCSS = css`
  display: flex;
  justify-content: flex-end;
  padding: var(--global-dimension-size-100) var(--global-dimension-size-200);
  border-bottom: var(--global-border-size-thin) solid
    var(--global-border-color-default);
`;

const tabBadgeIndexCSS = css`
  display: inline-flex;
  align-items: center;
  transform: scale(0.85);
  transform-origin: left center;
`;

const tabTitleTextCSS = css`
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
`;

const dirtyDotCSS = css`
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: var(--global-color-primary);
  flex: none;
`;

const dragPreviewCSS = css`
  display: inline-flex;
  align-items: center;
  gap: var(--global-dimension-size-75);
  padding: var(--global-dimension-size-50) var(--global-dimension-size-150);
  border: var(--global-border-size-thin) solid
    var(--global-popover-border-color);
  border-radius: var(--global-rounding-small);
  background-color: var(--global-popover-background-color);
  color: var(--global-text-color-900);
  font-size: var(--global-font-size-s);
  line-height: var(--global-line-height-s);
  white-space: nowrap;
  box-shadow: 0px 8px 16px var(--global-overlay-shadow-color);
`;

const copyPreviewBadgeCSS = css`
  padding: 0 var(--global-dimension-size-50);
  border-radius: var(--global-rounding-small);
  background-color: var(--global-color-primary-100);
  color: var(--global-color-primary);
  font-size: var(--global-font-size-xs);
  font-weight: var(--font-weight-heavy);
`;

const workspaceCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  background-color: var(--global-background-color-default);

  // Smooth layout transitions for preset switches & snap-on-release without
  // fighting live pointer dragging.
  [data-group]:not([data-resizing]) > [data-panel] {
    transition: flex-grow 160ms ease-out;
    @media (prefers-reduced-motion: reduce) {
      transition: none;
    }
  }

  [data-tabset] {
    box-sizing: border-box;
    height: 100%;
    display: flex;
    flex-direction: column;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
    background-color: var(--global-background-color-default);
    isolation: isolate;
  }

  [data-tabset-maximized] {
    z-index: var(--global-z-index-local-raised);
  }

  [data-floating-tabset] {
    z-index: var(--global-z-index-local-overlay);
    border: var(--global-border-size-thin) solid
      var(--global-popover-border-color);
    border-radius: var(--global-rounding-medium);
    overflow: hidden;
    box-shadow: 0px 10px 24px var(--global-overlay-shadow-color);
  }

  [data-tabset-header] {
    display: flex;
    align-items: stretch;
    flex: none;
    min-height: var(--global-table-header-height);
    box-shadow: inset 0 -1px 0 0 var(--global-border-color-default);
    user-select: none;
    background-color: var(--global-background-color-default);
  }

  [data-tabset-collapsed] [data-tabset-header] {
    box-shadow: none;
  }

  // Vertical side-rail orientation when a collapsible tabset is collapsed in a
  // horizontal split.
  [data-tabset-collapsed][data-tab-placement="left"] [data-tabset-header],
  [data-tabset-collapsed][data-tab-placement="right"] [data-tabset-header] {
    flex-direction: column;
    min-height: 0;
    width: var(--global-table-header-height);
  }
  [data-tabset-collapsed][data-tab-placement="left"] [data-tab-list],
  [data-tabset-collapsed][data-tab-placement="right"] [data-tab-list] {
    flex-direction: column;
    overflow-x: hidden;
    overflow-y: auto;
  }
  [data-tabset-collapsed][data-tab-placement="left"] [data-tab],
  [data-tabset-collapsed][data-tab-placement="right"] [data-tab] {
    writing-mode: vertical-rl;
    padding: var(--global-dimension-size-150) var(--global-dimension-size-75);
  }

  [data-tab-list] {
    display: flex;
    flex: 1 1 auto;
    min-width: 0;
    overflow-x: auto;
    scrollbar-width: none;
    &::-webkit-scrollbar {
      display: none;
    }
  }

  [data-tab] {
    position: relative;
    isolation: isolate;
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    gap: var(--global-dimension-size-75);
    padding: var(--global-dimension-size-75) var(--global-dimension-size-150);
    font-size: var(--global-font-size-s);
    line-height: var(--global-line-height-s);
    font-weight: 400;
    color: var(--global-text-color-700);
    white-space: nowrap;
    cursor: default;
    outline: none;
    transition: color 150ms ease-out;
    -webkit-tap-highlight-color: transparent;

    &::before {
      content: "";
      position: absolute;
      inset: var(--global-dimension-size-50);
      border-radius: var(--global-rounding-small);
      transition: background 150ms ease-out;
      z-index: -1;
    }

    &::after {
      content: "";
      position: absolute;
      left: 0;
      right: 0;
      bottom: 0;
      height: 3px;
      border-radius: var(--global-rounding-small);
      background: transparent;
    }

    &:hover,
    &[data-tab-selected] {
      color: var(--global-text-color-900);
    }

    &:hover:not([data-tab-selected])::before {
      background: var(--global-color-primary-50);
    }

    &:focus-visible::before {
      border: var(--focus-ring-thickness) solid var(--focus-ring-color);
    }

    @media (prefers-reduced-motion: reduce) {
      &,
      &::before {
        transition: none;
      }
    }
  }

  [data-tab][data-tab-selected]::after {
    background: var(--global-color-primary);
  }

  [data-tabset-collapsed] [data-tab][data-tab-selected] {
    color: var(--global-text-color-700);
    &::after {
      background: transparent;
    }
  }

  [data-tab][data-tab-dragging] {
    opacity: var(--global-opacity-disabled);
  }

  .playground-workspace__tab-close {
    all: unset;
    box-sizing: border-box;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 18px;
    height: 18px;
    margin-left: var(--global-dimension-size-25);
    margin-right: calc(-1 * var(--global-dimension-size-50));
    border-radius: var(--global-rounding-small);
    color: var(--global-text-color-500);
    font-size: var(--global-font-size-s);
    line-height: 1;
    cursor: pointer;
    opacity: 0.55;
    transition:
      opacity 120ms ease-out,
      background-color 120ms ease-out,
      color 120ms ease-out;

    &:hover {
      opacity: 1;
      background-color: var(--hover-background);
      color: var(--global-text-color-900);
    }

    &:focus-visible {
      opacity: 1;
      outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
    }
  }

  [data-tab]:hover .playground-workspace__tab-close,
  [data-tab][data-tab-selected] .playground-workspace__tab-close {
    opacity: 0.85;
  }

  .playground-workspace__tool {
    all: unset;
    box-sizing: border-box;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex: none;
    width: var(--global-button-height-s);
    height: var(--global-button-height-s);
    font-size: var(--global-font-size-l);
    border-radius: var(--global-rounding-small);
    color: var(--global-text-color-700);
    cursor: pointer;
    transition: background-color 0.2s ease;

    .icon-wrap {
      opacity: 0.7;
      transition: opacity 0.2s ease;
    }

    &:hover {
      background-color: var(--hover-background);
      .icon-wrap {
        opacity: 1;
      }
    }

    &:active {
      background-color: var(--global-color-primary-100);
      color: var(--global-text-color-900);
    }

    &:focus-visible {
      outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
      outline-offset: var(--focus-ring-offset);
    }

    &[aria-disabled="true"] {
      opacity: var(--global-opacity-disabled);
      cursor: not-allowed;
    }
  }

  [data-tabset-toolbar] {
    display: flex;
    align-items: center;
    flex: none;
    padding-inline: var(--global-dimension-size-50)
      var(--global-dimension-size-100);
  }

  .playground-workspace__toolbar {
    display: flex;
    align-items: center;
    gap: var(--global-dimension-size-25);
  }

  [data-tab-panels] {
    position: relative;
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  [data-tab-content] {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  .playground-workspace__content {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  .playground-workspace__slot {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
    overflow: auto;
    overscroll-behavior: none;
  }

  [data-scroll="self"] > .playground-workspace__slot {
    overflow: hidden;
  }

  [data-drop-indicator] {
    z-index: var(--global-z-index-local-overlay);
    border: var(--global-border-size-thin) solid var(--global-color-primary);
    background-color: var(--global-color-primary-100);
    transition:
      inset 90ms ease-out,
      width 90ms ease-out,
      height 90ms ease-out;
    pointer-events: none;
    @media (prefers-reduced-motion: reduce) {
      transition: none;
    }
  }

  .playground-workspace__empty {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: var(--global-dimension-size-200);
  }
`;
