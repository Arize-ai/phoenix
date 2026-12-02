import type { ProjectEvaluatorStatusSource } from "../projectEvaluatorStatus";
import { getProjectEvaluatorStatus } from "../projectEvaluatorStatus";

const NOW = Date.parse("2026-12-02T12:00:00Z");

function buildProjectEvaluator(
  overrides: Partial<Omit<ProjectEvaluatorStatusSource, "runSummary">> & {
    runSummary: Partial<ProjectEvaluatorStatusSource["runSummary"]> &
      Pick<ProjectEvaluatorStatusSource["runSummary"], "status">;
  }
): ProjectEvaluatorStatusSource {
  const { runSummary, ...scope } = overrides;
  return {
    evaluationTarget: "SPAN",
    filterCondition: "",
    samplingRate: 1,
    evaluationDelaySeconds: 0,
    ...scope,
    runSummary: {
      queuedCount: 0,
      oldestWaitingOrRetryingAt: null,
      ...runSummary,
    },
  };
}

describe("getProjectEvaluatorStatus", () => {
  it.each([
    ["HEALTHY", "Healthy", "success"],
    ["DISABLED", "Disabled", "default"],
    ["DEGRADED", "Degraded", "warning"],
    ["ERROR", "Error", "danger"],
    ["BLOCKED", "Blocked", "danger"],
  ] as const)("labels %s as %s", (status, label, variant) => {
    expect(
      getProjectEvaluatorStatus({
        projectEvaluator: buildProjectEvaluator({ runSummary: { status } }),
        now: NOW,
      })
    ).toMatchObject({ label, variant });
  });

  it("names what a blocked evaluator is waiting on", () => {
    expect(
      getProjectEvaluatorStatus({
        projectEvaluator: buildProjectEvaluator({
          runSummary: { status: "BLOCKED" },
        }),
        now: NOW,
      }).explanation
    ).toBe("Its sandbox is turned off or was removed");
  });

  it("counts what a starting evaluator has queued and how long it waited", () => {
    expect(
      getProjectEvaluatorStatus({
        projectEvaluator: buildProjectEvaluator({
          runSummary: {
            status: "STARTING",
            queuedCount: 18,
            oldestWaitingOrRetryingAt: "2026-12-02T11:56:00Z",
          },
        }),
        now: NOW,
      })
    ).toMatchObject({
      label: "Queued (18)",
      variant: "info",
      explanation: "None finished yet. Oldest waited 4m",
    });
  });

  it.each([
    ["SPAN", 0, "Waiting for spans", "No new spans yet"],
    [
      "TRACE",
      300,
      "Waiting for traces",
      "No new traces yet. Each is evaluated 5 minutes after its last span",
    ],
    [
      "SESSION",
      3600,
      "Waiting for sessions",
      "No new sessions yet. Each is evaluated 60 minutes after its last span",
    ],
  ] as const)(
    "explains a %s evaluator that has not run",
    (evaluationTarget, evaluationDelaySeconds, label, explanation) => {
      expect(
        getProjectEvaluatorStatus({
          projectEvaluator: buildProjectEvaluator({
            evaluationTarget,
            evaluationDelaySeconds,
            runSummary: { status: "NEVER_RUN" },
          }),
          now: NOW,
        })
      ).toMatchObject({ label, explanation });
    }
  );

  it.each([
    ["span_kind == 'TOOL'", 1, "New spans arrived, but none match the filter"],
    ["", 0.05, "New spans arrived, but none were sampled (5%)"],
    [
      "span_kind == 'TOOL'",
      0.05,
      "New spans arrived, but none matched the filter and were sampled (5%)",
    ],
  ] as const)(
    "explains no matches for filter %j at sampling rate %s",
    (filterCondition, samplingRate, explanation) => {
      expect(
        getProjectEvaluatorStatus({
          projectEvaluator: buildProjectEvaluator({
            filterCondition,
            samplingRate,
            runSummary: { status: "NO_MATCHES" },
          }),
          now: NOW,
        })
      ).toMatchObject({ label: "No matching spans", explanation });
    }
  );
});
