import { css } from "@emotion/react";
import type { ReactNode } from "react";

import { ExternalLink, Flex, Heading, Text, View } from "@phoenix/components";
import {
  IsAuthenticated,
  GenerateAPIKeyButton,
} from "@phoenix/components/auth";
import { BashBlockWithCopy } from "@phoenix/components/code/BashBlockWithCopy";
import { CodeWrap } from "@phoenix/components/code/CodeWrap";
import { PackageManagerCommandBlock } from "@phoenix/components/code/PackageManagerCommandBlock";
import { Separator } from "@phoenix/components/core/toolbar";
import { IS_HOSTED_DEPLOYMENT } from "@phoenix/components/project/hosting";
import { getEnvironmentVariables } from "@phoenix/components/project/integrationSnippets";
import type { EnvVar } from "@phoenix/pages/project/integrationDefinitions";
import type { ProgrammingLanguage } from "@phoenix/types/code";

import { ImplementationCodeBlock } from "./ImplementationCodeBlock";

const docsOnlyContainerCSS = css`
  border: 1px solid var(--global-border-color-default);
  border-radius: var(--global-rounding-small);
  padding: var(--global-dimension-size-200) var(--global-dimension-size-250);
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-100);
`;

/**
 * One onboarding step: a heading, optional GitHub and Docs
 * links beside it, and the step's content.
 */
export function OnboardingStep({
  title,
  githubHref,
  docsHref,
  children,
}: {
  title: string;
  githubHref?: string;
  docsHref?: string;
  children: ReactNode;
}) {
  const hasLinks = Boolean(githubHref || docsHref);
  return (
    <View paddingBottom="size-200">
      <View paddingBottom="size-100">
        <Flex direction="row" alignItems="center" gap="size-100">
          <Heading level={3} weight="heavy">
            {title}
          </Heading>
          {hasLinks && (
            <Flex
              direction="row"
              alignItems="center"
              gap="size-50"
              marginStart="auto"
            >
              {githubHref && (
                <ExternalLink href={githubHref}>Github</ExternalLink>
              )}
              {githubHref && docsHref && <Separator orientation="vertical" />}
              {docsHref && <ExternalLink href={docsHref}>Docs</ExternalLink>}
            </Flex>
          )}
        </Flex>
      </View>
      {children}
    </View>
  );
}

/**
 * Generates an API key for the onboarding snippets. Shown only when
 * authentication is enabled.
 */
export function OnboardingAPIKeyButton({
  generatedApiKey,
  onApiKeyGenerated,
}: {
  generatedApiKey: string | null;
  onApiKeyGenerated: (key: string) => void;
}) {
  if (!window.Config.authenticationEnabled) {
    return null;
  }
  return (
    <View paddingBottom="size-100">
      <IsAuthenticated>
        <GenerateAPIKeyButton
          onApiKeyGenerated={onApiKeyGenerated}
          keyName="project-setup-generated"
          isDisabled={!!generatedApiKey}
        />
      </IsAuthenticated>
    </View>
  );
}

export function DocsOnlyOnboardingView({
  docsHref,
  githubHref,
  generatedApiKey,
  onApiKeyGenerated,
  extraEnvVars,
}: {
  docsHref: string;
  githubHref?: string;
  generatedApiKey: string | null;
  onApiKeyGenerated: (key: string) => void;
  extraEnvVars?: readonly EnvVar[];
}) {
  const isHosted = IS_HOSTED_DEPLOYMENT;
  const isAuthEnabled = window.Config.authenticationEnabled;
  const envVars = getEnvironmentVariables({
    isAuthEnabled,
    isHosted,
    apiKey: generatedApiKey ?? undefined,
    extraEnvVars,
  });

  return (
    <View paddingTop="size-200">
      <OnboardingStep title="Environment variables">
        <OnboardingAPIKeyButton
          generatedApiKey={generatedApiKey}
          onApiKeyGenerated={onApiKeyGenerated}
        />
        <CodeWrap>
          <BashBlockWithCopy value={envVars} />
        </CodeWrap>
      </OnboardingStep>
      <OnboardingStep title="Setup guide">
        <div css={docsOnlyContainerCSS}>
          <Text>
            Follow the documentation to set up tracing for this integration.
          </Text>
          <Flex direction="row" alignItems="center" gap="size-100">
            <ExternalLink href={docsHref}>Documentation</ExternalLink>
            {githubHref && <Separator orientation="vertical" />}
            {githubHref && (
              <ExternalLink href={githubHref}>Github</ExternalLink>
            )}
          </Flex>
        </div>
      </OnboardingStep>
    </View>
  );
}

export function OnboardingSteps({
  language,
  packages,
  implementationCode,
  docsHref,
  githubHref,
  generatedApiKey,
  onApiKeyGenerated,
  extraEnvVars,
}: {
  language: ProgrammingLanguage;
  packages: readonly string[];
  implementationCode: string;
  docsHref?: string;
  githubHref?: string;
  generatedApiKey: string | null;
  onApiKeyGenerated: (key: string) => void;
  extraEnvVars?: readonly EnvVar[];
}) {
  const isHosted = IS_HOSTED_DEPLOYMENT;
  const isAuthEnabled = window.Config.authenticationEnabled;
  const envVars = getEnvironmentVariables({
    isAuthEnabled,
    isHosted,
    apiKey: generatedApiKey ?? undefined,
    extraEnvVars,
  });

  return (
    <View paddingTop="size-200">
      <OnboardingStep title="Install dependencies">
        <PackageManagerCommandBlock language={language} packages={packages} />
      </OnboardingStep>
      <OnboardingStep title="Environment variables">
        <OnboardingAPIKeyButton
          generatedApiKey={generatedApiKey}
          onApiKeyGenerated={onApiKeyGenerated}
        />
        <CodeWrap>
          <BashBlockWithCopy value={envVars} />
        </CodeWrap>
      </OnboardingStep>
      <OnboardingStep
        title="Implementation"
        githubHref={githubHref}
        docsHref={docsHref}
      >
        <CodeWrap>
          <ImplementationCodeBlock
            language={language}
            code={implementationCode}
          />
        </CodeWrap>
      </OnboardingStep>
    </View>
  );
}
