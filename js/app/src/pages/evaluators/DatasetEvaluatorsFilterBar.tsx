import { useCallback } from "react";

import type { ViewProps } from "@phoenix/components";
import { DebouncedSearch, Flex, View } from "@phoenix/components";
import { useDatasetEvaluatorsFilterContext } from "@phoenix/pages/evaluators/DatasetEvaluatorsFilterProvider";

export const DatasetEvaluatorsFilterBar = ({
  onFilterChange,
  extraActions,
  padding = "size-200",
  placeholder = "Search evaluators by name",
}: {
  /**
   * Called after new search text is stored, to refetch the rows. Keep this
   * reference stable: the search is debounced, and a new function rebuilds
   * the debouncer.
   */
  onFilterChange: () => void;
  extraActions?: React.ReactNode;
  padding?: ViewProps["padding"];
  placeholder?: string;
}) => {
  const { setFilter, filter } = useDatasetEvaluatorsFilterContext();
  const onSearchChange = useCallback(
    (nextFilter: string) => {
      setFilter(nextFilter);
      onFilterChange();
    },
    [setFilter, onFilterChange]
  );

  return (
    <View
      padding={padding}
      borderBottomWidth="thin"
      borderBottomColor="default"
      flex="none"
    >
      <Flex
        direction="row"
        justifyContent="space-between"
        alignItems="center"
        gap="size-100"
      >
        <DebouncedSearch
          aria-label={placeholder}
          onChange={onSearchChange}
          defaultValue={filter}
          placeholder={placeholder}
        />
        {!!extraActions && (
          <Flex direction="row" alignItems="center" gap="size-100" flex="none">
            {extraActions}
          </Flex>
        )}
      </Flex>
    </View>
  );
};
