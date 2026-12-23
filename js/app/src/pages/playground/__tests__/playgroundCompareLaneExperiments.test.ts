import { describe, expect, it } from "vitest";

import { getPlaygroundCompareLaneExperiments } from "../playgroundCompareLaneExperiments";

const instances = [
  { instanceId: 1, experimentId: "full-a" },
  { instanceId: 2, experimentId: "full-b" },
  { instanceId: 3, experimentId: "full-c" },
];

/** Every instance reran example-5 on its own, in a separate experiment */
const rowRunExperimentIds = {
  1: { "example-5": "row-a" },
  2: { "example-5": "row-b" },
  3: { "example-5": "row-c" },
};

describe("getPlaygroundCompareLaneExperiments", () => {
  it("gives each instance the experiment of its last run over the dataset", () => {
    expect(
      getPlaygroundCompareLaneExperiments({
        instances,
        rowRunExperimentIds: {},
        exampleId: "example-4",
        requestedCompareLaneExperimentId: null,
      })
    ).toEqual({
      experimentIds: ["full-a", "full-b", "full-c"],
      compareLaneExperimentId: null,
    });
  });

  it("gives an instance its row run's experiment on the examples that row run covered", () => {
    const getExperimentIds = (exampleId: string) =>
      getPlaygroundCompareLaneExperiments({
        instances,
        rowRunExperimentIds: { 2: { "example-5": "row-b" } },
        exampleId,
        requestedCompareLaneExperimentId: null,
      }).experimentIds;
    expect(getExperimentIds("example-5")).toEqual([
      "full-a",
      "row-b",
      "full-c",
    ]);
    expect(getExperimentIds("example-4")).toEqual([
      "full-a",
      "full-b",
      "full-c",
    ]);
  });

  it("has no experiment for an instance that has not run", () => {
    expect(
      getPlaygroundCompareLaneExperiments({
        instances: [
          { instanceId: 1, experimentId: null },
          { instanceId: 2, experimentId: "full-b" },
        ],
        rowRunExperimentIds: {},
        exampleId: "example-4",
        requestedCompareLaneExperimentId: null,
      }).experimentIds
    ).toEqual([null, "full-b"]);
  });

  it("keeps the compare lane on the requested instance when its experiment differs on the open example", () => {
    expect(
      getPlaygroundCompareLaneExperiments({
        instances,
        rowRunExperimentIds,
        exampleId: "example-5",
        requestedCompareLaneExperimentId: "full-c",
      }).compareLaneExperimentId
    ).toBe("row-c");
    expect(
      getPlaygroundCompareLaneExperiments({
        instances,
        rowRunExperimentIds,
        exampleId: "example-4",
        requestedCompareLaneExperimentId: "row-c",
      }).compareLaneExperimentId
    ).toBe("full-c");
  });

  it("requests nothing when the URL names an experiment no instance has", () => {
    expect(
      getPlaygroundCompareLaneExperiments({
        instances,
        rowRunExperimentIds,
        exampleId: "example-5",
        requestedCompareLaneExperimentId: "experiment-of-another-dataset",
      }).compareLaneExperimentId
    ).toBeNull();
  });
});
