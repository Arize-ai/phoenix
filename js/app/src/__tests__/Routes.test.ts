import type { ShouldRevalidateFunctionArgs } from "react-router";

import { revalidateExperiments } from "@phoenix/pages/experiments/experimentsLoader";
import {
  revalidateOnDatasetChange,
  revalidateOnProjectChange,
  revalidateUnlessOnlyEvaluationSelectionChanges,
  revalidateUnlessOnlySearchChanges,
} from "@phoenix/Routes";

function makeArgs({
  currentPath,
  nextPath,
  currentProjectId,
  nextProjectId,
  defaultShouldRevalidate = true,
}: {
  currentPath: string;
  nextPath: string;
  currentProjectId?: string;
  nextProjectId?: string;
  defaultShouldRevalidate?: boolean;
}): ShouldRevalidateFunctionArgs {
  return {
    currentUrl: new URL(currentPath, "https://example.com"),
    currentParams: { projectId: currentProjectId },
    nextUrl: new URL(nextPath, "https://example.com"),
    nextParams: { projectId: nextProjectId },
    defaultShouldRevalidate,
  };
}

describe("revalidateOnProjectChange", () => {
  it("skips revalidation within the same project", () => {
    const args = makeArgs({
      currentPath: "/projects/project-1/spans/span-1",
      nextPath: "/projects/project-1/traces",
      currentProjectId: "project-1",
      nextProjectId: "project-1",
    });

    expect(revalidateOnProjectChange(args)).toBe(false);
  });

  it("revalidates when the project changes", () => {
    const args = makeArgs({
      currentPath: "/projects/project-1/traces",
      nextPath: "/projects/project-2/traces",
      currentProjectId: "project-1",
      nextProjectId: "project-2",
    });

    expect(revalidateOnProjectChange(args)).toBe(true);
  });

  it("defers same-URL revalidation to React Router", () => {
    const args = makeArgs({
      currentPath: "/projects/project-1/traces",
      nextPath: "/projects/project-1/traces",
      currentProjectId: "project-1",
      nextProjectId: "project-1",
      defaultShouldRevalidate: true,
    });

    expect(revalidateOnProjectChange(args)).toBe(true);
  });
});

describe("revalidateOnDatasetChange", () => {
  const compareUrl = "/datasets/dataset-1/compare?experimentId=a";

  function makeDatasetArgs({
    nextPath,
    nextDatasetId = "dataset-1",
    defaultShouldRevalidate = true,
  }: {
    nextPath: string;
    nextDatasetId?: string;
    defaultShouldRevalidate?: boolean;
  }): ShouldRevalidateFunctionArgs {
    return {
      currentUrl: new URL(compareUrl, "https://example.com"),
      currentParams: { datasetId: "dataset-1" },
      nextUrl: new URL(nextPath, "https://example.com"),
      nextParams: { datasetId: nextDatasetId },
      defaultShouldRevalidate,
    };
  }

  it("skips revalidation when only search params change", () => {
    expect(
      revalidateOnDatasetChange(
        makeDatasetArgs({ nextPath: `${compareUrl}&selectedExampleId=ex-1` })
      )
    ).toBe(false);
  });

  it("revalidates when the dataset changes", () => {
    expect(
      revalidateOnDatasetChange(
        makeDatasetArgs({
          nextPath: "/datasets/dataset-2/compare",
          nextDatasetId: "dataset-2",
        })
      )
    ).toBe(true);
  });

  it("defers to the router for a same-URL revalidation", () => {
    expect(
      revalidateOnDatasetChange(makeDatasetArgs({ nextPath: compareUrl }))
    ).toBe(true);
  });
});

describe("revalidateUnlessOnlySearchChanges", () => {
  it("skips revalidation when only the search string changes", () => {
    const args = makeArgs({
      currentPath: "/datasets/dataset-1/experiments",
      nextPath:
        "/datasets/dataset-1/experiments?experimentFilterCondition=repetitions%20%3E%201",
    });

    expect(revalidateUnlessOnlySearchChanges(args)).toBe(false);
  });

  it("defers path changes to React Router", () => {
    // The search strings differ too, so only the pathname check defers this.
    const args = makeArgs({
      currentPath:
        "/datasets/dataset-1/experiments?experimentFilterCondition=repetitions%20%3E%201",
      nextPath: "/datasets/dataset-1/examples",
    });

    expect(revalidateUnlessOnlySearchChanges(args)).toBe(true);
  });

  it("defers same-URL revalidation to React Router", () => {
    const args = makeArgs({
      currentPath:
        "/datasets/dataset-1/experiments?experimentFilterCondition=repetitions%20%3E%201",
      nextPath:
        "/datasets/dataset-1/experiments?experimentFilterCondition=repetitions%20%3E%201",
    });

    expect(revalidateUnlessOnlySearchChanges(args)).toBe(true);
  });
});

describe("revalidateUnlessOnlyEvaluationSelectionChanges", () => {
  const evaluationsPath =
    "/projects/project-1/evaluators/evaluator-1/evaluations";

  it.each([
    {
      change: "a new label",
      nextSearch: "?timeRangeKey=7d&evaluationLabel=rude",
      expected: false,
    },
    {
      change: "a new time range",
      nextSearch: "?timeRangeKey=1h",
      expected: true,
    },
    {
      change: "a new label and time range",
      nextSearch: "?timeRangeKey=1h&evaluationLabel=rude",
      expected: true,
    },
    {
      change: "a same-URL revalidation",
      nextSearch: "?timeRangeKey=7d",
      expected: true,
    },
  ])("returns $expected for $change", ({ nextSearch, expected }) => {
    const args = makeArgs({
      currentPath: `${evaluationsPath}?timeRangeKey=7d`,
      nextPath: `${evaluationsPath}${nextSearch}`,
    });

    expect(revalidateUnlessOnlyEvaluationSelectionChanges(args)).toBe(expected);
  });
});

describe("revalidateExperiments", () => {
  const listPath = "/datasets/dataset-1/experiments";
  const filteredPath = `${listPath}?experimentFilterCondition=repetitions%20%3E%201`;

  it.each([
    [listPath, filteredPath, true],
    [filteredPath, listPath, true],
    [listPath, `${listPath}?unrelated=1`, false],
    [listPath, `${listPath}/experiment-1`, false],
    [listPath, listPath, true],
  ])("revalidating %s → %s returns %s", (currentPath, nextPath, expected) => {
    expect(revalidateExperiments(makeArgs({ currentPath, nextPath }))).toBe(
      expected
    );
  });
});
