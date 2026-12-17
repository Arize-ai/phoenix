import { useState } from "react";
import { graphql, useMutation } from "react-relay";

import { Flex, Switch, Text } from "@phoenix/components";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

import type { AutomationEnabledSwitchMutation } from "./__generated__/AutomationEnabledSwitchMutation.graphql";

/**
 * Turns an automation's schedule on or off. Disabling keeps the automation
 * and its history; it can still be run by hand.
 */
export function AutomationEnabledSwitch({
  automationId,
  automationName,
  isEnabled,
}: {
  automationId: string;
  automationName: string;
  isEnabled: boolean;
}) {
  const [error, setError] = useState<string | null>(null);
  const [commit, isInFlight] =
    useMutation<AutomationEnabledSwitchMutation>(graphql`
      mutation AutomationEnabledSwitchMutation($input: PatchAutomationInput!) {
        patchAutomation(input: $input) {
          automation {
            id
            enabled
            nextRunAt
          }
        }
      }
    `);
  return (
    <Flex direction="column" gap="size-25" alignItems="start">
      <Switch
        aria-label={`${isEnabled ? "Disable" : "Enable"} ${automationName}`}
        isSelected={isEnabled}
        isDisabled={isInFlight}
        data-testid="automation-enabled-switch"
        onChange={(nextEnabled) => {
          setError(null);
          commit({
            variables: { input: { id: automationId, enabled: nextEnabled } },
            optimisticUpdater: (store) => {
              store.get(automationId)?.setValue(nextEnabled, "enabled");
            },
            onError: (mutationError) => {
              setError(
                getErrorMessagesFromRelayMutationError(mutationError)?.[0] ??
                  mutationError.message
              );
            },
          });
        }}
      >
        {/* Switch requires children; aria-label supplies the accessible name. */}
        {null}
      </Switch>
      {error ? (
        <Text size="XS" color="danger">
          {error}
        </Text>
      ) : null}
    </Flex>
  );
}
