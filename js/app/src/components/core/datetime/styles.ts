import { css } from "@emotion/react";

/**
 * Read-only styles for DateField and TimeField. fieldBaseCSS styles read-only
 * on `.react-aria-Input`, which these fields don't render, so this applies the
 * same field read-only tokens to their DateInput and segments.
 */
export const dateInputReadOnlyCSS = css`
  &[data-readonly] {
    .react-aria-DateInput {
      background-color: var(--field-readonly-background-color);

      &:not([data-invalid]) {
        border-color: transparent;
      }
      &[data-hovered]:not([data-invalid]):not([data-focus-visible]) {
        background-color: var(--field-readonly-background-color-hover);
      }
      &[data-focus-visible]:not([data-invalid]) {
        background-color: var(--field-readonly-background-color-hover);
        border-color: var(--field-readonly-border-color-focus);
        outline-color: var(--field-readonly-border-color-focus);
      }
    }

    .react-aria-DateSegment:not([data-placeholder]):not(:focus) {
      color: var(--field-readonly-text-color);
    }
  }
`;
