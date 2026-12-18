import { useState } from "react";

import {
  Flex,
  Tab,
  TabList,
  TabPanel,
  Tabs,
  Text,
  View,
} from "@phoenix/components";
import { BashBlockWithCopy } from "@phoenix/components/code/BashBlockWithCopy";
import { CodeWrap } from "@phoenix/components/code/CodeWrap";
import { IS_HOSTED_DEPLOYMENT } from "@phoenix/components/project/hosting";
import {
  type ContentCapture,
  getCodingAgentInstallCommand,
  getPhoenixConnection,
  type OperatingSystem,
} from "@phoenix/components/project/integrationSnippets";

import { ContentCaptureCheckboxes } from "./ContentCaptureCheckboxes";
import type { CodingAgentOnboardingIntegration } from "./integrationDefinitions";
import { OnboardingAPIKeyButton, OnboardingStep } from "./OnboardingSteps";

const CODING_HARNESS_TRACING_URL =
  "https://github.com/Arize-ai/coding-harness-tracing";

const DEFAULT_CONTENT_CAPTURE: ContentCapture = {
  shouldLogPrompts: true,
  shouldLogToolDetails: true,
  shouldLogToolContent: true,
};

function CodingAgentInstallSteps({
  codingAgent,
  operatingSystem,
  contentCapture,
  onContentCaptureChange,
  generatedApiKey,
  onApiKeyGenerated,
}: {
  codingAgent: CodingAgentOnboardingIntegration;
  operatingSystem: OperatingSystem;
  contentCapture: ContentCapture;
  onContentCaptureChange: (contentCapture: ContentCapture) => void;
  generatedApiKey: string | null;
  onApiKeyGenerated: (key: string) => void;
}) {
  const { endpoint, apiKey } = getPhoenixConnection({
    isAuthEnabled: window.Config.authenticationEnabled,
    isHosted: IS_HOSTED_DEPLOYMENT,
    apiKey: generatedApiKey ?? undefined,
  });
  const installCommand = getCodingAgentInstallCommand({
    operatingSystem,
    installerName: codingAgent.installerName,
    endpoint,
    apiKey,
    contentCapture,
  });
  const { finishStep } = codingAgent;

  return (
    <View paddingTop="size-200">
      <OnboardingStep title="Install dependencies">
        <Text>Needs Python 3.11 or later.</Text>
      </OnboardingStep>
      <OnboardingStep title="Environment variables">
        <OnboardingAPIKeyButton
          generatedApiKey={generatedApiKey}
          onApiKeyGenerated={onApiKeyGenerated}
        />
        <ContentCaptureCheckboxes
          contentCapture={contentCapture}
          onContentCaptureChange={onContentCaptureChange}
        />
      </OnboardingStep>
      <OnboardingStep
        title="Install"
        githubHref={CODING_HARNESS_TRACING_URL}
        docsHref={`${CODING_HARNESS_TRACING_URL}/blob/main/tracing/${codingAgent.docsDirectory}/README.md`}
      >
        <CodeWrap>
          <BashBlockWithCopy value={installCommand} />
        </CodeWrap>
      </OnboardingStep>
      <OnboardingStep title="Finish">
        <Flex direction="column" gap="size-100">
          <Text>{finishStep.description}</Text>
          {finishStep.command != null && (
            <CodeWrap>
              <BashBlockWithCopy value={finishStep.command} />
            </CodeWrap>
          )}
          <Text>
            Traces go to the <code>{codingAgent.projectName}</code> project.
          </Text>
        </Flex>
      </OnboardingStep>
    </View>
  );
}

/**
 * The steps that trace a coding agent, for each operating system.
 */
export function CodingAgentSteps({
  codingAgent,
  generatedApiKey,
  onApiKeyGenerated,
}: {
  codingAgent: CodingAgentOnboardingIntegration;
  generatedApiKey: string | null;
  onApiKeyGenerated: (key: string) => void;
}) {
  const [operatingSystem, setOperatingSystem] =
    useState<OperatingSystem>("macos-linux");
  const [contentCapture, setContentCapture] = useState(DEFAULT_CONTENT_CAPTURE);
  const stepsProps = {
    codingAgent,
    contentCapture,
    onContentCaptureChange: setContentCapture,
    generatedApiKey,
    onApiKeyGenerated,
  };

  return (
    <Tabs
      selectedKey={operatingSystem}
      onSelectionChange={(key) => {
        if (key === "macos-linux" || key === "windows") {
          setOperatingSystem(key);
        }
      }}
    >
      <TabList>
        <Tab id="macos-linux">macOS / Linux</Tab>
        <Tab id="windows">Windows</Tab>
      </TabList>
      <TabPanel id="macos-linux">
        <CodingAgentInstallSteps
          {...stepsProps}
          operatingSystem="macos-linux"
        />
      </TabPanel>
      <TabPanel id="windows">
        <CodingAgentInstallSteps {...stepsProps} operatingSystem="windows" />
      </TabPanel>
    </Tabs>
  );
}
