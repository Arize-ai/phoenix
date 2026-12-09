import { Focusable } from "react-aria";

import {
  Text,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
} from "@phoenix/components";
import type { BadgeVariant } from "@phoenix/components/core/badge";
import { Badge } from "@phoenix/components/core/badge";

export type StatusPresentation = {
  label: string;
  variant: BadgeVariant;
  /**
   * Drawn with no fill or color. Only the states that need someone to act
   * keep their color, as the trace tree marks only errors.
   */
  isQuiet: boolean;
};

/**
 * The words an evaluator's status and the evaluation queue's status share.
 * Both read from here so a word looks the same wherever it appears.
 */
export const HEALTH_STATUS_PRESENTATION = {
  HEALTHY: { label: "Healthy", variant: "success", isQuiet: true },
  DEGRADED: { label: "Degraded", variant: "warning", isQuiet: false },
} satisfies Record<"HEALTHY" | "DEGRADED", StatusPresentation>;

/**
 * A status outside a table: plain text when quiet, a badge otherwise, with
 * its explanation in a tooltip when it has one.
 */
export function HealthStatusLabel({
  status,
  explanation = null,
}: {
  status: StatusPresentation;
  explanation?: string | null;
}) {
  // `Focusable` clones its props and ref onto this element, so it must be
  // the element itself, not a component that would drop them.
  const label = status.isQuiet ? (
    <Text size="S">{status.label}</Text>
  ) : (
    <Badge variant={status.variant}>{status.label}</Badge>
  );
  if (explanation == null) {
    return label;
  }
  return (
    <TooltipTrigger delay={0}>
      <Focusable>{label}</Focusable>
      <Tooltip>
        <TooltipArrow />
        <Text size="XS">{explanation}</Text>
      </Tooltip>
    </TooltipTrigger>
  );
}
