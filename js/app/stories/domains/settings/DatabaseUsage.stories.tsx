import type { Meta, StoryObj } from "@storybook/react";

import { View } from "@phoenix/components";
import { DatabaseUsage } from "@phoenix/pages/settings/usage/DatabaseUsage";

import { OptionGrid } from "../../utils/OptionGrid";

const GIBIBYTE = 1024 ** 3;

const meta: Meta<typeof DatabaseUsage> = {
  title: "Domains/Settings/Database Usage",
  tags: ["updated", "complete", "unreviewed"],
  component: DatabaseUsage,
  decorators: [
    (Story) => (
      <View width="280px">
        <Story />
      </View>
    ),
  ],
};

export default meta;

type Story = StoryObj<typeof DatabaseUsage>;

export const Default: Story = {
  tags: ["!dev"],
  args: {
    label: "Database",
    usedBytes: 18.4 * GIBIBYTE,
    capacityBytes: 50 * GIBIBYTE,
  },
};

export const UsageLevels: Story = {
  name: "Usage Levels",
  tags: ["!dev"],
  parameters: { themeLayout: "column" },
  render: () => (
    <OptionGrid
      rows={[
        { label: "Under capacity", usedBytes: 18.4 * GIBIBYTE },
        { label: "At 90% or more", usedBytes: 46.2 * GIBIBYTE },
        { label: "Over capacity", usedBytes: 52.7 * GIBIBYTE },
      ]}
      columns={[
        { label: "Capacity set", capacityBytes: 50 * GIBIBYTE },
        { label: "No capacity", capacityBytes: null },
      ]}
      cellWidth="240px"
      alignRows="start"
      renderCell={(row, column) => (
        <DatabaseUsage
          usedBytes={row.usedBytes}
          capacityBytes={column?.capacityBytes ?? null}
        />
      )}
    />
  ),
};
