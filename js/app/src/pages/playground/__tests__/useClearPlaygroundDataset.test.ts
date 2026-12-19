import { describe, expect, it } from "vitest";

import { removeDatasetExampleSelection } from "../useClearPlaygroundDataset";

describe("removeDatasetExampleSelection", () => {
  it("drops the example drawer and the compare slideover's example, compared experiment and repetitions", () => {
    const searchParams = new URLSearchParams(
      "datasetId=dataset-1&exampleId=example-1&selectedExampleId=example-2&compareLaneExperimentId=experiment-2&baseRepetition=3&compareRepetition=2&detailsMode=traces"
    );
    expect(removeDatasetExampleSelection(searchParams).toString()).toBe(
      "datasetId=dataset-1&detailsMode=traces"
    );
  });

  it("leaves the given search params untouched", () => {
    const searchParams = new URLSearchParams("selectedExampleId=example-1");
    removeDatasetExampleSelection(searchParams);
    expect(searchParams.toString()).toBe("selectedExampleId=example-1");
  });
});
