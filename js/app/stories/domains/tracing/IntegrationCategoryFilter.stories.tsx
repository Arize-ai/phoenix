import type { Meta, StoryObj } from "@storybook/react";
import { useState } from "react";

import {
  IntegrationCategoryFilter,
  type IntegrationCategoryFilterValue,
} from "@phoenix/pages/project/IntegrationCategoryFilter";

function IntegrationCategoryFilterWithState() {
  const [category, setCategory] =
    useState<IntegrationCategoryFilterValue>("all");
  return (
    <IntegrationCategoryFilter
      category={category}
      onCategoryChange={setCategory}
    />
  );
}

/**
 * Narrows the integration list on a project's empty traces page.
 */
const meta: Meta<typeof IntegrationCategoryFilter> = {
  title: "Domains/Tracing/Integration Category Filter",
  tags: ["updated", "complete", "unreviewed"],
  component: IntegrationCategoryFilter,
};

export default meta;

type Story = StoryObj<typeof IntegrationCategoryFilter>;

export const Default: Story = {
  tags: ["!dev"],
  render: () => <IntegrationCategoryFilterWithState />,
};
