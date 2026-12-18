import { startTransition, useCallback } from "react";
import { usePaginationFragment } from "react-relay";
import { useNavigate } from "react-router";
import { graphql } from "relay-runtime";

import { Flex } from "@phoenix/components";
import { ColumnSelector, orderColumns } from "@phoenix/components/table";
import type { DatasetEvaluatorsTabTable_datasetEvaluators$key } from "@phoenix/pages/evaluators/dataset-evaluators/__generated__/DatasetEvaluatorsTabTable_datasetEvaluators.graphql";
import { useDatasetEvaluatorsTabTableContext } from "@phoenix/pages/evaluators/dataset-evaluators/DatasetEvaluatorsTabTableContext";
import { DatasetEvaluatorsFilterBar } from "@phoenix/pages/evaluators/DatasetEvaluatorsFilterBar";
import { useDatasetEvaluatorsFilterContext } from "@phoenix/pages/evaluators/DatasetEvaluatorsFilterProvider";
import {
  DATASET_EVALUATORS_COLUMNS,
  DatasetEvaluatorsTable,
} from "@phoenix/pages/evaluators/DatasetEvaluatorsTable";

const PAGE_SIZE = 100;

/**
 * Shows, hides and reorders the columns of {@link DatasetEvaluatorsTabTable}.
 */
export function DatasetEvaluatorsTabColumnSelector() {
  const columnVisibility = useDatasetEvaluatorsTabTableContext(
    (state) => state.columnVisibility
  );
  const setColumnVisibility = useDatasetEvaluatorsTabTableContext(
    (state) => state.setColumnVisibility
  );
  const columnOrder = useDatasetEvaluatorsTabTableContext(
    (state) => state.columnOrder
  );
  const setColumnOrder = useDatasetEvaluatorsTabTableContext(
    (state) => state.setColumnOrder
  );
  const orderedColumns = orderColumns({
    columns: DATASET_EVALUATORS_COLUMNS,
    columnOrder,
  });
  return (
    <ColumnSelector
      columns={orderedColumns}
      columnVisibility={columnVisibility}
      onColumnVisibilityChange={setColumnVisibility}
      onColumnOrderChange={setColumnOrder}
    />
  );
}

/**
 * Every dataset evaluator on the server, across datasets, under a search bar
 * that filters them.
 */
export function DatasetEvaluatorsTabTable({
  query,
}: {
  query: DatasetEvaluatorsTabTable_datasetEvaluators$key;
}) {
  const navigate = useNavigate();
  const tablePreferences = useDatasetEvaluatorsTabTableContext(
    (state) => state
  );
  const { getRefetchVariables } = useDatasetEvaluatorsFilterContext();
  const {
    data,
    hasNext,
    isLoadingNext,
    loadNext: _loadNext,
    refetch: _refetch,
  } = usePaginationFragment(
    graphql`
      fragment DatasetEvaluatorsTabTable_datasetEvaluators on Query
      @refetchable(queryName: "DatasetEvaluatorsTabTableQuery")
      @argumentDefinitions(
        after: { type: "String", defaultValue: null }
        first: { type: "Int", defaultValue: 100 }
        sort: { type: "DatasetEvaluatorSort", defaultValue: null }
        filter: { type: "DatasetEvaluatorFilter", defaultValue: null }
      ) {
        datasetEvaluators(
          first: $first
          after: $after
          sort: $sort
          filter: $filter
        ) @connection(key: "DatasetEvaluatorsTabTable_datasetEvaluators") {
          __id
          edges {
            node {
              ...DatasetEvaluatorsTable_row
            }
          }
        }
      }
    `,
    query
  );
  const connectionId = data.datasetEvaluators.__id;
  const connectionIds = [connectionId];
  const loadNext = (
    args: NonNullable<
      Parameters<typeof _loadNext>[1]
    >["UNSTABLE_extraVariables"]
  ) => {
    _loadNext(PAGE_SIZE, { UNSTABLE_extraVariables: args });
  };
  const refetch = useCallback(
    (args: NonNullable<Parameters<typeof _refetch>[0]>) => {
      _refetch(args, { fetchPolicy: "store-and-network" });
    },
    [_refetch]
  );
  const refetchForSearch = useCallback(() => {
    startTransition(() => {
      refetch(getRefetchVariables());
    });
  }, [refetch, getRefetchVariables]);
  return (
    <Flex direction="column" height="100%">
      <DatasetEvaluatorsFilterBar
        padding="size-100"
        placeholder="Search evaluators or datasets"
        extraActions={<DatasetEvaluatorsTabColumnSelector />}
        onFilterChange={refetchForSearch}
      />
      <DatasetEvaluatorsTable
        rowReferences={data.datasetEvaluators.edges.map((edge) => edge.node)}
        isLoadingNext={isLoadingNext}
        hasNext={hasNext}
        loadNext={loadNext}
        refetch={refetch}
        updateConnectionIds={connectionIds}
        tablePreferences={tablePreferences}
        onRowClick={(row) => {
          navigate(`/datasets/${row.dataset.id}/evaluators/${row.id}`);
        }}
      />
    </Flex>
  );
}
