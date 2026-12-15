import {
  Icon,
  Icons,
  LinkButton,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
  TriggerWrap,
} from "@phoenix/components";

import type { EvaluatorTrace } from "./types";

const LINK_LABEL = "View evaluation trace";

/**
 * Opens the trace of the evaluator run that produced an annotation. It opens in
 * a new tab so the user keeps their place in the annotated trace or session.
 */
export function EvaluatorTraceLinkButton({
  evaluatorTrace,
}: {
  evaluatorTrace: EvaluatorTrace;
}) {
  return (
    <TooltipTrigger delay={0}>
      <TriggerWrap>
        <LinkButton
          size="S"
          variant="quiet"
          aria-label={`${LINK_LABEL} (opens in a new tab)`}
          leadingVisual={<Icon svg={<Icons.Trace />} />}
          to={`/projects/${evaluatorTrace.project.id}/traces/${encodeURIComponent(evaluatorTrace.traceId)}`}
          target="_blank"
        />
      </TriggerWrap>
      <Tooltip>
        <TooltipArrow />
        {LINK_LABEL}
      </Tooltip>
    </TooltipTrigger>
  );
}
