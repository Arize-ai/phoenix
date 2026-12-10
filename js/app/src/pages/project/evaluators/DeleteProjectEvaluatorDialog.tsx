import { useRelayEnvironment } from "react-relay";

import { useNullableTimeRangeContext } from "@phoenix/components/datetime";
import { DeleteEvaluatorDialog } from "@phoenix/components/evaluators/DeleteEvaluatorDialog";
import type { EvaluatorToDelete } from "@phoenix/components/evaluators/deleteEvaluatorsCopy";
import { EVALUATOR_FILTER_PARAM } from "@phoenix/constants/searchParams";
import { useFilterSearchParam } from "@phoenix/hooks";
import { refetchProjectEvaluators } from "@phoenix/pages/project/evaluators/refetchProjectEvaluators";
import { useDeleteProjectEvaluators } from "@phoenix/pages/project/evaluators/useDeleteProjectEvaluators";

export type DeleteProjectEvaluatorDialogProps = {
  projectEvaluators: ReadonlyArray<EvaluatorToDelete>;
  /**
   * The project every evaluator belongs to, whose evaluators are refetched
   * over the page's time range after the delete, so it needs a time range
   * provider. Without it the evaluators may belong to any project and the
   * caller refetches from `onDeleted`.
   */
  projectId?: string;
  isOpen: boolean;
  onOpenChange: (isOpen: boolean) => void;
  onDeleted?: () => void;
  updateConnectionIds?: ReadonlyArray<string>;
};

export function DeleteProjectEvaluatorDialog({
  projectEvaluators,
  projectId,
  isOpen,
  onOpenChange,
  onDeleted,
  updateConnectionIds,
}: DeleteProjectEvaluatorDialogProps) {
  const environment = useRelayEnvironment();
  // Lists across projects, such as the All evaluators tab, have no time range.
  const timeRangeContext = useNullableTimeRangeContext();
  const [filter] = useFilterSearchParam(EVALUATOR_FILTER_PARAM);
  if (projectId != null && timeRangeContext === null) {
    throw new Error(
      "DeleteProjectEvaluatorDialog with a projectId must be used within a TimeRangeContextProvider"
    );
  }
  const { deleteProjectEvaluators, isDeleting } = useDeleteProjectEvaluators();
  return (
    <DeleteEvaluatorDialog
      evaluators={projectEvaluators}
      isOpen={isOpen}
      onOpenChange={onOpenChange}
      onDeleted={onDeleted}
      isDeleting={isDeleting}
      onDelete={async ({ deleteAssociatedPromptOrDecision }) => {
        await deleteProjectEvaluators({
          projectEvaluatorIds: projectEvaluators.map(({ id }) => id),
          deleteAssociatedPromptOrDecision,
          connectionIds: updateConnectionIds,
        });
        if (projectId && timeRangeContext) {
          await refetchProjectEvaluators({
            environment,
            projectId,
            filter,
            timeRange: timeRangeContext.timeRange,
          });
        }
      }}
    />
  );
}
