import type { Meta, StoryObj } from "@storybook/react";
import { useState } from "react";

import type { ContentCapture } from "@phoenix/components/project/integrationSnippets";
import { ContentCaptureCheckboxes } from "@phoenix/pages/project/ContentCaptureCheckboxes";

function ContentCaptureCheckboxesWithState() {
  const [contentCapture, setContentCapture] = useState<ContentCapture>({
    shouldLogPrompts: true,
    shouldLogToolDetails: true,
    shouldLogToolContent: true,
  });
  return (
    <ContentCaptureCheckboxes
      contentCapture={contentCapture}
      onContentCaptureChange={setContentCapture}
    />
  );
}

/**
 * Chooses which content a coding agent's traces record. Each box sets one
 * `ARIZE_LOG_*` variable in the install command.
 */
const meta: Meta<typeof ContentCaptureCheckboxes> = {
  title: "Domains/Tracing/Content Capture Checkboxes",
  tags: ["updated", "complete", "unreviewed"],
  component: ContentCaptureCheckboxes,
};

export default meta;

type Story = StoryObj<typeof ContentCaptureCheckboxes>;

export const Default: Story = {
  tags: ["!dev"],
  render: () => <ContentCaptureCheckboxesWithState />,
};
