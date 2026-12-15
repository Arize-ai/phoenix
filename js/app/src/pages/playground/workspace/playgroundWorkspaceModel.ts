import type {
  TabNode,
  TabsetNode,
  WorkspaceModel,
  WorkspaceModelInput,
  WorkspaceNode,
  WorkspaceNodeInput,
} from "react-resizable-panels";
import { normalizeWorkspaceModel } from "react-resizable-panels";

import { PLAYGROUND_WORKSPACE_STORAGE_KEY_PREFIX } from "@phoenix/constants/storageConstants";
import { assertUnreachable } from "@phoenix/typeUtils";

export type PlaygroundWorkspaceMode = "manual" | "dataset";

export type PlaygroundWorkspacePresetId =
  | "side-by-side"
  | "compare"
  | "stacked"
  | "focus";

export type PlaygroundWorkspaceTabData =
  | { kind: "task"; instanceId: number }
  | { kind: "launcher" }
  | { kind: "inputs" }
  | { kind: "output" }
  | { kind: "experiment" };

export type PlaygroundWorkspaceTabsetRole =
  | "editors"
  | "inputs"
  | "output"
  | "experiment";

export type PlaygroundWorkspaceTabsetData = {
  role?: PlaygroundWorkspaceTabsetRole;
};

type PersistedTabData =
  | { kind: "task"; slotIndex: number }
  | { kind: "inputs" }
  | { kind: "output" }
  | { kind: "experiment" };

export type PlaygroundWorkspacePresetDefinition = {
  id: PlaygroundWorkspacePresetId;
  label: string;
  description: string;
};

export const PLAYGROUND_WORKSPACE_PRESETS: readonly PlaygroundWorkspacePresetDefinition[] =
  [
    {
      id: "side-by-side",
      label: "Side by Side",
      description: "Editor on the left, inputs and output beside it.",
    },
    {
      id: "compare",
      label: "Compare",
      description: "Tasks split side by side above inputs and output.",
    },
    {
      id: "stacked",
      label: "Stacked",
      description: "Classic top-to-bottom layout with full-width rows.",
    },
    {
      id: "focus",
      label: "Focus",
      description: "Full-height editor with tool panels tucked into a strip.",
    },
  ];

export const TASK_TABSET_MIN_WIDTH = "280px";
export const TASK_TABSET_MIN_HEIGHT = "180px";
export const TOOL_TABSET_MIN_WIDTH = "260px";
export const TOOL_TABSET_MIN_HEIGHT = "120px";

export function getDefaultPresetForMode(
  workspaceMode: PlaygroundWorkspaceMode
): PlaygroundWorkspacePresetId {
  return workspaceMode === "dataset" ? "stacked" : "side-by-side";
}

export function getWorkspaceStorageKey(
  workspaceMode: PlaygroundWorkspaceMode
): string {
  return `${PLAYGROUND_WORKSPACE_STORAGE_KEY_PREFIX}${workspaceMode}-v1`;
}

export function getWorkspacePresetStorageKey(
  workspaceMode: PlaygroundWorkspaceMode
): string {
  return `${PLAYGROUND_WORKSPACE_STORAGE_KEY_PREFIX}preset-${workspaceMode}-v1`;
}

export function getTaskTabId(instanceId: number): string {
  return `task:${instanceId}`;
}

export function makeTaskTab({
  instanceId,
  title,
}: {
  instanceId: number;
  title: string;
}): TabNode<PlaygroundWorkspaceTabData> {
  return {
    id: getTaskTabId(instanceId),
    title,
    data: { kind: "task", instanceId },
  };
}

let nextLauncherCounter = 1;

export function makeLauncherTab(
  explicitId?: string
): TabNode<PlaygroundWorkspaceTabData> {
  const id = explicitId ?? `launcher:${nextLauncherCounter++}`;
  return {
    id,
    title: "New task",
    data: { kind: "launcher" },
  };
}

export function makeToolTab(
  kind: "inputs" | "output" | "experiment"
): TabNode<PlaygroundWorkspaceTabData> {
  switch (kind) {
    case "inputs":
      return {
        id: "inputs",
        title: "Inputs",
        data: { kind: "inputs" },
        disableClose: true,
      };
    case "output":
      return {
        id: "output",
        title: "Output",
        data: { kind: "output" },
        disableClose: true,
      };
    case "experiment":
      return {
        id: "experiment",
        title: "Experiment",
        data: { kind: "experiment" },
        disableClose: true,
      };
    default:
      return assertUnreachable(kind);
  }
}

export function getRequiredToolTabKinds({
  workspaceMode,
  showInputs,
}: {
  workspaceMode: PlaygroundWorkspaceMode;
  showInputs: boolean;
}): Array<"inputs" | "output" | "experiment"> {
  if (workspaceMode === "dataset") {
    return ["experiment"];
  }
  return showInputs ? ["inputs", "output"] : ["output"];
}

/** Builds a ready-to-apply WorkspaceModel for any preset and mode. */
export function buildPresetWorkspaceModel({
  presetId,
  workspaceMode,
  instanceIds,
  showInputs,
  titleForInstance,
}: {
  presetId: PlaygroundWorkspacePresetId;
  workspaceMode: PlaygroundWorkspaceMode;
  instanceIds: readonly number[];
  showInputs: boolean;
  titleForInstance: (instanceId: number, index: number) => string;
}): WorkspaceModelInput<
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData
> {
  const taskTabs: TabNode<PlaygroundWorkspaceTabData>[] =
    instanceIds.length > 0
      ? instanceIds.map((instanceId, index) =>
          makeTaskTab({
            instanceId,
            title: titleForInstance(instanceId, index),
          })
        )
      : [makeLauncherTab()];

  const editorsTabset: WorkspaceNodeInput<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  > = {
    type: "tabset",
    id: "editors",
    minWidth: TASK_TABSET_MIN_WIDTH,
    minHeight: TASK_TABSET_MIN_HEIGHT,
    data: { role: "editors" },
    selectedId: taskTabs[0]?.id,
    tabs: taskTabs,
  };

  if (presetId === "compare") {
    const compareChildren: WorkspaceNodeInput<
      PlaygroundWorkspaceTabData,
      PlaygroundWorkspaceTabsetData
    >[] =
      instanceIds.length >= 2
        ? instanceIds.map((instanceId, index) => {
            const tab = makeTaskTab({
              instanceId,
              title: titleForInstance(instanceId, index),
            });
            return {
              type: "tabset",
              id: index === 0 ? "editors" : `editors-${index}`,
              minWidth: TASK_TABSET_MIN_WIDTH,
              minHeight: TASK_TABSET_MIN_HEIGHT,
              data: { role: "editors" },
              selectedId: tab.id,
              tabs: [tab],
            };
          })
        : [
            {
              type: "tabset",
              id: "editors",
              size: 50,
              minWidth: TASK_TABSET_MIN_WIDTH,
              minHeight: TASK_TABSET_MIN_HEIGHT,
              data: { role: "editors" },
              selectedId: taskTabs[0]?.id,
              tabs: taskTabs,
            },
            (() => {
              const launcher = makeLauncherTab();
              return {
                type: "tabset" as const,
                id: "editors-compare",
                size: 50,
                minWidth: TASK_TABSET_MIN_WIDTH,
                minHeight: TASK_TABSET_MIN_HEIGHT,
                data: { role: "editors" as const },
                selectedId: launcher.id,
                tabs: [launcher],
              };
            })(),
          ];

    const bottomNode: WorkspaceNodeInput<
      PlaygroundWorkspaceTabData,
      PlaygroundWorkspaceTabsetData
    > =
      workspaceMode === "dataset"
        ? {
            type: "tabset",
            id: "experiment-pane",
            size: 46,
            minHeight: TOOL_TABSET_MIN_HEIGHT,
            collapsible: true,
            data: { role: "experiment" },
            selectedId: "experiment",
            tabs: [makeToolTab("experiment")],
          }
        : showInputs
          ? {
              type: "split",
              id: "compare-tools",
              orientation: "horizontal",
              size: 42,
              children: [
                {
                  type: "tabset",
                  id: "inputs-pane",
                  size: 35,
                  minWidth: TOOL_TABSET_MIN_WIDTH,
                  minHeight: TOOL_TABSET_MIN_HEIGHT,
                  collapsible: true,
                  data: { role: "inputs" },
                  selectedId: "inputs",
                  tabs: [makeToolTab("inputs")],
                },
                {
                  type: "tabset",
                  id: "output-pane",
                  size: 65,
                  minWidth: TOOL_TABSET_MIN_WIDTH,
                  minHeight: TOOL_TABSET_MIN_HEIGHT,
                  collapsible: true,
                  data: { role: "output" },
                  selectedId: "output",
                  tabs: [makeToolTab("output")],
                },
              ],
            }
          : {
              type: "tabset",
              id: "output-pane",
              size: 42,
              minHeight: TOOL_TABSET_MIN_HEIGHT,
              collapsible: true,
              data: { role: "output" },
              selectedId: "output",
              tabs: [makeToolTab("output")],
            };

    return {
      version: 1,
      root: {
        type: "split",
        id: "root",
        orientation: "vertical",
        children: [
          {
            type: "split",
            id: "compare-editors",
            orientation: "horizontal",
            size: workspaceMode === "dataset" ? 54 : 58,
            children: compareChildren,
          },
          bottomNode,
        ],
      },
    };
  }

  if (presetId === "focus") {
    const toolTabs = getRequiredToolTabKinds({
      workspaceMode,
      showInputs,
    }).map(makeToolTab);
    return {
      version: 1,
      root: {
        type: "split",
        id: "root",
        orientation: "vertical",
        children: [
          { ...editorsTabset, size: 62 },
          {
            type: "tabset",
            id: workspaceMode === "dataset" ? "experiment-pane" : "output-pane",
            size: 38,
            minHeight: TOOL_TABSET_MIN_HEIGHT,
            collapsible: true,
            collapsed: true,
            data: {
              role: workspaceMode === "dataset" ? "experiment" : "output",
            },
            selectedId: workspaceMode === "dataset" ? "experiment" : "output",
            tabs: toolTabs,
          },
        ],
      },
    };
  }

  if (presetId === "stacked") {
    if (workspaceMode === "dataset") {
      return {
        version: 1,
        root: {
          type: "split",
          id: "root",
          orientation: "vertical",
          children: [
            { ...editorsTabset, size: 48 },
            {
              type: "tabset",
              id: "experiment-pane",
              size: 52,
              minHeight: TOOL_TABSET_MIN_HEIGHT,
              collapsible: true,
              data: { role: "experiment" },
              selectedId: "experiment",
              tabs: [makeToolTab("experiment")],
            },
          ],
        },
      };
    }

    const manualChildren: WorkspaceNodeInput<
      PlaygroundWorkspaceTabData,
      PlaygroundWorkspaceTabsetData
    >[] = showInputs
      ? [
          { ...editorsTabset, size: 48 },
          {
            type: "tabset",
            id: "inputs-pane",
            size: 20,
            minHeight: TOOL_TABSET_MIN_HEIGHT,
            collapsible: true,
            data: { role: "inputs" },
            selectedId: "inputs",
            tabs: [makeToolTab("inputs")],
          },
          {
            type: "tabset",
            id: "output-pane",
            size: 32,
            minHeight: TOOL_TABSET_MIN_HEIGHT,
            collapsible: true,
            data: { role: "output" },
            selectedId: "output",
            tabs: [makeToolTab("output")],
          },
        ]
      : [
          { ...editorsTabset, size: 55 },
          {
            type: "tabset",
            id: "output-pane",
            size: 45,
            minHeight: TOOL_TABSET_MIN_HEIGHT,
            collapsible: true,
            data: { role: "output" },
            selectedId: "output",
            tabs: [makeToolTab("output")],
          },
        ];

    return {
      version: 1,
      root: {
        type: "split",
        id: "root",
        orientation: "vertical",
        children: manualChildren,
      },
    };
  }

  // Default: "side-by-side"
  if (workspaceMode === "dataset") {
    return {
      version: 1,
      root: {
        type: "split",
        id: "root",
        orientation: "horizontal",
        children: [
          { ...editorsTabset, size: 44 },
          {
            type: "tabset",
            id: "experiment-pane",
            size: 56,
            minWidth: TOOL_TABSET_MIN_WIDTH,
            minHeight: TOOL_TABSET_MIN_HEIGHT,
            collapsible: true,
            data: { role: "experiment" },
            selectedId: "experiment",
            tabs: [makeToolTab("experiment")],
          },
        ],
      },
    };
  }

  const rightNode: WorkspaceNodeInput<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  > = showInputs
    ? {
        type: "split",
        id: "right-tools",
        orientation: "vertical",
        size: 42,
        children: [
          {
            type: "tabset",
            id: "inputs-pane",
            size: 34,
            minWidth: TOOL_TABSET_MIN_WIDTH,
            minHeight: TOOL_TABSET_MIN_HEIGHT,
            collapsible: true,
            data: { role: "inputs" },
            selectedId: "inputs",
            tabs: [makeToolTab("inputs")],
          },
          {
            type: "tabset",
            id: "output-pane",
            size: 66,
            minWidth: TOOL_TABSET_MIN_WIDTH,
            minHeight: TOOL_TABSET_MIN_HEIGHT,
            collapsible: true,
            data: { role: "output" },
            selectedId: "output",
            tabs: [makeToolTab("output")],
          },
        ],
      }
    : {
        type: "tabset",
        id: "output-pane",
        size: 42,
        minWidth: TOOL_TABSET_MIN_WIDTH,
        minHeight: TOOL_TABSET_MIN_HEIGHT,
        collapsible: true,
        data: { role: "output" },
        selectedId: "output",
        tabs: [makeToolTab("output")],
      };

  return {
    version: 1,
    root: {
      type: "split",
      id: "root",
      orientation: "horizontal",
      children: [{ ...editorsTabset, size: 58 }, rightNode],
    },
  };
}

/** Lists every tabset in reading order, followed by floating tabsets. */
export function listWorkspaceTabsets(
  model: WorkspaceModel<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >
): TabsetNode<PlaygroundWorkspaceTabData, PlaygroundWorkspaceTabsetData>[] {
  const tabsets: TabsetNode<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >[] = [];
  const visit = (
    node: WorkspaceNode<
      PlaygroundWorkspaceTabData,
      PlaygroundWorkspaceTabsetData
    >
  ) => {
    if (node.type === "tabset") {
      tabsets.push(node);
    } else {
      node.children.forEach(visit);
    }
  };
  visit(model.root);
  return [...tabsets, ...(model.floating ?? [])];
}

/** Finds the tabset holding a given tab ID, if any. */
export function findTabLocation({
  model,
  tabId,
}: {
  model: WorkspaceModel<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >;
  tabId: string;
}): {
  tabset: TabsetNode<PlaygroundWorkspaceTabData, PlaygroundWorkspaceTabsetData>;
  tab: TabNode<PlaygroundWorkspaceTabData>;
  index: number;
} | null {
  for (const tabset of listWorkspaceTabsets(model)) {
    const index = tabset.tabs.findIndex((tab) => tab.id === tabId);
    if (index !== -1) {
      return { tabset, tab: tabset.tabs[index], index };
    }
  }
  return null;
}

/** Picks the best editor tabset to host new task tabs. */
export function findPrimaryEditorTabsetId(
  model: WorkspaceModel<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >
): string {
  const tabsets = listWorkspaceTabsets(model);
  const byTask = tabsets.find((tabset) =>
    tabset.tabs.some(
      (tab) => tab.data.kind === "task" || tab.data.kind === "launcher"
    )
  );
  if (byTask) {
    return byTask.id;
  }
  const byRole = tabsets.find((tabset) => tabset.data?.role === "editors");
  if (byRole) {
    return byRole.id;
  }
  return tabsets[0]?.id ?? "editors";
}

/**
 * Serializes a live model for localStorage: maps runtime instanceIds to
 * positional slot indices and omits ephemeral launcher tabs.
 */
export function serializePlaygroundWorkspaceModel({
  model,
  instanceIds,
}: {
  model: WorkspaceModel<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >;
  instanceIds: readonly number[];
}): WorkspaceModel<PersistedTabData, PlaygroundWorkspaceTabsetData> | null {
  const indexByInstanceId = new Map(
    instanceIds.map((id, index) => [id, index])
  );
  return normalizeWorkspaceModel<
    PersistedTabData,
    PlaygroundWorkspaceTabsetData
  >(model, {
    mapTab: (tab) => {
      const data = tab.data as PlaygroundWorkspaceTabData | undefined;
      if (!data) {
        return null;
      }
      if (data.kind === "launcher") {
        return null;
      }
      if (data.kind === "task") {
        const slotIndex = indexByInstanceId.get(data.instanceId);
        if (slotIndex == null) {
          return null;
        }
        return {
          id: `slot:${slotIndex}`,
          title: tab.title,
          data: { kind: "task", slotIndex },
        };
      }
      return {
        ...tab,
        data: { kind: data.kind },
      };
    },
  });
}

/**
 * Restores a saved workspace layout against the current live instances and
 * mode. Falls back to the preset model when storage is missing, malformed, or
 * incompatible with the required tool tabs.
 */
export function resolveSavedPlaygroundWorkspaceModel({
  saved,
  workspaceMode,
  instanceIds,
  showInputs,
  fallbackPresetId,
  titleForInstance,
}: {
  saved: string | null;
  workspaceMode: PlaygroundWorkspaceMode;
  instanceIds: readonly number[];
  showInputs: boolean;
  fallbackPresetId: PlaygroundWorkspacePresetId;
  titleForInstance: (instanceId: number, index: number) => string;
}): WorkspaceModelInput<
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData
> {
  const fallback = () =>
    buildPresetWorkspaceModel({
      presetId: fallbackPresetId,
      workspaceMode,
      instanceIds,
      showInputs,
      titleForInstance,
    });

  if (saved == null) {
    return fallback();
  }

  try {
    const parsed: unknown = JSON.parse(saved);
    const requiredTools = new Set(
      getRequiredToolTabKinds({ workspaceMode, showInputs })
    );
    const mappedInstanceIds = new Set<number>();

    const normalized = normalizeWorkspaceModel<
      PlaygroundWorkspaceTabData,
      PlaygroundWorkspaceTabsetData
    >(parsed, {
      mapTab: (tab) => {
        const data = tab.data as PersistedTabData | undefined;
        if (!data) {
          return null;
        }
        if (data.kind === "task") {
          const instanceId = instanceIds[data.slotIndex];
          if (instanceId == null || mappedInstanceIds.has(instanceId)) {
            return null;
          }
          mappedInstanceIds.add(instanceId);
          return makeTaskTab({
            instanceId,
            title: titleForInstance(instanceId, data.slotIndex),
          });
        }
        if (!requiredTools.has(data.kind)) {
          return null;
        }
        return makeToolTab(data.kind);
      },
    });

    if (normalized == null) {
      return fallback();
    }

    // Clear any legacy snap points or keepWhenEmpty flags saved by earlier
    // prototype builds so panes resize freely and empty floating windows close.
    for (const tabset of listWorkspaceTabsets(normalized)) {
      delete tabset.snapWidths;
      delete tabset.snapHeights;
      delete tabset.keepWhenEmpty;
    }
    if (normalized.floating) {
      normalized.floating = normalized.floating.filter(
        (tabset) => tabset.tabs.length > 0
      );
    }

    // Verify all required tool tabs survived normalization.
    const presentToolKinds = new Set<string>();
    for (const tabset of listWorkspaceTabsets(normalized)) {
      for (const tab of tabset.tabs) {
        if (
          tab.data.kind === "inputs" ||
          tab.data.kind === "output" ||
          tab.data.kind === "experiment"
        ) {
          presentToolKinds.add(tab.data.kind);
        }
      }
    }
    for (const required of requiredTools) {
      if (!presentToolKinds.has(required)) {
        return fallback();
      }
    }

    // Attach any extra live instances (e.g. opened via URL) to the primary editor tabset.
    const missingInstanceIds = instanceIds.filter(
      (id) => !mappedInstanceIds.has(id)
    );
    const primaryEditorId = findPrimaryEditorTabsetId(normalized);
    const allTabsets = listWorkspaceTabsets(normalized);
    const primaryEditor = allTabsets.find(
      (tabset) => tabset.id === primaryEditorId
    );
    if (primaryEditor) {
      for (const missingId of missingInstanceIds) {
        const idx = instanceIds.indexOf(missingId);
        primaryEditor.tabs.push(
          makeTaskTab({
            instanceId: missingId,
            title: titleForInstance(missingId, idx),
          })
        );
      }
      // If there are zero live instances, seed a launcher tab in the primary editor.
      if (instanceIds.length === 0 && primaryEditor.tabs.length === 0) {
        const launcher = makeLauncherTab();
        primaryEditor.tabs.push(launcher);
        primaryEditor.selectedId = launcher.id;
      } else if (
        primaryEditor.selectedId == null &&
        primaryEditor.tabs.length > 0
      ) {
        primaryEditor.selectedId = primaryEditor.tabs[0].id;
      }
    }

    return normalized;
  } catch {
    return fallback();
  }
}
