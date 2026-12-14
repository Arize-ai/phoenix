import { describe, expect, it } from "vitest";

import {
  buildPresetWorkspaceModel,
  findPrimaryEditorTabsetId,
  findTabLocation,
  listWorkspaceTabsets,
  makeLauncherTab,
  resolveSavedPlaygroundWorkspaceModel,
  serializePlaygroundWorkspaceModel,
} from "../playgroundWorkspaceModel";

const titleForInstance = (_instanceId: number, index: number) =>
  `Prompt ${String.fromCharCode("A".charCodeAt(0) + index)}`;

describe("playgroundWorkspaceModel", () => {
  it("builds side-by-side manual preset with editor on the left and inputs/output on the right", () => {
    const model = buildPresetWorkspaceModel({
      presetId: "side-by-side",
      workspaceMode: "manual",
      instanceIds: [10],
      showInputs: true,
      titleForInstance,
    });

    expect(model.root.type).toBe("split");
    if (model.root.type !== "split") return;
    expect(model.root.orientation).toBe("horizontal");
    expect(model.root.children).toHaveLength(2);
    expect(model.root.children[0].type).toBe("tabset");
    expect(model.root.children[1].type).toBe("split");
  });

  it("builds compare preset with a launcher split on the right when only one task exists", () => {
    const model = buildPresetWorkspaceModel({
      presetId: "compare",
      workspaceMode: "manual",
      instanceIds: [42],
      showInputs: true,
      titleForInstance,
    });

    expect(model.root.type).toBe("split");
    if (model.root.type !== "split") return;
    const editorsSplit = model.root.children[0];
    expect(editorsSplit.type).toBe("split");
    if (editorsSplit.type !== "split") return;
    expect(editorsSplit.orientation).toBe("horizontal");
    expect(editorsSplit.children).toHaveLength(2);

    const left = editorsSplit.children[0];
    const right = editorsSplit.children[1];
    expect(left.type).toBe("tabset");
    expect(right.type).toBe("tabset");
    if (left.type !== "tabset" || right.type !== "tabset") return;
    expect(left.tabs[0].data).toEqual({ kind: "task", instanceId: 42 });
    expect(right.tabs[0].data).toEqual({ kind: "launcher" });
  });

  it("builds compare preset with side-by-side splits when two tasks exist", () => {
    const model = buildPresetWorkspaceModel({
      presetId: "compare",
      workspaceMode: "dataset",
      instanceIds: [1, 2],
      showInputs: false,
      titleForInstance,
    });

    expect(model.root.type).toBe("split");
    if (model.root.type !== "split") return;
    const editorsSplit = model.root.children[0];
    const experimentTabset = model.root.children[1];
    expect(editorsSplit.type).toBe("split");
    expect(experimentTabset.type).toBe("tabset");
    if (editorsSplit.type !== "split" || experimentTabset.type !== "tabset")
      return;
    expect(editorsSplit.children).toHaveLength(2);
    expect(experimentTabset.tabs[0].data).toEqual({ kind: "experiment" });
  });

  it("builds focus preset with tool panels collapsed in a bottom strip", () => {
    const model = buildPresetWorkspaceModel({
      presetId: "focus",
      workspaceMode: "manual",
      instanceIds: [7],
      showInputs: true,
      titleForInstance,
    });

    expect(model.root.type).toBe("split");
    if (model.root.type !== "split") return;
    const bottomTools = model.root.children[1];
    expect(bottomTools.type).toBe("tabset");
    if (bottomTools.type !== "tabset") return;
    expect(bottomTools.collapsible).toBe(true);
    expect(bottomTools.collapsed).toBe(true);
    expect(bottomTools.tabs.map((tab) => tab.id)).toEqual(["inputs", "output"]);
  });

  it("round-trips saved layout across changed runtime instanceIds and omits launcher tabs", () => {
    const initial = buildPresetWorkspaceModel({
      presetId: "compare",
      workspaceMode: "manual",
      instanceIds: [100, 200],
      showInputs: true,
      titleForInstance,
    });
    // Add an ephemeral launcher tab to verify it is stripped on save.
    const normalizedInput = resolveSavedPlaygroundWorkspaceModel({
      saved: null,
      workspaceMode: "manual",
      instanceIds: [100, 200],
      showInputs: true,
      fallbackPresetId: "compare",
      titleForInstance,
    });
    const resolvedForSave = resolveSavedPlaygroundWorkspaceModel({
      saved: JSON.stringify(normalizedInput),
      workspaceMode: "manual",
      instanceIds: [100, 200],
      showInputs: true,
      fallbackPresetId: "compare",
      titleForInstance,
    });
    expect(resolvedForSave).toBeDefined();

    // Serialize a live model with runtime IDs [100, 200] + a launcher tab.
    const liveModel = buildPresetWorkspaceModel({
      presetId: "side-by-side",
      workspaceMode: "manual",
      instanceIds: [100, 200],
      showInputs: true,
      titleForInstance,
    });
    if (
      liveModel.root.type === "split" &&
      liveModel.root.children[0].type === "tabset"
    ) {
      liveModel.root.children[0].tabs.push(makeLauncherTab("launcher:temp"));
    }
    const serialized = serializePlaygroundWorkspaceModel({
      model: liveModel as Parameters<
        typeof serializePlaygroundWorkspaceModel
      >[0]["model"],
      instanceIds: [100, 200],
    });
    expect(serialized).not.toBeNull();

    // Restore on next reload with brand-new runtime IDs [5, 6, 7].
    const restored = resolveSavedPlaygroundWorkspaceModel({
      saved: JSON.stringify(serialized),
      workspaceMode: "manual",
      instanceIds: [5, 6, 7],
      showInputs: true,
      fallbackPresetId: "side-by-side",
      titleForInstance,
    });
    const restoredModel = restored as Parameters<
      typeof listWorkspaceTabsets
    >[0];
    const allTabs = listWorkspaceTabsets(restoredModel).flatMap(
      (tabset) => tabset.tabs
    );
    expect(allTabs.some((tab) => tab.data.kind === "launcher")).toBe(false);
    expect(
      findTabLocation({ model: restoredModel, tabId: "task:5" })
    ).not.toBeNull();
    expect(
      findTabLocation({ model: restoredModel, tabId: "task:6" })
    ).not.toBeNull();
    expect(
      findTabLocation({ model: restoredModel, tabId: "task:7" })
    ).not.toBeNull();
    expect(
      findTabLocation({ model: restoredModel, tabId: "inputs" })
    ).not.toBeNull();
    expect(
      findTabLocation({ model: restoredModel, tabId: "output" })
    ).not.toBeNull();
    expect(findPrimaryEditorTabsetId(restoredModel)).toBe("editors");
    expect(initial).toBeDefined();
  });

  it("falls back cleanly when saved JSON is corrupt or missing required tool tabs", () => {
    const fromCorrupt = resolveSavedPlaygroundWorkspaceModel({
      saved: "{not valid json",
      workspaceMode: "dataset",
      instanceIds: [1],
      showInputs: false,
      fallbackPresetId: "stacked",
      titleForInstance,
    });
    expect(fromCorrupt.root.type).toBe("split");

    // Saved manual model restored in dataset mode must fall back because experiment tab is missing.
    const manualModel = buildPresetWorkspaceModel({
      presetId: "side-by-side",
      workspaceMode: "manual",
      instanceIds: [1],
      showInputs: true,
      titleForInstance,
    });
    const serializedManual = serializePlaygroundWorkspaceModel({
      model: manualModel as Parameters<
        typeof serializePlaygroundWorkspaceModel
      >[0]["model"],
      instanceIds: [1],
    });
    const restoredDataset = resolveSavedPlaygroundWorkspaceModel({
      saved: JSON.stringify(serializedManual),
      workspaceMode: "dataset",
      instanceIds: [1],
      showInputs: false,
      fallbackPresetId: "stacked",
      titleForInstance,
    });
    const datasetTabsets = listWorkspaceTabsets(
      restoredDataset as Parameters<typeof listWorkspaceTabsets>[0]
    );
    expect(
      datasetTabsets.some((tabset) =>
        tabset.tabs.some((tab) => tab.id === "experiment")
      )
    ).toBe(true);
  });
});
