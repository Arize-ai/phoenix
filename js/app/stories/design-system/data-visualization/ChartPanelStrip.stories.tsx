import type { Meta, StoryObj } from "@storybook/react";
import { Group, Panel, Separator } from "react-resizable-panels";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  XAxis,
  YAxis,
} from "recharts";

import {
  CHART_PANEL_STRIP_DEFAULT_HEIGHT_PIXELS,
  ChartPanel,
  ChartPanelStrip,
  defaultCartesianGridProps,
  defaultXAxisProps,
  defaultYAxisProps,
} from "@phoenix/components/chart";
import { resizeHandleCSS } from "@phoenix/components/resize";

import { OptionGrid } from "../../utils/OptionGrid";

const chartData = [
  { name: "Mon", value: 24 },
  { name: "Tue", value: 32 },
  { name: "Wed", value: 18 },
  { name: "Thu", value: 41 },
  { name: "Fri", value: 29 },
];

const CHART_TITLES = [
  "Added vs completed",
  "Queue size",
  "Lag p95 by project",
  "Resource share",
];

function ExampleChart() {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart
        data={chartData}
        margin={{ top: 8, right: 18, left: 8, bottom: 8 }}
        barSize={16}
      >
        <CartesianGrid {...defaultCartesianGridProps} vertical={false} />
        <XAxis {...defaultXAxisProps} dataKey="name" />
        <YAxis {...defaultYAxisProps} width={48} />
        <Bar
          dataKey="value"
          fill="var(--global-color-gray-500)"
          radius={[2, 2, 0, 0]}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}

function ExampleStrip({ chartCount }: { chartCount: number }) {
  return (
    <div
      style={{
        height: "100%",
        paddingTop: "var(--global-dimension-size-100)",
        border:
          "var(--global-border-size-thin) solid var(--global-border-color-default)",
        boxSizing: "border-box",
      }}
    >
      <ChartPanelStrip chartCount={chartCount} hasPageGutters>
        {CHART_TITLES.slice(0, chartCount).map((title) => (
          <ChartPanel key={title} title={title} fillHeight>
            <ExampleChart />
          </ChartPanel>
        ))}
      </ChartPanelStrip>
    </div>
  );
}

/**
 * The row of chart panels above a table. Panels share the width evenly while
 * they fit at their minimum width. Narrower than that, the strip scrolls: the
 * panels widen so the next one always peeks into view, and a row of marks
 * above them shows how many panels there are and which are in view. Pressing
 * a mark scrolls to its panel; the focused strip scrolls with the arrow keys.
 */
const meta: Meta<typeof ChartPanelStrip> = {
  title: "Design System/Data visualization/Chart Panel Strip",
  tags: ["updated", "incomplete", "unreviewed"],
  component: ChartPanelStrip,
  parameters: {
    layout: "padded",
    themeLayout: "column",
  },
};

export default meta;
type Story = StoryObj<typeof ChartPanelStrip>;

export const Default: Story = {
  tags: ["!dev"],
  render: () => (
    <div
      style={{ width: 1000, height: CHART_PANEL_STRIP_DEFAULT_HEIGHT_PIXELS }}
    >
      <ExampleStrip chartCount={3} />
    </div>
  ),
};

const STRIP_CASES = [
  { label: "2 charts, fits", chartCount: 2, width: 900 },
  { label: "2 charts", chartCount: 2, width: 600 },
  { label: "3 charts", chartCount: 3, width: 1000 },
  { label: "3 charts", chartCount: 3, width: 840 },
  { label: "4 charts", chartCount: 4, width: 600 },
].map((stripCase) => ({
  ...stripCase,
  label: `${stripCase.label} · ${stripCase.width}px`,
}));

export const Widths: Story = {
  tags: ["!dev"],
  render: () => (
    <OptionGrid
      rows={STRIP_CASES}
      alignRows="start"
      renderCell={(stripCase) => (
        <div
          style={{
            width: stripCase.width,
            height: CHART_PANEL_STRIP_DEFAULT_HEIGHT_PIXELS,
          }}
        >
          <ExampleStrip chartCount={stripCase.chartCount} />
        </div>
      )}
    />
  ),
};

/** Drag the handle to see the panels resize to keep the next one peeking. */
export const Resizable: Story = {
  tags: ["!dev"],
  render: () => (
    <div
      style={{ width: "100%", height: CHART_PANEL_STRIP_DEFAULT_HEIGHT_PIXELS }}
    >
      <Group orientation="horizontal">
        <Panel defaultSize="80%" minSize="20%" style={{ overflow: "visible" }}>
          <ExampleStrip chartCount={3} />
        </Panel>
        <Separator css={resizeHandleCSS} />
        <Panel />
      </Group>
    </div>
  ),
};
