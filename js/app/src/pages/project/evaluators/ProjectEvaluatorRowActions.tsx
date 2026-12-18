import type { ComponentProps } from "react";

import { Flex, Icon, Icons, LinkButton } from "@phoenix/components";
import { canOpenEvaluatorInPlayground } from "@phoenix/components/evaluators/utils";
import { StopPropagation } from "@phoenix/components/StopPropagation";
import { ProjectEvaluatorActionMenu } from "@phoenix/pages/project/evaluators/ProjectEvaluatorActionMenu";

/**
 * The pinned actions cell of a project evaluator row: a Playground link when
 * the evaluator can be opened there, and the edit and delete menu.
 */
export function ProjectEvaluatorRowActions(
  props: ComponentProps<typeof ProjectEvaluatorActionMenu>
) {
  const { projectEvaluatorId, evaluatorKind } = props;
  return (
    <Flex direction="row" gap="size-100" justifyContent="end" width="100%">
      {canOpenEvaluatorInPlayground(evaluatorKind) ? (
        <StopPropagation>
          <LinkButton
            leadingVisual={<Icon svg={<Icons.PlayCircle />} />}
            size="S"
            aria-label="Open in playground"
            // The project evaluator, not its shared evaluator: its own input
            // mapping is what runs on spans, so it is what gets calibrated. It
            // scores spans, so the playground opens without a dataset; pick
            // one there to run the evaluator.
            to={`/playground?${new URLSearchParams({
              projectEvaluator0: projectEvaluatorId,
            })}`}
          >
            Playground
          </LinkButton>
        </StopPropagation>
      ) : null}
      <ProjectEvaluatorActionMenu {...props} />
    </Flex>
  );
}
