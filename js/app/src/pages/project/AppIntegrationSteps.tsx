import { css } from "@emotion/react";

import { Tab, TabList, TabPanel, Tabs } from "@phoenix/components";
import { Icon } from "@phoenix/components/core/icon/Icon";
import { PythonSVG, TypeScriptSVG } from "@phoenix/components/core/icon/Icons";

import {
  type AppOnboardingIntegration,
  getOnboardingTabs,
  hasSnippets,
  type OnboardingTab,
} from "./integrationDefinitions";
import { DocsOnlyOnboardingView, OnboardingSteps } from "./OnboardingSteps";

const languageTabCSS = css`
  display: flex;
  align-items: center;
  gap: var(--global-dimension-size-100);
`;

function OnboardingPanelContent({
  config,
  language,
  projectName,
  generatedApiKey,
  onApiKeyGenerated,
}: {
  config: AppOnboardingIntegration["configs"][OnboardingTab];
  language: "Python" | "TypeScript";
  projectName: string;
  generatedApiKey: string | null;
  onApiKeyGenerated: (value: string) => void;
}) {
  if (config == null) return null;
  if (!hasSnippets(config)) {
    return (
      <DocsOnlyOnboardingView
        docsHref={config.docsHref}
        githubHref={config.githubHref}
        generatedApiKey={generatedApiKey}
        onApiKeyGenerated={onApiKeyGenerated}
      />
    );
  }
  return (
    <OnboardingSteps
      language={language}
      packages={config.packages}
      implementationCode={config.getImplementationCode({ projectName })}
      docsHref={config.docsHref}
      githubHref={config.githubHref}
      generatedApiKey={generatedApiKey}
      onApiKeyGenerated={onApiKeyGenerated}
      extraEnvVars={config.envVars}
    />
  );
}

/**
 * The steps that trace an application, for each language or platform the
 * integration supports.
 */
export function AppIntegrationSteps({
  integration,
  selectedTab,
  setSelectedTab,
  projectName,
  generatedApiKey,
  setGeneratedApiKey,
}: {
  integration: AppOnboardingIntegration;
  selectedTab: OnboardingTab;
  setSelectedTab: (tab: OnboardingTab) => void;
  projectName: string;
  generatedApiKey: string | null;
  setGeneratedApiKey: (key: string) => void;
}) {
  const tabs = getOnboardingTabs(integration);
  const effectiveTab = tabs.includes(selectedTab) ? selectedTab : tabs[0];
  const config = integration.configs[effectiveTab];
  return (
    <Tabs
      selectedKey={effectiveTab}
      onSelectionChange={(key) => setSelectedTab(String(key) as OnboardingTab)}
    >
      <TabList>
        {"Python" in integration.configs ? (
          <Tab id="Python">
            <span css={languageTabCSS}>
              <PythonSVG />
              Python
            </span>
          </Tab>
        ) : null}
        {"TypeScript" in integration.configs ? (
          <Tab id="TypeScript">
            <span css={languageTabCSS}>
              <TypeScriptSVG />
              TypeScript
            </span>
          </Tab>
        ) : null}
        {"Platform" in integration.configs ? (
          <Tab id="Platform">
            <span css={languageTabCSS}>
              <Icon
                svgKey="Server"
                css={css`
                  font-size: 16px;
                `}
              />
              Platform
            </span>
          </Tab>
        ) : null}
      </TabList>
      {"Python" in integration.configs ? (
        <TabPanel id="Python">
          <OnboardingPanelContent
            config={config}
            language="Python"
            projectName={projectName}
            generatedApiKey={generatedApiKey}
            onApiKeyGenerated={setGeneratedApiKey}
          />
        </TabPanel>
      ) : null}
      {"TypeScript" in integration.configs ? (
        <TabPanel id="TypeScript">
          <OnboardingPanelContent
            config={config}
            language="TypeScript"
            projectName={projectName}
            generatedApiKey={generatedApiKey}
            onApiKeyGenerated={setGeneratedApiKey}
          />
        </TabPanel>
      ) : null}
      {"Platform" in integration.configs && config && !hasSnippets(config) ? (
        <TabPanel id="Platform">
          <DocsOnlyOnboardingView
            docsHref={config.docsHref}
            githubHref={config.githubHref}
            generatedApiKey={generatedApiKey}
            onApiKeyGenerated={setGeneratedApiKey}
          />
        </TabPanel>
      ) : null}
    </Tabs>
  );
}
