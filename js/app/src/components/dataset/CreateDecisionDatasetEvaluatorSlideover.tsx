import { useMemo } from "react";

import type { ViewportModalOverlayProps } from "@phoenix/components/core/overlay";
import { getCreateEvaluatorTitle } from "@phoenix/components/evaluators/evaluatorDialogTitles";
import {
  EvaluatorSlideover,
  type RegisterDirtyCheck,
} from "@phoenix/components/evaluators/EvaluatorSlideover";
import { EvaluatorStoreProvider } from "@phoenix/contexts/EvaluatorContext";
import {
  DEFAULT_DECISION_EVALUATOR_STORE_VALUES,
  type EvaluatorStoreProps,
} from "@phoenix/store/evaluatorStore";

import { DecisionDatasetEvaluatorForm } from "./DecisionDatasetEvaluatorForm";

export const CreateDecisionDatasetEvaluatorSlideover = ({
  datasetId,
  updateConnectionIds,
  onEvaluatorCreated,
  ...props
}: {
  datasetId: string;
  updateConnectionIds?: string[];
  onEvaluatorCreated?: (datasetEvaluatorId: string) => void;
} & Omit<ViewportModalOverlayProps, "children">) => {
  return (
    <EvaluatorSlideover title={getCreateEvaluatorTitle("decision")} {...props}>
      {(close, registerDirtyCheck) =>
        datasetId && (
          <CreateDecisionEvaluatorDialog
            onClose={close}
            registerDirtyCheck={registerDirtyCheck}
            datasetId={datasetId}
            updateConnectionIds={updateConnectionIds}
            onEvaluatorCreated={onEvaluatorCreated}
          />
        )
      }
    </EvaluatorSlideover>
  );
};

type CreateDecisionEvaluatorDialogProps = {
  onClose: () => void;
  registerDirtyCheck: RegisterDirtyCheck;
  datasetId: string;
  updateConnectionIds?: string[];
  onEvaluatorCreated?: (datasetEvaluatorId: string) => void;
};

const CreateDecisionEvaluatorDialog = (
  props: CreateDecisionEvaluatorDialogProps
) => {
  const { datasetId } = props;
  const initialState = useMemo(
    () =>
      ({
        ...DEFAULT_DECISION_EVALUATOR_STORE_VALUES,
        dataset: {
          readonly: true,
          id: datasetId,
          selectedExampleId: null,
          selectedSplitIds: [],
        },
      }) satisfies EvaluatorStoreProps,
    [datasetId]
  );
  return (
    <EvaluatorStoreProvider initialState={initialState}>
      <CreateDecisionEvaluatorDialogContent {...props} />
    </EvaluatorStoreProvider>
  );
};

const CreateDecisionEvaluatorDialogContent = (
  props: CreateDecisionEvaluatorDialogProps
) => (
  <DecisionDatasetEvaluatorForm {...props} onSaved={props.onEvaluatorCreated} />
);
