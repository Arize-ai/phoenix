import { readdirSync, readFileSync } from "node:fs";
import { join, relative, sep } from "node:path";

import { approvalOutcome } from "../approvalOutcome";

describe("approvalOutcome", () => {
  it("nests the decision and source under a reserved approval key", () => {
    expect(approvalOutcome({ decision: "accepted", source: "user" })).toEqual({
      approval: { decision: "accepted", source: "user" },
    });
    expect(approvalOutcome({ decision: "rejected", source: "user" })).toEqual({
      approval: { decision: "rejected", source: "user" },
    });
  });

  it("survives being spread after a payload that carries its own approval key", () => {
    const toolPayload = { status: "saved", approval: "not-the-marker" };
    const output = {
      ...toolPayload,
      ...approvalOutcome({ decision: "accepted", source: "auto" }),
    };
    expect(output.approval).toEqual({ decision: "accepted", source: "auto" });
  });
});

describe("approval marker coverage", () => {
  const agentDir = join(__dirname, "..", "..", "..");

  function sourceFiles(dir: string): string[] {
    return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
      const path = join(dir, entry.name);
      if (entry.isDirectory()) {
        return entry.name === "__tests__" ? [] : sourceFiles(path);
      }
      return entry.name.endsWith(".ts") ? [path] : [];
    });
  }

  const ACCEPT_EVIDENCE = /acceptedBy:|approvalStatus:|status: "accepted"/;
  const REJECT_EVIDENCE = /status: "rejected"/;
  const EMITS_TOOL_OUTPUT = /addToolOutput\(|AgentClientActionResult/;

  const emitters = sourceFiles(agentDir)
    .map((path) => ({ path, source: readFileSync(path, "utf-8") }))
    .filter(
      ({ source }) =>
        EMITS_TOOL_OUTPUT.test(source) &&
        (ACCEPT_EVIDENCE.test(source) || REJECT_EVIDENCE.test(source))
    );

  it("finds every module that emits an approval payload", () => {
    const emitterPaths = emitters
      .map(({ path }) => relative(agentDir, path).split(sep).join("/"))
      .sort();
    expect(emitterPaths).toMatchInlineSnapshot(`
        [
          "shared/pendingApproval/stageApprovalOperation.ts",
          "tools/approval.ts",
          "tools/decisionEvaluatorDraft/clientActions.ts",
          "tools/projectEvaluatorAttach/clientActions.ts",
          "tools/projectEvaluatorScope/clientActions.ts",
          "uiOperations/executeBrowserActionTool.ts",
        ]
      `);
  });

  it.each(emitters.map((e) => [e.path, e.source] as const))(
    "%s records every approval branch it emits",
    (_path, source) => {
      const usesApprovalMarker = source.includes("approvalOutcome(");
      if (ACCEPT_EVIDENCE.test(source)) {
        expect(source).toContain(
          usesApprovalMarker ? 'decision: "accepted"' : 'status: "accepted"'
        );
      }
      if (REJECT_EVIDENCE.test(source)) {
        expect(source).toContain(
          usesApprovalMarker ? 'decision: "rejected"' : 'status: "rejected"'
        );
      }
    }
  );
});
