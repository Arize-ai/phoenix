import { useCallback } from "react";

import {
  DSLFilterConditionField,
  useDSLFilterConditionHistory,
} from "@phoenix/components/filter";

import {
  experimentFilterCompletions,
  experimentFilterSnippets,
} from "./experimentFilterDSL";
import { validateExperimentFilterCondition } from "./experimentFilterValidation";

/**
 * A filter expression field for a dataset's experiments, such as
 * `metadata["model"] == "gpt-5" and repetitions > 1`.
 */
export function ExperimentFilterConditionField({
  datasetId,
  value,
  isUserDraft,
  onChange,
  onValidCondition,
  onValidationFailed,
}: {
  datasetId: string;
  value: string;
  isUserDraft: boolean;
  onChange: (condition: string) => void;
  onValidCondition: (condition: string) => void;
  onValidationFailed: () => void;
}) {
  const validateCondition = useCallback(
    (condition: string) =>
      validateExperimentFilterCondition({ condition, datasetId }),
    [datasetId]
  );

  const {
    completionSource: recentSearchesCompletionSource,
    recordValidCondition,
  } = useDSLFilterConditionHistory({
    historyKey: `experiment-filter-${datasetId}`,
  });

  const completionSources = [recentSearchesCompletionSource];

  return (
    <DSLFilterConditionField
      aria-label="Filter experiments"
      value={value}
      onChange={onChange}
      placeholder='filter condition (e.g. metadata["model"] == "gpt-5")'
      completions={experimentFilterCompletions}
      snippets={experimentFilterSnippets}
      completionSources={completionSources}
      validateCondition={validateCondition}
      onValidCondition={({ condition }) => {
        if (condition !== (value.trim() === "" ? "" : value)) {
          return;
        }
        if (isUserDraft) {
          recordValidCondition(condition);
        }
        onValidCondition(condition);
      }}
      onValidationFailed={onValidationFailed}
    />
  );
}
