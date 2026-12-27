import type { Meta, StoryObj } from "@storybook/react";

import { View } from "@phoenix/components";
import { ONE_DAY_MS } from "@phoenix/constants/timeConstants";
import type { SpanVolumeDatum } from "@phoenix/pages/settings/usage/spanVolume";
import {
  UsageOverview,
  UsageOverviewSkeleton,
} from "@phoenix/pages/settings/usage/UsageOverview";

const FIRST_DAY = Date.UTC(2026, 10, 19);
const GIBIBYTE = 2 ** 30;

const thirtyDaysOfSpans: SpanVolumeDatum[] = Array.from(
  { length: 30 },
  (_, dayIndex) => ({
    timestamp: FIRST_DAY + dayIndex * ONE_DAY_MS,
    numSpans: Math.round(
      18_000 + dayIndex * 450 + (dayIndex % 7 >= 5 ? -4_000 : 0)
    ),
  })
);

const noSpans: SpanVolumeDatum[] = thirtyDaysOfSpans.map((datum) => ({
  ...datum,
  numSpans: 0,
}));

const meta: Meta<typeof UsageOverview> = {
  title: "Domains/Settings/Usage Overview",
  tags: ["updated", "complete", "unreviewed"],
  component: UsageOverview,
  args: {
    dailySpans: thirtyDaysOfSpans,
    numSpans: thirtyDaysOfSpans.reduce((sum, datum) => sum + datum.numSpans, 0),
    numDays: 30,
    usedBytes: 17.4 * GIBIBYTE,
    capacityBytes: 50 * GIBIBYTE,
    defaultRetentionRuleText: "Infinite",
    isDefaultRetentionInfinite: true,
    numDefaultRetentionProjects: 3,
    hasMoreDefaultRetentionProjects: false,
    policiesHref: "/settings/data",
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

export const ComparedWithPreviousPeriod: Story = {
  name: "Compared With Previous Period",
  tags: ["!dev"],
  args: { numSpansBefore: 610_000, policiesHref: undefined },
};

export const NoSpans: Story = {
  name: "No Spans",
  tags: ["!dev"],
  args: { dailySpans: noSpans, numSpans: 0 },
};

export const Loading: Story = {
  tags: ["!dev"],
  render: () => <UsageOverviewSkeleton />,
};
