import type { Meta, StoryObj } from "@storybook/react";

import { View } from "@phoenix/components";
import { UsageOverview } from "@phoenix/pages/settings/usage/UsageOverview";

const GIBIBYTE = 2 ** 30;

const meta: Meta<typeof UsageOverview> = {
  title: "Domains/Settings/Usage Overview",
  tags: ["updated", "complete", "unreviewed"],
  component: UsageOverview,
  args: {
    numSpans: 732_000,
    numSpansBefore: 610_000,
    numDays: 30,
    usedBytes: 17.4 * GIBIBYTE,
    capacityBytes: 50 * GIBIBYTE,
    defaultRetentionRuleText: "Infinite",
    isDefaultRetentionInfinite: true,
    numDefaultRetentionProjects: 3,
    hasMoreDefaultRetentionProjects: false,
  },
  decorators: [
    (Story) => (
      <View width="960px">
        <Story />
      </View>
    ),
  ],
};

export default meta;

type Story = StoryObj<typeof UsageOverview>;

export const Default: Story = {
  tags: ["!dev"],
};

export const NoCapacity: Story = {
  name: "No Capacity",
  tags: ["!dev"],
  args: { capacityBytes: null },
};

export const HighUsage: Story = {
  name: "High Usage",
  tags: ["!dev"],
  args: { usedBytes: 46 * GIBIBYTE },
};

export const LimitedDefaultRetention: Story = {
  name: "Limited Default Retention",
  tags: ["!dev"],
  args: {
    defaultRetentionRuleText: "30 days",
    isDefaultRetentionInfinite: false,
  },
};

export const ManyProjects: Story = {
  name: "Many Projects",
  tags: ["!dev"],
  args: {
    numDefaultRetentionProjects: 1000,
    hasMoreDefaultRetentionProjects: true,
  },
};

export const NoSpans: Story = {
  name: "No Spans",
  tags: ["!dev"],
  args: { numSpans: 0, numSpansBefore: 0 },
};
