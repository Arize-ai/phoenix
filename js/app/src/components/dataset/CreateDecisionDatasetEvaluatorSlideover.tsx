import type { ViewportModalOverlayProps } from "@phoenix/components/core/overlay";
import {
  ViewportModal,
  ViewportModalOverlay,
} from "@phoenix/components/core/overlay";
import { CreateDatasetEvaluatorDialog } from "@phoenix/components/dataset/CreateDatasetEvaluatorDialog";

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
  <ViewportModalOverlay {...props}>
    <ViewportModal size="fullscreen">
      <CreateDatasetEvaluatorDialog
        startKind="DECISION"
        datasetId={datasetId}
        updateConnectionIds={updateConnectionIds}
        onEvaluatorCreated={onEvaluatorCreated}
      />
    </ViewportModal>
  </ViewportModalOverlay>
);
