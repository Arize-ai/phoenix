import {
  Icon,
  Icons,
  LinkButton,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
  TriggerWrap,
} from "@phoenix/components";

const LINK_LABEL = "View evaluation trace";

/**
 * Opens the trace of the evaluator run that produced an annotation. It opens in
 * a new tab so the user keeps their place in the annotated trace or session.
 * The trace redirect finds the trace's project on click, and shows the
 * not-found page when the trace no longer exists.
 */
export function EvaluatorTraceLinkButton({
  evaluatorTraceId,
  showTooltip,
}: {
  /** The OpenTelemetry trace ID of the evaluator run */
  evaluatorTraceId: string;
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
      to={`/redirects/traces/${encodeURIComponent(evaluatorTraceId)}`}
      target="_blank"
    />
  );
  if (!showTooltip) {
    return linkButton;
  }
  return (
    <TooltipTrigger delay={0}>
      <TriggerWrap>{linkButton}</TriggerWrap>
      <Tooltip placement="end">
        <TooltipArrow />
        {LINK_LABEL}
      </Tooltip>
    </TooltipTrigger>
  );
}
