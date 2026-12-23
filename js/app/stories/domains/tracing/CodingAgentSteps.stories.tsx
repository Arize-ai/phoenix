import type { Meta, StoryObj } from "@storybook/react";

import { CodingAgentSteps } from "@phoenix/pages/project/CodingAgentSteps";
import type { CodingAgentOnboardingIntegration } from "@phoenix/pages/project/integrationDefinitions";
import { ONBOARDING_INTEGRATIONS } from "@phoenix/pages/project/integrationRegistry";

function getCodingAgent(id: string): CodingAgentOnboardingIntegration {
  const codingAgent = ONBOARDING_INTEGRATIONS.find(
    (integration) => integration.id === id
  );
  if (codingAgent?.kind !== "coding-agent") {
    throw new Error(`No coding agent with id ${id}`);
  }
  return codingAgent;
}

/**
 * The onboarding steps shown when a coding agent is selected on a project's
 * empty traces page.
 */
const meta: Meta<typeof CodingAgentSteps> = {
  title: "Domains/Tracing/Coding Agent Steps",
  tags: ["updated", "complete", "unreviewed"],
  component: CodingAgentSteps,
  args: {
    projectName: "default",
    generatedApiKey: null,
    onApiKeyGenerated: () => {},
  },
};

export default meta;

type Story = StoryObj<typeof CodingAgentSteps>;

export const Default: Story = {
  tags: ["!dev"],
  args: { codingAgent: getCodingAgent("claude-code") },
};

export const FinishStepWithoutCommand: Story = {
  tags: ["!dev"],
  args: { codingAgent: getCodingAgent("cursor") },
};

export const FinishStepWithNote: Story = {
  tags: ["!dev"],
  args: { codingAgent: getCodingAgent("codex") },
};
