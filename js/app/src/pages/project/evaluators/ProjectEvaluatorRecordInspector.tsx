import type { ReactNode } from "react";

import { Token } from "@phoenix/components";
import {
  EvaluatorRecordInspector,
  EvaluatorRecordInspectorSectionTitle,
} from "@phoenix/components/evaluators/testBench/EvaluatorRecordInspector";
import type { RecordedRunEntry } from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";
import { SpanKindToken } from "@phoenix/components/trace/SpanKindToken";
import { EvaluatorInputsView } from "@phoenix/pages/project/evaluators/ProjectEvaluatorBindingPreview";
import type { ProjectEvaluatorRecordKind } from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import type { EvaluatorInputMapping } from "@phoenix/types";

/**
 * Where each evaluator variable is read from, in the record's own words. The
 * trace and session bindings have no span vocabulary to borrow, so they are
 * spelled out here rather than in a standalone note above the table.
 */
const INPUTS_DESCRIPTION: Record<ProjectEvaluatorRecordKind, ReactNode> = {
  span: "What the evaluator receives from this span.",
  trace: (
    <>
      The root span&apos;s input as <code>input</code>, its output as{" "}
      <code>output</code>, and its attributes under{" "}
      <code>metadata.attributes</code>.
    </>
  ),
  session: (
    <>
      The session&apos;s first input as <code>input</code>, its last output as{" "}
      <code>output</code>, and every turn under <code>metadata.turns</code>.
    </>
  ),
};

const CONTEXT_TITLE: Record<ProjectEvaluatorRecordKind, string> = {
  span: "Span data",
  trace: "Trace data",
  session: "Session data",
};

/**
 * The focused project record in the test bench's inspector: what each
 * variable resolved to, and the record's data to map from.
 */
export function ProjectEvaluatorRecordInspector({
  entry,
  recordKind,
  inputMapping,
  requiredVariables,
  isRunnable,
  runBlocker,
  onRun,
}: {
  entry: RecordedRunEntry;
  recordKind: ProjectEvaluatorRecordKind;
  inputMapping: EvaluatorInputMapping;
  requiredVariables?: string[];
  isRunnable: boolean;
  runBlocker: string | null;
  onRun: () => void;
}) {
  const { row } = entry;
  return (
    <EvaluatorRecordInspector
      entry={entry}
      recordNoun={recordKind}
      recordToken={
        // The pane's title already names the record kind; a span's own kind
        // token says more than repeating "span" beside it.
        row.spanKind ? (
          <SpanKindToken spanKind={row.spanKind} size="S" />
        ) : (
          <Token size="S">{recordKind}</Token>
        )
      }
      details={
        <EvaluatorInputsView
          heading={
            <EvaluatorRecordInspectorSectionTitle
              title="Evaluator inputs"
              description={INPUTS_DESCRIPTION[recordKind]}
            />
          }
          contextHeading={
            <EvaluatorRecordInspectorSectionTitle
              title={CONTEXT_TITLE[recordKind]}
              description="Every key is a path a variable can be mapped to."
            />
          }
          context={row.context}
          recordKind={recordKind}
          inputMapping={inputMapping}
          requiredVariables={requiredVariables}
          isSampleContext={row.isSample}
        />
      }
      isRunnable={isRunnable}
      runBlocker={runBlocker}
      onRun={onRun}
    />
  );
}
