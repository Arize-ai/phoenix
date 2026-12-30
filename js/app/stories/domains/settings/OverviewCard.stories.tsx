import type { Meta, StoryFn } from "@storybook/react";
import type { ReactNode } from "react";
import { use } from "react";

import { CircleStack, Icons, View } from "@phoenix/components";
import { GenerativeProviderIcon } from "@phoenix/components/generative";
import type {
  OverviewCardProps,
  OverviewSummary,
} from "@phoenix/pages/settings/overview/OverviewCard";
import { OverviewCard } from "@phoenix/pages/settings/overview/OverviewCard";
import { UsageMeter } from "@phoenix/pages/settings/usage/UsageMeter";

import { OptionGrid } from "../../utils/OptionGrid";

/**
 * One settings section at a glance on the General page. The whole card is the
 * hit area of its link, which appears on hover and keyboard focus unless it
 * is the section's next step.
 */
const meta: Meta = {
  title: "Domains/Settings/Overview Card",
  tags: ["updated", "incomplete", "unreviewed"],
  component: OverviewCard,
  parameters: {
    layout: "centered",
    controls: { disable: true },
  },
};

export default meta;

type RenderSummary = OverviewCardProps["renderSummary"];

function ProvidersCard({ renderSummary }: { renderSummary: RenderSummary }) {
  return (
    <OverviewCard
      name="AI Providers"
      icon={<Icons.Sparkle />}
      to="/settings/providers"
      linkLabel="Manage"
      renderSummary={renderSummary}
    />
  );
}

const PROVIDER_KEYS = [
  "OPENAI",
  "ANTHROPIC",
  "GOOGLE",
  "GROQ",
  "AWS",
] as const satisfies readonly ModelProvider[];

const PROVIDERS = (
  <CircleStack
    items={PROVIDER_KEYS.map((provider) => ({
      id: provider,
      label: provider,
      visual: <GenerativeProviderIcon provider={provider} />,
    }))}
  />
);

const METER = (
  <UsageMeter
    value={36}
    maxValue={100}
    label="Database space used"
    isHigh={false}
  />
);

export const Default: StoryFn = () => (
  <View width="320px">
    <ProvidersCard
      renderSummary={(render) => render({ value: "5", visual: PROVIDERS })}
    />
  </View>
);
Default.tags = ["!dev"];

const SUMMARIES: { label: string; summary: OverviewSummary }[] = [
  { label: "Number", summary: { value: "5", visual: PROVIDERS } },
  { label: "Word", summary: { value: "claude-opus-5-6", isWord: true } },
  {
    label: "Qualifier and chart",
    summary: { value: "18.2 GiB", qualifier: "of 50 GiB", chart: METER },
  },
  {
    label: "Dimmed",
    summary: {
      value: "claude-opus-5-6",
      isWord: true,
      isDimmed: true,
      qualifier: "no key",
      visual: PROVIDERS,
    },
  },
  {
    label: "Next step",
    summary: { value: "None", isWord: true, isDimmed: true, nextStep: "Add" },
  },
  {
    label: "Long value",
    summary: {
      value: "us.anthropic.claude-opus-5-6-20261015-v1:0-extended-context",
      isWord: true,
      qualifier: "no key",
      visual: PROVIDERS,
    },
  },
];

const WIDTHS = [
  { label: "320px", code: true, width: "320px" },
  { label: "210px", code: true, width: "210px" },
];

export const Summaries: StoryFn = () => (
  <OptionGrid
    rows={SUMMARIES}
    columns={WIDTHS}
    renderCell={({ summary }, column) => (
      <View width={column?.width}>
        <ProvidersCard renderSummary={(render) => render(summary)} />
      </View>
    )}
  />
);
Summaries.tags = ["!dev"];
Summaries.parameters = { themeLayout: "column" };

const PENDING_SUMMARY = new Promise<never>(() => {});

const STATES: { label: string; renderSummary: RenderSummary }[] = [
  {
    label: "Loading",
    renderSummary: () => <PendingSummary />,
  },
  {
    label: "Failed to load",
    renderSummary: () => <FailedSummary />,
  },
];

function PendingSummary(): ReactNode {
  return use(PENDING_SUMMARY);
}

function FailedSummary(): ReactNode {
  throw new Error("The query failed");
}

export const States: StoryFn = () => (
  <OptionGrid
    rows={STATES}
    renderCell={({ renderSummary }) => (
      <View width="320px">
        <ProvidersCard renderSummary={renderSummary} />
      </View>
    )}
  />
);
States.tags = ["!dev"];
