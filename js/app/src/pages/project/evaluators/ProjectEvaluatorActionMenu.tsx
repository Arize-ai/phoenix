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
import { StopPropagation } from "@phoenix/components/StopPropagation";
import { DeleteProjectEvaluatorDialog } from "@phoenix/pages/project/evaluators/DeleteProjectEvaluatorDialog";
import type { EvaluatorKind } from "@phoenix/types";

enum ProjectEvaluatorAction {
  EDIT = "edit",
  DELETE = "delete",
}

export function ProjectEvaluatorActionMenu({
  projectEvaluatorId,
  projectId,
  evaluatorKind,
  evaluatorName,
  connectionIds,
  onEdit,
  onDeleted,
}: {
  projectEvaluatorId: string;
  /**
   * The project whose evaluators are refetched after a delete. Without it the
   * caller refetches from `onDeleted`.
   */
  projectId?: string;
  evaluatorKind: EvaluatorKind;
  evaluatorName: string;
  /** The table's connections, which a deleted row is removed from. */
  connectionIds?: ReadonlyArray<string>;
  /** Passed in by the table, so the edit path is derived once per render and
   * not once per row. */
  onEdit: (projectEvaluatorId: string) => void;
  onDeleted?: () => void;
}) {
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const canEdit =
    evaluatorKind === "LLM" ||
    evaluatorKind === "CODE" ||
    evaluatorKind === "DECISION";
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
                case ProjectEvaluatorAction.EDIT:
                  onEdit(projectEvaluatorId);
                  break;
                case ProjectEvaluatorAction.DELETE:
                  setIsDeleteOpen(true);
                  break;
              }
            }}
          >
            {canEdit ? (
              <MenuItem id={ProjectEvaluatorAction.EDIT}>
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
            ) : null}
            <MenuItem id={ProjectEvaluatorAction.DELETE}>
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
      <DeleteProjectEvaluatorDialog
        projectEvaluators={[
          { id: projectEvaluatorId, name: evaluatorName, kind: evaluatorKind },
        ]}
        projectId={projectId}
        isOpen={isDeleteOpen}
        onOpenChange={setIsDeleteOpen}
        onDeleted={onDeleted}
        updateConnectionIds={connectionIds}
      />
    </StopPropagation>
  );
}
