import { css } from "@emotion/react";

export const selectCSS = css`
  // TODO: respect trailingVisual and leadingVisual inside of phoenix button
  // ideally the content is justified start with leading visual, and trailing visual
  // is positioned at the end
  // the current styling assumes content + 1 trailing visual
  button {
    display: flex;
    align-items: center;
    justify-content: space-between;
    min-width: inherit;
    width: 100%;
    text-wrap: nowrap;

    &:not([data-disabled="true"]) {
      &[data-pressed],
      &:hover {
        --button-border-color: var(--global-input-field-border-color-active);
      }
    }
  }

  // A Select is mechanically triggered by a button, but visually behaves as
  // a bounded form field. Any focus emphasizes the field border; keyboard
  // focus adds the shared ring at the field boundary.
  &[data-focused]:not([data-invalid]) button {
    --button-border-color: var(--field-border-color-active);
  }

  &[data-focus-visible] button {
    outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
    outline-offset: calc(-1 * var(--focus-ring-thickness));
  }

  button[data-size="S"][data-childless="false"] {
    padding-right: var(--global-dimension-size-50);
  }

  button[data-size="M"][data-childless="false"] {
    padding-right: var(--global-dimension-size-100);
  }

  &[data-invalid="true"] button {
    border-color: var(--global-color-danger);
  }

  // Read-only matches fieldBaseCSS's read-only input: a tinted, borderless
  // surface that shows a gray border and ring only on keyboard focus.
  &[data-readonly]:not([data-invalid]) button {
    --button-border-color: transparent;
    background-color: var(--field-readonly-background-color);
    color: var(--field-readonly-text-color);
    cursor: default;

    &:hover {
      --button-border-color: transparent;
      background-color: var(--field-readonly-background-color-hover);
    }
  }

  // The press that would have opened the popover leaves the trigger natively
  // :focus-visible, so the ring follows react-aria's keyboard-only state.
  &[data-readonly]:not([data-focus-visible]) button {
    outline: none;
  }

  &[data-readonly][data-focus-visible]:not([data-invalid]) button {
    --button-border-color: var(--field-readonly-border-color-focus);
    background-color: var(--field-readonly-background-color-hover);
    outline-color: var(--field-readonly-border-color-focus);
  }

  .react-aria-SelectValue {
    &[data-placeholder] {
      font-style: italic;
      color: var(--text-color-placeholder);
    }
  }
`;
