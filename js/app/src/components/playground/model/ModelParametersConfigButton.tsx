import { css } from "@emotion/react";
import { Suspense, useState } from "react";

import {
  Button,
  DialogTrigger,
  Flex,
  Icon,
  Icons,
  Popover,
  PopoverArrow,
  Text,
  View,
} from "@phoenix/components";
import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { isDecisionInstance } from "@phoenix/store/playground";

import { AWSRegionConfigFormField } from "./AWSRegionConfigFormField";
import { BaseUrlConfigFormField } from "./BaseUrlConfigFormField";
import { EndpointConfigFormField } from "./EndpointConfigFormField";
import type { InstanceModelRouting } from "./modelControlTypes";
import { ModelInvocationParametersFormFields } from "./ModelInvocationParametersFormFields";
import { ModelNameConfigFormField } from "./ModelNameConfigFormField";
import { OpenAIApiTypeConfigFormField } from "./OpenAIApiTypeConfigFormField";
import { SaveModelConfigButton } from "./SaveModelConfigButton";

/**
 * Displays information about an environment variable that will be used for routing.
 * Shown when ephemeral routing is disabled and no custom provider is selected.
 */
function EnvVarRoutingInfo({
  label,
  envVarName,
}: {
  label: string;
  envVarName: string;
}) {
  return (
    <Flex direction="column" gap="size-50">
      <Text weight="heavy" size="S" color="text-700">
        {label}
      </Text>
      <View
        backgroundColor="gray-100"
        padding="size-100"
        borderRadius="small"
        borderWidth="thin"
        borderColor="gray-400"
      >
        <Flex direction="row" gap="size-100" alignItems="center">
          <Icon svg={<Icons.Info />} color="info" />
          <Flex direction="column" gap="size-25">
            <Text size="S" color="text-700">
              From environment variable
            </Text>
            <Text size="S" color="text-500" fontStyle="italic">
              {envVarName}
            </Text>
          </Flex>
        </Flex>
      </View>
    </Flex>
  );
}

const formFieldsCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-200);
  .field,
  .dropdown,
  .dropdown__button,
  .slider {
    width: 100%;
  }
`;

export type ModelParametersConfigButtonProps = {
  /**
   * The playground instance ID to configure
   */
  playgroundInstanceId: number;
  /**
   * Where the ephemeral routing fields come from.
   *
   * Ephemeral routing fields are provider-specific configuration values (like Azure endpoint,
   * AWS region, or custom base URLs) that are entered in the UI but not persisted with the prompt.
   * They exist only for the current browser session and are typically stored in localStorage.
   *
   * When "configured", shows informational text about environment variables instead of editable fields.
   * Defaults to "editable".
   */
  routing?: InstanceModelRouting;
};

function getModelParameterVisibility({
  provider,
  isUsingCustomProvider,
  isEphemeralRoutingDisabled,
}: {
  provider: string | undefined;
  isUsingCustomProvider: boolean;
  isEphemeralRoutingDisabled: boolean;
}) {
  const canConfigureBaseUrl =
    provider != null && provider !== "AZURE_OPENAI" && provider !== "AWS";
  const canConfigureAzureFields = provider === "AZURE_OPENAI";
  const canConfigureRegion = provider === "AWS";
  const canConfigureRouting =
    !isUsingCustomProvider && !isEphemeralRoutingDisabled;
  return {
    canConfigureAzureFields,
    canConfigureOpenAIApiType:
      canConfigureRouting &&
      (provider === "OPENAI" || provider === "AZURE_OPENAI"),
    canConfigureRegion,
    showBaseUrl: canConfigureRouting && canConfigureBaseUrl,
    showAzureFields: canConfigureRouting && canConfigureAzureFields,
    showRegion: canConfigureRouting && canConfigureRegion,
    showEnvVarInfo: isEphemeralRoutingDisabled && !isUsingCustomProvider,
  };
}

export function ModelParametersConfigButton(
  props: ModelParametersConfigButtonProps
) {
  const { playgroundInstanceId, routing } = props;
  const isEphemeralRoutingDisabled = routing === "configured";
  const [isModelConfigValid, setIsModelConfigValid] = useState(true);

  const playgroundInstance = usePlaygroundContext((state) =>
    state.instances.find((instance) => instance.id === playgroundInstanceId)
  );
  const model = playgroundInstance?.model;

  const provider = model?.provider;
  const customProvider = model?.customProvider;
  const isDecision = isDecisionInstance(playgroundInstance);

  // When a custom provider is selected, hide routing fields (they come from the provider config)
  const usingCustomProvider = !!customProvider;

  const {
    canConfigureAzureFields,
    canConfigureOpenAIApiType,
    canConfigureRegion,
    showBaseUrl,
    showAzureFields,
    showRegion,
    showEnvVarInfo,
  } = getModelParameterVisibility({
    provider,
    isUsingCustomProvider: usingCustomProvider,
    isEphemeralRoutingDisabled,
  });

  return (
    <DialogTrigger>
      <Button
        variant="default"
        size="S"
        aria-label="Configure model parameters"
        leadingVisual={<Icon svg={<Icons.Options />} />}
      />
      <Popover
        css={css`
          overflow: auto;
          overscroll-behavior: none;
        `}
      >
        <PopoverArrow />
        <View padding="size-200" width="386px">
          {isDecision ? (
            // Decision models take no sampling parameters. The only knobs
            // are the model name (any model on a compatible host) and the
            // endpoint, which mirrors how chat providers expose base URL.
            <div css={formFieldsCSS}>
              <ModelNameConfigFormField
                playgroundInstanceId={playgroundInstanceId}
              />
              {customProvider ? (
                // A custom provider brings its own endpoint and key.
                <Flex direction="column" gap="size-50">
                  <Text weight="heavy" size="S" color="text-700">
                    Custom Provider
                  </Text>
                  <Text size="S">{customProvider.name}</Text>
                </Flex>
              ) : showAzureFields ? (
                <EndpointConfigFormField
                  playgroundInstanceId={playgroundInstanceId}
                />
              ) : showEnvVarInfo && canConfigureAzureFields ? (
                <EnvVarRoutingInfo
                  label="Endpoint"
                  envVarName="AZURE_OPENAI_ENDPOINT"
                />
              ) : isEphemeralRoutingDisabled ? null : (
                <BaseUrlConfigFormField
                  playgroundInstanceId={playgroundInstanceId}
                  description="Blank uses the provider default, or OLLAMA_BASE_URL for Ollama. Set it to run against a compatible host, such as a System One proxy or a local Ollama."
                />
              )}
            </div>
          ) : (
            <div css={formFieldsCSS}>
              {/* Model name field - shown for all providers */}
              <ModelNameConfigFormField
                playgroundInstanceId={playgroundInstanceId}
              />

              {/* OpenAI / Azure API type - built-in only, and only where the selection is sent */}
              {canConfigureOpenAIApiType && (
                <OpenAIApiTypeConfigFormField
                  playgroundInstanceId={playgroundInstanceId}
                />
              )}

              {/* Custom provider info - shown when a custom provider is selected */}
              {customProvider && (
                <Flex direction="column" gap="size-50">
                  <Text weight="heavy" size="S" color="text-700">
                    Custom Provider
                  </Text>
                  <Text size="S">{customProvider.name}</Text>
                </Flex>
              )}

              {/* OpenAI / Ollama specific fields */}
              {showBaseUrl && (
                <BaseUrlConfigFormField
                  playgroundInstanceId={playgroundInstanceId}
                />
              )}

              {/* Azure OpenAI specific fields */}
              {showAzureFields && (
                <EndpointConfigFormField
                  playgroundInstanceId={playgroundInstanceId}
                />
              )}
              {showEnvVarInfo && canConfigureAzureFields && (
                <EnvVarRoutingInfo
                  label="Endpoint"
                  envVarName="AZURE_OPENAI_ENDPOINT"
                />
              )}

              {/* AWS Bedrock specific fields */}
              {showRegion && (
                <AWSRegionConfigFormField
                  playgroundInstanceId={playgroundInstanceId}
                />
              )}
              {showEnvVarInfo && canConfigureRegion && (
                <EnvVarRoutingInfo label="Region" envVarName="AWS_REGION" />
              )}

              <Suspense>
                <ModelInvocationParametersFormFields
                  playgroundInstanceId={playgroundInstanceId}
                  onValidityChange={setIsModelConfigValid}
                />
              </Suspense>
            </div>
          )}
        </View>
        {/* A saved default is a chat configuration for the provider; a decision
            instance's model name and endpoint would send new chat instances to
            a decision endpoint, so decision instances do not offer it. */}
        {!isDecision ? (
          <View
            padding="size-100"
            borderTopColor="default"
            borderTopWidth="thin"
          >
            <SaveModelConfigButton
              playgroundInstanceId={playgroundInstanceId}
              variant="quiet"
              isDisabled={!isModelConfigValid}
              style={{
                width: "100%",
              }}
            />
          </View>
        ) : null}
      </Popover>
    </DialogTrigger>
  );
}
