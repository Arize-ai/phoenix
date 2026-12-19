import type { ViewportModalOverlayProps } from "@phoenix/components/core/overlay";
import {
  ViewportModal,
  ViewportModalOverlay,
} from "@phoenix/components/core/overlay";
import {
  CreateDatasetEvaluatorDialog,
  type CreateLLMDatasetEvaluatorInitialState,
} from "@phoenix/components/dataset/CreateDatasetEvaluatorDialog";

export const CreateLLMDatasetEvaluatorSlideover = ({
  datasetId,
  updateConnectionIds,
  initialState,
  onEvaluatorCreated,
  ...props
}: {
  datasetId: string;
  updateConnectionIds?: string[];
  initialState?: CreateLLMDatasetEvaluatorInitialState;
  onEvaluatorCreated?: (datasetEvaluatorId: string) => void;
} & Omit<ViewportModalOverlayProps, "children">) => (
  <ViewportModalOverlay {...props}>
    <ViewportModal size="fullscreen">
      <CreateDatasetEvaluatorDialog
        startKind="LLM"
        datasetId={datasetId}
        updateConnectionIds={updateConnectionIds}
        initialState={initialState}
        onEvaluatorCreated={onEvaluatorCreated}
      />
    </ViewportModal>
  </ViewportModalOverlay>
);
