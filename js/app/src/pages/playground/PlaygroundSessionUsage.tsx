import { useMemo } from "react";

import {
  Flex,
  Text,
  Tooltip,
  TooltipTrigger,
  TriggerWrap,
} from "@phoenix/components";
import { TokenCosts } from "@phoenix/components/trace/TokenCosts";
import { TokenCount } from "@phoenix/components/trace/TokenCount";
import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { selectSessionUsageTotals } from "@phoenix/store/playground/selectors";

/**
 * The running token and cost total of this playground session's chat
 * completions and dataset task runs, for the page header. Hidden until a run has reported usage.
 */
export function PlaygroundSessionUsage() {
  const sessionRunUsageBySpanId = usePlaygroundContext(
    (state) => state.sessionRunUsageBySpanId
  );
  const usageTotals = useMemo(
    () => selectSessionUsageTotals({ sessionRunUsageBySpanId }),
    [sessionRunUsageBySpanId]
  );
  const hasTokenCount = usageTotals.tokenCountCount > 0;
  const hasCost = usageTotals.costCount > 0;
  if (!hasTokenCount && !hasCost) {
    return null;
  }
  return (
    <TooltipTrigger>
      <TriggerWrap>
        <Flex direction="row" gap="size-100" alignItems="center">
          <Text size="S" fontFamily="mono" color="gray-500">
            SESSION
          </Text>
          {hasTokenCount && (
            <TokenCount size="S">{usageTotals.tokenCountSum}</TokenCount>
          )}
          {hasCost && <TokenCosts size="S">{usageTotals.costSum}</TokenCosts>}
        </Flex>
      </TriggerWrap>
      <Tooltip>
        Tokens and cost of the chat completions and dataset task runs in this
        playground session, including reruns. Dataset evaluator scoring and
        decision runs outside a dataset are not included. Runs on unpriced
        models count their tokens only.
      </Tooltip>
    </TooltipTrigger>
  );
}
