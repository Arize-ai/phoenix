import type { Meta, StoryObj } from "@storybook/react";

import { View } from "@phoenix/components";
import { ONE_DAY_MS } from "@phoenix/constants/timeConstants";
import type { SpanVolumeDatum } from "@phoenix/pages/settings/usage/spanVolume";
import { SpanVolumeChart } from "@phoenix/pages/settings/usage/SpanVolumeChart";
import { SpanVolumeSparkChart } from "@phoenix/pages/settings/usage/SpanVolumeSparkChart";

const FIRST_DAY = Date.UTC(2026, 10, 19);

function createDailySpans({
  numDays,
  getNumSpans,
}: {
  numDays: number;
  getNumSpans: (dayIndex: number) => number;
}): SpanVolumeDatum[] {
  return Array.from({ length: numDays }, (_, dayIndex) => ({
    timestamp: FIRST_DAY + dayIndex * ONE_DAY_MS,
    numSpans: getNumSpans(dayIndex),
  }));
}

const thirtyDaysOfSpans = createDailySpans({
  numDays: 30,
  getNumSpans: (dayIndex) =>
    Math.round(
      18_000 +
        dayIndex * 450 +
        (dayIndex % 7 >= 5 ? -4_000 : 0) +
        (dayIndex % 3) * 1_200
    ),
});

const ninetyDaysOfSpans = createDailySpans({
  numDays: 90,
  getNumSpans: (dayIndex) =>
    Math.round(9_000 + dayIndex * 260 + (dayIndex % 7 >= 5 ? -2_500 : 0)),
});

const spansStartingMidway = createDailySpans({
  numDays: 30,
  getNumSpans: (dayIndex) => (dayIndex < 18 ? 0 : 4_000 + dayIndex * 300),
});

const noSpans = createDailySpans({ numDays: 30, getNumSpans: () => 0 });

const meta: Meta<typeof SpanVolumeChart> = {
  title: "Domains/Settings/Span Volume Chart",
  tags: ["updated", "complete", "unreviewed"],
  component: SpanVolumeChart,
  parameters: { themeLayout: "column" },
  decorators: [
    (Story) => (
      <View width="680px">
        <Story />
      </View>
    ),
  ],
};

export default meta;

type Story = StoryObj<typeof SpanVolumeChart>;

export const Default: Story = {
  tags: ["!dev"],
  args: { data: thirtyDaysOfSpans },
};

export const NinetyDays: Story = {
  name: "Ninety Days",
  tags: ["!dev"],
  args: { data: ninetyDaysOfSpans },
};

export const SpansStartingMidway: Story = {
  name: "Spans Starting Midway",
  tags: ["!dev"],
  args: { data: spansStartingMidway },
};

export const NoSpans: Story = {
  name: "No Spans",
  tags: ["!dev"],
  args: { data: noSpans },
};

/** The compact chart on the Usage card of the General tab. */
export const Spark: Story = {
  tags: ["!dev"],
  render: () => (
    <View width="220px">
      <SpanVolumeSparkChart
        data={thirtyDaysOfSpans}
        label="Spans per day over the last 30 days"
      />
    </View>
  ),
};
