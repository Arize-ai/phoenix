import { css } from "@emotion/react";
import { useLayoutEffect, useRef } from "react";
import {
  SelectionIndicator as AriaSelectionIndicator,
  ToggleButton as AriaToggleButton,
} from "react-aria-components";

import { Text } from "@phoenix/components/core/content";
import { classNames } from "@phoenix/utils/classNames";

import {
  segmentedControlItemContentCSS,
  segmentedControlItemCSS,
  segmentedControlThumbCSS,
} from "./styles";
import type { SegmentedControlItemProps } from "./types";

/**
 * When the selection moves, react-aria sets the thumb's inline `translate` to
 * the distance between the old and new segment and lets it transition back to
 * zero. It measures that distance on both axes, so if the page reflowed in
 * between, the thumb also travels vertically. Keep only the horizontal part.
 *
 * Changing `translate` starts one more CSS transition, which would replay the
 * slide. Cancel any animation that wasn't running before the change.
 *
 * `isSelected` is a prop so that a selection change re-renders this component
 * and its layout effect runs after react-aria has set `translate`.
 */
function SegmentedControlThumb({ isSelected }: { isSelected: boolean }) {
  const thumbRef = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const thumb = thumbRef.current;
    const translate = thumb?.style.translate;
    if (thumb && isSelected && translate) {
      const animationsBeforeRewrite = thumb.getAnimations();
      thumb.style.translate = `${translate.split(" ")[0]} 0px`;
      for (const animation of thumb.getAnimations()) {
        if (!animationsBeforeRewrite.includes(animation)) {
          animation.cancel();
        }
      }
    }
  }, [isSelected]);

  return (
    <AriaSelectionIndicator
      ref={thumbRef}
      className="segmented-control__thumb"
      css={segmentedControlThumbCSS}
    />
  );
}

/**
 * A SegmentedControlItem represents an option within a SegmentedControl.
 */
export function SegmentedControlItem({
  children,
  className,
  css: cssProp,
  ...props
}: SegmentedControlItemProps) {
  return (
    <AriaToggleButton
      {...props}
      className={classNames("segmented-control__item", className)}
      css={css(segmentedControlItemCSS, cssProp)}
    >
      {({ isSelected }) => (
        <>
          <div
            className="segmented-control__item-content"
            css={segmentedControlItemContentCSS}
          >
            {typeof children === "string" ? <Text>{children}</Text> : children}
          </div>
          <SegmentedControlThumb isSelected={isSelected} />
        </>
      )}
    </AriaToggleButton>
  );
}
