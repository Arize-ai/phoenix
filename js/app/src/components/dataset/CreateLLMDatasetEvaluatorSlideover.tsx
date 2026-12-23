import type { ViewportModalOverlayProps } from "@phoenix/components/core/overlay";
import {
  CreateDatasetEvaluatorSlideover,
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
  <CreateDatasetEvaluatorSlideover
    {...props}
    startKind="LLM"
    datasetId={datasetId}
    updateConnectionIds={updateConnectionIds}
    initialState={initialState}
    onEvaluatorCreated={onEvaluatorCreated}
  />
);
