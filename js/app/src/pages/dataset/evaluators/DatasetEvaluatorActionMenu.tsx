import { useState } from "react";

import {
  Button,
  Flex,
  Icon,
  Icons,
  Menu,
  MenuItem,
  MenuTrigger,
  Popover,
  Text,
} from "@phoenix/components";
import { DuplicateDatasetEvaluatorSlideover } from "@phoenix/components/dataset/DuplicateDatasetEvaluatorSlideover";
import { EditBuiltInDatasetEvaluatorSlideover } from "@phoenix/components/dataset/EditBuiltInDatasetEvaluatorSlideover";
import { EditCodeDatasetEvaluatorSlideover } from "@phoenix/components/dataset/EditCodeDatasetEvaluatorSlideover";
import { EditDecisionDatasetEvaluatorSlideover } from "@phoenix/components/dataset/EditDecisionDatasetEvaluatorSlideover";
import { EditLLMDatasetEvaluatorSlideover } from "@phoenix/components/dataset/EditLLMDatasetEvaluatorSlideover";
import type { EvaluatorDuplicateKind } from "@phoenix/components/evaluators/evaluatorDuplicate";
import {
  getDuplicateAsKindLabel,
  getEvaluatorDuplicateKinds,
} from "@phoenix/components/evaluators/evaluatorDuplicateKinds";
import { StopPropagation } from "@phoenix/components/StopPropagation";
import type { EvaluatorKind } from "@phoenix/types";

import { DeleteDatasetEvaluatorDialog } from "./DeleteDatasetEvaluatorDialog";

enum DatasetEvaluatorAction {
  EDIT = "edit",
  DUPLICATE = "duplicate",
  DUPLICATE_AS_OTHER_KIND = "duplicateAsOtherKind",
  DELETE = "delete",
}

export function DatasetEvaluatorActionMenu({
  datasetId,
  datasetEvaluatorId,
  evaluatorKind,
  evaluatorName,
  updateConnectionIds,
  onDeleted,
}: {
  datasetId: string;
  datasetEvaluatorId: string;
  evaluatorKind: EvaluatorKind;
  evaluatorName: string;
  updateConnectionIds?: string[];
  /** For a list outside the given connections, which must be refetched. */
  onDeleted?: () => void;
}) {
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [duplicateKind, setDuplicateKind] =
    useState<EvaluatorDuplicateKind | null>(null);
  const duplicateKinds = getEvaluatorDuplicateKinds(evaluatorKind);
  return (
    <StopPropagation>
      <MenuTrigger>
        <Button
          size="S"
          variant="quiet"
          aria-label="Evaluator actions"
          leadingVisual={<Icon svg={<Icons.MoreHorizontal />} />}
        />
        <Popover placement="bottom right">
          <Menu
            onAction={(action) => {
              switch (action) {
                case DatasetEvaluatorAction.EDIT:
                  setIsEditDialogOpen(true);
                  break;
                case DatasetEvaluatorAction.DUPLICATE:
                  setDuplicateKind(duplicateKinds?.sameKind ?? null);
                  break;
                case DatasetEvaluatorAction.DUPLICATE_AS_OTHER_KIND:
                  setDuplicateKind(duplicateKinds?.otherKind ?? null);
                  break;
                case DatasetEvaluatorAction.DELETE:
                  setIsDeleteDialogOpen(true);
                  break;
              }
            }}
          >
            <MenuItem id={DatasetEvaluatorAction.EDIT}>
              <Flex
                direction="row"
                gap="size-75"
                justifyContent="start"
                alignItems="center"
              >
                <Icon svg={<Icons.Edit2 />} />
                <Text>Edit</Text>
              </Flex>
            </MenuItem>
            {duplicateKinds ? (
              <MenuItem id={DatasetEvaluatorAction.DUPLICATE}>
                <Flex
                  direction="row"
                  gap="size-75"
                  justifyContent="start"
                  alignItems="center"
                >
                  <Icon svg={<Icons.Duplicate />} />
                  <Text>Duplicate</Text>
                </Flex>
              </MenuItem>
            ) : null}
            {duplicateKinds ? (
              <MenuItem id={DatasetEvaluatorAction.DUPLICATE_AS_OTHER_KIND}>
                <Flex
                  direction="row"
                  gap="size-75"
                  justifyContent="start"
                  alignItems="center"
                >
                  <Icon svg={<Icons.Duplicate />} />
                  <Text>
                    {getDuplicateAsKindLabel(duplicateKinds.otherKind)}
                  </Text>
                </Flex>
              </MenuItem>
            ) : null}
            <MenuItem id={DatasetEvaluatorAction.DELETE}>
              <Flex
                direction="row"
                gap="size-75"
                justifyContent="start"
                alignItems="center"
              >
                <Icon svg={<Icons.Trash />} />
                <Text>Delete</Text>
              </Flex>
            </MenuItem>
          </Menu>
        </Popover>
      </MenuTrigger>
      {evaluatorKind === "BUILTIN" ? (
        <EditBuiltInDatasetEvaluatorSlideover
          datasetEvaluatorId={datasetEvaluatorId}
          datasetId={datasetId}
          isOpen={isEditDialogOpen}
          onOpenChange={setIsEditDialogOpen}
          updateConnectionIds={updateConnectionIds}
        />
      ) : evaluatorKind === "CODE" ? (
        <EditCodeDatasetEvaluatorSlideover
          datasetEvaluatorId={datasetEvaluatorId}
          datasetId={datasetId}
          isOpen={isEditDialogOpen}
          onOpenChange={setIsEditDialogOpen}
          updateConnectionIds={updateConnectionIds}
        />
      ) : evaluatorKind === "LLM" ? (
        <EditLLMDatasetEvaluatorSlideover
          datasetEvaluatorId={datasetEvaluatorId}
          datasetId={datasetId}
          isOpen={isEditDialogOpen}
          onOpenChange={setIsEditDialogOpen}
          updateConnectionIds={updateConnectionIds}
        />
      ) : evaluatorKind === "DECISION" ? (
        <EditDecisionDatasetEvaluatorSlideover
          datasetEvaluatorId={datasetEvaluatorId}
          datasetId={datasetId}
          isOpen={isEditDialogOpen}
          onOpenChange={setIsEditDialogOpen}
          updateConnectionIds={updateConnectionIds}
        />
      ) : null}
      {duplicateKind ? (
        <DuplicateDatasetEvaluatorSlideover
          datasetEvaluatorId={datasetEvaluatorId}
          datasetId={datasetId}
          kind={duplicateKind}
          isOpen
          onOpenChange={(isOpen) => {
            if (!isOpen) {
              setDuplicateKind(null);
            }
          }}
          updateConnectionIds={updateConnectionIds}
        />
      ) : null}
      <DeleteDatasetEvaluatorDialog
        datasetEvaluators={[
          { id: datasetEvaluatorId, name: evaluatorName, kind: evaluatorKind },
        ]}
        datasetId={datasetId}
        isOpen={isDeleteDialogOpen}
        onOpenChange={setIsDeleteDialogOpen}
        onDeleted={onDeleted}
        updateConnectionIds={updateConnectionIds}
      />
    </StopPropagation>
  );
}
