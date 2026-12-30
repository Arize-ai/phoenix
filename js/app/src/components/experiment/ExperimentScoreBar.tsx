import { css } from "@emotion/react";

import { ProgressBar } from "@phoenix/components";
import { calculateAnnotationScorePercentile } from "@phoenix/pages/experiment/utils";
import { floatFormatter } from "@phoenix/utils/numberFormatUtils";

import type { ScoreBarScale } from "./experimentScoreUtils";

const scoreBarCSS = (color: string) => css`
  display: block;
  /* Right-aligned table cells use -webkit-right, which would push the fill to the end */
  text-align: start;
  --mod-barloader-track-color: var(--global-color-gray-200);
  --mod-barloader-fill-color: ${color};
`;

const emptyScoreBarCSS = css`
  display: block;
  width: 100%;
  height: var(--global-dimension-size-40);
`;

/**
 * A thin bar that sits under a score and fills to where the score lands on
 * its scale. A score outside the scale clamps to an empty or a full bar. A
 * missing score or scale draws no bar but keeps its space, so its value stays
 * in line with the values around it.
 */
export function ExperimentScoreBar({
  score,
  scale,
  color,
  label,
}: {
  score: number | null | undefined;
  /** Where the bar starts and ends, from `getScoreBarScale`; null draws no bar */
  scale: ScoreBarScale | null;
  /** The fill color, such as the annotation's or the experiment's color */
  color: string;
  /** What the bar measures, for assistive technology */
  label: string;
}) {
  if (score == null || scale == null) {
    return <span css={emptyScoreBarCSS} aria-hidden="true" />;
  }
  return (
    <ProgressBar
      css={scoreBarCSS(color)}
      value={calculateAnnotationScorePercentile(score, scale.min, scale.max)}
      valueLabel={floatFormatter(score)}
      width="100%"
      height="var(--global-dimension-size-40)"
      aria-label={label}
    />
  );
}
