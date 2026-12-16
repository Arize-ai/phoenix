import type { WorkspaceModel } from "react-resizable-panels";

import { PLAYGROUND_WORKSPACE_STORAGE_KEY_PREFIX } from "@phoenix/constants/storageConstants";

import type {
  PlaygroundWorkspaceMode,
  PlaygroundWorkspacePresetId,
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData,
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

export function clearWorkspaceLayoutStorage(
  workspaceMode: PlaygroundWorkspaceMode
): void {
  try {
    window.localStorage.removeItem(getWorkspaceStorageKey(workspaceMode));
    window.localStorage.removeItem(getWorkspacePresetStorageKey(workspaceMode));
  } catch {
    // Ignore storage errors.
  }
}
