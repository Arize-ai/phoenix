import { css } from "@emotion/react";
import { useState } from "react";

import { Flex, Link, ProgressCircle, Text } from "@phoenix/components";
import { usePreferencesContext } from "@phoenix/contexts";
import { useStreamState } from "@phoenix/contexts/StreamStateContext";
import { assertUnreachable } from "@phoenix/typeUtils";

import { AppIntegrationSteps } from "./AppIntegrationSteps";
import { CodingAgentSteps } from "./CodingAgentSteps";
import {
  getOnboardingTabs,
  getProjectRedirectPath,
  getTracesProjectName,
  type OnboardingIntegration,
  type OnboardingTab,
} from "./integrationDefinitions";
import { ONBOARDING_INTEGRATIONS } from "./integrationRegistry";
import { IntegrationSelectButtonGroup } from "./IntegrationSelectButtonGroup";

const onboardingCSS = css`
  overflow-y: auto;
  height: 100%;
  scrollbar-gutter: stable;
`;

const onboardingInnerCSS = css`
  padding: var(--global-dimension-size-400);
  max-width: 1000px;
  min-width: 500px;
  box-sizing: border-box;
  width: 100%;
  margin-left: auto;
  margin-right: auto;
`;

const awaitingTracesCSS = css`
  display: flex;
  align-items: center;
  gap: var(--global-dimension-size-100);
  padding: var(--global-dimension-size-100) var(--global-dimension-size-200);
  background-color: var(--global-color-gray-100);
  border-radius: var(--global-rounding-medium);
`;

function AwaitingTracesMessage({
  isStreaming,
  integrationName,
  tracesProjectName,
  projectName,
}: {
  isStreaming: boolean;
  integrationName: string;
  tracesProjectName: string;
  projectName: string;
}) {
  if (tracesProjectName !== projectName) {
    return (
      <Text>
        {integrationName} sends traces to the{" "}
        <Link to={getProjectRedirectPath(tracesProjectName)}>
          {tracesProjectName}
        </Link>{" "}
        project.
      </Text>
    );
  }
  return (
    <Text>
      {isStreaming
        ? "Waiting for traces to arrive..."
        : "Follow the steps below to start sending traces"}
    </Text>
  );
}

function IntegrationSteps({
  integration,
  selectedTab,
  setSelectedTab,
  projectName,
  generatedApiKey,
  setGeneratedApiKey,
}: {
  integration: OnboardingIntegration;
  selectedTab: OnboardingTab;
  setSelectedTab: (tab: OnboardingTab) => void;
  projectName: string;
  generatedApiKey: string | null;
  setGeneratedApiKey: (key: string) => void;
}) {
  switch (integration.kind) {
    case "app":
      return (
        <AppIntegrationSteps
          integration={integration}
          selectedTab={selectedTab}
          setSelectedTab={setSelectedTab}
          projectName={projectName}
          generatedApiKey={generatedApiKey}
          setGeneratedApiKey={setGeneratedApiKey}
        />
      );
    case "coding-agent":
      return (
        <CodingAgentSteps
          codingAgent={integration}
          projectName={projectName}
          generatedApiKey={generatedApiKey}
          onApiKeyGenerated={setGeneratedApiKey}
        />
      );
    default:
      return assertUnreachable(integration);
  }
}

export function ProjectOnboarding({ projectName }: { projectName: string }) {
  const [generatedApiKey, setGeneratedApiKey] = useState<string | null>(null);
  const { isStreaming } = useStreamState();
  const preferredProgrammingLanguage = usePreferencesContext(
    (state) => state.programmingLanguage
  );

  const [integration, setIntegration] = useState<OnboardingIntegration>(
    ONBOARDING_INTEGRATIONS[0]
  );
  const [selectedTab, setSelectedTab] = useState<OnboardingTab>(
    preferredProgrammingLanguage
  );
  const tracesProjectName = getTracesProjectName({ integration, projectName });
  const isWaitingForTracesHere =
    isStreaming && tracesProjectName === projectName;

  return (
    <div css={onboardingCSS}>
      <div css={onboardingInnerCSS}>
        <Flex direction="column" gap="size-200">
          <div css={awaitingTracesCSS}>
            {isWaitingForTracesHere ? (
              <ProgressCircle isIndeterminate size="S" aria-label="loading" />
            ) : null}
            <AwaitingTracesMessage
              isStreaming={isStreaming}
              integrationName={integration.name}
              tracesProjectName={tracesProjectName}
              projectName={projectName}
            />
          </div>
          <IntegrationSelectButtonGroup
            selectedIntegration={integration}
            onSelectionChange={(nextIntegration) => {
              setIntegration(nextIntegration);
              if (nextIntegration.kind !== "app") {
                return;
              }
              const nextTabs = getOnboardingTabs(nextIntegration);
              if (!nextTabs.includes(selectedTab)) {
                setSelectedTab(nextTabs[0]);
              }
            }}
          />
          <IntegrationSteps
            integration={integration}
            selectedTab={selectedTab}
            setSelectedTab={setSelectedTab}
            projectName={projectName}
            generatedApiKey={generatedApiKey}
            setGeneratedApiKey={setGeneratedApiKey}
          />
        </Flex>
      </div>
    </div>
  );
}
