import { IDBadge, Text } from "@phoenix/components";
import {
  EvaluatorRecordTable,
  getRecordNameColumn,
} from "@phoenix/components/evaluators/testBench/EvaluatorRecordTable";
import {
  type RecordedRunEntry,
  type RecordedRunRow,
  shortenRecordId,
} from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";
import type { ColumnDef } from "@phoenix/components/table/tableFeatures";
import { SpanKindToken } from "@phoenix/components/trace/SpanKindToken";
import { formatEvaluationRecordKind } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import type { ProjectEvaluatorRecordKind } from "@phoenix/types";
import { formatElapsedShort } from "@phoenix/utils/timeFormatUtils";

/** What the per-kind size column adds up, in its header. */
const SIZE_HEADER_BY_RECORD_KIND: Record<
  Exclude<ProjectEvaluatorRecordKind, "span">,
  string
> = {
  trace: "Spans · tokens",
  session: "Traces · tokens",
};

/** The project's recent records in the test bench's record table. */
export function ProjectEvaluatorRecordTable({
  recordKind,
  ...tableProps
}: {
  entries: readonly RecordedRunEntry[];
  recordKind: ProjectEvaluatorRecordKind;
  focusedRowKey: string | null;
  onFocusRow: (rowKey: string) => void;
  isRunnable: boolean;
  runBlocker: string | null;
  onRunRow: (row: RecordedRunRow) => void;
  hasMore: boolean;
  isLoadingMore: boolean;
  onLoadMore: () => void;
}) {
  const recordNoun = formatEvaluationRecordKind(recordKind);
  const recordColumns: ColumnDef<RecordedRunEntry>[] = [
    ...(recordKind === "span"
      ? [
          {
            id: "kind",
            header: "Kind",
            size: 84,
            cell: ({ row: { original } }) =>
              original.row.spanKind ? (
                <SpanKindToken spanKind={original.row.spanKind} size="S" />
              ) : null,
          } satisfies ColumnDef<RecordedRunEntry>,
        ]
      : []),
    getRecordNameColumn({ header: recordNoun }),
    // A session is named by its id, so an id column would repeat the name.
    ...(recordKind !== "session"
      ? [
          {
            id: "recordId",
            header: `${recordNoun} ID`,
            size: 112,
            cell: ({ row: { original } }) => (
              <IDBadge
                id={original.row.recordId}
                label={shortenRecordId({
                  recordId: original.row.recordId,
                  recordKind,
                })}
                variant="quiet"
                tooltipText={`Copy ${recordNoun} ID`}
              />
            ),
          } satisfies ColumnDef<RecordedRunEntry>,
        ]
      : []),
    {
      id: "age",
      header: "Age",
      size: 56,
      cell: ({ row: { original } }) =>
        original.row.startTime ? (
          <Text size="XS" color="text-500">
            {formatElapsedShort({ since: original.row.startTime })}
          </Text>
        ) : null,
    },
    ...(recordKind !== "span"
      ? [
          {
            id: "metric",
            header: SIZE_HEADER_BY_RECORD_KIND[recordKind],
            size: 180,
            cell: ({ row: { original } }) =>
              original.row.metric ? (
                <Text size="S" color="text-500">
                  {original.row.metric}
                </Text>
              ) : null,
          } satisfies ColumnDef<RecordedRunEntry>,
        ]
      : []),
  ];
  return (
    <EvaluatorRecordTable
      {...tableProps}
      recordColumns={recordColumns}
      recordKind={recordKind}
      aria-label={`Recent matching ${recordKind}s`}
    />
  );
}
