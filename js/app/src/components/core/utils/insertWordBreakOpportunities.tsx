import type { ReactNode } from "react";
import { Fragment } from "react";

/**
 * Browsers break long text after a space or a hyphen, but not after the
 * separators that join the words of an identifier, so a name such as
 * `support_ticket_classifier` or a path such as `metadata.retrieval.documents`
 * would otherwise wrap at an arbitrary character.
 */
const IDENTIFIER_SEPARATOR_PATTERN = /(?<=[_./:\\])/;

/**
 * Adds a `<wbr>` after each identifier separator. `<wbr>` adds no text, so the
 * element's text content, and with it its accessible name, is unchanged.
 */
export function insertWordBreakOpportunities(text: string): ReactNode {
  const segments = text.split(IDENTIFIER_SEPARATOR_PATTERN);
  if (segments.length === 1) {
    return text;
  }
  return segments.map((segment, index) => (
    <Fragment key={index}>
      {index > 0 && <wbr />}
      {segment}
    </Fragment>
  ));
}
