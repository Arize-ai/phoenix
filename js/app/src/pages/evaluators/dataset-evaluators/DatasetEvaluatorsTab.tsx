import { Suspense } from "react";
import { useLoaderData } from "react-router";
import invariant from "tiny-invariant";

import { Flex } from "@phoenix/components";
import { TableSkeleton } from "@phoenix/components/table";
import { useOwnedPreloadedQuery } from "@phoenix/hooks";
import type { datasetEvaluatorsTabLoaderQuery } from "@phoenix/pages/evaluators/dataset-evaluators/__generated__/datasetEvaluatorsTabLoaderQuery.graphql";
import type { DatasetEvaluatorsTabLoaderType } from "@phoenix/pages/evaluators/dataset-evaluators/datasetEvaluatorsTabLoader";
import { datasetEvaluatorsTabLoaderGql } from "@phoenix/pages/evaluators/dataset-evaluators/datasetEvaluatorsTabLoader";
import {
  DatasetEvaluatorsTabColumnSelector,
  DatasetEvaluatorsTabTable,
} from "@phoenix/pages/evaluators/dataset-evaluators/DatasetEvaluatorsTabTable";
import { DatasetEvaluatorsTabTableProvider } from "@phoenix/pages/evaluators/dataset-evaluators/DatasetEvaluatorsTabTableContext";
import { DatasetEvaluatorsFilterBar } from "@phoenix/pages/evaluators/DatasetEvaluatorsFilterBar";
import { DatasetEvaluatorsFilterProvider } from "@phoenix/pages/evaluators/DatasetEvaluatorsFilterProvider";
import { SearchBarSkeleton } from "@phoenix/pages/evaluators/SearchBarSkeleton";

/**
 * The Evaluators page's Dataset evaluators tab: every evaluator attached to a
 * dataset, across datasets.
 */
export function DatasetEvaluatorsTab() {
  const loaderData = useLoaderData<DatasetEvaluatorsTabLoaderType>();
  invariant(loaderData, "loaderData is required");
  const query = useOwnedPreloadedQuery<datasetEvaluatorsTabLoaderQuery>({
    query: datasetEvaluatorsTabLoaderGql,
    queryRef: loaderData,
  });
  return (
    <DatasetEvaluatorsFilterProvider>
      <DatasetEvaluatorsTabTableProvider>
        <Flex direction="column" height="100%">
          <DatasetEvaluatorsFilterBar
            padding="size-100"
            placeholder="Search evaluators or datasets"
            extraActions={<DatasetEvaluatorsTabColumnSelector />}
          />
          <Suspense fallback={<TableSkeleton rowCount="fill" />}>
            <DatasetEvaluatorsTabTable query={query} />
          </Suspense>
        </Flex>
      </DatasetEvaluatorsTabTableProvider>
    </DatasetEvaluatorsFilterProvider>
  );
}

/**
 * The tab while the page loads, laid out as the loaded tab is: the search
 * bar with the column picker over the table.
 */
export function DatasetEvaluatorsTabSkeleton() {
  return (
    <Flex direction="column" height="100%">
      <SearchBarSkeleton
        hasDivider
        trailingControlWidths={["calc(14 * var(--global-dimension-size-100))"]}
      />
      <TableSkeleton rowCount="fill" />
    </Flex>
  );
}
