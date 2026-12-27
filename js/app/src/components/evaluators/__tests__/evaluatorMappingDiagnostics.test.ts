import { describe, expect, it } from "vitest";

import {
  formatMissingBindingMessage,
  getEvaluatorMappingDiagnostics,
  getRecordMappingDiagnostics,
  getUnboundRequiredVariables,
} from "@phoenix/components/evaluators/evaluatorMappingDiagnostics";

describe("getEvaluatorMappingDiagnostics", () => {
  it("checks explicit and implicit mappings for declared variables only", () => {
    expect(
      getEvaluatorMappingDiagnostics({
        context: {
          input: { question: "What is Phoenix?" },
          answer: "An AI observability platform",
          metadata: { "custom-key": "tagged" },
          unrelated: true,
        },
        pathMapping: {
          question: "input.question",
          missing: "output.missing",
          bracketed: "metadata['custom-key']",
          malformed: "metadata.",
          unrelated: "unrelated",
        },
        variables: ["question", "answer", "missing", "bracketed", "malformed"],
      })
    ).toEqual([
      {
        variable: "question",
        path: "input.question",
        status: "resolved",
        source: "path",
      },
      {
        variable: "answer",
        path: "answer",
        status: "resolved",
        source: "context",
      },
      {
        variable: "missing",
        path: "output.missing",
        status: "missing",
        source: "path",
      },
      {
        variable: "bracketed",
        path: "metadata['custom-key']",
        status: "resolved",
        source: "path",
      },
      {
        variable: "malformed",
        path: "metadata.",
        status: "invalid",
        source: "path",
      },
    ]);
  });

  it("resolves a variable with saved text and no path from the text", () => {
    expect(
      getEvaluatorMappingDiagnostics({
        context: { output: "answer" },
        pathMapping: { output: "output" },
        literalMapping: { reference: "expected" },
        variables: ["output", "reference"],
      })
    ).toEqual([
      {
        variable: "output",
        path: "output",
        status: "resolved",
        source: "path",
      },
      {
        variable: "reference",
        path: "reference",
        status: "resolved",
        source: "literal",
      },
    ]);
  });

  it("reads a literal over a path that resolves, as the server does", () => {
    expect(
      getEvaluatorMappingDiagnostics({
        context: { metadata: { name: "rag" } },
        pathMapping: { context: "metadata.name", reference: "metadata.nope" },
        literalMapping: { context: "pinned", reference: "pinned" },
        variables: ["context", "reference"],
      })
    ).toEqual([
      {
        variable: "context",
        path: "context",
        status: "resolved",
        source: "literal",
      },
      // A path that matches nothing still fails the run before any literal
      // is applied.
      {
        variable: "reference",
        path: "metadata.nope",
        status: "missing",
        source: "path",
      },
    ]);
  });

  it("does not flag missing optional variables as errors", () => {
    expect(
      getEvaluatorMappingDiagnostics({
        context: { output: "answer" },
        pathMapping: {},
        variables: ["output", "reference"],
        requiredVariables: ["output"],
      })
    ).toEqual([
      {
        variable: "output",
        path: "output",
        status: "resolved",
        source: "context",
      },
      {
        variable: "reference",
        path: "reference",
        status: "optional-missing",
        source: "context",
      },
    ]);
  });

  it("flags an optional variable whose mapped path matches nothing", () => {
    expect(
      getEvaluatorMappingDiagnostics({
        context: { output: "answer", metadata: {} },
        pathMapping: { threshold: "metadata.absent" },
        variables: ["output", "threshold"],
        requiredVariables: ["output"],
      })[1]
    ).toEqual({
      variable: "threshold",
      path: "metadata.absent",
      status: "missing",
      source: "path",
    });
  });

  // An unmapped variable binds from a top-level field of the same name, never
  // by walking into the context, which is what the server does when it runs.
  it("does not resolve an unmapped variable by walking into the context", () => {
    expect(
      getEvaluatorMappingDiagnostics({
        context: { metadata: { turns: [] } },
        pathMapping: {},
        variables: ["metadata.turns"],
      })
    ).toEqual([
      {
        variable: "metadata.turns",
        path: "metadata.turns",
        status: "missing",
        source: "context",
      },
    ]);
  });

  // Binding is the three top-level names and nothing else, so a record name
  // reaches the evaluator only through a path that maps it.
  it("fails an unmapped record name, and resolves the path that maps it", () => {
    expect(
      getEvaluatorMappingDiagnostics({
        context: { input: "hi", output: "hello", metadata: { latency_ms: 12 } },
        pathMapping: {},
        variables: ["latency_ms"],
      })
    ).toEqual([
      {
        variable: "latency_ms",
        path: "latency_ms",
        status: "missing",
        source: "context",
      },
    ]);

    expect(
      getEvaluatorMappingDiagnostics({
        context: { input: "hi", output: "hello", metadata: { latency_ms: 12 } },
        pathMapping: { latency_ms: "metadata.latency_ms" },
        variables: ["latency_ms"],
      })
    ).toEqual([
      {
        variable: "latency_ms",
        path: "metadata.latency_ms",
        status: "resolved",
        source: "path",
      },
    ]);
  });
});

describe("getRecordMappingDiagnostics", () => {
  it("counts nothing missing on a record when nothing is declared", () => {
    expect(
      getRecordMappingDiagnostics({
        context: { input: "What is the refund policy?" },
        inputMapping: { pathMapping: {}, literalMapping: {} },
        declaredVariables: [],
      })
    ).toEqual([]);
  });
});

describe("getUnboundRequiredVariables", () => {
  const unmapped = { pathMapping: {}, literalMapping: {} };

  it("names a required variable with no path and no field of its name", () => {
    // `input` and `output` fall back to record fields; `context` has none.
    expect(
      getUnboundRequiredVariables({
        variables: ["input", "context", "output"],
        inputMapping: unmapped,
        recordKind: "span",
      })
    ).toEqual(["context"]);
  });

  it("clears a variable once it has a path or text", () => {
    expect(
      getUnboundRequiredVariables({
        variables: ["context", "tool_call"],
        inputMapping: {
          pathMapping: { context: "metadata.attributes.retrieval" },
          literalMapping: { tool_call: "" },
        },
        recordKind: "span",
      })
    ).toEqual([]);
  });

  it("leaves out a parameter the evaluator can run without", () => {
    expect(
      getUnboundRequiredVariables({
        variables: ["output", "threshold"],
        requiredVariables: ["output"],
        inputMapping: unmapped,
        recordKind: "span",
      })
    ).toEqual([]);
  });

  it("lets a dataset example's reference fill its variable of the same name", () => {
    expect(
      getUnboundRequiredVariables({
        variables: ["reference", "context"],
        inputMapping: unmapped,
        recordKind: "dataset",
      })
    ).toEqual(["context"]);
    expect(
      getUnboundRequiredVariables({
        variables: ["reference"],
        inputMapping: unmapped,
        recordKind: "span",
      })
    ).toEqual(["reference"]);
  });
});

describe("formatMissingBindingMessage", () => {
  it("names the path an authored mapping reads", () => {
    expect(
      formatMissingBindingMessage({
        diagnostic: {
          variable: "tool_call",
          path: "attributes.llm.tool_calls",
          status: "missing",
          source: "path",
        },
        recordKind: "trace",
      })
    ).toBe(
      "attributes.llm.tool_calls does not exist on this trace, so evaluation fails"
    );
  });

  it("names the variable when it binds from the top of the context", () => {
    expect(
      formatMissingBindingMessage({
        diagnostic: {
          variable: "tool_call",
          path: "tool_call",
          status: "missing",
          source: "context",
        },
        recordKind: "span",
      })
    ).toBe("tool_call does not exist on this span, so evaluation fails");
  });
});
