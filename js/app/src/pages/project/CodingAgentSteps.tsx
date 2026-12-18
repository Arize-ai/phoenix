import { css } from "@emotion/react";
import { useState } from "react";

import {
  Flex,
  Link,
  Tab,
  TabList,
  TabPanel,
  Tabs,
  Text,
  View,
} from "@phoenix/components";
import { BashBlockWithCopy } from "@phoenix/components/code/BashBlockWithCopy";
import { CodeWrap } from "@phoenix/components/code/CodeWrap";
import { AppleSVG, WindowsSVG } from "@phoenix/components/core/icon/Icons";
import { IS_HOSTED_DEPLOYMENT } from "@phoenix/components/project/hosting";
import {
  type ContentCapture,
  getCodingAgentInstallCommand,
  getCodingAgentSessionCommand,
  getPhoenixConnection,
} from "@phoenix/components/project/integrationSnippets";
import { usePreferencesContext } from "@phoenix/contexts";
import { isOperatingSystem, type OperatingSystem } from "@phoenix/types/code";

import { ContentCaptureCheckboxes } from "./ContentCaptureCheckboxes";
import {
  type CodingAgentOnboardingIntegration,
  getProjectRedirectPath,
  getTracesProjectName,
} from "./integrationDefinitions";
import { OnboardingAPIKeyButton, OnboardingStep } from "./OnboardingSteps";

const operatingSystemTabCSS = css`
  display: flex;
  align-items: center;
  gap: var(--global-dimension-size-100);
`;

const CODING_HARNESS_TRACING_URL =
  "https://github.com/Arize-ai/coding-harness-tracing";

const DEFAULT_CONTENT_CAPTURE: ContentCapture = {
  shouldLogPrompts: true,
  shouldLogToolDetails: true,
  shouldLogToolContent: true,
};

function CodingAgentInstallSteps({
  codingAgent,
  projectName,
  operatingSystem,
  contentCapture,
  onContentCaptureChange,
  generatedApiKey,
  onApiKeyGenerated,
}: {
  codingAgent: CodingAgentOnboardingIntegration;
  projectName: string;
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
  const tracesProjectName = getTracesProjectName({
    integration: codingAgent,
    projectName,
  });
  const sessionCommand =
    finishStep.command != null
      ? getCodingAgentSessionCommand({
          operatingSystem,
          command: finishStep.command,
          projectName,
        })
      : null;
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
          {sessionCommand != null && (
            <CodeWrap>
              <BashBlockWithCopy value={sessionCommand} />
            </CodeWrap>
          )}
          {tracesProjectName === projectName ? (
            <Text>
              Traces go to the <code>{projectName}</code> project.
            </Text>
          ) : (
            <Text>
              Traces go to the{" "}
              <Link to={getProjectRedirectPath(tracesProjectName)}>
                {tracesProjectName}
              </Link>{" "}
              project, not this one.
            </Text>
          )}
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
  projectName,
  generatedApiKey,
  onApiKeyGenerated,
}: {
  codingAgent: CodingAgentOnboardingIntegration;
  /** The Phoenix project the session's traces go to. */
  projectName: string;
  generatedApiKey: string | null;
  onApiKeyGenerated: (key: string) => void;
}) {
  const { operatingSystem, setOperatingSystem } = usePreferencesContext(
    (state) => ({
      operatingSystem: state.operatingSystem,
      setOperatingSystem: state.setOperatingSystem,
    })
  );
  const [contentCapture, setContentCapture] = useState(DEFAULT_CONTENT_CAPTURE);
  const stepsProps = {
    codingAgent,
    projectName,
    contentCapture,
    onContentCaptureChange: setContentCapture,
    generatedApiKey,
    onApiKeyGenerated,
  };

  return (
    <Tabs
      selectedKey={operatingSystem}
      onSelectionChange={(key) => {
        if (isOperatingSystem(key)) {
          setOperatingSystem(key);
        }
      }}
    >
      <TabList>
        <Tab id="macos-linux">
          <span css={operatingSystemTabCSS}>
            <AppleSVG />
            macOS / Linux
          </span>
        </Tab>
        <Tab id="windows">
          <span css={operatingSystemTabCSS}>
            <WindowsSVG />
            Windows
          </span>
        </Tab>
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
