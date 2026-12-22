import type { ViewportModalOverlayProps } from "@phoenix/components/core/overlay";
import { CreateDatasetEvaluatorSlideover } from "@phoenix/components/dataset/CreateDatasetEvaluatorDialog";

export const CreateDecisionDatasetEvaluatorSlideover = ({
  datasetId,
  updateConnectionIds,
  onEvaluatorCreated,
  ...props
}: {
  datasetId: string;
  updateConnectionIds?: string[];
  onEvaluatorCreated?: (datasetEvaluatorId: string) => void;
} & Omit<ViewportModalOverlayProps, "children">) => (
  <CreateDatasetEvaluatorSlideover
    {...props}
    startKind="DECISION"
    datasetId={datasetId}
    updateConnectionIds={updateConnectionIds}
    onEvaluatorCreated={onEvaluatorCreated}
  />
);
