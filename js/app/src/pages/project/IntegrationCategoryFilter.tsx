import { css } from "@emotion/react";

import {
  Button,
  ListBox,
  Popover,
  Select,
  SelectChevronUpDownIcon,
  SelectItem,
  SelectValue,
} from "@phoenix/components";

import type { IntegrationCategory } from "./integrationDefinitions";

export type IntegrationCategoryFilterValue = "all" | IntegrationCategory;

const INTEGRATION_CATEGORY_FILTER_OPTIONS: readonly {
  id: IntegrationCategoryFilterValue;
  label: string;
}[] = [
  { id: "all", label: "All" },
  { id: "agent-frameworks", label: "Frameworks" },
  { id: "model-providers", label: "Providers" },
  { id: "gateways", label: "Gateways" },
  { id: "coding-agents", label: "Coding agents" },
];

const integrationCategoryFilterCSS = css`
  width: 160px;
`;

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
    <Select
      aria-label="Integration category"
      value={category}
      css={integrationCategoryFilterCSS}
      onChange={(key) => {
        const option = INTEGRATION_CATEGORY_FILTER_OPTIONS.find(
          (filterOption) => filterOption.id === key
        );
        if (option) {
          onCategoryChange(option.id);
        }
      }}
    >
      <Button>
        <SelectValue />
        <SelectChevronUpDownIcon />
      </Button>
      <Popover>
        <ListBox>
          {INTEGRATION_CATEGORY_FILTER_OPTIONS.map((option) => (
            <SelectItem key={option.id} id={option.id} textValue={option.label}>
              {option.label}
            </SelectItem>
          ))}
        </ListBox>
      </Popover>
    </Select>
  );
}
