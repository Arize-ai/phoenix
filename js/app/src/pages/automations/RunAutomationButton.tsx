import { useState } from "react";
import { graphql, useMutation } from "react-relay";

import {
  Button,
  Icon,
  Icons,
  Text,
  Tooltip,
  TooltipTrigger,
} from "@phoenix/components";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

import type { RunAutomationButtonMutation } from "./__generated__/RunAutomationButtonMutation.graphql";

/**
 * Starts a run of an automation outside its schedule.
 */
export function RunAutomationButton({
  automationId,
  automationName,
  isRunning,
  runsConnectionId,
  variant = "default",
  onRunStarted,
}: {
  automationId: string;
  automationName: string;
  /** Whether a run of the automation is in flight; runs never overlap. */
  isRunning: boolean;
  /** The run-history connection to add the new run to, when one is mounted. */
  runsConnectionId?: string;
  variant?: "default" | "primary";
  onRunStarted?: (runId: string) => void;
}) {
  const [error, setError] = useState<string | null>(null);
  const [commit, isInFlight] = useMutation<RunAutomationButtonMutation>(graphql`
    mutation RunAutomationButtonMutation(
      $input: CreateAutomationRunInput!
      $connections: [ID!]!
    ) {
      createAutomationRun(input: $input) {
        run
          @prependNode(
            connections: $connections
            edgeTypeName: "AutomationRunEdge"
          ) {
          id
          ...AutomationRunHistory_run
        }
        automation {
          id
          lastRun {
            id
            status
            startedAt
            finishedAt
            summary
            error
          }
        }
      }
    }
  `);
  const isBusy = isRunning || isInFlight;
  return (
    <TooltipTrigger isDisabled={error == null} delay={0}>
      <Button
        size="S"
        variant={error ? "danger" : variant}
        leadingVisual={<Icon svg={<Icons.Play />} />}
        isDisabled={isBusy}
        aria-label={`Run ${automationName} now`}
        data-testid="automation-run-now-button"
        onPress={() => {
          setError(null);
          commit({
            variables: {
              input: { automationId },
              connections: runsConnectionId ? [runsConnectionId] : [],
            },
            onCompleted: (response) => {
              onRunStarted?.(response.createAutomationRun.run.id);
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
        {isBusy ? "Running" : "Run now"}
      </Button>
      <Tooltip>
        <Text>{error}</Text>
      </Tooltip>
    </TooltipTrigger>
  );
}
