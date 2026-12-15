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
  showTooltip,
}: {
  evaluatorTrace: EvaluatorTrace;
  /**
   * Whether hovering the button shows its label in a tooltip. Pass false inside
   * a PreviewTrigger popover: a tooltip there closes the popover, because
   * tooltips and previews share one open-at-a-time state.
   */
  showTooltip: boolean;
}) {
  const linkButton = (
    <LinkButton
      size="S"
      variant="quiet"
      aria-label={`${LINK_LABEL} (opens in a new tab)`}
      leadingVisual={<Icon svg={<Icons.Trace />} />}
      to={`/projects/${evaluatorTrace.project.id}/traces/${encodeURIComponent(evaluatorTrace.traceId)}`}
      target="_blank"
    />
  );
  if (!showTooltip) {
    return linkButton;
  }
  return (
    <TooltipTrigger delay={0}>
      <TriggerWrap>{linkButton}</TriggerWrap>
      <Tooltip>
        <TooltipArrow />
        {LINK_LABEL}
      </Tooltip>
    </TooltipTrigger>
  );
}
