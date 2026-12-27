import type { ComponentProps } from "react";

import { Flex, Icon, Icons, LinkButton } from "@phoenix/components";
import { canOpenEvaluatorInPlayground } from "@phoenix/components/evaluators/utils";
import { StopPropagation } from "@phoenix/components/StopPropagation";
import { DatasetEvaluatorActionMenu } from "@phoenix/pages/dataset/evaluators/DatasetEvaluatorActionMenu";

/**
 * The pinned actions cell of a dataset evaluator row: a Playground link when
 * the evaluator can be opened there, and the edit and delete menu.
 */
export function DatasetEvaluatorRowActions(
  props: ComponentProps<typeof DatasetEvaluatorActionMenu>
) {
  const { datasetId, datasetEvaluatorId, evaluatorKind } = props;
  return (
    <Flex direction="row" gap="size-100" justifyContent="end" width="100%">
      {canOpenEvaluatorInPlayground(evaluatorKind) ? (
        <StopPropagation>
          <LinkButton
            leadingVisual={<Icon svg={<Icons.PlayCircle />} />}
            size="S"
            aria-label="Open in playground"
            to={`/playground?${new URLSearchParams({
              datasetId,
              datasetEvaluator0: datasetEvaluatorId,
            })}`}
          >
            Playground
          </LinkButton>
        </StopPropagation>
      ) : null}
      <DatasetEvaluatorActionMenu {...props} />
    </Flex>
  );
}
