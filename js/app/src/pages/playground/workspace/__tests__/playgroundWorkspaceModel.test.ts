import type { WorkspaceModel } from "react-resizable-panels";
import { describe, expect, it } from "vitest";

import type {
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData,
} from "../playgroundWorkspaceModel";
import {
  buildPresetWorkspaceModel,
  findPrimaryEditorTabsetId,
  findTabLocation,
  getHiddenToolTabKinds,
  listWorkspaceTabsets,
  makeLauncherTab,
  makeTaskTab,
  makeToolTab,
  resolveSavedPlaygroundWorkspaceModel,
  serializePlaygroundWorkspaceModel,
} from "../playgroundWorkspaceModel";

type LiveModel = WorkspaceModel<
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData
>;

const titleForInstance = ({ index }: { instanceId: number; index: number }) =>
  `Prompt ${String.fromCharCode("A".charCodeAt(0) + index)}`;

describe("playgroundWorkspaceModel", () => {
  it("builds side-by-side manual preset with keepWhenEmpty on the primary editors tabset", () => {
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
    if (model.root.children[0].type !== "tabset") return;
    expect(model.root.children[0].keepWhenEmpty).toBe(true);
    expect(model.root.children[0].collapsible).toBe(true);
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
    expect(left.keepWhenEmpty).toBe(true);
    expect(right.keepWhenEmpty).toBeUndefined();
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

  it("never falls back to a tool tabset when no docked editors tabset exists", () => {
    const toolOnlyModel: LiveModel = {
      version: 1,
      root: {
        type: "split",
        id: "root",
        orientation: "vertical",
        children: [
          {
            type: "tabset",
            id: "inputs-pane",
            data: { role: "inputs" },
            selectedId: "inputs",
            tabs: [makeToolTab("inputs")],
          },
          {
            type: "tabset",
            id: "output-pane",
            data: { role: "output" },
            selectedId: "output",
            tabs: [makeToolTab("output")],
          },
        ],
      },
    };

    expect(findPrimaryEditorTabsetId(toolOnlyModel)).toBeNull();
  });

  it("round-trips saved layout across changed runtime instanceIds, omits launchers, and preserves selectedId", () => {
    const liveModel: LiveModel = {
      version: 1,
      root: {
        type: "split",
        id: "root",
        orientation: "horizontal",
        children: [
          {
            type: "tabset",
            id: "editors",
            keepWhenEmpty: true,
            data: { role: "editors" },
            selectedId: "task:200",
            recentTabIds: ["task:200", "task:100"],
            tabs: [
              makeTaskTab({ instanceId: 100, title: "Prompt A" }),
              makeTaskTab({ instanceId: 200, title: "Prompt B" }),
              makeLauncherTab("launcher:temp"),
            ],
          },
          {
            type: "tabset",
            id: "tools",
            data: { role: "inputs" },
            selectedId: "output",
            tabs: [makeToolTab("inputs"), makeToolTab("output")],
          },
        ],
      },
      floating: [
        {
          type: "tabset",
          id: "float-empty",
          keepWhenEmpty: true,
          x: 100,
          y: 100,
          width: 400,
          height: 300,
          tabs: [],
        },
      ],
    };

    const serialized = serializePlaygroundWorkspaceModel({
      model: liveModel,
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
    expect(restored.usedFallback).toBe(false);

    const restoredModel = restored.model as LiveModel;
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

    const editorsTabset = listWorkspaceTabsets(restoredModel).find(
      (tabset) => tabset.id === "editors"
    );
    expect(editorsTabset?.keepWhenEmpty).toBe(true);
    expect(editorsTabset?.selectedId).toBe("task:6");
    expect(editorsTabset?.recentTabIds).toEqual(["task:6", "task:5"]);
    expect(restoredModel.floating ?? []).toHaveLength(0);
    expect(findPrimaryEditorTabsetId(restoredModel)).toBe("editors");
  });

  it("falls back cleanly and flags usedFallback when saved JSON is corrupt or missing required tool tabs", () => {
    const fromCorrupt = resolveSavedPlaygroundWorkspaceModel({
      saved: "{not valid json",
      workspaceMode: "dataset",
      instanceIds: [1],
      showInputs: false,
      fallbackPresetId: "stacked",
      titleForInstance,
    });
    expect(fromCorrupt.usedFallback).toBe(true);
    expect(fromCorrupt.model.root.type).toBe("split");

    // Saved manual model restored in dataset mode must fall back because experiment tab is missing.
    const manualModel = buildPresetWorkspaceModel({
      presetId: "side-by-side",
      workspaceMode: "manual",
      instanceIds: [1],
      showInputs: true,
      titleForInstance,
    });
    const serializedManual = serializePlaygroundWorkspaceModel({
      model: manualModel as LiveModel,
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
    expect(restoredDataset.usedFallback).toBe(true);
    const datasetTabsets = listWorkspaceTabsets(
      restoredDataset.model as LiveModel
    );
    expect(
      datasetTabsets.some((tabset) =>
        tabset.tabs.some((tab) => tab.id === "experiment")
      )
    ).toBe(true);
  });

  it("preserves user-closed tool tabs across reload and reports them via getHiddenToolTabKinds", () => {
    const closedExperimentModel: LiveModel = {
      version: 1,
      root: {
        type: "tabset",
        id: "editors",
        collapsible: true,
        keepWhenEmpty: true,
        data: { role: "editors" },
        selectedId: "task:1",
        tabs: [makeTaskTab({ instanceId: 1, title: "Prompt A" })],
      },
    };

    const serialized = serializePlaygroundWorkspaceModel({
      model: closedExperimentModel,
      instanceIds: [1],
    });
    expect(serialized).not.toBeNull();

    const restored = resolveSavedPlaygroundWorkspaceModel({
      saved: JSON.stringify(serialized),
      workspaceMode: "dataset",
      instanceIds: [9],
      showInputs: false,
      userClosedToolKinds: ["experiment"],
      fallbackPresetId: "stacked",
      titleForInstance,
    });
    expect(restored.usedFallback).toBe(false);
    expect(
      getHiddenToolTabKinds({
        model: restored.model as LiveModel,
        workspaceMode: "dataset",
        showInputs: false,
      })
    ).toEqual(["experiment"]);
  });

  it("restores Inputs on reload when it was hidden programmatically (TemplateFormat None) rather than closed by the user", () => {
    const modelWithoutInputs = buildPresetWorkspaceModel({
      presetId: "side-by-side",
      workspaceMode: "manual",
      instanceIds: [1],
      showInputs: false,
      titleForInstance,
    });
    const serialized = serializePlaygroundWorkspaceModel({
      model: modelWithoutInputs as LiveModel,
      instanceIds: [1],
    });
    expect(serialized).not.toBeNull();

    const restored = resolveSavedPlaygroundWorkspaceModel({
      saved: JSON.stringify(serialized),
      workspaceMode: "manual",
      instanceIds: [1],
      showInputs: true,
      userClosedToolKinds: [],
      fallbackPresetId: "side-by-side",
      titleForInstance,
    });
    expect(restored.usedFallback).toBe(false);
    expect(
      findTabLocation({
        model: restored.model as LiveModel,
        tabId: "inputs",
      })
    ).not.toBeNull();
    expect(
      getHiddenToolTabKinds({
        model: restored.model as LiveModel,
        workspaceMode: "manual",
        showInputs: true,
      })
    ).toEqual([]);
  });
});
