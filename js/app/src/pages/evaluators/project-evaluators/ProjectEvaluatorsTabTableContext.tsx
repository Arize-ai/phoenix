import { EVALUATORS_PAGE_PROJECT_EVALUATORS_TABLE_STORAGE_KEY } from "@phoenix/constants/storageConstants";
import { createTablePreferencesContext } from "@phoenix/contexts/createTablePreferencesContext";

export const {
  Provider: ProjectEvaluatorsTabTableProvider,
  useTablePreferences: useProjectEvaluatorsTabTableContext,
} = createTablePreferencesContext({
  name: "projectEvaluatorsTabTableStore",
  storageKey: EVALUATORS_PAGE_PROJECT_EVALUATORS_TABLE_STORAGE_KEY,
});
