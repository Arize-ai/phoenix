import type { PropsWithChildren } from "react";
import {
  createContext,
  useCallback,
  useContext,
  useRef,
  useState,
} from "react";
import invariant from "tiny-invariant";

import type {
  DatasetEvaluatorFilter,
  DatasetEvaluatorSort,
} from "@phoenix/pages/dataset/evaluators/__generated__/DatasetEvaluatorsTableEvaluatorsQuery.graphql";

/**
 * The variables of a dataset evaluators list query.
 */
type DatasetEvaluatorsRefetchVariables = {
  sort: DatasetEvaluatorSort | null | undefined;
  filter: DatasetEvaluatorFilter | null;
};

export type DatasetEvaluatorsFilterContext = {
  filter: string;
  setFilter: (filter: string) => void;
  sort: DatasetEvaluatorSort | null | undefined;
  setSort: (sort: DatasetEvaluatorSort | null | undefined) => void;
  /**
   * The list query variables for the latest sort and search text set. A
   * refetch runs in a transition that commits only once its rows load, so
   * until then `sort` and `filter` still hold the previous values.
   */
  getRefetchVariables: () => DatasetEvaluatorsRefetchVariables;
};

export const datasetEvaluatorsFilterContext =
  createContext<DatasetEvaluatorsFilterContext | null>(null);

/**
 * The `filter` argument of a dataset evaluators query for the search text.
 */
export const getDatasetEvaluatorFilter = (
  filter: string
): DatasetEvaluatorFilter | null =>
  filter ? { col: "name", value: filter } : null;

export const DatasetEvaluatorsFilterProvider = ({
  children,
}: PropsWithChildren) => {
  const [filter, setFilterState] = useState("");
  const [sort, setSortState] = useState<
    DatasetEvaluatorSort | null | undefined
  >(undefined);
  const latestFilterRef = useRef("");
  const latestSortRef = useRef<DatasetEvaluatorSort | null | undefined>(
    undefined
  );
  const setFilter = useCallback((nextFilter: string) => {
    latestFilterRef.current = nextFilter;
    setFilterState(nextFilter);
  }, []);
  const setSort = useCallback(
    (nextSort: DatasetEvaluatorSort | null | undefined) => {
      latestSortRef.current = nextSort;
      setSortState(nextSort);
    },
    []
  );
  const getRefetchVariables = useCallback(
    () => ({
      sort: latestSortRef.current,
      filter: getDatasetEvaluatorFilter(latestFilterRef.current),
    }),
    []
  );
  return (
    <datasetEvaluatorsFilterContext.Provider
      value={{
        filter,
        setFilter,
        sort,
        setSort,
        getRefetchVariables,
      }}
    >
      {children}
    </datasetEvaluatorsFilterContext.Provider>
  );
};

export const useDatasetEvaluatorsFilterContext = () => {
  const context = useContext(datasetEvaluatorsFilterContext);
  invariant(
    context,
    "useDatasetEvaluatorsFilterContext must be used within DatasetEvaluatorsFilterProvider"
  );
  return context;
};
