import type { ReactNode } from "react";

import {
  RichTooltip,
  type RichTooltipProps,
  TooltipTrigger,
  TriggerWrap,
} from "@phoenix/components";

import { AnnotationDetailsContent } from "./AnnotationDetailsContent";
import type { Annotation } from "./types";

/**
 * Wraps a component with a tooltip that displays information about an annotation.
 */
export function AnnotationTooltip({
  annotation,
  children,
  placement,
}: {
  leadingExtra?: ReactNode;
  annotation: Annotation;
  children: ReactNode;
  extra?: ReactNode;
  /**
   * Where the tooltip opens. Inside a table cell, pass "end" so the tooltip
   * does not cover the rows a reader scans next.
   */
  placement?: RichTooltipProps["placement"];
}) {
  return (
    <TooltipTrigger delay={500}>
      <TriggerWrap>{children}</TriggerWrap>
      <RichTooltip offset={3} placement={placement}>
        <AnnotationDetailsContent annotation={annotation} />
      </RichTooltip>
    </TooltipTrigger>
  );
}
