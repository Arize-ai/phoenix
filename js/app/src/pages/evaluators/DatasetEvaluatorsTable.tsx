import { css } from "@emotion/react";
import type {
  ColumnOrderState,
  ColumnSizingState,
  ColumnVisibilityState,
  RowSelectionState,
  SortingState,
  Updater,
} from "@tanstack/react-table";
import { flexRender, useTable } from "@tanstack/react-table";
import {
  startTransition,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { graphql, readInlineData } from "react-relay";

import { Flex, Icon, Icons, Link, LinkButton, Text } from "@phoenix/components";
import {
  CompactEmptyState,
  EmptyState,
  EmptyStateGraphic,
} from "@phoenix/components/core/empty";
import { PythonSVG, TypeScriptSVG } from "@phoenix/components/core/icon/Icons";
import { LineClamp } from "@phoenix/components/core/utility/LineClamp";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import { DatasetLink } from "@phoenix/components/dataset/DatasetLink";
import { EvaluatorKindToken } from "@phoenix/components/evaluators/EvaluatorKindToken";
import { EvaluatorSelectionToolbar } from "@phoenix/components/evaluators/EvaluatorSelectionToolbar";
import { GenerativeProviderIcon } from "@phoenix/components/generative";
import { SandboxConfigLabel } from "@phoenix/components/sandbox/SandboxConfigLabel";
import { StopPropagation } from "@phoenix/components/StopPropagation";
import {
  ACTIONS_COLUMN_ID,
  CHECKBOX_COLUMN_ID,
  ColumnHeaderCell,
  ColumnOrderingProvider,
  createRowSelectionColumn,
  TextCell,
  useColumnOrder,
  useShiftClickRowSelection,
} from "@phoenix/components/table";
import {
  getCommonPinningStyles,
  selectableTableCSS,
} from "@phoenix/components/table/styles";
import { TableEmptyWrap } from "@phoenix/components/table/TableEmptyWrap";
import type { ColumnDef } from "@phoenix/components/table/tableFeatures";
import { appTableFeatures } from "@phoenix/components/table/tableFeatures";
import { TimestampCell } from "@phoenix/components/table/TimestampCell";
import { UserPicture } from "@phoenix/components/user/UserPicture";
import type { DatasetEvaluatorsPage_builtInEvaluators$data } from "@phoenix/pages/dataset/evaluators/__generated__/DatasetEvaluatorsPage_builtInEvaluators.graphql";
import type {
  DatasetEvaluatorFilter,
  DatasetEvaluatorSort,
} from "@phoenix/pages/dataset/evaluators/__generated__/DatasetEvaluatorsTableEvaluatorsQuery.graphql";
import { DatasetEvaluatorActionMenu } from "@phoenix/pages/dataset/evaluators/DatasetEvaluatorActionMenu";
import { DeleteDatasetEvaluatorDialog } from "@phoenix/pages/dataset/evaluators/DeleteDatasetEvaluatorDialog";
import type {
  DatasetEvaluatorsTable_row$key,
  EvaluatorKind,
} from "@phoenix/pages/evaluators/__generated__/DatasetEvaluatorsTable_row.graphql";
import { useDatasetEvaluatorsFilterContext } from "@phoenix/pages/evaluators/DatasetEvaluatorsFilterProvider";
import { DecisionCell } from "@phoenix/pages/evaluators/DecisionCell";
import { EvaluatorsEmpty } from "@phoenix/pages/evaluators/EvaluatorsEmpty";
import { PromptCell } from "@phoenix/pages/evaluators/PromptCell";
import type { TablePreferencesState } from "@phoenix/store/tablePreferencesStore";
import { isModelProvider } from "@phoenix/utils/generativeUtils";

export const convertEvaluatorSortToTanstackSort = (
  sort: DatasetEvaluatorSort | null | undefined
): SortingState => {
  if (!sort) return [];
  return [{ id: sort.col, desc: sort.dir === "desc" }];
};

const EVALUATOR_SORT_COLUMNS: DatasetEvaluatorSort["col"][] = [
  "name",
  "kind",
  "createdAt",
  "updatedAt",
];

export const convertTanstackSortToEvaluatorSort = (
  sorting: SortingState
): DatasetEvaluatorSort | null | undefined => {
  if (sorting.length === 0) return null;
  const col = sorting[0].id;
  if (
    EVALUATOR_SORT_COLUMNS.includes(
      col as (typeof EVALUATOR_SORT_COLUMNS)[number]
    )
  ) {
    return {
      col: col as DatasetEvaluatorSort["col"],
      dir: sorting[0].desc ? "desc" : "asc",
    };
  }
  // eslint-disable-next-line no-console
  console.error("Invalid sort column", col);
  return null;
};

const evaluatorItemButtonCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-50);
  height: 90px;
  padding: var(--global-dimension-size-200);
  border-radius: var(--global-rounding-small);
  border: 1px solid var(--global-border-color-default);
  background-color: transparent;
  cursor: pointer;
  text-align: left;
  transition: background-color 0.2s ease;
  &:hover {
    background-color: var(--global-color-gray-200);
  }
`;

const evaluatorColumnCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-125);
  flex: 1;
`;

const DatasetEvaluatorsEmpty = ({
  builtInEvaluators,
  onSelectLLMEvaluatorTemplate,
  onSelectCodeEvaluator,
  hasActiveFilter,
}: {
  builtInEvaluators?: DatasetEvaluatorsPage_builtInEvaluators$data;
  onSelectLLMEvaluatorTemplate?: (templateName: string) => void;
  onSelectCodeEvaluator?: (evaluatorId: string) => void;
  hasActiveFilter: boolean;
}) => {
  if (hasActiveFilter) {
    return (
      <TableEmptyWrap>
        <CompactEmptyState
          icon={<Icon svg={<Icons.Scale />} />}
          description="No dataset evaluators"
          isFiltered
        />
      </TableEmptyWrap>
    );
  }
  if (!builtInEvaluators) {
    return (
      <TableEmptyWrap>
        <EvaluatorsEmpty scope="dataset" />
      </TableEmptyWrap>
    );
  }
  const codeEvaluators = builtInEvaluators.builtInEvaluators;
  const llmEvaluatorTemplates =
    builtInEvaluators.classificationEvaluatorConfigs;

  // Otherwise, show the template selection grid
  return (
    <TableEmptyWrap>
      <Flex
        direction="column"
        alignItems="center"
        justifyContent="center"
        gap="size-300"
        maxWidth="700px"
        margin="var(--global-dimension-size-300) auto"
      >
        <EmptyState
          graphic={<EmptyStateGraphic variant="evaluator" />}
          description="No evaluators added to this dataset"
        />
        <Flex direction="row" gap="size-125">
          {/* LLM Evaluator Templates */}
          <div css={evaluatorColumnCSS}>
            {llmEvaluatorTemplates.map((template) => (
              <button
                key={template.name}
                css={evaluatorItemButtonCSS}
                onClick={() => {
                  onSelectLLMEvaluatorTemplate?.(template.name);
                }}
              >
                <Text size="S" weight="heavy">
                  {template.name}
                </Text>
                <LineClamp lines={2}>
                  <Text size="XS" color="text-700">
                    {template.description}
                  </Text>
                </LineClamp>
              </button>
            ))}
          </div>
          {/* Code Evaluators */}
          <div css={evaluatorColumnCSS}>
            {codeEvaluators.map((evaluator) => (
              <button
                key={evaluator.id}
                css={evaluatorItemButtonCSS}
                onClick={() => {
                  onSelectCodeEvaluator?.(evaluator.id);
                }}
              >
                <Text size="S" weight="heavy">
                  {evaluator.name}
                </Text>
                <LineClamp lines={2}>
                  <Text size="XS" color="text-700">
                    {evaluator.description}
                  </Text>
                </LineClamp>
              </button>
            ))}
          </div>
        </Flex>
      </Flex>
    </TableEmptyWrap>
  );
};

const readRow = (row: DatasetEvaluatorsTable_row$key) => {
  return readInlineData(
    graphql`
      fragment DatasetEvaluatorsTable_row on DatasetEvaluator @inline {
        id
        name
        description
        updatedAt
        user {
          username
          profilePictureUrl
        }
        dataset {
          id
          name
        }
        evaluator {
          id
          name
          kind
          createdAt
          updatedAt
          ... on LLMEvaluator {
            prompt {
              id
              name
            }
            promptVersionTag {
              name
            }
            promptVersion {
              modelName
              modelProvider
            }
          }
          ... on DecisionEvaluator {
            decisionVersionTag {
              name
            }
            decisionVersion {
              id
              decisionId
              decision {
                name
              }
              modelName
              modelProvider
            }
          }
          ... on CodeEvaluator {
            language
            sandboxConfig {
              id
              name
              provider {
                backendType
              }
            }
          }
        }
      }
    `,
    row
  );
};

export type TableRow = ReturnType<typeof readRow>;

/**
 * The selectable columns of {@link DatasetEvaluatorsTable} across datasets,
 * in their natural order. The selection checkbox and the actions column are
 * left out: they stay pinned to the table's edges.
 */
export const DATASET_EVALUATORS_COLUMNS = [
  { id: "kind", label: "kind" },
  { id: "name", label: "name", isVisibilityToggleDisabled: true },
  { id: "dataset", label: "dataset" },
  { id: "description", label: "description" },
  { id: "language", label: "language" },
  { id: "sandbox", label: "sandbox" },
  { id: "prompt", label: "prompt / decision" },
  { id: "model", label: "model" },
  { id: "user", label: "last modified by" },
  { id: "updatedAt", label: "last updated" },
];

// Module-level so they keep their identity across renders: tanstack's v9
// store compares state slices by reference.
const COLUMN_PINNING = {
  start: [CHECKBOX_COLUMN_ID],
  end: [ACTIONS_COLUMN_ID],
};
const NON_ORDERABLE_COLUMN_IDS = [CHECKBOX_COLUMN_ID, ACTIONS_COLUMN_ID];
const DEFAULT_COLUMN_VISIBILITY: ColumnVisibilityState = {};
const DEFAULT_COLUMN_ORDER: ColumnOrderState = [];

// TODO: support opening a decision evaluator as a playground evaluator task.
const canOpenInPlayground = (kind: EvaluatorKind) =>
  kind !== "BUILTIN" && kind !== "DECISION";

const datasetColumn: ColumnDef<TableRow> = {
  id: "dataset",
  header: "dataset",
  accessorFn: (row) => row.dataset.name,
  size: 180,
  enableSorting: false,
  cell: ({ row }) => (
    <DatasetLink
      name={row.original.dataset.name}
      to={`/datasets/${row.original.dataset.id}`}
    />
  ),
};

type DatasetEvaluatorsTableProps = {
  /**
   * Relay fragment references for the evaluator rows to display in the table.
   *
   * To obtain row references, spread the EvaluatorsTable_row fragment into an Evaluators connection,
   * pass the resulting edges into this prop.
   */
  rowReferences: DatasetEvaluatorsTable_row$key[];
  /**
   * Built-in evaluators to offer in the empty state. Without them the empty
   * state points to the datasets page instead.
   */
  builtInEvaluators?: DatasetEvaluatorsPage_builtInEvaluators$data;
  isLoadingNext: boolean;
  hasNext: boolean;
  loadNext: (variables: {
    sort?: DatasetEvaluatorSort | null;
    filter?: DatasetEvaluatorFilter | null;
  }) => void;
  refetch: (variables: {
    sort?: DatasetEvaluatorSort | null;
    filter?: DatasetEvaluatorFilter | null;
  }) => void;
  onRowClick?: (row: TableRow) => void;
  /**
   * The dataset every row belongs to. Without it, rows may come from any
   * dataset: a dataset column shows each row's dataset and rows have no
   * edit or delete menu.
   */
  datasetId?: string;
  /**
   * If provided, these connections will be updated when rows are edited or deleted.
   */
  updateConnectionIds?: string[];
  /**
   * Callback for when an LLM evaluator template is selected from the empty state.
   */
  onSelectLLMEvaluatorTemplate?: (templateName: string) => void;
  /**
   * Callback for when a code evaluator is selected from the empty state.
   */
  onSelectCodeEvaluator?: (evaluatorId: string) => void;
  /**
   * Persisted column visibility, order and sizes. Without them columns can't
   * be hidden or reordered, and resizing lasts until the table unmounts.
   */
  tablePreferences?: TablePreferencesState;
};

export const DatasetEvaluatorsTable = ({
  rowReferences,
  builtInEvaluators,
  isLoadingNext,
  hasNext,
  loadNext,
  refetch,
  onRowClick,
  datasetId,
  updateConnectionIds,
  onSelectLLMEvaluatorTemplate,
  onSelectCodeEvaluator,
  tablePreferences,
}: DatasetEvaluatorsTableProps) => {
  const { sort, setSort, filter } = useDatasetEvaluatorsFilterContext();
  const tableContainerRef = useRef<HTMLDivElement>(null);
  const sorting = useMemo(
    () => convertEvaluatorSortToTanstackSort(sort),
    [sort]
  );
  const setSorting = useCallback(
    (sorting: Updater<SortingState>) => {
      if (typeof sorting === "function") {
        setSort((prevSort) =>
          convertTanstackSortToEvaluatorSort(
            sorting(convertEvaluatorSortToTanstackSort(prevSort))
          )
        );
      } else {
        setSort(convertTanstackSortToEvaluatorSort(sorting));
      }
    },
    [setSort]
  );
  const [localColumnSizing, setLocalColumnSizing] = useState<ColumnSizingState>(
    {}
  );
  const columnSizing = tablePreferences?.columnSizing ?? localColumnSizing;
  const setColumnSizing =
    tablePreferences?.setColumnSizing ?? setLocalColumnSizing;
  const columnVisibility =
    tablePreferences?.columnVisibility ?? DEFAULT_COLUMN_VISIBILITY;
  const [rowSelection, setRowSelection] = useState<RowSelectionState>({});
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const tableData = useMemo(() => {
    return rowReferences.map(readRow);
  }, [rowReferences]);
  // Only loaded rows count, so a refetch that drops a selected row also drops
  // it from what a delete would remove.
  const selectedEvaluators = tableData
    .filter((row) => rowSelection[row.id])
    .map((row) => ({ id: row.id, name: row.name, kind: row.evaluator.kind }));
  const { selectRow } = useShiftClickRowSelection<TableRow>({
    resetKey: tableData,
  });
  // Across datasets the column holds only Playground buttons, so it is left
  // out when no loaded row has one.
  const hasActionsColumn =
    datasetId != null ||
    tableData.some((row) => canOpenInPlayground(row.evaluator.kind));
  const columns = useMemo(() => {
    const cols: ColumnDef<TableRow>[] = [
      createRowSelectionColumn<TableRow>({ selectRow }),
      {
        header: "kind",
        accessorKey: "kind", // special case for sorting that's handled by the backend
        accessorFn: (row) => row.evaluator.kind,
        size: 80,
        cell: ({ getValue }) => (
          <EvaluatorKindToken kind={getValue() as EvaluatorKind} />
        ),
      },
      {
        header: "name",
        accessorKey: "name",
        size: 200,
        cell: ({ getValue, row }) => {
          return (
            <Link
              to={`/datasets/${row.original.dataset.id}/evaluators/${row.original.id}`}
            >
              <Truncate maxWidth="100%">{getValue() as string}</Truncate>
            </Link>
          );
        },
      },
      ...(datasetId ? [] : [datasetColumn]),
      {
        header: "description",
        accessorKey: "description",
        cell: TextCell,
        enableSorting: false,
        size: 320,
      },
      {
        header: "language",
        accessorKey: "language",
        size: 110,
        enableSorting: false,
        cell: ({ row }) => {
          const language = row.original.evaluator.language;
          if (!language) {
            return <Text color="text-700">—</Text>;
          }
          return (
            <Flex direction="row" gap="size-100" alignItems="center">
              {language === "PYTHON" ? <PythonSVG /> : <TypeScriptSVG />}
              <Text>{language === "PYTHON" ? "Python" : "TypeScript"}</Text>
            </Flex>
          );
        },
      },
      {
        header: "sandbox",
        accessorKey: "sandbox",
        size: 180,
        enableSorting: false,
        cell: ({ row }) => {
          const sandboxConfig = row.original.evaluator.sandboxConfig;
          if (!sandboxConfig) {
            return <Text color="text-700">—</Text>;
          }
          return (
            <SandboxConfigLabel
              sandboxConfigId={sandboxConfig.id}
              name={sandboxConfig.name}
              backendType={sandboxConfig.provider.backendType}
            />
          );
        },
      },
      {
        // Holds the LLM evaluator's prompt or the decision evaluator's decision.
        header: "prompt / decision",
        accessorKey: "prompt",
        size: 180,
        enableSorting: false,
        cell: ({ row }) => (
          <>
            <PromptCell
              prompt={row.original.evaluator.prompt}
              promptVersionTag={row.original.evaluator.promptVersionTag?.name}
              wrapWidth={200}
            />
            <DecisionCell
              decisionVersion={row.original.evaluator.decisionVersion}
              decisionVersionTag={
                row.original.evaluator.decisionVersionTag?.name
              }
              wrapWidth={200}
            />
          </>
        ),
      },
      {
        header: "model",
        accessorKey: "model",
        size: 180,
        enableSorting: false,
        cell: ({ row }) => {
          const promptVersion =
            row.original.evaluator.promptVersion ??
            row.original.evaluator.decisionVersion;
          if (!promptVersion) {
            return <Text color="text-700">—</Text>;
          }
          const { modelName, modelProvider } = promptVersion;
          const providerIsValid = isModelProvider(modelProvider);
          return (
            <Flex direction="row" gap="size-100" alignItems="center">
              {providerIsValid && (
                <GenerativeProviderIcon provider={modelProvider} height={16} />
              )}
              <Text minWidth={0}>
                <Truncate>{modelName}</Truncate>
              </Text>
            </Flex>
          );
        },
      },
      {
        header: "last modified by",
        accessorKey: "user",
        size: 160,
        enableSorting: false,
        cell: ({ row }) => {
          const user = row.original.user;
          if (!user) {
            return <Text color="text-700">—</Text>;
          }
          return (
            <Flex direction="row" gap="size-100" alignItems="center">
              <UserPicture
                name={user.username ?? undefined}
                profilePictureUrl={user.profilePictureUrl}
                size={20}
              />
              <Text>{user.username ?? "system"}</Text>
            </Flex>
          );
        },
      },
      {
        header: "last updated",
        accessorKey: "updatedAt",
        size: 160,
        cell: TimestampCell,
      },
    ];
    if (!hasActionsColumn) {
      return cols;
    }
    // Pinned to the right edge like the prompts table's actions column.
    cols.push({
      header: "",
      id: ACTIONS_COLUMN_ID,
      size: datasetId ? 150 : 130,
      enableSorting: false,
      cell: ({ row }) => (
        <Flex direction="row" gap="size-100" justifyContent="end" width="100%">
          {canOpenInPlayground(row.original.evaluator.kind) ? (
            <StopPropagation>
              <LinkButton
                leadingVisual={<Icon svg={<Icons.PlayCircle />} />}
                size="S"
                aria-label="Open in playground"
                to={`/playground?${new URLSearchParams({
                  datasetId: row.original.dataset.id,
                  datasetEvaluator0: row.original.id,
                })}`}
              >
                Playground
              </LinkButton>
            </StopPropagation>
          ) : null}
          {datasetId ? (
            <DatasetEvaluatorActionMenu
              datasetEvaluatorId={row.original.id}
              datasetId={datasetId}
              evaluatorKind={row.original.evaluator.kind}
              evaluatorName={row.original.name}
              updateConnectionIds={updateConnectionIds}
            />
          ) : null}
        </Flex>
      ),
    });
    return cols;
  }, [datasetId, hasActionsColumn, selectRow, updateConnectionIds]);

  const {
    leafColumnOrder,
    visibleColumnOrder,
    onVisibleColumnOrderChange,
    getColumnOrderIndex,
  } = useColumnOrder({
    columns,
    columnOrder: tablePreferences?.columnOrder ?? DEFAULT_COLUMN_ORDER,
    onColumnOrderChange: (columnOrder) =>
      tablePreferences?.setColumnOrder(columnOrder),
    columnVisibility,
    nonOrderableColumnIds: NON_ORDERABLE_COLUMN_IDS,
  });

  const table = useTable({
    features: appTableFeatures,
    columns,
    data: tableData,
    state: {
      sorting,
      columnSizing,
      columnVisibility,
      columnOrder: leafColumnOrder,
      columnPinning: COLUMN_PINNING,
      rowSelection,
    },
    columnResizeMode: "onChange",
    enableRowSelection: true,
    onSortingChange: setSorting,
    onColumnSizingChange: setColumnSizing,
    onColumnVisibilityChange: tablePreferences?.setColumnVisibility,
    onRowSelectionChange: setRowSelection,
    getRowId: (row) => row.id,
  });

  /**
   * Calculate all column sizes at once at the root table level
   * and pass them down as CSS variables to the <table> element.
   * This avoids calling `column.getSize()` on every render for every cell.
   * @see https://tanstack.com/table/latest/docs/framework/react/examples/column-resizing-performant
   */
  const columnSizeVars: { [key: string]: number } = {};
  for (const header of table.getFlatHeaders()) {
    columnSizeVars[`--header-${header.id}-size`] = header.getSize();
    columnSizeVars[`--col-${header.column.id}-size`] = header.column.getSize();
  }

  const fetchMoreOnBottomReached = (
    containerRefElement?: HTMLDivElement | null
  ) => {
    if (containerRefElement) {
      const { scrollHeight, scrollTop, clientHeight } = containerRefElement;
      //once the user has scrolled within 300px of the bottom of the table, fetch more data if there is any
      if (
        scrollHeight - scrollTop - clientHeight < 300 &&
        !isLoadingNext &&
        hasNext
      ) {
        loadNext({
          sort: sort,
          filter: filter ? { col: "name", value: filter } : null,
        });
      }
    }
  };
  // Refetch the data when the filter or sort changes
  useEffect(() => {
    startTransition(() => {
      refetch({
        sort: sort,
        filter: filter
          ? {
              col: "name",
              value: filter,
            }
          : null,
      });
    });
  }, [sort, filter, refetch]);

  const rows = table.getRowModel().rows;
  const isEmpty = rows.length === 0;

  return (
    <div
      css={css`
        flex: 1 1 auto;
        overflow: auto;
      `}
      onScroll={(e) => fetchMoreOnBottomReached(e.target as HTMLDivElement)}
      ref={tableContainerRef}
    >
      <ColumnOrderingProvider
        columnOrder={visibleColumnOrder}
        onColumnOrderChange={onVisibleColumnOrderChange}
      >
        <table
          css={selectableTableCSS}
          style={{
            ...columnSizeVars,
            width: table.getTotalSize(),
            minWidth: "100%",
          }}
        >
          <thead>
            {table.getHeaderGroups().map((headerGroup) => (
              <tr key={headerGroup.id}>
                {headerGroup.headers.map((header) => {
                  const sortDir = header.column.getIsSorted();
                  const toggleSorting = header.column.getToggleSortingHandler();
                  return (
                    <ColumnHeaderCell
                      key={header.id}
                      colSpan={header.colSpan}
                      columnId={header.column.id}
                      index={
                        tablePreferences
                          ? getColumnOrderIndex(header.column.id)
                          : -1
                      }
                      label={
                        typeof header.column.columnDef.header === "string"
                          ? header.column.columnDef.header
                          : undefined
                      }
                      // `tableCSS` reads the attribute to align the sort control with it
                      align={header.column.columnDef.meta?.textAlign}
                      aria-sort={
                        sortDir === "asc"
                          ? "ascending"
                          : sortDir === "desc"
                            ? "descending"
                            : header.column.getCanSort()
                              ? "none"
                              : undefined
                      }
                      style={{
                        width: `calc(var(--header-${header.id}-size) * 1px)`,
                        ...getCommonPinningStyles(header.column),
                      }}
                    >
                      {header.isPlaceholder ? null : (
                        <>
                          {header.column.getCanSort() ? (
                            <div
                              className="sort"
                              role="button"
                              tabIndex={0}
                              onClick={toggleSorting}
                              onKeyDown={(event) => {
                                // a div carrying a click handler is not a button; give it
                                // the keys one would have so the table can be sorted
                                // without a mouse
                                if (
                                  event.key === "Enter" ||
                                  event.key === " "
                                ) {
                                  event.preventDefault();
                                  toggleSorting?.(event);
                                }
                              }}
                            >
                              {flexRender(
                                header.column.columnDef.header,
                                header.getContext()
                              )}
                              {sortDir ? (
                                <Icon
                                  className="sort-icon"
                                  svg={
                                    sortDir === "asc" ? (
                                      <Icons.CaretUpFilled />
                                    ) : (
                                      <Icons.CaretDownFilled />
                                    )
                                  }
                                />
                              ) : null}
                            </div>
                          ) : (
                            flexRender(
                              header.column.columnDef.header,
                              header.getContext()
                            )
                          )}
                          {header.column.getCanResize() ? (
                            <div
                              onMouseDown={header.getResizeHandler()}
                              onTouchStart={header.getResizeHandler()}
                              className={`resizer ${
                                header.column.getIsResizing()
                                  ? "isResizing"
                                  : ""
                              }`}
                            />
                          ) : null}
                        </>
                      )}
                    </ColumnHeaderCell>
                  );
                })}
              </tr>
            ))}
          </thead>
          {isEmpty ? (
            <DatasetEvaluatorsEmpty
              builtInEvaluators={builtInEvaluators}
              onSelectLLMEvaluatorTemplate={onSelectLLMEvaluatorTemplate}
              onSelectCodeEvaluator={onSelectCodeEvaluator}
              hasActiveFilter={!!filter}
            />
          ) : (
            <tbody>
              {rows.map((row) => {
                return (
                  <tr
                    key={row.id}
                    onClick={() => {
                      onRowClick?.(row.original);
                    }}
                  >
                    {row.getVisibleCells().map((cell) => {
                      const colSizeVar = `--col-${cell.column.id}-size`;
                      return (
                        <td
                          key={cell.id}
                          style={{
                            ...getCommonPinningStyles(cell.column),
                            width: `calc(var(${colSizeVar}) * 1px)`,
                            maxWidth: `calc(var(${colSizeVar}) * 1px)`,
                            overflow: "hidden",
                            textOverflow: "ellipsis",
                            whiteSpace: "nowrap",
                          }}
                        >
                          {flexRender(
                            cell.column.columnDef.cell,
                            cell.getContext()
                          )}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          )}
        </table>
      </ColumnOrderingProvider>
      {selectedEvaluators.length > 0 ? (
        <>
          <EvaluatorSelectionToolbar
            selectedCount={selectedEvaluators.length}
            onClearSelection={() => setRowSelection({})}
            onDelete={() => setIsDeleteDialogOpen(true)}
          />
          <DeleteDatasetEvaluatorDialog
            datasetEvaluators={selectedEvaluators}
            datasetId={datasetId}
            isOpen={isDeleteDialogOpen}
            onOpenChange={setIsDeleteDialogOpen}
            onDeleted={() => setRowSelection({})}
            updateConnectionIds={updateConnectionIds}
          />
        </>
      ) : null}
    </div>
  );
};
