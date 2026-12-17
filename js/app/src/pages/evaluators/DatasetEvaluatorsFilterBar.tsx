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
   * Called with the new search text, after it is stored, to refetch the rows.
   */
  onFilterChange: (filter: string) => void;
  extraActions?: React.ReactNode;
  padding?: ViewProps["padding"];
  placeholder?: string;
}) => {
  const { setFilter, filter } = useDatasetEvaluatorsFilterContext();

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
          onChange={(nextFilter) => {
            setFilter(nextFilter);
            onFilterChange(nextFilter);
          }}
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
