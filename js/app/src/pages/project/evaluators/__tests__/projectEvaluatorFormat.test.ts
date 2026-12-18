import {
  formatEvaluatorUsage,
  formatRecentEvaluationCounts,
  formatRetainedOutcomeCounts,
} from "../projectEvaluatorFormat";

const runSummary = {
  queuedCount: 3,
  evaluatedCount: 118,
  failedCount: 2,
  clearedCount: 0,
};

describe("formatRetainedOutcomeCounts", () => {
  it("omits the parts of the funnel that are empty", () => {
    expect(formatRetainedOutcomeCounts(runSummary)).toBe(
      "118 evaluated · 2 failed · 3 in queue"
    );
    expect(formatRetainedOutcomeCounts({ ...runSummary, failedCount: 0 })).toBe(
      "118 evaluated · 3 in queue"
    );
    expect(
      formatRetainedOutcomeCounts({ ...runSummary, clearedCount: 4 })
    ).toBe("118 evaluated · 2 failed · 4 cleared · 3 in queue");
  });
});

describe("formatRecentEvaluationCounts", () => {
  const rangeStart = "2026-12-02T12:00:00.000Z";

  it("shows an evaluator created minutes ago its whole counts since then", () => {
    expect(
      formatRecentEvaluationCounts({
        createdAt: "2026-12-09T11:50:00.000Z",
        rangeStart,
        days: 7,
        evaluatedCount: 0,
        failedCount: 3,
      })
    ).toEqual({
      label: "since created",
      counts: { evaluated: "0", failed: "3" },
    });
  });

  it("averages a week-old evaluator's counts per day", () => {
    expect(
      formatRecentEvaluationCounts({
        createdAt: "2026-11-01T00:00:00.000Z",
        rangeStart,
        days: 7,
        evaluatedCount: 70,
        failedCount: 3,
      })
    ).toEqual({
      label: "per day (7d)",
      counts: { evaluated: "10", failed: "0.4" },
    });
  });

  it("keeps the label while the counts load", () => {
    expect(
      formatRecentEvaluationCounts({
        createdAt: "2026-12-09T11:50:00.000Z",
        rangeStart,
        days: 7,
        evaluatedCount: null,
        failedCount: null,
      })
    ).toEqual({ label: "since created", counts: null });
  });
});

describe("formatEvaluatorUsage", () => {
  const projects = [
    { id: "project-a", name: "support-bot" },
    { id: "project-b", name: "checkout-agent" },
    { id: "project-c", name: "search" },
  ];

  it("names the current project first as this project", () => {
    expect(
      formatEvaluatorUsage({
        projects: [projects[0], projects[1]],
        currentProjectId: "project-b",
        numDatasets: 0,
      })
    ).toBe("Used in this project, support-bot");
  });

  it("names two projects and counts the rest, then the datasets", () => {
    expect(
      formatEvaluatorUsage({
        projects,
        currentProjectId: "project-z",
        numDatasets: 2,
      })
    ).toBe("Used in support-bot, checkout-agent +1 · 2 datasets");
  });

  it("counts datasets alone when no project runs the evaluator", () => {
    expect(
      formatEvaluatorUsage({
        projects: [],
        currentProjectId: "project-a",
        numDatasets: 1,
      })
    ).toBe("Used in 1 dataset");
  });

  it("says when the evaluator is used nowhere", () => {
    expect(
      formatEvaluatorUsage({
        projects: [],
        currentProjectId: "project-a",
        numDatasets: 0,
      })
    ).toBe("Not used yet");
  });
});
