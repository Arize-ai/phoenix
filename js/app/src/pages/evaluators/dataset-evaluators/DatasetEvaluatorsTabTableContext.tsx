import { EVALUATORS_PAGE_DATASET_EVALUATORS_TABLE_STORAGE_KEY } from "@phoenix/constants/storageConstants";
import { createTablePreferencesContext } from "@phoenix/contexts/createTablePreferencesContext";

export const {
  Provider: DatasetEvaluatorsTabTableProvider,
  useTablePreferences: useDatasetEvaluatorsTabTableContext,
} = createTablePreferencesContext({
  name: "datasetEvaluatorsTabTableStore",
  storageKey: EVALUATORS_PAGE_DATASET_EVALUATORS_TABLE_STORAGE_KEY,
});
