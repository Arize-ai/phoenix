import type {
  TabNode,
  TabsetNode,
  WorkspaceModel,
  WorkspaceModelInput,
  WorkspaceNode,
  WorkspaceNodeInput,
} from "react-resizable-panels";
import { normalizeWorkspaceModel } from "react-resizable-panels";

import { assertUnreachable } from "@phoenix/typeUtils";

export type InstanceTitleResolver = (params: {
  instanceId: number;
  index: number;
}) => string;

export type PlaygroundWorkspaceMode = "manual" | "dataset";

export type PlaygroundWorkspacePresetId =
  | "side-by-side"
  | "compare"
  | "stacked"
  | "focus";

export type PlaygroundWorkspaceToolKind = "inputs" | "output" | "experiment";

export type PlaygroundWorkspaceTabData =
  | { kind: "task"; instanceId: number }
  | { kind: "launcher" }
  | { kind: PlaygroundWorkspaceToolKind };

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
export const TASK_TABSET_MIN_HEIGHT = "120px";
export const TOOL_TABSET_MIN_WIDTH = "260px";
export const TOOL_TABSET_MIN_HEIGHT = "120px";

export function getDefaultPresetForMode(
  workspaceMode: PlaygroundWorkspaceMode
): PlaygroundWorkspacePresetId {
  return workspaceMode === "dataset" ? "stacked" : "side-by-side";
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
      };
    case "output":
      return {
        id: "output",
        title: "Output",
        data: { kind: "output" },
      };
    case "experiment":
      return {
        id: "experiment",
        title: "Experiment",
        data: { kind: "experiment" },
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
  titleForInstance: InstanceTitleResolver;
}): WorkspaceModelInput<
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData
> {
  const taskTabs: TabNode<PlaygroundWorkspaceTabData>[] =
    instanceIds.length > 0
      ? instanceIds.map((instanceId, index) =>
          makeTaskTab({
            instanceId,
            title: titleForInstance({ instanceId, index }),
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
    collapsible: true,
    keepWhenEmpty: true,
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
              title: titleForInstance({ instanceId, index }),
            });
            return {
              type: "tabset",
              id: index === 0 ? "editors" : `editors-${index}`,
              minWidth: TASK_TABSET_MIN_WIDTH,
              minHeight: TASK_TABSET_MIN_HEIGHT,
              collapsible: true,
              keepWhenEmpty: index === 0 ? true : undefined,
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
              collapsible: true,
              keepWhenEmpty: true,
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
                collapsible: true,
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
function listDockedTabsets<TTabData, TTabsetData>(
  root: WorkspaceNode<TTabData, TTabsetData>
): TabsetNode<TTabData, TTabsetData>[] {
  const result: TabsetNode<TTabData, TTabsetData>[] = [];
  const visit = (node: WorkspaceNode<TTabData, TTabsetData>) => {
    if (node.type === "tabset") {
      result.push(node);
      return;
    }
    for (const child of node.children) {
      visit(child);
    }
  };
  visit(root);
  return result;
}

type SavedTabsetSelection = {
  selectedId?: string;
  recentTabIds?: string[];
};

function collectRawTabsetSelections(
  raw: unknown
): Map<string, SavedTabsetSelection> {
  const result = new Map<string, SavedTabsetSelection>();
  if (!raw || typeof raw !== "object") {
    return result;
  }

  const visit = (node: unknown) => {
    if (!node || typeof node !== "object") {
      return;
    }
    const candidate = node as Record<string, unknown>;
    if (candidate.type === "tabset" && typeof candidate.id === "string") {
      const selectedId =
        typeof candidate.selectedId === "string"
          ? candidate.selectedId
          : undefined;
      const recentTabIds = Array.isArray(candidate.recentTabIds)
        ? candidate.recentTabIds.filter(
            (id): id is string => typeof id === "string"
          )
        : undefined;
      result.set(candidate.id, { selectedId, recentTabIds });
      return;
    }
    if (Array.isArray(candidate.children)) {
      for (const child of candidate.children) {
        visit(child);
      }
    }
  };

  const record = raw as Record<string, unknown>;
  visit(record.root);
  if (Array.isArray(record.floating)) {
    for (const floatingTabset of record.floating) {
      visit(floatingTabset);
    }
  }
  return result;
}

function applyRemappedTabsetSelections<TTabData, TTabsetData>({
  model,
  selections,
  remapId,
}: {
  model: WorkspaceModel<TTabData, TTabsetData>;
  selections: Map<string, SavedTabsetSelection>;
  remapId: (tabId: string) => string | null;
}): void {
  const allTabsets = [
    ...listDockedTabsets(model.root),
    ...(model.floating ?? []),
  ];
  for (const tabset of allTabsets) {
    const saved = selections.get(tabset.id);
    if (!saved) {
      continue;
    }
    const validTabIds = new Set(tabset.tabs.map((tab) => tab.id));

    if (saved.selectedId != null) {
      const remappedSelected = remapId(saved.selectedId);
      if (remappedSelected != null && validTabIds.has(remappedSelected)) {
        tabset.selectedId = remappedSelected;
      }
    }

    if (saved.recentTabIds && saved.recentTabIds.length > 0) {
      const remappedRecent: string[] = [];
      for (const id of saved.recentTabIds) {
        const remapped = remapId(id);
        if (
          remapped != null &&
          validTabIds.has(remapped) &&
          !remappedRecent.includes(remapped)
        ) {
          remappedRecent.push(remapped);
        }
      }
      if (remappedRecent.length > 0) {
        tabset.recentTabIds = remappedRecent;
      }
    }
  }
}

/**
 * Returns the docked tabset that should receive new task/launcher tabs, or
 * `null` when no docked editors tabset exists (never falls back to a tool
 * pane such as Inputs, Output, or Experiment).
 */
export function findPrimaryEditorTabsetId(
  model: WorkspaceModel<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >
): string | null {
  const dockedTabsets = listDockedTabsets(model.root);
  const byTask = dockedTabsets.find((tabset) =>
    tabset.tabs.some(
      (tab) => tab.data.kind === "task" || tab.data.kind === "launcher"
    )
  );
  if (byTask) {
    return byTask.id;
  }
  const byRole = dockedTabsets.find(
    (tabset) => tabset.data?.role === "editors"
  );
  if (byRole) {
    return byRole.id;
  }
  return null;
}

/**
 * Serializes a live model for localStorage: maps runtime instanceIds to
 * positional slot indices, remaps `selectedId`/`recentTabIds`, and omits
 * ephemeral launcher tabs.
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
  const originalSelections = collectRawTabsetSelections(model);

  const normalized = normalizeWorkspaceModel<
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

  if (normalized) {
    applyRemappedTabsetSelections({
      model: normalized,
      selections: originalSelections,
      remapId: (tabId) => {
        if (tabId.startsWith("task:")) {
          const instanceId = Number(tabId.slice("task:".length));
          const slotIndex = indexByInstanceId.get(instanceId);
          return slotIndex != null ? `slot:${slotIndex}` : null;
        }
        return tabId;
      },
    });
  }

  return normalized;
}

export type ResolvedPlaygroundWorkspaceModel = {
  model: WorkspaceModelInput<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >;
  usedFallback: boolean;
};

function sanitizeRestoredTabsets(
  normalized: WorkspaceModel<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >
): TabsetNode<PlaygroundWorkspaceTabData, PlaygroundWorkspaceTabsetData>[] {
  for (const tabset of listWorkspaceTabsets(normalized)) {
    delete tabset.snapWidths;
    delete tabset.snapHeights;
  }
  const dockedTabsets = listDockedTabsets(normalized.root);
  const primaryDockedEditor =
    dockedTabsets.find((tabset) => tabset.id === "editors") ??
    dockedTabsets.find((tabset) => tabset.data?.role === "editors");
  for (const tabset of dockedTabsets) {
    tabset.collapsible = true;
    if (tabset === primaryDockedEditor) {
      tabset.keepWhenEmpty = true;
    } else {
      delete tabset.keepWhenEmpty;
    }
  }
  if (normalized.floating) {
    for (const tabset of normalized.floating) {
      delete tabset.keepWhenEmpty;
    }
    normalized.floating = normalized.floating.filter(
      (tabset) => tabset.tabs.length > 0
    );
  }
  return dockedTabsets;
}

export function getHiddenToolTabKinds({
  model,
  workspaceMode,
  showInputs,
}: {
  model: WorkspaceModel<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >;
  workspaceMode: PlaygroundWorkspaceMode;
  showInputs: boolean;
}): Array<"inputs" | "output" | "experiment"> {
  const expected = getRequiredToolTabKinds({ workspaceMode, showInputs });
  const present = new Set<string>();
  for (const tabset of listWorkspaceTabsets(model)) {
    for (const tab of tabset.tabs) {
      if (
        tab.data.kind === "inputs" ||
        tab.data.kind === "output" ||
        tab.data.kind === "experiment"
      ) {
        present.add(tab.data.kind);
      }
    }
  }
  return expected.filter((kind) => !present.has(kind));
}

function reinsertMissingToolTab({
  model,
  kind,
}: {
  model: WorkspaceModel<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >;
  kind: PlaygroundWorkspaceToolKind;
}): void {
  const floatingIds = new Set(
    (model.floating ?? []).map((tabset) => tabset.id)
  );
  if (kind === "inputs") {
    const outputLocation = findTabLocation({ model, tabId: "output" });
    if (outputLocation && !floatingIds.has(outputLocation.tabset.id)) {
      outputLocation.tabset.tabs.unshift(makeToolTab("inputs"));
      return;
    }
  } else if (kind === "output") {
    const inputsLocation = findTabLocation({ model, tabId: "inputs" });
    if (inputsLocation && !floatingIds.has(inputsLocation.tabset.id)) {
      inputsLocation.tabset.tabs.push(makeToolTab("output"));
      return;
    }
  }

  const toolTabset: TabsetNode<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  > = {
    type: "tabset",
    id: `restored-${kind}`,
    size: 40,
    minWidth: TOOL_TABSET_MIN_WIDTH,
    minHeight: TOOL_TABSET_MIN_HEIGHT,
    collapsible: true,
    data: { role: kind },
    selectedId: kind,
    tabs: [makeToolTab(kind)],
  };

  model.root = {
    type: "split",
    id: `restored-root-${kind}`,
    orientation: kind === "experiment" ? "vertical" : "horizontal",
    children: [{ ...model.root, size: 60 }, toolTabset],
  };
}

/**
 * Restores a saved workspace layout against the current live instances and
 * mode. Falls back to the preset model when storage is missing, malformed, or
 * contains tool tabs from a different workspace mode. Tool tabs explicitly
 * closed by the user are preserved across reloads, while tool tabs hidden
 * programmatically (e.g. Inputs when TemplateFormat is None) are restored.
 */
export function resolveSavedPlaygroundWorkspaceModel({
  saved,
  workspaceMode,
  instanceIds,
  showInputs,
  userClosedToolKinds = [],
  fallbackPresetId,
  titleForInstance,
}: {
  saved: string | null;
  workspaceMode: PlaygroundWorkspaceMode;
  instanceIds: readonly number[];
  showInputs: boolean;
  userClosedToolKinds?: readonly PlaygroundWorkspaceToolKind[];
  fallbackPresetId: PlaygroundWorkspacePresetId;
  titleForInstance: InstanceTitleResolver;
}): ResolvedPlaygroundWorkspaceModel {
  const fallback = (): ResolvedPlaygroundWorkspaceModel => ({
    model: buildPresetWorkspaceModel({
      presetId: fallbackPresetId,
      workspaceMode,
      instanceIds,
      showInputs,
      titleForInstance,
    }),
    usedFallback: true,
  });

  if (saved == null) {
    return fallback();
  }

  try {
    const parsed: unknown = JSON.parse(saved);
    const savedSelections = collectRawTabsetSelections(parsed);
    const allowedTools = new Set(
      getRequiredToolTabKinds({ workspaceMode, showInputs })
    );
    const mappedInstanceIds = new Set<number>();
    let hasIncompatibleToolTab = false;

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
            title: titleForInstance({ instanceId, index: data.slotIndex }),
          });
        }
        if (
          (workspaceMode === "dataset" && data.kind !== "experiment") ||
          (workspaceMode === "manual" && data.kind === "experiment")
        ) {
          hasIncompatibleToolTab = true;
          return null;
        }
        if (!allowedTools.has(data.kind)) {
          return null;
        }
        return makeToolTab(data.kind);
      },
    });

    if (normalized == null || hasIncompatibleToolTab) {
      return fallback();
    }

    const dockedTabsets = sanitizeRestoredTabsets(normalized);

    applyRemappedTabsetSelections({
      model: normalized,
      selections: savedSelections,
      remapId: (tabId) => {
        if (tabId.startsWith("slot:")) {
          const slotIndex = Number(tabId.slice("slot:".length));
          const instanceId = instanceIds[slotIndex];
          return instanceId != null ? getTaskTabId(instanceId) : null;
        }
        return tabId;
      },
    });

    const primaryEditorId = findPrimaryEditorTabsetId(normalized);
    const primaryEditor =
      primaryEditorId != null
        ? dockedTabsets.find((tabset) => tabset.id === primaryEditorId)
        : undefined;
    if (!primaryEditor) {
      return fallback();
    }

    for (const missingId of instanceIds) {
      if (mappedInstanceIds.has(missingId)) {
        continue;
      }
      primaryEditor.tabs.push(
        makeTaskTab({
          instanceId: missingId,
          title: titleForInstance({
            instanceId: missingId,
            index: instanceIds.indexOf(missingId),
          }),
        })
      );
    }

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

    // Re-insert any required tool tab that is missing because the app hid it
    // programmatically (e.g. Inputs when TemplateFormat was None), while
    // respecting tool tabs the user explicitly closed.
    const userClosedSet = new Set(userClosedToolKinds);
    for (const kind of getRequiredToolTabKinds({ workspaceMode, showInputs })) {
      if (
        !userClosedSet.has(kind) &&
        findTabLocation({ model: normalized, tabId: kind }) == null
      ) {
        reinsertMissingToolTab({ model: normalized, kind });
      }
    }

    return { model: normalized, usedFallback: false };
  } catch {
    return fallback();
  }
}
