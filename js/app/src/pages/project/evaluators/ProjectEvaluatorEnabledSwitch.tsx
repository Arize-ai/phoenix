import { useState } from "react";
import { graphql, useMutation } from "react-relay";
import type { RecordSourceProxy } from "relay-runtime";

import { Switch, Text } from "@phoenix/components";
import { useNotifyError } from "@phoenix/contexts";
import type { ProjectEvaluatorEnabledSwitchMutation } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorEnabledSwitchMutation.graphql";
import { ClearQueueConfirmDialog } from "@phoenix/pages/project/evaluators/ClearQueueConfirmDialog";
import { formatQueueCount } from "@phoenix/pages/project/evaluators/evaluationQueueCounts";
import { useRefreshQueueStats } from "@phoenix/pages/project/evaluators/ProjectEvaluatorQueueStats";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

export function ProjectEvaluatorEnabledSwitch({
  projectEvaluatorId,
  name,
  enabled,
  updatedAt,
  clearableCount,
}: {
  projectEvaluatorId: string;
  name: string;
  enabled: boolean;
  updatedAt: string;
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
            updatedAt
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

  // A read sent before the last save can land after it with the old value.
  // Delete once such reads no longer reach the store.
  const [lastSave, setLastSave] = useState<{
    enabled: boolean;
    updatedAt: string;
  } | null>(null);
  // SQLite stores updatedAt to the second, so on a tie this switch's save wins.
  const isEnabled =
    !isInFlight &&
    lastSave != null &&
    Date.parse(updatedAt) <= Date.parse(lastSave.updatedAt)
      ? lastSave.enabled
      : enabled;

  const label = `${isEnabled ? "Disable" : "Enable"} ${name}`;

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
      onCompleted: (response, errors) => {
        if (errors?.length) {
          onUpdateFailed(errors.map(({ message }) => message).join("\n"));
          return;
        }
        const { evaluator } = response.setProjectEvaluatorEnabled;
        setLastSave({
          enabled: evaluator.enabled,
          updatedAt: evaluator.updatedAt,
        });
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
        isSelected={isEnabled}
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
