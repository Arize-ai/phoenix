import { Suspense, useEffect, useEffectEvent } from "react";
import { graphql, useLazyLoadQuery, usePaginationFragment } from "react-relay";
import invariant from "tiny-invariant";
import { useShallow } from "zustand/react/shallow";

import { createTestBuiltInEvaluatorDraftClientAction } from "@phoenix/agent/tools/builtInEvaluatorDraft";
import { createTestCodeEvaluatorDraftClientAction } from "@phoenix/agent/tools/codeEvaluatorDraft";
import { createTestDecisionEvaluatorDraftClientAction } from "@phoenix/agent/tools/decisionEvaluatorDraft";
import { createTestLlmEvaluatorDraftClientAction } from "@phoenix/agent/tools/llmEvaluatorDraft";
import { registerUIOperations } from "@phoenix/agent/uiOperations/catalog";
import { testBuiltInEvaluatorDraftOperation } from "@phoenix/agent/uiOperations/operations/builtInEvaluatorDraft";
import { testCodeEvaluatorDraftOperation } from "@phoenix/agent/uiOperations/operations/codeEvaluatorDraft";
import { testDecisionEvaluatorDraftOperation } from "@phoenix/agent/uiOperations/operations/decisionEvaluatorDraft";
import { testLlmEvaluatorDraftOperation } from "@phoenix/agent/uiOperations/operations/llmEvaluatorDraft";
import { Flex, IDBadge, Token } from "@phoenix/components";
import type { DatasetEvaluatorTestBench_examples$key } from "@phoenix/components/evaluators/__generated__/DatasetEvaluatorTestBench_examples.graphql";
import type { DatasetEvaluatorTestBenchExamplesQuery } from "@phoenix/components/evaluators/__generated__/DatasetEvaluatorTestBenchExamplesQuery.graphql";
import type { DatasetEvaluatorTestBenchQuery } from "@phoenix/components/evaluators/__generated__/DatasetEvaluatorTestBenchQuery.graphql";
import { EvaluatorMappingSourceEditor } from "@phoenix/components/evaluators/EvaluatorMappingSourceEditor";
import { EvaluatorInputsView } from "@phoenix/components/evaluators/testBench/EvaluatorInputsView";
import {
  EvaluatorRecordInspector,
  EvaluatorRecordInspectorSectionTitle,
} from "@phoenix/components/evaluators/testBench/EvaluatorRecordInspector";
import {
  EvaluatorRecordTable,
  getRecordNameColumn,
  getRowTestBlocker,
} from "@phoenix/components/evaluators/testBench/EvaluatorRecordTable";
import {
  EvaluatorTestBench,
  EvaluatorBulkTestButton,
  EvaluatorTestBenchSkeleton,
  EvaluatorTestBenchHeader,
  useEvaluatorTestBench,
} from "@phoenix/components/evaluators/testBench/EvaluatorTestBench";
import {
  formatRecordedRunSummary,
  DEFAULT_NUM_RECORDS_PER_PAGE,
  type RecordedRunEntry,
  type RecordedRunRow,
  SAMPLE_ROW_KEY,
  shortenRecordId,
  summarizeRecordedRuns,
  toReadableValue,
} from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";
import type { EvaluatorPreviewDefinition } from "@phoenix/components/evaluators/testBench/useEvaluatorPreviewRuns";
import { datasetExampleToEvaluatorInput } from "@phoenix/components/evaluators/utils";
import type { ColumnDef } from "@phoenix/components/table/tableFeatures";
import { useAgentStore } from "@phoenix/contexts/AgentContext";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import {
  DEFAULT_DATASET_EXAMPLE_EDITS,
  type DatasetExampleEdits,
  EVALUATOR_MAPPING_SOURCE_DEFAULT,
} from "@phoenix/store/evaluatorStore";
import type { DatasetEvaluatorMappingSource } from "@phoenix/types";
import { assertUnreachable } from "@phoenix/typeUtils";
import { toContentPreview } from "@phoenix/utils/contentPreviewUtils";

type DatasetMappingSourceField = keyof DatasetEvaluatorMappingSource;

/** The PXI test tool to register, for evaluator kinds that have one. */
export type DatasetEvaluatorAgentTest =
  | { kind: "llm" }
  | { kind: "decision" }
  | { kind: "builtin" }
  | { kind: "code"; isDraftMounted: () => boolean };

type DatasetEvaluatorTestBenchProps = Omit<
  EvaluatorPreviewDefinition,
  "codeEvaluatorId"
> & {
  agentTest?: DatasetEvaluatorAgentTest;
  /** The variables an example must map to run; defaults to all declared variables. */
  requiredVariables?: string[];
  /** How many examples to load initially and on each "Load more". */
  numRecordsPerPage?: number;
};

/**
 * Tests an unsaved dataset evaluator against the dataset's examples, as an
 * experiment would run it, using an editable sample task output.
 *
 * Requires `dataset` to be set in the evaluator store.
 */
export function DatasetEvaluatorTestBench(
  props: DatasetEvaluatorTestBenchProps
) {
  return (
    <Suspense
      fallback={
        <EvaluatorTestBenchSkeleton
          loadingLabel="Loading examples"
          header={
            <EvaluatorTestBenchHeader
              title="Examples"
              summaryLead="Loading the dataset's examples"
              summaryParts={[]}
              blocker={null}
              action={null}
            />
          }
        />
      }
    >
      <DatasetEvaluatorTestBenchContent {...props} />
    </Suspense>
  );
}

function DatasetEvaluatorTestBenchContent({
  numRecordsPerPage = DEFAULT_NUM_RECORDS_PER_PAGE,
  ...props
}: DatasetEvaluatorTestBenchProps) {
  const { datasetId, splitIds } = useEvaluatorStore(
    useShallow((state) => {
      invariant(state.dataset, "a dataset is required to test the evaluator");
      return {
        datasetId: state.dataset.id,
        splitIds: state.dataset.selectedSplitIds,
      };
    })
  );
  const data = useLazyLoadQuery<DatasetEvaluatorTestBenchQuery>(
    graphql`
      query DatasetEvaluatorTestBenchQuery(
        $datasetId: ID!
        $splitIds: [ID!]
        $first: Int!
      ) {
        dataset: node(id: $datasetId) {
          ... on Dataset {
            name
            exampleCount(splitIds: $splitIds)
            ...DatasetEvaluatorTestBench_examples
              @arguments(splitIds: $splitIds, first: $first)
          }
        }
      }
    `,
    { datasetId, splitIds, first: numRecordsPerPage }
  );
  invariant(data.dataset.name != null, "the evaluator's dataset was not found");
  return (
    <DatasetExamplesBench
      {...props}
      datasetId={datasetId}
      datasetName={data.dataset.name}
      exampleCount={data.dataset.exampleCount ?? 0}
      examplesRef={data.dataset}
      numRecordsPerPage={numRecordsPerPage}
    />
  );
}

function DatasetExamplesBench({
  datasetId,
  datasetName,
  exampleCount,
  examplesRef,
  agentTest,
  numRecordsPerPage,
  ...definition
}: DatasetEvaluatorTestBenchProps & {
  datasetId: string;
  datasetName: string;
  exampleCount: number;
  examplesRef: DatasetEvaluatorTestBench_examples$key;
  numRecordsPerPage: number;
}) {
  const { data, hasNext, isLoadingNext, loadNext } = usePaginationFragment<
    DatasetEvaluatorTestBenchExamplesQuery,
    DatasetEvaluatorTestBench_examples$key
  >(
    graphql`
      fragment DatasetEvaluatorTestBench_examples on Dataset
      @refetchable(queryName: "DatasetEvaluatorTestBenchExamplesQuery")
      @argumentDefinitions(
        splitIds: { type: "[ID!]" }
        first: { type: "Int", defaultValue: 10 }
        after: { type: "String", defaultValue: null }
      ) {
        examples(splitIds: $splitIds, first: $first, after: $after)
          @connection(key: "DatasetEvaluatorTestBench_examples") {
          edges {
            example: node {
              id
              externalId
              revision {
                ...utils_datasetExampleToEvaluatorInput_example
              }
            }
          }
        }
      }
    `,
    examplesRef
  );
  const { exampleEdits, setDatasetExampleField } = useEvaluatorStore(
    useShallow((state) => ({
      exampleEdits: state.datasetExampleEdits ?? DEFAULT_DATASET_EXAMPLE_EDITS,
      setDatasetExampleField: state.setDatasetExampleField,
    }))
  );
  const examples = data.examples.edges.map(({ example }) => example);
  const rows: ExampleRow[] =
    examples.length > 0
      ? examples.map((example) =>
          toExampleRow({
            key: example.id,
            source: datasetExampleToEvaluatorInput({
              exampleRef: example.revision,
            }),
            exampleEdits,
            recordId: example.externalId ?? example.id,
            href: `/datasets/${datasetId}/examples/${example.id}`,
          })
        )
      : [
          toExampleRow({
            key: SAMPLE_ROW_KEY,
            source: EVALUATOR_MAPPING_SOURCE_DEFAULT,
            exampleEdits,
            recordId: "sample",
          }),
        ];
  const getExampleSource = (key: string): DatasetEvaluatorMappingSource => {
    const row = rows.find((candidate) => candidate.key === key);
    invariant(row, `example ${key} is not on the bench`);
    return row.context;
  };
  const { focusedExampleKey, setFocusedExampleKey } = useEvaluatorStore(
    useShallow((state) => ({
      focusedExampleKey: state.dataset?.selectedExampleId,
      setFocusedExampleKey: state.setSelectedExampleId,
    }))
  );
  const {
    entries,
    runnableEntries,
    focusedEntry,
    runOnRows,
    runError,
    isRunnable,
    runBlocker,
    inputMapping,
  } = useEvaluatorTestBench({
    ...definition,
    rows,
    recordKind: "dataset",
    focusedKey: focusedExampleKey,
  });
  const hasAnyRun = entries.some(({ run }) => run != null);
  useRegisterAgentTest({
    agentTest,
    runFocusedExample: async () => {
      const blocker =
        focusedEntry == null
          ? "There is no example to test"
          : getRowTestBlocker({
              entry: focusedEntry,
              recordKind: "dataset",
              isRunnable,
              runBlocker,
            });
      if (focusedEntry == null || blocker != null) {
        return { ok: false, error: blocker ?? "There is no example to test" };
      }
      const [run] = await runOnRows([focusedEntry.row]);
      return run?.status === "done"
        ? { ok: true, output: { results: run.results } }
        : { ok: false, error: run?.message ?? "The test returned no result" };
    },
  });
  const recordColumns: ColumnDef<RecordedRunEntry>[] = [
    getRecordNameColumn({ header: "Example" }),
    {
      id: "recordId",
      header: "Example ID",
      size: 112,
      cell: ({ row: { original } }) =>
        original.row.isSample ? null : (
          <IDBadge
            id={original.row.recordId}
            label={shortenRecordId({
              recordId: original.row.recordId,
              recordKind: "dataset",
            })}
            variant="quiet"
            tooltipText="Copy Example ID"
          />
        ),
    },
  ];
  return (
    <EvaluatorTestBench
      testId="dataset-evaluator-test-bench"
      loadingLabel="Loading examples"
      header={
        <EvaluatorTestBenchHeader
          title="Examples"
          summaryLead={`${exampleCount.toLocaleString()} ${
            exampleCount === 1 ? "example" : "examples"
          } in ${datasetName}`}
          summaryParts={[
            hasNext ? `showing the first ${examples.length}` : null,
            hasAnyRun
              ? formatRecordedRunSummary(summarizeRecordedRuns(entries))
              : null,
            "tested against a sample task output",
            "previews are not saved to the dataset",
          ]}
          blocker={runBlocker}
          runError={runError}
          action={
            <EvaluatorBulkTestButton
              entries={entries}
              runnableEntries={runnableEntries}
              isDisabled={!isRunnable}
              onPress={() =>
                void runOnRows(runnableEntries.map(({ row }) => row))
              }
            />
          }
        />
      }
      records={
        <EvaluatorRecordTable
          entries={entries}
          recordColumns={recordColumns}
          recordKind="dataset"
          aria-label={`Examples in ${datasetName}`}
          focusedRowKey={focusedEntry?.row.key ?? null}
          onFocusRow={setFocusedExampleKey}
          isRunnable={isRunnable}
          runBlocker={runBlocker}
          onRunRow={(row) => void runOnRows([row])}
          hasMore={hasNext}
          isLoadingMore={isLoadingNext}
          onLoadMore={() => loadNext(numRecordsPerPage)}
        />
      }
      inspector={
        focusedEntry ? (
          <EvaluatorRecordInspector
            entry={focusedEntry}
            recordKind="dataset"
            recordToken={<Token size="S">example</Token>}
            details={
              <EvaluatorInputsView
                heading={
                  <EvaluatorRecordInspectorSectionTitle
                    title="Evaluator inputs"
                    description="What the evaluator receives from this example."
                  />
                }
                context={focusedEntry.row.context}
                recordKind="dataset"
                inputMapping={inputMapping}
                requiredVariables={definition.requiredVariables}
                recordDataView={
                  <ExampleSourceEditor
                    exampleKey={focusedEntry.row.key}
                    source={getExampleSource(focusedEntry.row.key)}
                    onFieldChange={({ field, value }) =>
                      setDatasetExampleField({
                        exampleKey: focusedEntry.row.key,
                        field,
                        value,
                      })
                    }
                  />
                }
              />
            }
            isRunnable={isRunnable}
            runBlocker={runBlocker}
            onRun={() => void runOnRows([focusedEntry.row])}
          />
        ) : null
      }
    />
  );
}

type ExampleRow = RecordedRunRow & { context: DatasetEvaluatorMappingSource };

/**
 * Builds a row from an example with the user's edits applied. The row is named
 * by the example's input, and its snippet is the reference output.
 */
function toExampleRow({
  key,
  source,
  exampleEdits,
  recordId,
  href,
}: {
  key: string;
  source: DatasetEvaluatorMappingSource;
  exampleEdits: DatasetExampleEdits;
  recordId: string;
  href?: string;
}): ExampleRow {
  const isSample = key === SAMPLE_ROW_KEY;
  const context: DatasetEvaluatorMappingSource = {
    ...source,
    output: exampleEdits.taskOutput,
    ...exampleEdits.fieldsByExampleKey[key],
  };
  return {
    key,
    name: isSample
      ? "Sample example"
      : (toContentPreview(toReadableValue(context.input)) ?? "Empty input"),
    snippet: toContentPreview(toReadableValue(context.reference)),
    recordId,
    context,
    isSample,
    href,
  };
}

function ExampleSourceEditor({
  exampleKey,
  source,
  onFieldChange,
}: {
  exampleKey: string;
  source: DatasetEvaluatorMappingSource;
  onFieldChange: (change: {
    field: DatasetMappingSourceField;
    value: Record<string, unknown>;
  }) => void;
}) {
  return (
    <Flex elementType="section" direction="column" gap="size-100">
      <EvaluatorRecordInspectorSectionTitle
        title="Example data"
        description="Every key is a path a variable can be mapped to. Edits apply only to these tests."
      />
      <EvaluatorMappingSourceEditor
        recordKind="dataset"
        value={source}
        onFieldChange={(field, value) => onFieldChange({ field, value })}
        editorKeyPrefix={exampleKey}
      />
    </Flex>
  );
}

/**
 * Registers the PXI tool that tests the evaluator draft on the focused
 * example, so its result shows in the table like a manual test.
 */
function useRegisterAgentTest({
  agentTest,
  runFocusedExample,
}: {
  agentTest?: DatasetEvaluatorAgentTest;
  runFocusedExample: () => Promise<
    { ok: true; output: unknown } | { ok: false; error: string }
  >;
}) {
  const agentStore = useAgentStore();
  const agentTestKind = agentTest?.kind;
  const isDraftMounted =
    agentTest?.kind === "code" ? agentTest.isDraftMounted : null;
  const runLatestFocusedExample = useEffectEvent(runFocusedExample);
  useEffect(() => {
    if (agentTestKind == null) {
      return undefined;
    }
    const runEvaluatorPreview = () => runLatestFocusedExample();
    const getOperation = () => {
      switch (agentTestKind) {
        case "code":
          return {
            descriptor: testCodeEvaluatorDraftOperation,
            handler: createTestCodeEvaluatorDraftClientAction({
              isDraftMounted: isDraftMounted ?? (() => false),
              runEvaluatorPreview,
            }),
          };
        case "llm":
          return {
            descriptor: testLlmEvaluatorDraftOperation,
            handler: createTestLlmEvaluatorDraftClientAction({
              isDraftMounted: () => true,
              runEvaluatorPreview,
            }),
          };
        case "decision":
          return {
            descriptor: testDecisionEvaluatorDraftOperation,
            handler: createTestDecisionEvaluatorDraftClientAction({
              runEvaluatorPreview,
            }),
          };
        case "builtin":
          return {
            descriptor: testBuiltInEvaluatorDraftOperation,
            handler: createTestBuiltInEvaluatorDraftClientAction({
              runEvaluatorPreview,
            }),
          };
        default:
          return assertUnreachable(agentTestKind);
      }
    };
    return registerUIOperations({ agentStore, operations: [getOperation()] });
  }, [agentStore, agentTestKind, isDraftMounted]);
}
