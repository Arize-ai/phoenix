import { css } from "@emotion/react";

import { ProgressBar } from "@phoenix/components";
import { calculateAnnotationScorePercentile } from "@phoenix/pages/experiment/utils";

const scoreBarCSS = (color: string) => css`
  display: block;
  /* Right-aligned table cells use -webkit-right, which would push the fill to the end */
  text-align: start;
  --mod-barloader-track-color: var(--global-color-gray-200);
  --mod-barloader-fill-color: ${color};
`;

/**
 * A thin bar that sits under a score and fills to where the score lands
 * between `min` and `max`. A score outside the range clamps to an empty or a
 * full bar, and a missing score shows the empty track.
 */
export function ExperimentScoreBar({
  score,
  min,
  max,
  color,
  label,
}: {
  score: number | null | undefined;
  min: number | null;
  max: number | null;
  /** The fill color, such as the annotation's or the experiment's color */
  color: string;
  /** What the bar measures, for assistive technology */
  label: string;
}) {
  const percentile =
    score != null ? calculateAnnotationScorePercentile(score, min, max) : 0;
  return (
    <ProgressBar
      css={scoreBarCSS(color)}
      value={percentile}
      width="100%"
      height="var(--global-dimension-size-40)"
      aria-label={label}
    />
  );
}
