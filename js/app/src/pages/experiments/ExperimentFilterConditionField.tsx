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
import type { ExperimentUrlFilter } from "./experimentsLoader";

/**
 * A filter expression field for a dataset's experiments, such as
 * `metadata["model"] == "gpt-5" and repetitions > 1`.
 */
export function ExperimentFilterConditionField({
  datasetId,
  value,
  urlFilter,
  isUserDraft,
  onChange,
  onValidCondition,
}: {
  datasetId: string;
  value: string;
  urlFilter: ExperimentUrlFilter;
  isUserDraft: boolean;
  onChange: (condition: string) => void;
  onValidCondition: (condition: string) => void;
}) {
  const validateCondition = useCallback(
    async (condition: string) => {
      if (condition !== urlFilter.condition) {
        return validateExperimentFilterCondition({ condition, datasetId });
      }
      if (!urlFilter.validation) {
        throw new Error("The condition could not be validated");
      }
      return urlFilter.validation;
    },
    [datasetId, urlFilter]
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
          onValidCondition(condition);
        }
      }}
    />
  );
}
