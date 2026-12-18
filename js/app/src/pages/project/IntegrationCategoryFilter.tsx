import { SegmentedControl, SegmentedControlItem } from "@phoenix/components";

import type { IntegrationCategory } from "./integrationDefinitions";

export type IntegrationCategoryFilterValue = "all" | IntegrationCategory;

const INTEGRATION_CATEGORY_FILTER_OPTIONS: readonly {
  id: IntegrationCategoryFilterValue;
  label: string;
}[] = [
  { id: "all", label: "All" },
  { id: "coding-agents", label: "Coding agents" },
  { id: "agent-frameworks", label: "Agent frameworks" },
  { id: "model-providers", label: "Model providers" },
];

/**
 * Narrows the onboarding integration list to one category.
 */
export function IntegrationCategoryFilter({
  category,
  onCategoryChange,
}: {
  category: IntegrationCategoryFilterValue;
  onCategoryChange: (category: IntegrationCategoryFilterValue) => void;
}) {
  return (
    <SegmentedControl
      aria-label="Integration category"
      selectedKey={category}
      onSelectionChange={(key) => {
        const option = INTEGRATION_CATEGORY_FILTER_OPTIONS.find(
          (filterOption) => filterOption.id === key
        );
        if (option) {
          onCategoryChange(option.id);
        }
      }}
    >
      {INTEGRATION_CATEGORY_FILTER_OPTIONS.map((option) => (
        <SegmentedControlItem key={option.id} id={option.id}>
          {option.label}
        </SegmentedControlItem>
      ))}
    </SegmentedControl>
  );
}
