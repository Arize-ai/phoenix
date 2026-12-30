import type { Meta, StoryObj } from "@storybook/react";

import { Card, View } from "@phoenix/components";
import { rankTableSizes } from "@phoenix/pages/settings/usage/databaseSize";
import { DatabaseTableBreakdown } from "@phoenix/pages/settings/usage/DatabaseTableBreakdown";

const MEBIBYTE = 1024 ** 2;
const GIBIBYTE = 1024 ** 3;

const TABLE_STATS = [
  { tableName: "spans", numBytes: 14.2 * GIBIBYTE },
  { tableName: "span_costs", numBytes: 1.6 * GIBIBYTE },
  { tableName: "traces", numBytes: 1.1 * GIBIBYTE },
  { tableName: "span_annotations", numBytes: 640 * MEBIBYTE },
  { tableName: "span_cost_details", numBytes: 410 * MEBIBYTE },
  { tableName: "dataset_example_revisions", numBytes: 220 * MEBIBYTE },
  { tableName: "experiment_runs", numBytes: 96 * MEBIBYTE },
  { tableName: "project_sessions", numBytes: 48 * MEBIBYTE },
  { tableName: "projects", numBytes: 0.2 * MEBIBYTE },
  { tableName: "users", numBytes: 0.1 * MEBIBYTE },
  { tableName: "prompts", numBytes: 0.1 * MEBIBYTE },
];

const USED_BYTES = TABLE_STATS.reduce(
  (total, table) => total + table.numBytes,
  0
);

const meta: Meta<typeof DatabaseTableBreakdown> = {
  title: "Domains/Settings/Database Table Breakdown",
  tags: ["updated", "complete", "unreviewed"],
  component: DatabaseTableBreakdown,
  decorators: [
    (Story) => (
      <Card title="Database by table" subTitle="Including indexes">
        <View padding="size-200">
          <Story />
        </View>
      </Card>
    ),
  ],
  args: {
    tableSizes: rankTableSizes({ tableStats: TABLE_STATS }),
    usedBytes: USED_BYTES,
  },
};

export default meta;

type Story = StoryObj<typeof DatabaseTableBreakdown>;

export const Default: Story = {
  tags: ["!dev"],
  args: { capacityBytes: 50 * GIBIBYTE },
};

export const NoCapacity: Story = {
  name: "No Capacity",
  tags: ["!dev"],
  args: { capacityBytes: null },
};

export const FewTables: Story = {
  name: "Few Tables",
  tags: ["!dev"],
  args: {
    tableSizes: rankTableSizes({ tableStats: TABLE_STATS.slice(0, 3) }),
    usedBytes: TABLE_STATS.slice(0, 3).reduce(
      (total, table) => total + table.numBytes,
      0
    ),
    capacityBytes: 50 * GIBIBYTE,
  },
};
