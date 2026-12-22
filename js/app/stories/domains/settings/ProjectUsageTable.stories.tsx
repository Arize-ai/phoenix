import type { Meta, StoryObj } from "@storybook/react";
import { fn } from "storybook/test";

import { Card, View } from "@phoenix/components";
import type { ProjectUsage } from "@phoenix/pages/settings/usage/projectUsage";
import { rankProjectsBySpans } from "@phoenix/pages/settings/usage/projectUsage";
import { ProjectUsageTable } from "@phoenix/pages/settings/usage/ProjectUsageTable";

const OLDEST_TRACE_START_TIME = new Date("2026-06-22T08:00:00Z");

function createProject({
  name,
  numSpans,
  retentionPolicyName = "Default",
  retentionRuleText = "Infinite",
  gradientStartColor = "#2b7fff",
  gradientEndColor = "#7dd3fc",
}: {
  name: string;
  numSpans: number;
  retentionPolicyName?: string;
  retentionRuleText?: string;
  gradientStartColor?: string;
  gradientEndColor?: string;
}): ProjectUsage {
  return {
    id: name,
    name,
    numSpans,
    retentionPolicyId: retentionPolicyName,
    retentionPolicyName,
    retentionRuleText,
    isRetainedForever:
      retentionPolicyName === "Default" && retentionRuleText === "Infinite",
    gradientStartColor,
    gradientEndColor,
    oldestTraceStartTime: numSpans > 0 ? OLDEST_TRACE_START_TIME : null,
  };
}

const projects = rankProjectsBySpans([
  createProject({
    name: "chatbot-prod",
    numSpans: 237_000,
    retentionPolicyName: "Production 30 days",
    retentionRuleText: "30 days",
    gradientStartColor: "#f59e0b",
    gradientEndColor: "#fde68a",
  }),
  createProject({
    name: "support-rag",
    numSpans: 111_000,
    retentionPolicyName: "Support RAG cap",
    retentionRuleText: "500000 traces",
    gradientStartColor: "#e11d48",
    gradientEndColor: "#fda4af",
  }),
  createProject({
    name: "evals-nightly",
    numSpans: 78_900,
    gradientStartColor: "#16a34a",
    gradientEndColor: "#bbf7d0",
  }),
  createProject({ name: "doc-qa", numSpans: 15_700 }),
  createProject({ name: "playground", numSpans: 0 }),
]);

const manyProjects = rankProjectsBySpans(
  Array.from({ length: 14 }, (_, index) =>
    createProject({
      name: `project-${String(index + 1).padStart(2, "0")}`,
      numSpans: 120_000 - index * 8_000,
    })
  )
);

const retentionPolicyActions = {
  policies: [
    { id: "Default", name: "Default", ruleText: "Infinite" },
    {
      id: "Production 30 days",
      name: "Production 30 days",
      ruleText: "30 days",
    },
    {
      id: "Support RAG cap",
      name: "Support RAG cap",
      ruleText: "500000 traces",
    },
  ],
  onAssignPolicy: fn(),
  onNewPolicy: fn(),
};

const meta: Meta<typeof ProjectUsageTable> = {
  title: "Domains/Settings/Project Usage Table",
  tags: ["updated", "complete", "unreviewed"],
  component: ProjectUsageTable,
  parameters: { themeLayout: "column" },
  args: { retentionPolicyActions },
  decorators: [
    (Story) => (
      <View width="800px">
        <Card title="Projects">
          <Story />
        </Card>
      </View>
    ),
  ],
};

export default meta;

type Story = StoryObj<typeof ProjectUsageTable>;

export const Default: Story = {
  tags: ["!dev"],
  args: { projects },
};

/** Viewers who cannot manage retention policies see each policy as text. */
export const WithoutPolicyActions: Story = {
  name: "Without Policy Actions",
  tags: ["!dev"],
  args: { projects, retentionPolicyActions: undefined },
};

export const ManyProjects: Story = {
  name: "Many Projects",
  tags: ["!dev"],
  args: { projects: manyProjects },
};

export const NoProjects: Story = {
  name: "No Projects",
  tags: ["!dev"],
  args: { projects: [] },
};
