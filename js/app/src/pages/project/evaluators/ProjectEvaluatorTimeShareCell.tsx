import {
  Flex,
  RichTooltip,
  Text,
  TooltipTrigger,
  TriggerWrap,
} from "@phoenix/components";
import { formatLag } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { ProjectEvaluatorTracingOffValue } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTracingOffValue";
import { formatPercentShort } from "@phoenix/utils/numberFormatUtils";

const TOTAL_DESCRIPTION_BY_SCOPE = {
  project: "this project's evaluation time",
  server: "all evaluation time on the server",
} as const;

/**
 * The evaluators table's share of evaluation time over the time range, with
 * the time itself on hover. Shown as `--` when the evaluator recorded no time
 * in the range, and as "tracing off" while its tracing is off, since time is
 * measured from evaluator traces.
 */
export function ProjectEvaluatorTimeShareCell({
  timeShare,
  isTracingEnabled,
  excludesUntracedEvaluators,
  scope,
}: {
  timeShare: { seconds: number; share: number } | undefined;
  isTracingEnabled: boolean;
  /** Whether the total leaves out an enabled evaluator with tracing off. */
  excludesUntracedEvaluators: boolean;
  /** What the share is of: the evaluator's project, or the whole server. */
  scope: keyof typeof TOTAL_DESCRIPTION_BY_SCOPE;
}) {
  if (!isTracingEnabled) {
    return (
      <ProjectEvaluatorTracingOffValue
        measure="Evaluation time"
        fontFamily="mono"
      />
    );
  }
  if (timeShare == null) {
    return (
      <Text fontFamily="mono" color="text-700">
        --
      </Text>
    );
  }
  const shareText = formatPercentShort(timeShare.share * 100);
  return (
    <TooltipTrigger delay={0}>
      <TriggerWrap>
        <Text fontFamily="mono">{shareText}</Text>
      </TriggerWrap>
      <RichTooltip placement="bottom">
        <Flex direction="column" gap="size-50">
          <Text size="S">
            {`${shareText} of ${TOTAL_DESCRIPTION_BY_SCOPE[scope]} in the time range`}
          </Text>
          <Text size="S">{`${formatLag(timeShare.seconds)} evaluating`}</Text>
          {excludesUntracedEvaluators ? (
            <Text size="S" color="text-700">
              Excludes evaluators with tracing off, whose evaluation time is not
              measured.
            </Text>
          ) : null}
        </Flex>
      </RichTooltip>
    </TooltipTrigger>
  );
}
