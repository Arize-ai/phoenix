import { Focusable } from "react-aria";

import { Text } from "@phoenix/components";
import { Token } from "@phoenix/components/core/token";
import {
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
} from "@phoenix/components/core/tooltip";

/** A dataset evaluator's status cell: it has no scheduled runs to report on. */
export function DatasetEvaluatorStatusCell() {
  return (
    <TooltipTrigger delay={0}>
      <Focusable>
        <Token role="button" isQuiet isDisabled>
          N/A
        </Token>
      </Focusable>
      <Tooltip>
        <TooltipArrow />
        <Text size="XS">
          Dataset evaluators run only in experiments, so they have no run status
        </Text>
      </Tooltip>
    </TooltipTrigger>
  );
}
