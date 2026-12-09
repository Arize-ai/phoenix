import { useState } from "react";
import { graphql, useMutation } from "react-relay";
import type { RecordSourceProxy } from "relay-runtime";

import { Switch, Text } from "@phoenix/components";
import { useNotifyError } from "@phoenix/contexts";
import type { ProjectEvaluatorEnabledSwitchMutation } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorEnabledSwitchMutation.graphql";
import { ClearQueueConfirmDialog } from "@phoenix/pages/project/evaluators/ClearQueueConfirmDialog";
import { formatQueueCount } from "@phoenix/pages/project/evaluators/evaluationQueueCounts";
import { useRefreshQueueStats } from "@phoenix/pages/project/evaluators/ProjectEvaluatorQueueStats";
import { markQueriesInFlightStale } from "@phoenix/RelayEnvironment";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

export function ProjectEvaluatorEnabledSwitch({
  projectEvaluatorId,
  name,
  enabled,
  clearableCount,
}: {
  projectEvaluatorId: string;
  name: string;
  enabled: boolean;
  /** The evaluator's queued evaluations that turning it off clears: not the running ones. */
  clearableCount: number;
}) {
  const [isConfirmOpen, setIsConfirmOpen] = useState(false);
  const refreshQueueStats = useRefreshQueueStats();
  const notifyError = useNotifyError();
  const [commit, isInFlight] =
    useMutation<ProjectEvaluatorEnabledSwitchMutation>(graphql`
      mutation ProjectEvaluatorEnabledSwitchMutation(
        $input: SetProjectEvaluatorEnabledInput!
      ) {
        setProjectEvaluatorEnabled(input: $input) {
          evaluator {
            id
            enabled
            runSummary {
              status
              queuedCount
              runningCount
              clearedCount
              oldestWaitingOrRetryingAt
            }
          }
        }
      }
    `);

  const label = `${enabled ? "Disable" : "Enable"} ${name}`;

  const onUpdateFailed = (message: string) => {
    notifyError({ title: `Failed to update ${name}`, message });
  };

  const setEnabled = (nextEnabled: boolean) => {
    const markEnabled = (store: RecordSourceProxy) => {
      const evaluator = store.get(projectEvaluatorId);
      evaluator?.setValue(nextEnabled, "enabled");
      // Only the server knows which status a re-enabled evaluator returns to.
      if (nextEnabled) {
        return;
      }
      const runSummary = evaluator?.getLinkedRecord("runSummary");
      runSummary?.setValue("DISABLED", "status");
      // Running evaluations finish; only the rest are cleared.
      runSummary?.setValue(
        runSummary.getValue("runningCount") ?? 0,
        "queuedCount"
      );
      runSummary?.setValue(null, "oldestWaitingOrRetryingAt");
    };
    commit({
      variables: {
        input: { projectEvaluatorId, enabled: nextEnabled },
      },
      optimisticUpdater: markEnabled,
      // Marked as the saved evaluator is written, so no answer read before
      // the save can land after it.
      updater: () => markQueriesInFlightStale(projectEvaluatorId),
      onCompleted: (_response, errors) => {
        if (errors?.length) {
          onUpdateFailed(errors.map(({ message }) => message).join("\n"));
          return;
        }
        refreshQueueStats();
      },
      onError: (error) => {
        onUpdateFailed(
          getErrorMessagesFromRelayMutationError(error)?.join("\n") ??
            error.message
        );
      },
    });
  };

  const onChange = (nextEnabled: boolean) => {
    if (!nextEnabled && clearableCount > 0) {
      setIsConfirmOpen(true);
      return;
    }
    setEnabled(nextEnabled);
  };

  return (
    <>
      <Switch
        aria-label={label}
        isSelected={enabled}
        isDisabled={isInFlight}
        onChange={onChange}
      >
        {/* Switch requires children; aria-label supplies the accessible name. */}
        {null}
      </Switch>
      <ClearQueueConfirmDialog
        isOpen={isConfirmOpen}
        onOpenChange={setIsConfirmOpen}
        title="Disable evaluator"
        confirmLabel="Disable"
        onConfirm={() => {
          setIsConfirmOpen(false);
          setEnabled(false);
        }}
        isPending={isInFlight}
      >
        <Text>
          {clearableCount === 1
            ? `Disabling “${name}” clears its 1 queued evaluation.`
            : `Disabling “${name}” clears its ${formatQueueCount(clearableCount)} queued evaluations.`}
        </Text>
      </ClearQueueConfirmDialog>
    </>
  );
}
