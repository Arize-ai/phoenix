import type { Meta, StoryFn } from "@storybook/react";

import { CircleStack } from "@phoenix/components";
import { GenerativeProviderIcon } from "@phoenix/components/generative";
import { UserPicture } from "@phoenix/components/user/UserPicture";

import { OptionGrid } from "../../utils/OptionGrid";

/**
 * Overlapping circles that show who or what is in a small set. At most four
 * circles are drawn; when there are more items, the last circle counts the
 * rest.
 */
const meta: Meta = {
  title: "Design System/Layout/Circle Stack",
  tags: ["updated", "complete", "unreviewed"],
  component: CircleStack,
  parameters: {
    layout: "centered",
    controls: { disable: true },
  },
};

export default meta;

const PROVIDER_KEYS = [
  "OPENAI",
  "ANTHROPIC",
  "GOOGLE",
  "GROQ",
  "AWS",
] as const satisfies readonly ModelProvider[];

const PROVIDERS = PROVIDER_KEYS.map((provider) => ({
  id: provider,
  label: provider,
  visual: <GenerativeProviderIcon provider={provider} />,
}));

const PEOPLE = ["amara", "bjorn", "chen", "dalia", "emeka"].map((name) => ({
  id: name,
  label: name,
  visual: <UserPicture name={name} size={26} />,
}));

export const Default: StoryFn = () => <CircleStack items={PROVIDERS} />;
Default.tags = ["!dev"];

const VISUALS = [
  { label: "Logo", items: PROVIDERS },
  { label: "Picture", items: PEOPLE },
];

const SIZES = [
  { label: "1 item", numVisible: 1, numItems: 1 },
  { label: "4 items", numVisible: 4, numItems: 4 },
  { label: "5 items", numVisible: 5, numItems: 5 },
  { label: "1,200 items", numVisible: 4, numItems: 1200 },
];

export const VisualsAndSizes: StoryFn = () => (
  <OptionGrid
    rows={SIZES}
    columns={VISUALS}
    justifyCells="center"
    renderCell={(size, visual) => (
      <CircleStack
        items={(visual?.items ?? []).slice(0, size.numVisible)}
        numItems={size.numItems}
      />
    )}
  />
);
VisualsAndSizes.storyName = "Visuals And Sizes";
VisualsAndSizes.tags = ["!dev"];
VisualsAndSizes.parameters = { themeLayout: "column" };
