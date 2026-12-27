import type { WorkspaceModel } from "react-resizable-panels";

import { PLAYGROUND_WORKSPACE_STORAGE_KEY_PREFIX } from "@phoenix/constants/storageConstants";

import type {
  PlaygroundWorkspaceMode,
  PlaygroundWorkspacePresetId,
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData,
  PlaygroundWorkspaceToolKind,
} from "./playgroundWorkspaceModel";
import {
  getDefaultPresetForMode,
  PLAYGROUND_WORKSPACE_PRESETS,
  serializePlaygroundWorkspaceModel,
} from "./playgroundWorkspaceModel";

export type ActivePresetSelection = PlaygroundWorkspacePresetId | "custom";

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

export function getWorkspaceClosedToolsStorageKey(
  workspaceMode: PlaygroundWorkspaceMode
): string {
  return `${PLAYGROUND_WORKSPACE_STORAGE_KEY_PREFIX}closed-tools-${workspaceMode}-v1`;
}

function isToolKind(value: unknown): value is PlaygroundWorkspaceToolKind {
  return value === "inputs" || value === "output" || value === "experiment";
}

export function readSavedClosedToolKinds(
  workspaceMode: PlaygroundWorkspaceMode
): PlaygroundWorkspaceToolKind[] {
  try {
    const raw = window.localStorage.getItem(
      getWorkspaceClosedToolsStorageKey(workspaceMode)
    );
    if (!raw) {
      return [];
    }
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      return [];
    }
    return parsed.filter(isToolKind);
  } catch {
    return [];
  }
}

export function saveClosedToolKinds({
  workspaceMode,
  closedToolKinds,
}: {
  workspaceMode: PlaygroundWorkspaceMode;
  closedToolKinds: readonly PlaygroundWorkspaceToolKind[];
}): void {
  try {
    const key = getWorkspaceClosedToolsStorageKey(workspaceMode);
    if (closedToolKinds.length === 0) {
      window.localStorage.removeItem(key);
    } else {
      window.localStorage.setItem(key, JSON.stringify(closedToolKinds));
    }
  } catch {
    // Ignore storage errors.
  }
}

export function readSavedPresetId(
  workspaceMode: PlaygroundWorkspaceMode
): ActivePresetSelection {
  try {
    const raw = window.localStorage.getItem(
      getWorkspacePresetStorageKey(workspaceMode)
    );
    if (
      raw === "custom" ||
      PLAYGROUND_WORKSPACE_PRESETS.some((preset) => preset.id === raw)
    ) {
      return raw as ActivePresetSelection;
    }
  } catch {
    // Ignore storage access errors (private browsing / quota).
  }
  return getDefaultPresetForMode(workspaceMode);
}

export function savePresetId({
  workspaceMode,
  presetId,
}: {
  workspaceMode: PlaygroundWorkspaceMode;
  presetId: ActivePresetSelection;
}): void {
  try {
    window.localStorage.setItem(
      getWorkspacePresetStorageKey(workspaceMode),
      presetId
    );
  } catch {
    // Ignore storage errors.
  }
}

export function readSavedWorkspaceModel(
  workspaceMode: PlaygroundWorkspaceMode
): string | null {
  try {
    return window.localStorage.getItem(getWorkspaceStorageKey(workspaceMode));
  } catch {
    return null;
  }
}

export function persistWorkspaceModel({
  workspaceMode,
  model,
  instanceIds,
}: {
  workspaceMode: PlaygroundWorkspaceMode;
  model: WorkspaceModel<
    PlaygroundWorkspaceTabData,
    PlaygroundWorkspaceTabsetData
  >;
  instanceIds: readonly number[];
}): void {
  try {
    const serialized = serializePlaygroundWorkspaceModel({
      model,
      instanceIds,
    });
    if (serialized) {
      window.localStorage.setItem(
        getWorkspaceStorageKey(workspaceMode),
        JSON.stringify(serialized)
      );
    }
  } catch {
    // Ignore storage errors.
  }
}
