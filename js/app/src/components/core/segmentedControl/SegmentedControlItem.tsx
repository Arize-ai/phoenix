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
 * The selected segment's thumb. react-aria slides it by setting `translate` on
 * both axes, so after a page reflow it also moved vertically. This keeps only
 * the horizontal offset.
 */
function SegmentedControlThumb({ isSelected }: { isSelected: boolean }) {
  const thumbRef = useRef<HTMLDivElement>(null);

  // Depends on `isSelected` so it runs after react-aria has set `translate`.
  useLayoutEffect(() => {
    const thumb = thumbRef.current;
    const translate = thumb?.style.translate;
    if (thumb && isSelected && translate) {
      const animationsBeforeRewrite = thumb.getAnimations();
      thumb.style.translate = `${translate.split(" ")[0]} 0px`;
      // Changing `translate` starts a second transition that would replay the
      // slide.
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
