import type { Meta, StoryObj } from "@storybook/react";

import { View } from "@phoenix/components";
import { UsageSummaryCardSkeleton } from "@phoenix/pages/settings/usage/UsageSummaryCard";

const meta: Meta<typeof UsageSummaryCardSkeleton> = {
  title: "Domains/Settings/Usage Summary Card",
  tags: ["updated", "incomplete", "unreviewed"],
  component: UsageSummaryCardSkeleton,
  decorators: [
    (Story) => (
      <View width="480px">
        <Story />
      </View>
    ),
  ],
};

export default meta;

type Story = StoryObj<typeof UsageSummaryCardSkeleton>;

export const Loading: Story = {
  tags: ["!dev"],
  args: { numDays: 30 },
};
