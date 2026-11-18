import { RouterContextProvider } from "react-router";
import { describe, expect, it } from "vitest";

import { datasetVersionsRedirectLoader } from "../datasetVersionsRedirectLoader";

describe("datasetVersionsRedirectLoader", () => {
  it("opens the versions drawer over the experiments tab", () => {
    const url = "http://localhost/datasets/dataset-id/versions";
    const response = datasetVersionsRedirectLoader({
      params: { datasetId: "dataset-id" },
      request: new Request(url),
      url: new URL(url),
      pattern: "/datasets/:datasetId/versions",
      context: new RouterContextProvider(),
    });

    expect(response.status).toBe(302);
    expect(response.headers.get("Location")).toBe(
      "/datasets/dataset-id/experiments?versions=open"
    );
  });
});
