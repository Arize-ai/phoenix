import type {
  ColumnPinningState,
  OnChangeFn,
  RowSelectionState,
  SortingState,
} from "@tanstack/react-table";
import { flexRender, useTable } from "@tanstack/react-table";
import { useState } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";
import { useNavigate } from "react-router";

import { Icon, Icons, Link } from "@phoenix/components";
import { CompactEmptyState } from "@phoenix/components/core/empty";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import { DatasetLink } from "@phoenix/components/dataset/DatasetLink";
import { EvaluatorKindToken } from "@phoenix/components/evaluators/EvaluatorKindToken";
import { EvaluatorSelectionToolbar } from "@phoenix/components/evaluators/EvaluatorSelectionToolbar";
import { ProjectLink } from "@phoenix/components/project/ProjectLink";
import {
  ACTIONS_COLUMN_ID,
  CHECKBOX_COLUMN_ID,
  createRowSelectionColumn,
  useShiftClickRowSelection,
} from "@phoenix/components/table";
import {
  getCommonPinningStyles,
  selectableTableCSS,
} from "@phoenix/components/table/styles";
import { TableColumnHeader } from "@phoenix/components/table/TableColumnHeader";
import { TableEmptyWrap } from "@phoenix/components/table/TableEmptyWrap";
import type { ColumnDef } from "@phoenix/components/table/tableFeatures";
import { appTableFeatures } from "@phoenix/components/table/tableFeatures";
import { TimestampCell } from "@phoenix/components/table/TimestampCell";
import { DatasetEvaluatorRowActions } from "@phoenix/pages/dataset/evaluators/DatasetEvaluatorRowActions";
import type { AllEvaluatorsTableQuery } from "@phoenix/pages/evaluators/all/__generated__/AllEvaluatorsTableQuery.graphql";
import { DatasetEvaluatorStatusCell } from "@phoenix/pages/evaluators/all/DatasetEvaluatorStatusCell";
import { DeleteAllEvaluatorsDialog } from "@phoenix/pages/evaluators/all/DeleteAllEvaluatorsDialog";
import { EvaluatorsEmpty } from "@phoenix/pages/evaluators/EvaluatorsEmpty";
import { duplicateProjectEvaluatorPath } from "@phoenix/pages/project/evaluators/projectEvaluatorPaths";
import { ProjectEvaluatorRowActions } from "@phoenix/pages/project/evaluators/ProjectEvaluatorRowActions";
import { ProjectEvaluatorStatusCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorStatusCell";

type QueryData = AllEvaluatorsTableQuery["response"];
type ProjectEvaluatorNode =
  QueryData["projectEvaluators"]["edges"][number]["node"];

/**
 * Up to this many of each type are loaded, newest first, the same cap as the
 * Project evaluators tab. Sorting and search happen here, over those rows.
 */
const EVALUATORS_LIMIT = 1000;

export const ALL_EVALUATORS_DEFAULT_SORTING: SortingState = [
  { id: "createdAt", desc: true },
];

// Module-level so the pinning keeps its identity across renders: tanstack's
// v9 store compares state slices by reference.
const COLUMN_PINNING = {
  start: [CHECKBOX_COLUMN_ID],
  end: [ACTIONS_COLUMN_ID],
} satisfies ColumnPinningState;

type TableRow = {
  id: string;
  name: string;
  kind: QueryData["datasetEvaluators"]["edges"][number]["node"]["evaluator"]["kind"];
  createdAt: string;
  updatedAt: string;
  detailsPath: string;
  attachedTo: {
    type: "project" | "dataset";
    id: string;
    name: string;
    path: string;
  };
  projectEvaluator: ProjectEvaluatorNode | null;
};

const columns: ColumnDef<TableRow>[] = [
  {
    id: "kind",
    header: "kind",
    size: 80,
    accessorFn: (row) => row.kind,
    cell: ({ row }) => <EvaluatorKindToken kind={row.original.kind} />,
  },
  {
    id: "name",
    header: "name",
    size: 220,
    accessorFn: (row) => row.name,
    cell: ({ row }) => (
      <Link to={row.original.detailsPath}>
        <Truncate maxWidth="100%">{row.original.name}</Truncate>
      </Link>
    ),
  },
  {
    id: "attachedTo",
    header: "attached to",
    size: 220,
    accessorFn: (row) => row.attachedTo.name,
    cell: ({ row }) => {
      const { type, name, path } = row.original.attachedTo;
      return type === "project" ? (
        <ProjectLink name={name} to={path} />
      ) : (
        <DatasetLink name={name} to={path} />
      );
    },
  },
  {
    id: "status",
    header: "status",
    size: 120,
    accessorFn: (row) => row.projectEvaluator?.runSummary.status ?? "",
    cell: ({ row }) =>
      row.original.projectEvaluator ? (
        <ProjectEvaluatorStatusCell
          projectEvaluator={row.original.projectEvaluator}
        />
      ) : (
        <DatasetEvaluatorStatusCell />
      ),
  },
  {
    id: "createdAt",
    header: "created",
    size: 180,
    accessorFn: (row) => row.createdAt,
    // ISO 8601 UTC timestamps sort chronologically as text.
    sortFn: "text",
    sortDescFirst: true,
    cell: TimestampCell,
  },
  {
    id: "updatedAt",
    header: "last updated",
    size: 180,
    accessorFn: (row) => row.updatedAt,
    sortFn: "text",
    sortDescFirst: true,
    cell: TimestampCell,
  },
];

/**
 * Every project evaluator and every dataset evaluator on the server, in one
 * list.
 */
export function AllEvaluatorsTable({
  filter,
  sorting,
  onSortingChange,
}: {
  filter: string;
  sorting: SortingState;
  onSortingChange: OnChangeFn<SortingState>;
}) {
  const navigate = useNavigate();
  const [fetchKey, setFetchKey] = useState(0);
  const refetch = () => setFetchKey((key) => key + 1);
  const [rowSelection, setRowSelection] = useState<RowSelectionState>({});
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const data = useLazyLoadQuery<AllEvaluatorsTableQuery>(
    graphql`
      query AllEvaluatorsTableQuery($first: Int!) {
        projectEvaluators(first: $first) {
          edges {
            node {
              id
              name
              createdAt
              updatedAt
              evaluationTarget
              filterCondition
              samplingRate
              evaluationDelaySeconds
              project {
                id
                name
              }
              evaluator {
                kind
                ... on CodeEvaluator {
                  sandboxConfig {
                    enabled
                    provider {
                      enabled
                    }
                  }
                }
              }
              runSummary {
                status
                allArrivalsDeclined
                lastRunAt
                queuedCount
                evaluatedCount
                failedCount
                clearedCount
                oldestWaitingOrRetryingAt
              }
            }
          }
        }
        datasetEvaluators(first: $first, sort: { col: createdAt, dir: desc }) {
          edges {
            node {
              id
              name
              createdAt
              updatedAt
              dataset {
                id
                name
              }
              evaluator {
                kind
              }
            }
          }
        }
      }
    `,
    { first: EVALUATORS_LIMIT },
    { fetchKey, fetchPolicy: "store-and-network" }
  );
  const projectRows: TableRow[] = data.projectEvaluators.edges.map(
    ({ node }) => {
      const projectPath = `/projects/${encodeURIComponent(node.project.id)}/evaluators`;
      return {
        id: node.id,
        name: node.name,
        kind: node.evaluator.kind,
        createdAt: node.createdAt,
        updatedAt: node.updatedAt,
        detailsPath: `${projectPath}/${encodeURIComponent(node.id)}`,
        attachedTo: {
          type: "project",
          id: node.project.id,
          name: node.project.name,
          path: projectPath,
        },
        projectEvaluator: node,
      };
    }
  );
  const datasetRows: TableRow[] = data.datasetEvaluators.edges.map(
    ({ node }) => ({
      id: node.id,
      name: node.name,
      kind: node.evaluator.kind,
      createdAt: node.createdAt,
      updatedAt: node.updatedAt,
      detailsPath: `/datasets/${node.dataset.id}/evaluators/${node.id}`,
      attachedTo: {
        type: "dataset",
        id: node.dataset.id,
        name: node.dataset.name,
        path: `/datasets/${node.dataset.id}`,
      },
      projectEvaluator: null,
    })
  );
  const trimmedFilter = filter.trim().toLowerCase();
  const rows = [...projectRows, ...datasetRows].filter(
    (row) =>
      trimmedFilter.length === 0 ||
      row.name.toLowerCase().includes(trimmedFilter) ||
      row.attachedTo.name.toLowerCase().includes(trimmedFilter)
  );
  // Only shown rows count, so a search that hides a selected row also keeps
  // it out of a delete.
  const selectedRows = rows.filter((row) => rowSelection[row.id]);
  const toEvaluatorToDelete = (row: TableRow) => ({
    id: row.id,
    name: row.name,
    kind: row.kind,
  });
  const { selectRow } = useShiftClickRowSelection<TableRow>({
    resetKey: data,
  });
  // Pinned to the right edge like the prompts table's actions column.
  const actionsColumn: ColumnDef<TableRow> = {
    id: ACTIONS_COLUMN_ID,
    header: "",
    size: 150,
    enableSorting: false,
    cell: ({ row }) =>
      row.original.attachedTo.type === "project" ? (
        <ProjectEvaluatorRowActions
          projectEvaluatorId={row.original.id}
          evaluatorKind={row.original.kind}
          evaluatorName={row.original.name}
          onEdit={() => navigate(`${row.original.detailsPath}/edit`)}
          onDuplicate={({ projectEvaluatorId, kind }) =>
            navigate(
              duplicateProjectEvaluatorPath({
                projectRootPath: `/projects/${encodeURIComponent(row.original.attachedTo.id)}`,
                projectEvaluatorId,
                kind,
              })
            )
          }
          onDeleted={refetch}
        />
      ) : (
        <DatasetEvaluatorRowActions
          datasetEvaluatorId={row.original.id}
          datasetId={row.original.attachedTo.id}
          evaluatorKind={row.original.kind}
          evaluatorName={row.original.name}
          onDeleted={refetch}
          onDuplicated={refetch}
        />
      ),
  };
  const table = useTable({
    features: appTableFeatures,
    data: rows,
    columns: [
      createRowSelectionColumn<TableRow>({ selectRow }),
      ...columns,
      actionsColumn,
    ],
    state: { sorting, rowSelection, columnPinning: COLUMN_PINNING },
    onSortingChange,
    enableRowSelection: true,
    onRowSelectionChange: setRowSelection,
    getRowId: (row) => row.id,
  });
  const tableRows = table.getRowModel().rows;
  return (
    <>
      <table
        css={selectableTableCSS}
        aria-label="Project and dataset evaluators"
      >
        <thead>
          {table.getHeaderGroups().map((headerGroup) => (
            <tr key={headerGroup.id}>
              {headerGroup.headers.map((header) => (
                <TableColumnHeader
                  key={header.id}
                  header={header}
                  style={
                    header.column.getIsPinned()
                      ? { ...getCommonPinningStyles(header.column), zIndex: 3 }
                      : undefined
                  }
                />
              ))}
            </tr>
          ))}
        </thead>
        {tableRows.length === 0 ? (
          <TableEmptyWrap>
            {trimmedFilter.length > 0 ? (
              <CompactEmptyState
                icon={<Icon svg={<Icons.Scale />} />}
                description="No evaluators"
                isFiltered
              />
            ) : (
              <EvaluatorsEmpty scope="all" />
            )}
          </TableEmptyWrap>
        ) : (
          <tbody>
            {tableRows.map((row) => (
              <tr
                key={row.id}
                onClick={() => navigate(row.original.detailsPath)}
              >
                {row.getVisibleCells().map((cell) => (
                  <td
                    key={cell.id}
                    style={{
                      ...getCommonPinningStyles(cell.column),
                      maxWidth: cell.column.getSize(),
                      overflow: "hidden",
                      whiteSpace: "nowrap",
                      userSelect:
                        cell.column.id === CHECKBOX_COLUMN_ID
                          ? "none"
                          : undefined,
                    }}
                  >
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        )}
      </table>
      {selectedRows.length > 0 ? (
        <>
          <EvaluatorSelectionToolbar
            selectedCount={selectedRows.length}
            onClearSelection={() => setRowSelection({})}
            onDelete={() => setIsDeleteDialogOpen(true)}
          />
          <DeleteAllEvaluatorsDialog
            projectEvaluators={selectedRows
              .filter((row) => row.attachedTo.type === "project")
              .map(toEvaluatorToDelete)}
            datasetEvaluators={selectedRows
              .filter((row) => row.attachedTo.type === "dataset")
              .map(toEvaluatorToDelete)}
            isOpen={isDeleteDialogOpen}
            onOpenChange={setIsDeleteDialogOpen}
            onDeleted={() => {
              setRowSelection({});
              refetch();
            }}
            onPartiallyDeleted={refetch}
          />
        </>
      ) : null}
    </>
  );
}
